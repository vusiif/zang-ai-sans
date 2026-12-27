"""精筛工作表：按字频顺序输出草稿与备选（全部来自候选池）。

用法:
    python scripts/review_sheet.py --offset 0 --limit 150

每行格式:
    序号 原字 频次 | 草: 写法(类型分数)… | 备: 每层最多2个备选

类型缩写: 繁=传统异体 义=语义变体 Z=Z变 混=confusable 谐=谐音
          加=加偏旁 换=换偏旁 形=形近
⚠ = 草稿含分数 <0.50 的弱候选，需重点复核。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.assign import PRIORITY, load_freq, load_pairs, tier_of  # noqa: E402

ABBR = {"traditional": "繁", "z": "Z", "semantic": "义", "confusable": "混",
        "同音": "谐", "同音异调": "谐", "加偏旁": "加", "换偏旁": "换",
        "形近": "形"}


def fmt(p) -> str:
    return f"{p[2]}({ABBR.get(p[4], p[4])}{int(round(p[0] * 100))})"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--limit", type=int, default=150)
    args = ap.parse_args()

    pairs = [p for p in load_pairs() if tier_of(p) is not None]
    by_orig: dict[str, list] = {}
    for p in pairs:
        by_orig.setdefault(p[1], []).append(p)

    draft: dict[str, list[str]] = {}
    dpath = ROOT / "draft_dictionary.tsv"
    if dpath.exists():
        for ln in dpath.read_text(encoding="utf-8").splitlines():
            if ln and not ln.startswith("#"):
                o, ws = ln.split("\t")
                draft[o] = ws.split(" ")

    freq = load_freq()
    level1 = [ln for ln in
              (ROOT / "chars_level1.txt").read_text(encoding="utf-8").splitlines()
              if ln]
    order = sorted(level1, key=lambda o: (-freq.get(o, 0), ord(o)))

    for i, orig in enumerate(order[args.offset: args.offset + args.limit],
                              args.offset + 1):
        cand = by_orig.get(orig, [])
        pmap: dict[str, list] = {}
        for p in cand:
            pmap.setdefault(p[2], []).append(p)
        dr = draft.get(orig, [])
        dr_set = set(dr)

        dparts: list[str] = []
        min_score: float | None = None
        for w in dr:
            ps = pmap.get(w)
            if not ps:
                dparts.append(f"{w}(?)")
                continue
            p = max(ps, key=lambda x: (PRIORITY.index(tier_of(x)), x[0]))
            dparts.append(fmt(p))
            min_score = p[0] if min_score is None else min(min_score, p[0])

        alt_parts: list[str] = []
        for t in PRIORITY:
            cands = [p for p in cand
                     if tier_of(p) == t and p[2] not in dr_set]
            cands.sort(key=lambda p: (-p[0], ord(p[2])))
            take = 1 if t == "shapeB" else 2
            alt_parts.extend(fmt(p) for p in cands[:take])

        warn = " ⚠" if min_score is not None and min_score < 0.50 else ""
        print(f"{i} {orig} {freq.get(orig, 0)}| {' '.join(dparts)}{warn} "
              f"| {' '.join(alt_parts)}")


if __name__ == "__main__":
    main()
