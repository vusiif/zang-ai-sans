"""维度 3：形近生僻字 / 跨语种借形（本地渲染 + IoU 暴力检索）。

候选池：CJK 基本区/扩展A/兼容区 + 康熙部首/部首补充 + 注音 + 假名 +
谚文 + 希腊 + 数学运算符 + 字母式符号 + 带圈数字 + 全角形式 +
CJK 符号（含 々），经三重过滤：
    1) 字体 cmap 有字形；2) 非一级字（生僻方向）；3) Windows 默认字体可显示。
"""
from __future__ import annotations

from . import display, rarity

RANGES = (
    (0x4E00, 0x9FFF),   # CJK 基本区
    (0x3400, 0x4DBF),   # CJK 扩展 A
    (0xF900, 0xFAFF),   # 兼容表意文字
    (0x2F00, 0x2FDF),   # 康熙部首
    (0x2E80, 0x2EFF),   # 部首补充
    (0x3000, 0x303F),   # CJK 符号与标点（含 々）
    (0x3040, 0x309F),   # 平假名
    (0x30A0, 0x30FF),   # 片假名
    (0x31F0, 0x31FF),   # 片假名音标扩展
    (0x3100, 0x312F),   # 注音符号
    (0x31A0, 0x31BF),   # 注音符号扩展
    (0xAC00, 0xD7A3),   # 谚文音节
    (0x0370, 0x03FF),   # 希腊字母（兀 -> π）
    (0x2200, 0x22FF),   # 数学运算符
    (0x2100, 0x214F),   # 字母式符号
    (0x2460, 0x24FF),   # 带圈数字
    (0xFF00, 0xFFEF),   # 全角/半角形式
)


def build_pool(font_cmap: set[int]) -> list[str]:
    pool: list[str] = []
    for lo, hi in RANGES:
        for cp in range(lo, hi + 1):
            if cp not in font_cmap:
                continue
            ch = chr(cp)
            if ch in rarity.LEVEL1:
                continue
            if not display.displayable(ch):
                continue
            pool.append(ch)
    return pool


def generate(orig: str, ctx) -> list[tuple[str, str, float, str]]:
    if ctx.visual is None:
        return []
    out: list[tuple[str, str, float, str]] = []
    for w, score in ctx.visual.top(orig, ctx.top + 5):
        if score >= 0.98 or rarity.check_writing(orig, w) is None:
            continue
        out.append((w, "形近", score, "Noto Sans CJK 渲染 IoU"))
        if len(out) >= ctx.top:
            break
    return out


# ---- 谚文（韩文）单独交付：不做 Windows 可显示过滤 ----
# 默认 Windows 字体 cmap 无谚文（见 PROGRESS.md 实测），故不进主词库，
# 单独输出 candidates/visual_hangul.tsv，由使用方自行决定展示环境。

HANGUL_RANGE = (0xAC00, 0xD7A3)


def build_hangul_pool(font_cmap: set[int]) -> list[str]:
    """谚文音节池：仅按字体 cmap 过滤（Noto 有字形即收）。"""
    return [chr(cp) for cp in range(HANGUL_RANGE[0], HANGUL_RANGE[1] + 1)
            if cp in font_cmap]


def generate_hangul(orig: str, ctx) -> list[tuple[str, str, float, str]]:
    if getattr(ctx, "hangul", None) is None:
        return []
    return [(w, "形近(谚文)", score, "Noto Sans CJK 渲染 IoU")
            for w, score in ctx.hangul.top(orig, ctx.top)]


# ---- 非 CJK 符号与跨语种借形专项池（二审 #6：提升高频字“千禧味”召回）----
# 独立成池避免被 2 万+ CJK 汉字淹没，使用 2px 软覆盖度 + 精确 IoU 融合评分；
# 仍严格遵守：Noto 有字形 + 非一级字 + Windows 默认字体 cmap 可显示。

SYMBOL_RANGES = (
    (0x00A1, 0x00FF),   # Latin-1 Supplement 符号与字母
    (0x0100, 0x024F),   # Latin Extended-A/B
    (0x0370, 0x03FF),   # 希腊字母
    (0x0400, 0x04FF),   # 西里尔字母
    (0x2010, 0x206F),   # 常用标点符号
    (0x2100, 0x214F),   # 字母式符号
    (0x2150, 0x218F),   # 数字形式（含罗马数字）
    (0x2190, 0x21FF),   # 箭头
    (0x2200, 0x22FF),   # 数学运算符
    (0x2460, 0x24FF),   # 带圈数字/字母
    (0x2500, 0x257F),   # 制表符
    (0x2600, 0x26FF),   # 杂项符号
    (0x2E80, 0x2EFF),   # CJK 部首补充
    (0x2F00, 0x2FDF),   # 康熙部首
    (0x3000, 0x303F),   # CJK 符号与标点（含 々）
    (0x3040, 0x309F),   # 平假名
    (0x30A0, 0x30FF),   # 片假名
    (0x3100, 0x312F),   # 注音符号
    (0x31A0, 0x31BF),   # 注音符号扩展
    (0x31C0, 0x31EF),   # CJK 笔画
    (0x31F0, 0x31FF),   # 片假名音标扩展
    (0xFF01, 0xFFEF),   # 全角/半角形式（跳过全角空格 U+FF00/3000）
)


def build_symbol_pool(font_cmap: set[int]) -> list[str]:
    pool: list[str] = []
    seen: set[int] = set()
    for lo, hi in SYMBOL_RANGES:
        for cp in range(lo, hi + 1):
            if cp in seen or cp not in font_cmap:
                continue
            ch = chr(cp)
            if ch.isspace() or ch in rarity.LEVEL1:
                continue
            if not display.displayable(ch):
                continue
            seen.add(cp)
            pool.append(ch)
    return pool


def generate_symbols(orig: str, ctx) -> list[tuple[str, str, float, str]]:
    if getattr(ctx, "symbols", None) is None:
        return []
    out: list[tuple[str, str, float, str]] = []
    for w, score in ctx.symbols.top_soft(orig, ctx.top + 5):
        if score >= 0.98 or rarity.check_writing(orig, w) is None:
            continue
        out.append((w, "形近(符号)", score, "Noto Sans CJK 符号软IoU"))
        if len(out) >= ctx.top:
            break
    return out
