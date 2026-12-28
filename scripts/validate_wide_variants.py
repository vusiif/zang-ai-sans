#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""宽召回官方异体字/部首/兼容等价表校验（仅依赖 Python 标准库与仓库已提交文件，可供本地与 CI 运行）。

检查项:
  1. wide_variants.tsv 与 export/wide_variants.json 为 UTF-8 无 BOM、LF 换行
  2. wide_variants.tsv 每条数据行恰为 4 列（原字 / 变体集合 / 来源类别集合 / 数据来源）
  3. 原字唯一、单字符、属于 GB2312 一级字（chars_level1.txt）
  4. 变体集合非空、无重复、全为单字符、不等于原字、不属于 GB2312 一级字、无代理区/私用区
  5. 来源类别与数据来源非空
  6. export/wide_variants.json 与 wide_variants.tsv 完全一致
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import json
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TSV_PATH = ROOT / "wide_variants.tsv"
JSON_PATH = ROOT / "export" / "wide_variants.json"
LEVEL1_PATH = ROOT / "chars_level1.txt"

_PUA_RANGES = (
    (0xE000, 0xF8FF),
    (0xF0000, 0xFFFFD),
    (0x100000, 0x10FFFD),
)


def _read_utf8_lf(path: Path, errors: list[str]) -> str | None:
    if not path.exists():
        errors.append(f"文件不存在: {path.relative_to(ROOT)}")
        return None
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append(f"文件带 UTF-8 BOM: {path.relative_to(ROOT)}")
    if b"\r" in raw:
        errors.append(f"文件含 CRLF/CR 换行，应为 LF: {path.relative_to(ROOT)}")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"非 UTF-8 编码 ({path.relative_to(ROOT)}): {exc}")
        return None


def main() -> int:
    errors: list[str] = []
    l1 = {
        ln
        for ln in LEVEL1_PATH.read_text(encoding="utf-8").splitlines()
        if ln
    }

    text = _read_utf8_lf(TSV_PATH, errors)
    seen: dict[str, int] = {}
    tsv_map: dict[str, list[str]] = {}
    cat_counts: Counter[str] = Counter()
    total_variants = 0

    if text is not None:
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 4:
                errors.append(f"L{lineno}: 应为 4 列，实际 {len(fields)} 列")
                continue
            orig, variants_s, cats_s, source = fields
            if len(orig) != 1 or orig not in l1:
                errors.append(f"L{lineno}: 原字非法或不在 GB2312 一级字: {orig!r}")
            if orig in seen:
                errors.append(f"L{lineno}: 原字重复: {orig}（首次 L{seen[orig]}）")
            seen[orig] = lineno

            variants = variants_s.split(" ") if variants_s else []
            if not variants:
                errors.append(f"L{lineno}: 变体集合为空")
            if len(set(variants)) != len(variants):
                errors.append(f"L{lineno}: 行内变体重复: {variants}")
            for v in variants:
                if len(v) != 1:
                    errors.append(f"L{lineno}: 非单字符变体: {v!r}")
                    continue
                if v == orig:
                    errors.append(f"L{lineno}: 变体等于原字: {orig}")
                if v in l1:
                    errors.append(f"L{lineno}: 变体属于 GB2312 一级字: {orig}->{v}")
                cp = ord(v)
                if 0xD800 <= cp <= 0xDFFF or any(
                    lo <= cp <= hi for lo, hi in _PUA_RANGES
                ):
                    errors.append(f"L{lineno}: 含代理区/私用区字符: U+{cp:04X}")
                cat = unicodedata.category(v)
                if cat in ("Cc", "Cf", "Cs", "Co") or cat[0] == "Z":
                    errors.append(f"L{lineno}: 含控制/空白字符: U+{cp:04X}")

            cats = [c for c in cats_s.split(",") if c]
            if not cats:
                errors.append(f"L{lineno}: 来源类别为空")
            elif len(set(cats)) != len(cats):
                errors.append(f"L{lineno}: 来源类别重复: {cats}")
            for c in cats:
                cat_counts[c] += 1

            if not source.strip():
                errors.append(f"L{lineno}: 数据来源为空")

            tsv_map[orig] = variants
            total_variants += len(variants)

    if not seen:
        errors.append("wide_variants.tsv 无有效数据行")

    jtext = _read_utf8_lf(JSON_PATH, errors)
    if jtext is not None:
        try:
            data = json.loads(jtext)
        except json.JSONDecodeError as exc:
            errors.append(f"export/wide_variants.json 解析失败: {exc}")
        else:
            if data != tsv_map:
                errors.append("export/wide_variants.json 与 wide_variants.tsv 不一致")

    print("=" * 60)
    print(f"宽召回异体表: {TSV_PATH.name}")
    print(f"覆盖一级字  : {len(seen)}/{len(l1)}  总变体映射数: {total_variants}")
    print(f"类别覆盖    : {dict(cat_counts.most_common())}")
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条（最多列 30 条）:")
        for err in errors[:30]:
            print("  ✗", err)
        print("=" * 60)
        return 1
    print("✓ 宽召回异体表与导出校验全部通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
