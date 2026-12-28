#!/usr/bin/env python3
"""拆字词库校验（仅依赖仓库已提交文件，可供本地与 CI 运行）。

检查项:
  1. split_dictionary.tsv 为 UTF-8 无 BOM，每行恰为 5 列
  2. 原字唯一、单字符、属于 GB2312 一级字
  3. 拆字写法为 2–3 个字符，不含原字本身、无私用区/代理区
  4. 级别仅为 pure 或 radical；pure 级别所有字符均为一级字且非纯偏旁
  5. export/split_dictionary.json 与 split_dictionary.tsv 完全一致
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TSV_PATH = ROOT / "split_dictionary.tsv"
JSON_PATH = ROOT / "export" / "split_dictionary.json"

_PPA = ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))
NON_STANDALONE_RADICALS = frozenset(
    "亻氵扌艹忄讠钅阝辶彳犭纟饣衤礻疒宀灬攵刂冫冖凵卩厶廴廾弋彐彡"
    "攴爫牜罒耂肀夂夊勹匚匸囗尢巛屮丬爿亠丶丨丿乙亅"
)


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
    l1 = {
        ln
        for ln in (ROOT / "chars_level1.txt").read_text(encoding="utf-8").splitlines()
        if ln
    }

    text = _read_no_bom(TSV_PATH, errors)
    seen: dict[str, int] = {}
    pure_map: dict[str, str] = {}
    radical_map: dict[str, str] = {}
    tier_dist: Counter[str] = Counter()

    if text is not None:
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 5:
                errors.append(f"L{lineno}: 应为 5 列，实际 {len(fields)} 列")
                continue
            orig, split_text, tier, ids, source = fields
            if len(orig) != 1 or orig not in l1:
                errors.append(f"L{lineno}: 原字非法或不在一级字: {orig!r}")
            if orig in seen:
                errors.append(f"L{lineno}: 原字重复: {orig}（首次 L{seen[orig]}）")
            seen[orig] = lineno

            if not (2 <= len(split_text) <= 3):
                errors.append(f"L{lineno}: 拆字长度应为 2–3，实际 {len(split_text)}: {split_text!r}")
            for ch in split_text:
                cp = ord(ch)
                if ch == orig:
                    errors.append(f"L{lineno}: 拆字含原字本身: {orig}->{split_text}")
                if 0xD800 <= cp <= 0xDFFF or any(lo <= cp <= hi for lo, hi in _PPA):
                    errors.append(f"L{lineno}: 含代理区/私用区: U+{cp:04X}")
            if tier == "pure":
                for ch in split_text:
                    if ch not in l1 or ch in NON_STANDALONE_RADICALS:
                        errors.append(f"L{lineno}: pure 级别含非一级独立字 {ch!r}: {orig}->{split_text}")
                pure_map[orig] = split_text
            elif tier == "radical":
                radical_map[orig] = split_text
            else:
                errors.append(f"L{lineno}: 未知级别: {tier!r}")
            if not ids or not source:
                errors.append(f"L{lineno}: IDS 或来源为空")
            tier_dist[tier] += 1

    jtext = _read_no_bom(JSON_PATH, errors)
    if jtext is not None:
        try:
            data = json.loads(jtext)
        except json.JSONDecodeError as exc:
            errors.append(f"export/split_dictionary.json 解析失败: {exc}")
        else:
            if data.get("pure") != pure_map:
                errors.append("export/split_dictionary.json 的 pure 字段与 TSV 不一致")
            if data.get("radical") != radical_map:
                errors.append("export/split_dictionary.json 的 radical 字段与 TSV 不一致")

    print("=" * 60)
    print(f"拆字词库: {TSV_PATH.name}")
    print(f"总条数  : {len(seen)}  (pure={tier_dist['pure']}, radical={tier_dist['radical']})")
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条（最多列 30 条）:")
        for err in errors[:30]:
            print("  ✗", err)
        print("=" * 60)
        return 1
    print("✓ 拆字词库与导出校验全部通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
