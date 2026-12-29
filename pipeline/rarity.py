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

# Unicode NFKC 无法直接归一化为原字、但 Noto Sans CJK SC / Windows 微软雅黑渲染视觉几乎完全重合的同形对
# （部首补充区 + 户⼾ + 胶㬵 + 双字体像素实测 IoU>=0.90 同形对）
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
        ("韦", "\u2ed9"),  # ⻙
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
        # 双字体像素渲染实测 IoU >= 0.90 同形（含跨字同形：由↔甴、奸↔㚥/奷）
        ("一", "\u3127"),  # ㄧ (MSYH IoU 0.9955)
        ("吕", "\u5442"),  # 呂 (Noto 0.955 / MSYH 0.904)
        ("嬴", "\u41d4"),  # 䇔 (Noto 0.939)
        ("珏", "\u73a8"),  # 玨 (Noto 0.930)
        ("妹", "\u59ba"),  # 妺 (Noto 0.928)
        ("熙", "\u7155"),  # 煕 (Noto 0.923)
        ("污", "\u6c5a"),  # 汚 (MSYH 0.919)
        ("苟", "\u830d"),  # 茍 (MSYH 0.918)
        ("由", "\u7534"),  # 甴 (Noto 0.933, 拦截 山→甴)
        ("奸", "\u36a5"),  # 㚥 (MSYH 0.936, 拦截 好→㚥)
        ("奸", "\u5977"),  # 奷 (MSYH 0.936, 拦截 奸→奷 与 妊→奷)
    }
)

# 反向索引：非 NFKC 同形写法 -> 对应标准原字
HOMOGLYPH_TO_CANONICAL: dict[str, str] = {w: o for o, w in HOMOGLYPH_EXTRA_PAIRS}

# 已知语义完全反转的禁忌对（应走合字词库，不得进单字正向替换）
SEMANTIC_INVERSION_PAIRS: frozenset[tuple[str, str]] = frozenset(
    {
        ("好", "孬"),
        ("有", "冇"),
    }
)

# 明确粗俗/不雅/惊悚生僻字黑名单（正向生成禁用；原字本义异体如 奸→姦 不在其中）
VULGAR_CHARS: frozenset[str] = frozenset(
    {
        "肏", "屌", "膣", "屄", "尻", "嫐", "嬲",
        "㚻", "㞗", "㞓", "啫", "㞙", "㠮", "䏐", "㕭", "姅", "㥆",
        "㱨", "㓤", "㱩", "㾽", "䅪", "䭁", "㱧", "㚣", "㚢",
    }
)

# Unicode 13.0 新增汉字区段：Noto Sans CJK SC 缺失字形，Linux/Android 下会显示豆腐块
_NOTO_MISSING_RANGES = ((0x4DB6, 0x4DBF), (0x9FF0, 0x9FFF))


def _load_trad_to_simp(path: Path) -> dict[str, frozenset[str]]:
    out: dict[str, frozenset[str]] = {}
    if not path.exists():
        return out
    for ln in path.read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        parts = ln.split("\t")
        if len(parts) == 2 and parts[0] and parts[1]:
            out[parts[0]] = frozenset(parts[1].split(" "))
    return out


def _load_core_origs() -> frozenset[str]:
    origs = set(LEVEL1)
    ext_path = ROOT / "own_dictionary_ext.tsv"
    if ext_path.exists():
        for ln in ext_path.read_text(encoding="utf-8").splitlines():
            if ln and not ln.startswith("#"):
                f = ln.split("\t")
                if len(f) == 2 and len(f[0]) == 1:
                    origs.add(f[0])
    return frozenset(origs)


TRAD_TO_SIMP: dict[str, frozenset[str]] = _load_trad_to_simp(
    ROOT / "data" / "trad_to_simp.tsv"
)
ALL_CORE_ORIGS: frozenset[str] = _load_core_origs()


def homoglyph_canonical(ch: str) -> str:
    """将部首/兼容/同形字归一到对应的标准原字（若无映射返回 NFKC(ch)）。"""
    if ch in HOMOGLYPH_TO_CANONICAL:
        return HOMOGLYPH_TO_CANONICAL[ch]
    return unicodedata.normalize("NFKC", ch)


def is_homoglyph(orig: str, ch: str) -> bool:
    """判定写法是否与原字视觉同形（NFKC 等价或部首补充区/同形对）。"""
    if ch == orig:
        return True
    if unicodedata.normalize("NFKC", ch) == orig:
        return True
    return (orig, ch) in HOMOGLYPH_EXTRA_PAIRS


def homoglyph_orig_collision(
    orig: str,
    ch: str,
    all_origs: set[str] | frozenset[str] | None = None,
) -> str | None:
    """若写法经 NFKC/同形映射后落入原字集合（含原字本身或另一常用原字），返回撞到的原字。"""
    if ch == orig:
        return orig
    orig_set = ALL_CORE_ORIGS if all_origs is None else all_origs
    canon = homoglyph_canonical(ch)
    if canon != ch and canon in orig_set:
        return canon
    return None


def other_orig_trad_targets(
    orig: str,
    ch: str,
    all_origs: set[str] | frozenset[str] | None = None,
) -> list[str]:
    """若写法（或经 NFKC/部首归一后的字）是另一常用原字的繁体，返回命中的原字列表。"""
    orig_set = ALL_CORE_ORIGS if all_origs is None else all_origs
    canon = homoglyph_canonical(ch)
    hits: set[str] = set()
    for probe in (ch, canon):
        for s in TRAD_TO_SIMP.get(probe, ()):
            if s != orig and s in orig_set:
                hits.add(s)
    return sorted(hits)


def is_vulgar(ch: str) -> bool:
    """判定写法是否命中粗俗/不雅字黑名单。"""
    return ch in VULGAR_CHARS


def is_noto_missing(ch: str) -> bool:
    """判定字符是否落入 Noto Sans CJK SC 缺失字形的 Unicode 13.0 新增区段。"""
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in _NOTO_MISSING_RANGES)


def is_l2_order_valid(writings: list[str]) -> bool:
    """判定单行写法是否满足「GB2312 区外排在二级字前」。"""
    seen_l2 = False
    for w in writings:
        if w in LEVEL2:
            seen_l2 = True
        elif seen_l2:
            return False
    return True


def load_top_freq_origs(
    limit: int = 500,
    valid_origs: set[str] | frozenset[str] | None = None,
) -> list[str]:
    """按 char_freq.tsv 降序返回前 N 个高频主词库原字。"""
    p = ROOT / "char_freq.tsv"
    if not p.exists():
        return []
    allowed = LEVEL1 if valid_origs is None else valid_origs
    out: list[str] = []
    seen: set[str] = set()
    for ln in p.read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        ch = ln.split("\t")[0]
        if ch in allowed and ch not in seen:
            seen.add(ch)
            out.append(ch)
            if len(out) >= limit:
                break
    return out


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
    """写法合法性 + 生僻方向 + NFC 稳定 + 非同形 + 非他字繁体 + 非粗俗检查。

    合法返回生僻等级（0=区外 / 1=二级字）；不合法返回 None：
    非单字符、与任意原字同形、是另一常用原字繁体、粗俗黑名单、NFC 不稳定、
    私用区、代理区、一级字、语义反转对。
    """
    if not isinstance(ch, str) or len(ch) != 1:
        return None
    cp = ord(ch)
    if ch == orig or is_homoglyph(orig, ch):
        return None
    if homoglyph_orig_collision(orig, ch) is not None:
        return None
    if other_orig_trad_targets(orig, ch):
        return None
    if is_vulgar(ch):
        return None
    if is_noto_missing(ch):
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
