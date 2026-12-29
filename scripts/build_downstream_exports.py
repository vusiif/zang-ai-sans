#!/usr/bin/env python3
"""构建下游消费契约与输入法导出（任务 #5，纯标准库，仅依赖仓库已提交文件）。

输出（均写入 export/）:
  1. export/reverse_index.json  —— 分层预构建反向索引（专供 Mojibox 等破译/还原项目 O(1) 查表）
  2. export/sogou_phrases.ini   —— 搜狗拼音自定义短语格式（pinyin,rank=writing）
  3. export/baidu_phrases.txt   —— 百度输入法自定义短语格式（rank,pinyin=writing）
  4. export/manifest.json       —— 机器可读总目录（含全部词库路径、方向、条数与 SHA-256）
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPORT = ROOT / "export"

MANIFEST_VERSION = "1.5.0"

# 默认低误伤破译层（零 GB2312 一级简体字与 ASCII 误替换，建议下游默认开启）
SAFE_DEFAULT_LAYERS: tuple[str, ...] = (
    "main",
    "ext",
    "wide_variants",
    "kana",
    "hangul",
)

# 显式启用破译层（含一级常用词/拆字/合字/英文/数字/Emoji，默认关闭或由用户按需勾选）
OPT_IN_LAYERS: tuple[str, ...] = (
    "compound",
    "split_pure",
    "split_radical",
    "pun_chinglish",
    "pun_num",
    "pun_slang",
    "pun_char",
    "abbrev",
    "emoji_phrase",
    "emoji_char",
)

# 反向索引层级优先级（数字越小还原置信度越高）
LAYER_PRIORITY = {
    "main": 1,
    "ext": 2,
    "wide_variants": 3,
    "kana": 4,
    "compound": 5,
    "split_pure": 6,
    "split_radical": 7,
    "pun_chinglish": 8,
    "pun_num": 9,
    "pun_slang": 10,
    "abbrev": 11,
    "emoji_phrase": 12,
    "emoji_char": 13,
    "hangul": 14,
    "pun_char": 15,
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_freq() -> dict[str, int]:
    freq: dict[str, int] = {}
    p = ROOT / "char_freq.tsv"
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln and not ln.startswith("#"):
                parts = ln.split("\t")
                if len(parts) == 2:
                    freq[parts[0]] = int(parts[1])
    return freq


def build_ime_exports() -> tuple[int, int]:
    """从已校验的 export/zang_ai_sans.dict.yaml 派生搜狗与百度自定义短语格式。"""
    rime_path = EXPORT / "zang_ai_sans.dict.yaml"
    lines = rime_path.read_text(encoding="utf-8").splitlines()
    start = lines.index("...") + 1

    # 聚合为 (pinyin, writing) 去重并按权重降序分配候选位次
    by_py: dict[str, list[tuple[int, str]]] = defaultdict(list)
    seen_pair: set[tuple[str, str]] = set()
    for ln in lines[start:]:
        if not ln or ln.startswith("#"):
            continue
        writing, py, weight_s = ln.split("\t")
        if (py, writing) in seen_pair:
            continue
        seen_pair.add((py, writing))
        by_py[py].append((int(weight_s), writing))

    sogou_lines = [
        "; zang-ai-sans 搜狗拼音自定义短语（GPL-3.0-or-later）",
        "; 格式: 拼音,位置=火星文写法（导入搜狗输入法 -> 高级 -> 自定义短语设置）",
    ]
    baidu_lines = [
        "; zang-ai-sans 百度输入法自定义短语（GPL-3.0-or-later）",
        "; 格式: 位置,拼音=火星文写法（导入百度输入法 -> 高级设置 -> 自定义短语）",
    ]

    count = 0
    for py in sorted(by_py):
        # 按原权重（首选等级 + 原字字频）降序、出现顺序稳定排序；同拼音分配唯一递增位次 1..N（消除 rank=9 堆叠碰撞）
        items = sorted(by_py[py], key=lambda x: -x[0])
        for rank, (_w, writing) in enumerate(items, 1):
            sogou_lines.append(f"{py},{rank}={writing}")
            baidu_lines.append(f"{rank},{py}={writing}")
            count += 1

    (EXPORT / "sogou_phrases.ini").write_text(
        "\n".join(sogou_lines) + "\n", encoding="utf-8", newline="\n"
    )
    (EXPORT / "baidu_phrases.txt").write_text(
        "\n".join(baidu_lines) + "\n", encoding="utf-8", newline="\n"
    )
    return count, count


def build_reverse_index(freq: dict[str, int]) -> dict:
    """构建全词库分层反向索引，供破译/还原项目 O(1) 查表。"""
    single_rev: dict[str, list[dict]] = defaultdict(list)
    phrase_rev: dict[str, list[dict]] = defaultdict(list)
    compound_rev: dict[str, list[dict]] = defaultdict(list)

    def add_entry(bucket: dict[str, list[dict]], key: str, orig: str, layer: str, rank: int) -> None:
        if not key or not orig or key == orig:
            return
        # 同一 (key, orig, layer) 去重
        for rec in bucket[key]:
            if rec["orig"] == orig and rec["layer"] == layer:
                return
        f = freq.get(orig, 0) if len(orig) == 1 else sum(freq.get(c, 0) for c in orig)
        bucket[key].append({"orig": orig, "layer": layer, "rank": rank, "freq": f})

    # 1. 主词库 own_dictionary (1->1)
    main_d = json.loads((EXPORT / "dictionary.json").read_text(encoding="utf-8"))
    for orig, ws in main_d.items():
        for r, w in enumerate(ws, 1):
            add_entry(single_rev, w, orig, "main", r)

    # 2. 扩展非一级字词库 (1->1)
    ext_d = json.loads((EXPORT / "dictionary_ext.json").read_text(encoding="utf-8"))
    for orig, ws in ext_d.items():
        for r, w in enumerate(ws, 1):
            add_entry(single_rev, w, orig, "ext", r)

    # 3. 宽召回官方异体/部首/兼容字 (1->1)
    wide_d = json.loads((EXPORT / "wide_variants.json").read_text(encoding="utf-8"))
    for orig, ws in wide_d.items():
        for r, w in enumerate(ws, 1):
            add_entry(single_rev, w, orig, "wide_variants", r)

    # 4. 和风假名 (1->1)
    kana_d = json.loads((EXPORT / "kana_dictionary.json").read_text(encoding="utf-8"))
    for cat in ("particle", "cursive", "etymology"):
        for orig, ks in kana_d.get(cat, {}).items():
            for r, k in enumerate(ks, 1):
                add_entry(single_rev, k, orig, "kana", r)

    # 5. 韩文谚文形近 (1->1)
    hangul_d = json.loads((EXPORT / "hangul_dictionary.json").read_text(encoding="utf-8"))
    for orig, hs in hangul_d.items():
        for r, h in enumerate(hs, 1):
            add_entry(single_rev, h, orig, "hangul", r)

    # 6. 合字词库 (2~3字 -> 1字，反向为 1合字 -> 原词组)
    comp_d = json.loads((EXPORT / "compound_dictionary.json").read_text(encoding="utf-8"))
    for orig_phrase, target_ch in comp_d.items():
        add_entry(compound_rev, target_ch, orig_phrase, "compound", 1)

    # 7. 分级拆字词库 (1字 -> 2~3字，反向为 拆字串 -> 原字)
    split_d = json.loads((EXPORT / "split_dictionary.json").read_text(encoding="utf-8"))
    for orig, sp in split_d.get("pure", {}).items():
        add_entry(phrase_rev, sp, orig, "split_pure", 1)
    for orig, sp in split_d.get("radical", {}).items():
        add_entry(phrase_rev, sp, orig, "split_radical", 1)

    # 8. 谐音梗 / 空耳 / 数字 / 单字音译（所有含大写字母的键统一补齐小写别名，含 W星/栓Q/OK吗）
    pun_d = json.loads((EXPORT / "pun_dictionary.json").read_text(encoding="utf-8"))
    for cat in ("chinglish", "num", "slang"):
        for orig, targets in pun_d.get(cat, {}).items():
            for r, t in enumerate(targets, 1):
                bucket = single_rev if len(t) == 1 else phrase_rev
                add_entry(bucket, t, orig, f"pun_{cat}", r)
                lowered = t.lower()
                if lowered != t:
                    add_entry(bucket, lowered, orig, f"pun_{cat}", r)
    for orig, targets in pun_d.get("char_phonetic", {}).items():
        for r, t in enumerate(targets, 1):
            add_entry(single_rev, t, orig, "pun_char", r)

    # 9. 拼音首字母短语缩写 (phrase -> abbrev，反向 abbrev -> 原词组)
    ab_d = json.loads((EXPORT / "abbrev_dictionary.json").read_text(encoding="utf-8"))
    for orig, code in ab_d.get("phrase", {}).items():
        add_entry(phrase_rev, code, orig, "abbrev", 1)

    # 10. 象形 Emoji（按去 FE0F 后码点数严格分桶：单码点 Emoji 归 single，多码点/ZWJ/叠 Emoji 归 phrase）
    em_d = json.loads((EXPORT / "emoji_dictionary.json").read_text(encoding="utf-8"))
    for cat in ("phrase", "char"):
        layer = f"emoji_{cat}"
        for orig, ems in em_d.get(cat, {}).items():
            for r, em in enumerate(ems, 1):
                bare = em.replace("\ufe0f", "")
                bucket = single_rev if len(bare) == 1 else phrase_rev
                add_entry(bucket, em, orig, layer, r)
                if bare != em:
                    add_entry(bucket, bare, orig, layer, r)

    def _single_sort_key(x: dict) -> tuple:
        layer = x["layer"]
        freq_val = x["freq"]
        rank_val = x["rank"]
        # main + ext 归为第一梯队，按字频加权综合得分排序（避免低频 rank=1/2 反超超高频 rank=2/3）
        if layer in ("main", "ext"):
            mult = 1.0 if rank_val == 1 else (0.7 if rank_val == 2 else 0.5)
            bonus = (15 if rank_val == 1 else (5 if rank_val == 2 else 0)) + (5 if layer == "main" else 0)
            return (0, -(freq_val * mult + bonus), rank_val, x["orig"])
        # wide_variants 列表顺序非首选权重，按频率降序优先
        if layer == "wide_variants":
            return (1, -freq_val, rank_val, x["orig"])
        avg_freq = freq_val / max(len(x["orig"]), 1)
        return (LAYER_PRIORITY.get(layer, 99), rank_val, -avg_freq, len(x["orig"]), x["orig"])

    def _phrase_sort_key(x: dict) -> tuple:
        # 词组使用平均字频，避免长词简单相加压过核心短词（如 红苹果 压过 苹果）
        avg_freq = x["freq"] / max(len(x["orig"]), 1)
        return (LAYER_PRIORITY.get(x["layer"], 99), x["rank"], -avg_freq, len(x["orig"]), x["orig"])

    def sort_bucket(b: dict[str, list[dict]], key_fn) -> dict[str, list[dict]]:
        return {k: sorted(b[k], key=key_fn) for k in sorted(b)}

    result = {
        "schema_version": "1.1",
        "license": "GPL-3.0-or-later",
        "layer_priority": LAYER_PRIORITY,
        "decoding_profiles": {
            "safe_default_layers": list(SAFE_DEFAULT_LAYERS),
            "opt_in_layers": list(OPT_IN_LAYERS),
            "recommended_bucket_order": ["single", "phrase", "compound"],
            "notes": (
                "默认安全破译请仅启用 safe_default_layers（main/ext/wide_variants/kana/hangul），"
                "避免误伤正常中文词组、数字与英文；当 single 与 compound 同键冲突（如 恏/㤫/㿢）时优先 single。"
            ),
        },
        "stats": {
            "single_keys": len(single_rev),
            "phrase_keys": len(phrase_rev),
            "compound_keys": len(compound_rev),
        },
        "single": sort_bucket(single_rev, _single_sort_key),
        "phrase": sort_bucket(phrase_rev, _phrase_sort_key),
        "compound": sort_bucket(compound_rev, _phrase_sort_key),
    }

    (EXPORT / "reverse_index.json").write_text(
        json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return result


def _count_tsv_rows(path: Path) -> int:
    return sum(
        1
        for ln in path.read_text(encoding="utf-8").splitlines()
        if ln and not ln.startswith("#")
    )


def _count_tsv_mappings(path: Path) -> int:
    total = 0
    for ln in path.read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        parts = ln.split("\t")
        if len(parts) >= 2:
            total += len([tok for tok in parts[1].split(" ") if tok])
    return total


def _count_rime_entries(path: Path) -> int:
    lines = path.read_text(encoding="utf-8").splitlines()
    start = lines.index("...") + 1
    return sum(1 for ln in lines[start:] if ln and not ln.startswith("#"))


def build_manifest(rev_stats: dict, ime_counts: tuple[int, int]) -> dict:
    """生成机器可读总目录 export/manifest.json（含路径、方向、条数与 SHA-256）。"""
    def file_meta(rel: str) -> dict:
        p = ROOT / rel
        return {
            "path": rel,
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        }

    dictionaries = [
        {
            "id": "main",
            "name": "主词库（GB2312 一级字一对一）",
            "direction": "1->1",
            "entries": _count_tsv_rows(ROOT / "own_dictionary.tsv"),
            "mappings": _count_tsv_rows(ROOT / "own_dictionary_sources.tsv"),
            "tsv": file_meta("own_dictionary.tsv"),
            "sources": file_meta("own_dictionary_sources.tsv"),
            "json": file_meta("export/dictionary.json"),
            "notes": "核心交付；仅覆盖 GB2312 一级字，方向严格一级->生僻，Windows 默认字体可显示",
        },
        {
            "id": "ext",
            "name": "现代高频非一级字扩展词库",
            "direction": "1->1",
            "entries": _count_tsv_rows(ROOT / "own_dictionary_ext.tsv"),
            "mappings": _count_tsv_rows(ROOT / "own_dictionary_ext_sources.tsv"),
            "tsv": file_meta("own_dictionary_ext.tsv"),
            "sources": file_meta("own_dictionary_ext_sources.tsv"),
            "json": file_meta("export/dictionary_ext.json"),
            "notes": "补齐现代高频非一级简体字（如 嗯、囧、怼、喵、嗨、靓、飙 等）",
        },
        {
            "id": "wide_variants",
            "name": "宽召回官方异体 / 部首 / 兼容字对照表",
            "direction": "wide_recall",
            "entries": _count_tsv_rows(ROOT / "wide_variants.tsv"),
            "mappings": _count_tsv_mappings(ROOT / "wide_variants.tsv"),
            "tsv": file_meta("wide_variants.tsv"),
            "json": file_meta("export/wide_variants.json"),
            "notes": "专供下游破译还原提升召回；仅含 Unihan 变体、confusables 与 Unicode NFKC 部首/兼容等价",
        },
        {
            "id": "hangul",
            "name": "韩文谚文形近词库",
            "direction": "1->1",
            "entries": _count_tsv_rows(ROOT / "hangul_dictionary.tsv"),
            "mappings": _count_tsv_mappings(ROOT / "hangul_dictionary.tsv"),
            "tsv": file_meta("hangul_dictionary.tsv"),
            "json": file_meta("export/hangul_dictionary.json"),
            "notes": "Noto Sans CJK IoU>=0.40；需韩文字体回退环境（浏览器/移动端/Malgun Gothic）",
        },
        {
            "id": "split",
            "name": "分级拆字词库（CHISE IDS）",
            "direction": "1->N",
            "entries": _count_tsv_rows(ROOT / "split_dictionary.tsv"),
            "mappings": _count_tsv_rows(ROOT / "split_dictionary.tsv"),
            "tsv": file_meta("split_dictionary.tsv"),
            "json": file_meta("export/split_dictionary.json"),
            "notes": "pure（纯一级独立字，如 好->女子）与 radical（含可读偏旁，如 休->亻木）两级",
        },
        {
            "id": "compound",
            "name": "合字词库（CHISE IDS）",
            "direction": "N->1",
            "entries": _count_tsv_rows(ROOT / "compound_dictionary.tsv"),
            "mappings": _count_tsv_rows(ROOT / "compound_dictionary.tsv"),
            "tsv": file_meta("compound_dictionary.tsv"),
            "json": file_meta("export/compound_dictionary.json"),
            "notes": "2~3 字合并为单合体字（如 不好->孬、不要->嫑、不用->甭、火火火->焱）",
        },
        {
            "id": "kana",
            "name": "和风假名风格词库",
            "direction": "1->1",
            "entries": _count_tsv_rows(ROOT / "kana_dictionary.tsv"),
            "mappings": _count_tsv_mappings(ROOT / "kana_dictionary.tsv"),
            "tsv": file_meta("kana_dictionary.tsv"),
            "json": file_meta("export/kana_dictionary.json"),
            "notes": "日语助词直通（的->の）、草书借形（好->ぬ）与万叶假名正统字源",
        },
        {
            "id": "emoji",
            "name": "象形 Emoji 词库（Unicode CLDR）",
            "direction": "phrase+1->emoji",
            "entries": _count_tsv_rows(ROOT / "emoji_dictionary.tsv"),
            "mappings": _count_tsv_mappings(ROOT / "emoji_dictionary.tsv"),
            "tsv": file_meta("emoji_dictionary.tsv"),
            "json": file_meta("export/emoji_dictionary.json"),
            "notes": "基于 Unicode CLDR zh.xml 官方中文标注，叠词如 星星->⭐⭐",
        },
        {
            "id": "pun",
            "name": "谐音梗 / 中英空耳 / 数字密码词库",
            "direction": "phrase+1->pun",
            "entries": _count_tsv_rows(ROOT / "pun_dictionary.tsv"),
            "mappings": _count_tsv_mappings(ROOT / "pun_dictionary.tsv"),
            "tsv": file_meta("pun_dictionary.tsv"),
            "json": file_meta("export/pun_dictionary.json"),
            "notes": "含中英空耳（大步流星->W星、看看你的->cancanneed）、口语谐音、数字密码与 Unihan 单字音译",
        },
        {
            "id": "abbrev",
            "name": "拼音首字母黑话缩写词库",
            "direction": "phrase+1->initial",
            "entries": _count_tsv_rows(ROOT / "abbrev_dictionary.tsv"),
            "mappings": _count_tsv_rows(ROOT / "abbrev_dictionary.tsv"),
            "tsv": file_meta("abbrev_dictionary.tsv"),
            "json": file_meta("export/abbrev_dictionary.json"),
            "notes": "Unihan 核验词组缩写（笑死我了->xswl、永远的神->yyds）+ 全量 3755 一级字首字母表",
        },
    ]

    exports = [
        {
            "id": "reverse_index",
            "name": "全词库分层反向索引（破译/还原专用）",
            "direction": "reverse_index",
            "stats": rev_stats,
            "file": file_meta("export/reverse_index.json"),
        },
        {
            "id": "opencc",
            "name": "OpenCC 文本词典",
            "direction": "ime",
            "entries": _count_tsv_rows(EXPORT / "opencc_dict.txt"),
            "file": file_meta("export/opencc_dict.txt"),
        },
        {
            "id": "rime",
            "name": "Rime 输入法词典",
            "direction": "ime",
            "entries": _count_rime_entries(EXPORT / "zang_ai_sans.dict.yaml"),
            "file": file_meta("export/zang_ai_sans.dict.yaml"),
        },
        {
            "id": "sogou",
            "name": "搜狗拼音自定义短语",
            "direction": "ime",
            "entries": ime_counts[0],
            "file": file_meta("export/sogou_phrases.ini"),
        },
        {
            "id": "baidu",
            "name": "百度输入法自定义短语",
            "direction": "ime",
            "entries": ime_counts[1],
            "file": file_meta("export/baidu_phrases.txt"),
        },
        {
            "id": "preview",
            "name": "纯本地离线 HTML 交互工坊",
            "direction": "tool",
            "file": file_meta("export/preview.html"),
        },
    ]

    manifest = {
        "schema_version": "1.1",
        "project": "zang-ai-sans",
        "version": MANIFEST_VERSION,
        "license": "GPL-3.0-or-later",
        "repository": "https://github.com/vusiif/zang-ai-sans",
        "style_layer_isolation": True,
        "license_file": file_meta("LICENSE"),
        "provenance": file_meta("data/provenance.json"),
        "notice": file_meta("NOTICE.txt"),
        "trad_to_simp": file_meta("data/trad_to_simp.tsv"),
        "dictionaries": dictionaries,
        "exports": exports,
    }

    (EXPORT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return manifest


def main() -> None:
    freq = load_freq()
    ime_counts = build_ime_exports()
    rev = build_reverse_index(freq)
    manifest = build_manifest(rev["stats"], ime_counts)
    print(f"export/sogou_phrases.ini : {ime_counts[0]} 条")
    print(f"export/baidu_phrases.txt : {ime_counts[1]} 条")
    print(
        f"export/reverse_index.json: single={rev['stats']['single_keys']}, "
        f"phrase={rev['stats']['phrase_keys']}, compound={rev['stats']['compound_keys']}"
    )
    print(
        f"export/manifest.json     : {len(manifest['dictionaries'])} dictionaries, "
        f"{len(manifest['exports'])} exports (v{manifest['version']})"
    )


if __name__ == "__main__":
    main()
