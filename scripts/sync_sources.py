#!/usr/bin/env python3
"""根据 own_dictionary.tsv 与 candidates/*.tsv 同步更新 own_dictionary_sources.tsv。

规则:
  - 已在旧 own_dictionary_sources.tsv 中存在的 (原字, 写法) 保持原记录不变；
  - 新增的 (原字, 写法) 按维度优先级从 candidates/*.tsv 自动匹配来源类型与数据出处；
  - 输出顺序严格与 own_dictionary.tsv 保持一致，UTF-8 无 BOM。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DICT_PATH = ROOT / "own_dictionary.tsv"
SRC_PATH = ROOT / "own_dictionary_sources.tsv"
CAND_DIR = ROOT / "candidates"

HEADER = [
    "# own_dictionary_sources.tsv —— 每个写法的来源",
    "# columns: 原字<TAB>写法<TAB>来源类型<TAB>数据来源及版本",
]

# 候选文件到来源类型与优先级（数字越小优先级越高）
FILE_SPEC = {
    "variants.tsv": (0, None),        # 来源类型统一为 "异体"
    "ids.tsv": (1, "subtype"),        # 来源类型取子类 "加偏旁" / "换偏旁"
    "visual.tsv": (2, "形近"),
    "visual_symbols.tsv": (3, "形近"),
    "homophones.tsv": (4, "谐音"),
}


def load_existing_sources() -> dict[tuple[str, str], tuple[str, str]]:
    out: dict[tuple[str, str], tuple[str, str]] = {}
    if not SRC_PATH.exists():
        return out
    for ln in SRC_PATH.read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        f = ln.split("\t")
        if len(f) == 4:
            out[(f[0], f[1])] = (f[2], f[3])
    return out


def load_candidate_sources() -> dict[tuple[str, str], tuple[int, float, str, str]]:
    """返回 (orig, w) -> (priority, score, src_type, source_str)。"""
    best: dict[tuple[str, str], tuple[int, float, str, str]] = {}
    for fname, (prio, kind) in FILE_SPEC.items():
        path = CAND_DIR / fname
        if not path.exists():
            continue
        for ln in path.read_text(encoding="utf-8").splitlines():
            if not ln or ln.startswith("#"):
                continue
            parts = ln.split("\t")
            if len(parts) < 5:
                continue
            orig, w, subtype, score_s, source = parts[:5]
            try:
                score = float(score_s)
            except ValueError:
                score = 0.0
            if kind is None:
                src_type = "异体"
            elif kind == "subtype":
                src_type = subtype
            else:
                src_type = kind
            # 换偏旁排在形近之后，加偏旁排在形近之前
            eff_prio = prio if not (fname == "ids.tsv" and subtype == "换偏旁") else 3
            cand = (eff_prio, -score, src_type, source)
            prev = best.get((orig, w))
            if prev is None or (cand[0], cand[1]) < (prev[0], prev[1]):
                best[(orig, w)] = cand
    return best


def main() -> int:
    existing = load_existing_sources()
    cand_map = load_candidate_sources()

    lines = list(HEADER)
    missing: list[tuple[str, str]] = []
    reused = added = 0

    for ln in DICT_PATH.read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        orig, ws = ln.split("\t")
        for w in ws.split(" "):
            key = (orig, w)
            if key in existing:
                src_type, source = existing[key]
                reused += 1
            elif key in cand_map:
                _, _, src_type, source = cand_map[key]
                added += 1
            else:
                missing.append(key)
                continue
            lines.append("\t".join((orig, w, src_type, source)))

    if missing:
        print(f"✗ 有 {len(missing)} 条写法在候选池与旧来源表中均缺失（前 20 条）:")
        for o, w in missing[:20]:
            print(f"  {o} -> {w} (U+{ord(w):04X})")
        return 1

    SRC_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"✓ 同步完成: 沿用 {reused} 条, 新增 {added} 条, 总计 {reused + added} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
