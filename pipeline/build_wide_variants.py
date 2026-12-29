# SPDX-License-Identifier: GPL-3.0-or-later
"""构建宽召回官方异体字/部首/兼容等价表（wide_variants.tsv），用于解码与归一化。

定位:
  - 面向下游 GPL 项目（如火星文解码/文本归一化）的高召回对照表，
    收录所有权威官方标准中可作为火星文写法的单字变体（方向严格为：GB2312 一级字 -> 非一级字变体）。

权威官方数据源（全部本地已就绪）:
  1. Unicode Unihan 18.0.0（data/raw/Unihan/Unihan_Variants.txt）：
     - pipeline.unihan_io.load_variants()：kTraditionalVariant / kZVariant / kSemanticVariant
     - 直接解析补充字段：kSpecializedSemanticVariant / kSimplifiedVariant /
       kJapaneseOldVariant / kJapaneseNewVariant / kSpoofingVariant
  2. Unicode confusables.txt（pipeline.dim_variants.load_confusables()，单对单映射）
  3. Unicode 标准 NFKC 等价（Python 标准库 unicodedata.normalize("NFKC", ch)），覆盖：
     - 康熙部首（U+2F00..U+2FDF）
     - CJK 部首补充（U+2E80..U+2EFF）
     - CJK 兼容汉字（U+F900..U+FAFF）与 CJK 兼容汉字补充（U+2F800..U+2FA1F）
     - 带圈/带框/训读等 CJK 兼容形式（排除 ASCII，仅保留 NFKC 归一化为单个一级字的字符）

过滤规则:
  - 目标范围：全部 3755 个 GB2312 一级字（按 char_freq.tsv 降序、同频按码位升序排列）。
  - 每个变体必须为单字符、v != 原字、非代理区/私用区/控制或空白字符、且不在 chars_level1.txt 中。

输出:
  - wide_variants.tsv          （原字<TAB>变体集合(空格分隔)<TAB>来源类别集合(逗号分隔)<TAB>数据来源）
  - export/wide_variants.json  （{"原字": ["变体1", "变体2", ...]}）
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from . import dim_variants, rarity, unihan_io

ROOT = Path(__file__).resolve().parents[1]
LEVEL1_PATH = ROOT / "chars_level1.txt"
FREQ_PATH = ROOT / "char_freq.tsv"
PROVENANCE_PATH = ROOT / "data" / "provenance.json"
UNIHAN_VARIANTS_PATH = unihan_io.UNIHAN_DIR / "Unihan_Variants.txt"
OUT_TSV = ROOT / "wide_variants.tsv"
OUT_JSON = ROOT / "export" / "wide_variants.json"

_U_TOKEN = re.compile(r"U\+([0-9A-Fa-f]{4,6})")
_ANNOTATION = re.compile(r"<[^>]*>")

_EXTRA_UNIHAN_FIELDS: dict[str, str] = {
    "kSpecializedSemanticVariant": "unihan_specialized_semantic",
    "kSimplifiedVariant": "unihan_simplified",
    "kJapaneseOldVariant": "unihan_jp_old",
    "kJapaneseNewVariant": "unihan_jp_new",
    "kSpoofingVariant": "unihan_spoofing",
}

_PUA_RANGES = (
    (0xE000, 0xF8FF),
    (0xF0000, 0xFFFFD),
    (0x100000, 0x10FFFD),
)

# 排除非 CJK 假名/注音/笔画（防止破译时误伤日文片假名、注音文本）
_NON_CJK_SCRIPT_RANGES = (
    (0x3040, 0x30FF),   # 平假名 / 片假名
    (0x3100, 0x312F),   # 注音符号
    (0x31A0, 0x31EF),   # 注音扩展 / CJK 笔画
    (0x31F0, 0x31FF),   # 片假名音标扩展
    (0xFF65, 0xFF9F),   # 半角片假名
)

# 固定 NFKC 标签版本，避免不同 Python 版本 unicodedata.unidata_version 造成跨环境文本漂移
NFKC_LABEL = "Unicode NFKC"

# 来源类别固定输出顺序
CATEGORY_ORDER: tuple[str, ...] = (
    "unihan_traditional",
    "unihan_z",
    "unihan_semantic",
    "unihan_specialized_semantic",
    "unihan_simplified",
    "unihan_jp_old",
    "unihan_jp_new",
    "unihan_spoofing",
    "confusable",
    "nfkc_kangxi",
    "nfkc_radicals_supp",
    "nfkc_cjk_compat",
    "nfkc_cjk_compat_supp",
    "nfkc_enclosed_cjk",
    "nfkc_other_cjk",
)


def _unihan_version() -> str:
    if PROVENANCE_PATH.exists():
        prov = json.loads(PROVENANCE_PATH.read_text(encoding="utf-8"))
        for rec in prov.get("sources", []):
            if rec.get("id") == "unihan":
                ver = str(rec.get("version", ""))
                return ver.split("（", 1)[0].strip() or "18.0.0"
    return "18.0.0"


def _is_valid_variant(
    orig: str,
    ch: str,
    l1_set: set[str],
    ext_origs: set[str],
    all_core_origs: set[str],
) -> bool:
    if len(ch) != 1 or ch == orig or ch in l1_set or ch in ext_origs:
        return False
    cp = ord(ch)
    if 0xD800 <= cp <= 0xDFFF:
        return False
    if any(lo <= cp <= hi for lo, hi in _PUA_RANGES):
        return False
    if any(lo <= cp <= hi for lo, hi in _NON_CJK_SCRIPT_RANGES):
        return False
    cat = unicodedata.category(ch)
    if cat in ("Cc", "Cf", "Cs", "Co") or cat[0] == "Z":
        return False
    # 拒绝 NFKC 归一化落入「另一核心原字」的康熙部首/兼容字（如 日→⽈[曰]、土→⼠[士]）
    nfkc = unicodedata.normalize("NFKC", ch)
    if len(nfkc) == 1 and nfkc != ch and nfkc in all_core_origs and nfkc != orig:
        return False
    # 拒绝落入「另一核心原字标准繁体」的宽口径误映射（如 完→煙、硬→應、揭→結、翔→詳）
    if rarity.other_orig_trad_targets(orig, ch, all_core_origs):
        return False
    return True


def _load_level1() -> list[str]:
    return [
        ln for ln in LEVEL1_PATH.read_text(encoding="utf-8").splitlines() if ln
    ]


def _load_freq() -> dict[str, int]:
    freq: dict[str, int] = {}
    if not FREQ_PATH.exists():
        return freq
    for ln in FREQ_PATH.read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        parts = ln.split("\t")
        if len(parts) == 2:
            freq[parts[0]] = int(parts[1])
    return freq


def _load_extra_unihan_variants(
    l1_set: set[str],
) -> dict[str, dict[str, list[str]]]:
    """直接读取 Unihan_Variants.txt 中的补充变体字段。"""
    out: dict[str, dict[str, list[str]]] = {}
    if not UNIHAN_VARIANTS_PATH.exists():
        return out
    with open(UNIHAN_VARIANTS_PATH, encoding="utf-8") as f:
        for line in f:
            if not line or line.startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3 or not parts[0].startswith("U+"):
                continue
            cat = _EXTRA_UNIHAN_FIELDS.get(parts[1])
            if cat is None:
                continue
            try:
                src = chr(int(parts[0][2:], 16))
            except (ValueError, OverflowError):
                continue
            if src not in l1_set:
                continue
            cleaned = _ANNOTATION.sub("", parts[2])
            bucket = out.setdefault(src, {}).setdefault(cat, [])
            for tok in _U_TOKEN.findall(cleaned):
                try:
                    ch = chr(int(tok, 16))
                except (ValueError, OverflowError):
                    continue
                if ch not in bucket:
                    bucket.append(ch)
    return out


def _nfkc_category(cp: int) -> str:
    if 0x2F00 <= cp <= 0x2FDF:
        return "nfkc_kangxi"
    if 0x2E80 <= cp <= 0x2EFF:
        return "nfkc_radicals_supp"
    if 0xF900 <= cp <= 0xFAFF:
        return "nfkc_cjk_compat"
    if 0x2F800 <= cp <= 0x2FA1F:
        return "nfkc_cjk_compat_supp"
    if (0x3200 <= cp <= 0x32FF) or (0x1F200 <= cp <= 0x1F2FF):
        return "nfkc_enclosed_cjk"
    return "nfkc_other_cjk"


def _collect_nfkc_variants(
    l1_set: set[str],
) -> dict[str, dict[str, list[str]]]:
    """扫描非 ASCII Unicode 码位，收集 NFKC 归一化为单个一级字的兼容/部首/带框变体。"""
    out: dict[str, dict[str, list[str]]] = {}
    for cp in range(0x0080, 0x110000):
        if 0xD800 <= cp <= 0xDFFF:
            continue
        if any(lo <= cp <= hi for lo, hi in _PUA_RANGES):
            continue
        ch = chr(cp)
        if ch in l1_set:
            continue
        norm = unicodedata.normalize("NFKC", ch)
        if len(norm) == 1 and norm in l1_set and norm != ch:
            cat = _nfkc_category(cp)
            out.setdefault(norm, {}).setdefault(cat, []).append(ch)
    return out


def _format_sources(cats: list[str], unihan_ver: str) -> str:
    sources: list[str] = []
    if any(c.startswith("unihan_") for c in cats):
        sources.append(f"Unihan {unihan_ver}")
    if "confusable" in cats:
        sources.append("Unicode confusables.txt")
    if any(c.startswith("nfkc_") for c in cats):
        sources.append(NFKC_LABEL)
    return "; ".join(sources)


def main() -> None:
    l1_list = _load_level1()
    l1_set = set(l1_list)
    ext_origs = {c for c in rarity.ALL_CORE_ORIGS if c not in l1_set}
    all_core_origs = l1_set | ext_origs
    freq = _load_freq()
    unihan_ver = _unihan_version()

    base_unihan = unihan_io.load_variants()
    extra_unihan = _load_extra_unihan_variants(l1_set)
    confusables = dim_variants.load_confusables()
    nfkc_map = _collect_nfkc_variants(l1_set)

    ordered_chars = sorted(l1_list, key=lambda ch: (-freq.get(ch, 0), ord(ch)))

    rows: list[str] = []
    export_map: dict[str, list[str]] = {}
    cat_pair_counts: Counter[str] = Counter()
    cat_orig_counts: Counter[str] = Counter()
    total_variants = 0

    for orig in ordered_chars:
        per_cat: dict[str, list[str]] = {}

        # 1) Unihan base (load_variants)
        u_rec = base_unihan.get(orig, {})
        for key, cat in (
            ("traditional", "unihan_traditional"),
            ("z", "unihan_z"),
            ("semantic", "unihan_semantic"),
        ):
            vals = [
                v for v in u_rec.get(key, [])
                if _is_valid_variant(orig, v, l1_set, ext_origs, all_core_origs)
            ]
            if vals:
                per_cat[cat] = vals

        # 2) Unihan extra fields
        for cat, vals in extra_unihan.get(orig, {}).items():
            valid = [
                v for v in vals
                if _is_valid_variant(orig, v, l1_set, ext_origs, all_core_origs)
            ]
            if valid:
                per_cat[cat] = valid

        # 3) Unicode confusables.txt
        c_vals = [
            v for v in confusables.get(orig, [])
            if _is_valid_variant(orig, v, l1_set, ext_origs, all_core_origs)
        ]
        if c_vals:
            per_cat["confusable"] = c_vals

        # 4) Unicode NFKC
        for cat, vals in nfkc_map.get(orig, {}).items():
            valid = [
                v for v in vals
                if _is_valid_variant(orig, v, l1_set, ext_origs, all_core_origs)
            ]
            if valid:
                per_cat[cat] = valid

        if not per_cat:
            continue

        variants: list[str] = []
        seen_v: set[str] = set()
        cats_present: list[str] = []
        for cat in CATEGORY_ORDER:
            vals = per_cat.get(cat)
            if not vals:
                continue
            cats_present.append(cat)
            cat_orig_counts[cat] += 1
            cat_pair_counts[cat] += len(vals)
            for v in vals:
                if v not in seen_v:
                    seen_v.add(v)
                    variants.append(v)

        if not variants:
            continue

        src_str = _format_sources(cats_present, unihan_ver)
        rows.append(
            "\t".join((orig, " ".join(variants), ",".join(cats_present), src_str))
        )
        export_map[orig] = variants
        total_variants += len(variants)

    header = [
        "# wide_variants.tsv —— 宽召回官方异体字/部首/兼容等价表（GPL-3.0-or-later）",
        "# 用途：面向下游解码与文本归一化的高召回对照表（方向严格为 GB2312 一级字 -> 非一级字官方变体）",
        f"# 官方数据源：Unihan {unihan_ver} (Unihan_Variants.txt)、Unicode confusables.txt、{NFKC_LABEL}",
        "# columns: 原字<TAB>变体集合(空格分隔)<TAB>来源类别集合(逗号分隔)<TAB>数据来源",
    ]
    OUT_TSV.write_text(
        "\n".join(header + rows) + "\n", encoding="utf-8", newline="\n"
    )

    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(
        json.dumps(export_map, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    print(
        f"wide_variants.tsv: origs={len(rows)}/{len(l1_list)}  "
        f"total_unique_variants={total_variants}  "
        f"avg_per_orig={total_variants / len(rows):.2f}"
    )
    for cat in CATEGORY_ORDER:
        if cat_orig_counts[cat]:
            print(f"  {cat:28s}: origs={cat_orig_counts[cat]:4d}  pairs={cat_pair_counts[cat]:4d}")


if __name__ == "__main__":
    main()
