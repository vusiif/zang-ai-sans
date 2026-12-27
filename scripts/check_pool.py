"""池内校验：own_dictionary.tsv 的每个 (原字, 写法) 必须存在于候选池。

这是精筛的硬约束检查——mars.md 第三节：人工只能从候选池取舍，
不许手打池外字符。任何池外写法都会在此报错。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAND_DIR = ROOT / "candidates"


def load_pool() -> set[tuple[str, str]]:
    pool: set[tuple[str, str]] = set()
    for path in sorted(CAND_DIR.glob("*.tsv")):
        for ln in path.read_text(encoding="utf-8").splitlines():
            if not ln or ln.startswith("#"):
                continue
            parts = ln.split("\t")
            if len(parts) >= 2:
                pool.add((parts[0], parts[1]))
    return pool


def main() -> int:
    dict_path = ROOT / "own_dictionary.tsv"
    if not dict_path.exists():
        print("own_dictionary.tsv 不存在")
        return 1
    pool = load_pool()
    total = bad = 0
    seen: dict[str, int] = {}
    for i, ln in enumerate(dict_path.read_text(encoding="utf-8").splitlines(), 1):
        if not ln or ln.startswith("#"):
            continue
        fields = ln.split("\t")
        if len(fields) != 2:
            print(f"L{i}: 列数错误: {ln[:40]!r}")
            bad += 1
            continue
        orig, writings = fields
        if orig in seen:
            print(f"L{i}: 原字重复: {orig}（首见 L{seen[orig]}）")
            bad += 1
        seen[orig] = i
        for w in writings.split(" "):
            total += 1
            if (orig, w) not in pool:
                print(f"L{i}: 池外写法: {orig} -> {w}")
                bad += 1
    print(f"rows={len(seen)}  writings={total}  pool={len(pool)}  "
          f"违规={bad}")
    if bad:
        print("✗ 存在池外/格式问题")
        return 1
    print("✓ 全部写法都在候选池内")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
