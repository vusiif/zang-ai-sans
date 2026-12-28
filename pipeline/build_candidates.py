"""生成四维候选池：python -m pipeline.build_candidates [--dims ...] [--top N]

输出：
    candidates/variants.tsv       维度1 异体/繁简变体（含 confusables 补充）
    candidates/homophones.tsv     维度4 谐音
    candidates/ids.tsv            维度2 加偏旁/换偏旁
    candidates/visual.tsv         维度3 形近生僻字/跨语种借形（Windows 可显示）
    candidates/visual_hangul.tsv  谚文形近候选（单独交付，不进主词库）
    char_freq.tsv                 kHanyuPinlu 汇总字频（人工精筛排序用）
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from . import (dim_homophone, dim_ids, dim_variants, dim_visual, display,
               rarity, render)
from .ids_io import IdsIndex
from .unihan_io import load_readings, load_variants

ROOT = Path(__file__).resolve().parents[1]
CAND_DIR = ROOT / "candidates"

DIM_GENERATORS = {
    "variants": dim_variants.generate,
    "homophone": dim_homophone.generate,
    "ids": dim_ids.generate,
    "visual": dim_visual.generate,
    "symbols": dim_visual.generate_symbols,
    "hangul": dim_visual.generate_hangul,
}
DIM_FILES = {
    "variants": "variants.tsv",
    "homophone": "homophones.tsv",
    "ids": "ids.tsv",
    "visual": "visual.tsv",
    "symbols": "visual_symbols.tsv",
    "hangul": "visual_hangul.tsv",
}
PROV_IDS = {
    "variants": ("unihan", "confusables"),
    "homophone": ("unihan",),
    "ids": ("ids",),
    "visual": ("noto-font",),
    "symbols": ("noto-font",),
    "hangul": ("noto-font",),
}


def _provenance() -> dict[str, dict]:
    prov = json.loads(
        (ROOT / "data" / "provenance.json").read_text(encoding="utf-8"))
    return {r["id"]: r for r in prov["sources"]}


def _source_line(dim: str, prov: dict[str, dict]) -> str:
    parts = []
    for sid in PROV_IDS[dim]:
        rec = prov.get(sid)
        if rec:
            parts.append(f"{sid} sha256={str(rec['sha256'])[:12]}…")
    return "; ".join(parts)


def _font_cmap(font_path: Path) -> set[int]:
    from fontTools.ttLib import TTFont
    with TTFont(str(font_path), lazy=True) as f:
        cmap = f.getBestCmap()
    return set(cmap) if cmap else set()


def _write_char_freq(readings: dict) -> None:
    freq = {ch: sum(n for _, n in rec["pinlu"])
            for ch, rec in readings.items() if rec["pinlu"]}
    ordered = sorted(freq.items(), key=lambda kv: (-kv[1], ord(kv[0])))
    lines = ["# kHanyuPinlu 汇总字频（人工精筛按此排序）",
             "# columns: 字\t频次"]
    lines += [f"{ch}\t{n}" for ch, n in ordered]
    (ROOT / "char_freq.tsv").write_text("\n".join(lines) + "\n",
                                        encoding="utf-8", newline="\n")
    print(f"char_freq.tsv: {len(ordered)} 字")


def main() -> None:
    ap = argparse.ArgumentParser(description="生成四维火星文候选池")
    ap.add_argument("--dims", default=",".join(DIM_GENERATORS),
                    help="逗号分隔: variants,homophone,ids,visual,symbols,hangul")
    ap.add_argument("--top", type=int, default=20, help="每字最多候选数")
    args = ap.parse_args()
    dims = [d.strip() for d in args.dims.split(",") if d.strip()]
    unknown = set(dims) - set(DIM_GENERATORS)
    if unknown:
        raise SystemExit(f"未知维度: {sorted(unknown)}")

    level1 = [ln for ln in
              (ROOT / "chars_level1.txt").read_text(encoding="utf-8").splitlines()
              if ln]
    prov = _provenance()
    m = re.search(r"\d+\.\d+\.\d+", prov["unihan"]["version"])
    ctx = SimpleNamespace(
        top=args.top,
        unihan_ver=m.group(0) if m else "?",
        ids_ref=prov["ids"]["version"].split()[-1][:8],
        visual=None,
        symbols=None,
        hangul=None,
    )

    if display.windows_cmap() is None:
        print("警告: 找不到 simsun.ttc/msyh.ttc，可显示性检查被跳过")

    CAND_DIR.mkdir(exist_ok=True)
    readings = load_readings()
    _write_char_freq(readings)

    if "variants" in dims:
        print("loading: Unihan variants + confusables …")
        ctx.variants = load_variants()
        ctx.confusable = dim_variants.load_confusables()
    if "homophone" in dims:
        print("loading: homophone index …")
        ctx.readings = readings
        ctx.homophone_index = dim_homophone.build_index(readings)
    if "ids" in dims:
        print("loading: chise IDS index …")
        ctx.ids = IdsIndex.load()
    if "visual" in dims or "symbols" in dims or "hangul" in dims:
        font_cmap = _font_cmap(render.find_font())
        if "visual" in dims:
            print("loading: font cmap + glyph pool（首次渲染较慢）…")
            pool = dim_visual.build_pool(font_cmap)
            print(f"    visual pool: {len(pool)} chars")
            ctx.visual = render.VisualEngine(pool)
        if "symbols" in dims:
            print("loading: symbol glyph pool …")
            spool = dim_visual.build_symbol_pool(font_cmap)
            print(f"    symbol pool: {len(spool)} chars")
            ctx.symbols = render.VisualEngine(spool, soft=True)
        if "hangul" in dims:
            print("loading: hangul pool …")
            hpool = dim_visual.build_hangul_pool(font_cmap)
            print(f"    hangul pool: {len(hpool)} chars")
            ctx.hangul = render.VisualEngine(hpool)

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    total_rows = 0
    for dim in dims:
        generate = DIM_GENERATORS[dim]
        t0 = time.time()
        rows: list[tuple[str, str, str, float, str]] = []
        subtypes: Counter[str] = Counter()
        covered = 0
        for orig in level1:
            best: dict[str, tuple[str, float, str]] = {}
            for w, subtype, score, source in generate(orig, ctx):
                prev = best.get(w)
                if prev is None or score > prev[1]:
                    best[w] = (subtype, score, source)
            if not best:
                continue
            covered += 1
            ordered = sorted(
                best.items(),
                key=lambda kv: (-kv[1][1], rarity.rarity_rank(kv[0]) or 0,
                                ord(kv[0])))[:args.top]
            for w, (subtype, score, source) in ordered:
                rows.append((orig, w, subtype, score, source))
                subtypes[subtype] += 1

        header = [
            f"# dim={dim} top={args.top} generated={now}",
            f"# sources: {_source_line(dim, prov)}",
            "# columns: 原字\t写法\t子类\t分数\t数据来源",
        ]
        if dim == "hangul":
            header.insert(1, "# 注: 谚文候选单独交付，不进入主词库"
                             "（Windows 默认字体无谚文 cmap，见 PROGRESS.md）")
        body = ["\t".join((o, w, st, f"{s:.2f}", src))
                for o, w, st, s, src in rows]
        path = CAND_DIR / DIM_FILES[dim]
        path.write_text("\n".join(header + body) + "\n",
                        encoding="utf-8", newline="\n")
        total_rows += len(rows)
        detail = " ".join(f"{k}={v}" for k, v in sorted(subtypes.items()))
        print(f"[{dim}] covered {covered}/{len(level1)}  rows={len(rows)}  "
              f"{detail}  {time.time() - t0:.1f}s -> {path.name}")

    print(f"total candidates: {total_rows}")


if __name__ == "__main__":
    main()
