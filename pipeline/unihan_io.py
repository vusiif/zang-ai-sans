"""Unihan 数据解析：变体字段与读音字段（data/raw/Unihan/）。

实测格式：
    U+3405\tkSemanticVariant\tU+4E94<kMatthews     <- <...> 为注记，剥离
    U+4E00\tkMandarin\tyī                          <- 带调拼音
    U+4E00\tkHanyuPinlu\tyī(32747)                 <- 拼音(频次) 对
"""
from __future__ import annotations

import re
from pathlib import Path

UNIHAN_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "Unihan"

_U_TOKEN = re.compile(r"U\+([0-9A-Fa-f]{4,6})")
_ANNOTATION = re.compile(r"<[^>]*>")
_PINLU_PAIR = re.compile(r"(\S+?)\((\d+)\)")

_VARIANT_FIELDS = {
    "kTraditionalVariant": "traditional",
    "kZVariant": "z",
    "kSemanticVariant": "semantic",
}


def _rows(path: Path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3 or not parts[0].startswith("U+"):
                continue
            yield parts[0], parts[1], parts[2]


def _to_char(hex_token: str) -> str | None:
    """接受 '4E00' 或 'U+4E00' 两种十六进制记法。"""
    try:
        return chr(int(hex_token.removeprefix("U+"), 16))
    except (ValueError, OverflowError):
        return None


def load_variants() -> dict[str, dict[str, list[str]]]:
    """{字: {"traditional"/"z"/"semantic": [目标字...]}}（按字段去重保序）。"""
    out: dict[str, dict[str, list[str]]] = {}
    for cp_token, field, value in _rows(UNIHAN_DIR / "Unihan_Variants.txt"):
        key = _VARIANT_FIELDS.get(field)
        if key is None:
            continue
        src = _to_char(cp_token)
        if src is None:
            continue
        cleaned = _ANNOTATION.sub("", value)  # 去掉 <kMatthews> 之类注记
        bucket = out.setdefault(src, {}).setdefault(key, [])
        for tok in _U_TOKEN.findall(cleaned):
            ch = _to_char(tok)
            if ch is not None and ch not in bucket:
                bucket.append(ch)
    return out


def load_readings() -> dict[str, dict[str, object]]:
    """{字: {"mandarin": [拼音...], "pinlu": [(拼音, 频次)...]}}。"""
    out: dict[str, dict[str, object]] = {}
    for cp_token, field, value in _rows(UNIHAN_DIR / "Unihan_Readings.txt"):
        ch = _to_char(cp_token)
        if ch is None:
            continue
        rec = out.setdefault(ch, {"mandarin": [], "pinlu": []})
        if field == "kMandarin":
            bucket: list[str] = rec["mandarin"]  # type: ignore[assignment]
            for py in value.split():
                if py not in bucket:
                    bucket.append(py)
        elif field == "kHanyuPinlu":
            pairs: list[tuple[str, int]] = rec["pinlu"]  # type: ignore[assignment]
            for py, count in _PINLU_PAIR.findall(value):
                pairs.append((py, int(count)))
    return out
