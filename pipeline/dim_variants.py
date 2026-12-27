"""维度 1：异体字 / 繁简变体 + confusables 补充源。

来源：Unihan kTraditionalVariant / kZVariant / kSemanticVariant，
      Unicode confusables.txt（方向已反转：正常字 -> 形近源字符）。
"""
from __future__ import annotations

from pathlib import Path

from . import display, rarity

ROOT = Path(__file__).resolve().parents[1]
CONFUSABLES = ROOT / "data" / "raw" / "confusables.txt"

# (子类, 分数) —— 来源串含版本号，由 build 注入 ctx 后在此拼接
_SUBTYPES = (("traditional", 1.0), ("z", 0.9), ("semantic", 0.8),
             ("confusable", 0.7))


def load_confusables() -> dict[str, list[str]]:
    """正常字 -> 形近源字符（仅单对单条目，去重保序）。"""
    out: dict[str, list[str]] = {}
    if not CONFUSABLES.exists():
        return out
    with open(CONFUSABLES, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            body = line.split("#", 1)[0]
            fields = [p.strip() for p in body.split(";")]
            if len(fields) < 2 or not fields[0] or not fields[1]:
                continue
            src, tgt = fields[0].split(), fields[1].split()
            if len(src) != 1 or len(tgt) != 1:
                continue
            try:
                s, t = chr(int(src[0], 16)), chr(int(tgt[0], 16))
            except ValueError:
                continue
            if s != t and s not in out.setdefault(t, []):
                out[t].append(s)
    return out


def generate(orig: str, ctx) -> list[tuple[str, str, float, str]]:
    ver = ctx.unihan_ver
    sources = {
        "traditional": f"Unihan {ver} kTraditionalVariant",
        "z": f"Unihan {ver} kZVariant",
        "semantic": f"Unihan {ver} kSemanticVariant",
        "confusable": "Unicode confusables.txt",
    }
    out: list[tuple[str, str, float, str]] = []
    for subtype, score in _SUBTYPES:
        if subtype == "confusable":
            targets = ctx.confusable.get(orig, [])
        else:
            targets = ctx.variants.get(orig, {}).get(subtype, [])
        for t in targets:
            if rarity.check_writing(orig, t) is None:
                continue
            if not display.displayable(t):
                continue
            out.append((t, subtype, score, sources[subtype]))
    return out
