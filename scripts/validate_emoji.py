#!/usr/bin/env python3
"""象形 Emoji 词库校验（仅依赖仓库已提交文件，可供本地与 CI 运行）。

检查项:
  1. emoji_dictionary.tsv 为 UTF-8 无 BOM，每行恰为 4 列
  2. 词条唯一、纯汉字；phrase 长度为 2–4 字，char 长度为 1 字
  3. Emoji 候选 1–3 个、空格分隔、无重复、非空、无私用区/代理区
  4. export/emoji_dictionary.json 与 emoji_dictionary.tsv 完全一致
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TSV_PATH = ROOT / "emoji_dictionary.tsv"
JSON_PATH = ROOT / "export" / "emoji_dictionary.json"

CJK_RE = re.compile(r"^[\u4e00-\u9fff]+$")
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
    phrase_map: dict[str, list[str]] = {}
    char_map: dict[str, list[str]] = {}
    tier_dist: Counter[str] = Counter()

    if text is not None:
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 4:
                errors.append(f"L{lineno}: 应为 4 列，实际 {len(fields)} 列")
                continue
            term, emojis_s, tier, source = fields
            if not CJK_RE.match(term):
                errors.append(f"L{lineno}: 词条非纯汉字: {term!r}")
            if term in seen:
                errors.append(f"L{lineno}: 词条重复: {term}（首次 L{seen[term]}）")
            seen[term] = lineno

            ems = emojis_s.split(" ")
            if not (1 <= len(ems) <= 3):
                errors.append(f"L{lineno}: 候选数量应为 1–3，实际 {len(ems)}")
            if len(set(ems)) != len(ems):
                errors.append(f"L{lineno}: 行内候选重复: {ems}")
            for em in ems:
                if not em:
                    errors.append(f"L{lineno}: 空候选")
                for ch in em:
                    cp = ord(ch)
                    if 0xD800 <= cp <= 0xDFFF or any(lo <= cp <= hi for lo, hi in _PPA):
                        errors.append(f"L{lineno}: 含代理区/私用区: U+{cp:04X}")

            if tier == "phrase":
                if not (2 <= len(term) <= 4):
                    errors.append(f"L{lineno}: phrase 长度应为 2–4: {term!r}")
                phrase_map[term] = ems
            elif tier == "char":
                if len(term) != 1:
                    errors.append(f"L{lineno}: char 长度应为 1: {term!r}")
                char_map[term] = ems
            else:
                errors.append(f"L{lineno}: 未知级别: {tier!r}")
            if not source:
                errors.append(f"L{lineno}: 来源为空")
            tier_dist[tier] += 1

    jtext = _read_no_bom(JSON_PATH, errors)
    if jtext is not None:
        try:
            data = json.loads(jtext)
        except json.JSONDecodeError as exc:
            errors.append(f"export/emoji_dictionary.json 解析失败: {exc}")
        else:
            if data.get("phrase") != phrase_map:
                errors.append("export/emoji_dictionary.json 的 phrase 字段与 TSV 不一致")
            if data.get("char") != char_map:
                errors.append("export/emoji_dictionary.json 的 char 字段与 TSV 不一致")

    print("=" * 60)
    print(f"Emoji 词库: {TSV_PATH.name}")
    print(f"总条数    : {len(seen)}  (phrase={tier_dist['phrase']}, char={tier_dist['char']})")
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条（最多列 30 条）:")
        for err in errors[:30]:
            print("  ✗", err)
        print("=" * 60)
        return 1
    print("✓ Emoji 词库与导出校验全部通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
