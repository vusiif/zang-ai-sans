#!/usr/bin/env python3
"""词库格式校验（mars.md 第四节第 6 条）。

用法:
    python scripts/validate_dictionary.py [词库路径] [--sources 来源表路径]
默认校验 own_dictionary.tsv；草稿期用 draft_dictionary.tsv --sources draft_sources.tsv

检查项:
  1. UTF-8 无 BOM
  2. 每行恰为 两列：原字<TAB>写法1 写法2…，写法 1–3 个、空格分隔
  3. 原字为单字符、在一级字清单内、不重复
  4. 写法为单字符、非私用区/代理区、与原字不同、不在一级字清单（生僻方向）
  5. 同一写法对应的原字数 <= 3
  6. 来源表：每个 (原字, 写法) 都有记录，且为 4 列
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.rarity import (  # noqa: E402
    SEMANTIC_INVERSION_PAIRS,
    homoglyph_orig_collision,
    is_homoglyph,
    is_l2_order_valid,
    is_nfc_stable,
    is_noto_missing,
    is_vulgar,
    load_top_freq_origs,
    other_orig_trad_targets,
)

_PPA = ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))
MAX_REUSE = 3
TOP_FREQ_EXCLUSIVE = 500


def _load_chars(name: str) -> set[str]:
    path = ROOT / name
    if not path.exists():
        return set()
    return {ln for ln in path.read_text(encoding="utf-8").splitlines() if ln}


def _load_peer_dict(path: Path) -> tuple[set[str], list[tuple[str, str]]]:
    """读取兄弟词库（如 own_dictionary_ext.tsv）的原字集与全部映射对，用于跨库互斥与复用检查。"""
    origs: set[str] = set()
    pairs: list[tuple[str, str]] = []
    if not path.exists():
        return origs, pairs
    for ln in path.read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        fields = ln.split("\t")
        if len(fields) == 2:
            o, ws = fields
            origs.add(o)
            for w in ws.split(" "):
                if w:
                    pairs.append((o, w))
    return origs, pairs


def main() -> int:
    argv = sys.argv[1:]
    dict_path = Path(argv[0]) if argv and not argv[0].startswith("--") \
        else ROOT / "own_dictionary.tsv"
    src_path: Path | None = None
    if "--sources" in argv:
        src_path = Path(argv[argv.index("--sources") + 1])

    if not dict_path.exists():
        print(f"文件不存在: {dict_path}")
        return 1
    raw = dict_path.read_bytes()
    errors: list[str] = []
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append("文件带 UTF-8 BOM")
    if b"\r" in raw:
        errors.append("文件含 CR/CRLF 换行（要求纯 LF）")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        print(f"非 UTF-8 编码: {e}")
        return 1

    level1 = _load_chars("chars_level1.txt")
    level2 = _load_chars("chars_level2.txt")
    is_main_dict = dict_path.resolve() == (ROOT / "own_dictionary.tsv").resolve()
    ext_origs, ext_pairs = (
        _load_peer_dict(ROOT / "own_dictionary_ext.tsv")
        if is_main_dict
        else (set(), [])
    )
    all_core_origs = level1 | ext_origs

    seen_at: dict[str, int] = {}
    entries: list[tuple[str, str]] = []
    orig_writings: dict[str, list[str]] = {}
    owners: dict[str, list[str]] = {}
    combined_owners: dict[str, list[str]] = {}
    for eo, ew in ext_pairs:
        combined_owners.setdefault(ew, []).append(f"{eo}(ext)")
    wc_dist: Counter[int] = Counter()
    n_lines = 0

    for lineno, line in enumerate(text.splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        n_lines += 1
        fields = line.split("\t")
        if len(fields) != 2:
            errors.append(f"L{lineno}: 应为 2 列，实际 {len(fields)} 列: {line[:40]!r}")
            continue
        orig, writings = fields
        if len(orig) != 1:
            errors.append(f"L{lineno}: 原字不是单字符: {orig!r}")
            continue
        if orig not in level1:
            errors.append(f"L{lineno}: 原字不在一级字清单: {orig}")
        if orig in seen_at:
            errors.append(f"L{lineno}: 原字重复: {orig}（首次 L{seen_at[orig]}）")
        seen_at[orig] = lineno

        ws = writings.split(" ")
        if not 1 <= len(ws) <= 3:
            errors.append(f"L{lineno}: 写法数量应为 1–3，实际 {len(ws)}")
        if len(set(ws)) != len(ws):
            errors.append(f"L{lineno}: 行内写法重复: {ws}")
        if level2 and not is_l2_order_valid(ws):
            errors.append(f"L{lineno}: 二级字排在区外写法前（应区外优先）: {orig}-> {' '.join(ws)}")
        for w in ws:
            if len(w) != 1:
                errors.append(f"L{lineno}: 写法不是单字符: {w!r}")
                continue
            cp = ord(w)
            if w == orig:
                errors.append(f"L{lineno}: 写法与原字相同: {w}")
            if is_homoglyph(orig, w):
                errors.append(f"L{lineno}: 写法与原字视觉同形: {orig}->{w} (U+{cp:04X})")
            else:
                h_col = homoglyph_orig_collision(orig, w, all_core_origs)
                if h_col is not None:
                    errors.append(
                        f"L{lineno}: 写法与另一常用原字视觉同形: {orig}->{w} (U+{cp:04X} ≈ {h_col})"
                    )
            trad_hits = other_orig_trad_targets(orig, w, all_core_origs)
            if trad_hits:
                errors.append(
                    f"L{lineno}: 写法为另一常用原字的繁体: {orig}->{w} (简体={''.join(trad_hits)})"
                )
            if is_vulgar(w):
                errors.append(f"L{lineno}: 写法命中粗俗/不雅字黑名单: {orig}->{w}")
            if is_noto_missing(w):
                errors.append(f"L{lineno}: 写法在 Noto Sans CJK 缺失字形（易豆腐块）: {orig}->{w} (U+{cp:04X})")
            if not is_nfc_stable(w):
                errors.append(
                    f"L{lineno}: 写法非 NFC 规范形式: {orig}->{w} (U+{cp:04X} -> {unicodedata.normalize('NFC', w)})"
                )
            if (orig, w) in SEMANTIC_INVERSION_PAIRS:
                errors.append(f"L{lineno}: 语义反转写法: {orig}->{w}")
            if 0xD800 <= cp <= 0xDFFF or any(lo <= cp <= hi for lo, hi in _PPA):
                errors.append(f"L{lineno}: 写法为代理区/私用区: U+{cp:04X}")
            if w in level1:
                errors.append(f"L{lineno}: 写法是一级字（方向错误）: {orig}->{w}")
            if w in ext_origs:
                errors.append(f"L{lineno}: 写法与扩展词库原字冲突: {orig}->{w}")
            entries.append((orig, w))
            owners.setdefault(w, []).append(orig)
            combined_owners.setdefault(w, []).append(orig)
        orig_writings[orig] = ws
        wc_dist[len(ws)] += 1

    for w, os_ in sorted(owners.items()):
        if len(os_) > MAX_REUSE:
            errors.append(f"写法 {w} 被 {len(os_)} 个原字共用（上限 {MAX_REUSE}）: "
                          f"{''.join(os_)}")
    if is_main_dict and ext_pairs:
        for w, os_ in sorted(combined_owners.items()):
            if len(os_) > MAX_REUSE and len(owners.get(w, ())) <= MAX_REUSE:
                errors.append(
                    f"跨库写法 {w} 在主/扩展词库合计被 {len(os_)} 个原字共用（上限 {MAX_REUSE}）: "
                    f"{', '.join(os_)}"
                )

    if is_main_dict:
        top_origs = load_top_freq_origs(TOP_FREQ_EXCLUSIVE, set(orig_writings))
        for top_o in top_origs:
            ws_top = orig_writings.get(top_o)
            if not ws_top:
                continue
            first_w = ws_top[0]
            others = [
                o for o in combined_owners.get(first_w, ())
                if o != top_o
            ]
            if others:
                errors.append(
                    f"前 {TOP_FREQ_EXCLUSIVE} 高频字首写法被共用: "
                    f"{top_o}->{first_w} 同时被 {', '.join(others)} 使用"
                )

    type_dist: Counter[str] = Counter()
    if src_path is not None:
        if not src_path.exists():
            errors.append(f"来源表不存在: {src_path}")
        else:
            src_pairs: set[tuple[str, str]] = set()
            for line in src_path.read_text(encoding="utf-8").splitlines():
                if not line or line.startswith("#"):
                    continue
                f = line.split("\t")
                if len(f) != 4:
                    errors.append(f"来源表应为 4 列: {line[:40]!r}")
                    continue
                src_pairs.add((f[0], f[1]))
                type_dist[f[2]] += 1
            for e in entries:
                if e not in src_pairs:
                    errors.append(f"来源缺失: {e[0]}->{e[1]}")
            extra = src_pairs - set(entries)
            for e in sorted(extra):
                errors.append(f"来源表多余记录: {e[0]}->{e[1]}")

    # ---- 报告 ----
    covered = len(seen_at)
    total = len(_load_chars("chars_level1.txt"))
    print("=" * 60)
    print(f"词库: {dict_path}")
    print(f"条数（原字行数）: {n_lines}")
    print(f"写法总数: {len(entries)}")
    print(f"覆盖原字: {covered}/{total}  跳过: {total - covered}")
    print("每字写法数分布: " +
          "  ".join(f"{k}个:{wc_dist[k]}" for k in sorted(wc_dist)))
    reuse_hist = Counter(len(v) for v in owners.values())
    print("写法复用分布: " +
          "  ".join(f"被{k}字共用:{v}" for k, v in sorted(reuse_hist.items())))
    if type_dist:
        print("来源类型分布: " +
              "  ".join(f"{k}={v}" for k, v in sorted(type_dist.items())))
    if level1 and level2:
        in2 = sum(1 for w in owners if w in level2)
        out = sum(1 for w in owners if w not in level1 and w not in level2)
        print(f"写法生僻分级: 区外 {out} 种 / 二级字 {in2} 种")
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条（最多列 30 条）:")
        for e in errors[:30]:
            print("  ✗", e)
        print("=" * 60)
        return 1
    print("✓ 全部检查通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
