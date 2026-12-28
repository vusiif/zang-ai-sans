"""chise IDS 解析与反查索引（data/ids/）。

实测格式（三列，单条 IDS，无空格分隔）：
    U+661F<TAB>星<TAB>⿱日生
约定（mars.md 第二节）：
  - 只接受由 U+2FF0–U+2FFF 算符与单字符组成的 IDS；
  - 含 `&`（递归/延迟引用）的条目整条跳过；
  - 自身即原子字（第三列不是算符开头）无结构，不入结构索引。
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

IDS_DIR = Path(__file__).resolve().parents[1] / "data" / "ids"
FILES = (
    "IDS-UCS-Basic.txt",
    "IDS-UCS-Ext-A.txt",
    "IDS-UCS-Compat.txt",
    "IDS-UCS-Compat-Supplement.txt",
)
OP_SET = frozenset(chr(c) for c in range(0x2FF0, 0x3000))


def _parse_file(path: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line[0] in ";#":
            continue
        parts = line.split("\t")
        if len(parts) < 3 or not parts[0].startswith("U+"):
            continue
        ids = parts[2]
        if "&" in ids:
            continue  # 递归/延迟引用：按方案跳过
        if any(ord(c) < 0x80 for c in ids):
            continue  # ASCII 残留（延迟变量等）：跳过
        if ids[0] not in OP_SET:
            continue  # 原子字/identity：无结构可查
        try:
            ch = chr(int(parts[0][2:], 16))
        except ValueError:
            continue
        out.setdefault(ch, []).append(ids)
    return out


def _leaves(ids: str) -> list[str]:
    return [c for c in ids if c not in OP_SET]


class IdsIndex:
    """加偏旁：contains[部件][合体字] = 叶子数；
    换偏旁：swap[(算符, 位数, 被换位, 其余位置)] = 合体字集合。"""

    def __init__(self) -> None:
        self.op_set = OP_SET
        self.ids_of: dict[str, list[str]] = {}
        self.contains: dict[str, dict[str, int]] = defaultdict(dict)
        self.swap: dict[tuple, set[str]] = defaultdict(set)

    @classmethod
    def load(cls) -> "IdsIndex":
        idx = cls()
        for name in FILES:
            for ch, ids_list in _parse_file(IDS_DIR / name).items():
                idx.ids_of.setdefault(ch, []).extend(ids_list)
        for ch, ids_list in idx.ids_of.items():
            for ids in ids_list:
                leaves = _leaves(ids)
                n = len(leaves)
                for leaf in set(leaves):
                    if leaf == ch:
                        continue
                    prev = idx.contains[leaf].get(ch)
                    if prev is None or n < prev:
                        idx.contains[leaf][ch] = n
                if n in (2, 3):
                    op = ids[0]
                    for i in range(n):
                        key = (op, n, i,
                               tuple(leaves[j] for j in range(n) if j != i))
                        idx.swap[key].add(ch)
        return idx

    def add_radical(self, ch: str) -> dict[str, int]:
        """加偏旁：以 ch 为部件的合体字 -> 该合体字叶子数。"""
        return dict(self.contains.get(ch, {}))

    def swap_radical(self, ch: str) -> dict[str, int]:
        """换偏旁：结构相同、恰有一位不同的合体字 -> 叶子数。"""
        return {y: n for y, (n, _core) in self.swap_radical_scored(ch).items()}

    def swap_radical_scored(self, ch: str) -> dict[str, tuple[int, bool]]:
        """换偏旁：返回 {合体字: (叶子数, 是否保留更稀有核心部件)}。

        通过部件在 IDS 中的出现频次区分“换形旁保声旁/主体”（core_kept=True）
        与“保大众偏旁换主体”（core_kept=False），优先把前者排在前面。
        """
        out: dict[str, tuple[int, bool]] = {}
        for ids in self.ids_of.get(ch, ()):
            leaves = _leaves(ids)
            n = len(leaves)
            if n not in (2, 3):
                continue
            op = ids[0]
            for i in range(n):
                dropped = leaves[i]
                kept = tuple(leaves[j] for j in range(n) if j != i)
                dropped_freq = len(self.contains.get(dropped, ()))
                kept_min_freq = min(len(self.contains.get(k, ())) for k in kept)
                core_kept = kept_min_freq < dropped_freq
                key = (op, n, i, kept)
                for y in self.swap.get(key, ()):
                    if y == ch:
                        continue
                    prev = out.get(y)
                    if prev is None or (core_kept and not prev[1]) or (
                        core_kept == prev[1] and n < prev[0]
                    ):
                        out[y] = (n, core_kept)
        return out
