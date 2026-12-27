"""生僻度过滤——火星文写法的方向要求：必须在一级常用字之外。

分级：
    level1  一级常用字（3755）——禁止作为写法（"哀→衰"式无意义）
    level2  二级常用字（3008）——允许但降权
    outside GB2312 之外        ——最生僻，优先
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_chars(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {ln for ln in path.read_text(encoding="utf-8").splitlines() if ln}


LEVEL1: set[str] = _load_chars(ROOT / "chars_level1.txt")
LEVEL2: set[str] = _load_chars(ROOT / "chars_level2.txt")

# 私用区（BMP + 第 15/16 平面）
_PPA_RANGES = ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))


def classify(ch: str) -> str:
    if ch in LEVEL1:
        return "level1"
    if ch in LEVEL2:
        return "level2"
    return "outside"


def rarity_rank(ch: str) -> int | None:
    """0=GB2312 外（最生僻），1=二级字，None=一级字（禁止）。"""
    if ch in LEVEL1:
        return None
    return 1 if ch in LEVEL2 else 0


def check_writing(orig: str, ch: str) -> int | None:
    """写法合法性 + 生僻方向检查。

    合法返回生僻等级（0=区外 / 1=二级字）；不合法返回 None：
    非单字符、与原字相同、私用区、代理区、一级字。
    """
    if not isinstance(ch, str) or len(ch) != 1:
        return None
    cp = ord(ch)
    if ch == orig:
        return None
    if 0xD800 <= cp <= 0xDFFF:
        return None
    if any(lo <= cp <= hi for lo, hi in _PPA_RANGES):
        return None
    return rarity_rank(ch)
