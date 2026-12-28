"""维度 2：加偏旁 / 换偏旁（chise IDS 结构反查）。

- 加偏旁：以原字为单字符部件的合体字（火 -> 吙）；
- 换偏旁：根算符相同、叶子恰有一位不同的合体字（星 ⿱日生 -> 煋 ⿱火生）；
- 分数按叶子数衰减：二元结构 0.95/0.9，三元结构 0.85/0.8。
"""
from __future__ import annotations

from . import display, rarity


def generate(orig: str, ctx) -> list[tuple[str, str, float, str]]:
    source = f"chise/ids @{ctx.ids_ref}"
    out: list[tuple[str, str, float, str]] = []

    for y, n in sorted(ctx.ids.add_radical(orig).items()):
        if rarity.check_writing(orig, y) is None:
            continue
        if not display.displayable(y):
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
