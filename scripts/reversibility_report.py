#!/usr/bin/env python3
"""还原性报告：构建 写法 -> 原字 反向索引并量化歧义率（二审任务 #7）。

用法:
    python scripts/reversibility_report.py [词库路径] [--top-ambiguous 20] [--json 输出路径]

指标说明:
  1. 写法种类级（按去重写法）:
     - 无歧义写法（1 对 1 唯一可还原）占比
     - 歧义写法（被 2 字或 3 字共用）占比
  2. 映射对级（按全部 原字->写法 条目）:
     - 无歧义映射占比、平均候选原字数（反向扇出）
  3. 文本/字频加权（按 char_freq.tsv，优先使用首选写法，及全候选等权平均）:
     - 模拟日常文本转火星文后，单字查表唯一还原率与期望歧义度
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_dictionary(path: Path) -> list[tuple[str, list[str]]]:
    rows: list[tuple[str, list[str]]] = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        orig, ws = ln.split("\t")
        rows.append((orig, ws.split(" ")))
    return rows


def load_freq() -> dict[str, int]:
    freq: dict[str, int] = {}
    p = ROOT / "char_freq.tsv"
    if not p.exists():
        return freq
    for ln in p.read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        parts = ln.split("\t")
        if len(parts) == 2 and len(parts[0]) == 1:
            try:
                freq[parts[0]] = int(parts[1])
            except ValueError:
                continue
    return freq


def analyze(rows: list[tuple[str, list[str]]], freq: dict[str, int]) -> dict:
    # 反向索引：写法 -> [原字...]（保持字频/词库顺序）
    rev_all: dict[str, list[str]] = defaultdict(list)
    rev_primary: dict[str, list[str]] = defaultdict(list)

    for orig, ws in rows:
        rev_primary[ws[0]].append(orig)
        for w in ws:
            rev_all[w].append(orig)

    # 1) 全量反向索引统计（按写法种类）
    total_writings = len(rev_all)
    fanout_dist = Counter(len(os_) for os_ in rev_all.values())
    unique_writings = fanout_dist[1]
    ambig_writings = total_writings - unique_writings

    # 2) 按映射条目统计
    total_pairs = sum(len(ws) for _, ws in rows)
    unambig_pairs = sum(
        1 for _, ws in rows for w in ws if len(rev_all[w]) == 1
    )
    avg_fanout_pair = (
        sum(len(rev_all[w]) for _, ws in rows for w in ws) / total_pairs
        if total_pairs
        else 0.0
    )

    # 3) 仅用首选写法转换时的反向索引（最常见转换场景）
    primary_total = len(rows)
    primary_fanout_dist = Counter(len(os_) for os_ in rev_primary.values())
    primary_unambig_chars = sum(
        1 for _, ws in rows if len(rev_primary[ws[0]]) == 1
    )
    primary_unambig_against_all = sum(
        1 for _, ws in rows if len(rev_all[ws[0]]) == 1
    )

    # 4) 字频加权还原率（仅计有字频的原字）
    freq_total = sum(freq.get(o, 0) for o, _ in rows)
    freq_primary_unique_self = sum(
        freq.get(o, 0) for o, ws in rows if len(rev_primary[ws[0]]) == 1
    )
    freq_primary_unique_all = sum(
        freq.get(o, 0) for o, ws in rows if len(rev_all[ws[0]]) == 1
    )
    freq_random_unique_all = sum(
        freq.get(o, 0) * (sum(1 for w in ws if len(rev_all[w]) == 1) / len(ws))
        for o, ws in rows
    )

    # Top200 高频字专项
    top200 = rows[:200]
    top200_primary_unambig = sum(
        1 for _, ws in top200 if len(rev_all[ws[0]]) == 1
    )
    top200_all_pairs = sum(len(ws) for _, ws in top200)
    top200_unambig_pairs = sum(
        1 for _, ws in top200 for w in ws if len(rev_all[w]) == 1
    )

    # 歧义最重（按共用原字数降序、总字频降序）
    ambiguous_list = [
        {
            "writing": w,
            "codepoint": f"U+{ord(w):04X}",
            "owners": os_,
            "owner_count": len(os_),
            "combined_freq": sum(freq.get(o, 0) for o in os_),
            "primary_owners": rev_primary.get(w, []),
        }
        for w, os_ in rev_all.items()
        if len(os_) > 1
    ]
    ambiguous_list.sort(
        key=lambda x: (-x["owner_count"], -x["combined_freq"], ord(x["writing"]))
    )

    return {
        "covered_chars": len(rows),
        "total_pairs": total_pairs,
        "unique_writings_total": total_writings,
        "fanout_dist_all": dict(sorted(fanout_dist.items())),
        "unambiguous_writing_rate": unique_writings / total_writings if total_writings else 0.0,
        "ambiguous_writing_rate": ambig_writings / total_writings if total_writings else 0.0,
        "unambiguous_pair_rate": unambig_pairs / total_pairs if total_pairs else 0.0,
        "avg_reverse_fanout_per_pair": avg_fanout_pair,
        "primary_only": {
            "distinct_primary_writings": len(rev_primary),
            "fanout_dist": dict(sorted(primary_fanout_dist.items())),
            "unambiguous_char_rate_primary_index": primary_unambig_chars / primary_total if primary_total else 0.0,
            "unambiguous_char_rate_full_index": primary_unambig_against_all / primary_total if primary_total else 0.0,
        },
        "freq_weighted": {
            "total_freq": freq_total,
            "primary_unambiguous_rate_primary_index": freq_primary_unique_self / freq_total if freq_total else 0.0,
            "primary_unambiguous_rate_full_index": freq_primary_unique_all / freq_total if freq_total else 0.0,
            "uniform_random_unambiguous_rate_full_index": freq_random_unique_all / freq_total if freq_total else 0.0,
        },
        "top200": {
            "primary_unambiguous_rate_full_index": top200_primary_unambig / len(top200) if top200 else 0.0,
            "all_pairs_unambiguous_rate_full_index": top200_unambig_pairs / top200_all_pairs if top200_all_pairs else 0.0,
        },
        "ambiguous_writings": ambiguous_list,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="火星文字库反向索引与还原性报告")
    ap.add_argument("dict_path", nargs="?", default=str(ROOT / "own_dictionary.tsv"))
    ap.add_argument("--top-ambiguous", type=int, default=20,
                    help="展示前 N 个高频歧义写法")
    ap.add_argument("--json", dest="json_out", default=None,
                    help="可选：将完整报告与反向索引导出为 JSON")
    args = ap.parse_args()

    dict_path = Path(args.dict_path)
    if not dict_path.exists():
        print(f"词库不存在: {dict_path}")
        return 1

    rows = load_dictionary(dict_path)
    freq = load_freq()
    rep = analyze(rows, freq)

    print("=" * 66)
    print(f"还原性报告: {dict_path.name}")
    print(f"覆盖原字: {rep['covered_chars']}  |  映射总数: {rep['total_pairs']}  "
          f"|  写法种类: {rep['unique_writings_total']}")
    print("-" * 66)
    fdist = "  ".join(f"{k}字:{v}" for k, v in rep["fanout_dist_all"].items())
    print(f"全量反向扇出分布 : {fdist}")
    print(f"写法级唯一还原率 : {rep['unambiguous_writing_rate']*100:.2f}% "
          f"(歧义率 {rep['ambiguous_writing_rate']*100:.2f}%)")
    print(f"条目级唯一还原率 : {rep['unambiguous_pair_rate']*100:.2f}% "
          f"(平均反向候选 {rep['avg_reverse_fanout_per_pair']:.3f} 字)")
    po = rep["primary_only"]
    print(f"首选写法唯一还原 : 仅首选反向表 {po['unambiguous_char_rate_primary_index']*100:.2f}%  "
          f"| 全量反向表 {po['unambiguous_char_rate_full_index']*100:.2f}%")
    fw = rep["freq_weighted"]
    print(f"字频加权还原率   : 首选(仅首选表) {fw['primary_unambiguous_rate_primary_index']*100:.2f}%  "
          f"| 首选(全表) {fw['primary_unambiguous_rate_full_index']*100:.2f}%  "
          f"| 随机写法(全表) {fw['uniform_random_unambiguous_rate_full_index']*100:.2f}%")
    t2 = rep["top200"]
    print(f"Top200 高频字    : 首选全表无歧义 {t2['primary_unambiguous_rate_full_index']*100:.2f}%  "
          f"| 全部候选无歧义 {t2['all_pairs_unambiguous_rate_full_index']*100:.2f}%")
    print("-" * 66)
    print(f"高影响歧义写法 Top {args.top_ambiguous}（按共用数、总字频降序）:")
    for item in rep["ambiguous_writings"][: args.top_ambiguous]:
        prim = f" [首选:{''.join(item['primary_owners'])}]" if item["primary_owners"] else ""
        print(f"  {item['writing']} ({item['codepoint']}) -> {'/'.join(item['owners'])} "
              f"(×{item['owner_count']}, freq={item['combined_freq']}){prim}")
    print("=" * 66)

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.write_text(
            json.dumps(rep, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"已写出 JSON 报告: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
