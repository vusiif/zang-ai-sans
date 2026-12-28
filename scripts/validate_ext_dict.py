#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate own_dictionary_ext.tsv (+ sources + export/dictionary_ext.json).

Usage: python scripts/validate_ext_dict.py
Exit code: 0 = pass, 1 = errors.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.rarity import (  # noqa: E402
    SEMANTIC_INVERSION_PAIRS,
    is_homoglyph,
    is_nfc_stable,
)

_PPA = ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))
MAX_REUSE = 3


def _bad_cp(ch: str) -> bool:
    cp = ord(ch)
    return 0xD800 <= cp <= 0xDFFF or any(lo <= cp <= hi for lo, hi in _PPA)


def _read(path: Path, errors: list[str]) -> list[str] | None:
    if not path.exists():
        errors.append(f"missing file: {path.name}")
        return None
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append(f"{path.name}: UTF-8 BOM")
    if b"\r" in raw:
        errors.append(f"{path.name}: CR found (LF required)")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        errors.append(f"{path.name}: not UTF-8 ({e})")
        return None
    return text.split("\n")


def main() -> int:
    errors: list[str] = []
    level1 = {ln.strip() for ln in (ROOT / "chars_level1.txt")
              .read_text(encoding="utf-8").splitlines() if ln.strip()}
    main_used: Counter[str] = Counter()
    main_origs: set[str] = set()
    mpath = ROOT / "own_dictionary.tsv"
    if mpath.exists():
        for ln in mpath.read_text(encoding="utf-8").splitlines():
            if ln and not ln.startswith("#"):
                f = ln.split("\t")
                if len(f) == 2:
                    main_origs.add(f[0])
                    for mw in f[1].split(" "):
                        if mw:
                            main_used[mw] += 1

    lines = _read(ROOT / "own_dictionary_ext.tsv", errors)
    entries: dict[str, list[str]] = {}
    if lines is not None:
        used: Counter[str] = Counter()
        for n, line in enumerate(lines, 1):
            if not line or line.startswith("#"):
                continue
            cols = line.split("\t")
            if len(cols) != 2:
                errors.append(f"L{n}: expected 2 columns, got {len(cols)}")
                continue
            orig, ws = cols[0], cols[1].split(" ")
            if len(orig) != 1:
                errors.append(f"L{n}: orig not single char: {orig!r}")
            if orig in level1:
                errors.append(f"L{n}: orig {orig} is in chars_level1.txt")
            if orig in entries:
                errors.append(f"L{n}: duplicate orig {orig}")
            if not 1 <= len(ws) <= 3 or len(set(ws)) != len(ws):
                errors.append(f"L{n}: {orig}: need 1-3 unique writings")
            for w in ws:
                if len(w) != 1:
                    errors.append(f"L{n}: {orig}: writing not single char: {w!r}")
                    continue
                if w == orig or is_homoglyph(orig, w):
                    errors.append(f"L{n}: {orig}: homoglyph or equals orig: {w}")
                if not is_nfc_stable(w):
                    errors.append(f"L{n}: {orig}: non-NFC writing: {w}")
                if (orig, w) in SEMANTIC_INVERSION_PAIRS:
                    errors.append(f"L{n}: {orig}: semantic inversion: {w}")
                if w in level1 or w in main_origs:
                    errors.append(f"L{n}: {orig}: writing {w} is in level1/main origs")
                if _bad_cp(w):
                    errors.append(f"L{n}: {orig}: PUA/surrogate writing")
                used[w] += 1
            entries[orig] = ws
        for orig, ws in entries.items():
            for w in ws:
                if w in entries:
                    errors.append(f"{orig}: writing {w} is also an ext orig")
        for w, c in used.items():
            if c > MAX_REUSE:
                errors.append(f"writing {w} reused {c} > {MAX_REUSE}")
            elif c + main_used[w] > MAX_REUSE:
                errors.append(
                    f"writing {w} combined reuse {c + main_used[w]} > {MAX_REUSE} "
                    f"(ext={c}, main={main_used[w]})"
                )

    src_lines = _read(ROOT / "own_dictionary_ext_sources.tsv", errors)
    if src_lines is not None:
        pairs: set[tuple[str, str]] = set()
        for n, line in enumerate(src_lines, 1):
            if not line or line.startswith("#"):
                continue
            cols = line.split("\t")
            if len(cols) != 4 or not all(cols):
                errors.append(f"sources L{n}: expected 4 non-empty columns")
                continue
            key = (cols[0], cols[1])
            if key in pairs:
                errors.append(f"sources L{n}: duplicate {key}")
            pairs.add(key)
        want = {(o, w) for o, ws in entries.items() for w in ws}
        for o, w in sorted(want - pairs):
            errors.append(f"sources missing: {o}\t{w}")
        for o, w in sorted(pairs - want):
            errors.append(f"sources extra: {o}\t{w}")

    jpath = ROOT / "export" / "dictionary_ext.json"
    if _read(jpath, errors) is not None:
        try:
            data = json.loads(jpath.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            errors.append(f"dictionary_ext.json: invalid JSON ({e})")
        else:
            if data != entries:
                errors.append("dictionary_ext.json differs from own_dictionary_ext.tsv")

    if errors:
        for e in errors[:50]:
            print("ERROR:", e)
        print(f"FAILED: {len(errors)} error(s)")
        return 1
    print(f"OK: {len(entries)} entries, "
          f"{sum(len(v) for v in entries.values())} writings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
