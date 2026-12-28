#!/usr/bin/env python3
"""合字词库校验（仅依赖仓库已提交文件，可供本地与 CI 运行）。

检查项:
  1. compound_dictionary.tsv 为 UTF-8 无 BOM，每行恰为 5 列
  2. 词组唯一、纯汉字、长度 2–3；合字为单字符、非私用区/代理区
  3. 分类为 negation / phrase / redup，IDS 与来源非空
  4. export/compound_dictionary.json 与 compound_dictionary.tsv 完全一致
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TSV_PATH = ROOT / "compound_dictionary.tsv"
JSON_PATH = ROOT / "export" / "compound_dictionary.json"

CJK_RE = re.compile(r"^[\u4e00-\u9fff]+$")
VALID_CATS = frozenset({"negation", "phrase", "redup"})
_PPA = ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))


def _read_no_bom(path: Path, errors: list[str]) -> str | None:
    if not path.exists():
        errors.append(f"文件不存在: {path.relative_to(ROOT)}")
        return None
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append(f"文件带 UTF-8 BOM: {path.relative_to(ROOT)}")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"非 UTF-8 编码 ({path.relative_to(ROOT)}): {exc}")
        return None


def main() -> int:
    errors: list[str] = []
    text = _read_no_bom(TSV_PATH, errors)
    seen: dict[str, int] = {}
    mapping: dict[str, str] = {}
    cats: Counter[str] = Counter()

    if text is not None:
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 5:
                errors.append(f"L{lineno}: 应为 5 列，实际 {len(fields)} 列")
                continue
            term, target, cat, ids, source = fields
            if not CJK_RE.match(term) or not (2 <= len(term) <= 3):
                errors.append(f"L{lineno}: 词组非法: {term!r}")
            if term in seen:
                errors.append(f"L{lineno}: 词组重复: {term}（首次 L{seen[term]}）")
            seen[term] = lineno

            if len(target) != 1:
                errors.append(f"L{lineno}: 合字不是单字符: {target!r}")
            else:
                cp = ord(target)
                if 0xD800 <= cp <= 0xDFFF or any(lo <= cp <= hi for lo, hi in _PPA):
                    errors.append(f"L{lineno}: 含代理区/私用区: U+{cp:04X}")
            if cat not in VALID_CATS:
                errors.append(f"L{lineno}: 未知分类: {cat!r}")
            if not ids or not source:
                errors.append(f"L{lineno}: IDS 或来源为空")
            mapping[term] = target
            cats[cat] += 1

    jtext = _read_no_bom(JSON_PATH, errors)
    if jtext is not None:
        try:
            data = json.loads(jtext)
        except json.JSONDecodeError as exc:
            errors.append(f"export/compound_dictionary.json 解析失败: {exc}")
        else:
            if data != mapping:
                errors.append("export/compound_dictionary.json 与 TSV 不一致")

    print("=" * 60)
    print(f"合字词库: {TSV_PATH.name}")
    print(f"总条数  : {len(seen)}  (" + ", ".join(f"{k}={cats[k]}" for k in sorted(cats)) + ")")
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条（最多列 30 条）:")
        for err in errors[:30]:
            print("  ✗", err)
        print("=" * 60)
        return 1
    print("✓ 合字词库与导出校验全部通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
