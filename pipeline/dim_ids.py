"""维度 2：加偏旁 / 换偏旁（chise IDS 结构反查）。

- 加偏旁：以原字为单字符部件的合体字（火 -> 吙）；
- 换偏旁：根算符相同、叶子恰有一位不同的合体字（星 ⿱日生 -> 煋 ⿱火生）；
- 分数按叶子数衰减：二元结构 0.95/0.9，三元结构 0.85/0.8。
"""
from __future__ import annotations

from . import display, rarity

# 含否定意味的部件：若合体字 = 否定字 + 原字（如 好->孬、用->甭、要->嫑、正->歪），
# 会造成词义反转，绝不收入单字“加偏旁”候选（应归入合字词库，如 不好->孬）。
NEGATION_COMPONENTS = frozenset("不无無非勿莫")


def _has_negation_inversion(orig: str, cand: str, ctx) -> bool:
    if orig in NEGATION_COMPONENTS:
        return False
    for ids in ctx.ids.ids_of.get(cand, ()):
        leaves = [c for c in ids if c not in ctx.ids.op_set]
        if orig in leaves and any(lf in NEGATION_COMPONENTS for lf in leaves):
            return True
    return False


def generate(orig: str, ctx) -> list[tuple[str, str, float, str]]:
    source = f"chise/ids @{ctx.ids_ref}"
    out: list[tuple[str, str, float, str]] = []

    for y, n in sorted(ctx.ids.add_radical(orig).items()):
        if rarity.check_writing(orig, y) is None:
            continue
        if not display.displayable(y):
            continue
        if _has_negation_inversion(orig, y, ctx):
            continue
        score = 0.95 if n == 2 else 0.85
        out.append((y, "加偏旁", score, source))

    for y, (n, core_kept) in sorted(ctx.ids.swap_radical_scored(orig).items()):
        if rarity.check_writing(orig, y) is None:
            continue
        if not display.displayable(y):
            continue
        if core_kept:
            score = 0.92 if n == 2 else 0.84
        else:
            score = 0.65 if n == 2 else 0.60
        out.append((y, "换偏旁", score, source))

    return out
