#!/usr/bin/env python3
"""风格层 2 / 3 / 5 文本特效单元测试（纯标准库，可供本地与 CI 运行）。

检查项:
  1. FANCY_FONTS 6 套花体全 62 个 ASCII 字母数字映射合法性（无 Cn/Co/Cs、长度一致、BMP 例外精确）
  2. scramble_hanzi 乱序阅读：保长、首尾字固定、每段汉字多重集守恒、非汉字边界不变、确定性
  3. apply_packaging 包装：组合附标附着、相同 Emoji（如 ⭐⭐）紧贴、颜文字后缀、对称网名饰框、宽间距
  4. export_js_tables() 结构完整性与 JSON 序列化往返校验
  5. 源码编码校验（UTF-8 无 BOM、LF 换行）
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import json
import re
import string
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.text_fx import (  # noqa: E402
    FANCY_FONTS,
    KAOMOJIS,
    NICKNAME_WRAPS,
    apply_packaging,
    export_js_tables,
    scramble_hanzi,
    stylize_alnum,
)

ASCII_62 = string.ascii_uppercase + string.ascii_lowercase + string.digits
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")


def test_fancy_fonts(errors: list[str]) -> None:
    expected_styles = {"none", "script", "fraktur", "double_struck", "circled", "fullwidth"}
    if set(FANCY_FONTS.keys()) != expected_styles:
        errors.append(f"FANCY_FONTS 风格集合不匹配: {set(FANCY_FONTS.keys())}")
        return

    for style, spec in FANCY_FONTS.items():
        if not spec.get("name"):
            errors.append(f"FANCY_FONTS[{style!r}] 缺少 name")
        mp = spec.get("map", {})
        if set(mp.keys()) != set(ASCII_62) or len(mp) != 62:
            errors.append(f"FANCY_FONTS[{style!r}] 映射键不是精确 62 个 ASCII 字母数字")
            continue

        styled = stylize_alnum(ASCII_62, style)
        if len(styled) != len(ASCII_62):
            errors.append(f"stylize_alnum({style!r}) 输出长度不匹配: {len(styled)} != {len(ASCII_62)}")

        for src_ch, dst_ch in zip(ASCII_62, styled):
            if mp[src_ch] != dst_ch:
                errors.append(f"stylize_alnum({style!r}) 与 map 不一致: {src_ch!r}")
            cat = unicodedata.category(dst_ch)
            if cat in ("Cn", "Co", "Cs"):
                errors.append(
                    f"FANCY_FONTS[{style!r}] 含无效码位: {src_ch!r} -> U+{ord(dst_ch):04X} ({cat})"
                )

    # 抽检关键 BMP 例外码位（Fraktur C/H/I/R/Z，Double-Struck C/H/N/P/Q/R/Z）
    fraktur_check = stylize_alnum("CHIRZ", "fraktur")
    if fraktur_check != "\u212d\u210c\u2111\u211c\u2128":
        errors.append(f"fraktur BMP 例外错误: {fraktur_check!r}")

    ds_check = stylize_alnum("CHNPQRZ09", "double_struck")
    if ds_check != "\u2102\u210d\u2115\u2119\u211a\u211d\u2124\U0001d7d8\U0001d7e1":
        errors.append(f"double_struck BMP 例外或数字错误: {ds_check!r}")

    circled_check = stylize_alnum("AZaz019", "circled")
    if circled_check != "ⒶⓏⓐⓩ⓪①⑨":
        errors.append(f"circled 映射错误: {circled_check!r}")

    fullwidth_check = stylize_alnum("AZaz09", "fullwidth")
    if fullwidth_check != "ＡＺａｚ０９":
        errors.append(f"fullwidth 映射错误: {fullwidth_check!r}")

    # 混合中英标点仅变换 ASCII 字母数字，其余字符保持不变
    mixed = "葬爱家族 ZangAi2026! ⭐"
    mixed_out = stylize_alnum(mixed, "script")
    if not mixed_out.startswith("葬爱家族 ") or not mixed_out.endswith("! ⭐"):
        errors.append(f"stylize_alnum 破坏了非 ASCII 内容: {mixed_out!r}")
    if len(mixed_out) != len(mixed):
        errors.append("stylize_alnum 混合文本长度变化")

    # 非法风格应抛 ValueError
    try:
        stylize_alnum("abc", "nonexistent_style")
        errors.append("stylize_alnum 未对非法 style 抛出 ValueError")
    except ValueError:
        pass


def test_scramble_hanzi(errors: list[str]) -> None:
    samples = [
        "研究表明，汉字的顺序并不一定能够影响阅读！",
        "一二三，四五六七，Hello世界和平共处123，⭐火星文字典⭐，のあいう",
        "葬爱家族永远是青春里最闪耀的记忆啊",
        "短词 测试 三字词",
        "",
    ]
    for sample in samples:
        out1 = scramble_hanzi(sample, rate=0.5, seed=42)
        out2 = scramble_hanzi(sample, rate=0.5, seed=42)
        if out1 != out2:
            errors.append(f"scramble_hanzi 非确定性: {sample!r}")
        if len(out1) != len(sample):
            errors.append(f"scramble_hanzi 改变总长度: {len(out1)} != {len(sample)}")

        # 非汉字片段与边界必须逐一完全一致
        orig_parts = re.split(r"([\u4e00-\u9fff]+)", sample)
        out_parts = re.split(r"([\u4e00-\u9fff]+)", out1)
        if len(orig_parts) != len(out_parts):
            errors.append(f"scramble_hanzi 破坏了汉字/非汉字切分边界: {sample!r}")
            continue

        for op, np_ in zip(orig_parts, out_parts):
            if not CJK_RUN_RE.fullmatch(op):
                if op != np_:
                    errors.append(f"scramble_hanzi 修改了非汉字片段: {op!r} -> {np_!r}")
            else:
                if len(op) != len(np_):
                    errors.append(f"scramble_hanzi 改变汉字片段长度: {op!r} -> {np_!r}")
                elif len(op) < 4:
                    if op != np_:
                        errors.append(f"scramble_hanzi 修改了短于 4 字的片段: {op!r} -> {np_!r}")
                else:
                    if op[0] != np_[0] or op[-1] != np_[-1]:
                        errors.append(f"scramble_hanzi 改变了首尾汉字: {op!r} -> {np_!r}")
                    if Counter(op) != Counter(np_):
                        errors.append(f"scramble_hanzi 破坏了多重集: {op!r} -> {np_!r}")

    # rate=0 恒等；rate=1 对长度 >= 4 且内部字不同的片段必然发生交换且不重复交换同一字
    s = "研究表明汉字顺序"
    if scramble_hanzi(s, rate=0.0, seed=42) != s:
        errors.append("scramble_hanzi rate=0.0 未保持原样")
    s_full = scramble_hanzi(s, rate=1.0, seed=42)
    # 下标 0='研', (1,2)='究表'->'表究', (3,4)='明汉'->'汉明', (5,6)='字顺'->'顺字', 7='序'
    expected_full = "研表究汉明顺字序"
    if s_full != expected_full:
        errors.append(f"scramble_hanzi rate=1.0 交换步进错误: {s_full!r} != {expected_full!r}")


def test_packaging(errors: list[str]) -> None:
    if len(KAOMOJIS) != 13 or "none" not in KAOMOJIS:
        errors.append(f"KAOMOJIS 应含 none + 12 项，实际 {len(KAOMOJIS)} 项")
    if len(NICKNAME_WRAPS) != 9 or "none" not in NICKNAME_WRAPS:
        errors.append(f"NICKNAME_WRAPS 应含 none + 8 项，实际 {len(NICKNAME_WRAPS)} 项")

    # 禁用的缺字字符（爪哇文 ꧁꧂、藏文 ༺༻）不得出现
    forbidden = set("\ua9c1\ua9c2\u0f3a\u0f3b")
    for wid, (label, lw, rw) in NICKNAME_WRAPS.items():
        if not label:
            errors.append(f"NICKNAME_WRAPS[{wid!r}] 标签为空")
        for ch in lw + rw:
            if ch in forbidden or unicodedata.category(ch) in ("Cn", "Co", "Cs"):
                errors.append(f"NICKNAME_WRAPS[{wid!r}] 含禁用/非法字符: U+{ord(ch):04X}")

    for kid, (label, kstr) in KAOMOJIS.items():
        if not label:
            errors.append(f"KAOMOJIS[{kid!r}] 标签为空")
        for ch in kstr:
            if unicodedata.category(ch) in ("Cn", "Co", "Cs"):
                errors.append(f"KAOMOJIS[{kid!r}] 含非法字符: U+{ord(ch):04X}")

    # wide_space: 保持组合附标紧贴基字符
    marked = "火\u0489星\u0489文\u0489"
    spaced_marked = apply_packaging(marked, wide_space=True)
    if spaced_marked != "火\u0489 星\u0489 文\u0489":
        errors.append(f"wide_space 拆分了组合附标: {spaced_marked!r}")

    # wide_space: 多重 Zalgo 附标保持附着
    zalgo = "爱\u0303\u0336\u0323你\u0307\u0325"
    spaced_zalgo = apply_packaging(zalgo, wide_space=True)
    if spaced_zalgo != "爱\u0303\u0336\u0323 你\u0307\u0325":
        errors.append(f"wide_space 拆分了多重组合附标: {spaced_zalgo!r}")

    # wide_space: 相同相邻 Emoji（⭐⭐ / ⭐\ufe0f⭐\ufe0f）保持紧贴，不同 Emoji 正常加空格
    emoji_pair = "火⭐⭐星"
    spaced_pair = apply_packaging(emoji_pair, wide_space=True)
    if spaced_pair != "火 ⭐⭐ 星":
        errors.append(f"wide_space 拆分了相同相邻 Emoji: {spaced_pair!r}")

    emoji_fe0f = "⭐\ufe0f⭐\ufe0f"
    spaced_fe0f = apply_packaging(emoji_fe0f, wide_space=True)
    if spaced_fe0f != "⭐\ufe0f⭐\ufe0f":
        errors.append(f"wide_space 拆分了带 FE0F 的相同相邻 Emoji: {spaced_fe0f!r}")

    emoji_diff = "⭐🌙"
    spaced_diff = apply_packaging(emoji_diff, wide_space=True)
    if spaced_diff != "⭐ 🌙":
        errors.append(f"wide_space 未在不同 Emoji 间加空格: {spaced_diff!r}")

    # wide_space: 已有空格不叠加多余空格
    already_spaced = "火 星"
    if apply_packaging(already_spaced, wide_space=True) != "火 星":
        errors.append("wide_space 在已有空格旁重复插空格")

    # 组合：宽间距 + 颜文字 + 对称网名饰框 + 多行含空行
    multi = "火星文\n\n葬爱"
    packaged = apply_packaging(multi, kaomoji="cat_star", wrap="star_tail", wide_space=True)
    expected_multi = "★彡 火 星 文 (*ΦωΦ*) 彡★\n\n★彡 葬 爱 (*ΦωΦ*) 彡★"
    if packaged != expected_multi:
        errors.append(f"apply_packaging 组合输出错误: {packaged!r} != {expected_multi!r}")

    # 非法参数应抛 ValueError
    try:
        apply_packaging("测试", kaomoji="bad_kao")
        errors.append("apply_packaging 未对非法 kaomoji 抛出 ValueError")
    except ValueError:
        pass
    try:
        apply_packaging("测试", wrap="bad_wrap")
        errors.append("apply_packaging 未对非法 wrap 抛出 ValueError")
    except ValueError:
        pass


def test_export_js_tables(errors: list[str]) -> None:
    tables = export_js_tables()
    expected_keys = {"fancyFonts", "kaomojis", "nicknameWraps"}
    if set(tables.keys()) != expected_keys:
        errors.append(f"export_js_tables 顶层键不匹配: {set(tables.keys())}")
        return

    try:
        dumped = json.dumps(tables, ensure_ascii=False)
        reloaded = json.loads(dumped)
    except (TypeError, ValueError) as exc:
        errors.append(f"export_js_tables JSON 序列化失败: {exc}")
        return

    if reloaded != tables:
        errors.append("export_js_tables JSON 往返不一致")

    for style_id, entry in reloaded["fancyFonts"].items():
        if set(entry.keys()) != {"name", "map"}:
            errors.append(f"fancyFonts[{style_id!r}] 键应为 name/map，实际 {set(entry.keys())}")
        if len(entry["map"]) != 62 or set(entry["map"].keys()) != set(ASCII_62):
            errors.append(f"fancyFonts[{style_id!r}].map 不是精确 62 字符映射")

    if len(reloaded["kaomojis"]) != len(KAOMOJIS):
        errors.append("export_js_tables kaomojis 数量不匹配")
    if len(reloaded["nicknameWraps"]) != len(NICKNAME_WRAPS):
        errors.append("export_js_tables nicknameWraps 数量不匹配")


def test_file_encoding(errors: list[str]) -> None:
    for rel in ("pipeline/text_fx.py", "scripts/test_text_fx.py"):
        raw = (ROOT / rel).read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"{rel} 包含 UTF-8 BOM")
        if b"\r\n" in raw:
            errors.append(f"{rel} 包含 CRLF 换行（应为 LF）")
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"{rel} 非有效 UTF-8: {exc}")


def main() -> int:
    errors: list[str] = []
    test_fancy_fonts(errors)
    test_scramble_hanzi(errors)
    test_packaging(errors)
    test_export_js_tables(errors)
    test_file_encoding(errors)

    print("=" * 60)
    print(
        f"TextFX 测试: fancyFonts={len(FANCY_FONTS)}, "
        f"kaomojis={len(KAOMOJIS) - 1}+none, "
        f"nicknameWraps={len(NICKNAME_WRAPS) - 1}+none"
    )
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条:")
        for err in errors:
            print("  ✗", err)
        print("=" * 60)
        return 1
    print("✓ Style Layers 2/3/5 文本特效与 JS 导出校验全部通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
