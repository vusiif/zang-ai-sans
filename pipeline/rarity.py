"""生僻度过滤——火星文写法的方向要求：必须在一级常用字之外。

分级：
    level1  一级常用字（3755）——禁止作为写法（"哀→衰"式无意义）
    level2  二级常用字（3008）——允许但降权
    outside GB2312 之外        ——最生僻，优先
"""
from __future__ import annotations

from pathlib import Path
import unicodedata

ROOT = Path(__file__).resolve().parents[1]


def _load_chars(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {ln for ln in path.read_text(encoding="utf-8").splitlines() if ln}


LEVEL1: set[str] = _load_chars(ROOT / "chars_level1.txt")
LEVEL2: set[str] = _load_chars(ROOT / "chars_level2.txt")

# 私用区（BMP + 第 15/16 平面）
_PPA_RANGES = ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))

# Unicode NFKC 无法直接归一化为原字、但 Noto Sans CJK SC 渲染视觉几乎完全重合的同形对
# （部首补充区 + 户⼾ + 胶㬵）
HOMOGLYPH_EXTRA_PAIRS: frozenset[tuple[str, str]] = frozenset(
    {
        ("卤", "\u2ee7"),  # ⻧
        ("巳", "\u2e92"),  # ⺒
        ("户", "\u2f3e"),  # ⼾
        ("民", "\u2ea0"),  # ⺠
        ("胶", "\u3b35"),  # 㬵
        ("西", "\u2ec4"),  # ⻄
        ("见", "\u2ec5"),  # ⻅
        ("角", "\u2ec6"),  # ⻆
        ("贝", "\u2ec9"),  # ⻉
        ("车", "\u2ecb"),  # ⻋
        ("长", "\u2ed3"),  # ⻓
        ("门", "\u2ed4"),  # ⻔
        ("青", "\u2ed8"),  # ⻘
        ("页", "\u2eda"),  # ⻚
        ("风", "\u2edb"),  # ⻛
        ("飞", "\u2edc"),  # ⻜
        ("食", "\u2edd"),  # ⻝
        ("马", "\u2ee2"),  # ⻢
        ("骨", "\u2ee3"),  # ⻣
        ("鬼", "\u2ee4"),  # ⻤
        ("鱼", "\u2ee5"),  # ⻥
        ("鸟", "\u2ee6"),  # ⻦
        ("麦", "\u2ee8"),  # ⻨
        ("黄", "\u2ee9"),  # ⻩
        ("齐", "\u2eec"),  # ⻬
        ("齿", "\u2eee"),  # ⻮
        ("龙", "\u2ef0"),  # ⻰
    }
)

# 已知语义完全反转的禁忌对（应走合字词库，不得进单字正向替换）
SEMANTIC_INVERSION_PAIRS: frozenset[tuple[str, str]] = frozenset(
    {
        ("好", "孬"),
        ("有", "冇"),
    }
)


def is_homoglyph(orig: str, ch: str) -> bool:
    """判定写法是否与原字视觉同形（NFKC 等价或部首补充区/同形对）。"""
    if ch == orig:
        return True
    if unicodedata.normalize("NFKC", ch) == orig:
        return True
    return (orig, ch) in HOMOGLYPH_EXTRA_PAIRS


def is_nfc_stable(ch: str) -> bool:
    """判定字符在 Unicode NFC 规范化下是否保持不变（排除兼容区退化码位）。"""
    return unicodedata.normalize("NFC", ch) == ch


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
    """写法合法性 + 生僻方向 + NFC 稳定 + 非同形检查。

    合法返回生僻等级（0=区外 / 1=二级字）；不合法返回 None：
    非单字符、与原字同形、NFC 不稳定、私用区、代理区、一级字、语义反转对。
    """
    if not isinstance(ch, str) or len(ch) != 1:
        return None
    cp = ord(ch)
    if ch == orig or is_homoglyph(orig, ch):
        return None
    if not is_nfc_stable(ch):
        return None
    if (orig, ch) in SEMANTIC_INVERSION_PAIRS:
        return None
    if 0xD800 <= cp <= 0xDFFF:
        return None
    if any(lo <= cp <= hi for lo, hi in _PPA_RANGES):
        return None
    return rarity_rank(ch)
