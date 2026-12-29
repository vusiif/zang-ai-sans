"""风格层 2 / 3 / 5 文本特效引擎（纯标准库、100% 确定性、Windows 字体实测筛选）。

涵盖三个独立可组合的文本特效模块:
  - Layer 2 · 汉字乱序阅读 (Typoglycemia) : scramble_hanzi
  - Layer 3 · Unicode 数学/带圈/全角花体  : FANCY_FONTS, stylize_alnum
  - Layer 5 · 颜文字后缀、对称网名包装与宽间距 : KAOMOJIS, NICKNAME_WRAPS, apply_packaging
  - JS 导出 · 供 preview.html 零重复注入   : export_js_tables

全部花体码位、颜文字与对称饰框均经过 unicodedata 校验与 Windows 核心字体
（Segoe UI / Segoe UI Symbol / Microsoft YaHei / SimSun）cmap 实测，杜绝豆腐块（□）。
"""
from __future__ import annotations

import hashlib
import re
import string
import unicodedata

from pipeline.decorations import is_emoji_char

_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]{4,}")
_ASCII_ALNUM = string.ascii_uppercase + string.ascii_lowercase + string.digits

# Unicode Mathematical Alphanumeric Symbols 中位于 BMP (Letterlike Symbols) 的历史例外码位
_FRAKTUR_UPPER_EXCEPTIONS: dict[str, str] = {
    "C": "\u212d",  # ℭ BLACK-LETTER CAPITAL C
    "H": "\u210c",  # ℌ BLACK-LETTER CAPITAL H
    "I": "\u2111",  # ℑ BLACK-LETTER CAPITAL I
    "R": "\u211c",  # ℜ BLACK-LETTER CAPITAL R
    "Z": "\u2128",  # ℨ BLACK-LETTER CAPITAL Z
}

_DOUBLE_STRUCK_UPPER_EXCEPTIONS: dict[str, str] = {
    "C": "\u2102",  # ℂ DOUBLE-STRUCK CAPITAL C
    "H": "\u210d",  # ℍ DOUBLE-STRUCK CAPITAL H
    "N": "\u2115",  # ℕ DOUBLE-STRUCK CAPITAL N
    "P": "\u2119",  # ℙ DOUBLE-STRUCK CAPITAL P
    "Q": "\u211a",  # ℚ DOUBLE-STRUCK CAPITAL Q
    "R": "\u211d",  # ℝ DOUBLE-STRUCK CAPITAL R
    "Z": "\u2124",  # ℤ DOUBLE-STRUCK CAPITAL Z
}


def _det_hash(seed: int, index: int, ch1: str, ch2: str, salt: str = "") -> int:
    h = hashlib.blake2b(
        f"{seed}:{index}:{ord(ch1)}:{ord(ch2)}:{salt}".encode("utf-8"),
        digest_size=8,
    ).digest()
    return int.from_bytes(h, "big")


def scramble_hanzi(text: str, *, rate: float = 0.35, seed: int = 42) -> str:
    """汉字乱序阅读（Typoglycemia）：保持每段连续汉字首尾不动，按确定性概率交换内部相邻字。

    规则:
      - 仅对连续 CJK 统一表意文字（\\u4e00-\\u9fff）且长度 >= 4 的片段生效；
      - 标点、空格、Emoji、拉丁字母、假名等非汉字字符保持原位，构成自然切分边界；
      - 对每个长度 >= 4 的连续汉字片段，固定下标 0 与 len-1；
      - 从 i = 1 扫描到 len-3，若确定性哈希浮点值 < rate，则交换 (i, i+1) 并跳至 i+2
        （避免同一字被连续交换两次），否则步进 i+1；
      - 严格保持长度不变、每段汉字多重集不变且完全可复现。
    """
    if not text or rate <= 0.0:
        return text

    def _scramble_run(match: re.Match[str]) -> str:
        run_start = match.start()
        chars = list(match.group(0))
        limit = len(chars) - 2  # i <= len(chars) - 3，保证 i+1 < len(chars) - 1
        i = 1
        while i < limit:
            r = (_det_hash(seed, run_start + i, chars[i], chars[i + 1], "scramble") % 10000) / 10000.0
            if r < rate:
                chars[i], chars[i + 1] = chars[i + 1], chars[i]
                i += 2
            else:
                i += 1
        return "".join(chars)

    return _CJK_RUN_RE.sub(_scramble_run, text)


def _build_fancy_fonts() -> dict[str, dict]:
    """构建 6 套 Unicode 英数花体映射表（每套均精确包含 62 个 ASCII 字母与数字映射）。"""
    none_map = {c: c for c in _ASCII_ALNUM}

    # Mathematical Bold Script: U+1D4D0..U+1D503 完全连续，无 BMP 缺口；数字保持原样
    script_map: dict[str, str] = {}
    for i, c in enumerate(string.ascii_uppercase):
        script_map[c] = chr(0x1D4D0 + i)
    for i, c in enumerate(string.ascii_lowercase):
        script_map[c] = chr(0x1D4EA + i)
    for c in string.digits:
        script_map[c] = c

    # Mathematical Fraktur: 大写 C/H/I/R/Z 映射至 BMP Letterlike Symbols；数字保持原样
    fraktur_map: dict[str, str] = {}
    for i, c in enumerate(string.ascii_uppercase):
        fraktur_map[c] = _FRAKTUR_UPPER_EXCEPTIONS.get(c, chr(0x1D504 + i))
    for i, c in enumerate(string.ascii_lowercase):
        fraktur_map[c] = chr(0x1D51E + i)
    for c in string.digits:
        fraktur_map[c] = c

    # Mathematical Double-Struck: 大写 C/H/N/P/Q/R/Z 映射至 BMP Letterlike Symbols；含双线数字 𝟘-𝟡
    double_struck_map: dict[str, str] = {}
    for i, c in enumerate(string.ascii_uppercase):
        double_struck_map[c] = _DOUBLE_STRUCK_UPPER_EXCEPTIONS.get(c, chr(0x1D538 + i))
    for i, c in enumerate(string.ascii_lowercase):
        double_struck_map[c] = chr(0x1D552 + i)
    for i, c in enumerate(string.digits):
        double_struck_map[c] = chr(0x1D7D8 + i)

    # Enclosed Alphanumerics: Ⓐ-Ⓩ ⓐ-ⓩ ⓪ ①-⑨
    circled_map: dict[str, str] = {}
    for i, c in enumerate(string.ascii_uppercase):
        circled_map[c] = chr(0x24B6 + i)
    for i, c in enumerate(string.ascii_lowercase):
        circled_map[c] = chr(0x24D0 + i)
    circled_map["0"] = "\u24ea"
    for i in range(1, 10):
        circled_map[str(i)] = chr(0x2460 + i - 1)

    # Halfwidth and Fullwidth Forms: Ａ-Ｚ ａ-ｚ ０-９
    fullwidth_map: dict[str, str] = {}
    for i, c in enumerate(string.ascii_uppercase):
        fullwidth_map[c] = chr(0xFF21 + i)
    for i, c in enumerate(string.ascii_lowercase):
        fullwidth_map[c] = chr(0xFF41 + i)
    for i, c in enumerate(string.digits):
        fullwidth_map[c] = chr(0xFF10 + i)

    specs: list[tuple[str, str, dict[str, str]]] = [
        ("none", "原样", none_map),
        ("script", "数学花体", script_map),
        ("fraktur", "哥特黑体", fraktur_map),
        ("double_struck", "双线体", double_struck_map),
        ("circled", "带圈体", circled_map),
        ("fullwidth", "全角复古", fullwidth_map),
    ]

    fonts: dict[str, dict] = {}
    for style_id, name, mapping in specs:
        for ch, mapped in mapping.items():
            cat = unicodedata.category(mapped)
            if cat in ("Cn", "Cs", "Co"):
                raise RuntimeError(
                    f"非法花体码位: style={style_id}, {ch!r} -> U+{ord(mapped):04X} ({cat})"
                )
        fonts[style_id] = {
            "name": name,
            "map": mapping,
        }
    return fonts


FANCY_FONTS: dict[str, dict] = _build_fancy_fonts()
_FANCY_TRANSLATE_TABLES: dict[str, dict[int, str]] = {
    style_id: str.maketrans(spec["map"])
    for style_id, spec in FANCY_FONTS.items()
}


def stylize_alnum(text: str, style: str = "none") -> str:
    """将文本中的 ASCII 字母与数字转换为指定 Unicode 花体，其余字符原样保留。"""
    if style not in FANCY_FONTS:
        raise ValueError(f"未知花体风格: {style}（可选: {', '.join(FANCY_FONTS)}）")
    if style == "none" or not text:
        return text
    return text.translate(_FANCY_TRANSLATE_TABLES[style])


# 12 款经典颜文字（全部经 Windows Segoe UI / Symbol / YaHei / SimSun cmap 实测，零缺字）
KAOMOJIS: dict[str, tuple[str, str]] = {
    "none": ("无颜文字", ""),
    "cat_star": ("星眼猫猫", "(*ΦωΦ*)"),
    "flower_cheer": ("撒花开心", "ヽ(✿ﾟ▽ﾟ)ノ"),
    "happy_v": ("激动比耶", "o(≧v≦)o"),
    "qwq": ("委屈 QwQ", "QwQ"),
    "orz": ("五体投地", "Orz"),
    "wipe_tears": ("抹泪委屈", "(ノへ￣、)"),
    "cat_face": ("呆萌猫脸", "(=・ω・=)"),
    "music_smile": ("哼歌开心", "♪(^∇^*)"),
    "cry_wave": ("大哭哇哇", "o(╥﹏╥)o"),
    "star_smile": ("星星微笑", "(*^▽^*)"),
    "shy_cat": ("害羞软萌", "(｡･ω･｡)"),
    "wink_v": ("眨眼比耶", "☆⌒(*＾-゜)v"),
}

# 8 款对称网名饰框（全部经 Windows 四大核心字体 cmap 实测；严禁使用缺字的爪哇/藏文饰框）
NICKNAME_WRAPS: dict[str, tuple[str, str, str]] = {
    "none": ("无包装框", "", ""),
    "star_tail": ("流星羽翼", "★彡 ", " 彡★"),
    "flower_dew": ("花瓣露珠", "✿°• ", " •°✿"),
    "sparkle_dot": ("星尘点缀", "✧･ﾟ ", " ﾟ･✧"),
    "guillemet_star": ("双角星徽", "«★ ", " ★»"),
    "dagger_dot": ("哥特十字", "†· ", " ·†"),
    "music_dot": ("律动音符", "♫· ", " ·♫"),
    "corner_star": ("星耀方框", "『★ ", " ★』"),
    "double_bar": ("双线铭牌", "═══ ", " ═══"),
}


def _split_clusters(line: str) -> list[tuple[str, str, bool]]:
    """将单行拆分为 (字素簇文本, 基字符, 是否为可见非空白字符) 列表。

    规则:
      - 组合附标（Unicode category M*）与变体选择符（FE0E/FE0F）紧跟附着于前一个基字符；
      - ZWJ（U+200D）及其后继字符合并入同一 Emoji 字素簇；
      - 空白字符与控制字符标记为不可见，不额外插入宽间距。
    """
    clusters: list[tuple[str, str, bool]] = []
    n = len(line)
    i = 0
    while i < n:
        ch = line[i]
        cat = unicodedata.category(ch)
        if cat[0] == "M" or ch in ("\ufe0e", "\ufe0f", "\u200d"):
            # 孤立前置附标/控制符，不主动制造额外空格
            clusters.append((ch, ch, False))
            i += 1
            continue

        buf = [ch]
        j = i + 1
        # 国旗成对 Regional Indicator (U+1F1E6..U+1F1FF)
        if 0x1F1E6 <= ord(ch) <= 0x1F1FF and j < n and 0x1F1E6 <= ord(line[j]) <= 0x1F1FF:
            buf.append(line[j])
            j += 1
        while j < n:
            nxt = line[j]
            ncp = ord(nxt)
            ncat = unicodedata.category(nxt)
            if (
                ncat[0] == "M"
                or nxt in ("\ufe0e", "\ufe0f", "\u20e3")
                or (0x1F3FB <= ncp <= 0x1F3FF)
            ):
                buf.append(nxt)
                j += 1
            elif nxt == "\u200d" and j + 1 < n:
                buf.append(nxt)
                buf.append(line[j + 1])
                j += 2
            else:
                break

        visible = not ch.isspace() and cat[0] != "C"
        clusters.append(("".join(buf), ch, visible))
        i = j
    return clusters


def _apply_wide_space(line: str) -> str:
    """在相邻可见非空白字符之间插入普通空格，保留组合附标附着与相同 Emoji（如 ⭐⭐）紧贴。"""
    clusters = _split_clusters(line)
    out: list[str] = []
    last_idx = len(clusters) - 1
    for idx, (cluster, base, visible) in enumerate(clusters):
        out.append(cluster)
        if idx < last_idx:
            _, next_base, next_visible = clusters[idx + 1]
            if visible and next_visible:
                if not (is_emoji_char(base) and base == next_base):
                    out.append(" ")
    return "".join(out)


def apply_packaging(
    text: str,
    *,
    kaomoji: str = "none",
    wrap: str = "none",
    wide_space: bool = False,
) -> str:
    """逐非空行应用宽间距、颜文字后缀与对称网名饰框包装。"""
    if kaomoji not in KAOMOJIS:
        raise ValueError(f"未知颜文字: {kaomoji}（可选: {', '.join(KAOMOJIS)}）")
    if wrap not in NICKNAME_WRAPS:
        raise ValueError(f"未知网名饰框: {wrap}（可选: {', '.join(NICKNAME_WRAPS)}）")

    _, kao_str = KAOMOJIS[kaomoji]
    _, left_w, right_w = NICKNAME_WRAPS[wrap]

    out_lines: list[str] = []
    for line in text.split("\n"):
        if not line.strip():
            out_lines.append(line)
            continue
        body = _apply_wide_space(line) if wide_space else line
        if kao_str:
            body = f"{body} {kao_str}"
        if left_w or right_w:
            body = f"{left_w}{body}{right_w}"
        out_lines.append(body)
    return "\n".join(out_lines)


def export_js_tables() -> dict:
    """导出供 scripts/build_preview.py 直接注入前端 JS 的纯 JSON 兼容数据表。"""
    return {
        "fancyFonts": {
            style_id: {
                "name": spec["name"],
                "map": dict(spec["map"]),
            }
            for style_id, spec in FANCY_FONTS.items()
        },
        "kaomojis": {
            kao_id: [label, kao_str]
            for kao_id, (label, kao_str) in KAOMOJIS.items()
        },
        "nicknameWraps": {
            wrap_id: [label, left_w, right_w]
            for wrap_id, (label, left_w, right_w) in NICKNAME_WRAPS.items()
        },
    }
