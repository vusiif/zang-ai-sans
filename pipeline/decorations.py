"""Unicode 特殊字符花纹装饰引擎（纯标准库、确定性、Windows 字体实测筛选）。

全部 Combining Marks 与装饰符均经过 Windows 常见默认字体（Segoe UI / Segoe UI Symbol /
Arial / Cambria / Microsoft YaHei / SimSun）cmap 实测，避免豆腐块（□）乱码。

结构:
  - GLYPH_DECORATIONS : 字符级花纹（通过 Unicode 组合附标叠加在字形上）
  - FRAMES            : 行首尾翼饰框
  - SEPARATORS        : 字间点缀符号
  - COMBO_PRESETS     : 开箱即用的组合风味预设
"""
from __future__ import annotations

import hashlib
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class DecorationSpec:
    id: str
    name: str
    desc: str
    marks: str = ""             # 固定叠加的 Combining Marks；动态模式留空
    dynamic: str | None = None  # "zalgo_light" / "zalgo_medium"


# 经 Windows 字体实测的轻量上下中组合符池（可控不撑爆行高）
_UP_MARKS = ("\u0303", "\u0307", "\u0308", "\u030a", "\u030c", "\u0311", "\u035b")
_MID_MARKS = ("\u0336", "\u0337", "\u0338")
_DOWN_MARKS = ("\u0323", "\u0324", "\u0325", "\u0330", "\u0332")

GLYPH_DECORATIONS: dict[str, DecorationSpec] = {
    "none": DecorationSpec("none", "无花纹", "仅保留字符本体"),
    "chrysanthemum": DecorationSpec(
        "chrysanthemum", "菊花花纹", "经典 U+0489 百万符环绕花纹", "\u0489"
    ),
    "halo": DecorationSpec(
        "halo", "虚线光环", "U+0488 十万符细密光环", "\u0488"
    ),
    "strikethrough": DecorationSpec(
        "strikethrough", "复古删线", "U+0336 中横贯穿线", "\u0336"
    ),
    "slash": DecorationSpec(
        "slash", "斜杠穿字", "U+0338 长斜杠穿字", "\u0338"
    ),
    "double_bar": DecorationSpec(
        "double_bar", "上下双线", "U+0305 上横线 + U+0332 下横线", "\u0305\u0332"
    ),
    "wave": DecorationSpec(
        "wave", "上下波浪", "U+0303 顶波浪 + U+0330 底波浪", "\u0303\u0330"
    ),
    "sparkle": DecorationSpec(
        "sparkle", "顶星芒", "U+20F0 顶部星芒点缀", "\u20f0"
    ),
    "bubbles": DecorationSpec(
        "bubbles", "双环泡泡", "U+030A 顶圆环 + U+0325 底圆环", "\u030a\u0325"
    ),
    "zigzag": DecorationSpec(
        "zigzag", "顶部闪电", "U+035B 折线闪电顶纹", "\u035b"
    ),
    "enclose_diamond": DecorationSpec(
        "enclose_diamond", "菱形套字", "U+20DF 菱形花框套字", "\u20df"
    ),
    "enclose_circle": DecorationSpec(
        "enclose_circle", "圆圈套字", "U+20DD 圆圈套字", "\u20dd"
    ),
    "enclose_square": DecorationSpec(
        "enclose_square", "方框套字", "U+20DE 方框套字", "\u20de"
    ),
    "zalgo_light": DecorationSpec(
        "zalgo_light", "轻度飘逸", "上下各 1 枚轻盈符文（不撑爆行高）", dynamic="zalgo_light"
    ),
    "zalgo_medium": DecorationSpec(
        "zalgo_medium", "中度故障", "上下 1–2 枚 + 贯穿线（可控故障风）", dynamic="zalgo_medium"
    ),
}

FRAMES: dict[str, tuple[str, str, str]] = {
    "none": ("无饰框", "", ""),
    "flower": ("花朵", "✿ ", " ✿"),
    "star": ("实心星", "★ ", " ★"),
    "sparkle": ("星芒", "✦ ", " ✦"),
    "music": ("音符", "♪ ", " ♫"),
    "snow": ("雪花", "❄ ", " ❄"),
    "cross": ("十字架", "✞ ", " ✞"),
    "heart": ("爱心", "♡ ", " ♡"),
    "corner": ("直角引号", "『", "』"),
    "wing_star": ("双星翼", "✧★ ", " ★✧"),
}

SEPARATORS: dict[str, tuple[str, str]] = {
    "none": ("无间隔", ""),
    "dot": ("中圆点", "·"),
    "star": ("星芒点", "✦"),
    "heart": ("小心心", "♡"),
    "flower": ("小花朵", "✿"),
    "tilde": ("波浪", "～"),
}

# 一键组合风味预设（供 CLI 与 HTML 预览器共享，覆盖全部 10 个独立风格层）
COMBO_PRESETS: dict[str, dict] = {
    "clean_classic": {
        "name": "清淡经典",
        "single": "primary",
        "single_rate": 0.75,
        "split": "off",
        "split_rate": 0.0,
        "compound": True,
        "kana": "off",
        "kana_rate": 0.0,
        "iter_mark": False,
        "emoji": "off",
        "emoji_rate": 0.0,
        "pun": "off",
        "pun_rate": 0.0,
        "abbrev": "off",
        "abbrev_rate": 0.0,
        "scramble": False,
        "scramble_rate": 0.0,
        "fancy": "none",
        "cascade": False,
        "deco": "none",
        "deco_rate": 1.0,
        "frame": "none",
        "sep": "none",
        "kaomoji": "none",
        "wrap": "none",
        "wide_space": False,
    },
    "zang_ai_full": {
        "name": "纯正葬爱",
        "single": "primary",
        "single_rate": 1.0,
        "split": "pure",
        "split_rate": 0.25,
        "compound": True,
        "kana": "particle",
        "kana_rate": 0.75,
        "iter_mark": True,
        "emoji": "phrase",
        "emoji_rate": 1.0,
        "pun": "off",
        "pun_rate": 0.0,
        "abbrev": "off",
        "abbrev_rate": 0.0,
        "scramble": False,
        "scramble_rate": 0.0,
        "fancy": "none",
        "cascade": False,
        "deco": "chrysanthemum",
        "deco_rate": 1.0,
        "frame": "wing_star",
        "sep": "none",
        "kaomoji": "none",
        "wrap": "none",
        "wide_space": False,
    },
    "pun_meme": {
        "name": "抽象谐音梗",
        "single": "primary",
        "single_rate": 0.45,
        "split": "off",
        "split_rate": 0.0,
        "compound": True,
        "kana": "off",
        "kana_rate": 0.0,
        "iter_mark": False,
        "emoji": "phrase",
        "emoji_rate": 1.0,
        "pun": "phrase",
        "pun_rate": 1.0,
        "abbrev": "phrase",
        "abbrev_rate": 1.0,
        "scramble": False,
        "scramble_rate": 0.0,
        "fancy": "script",
        "cascade": False,
        "deco": "none",
        "deco_rate": 1.0,
        "frame": "none",
        "sep": "none",
        "kaomoji": "cat_star",
        "wrap": "none",
        "wide_space": False,
    },
    "wafuu_kana": {
        "name": "和风假名",
        "single": "primary",
        "single_rate": 0.65,
        "split": "off",
        "split_rate": 0.0,
        "compound": True,
        "kana": "all",
        "kana_rate": 1.0,
        "iter_mark": True,
        "emoji": "phrase",
        "emoji_rate": 0.80,
        "pun": "off",
        "pun_rate": 0.0,
        "abbrev": "off",
        "abbrev_rate": 0.0,
        "scramble": False,
        "scramble_rate": 0.0,
        "fancy": "none",
        "cascade": False,
        "deco": "none",
        "deco_rate": 1.0,
        "frame": "flower",
        "sep": "none",
        "kaomoji": "shy_cat",
        "wrap": "none",
        "wide_space": False,
    },
    "emoji_star": {
        "name": "象形星语",
        "single": "primary",
        "single_rate": 0.85,
        "split": "pure",
        "split_rate": 0.25,
        "compound": True,
        "kana": "particle",
        "kana_rate": 0.60,
        "iter_mark": False,
        "emoji": "all",
        "emoji_rate": 1.0,
        "pun": "off",
        "pun_rate": 0.0,
        "abbrev": "off",
        "abbrev_rate": 0.0,
        "scramble": False,
        "scramble_rate": 0.0,
        "fancy": "none",
        "cascade": False,
        "deco": "sparkle",
        "deco_rate": 0.60,
        "frame": "flower",
        "sep": "none",
        "kaomoji": "star_smile",
        "wrap": "none",
        "wide_space": False,
    },
    "typo_chaos": {
        "name": "汉字乱序体",
        "single": "primary",
        "single_rate": 0.35,
        "split": "off",
        "split_rate": 0.0,
        "compound": False,
        "kana": "off",
        "kana_rate": 0.0,
        "iter_mark": False,
        "emoji": "off",
        "emoji_rate": 0.0,
        "pun": "off",
        "pun_rate": 0.0,
        "abbrev": "off",
        "abbrev_rate": 0.0,
        "scramble": True,
        "scramble_rate": 0.55,
        "fancy": "none",
        "cascade": False,
        "deco": "none",
        "deco_rate": 1.0,
        "frame": "none",
        "sep": "none",
        "kaomoji": "none",
        "wrap": "none",
        "wide_space": False,
    },
    "pinyin_code": {
        "name": "黑话缩写",
        "single": "off",
        "single_rate": 0.0,
        "split": "off",
        "split_rate": 0.0,
        "compound": False,
        "kana": "off",
        "kana_rate": 0.0,
        "iter_mark": False,
        "emoji": "off",
        "emoji_rate": 0.0,
        "pun": "off",
        "pun_rate": 0.0,
        "abbrev": "all",
        "abbrev_rate": 0.45,
        "scramble": False,
        "scramble_rate": 0.0,
        "fancy": "circled",
        "cascade": False,
        "deco": "none",
        "deco_rate": 1.0,
        "frame": "none",
        "sep": "none",
        "kaomoji": "qwq",
        "wrap": "none",
        "wide_space": False,
    },
    "millennium_nick": {
        "name": "千禧网名",
        "single": "primary",
        "single_rate": 1.0,
        "split": "off",
        "split_rate": 0.0,
        "compound": True,
        "kana": "particle",
        "kana_rate": 1.0,
        "iter_mark": True,
        "emoji": "phrase",
        "emoji_rate": 1.0,
        "pun": "off",
        "pun_rate": 0.0,
        "abbrev": "off",
        "abbrev_rate": 0.0,
        "scramble": False,
        "scramble_rate": 0.0,
        "fancy": "double_struck",
        "cascade": False,
        "deco": "chrysanthemum",
        "deco_rate": 1.0,
        "frame": "none",
        "sep": "none",
        "kaomoji": "flower_cheer",
        "wrap": "star_tail",
        "wide_space": True,
    },
    "split_retro": {
        "name": "拆字复古",
        "single": "primary",
        "single_rate": 0.65,
        "split": "pure",
        "split_rate": 0.60,
        "compound": True,
        "kana": "off",
        "kana_rate": 0.0,
        "iter_mark": False,
        "emoji": "off",
        "emoji_rate": 0.0,
        "pun": "off",
        "pun_rate": 0.0,
        "abbrev": "off",
        "abbrev_rate": 0.0,
        "scramble": False,
        "scramble_rate": 0.0,
        "fancy": "none",
        "cascade": False,
        "deco": "double_bar",
        "deco_rate": 1.0,
        "frame": "corner",
        "sep": "none",
        "kaomoji": "none",
        "wrap": "none",
        "wide_space": False,
    },
    "melancholy_strike": {
        "name": "忧郁删线",
        "single": "random",
        "single_rate": 0.85,
        "split": "pure",
        "split_rate": 0.20,
        "compound": True,
        "kana": "particle",
        "kana_rate": 0.80,
        "iter_mark": True,
        "emoji": "phrase",
        "emoji_rate": 1.0,
        "pun": "off",
        "pun_rate": 0.0,
        "abbrev": "off",
        "abbrev_rate": 0.0,
        "scramble": False,
        "scramble_rate": 0.0,
        "fancy": "fraktur",
        "cascade": False,
        "deco": "strikethrough",
        "deco_rate": 1.0,
        "frame": "music",
        "sep": "dot",
        "kaomoji": "wipe_tears",
        "wrap": "none",
        "wide_space": False,
    },
    "diamond_badge": {
        "name": "菱形花框",
        "single": "primary",
        "single_rate": 0.90,
        "split": "off",
        "split_rate": 0.0,
        "compound": True,
        "kana": "off",
        "kana_rate": 0.0,
        "iter_mark": False,
        "emoji": "off",
        "emoji_rate": 0.0,
        "pun": "off",
        "pun_rate": 0.0,
        "abbrev": "off",
        "abbrev_rate": 0.0,
        "scramble": False,
        "scramble_rate": 0.0,
        "fancy": "fullwidth",
        "cascade": False,
        "deco": "enclose_diamond",
        "deco_rate": 1.0,
        "frame": "sparkle",
        "sep": "none",
        "kaomoji": "none",
        "wrap": "none",
        "wide_space": False,
    },
    "cyber_glitch": {
        "name": "可控故障",
        "single": "random",
        "single_rate": 1.0,
        "split": "all",
        "split_rate": 0.25,
        "compound": True,
        "kana": "all",
        "kana_rate": 0.50,
        "iter_mark": True,
        "emoji": "phrase",
        "emoji_rate": 0.80,
        "pun": "all",
        "pun_rate": 0.40,
        "abbrev": "phrase",
        "abbrev_rate": 0.80,
        "scramble": False,
        "scramble_rate": 0.0,
        "fancy": "double_struck",
        "cascade": True,
        "deco": "zalgo_medium",
        "deco_rate": 0.85,
        "frame": "none",
        "sep": "none",
        "kaomoji": "none",
        "wrap": "dagger_dot",
        "wide_space": False,
    },
}


def _det_hash(seed: int, index: int, ch: str, salt: str = "") -> int:
    h = hashlib.blake2b(
        f"{seed}:{index}:{ord(ch)}:{salt}".encode("utf-8"), digest_size=8
    ).digest()
    return int.from_bytes(h, "big")


def is_emoji_char(ch: str) -> bool:
    """判定是否为彩色 Emoji 图形或 Emoji 控制符（不应被叠加组合花纹）。"""
    if not ch:
        return False
    cp = ord(ch)
    if ch in ("\ufe0f", "\u200d", "\u20e3") or cp >= 0x1F000:
        return True
    if 0x2300 <= cp <= 0x23FF or 0x2600 <= cp <= 0x27BF or 0x2B00 <= cp <= 0x2BFF:
        return True
    return False


def _iter_grapheme_clusters(line: str) -> list[str]:
    """将单行切分为完整字素簇（保护国旗区域指示符、肤色修饰符、ZWJ、键帽与组合附标）。"""
    clusters: list[str] = []
    n = len(line)
    i = 0
    while i < n:
        ch = line[i]
        cp = ord(ch)
        buf = [ch]
        j = i + 1
        # 国旗成对 Regional Indicator (U+1F1E6..U+1F1FF)
        if 0x1F1E6 <= cp <= 0x1F1FF and j < n and 0x1F1E6 <= ord(line[j]) <= 0x1F1FF:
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
        clusters.append("".join(buf))
        i = j
    return clusters


def is_decoratable(ch: str) -> bool:
    """仅对文字本体加花纹，跳过空白、控制符、标点与彩色 Emoji。"""
    if not ch or ch.isspace() or is_emoji_char(ch):
        return False
    cat = unicodedata.category(ch)
    if cat[0] in ("C", "Z", "P", "M"):
        return False
    return True


def decorate_char(ch: str, style: str, *, seed: int = 42, index: int = 0) -> str:
    """对单个字符叠加指定花纹（确定性）。"""
    spec = GLYPH_DECORATIONS.get(style)
    if spec is None:
        raise ValueError(f"未知花纹预设: {style}（可选: {', '.join(GLYPH_DECORATIONS)}）")
    if style == "none" or not is_decoratable(ch):
        return ch
    if spec.dynamic is None:
        return ch + spec.marks

    h1 = _det_hash(seed, index, ch, "u1")
    h2 = _det_hash(seed, index, ch, "d1")
    if spec.dynamic == "zalgo_light":
        return ch + _UP_MARKS[h1 % len(_UP_MARKS)] + _DOWN_MARKS[h2 % len(_DOWN_MARKS)]

    # zalgo_medium: 1–2 顶 + 可选中线 + 1–2 底（温和可控）
    h3 = _det_hash(seed, index, ch, "m1")
    h4 = _det_hash(seed, index, ch, "u2")
    h5 = _det_hash(seed, index, ch, "d2")
    marks = [_UP_MARKS[h1 % len(_UP_MARKS)]]
    if h4 % 2 == 0:
        m2 = _UP_MARKS[h4 % len(_UP_MARKS)]
        if m2 != marks[0]:
            marks.append(m2)
    if h3 % 3 != 0:
        marks.append(_MID_MARKS[h3 % len(_MID_MARKS)])
    d1 = _DOWN_MARKS[h2 % len(_DOWN_MARKS)]
    marks.append(d1)
    if h5 % 2 == 0:
        d2 = _DOWN_MARKS[h5 % len(_DOWN_MARKS)]
        if d2 != d1:
            marks.append(d2)
    return ch + "".join(marks)


def apply_decorations(
    text: str,
    *,
    deco: str = "none",
    deco_rate: float = 1.0,
    frame: str = "none",
    sep: str = "none",
    seed: int = 42,
) -> str:
    """对整段文本逐行应用字符花纹、字间点缀与行饰框。"""
    if deco not in GLYPH_DECORATIONS:
        raise ValueError(f"未知花纹: {deco}")
    if frame not in FRAMES:
        raise ValueError(f"未知饰框: {frame}")
    if sep not in SEPARATORS:
        raise ValueError(f"未知分隔符: {sep}")

    _, left_f, right_f = FRAMES[frame]
    _, sep_ch = SEPARATORS[sep]

    out_lines: list[str] = []
    global_idx = 0
    for line in text.split("\n"):
        if not line.strip():
            out_lines.append(line)
            continue
        raw_clusters = _iter_grapheme_clusters(line)
        styled_clusters: list[str] = []
        cluster_meta: list[tuple[str, bool, bool]] = []
        for cl in raw_clusters:
            base = cl[0]
            # 键帽序列（如 1️⃣）、国旗或任何含 Emoji 成分的字素簇不叠加花纹
            cl_is_emoji = is_emoji_char(base) or "\u20e3" in cl or "\u200d" in cl or "\ufe0f" in cl
            cl_decoratable = (not cl_is_emoji) and is_decoratable(base)
            global_idx += 1
            if deco != "none" and cl_decoratable:
                r = (_det_hash(seed, global_idx, base, "rate") % 10000) / 10000.0
                if r < deco_rate:
                    styled = decorate_char(base, deco, seed=seed, index=global_idx) + cl[1:]
                else:
                    styled = cl
            else:
                styled = cl
            styled_clusters.append(styled)
            cluster_meta.append((cl, cl_decoratable, cl_is_emoji))

        if sep_ch:
            joined_parts: list[str] = []
            for i, piece in enumerate(styled_clusters):
                joined_parts.append(piece)
                if i + 1 < len(styled_clusters):
                    cl_cur, dec_cur, em_cur = cluster_meta[i]
                    cl_nxt, dec_nxt, em_nxt = cluster_meta[i + 1]
                    if (
                        (dec_cur or em_cur)
                        and (dec_nxt or em_nxt)
                        # 相邻两个相同 Emoji（如 ⭐⭐）保持紧贴，不在中间插分隔符
                        and not (em_cur and cl_cur == cl_nxt)
                    ):
                        joined_parts.append(sep_ch)
            body = "".join(joined_parts)
        else:
            body = "".join(styled_clusters)
        out_lines.append(f"{left_f}{body}{right_f}")
    return "\n".join(out_lines)
