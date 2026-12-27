"""维度 4：谐音替换（Unihan kMandarin 同音字）。

- 原字读音：优先 kMandarin，缺失时回退 kHanyuPinlu；
- 同音索引：读音基式（去声调）-> [(字, 完整带调拼音)]，构建时排序去重；
- 分数：同音同调 1.0，同音异调 0.75。
"""
from __future__ import annotations

import unicodedata

from . import display, rarity


def _base(pinyin: str) -> str:
    decomposed = unicodedata.normalize("NFD", pinyin.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def build_index(readings: dict) -> dict[str, list[tuple[str, str]]]:
    """读音基式 -> [(字, 完整小写带调拼音)]（排序去重，确定性）。"""
    index: dict[str, set[tuple[str, str]]] = {}
    for ch, rec in readings.items():
        pinyins = list(rec["mandarin"]) + [py for py, _ in rec["pinlu"]]
        for py in pinyins:
            key = _base(py)
            if key:
                index.setdefault(key, set()).add((ch, py.lower()))
    return {k: sorted(v, key=lambda p: (ord(p[0]), p[1]))
            for k, v in index.items()}


def generate(orig: str, ctx) -> list[tuple[str, str, float, str]]:
    rec = ctx.readings.get(orig, {})
    orig_pys = [py.lower() for py in rec.get("mandarin", [])]
    if not orig_pys:
        orig_pys = [py.lower() for py, _ in rec.get("pinlu", [])]
    if not orig_pys:
        return []
    source = f"Unihan {ctx.unihan_ver} kMandarin"
    out: list[tuple[str, str, float, str]] = []
    seen: set[str] = set()
    for py in orig_pys:
        for ch, cand_py in ctx.homophone_index.get(_base(py), ()):
            if ch == orig or ch in seen:
                continue
            if rarity.check_writing(orig, ch) is None:
                continue
            if not display.displayable(ch):
                continue
            seen.add(ch)
            if cand_py == py:
                out.append((ch, "同音", 1.0, source))
            else:
                out.append((ch, "同音异调", 0.75, source))
    return out
