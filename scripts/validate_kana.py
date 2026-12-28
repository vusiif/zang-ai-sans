#!/usr/bin/env python3
"""和风假名词库校验（仅依赖仓库已提交文件，可供本地与 CI 运行）。

检查项:
  1. kana_dictionary.tsv 为 UTF-8 无 BOM，每行恰为 4 列
  2. 原字唯一、单字符、属于 GB2312 一级字
  3. 假名候选 1–3 个、单字符、无重复、属于假名区（U+3040–U+30FF）
  4. 分类为 particle / cursive / etymology，说明非空
  5. export/kana_dictionary.json 与 kana_dictionary.tsv 完全一致
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TSV_PATH = ROOT / "kana_dictionary.tsv"
JSON_PATH = ROOT / "export" / "kana_dictionary.json"
VALID_CATS = frozenset({"particle", "cursive", "etymology"})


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
    common = {
        ln
        for name in ("chars_level1.txt", "chars_level2.txt")
        for ln in (ROOT / name).read_text(encoding="utf-8").splitlines()
        if ln
    }
    text = _read_no_bom(TSV_PATH, errors)
    seen: dict[str, int] = {}
    by_cat: dict[str, dict[str, list[str]]] = {
        "particle": {},
        "cursive": {},
        "etymology": {},
    }
    counts: Counter[str] = Counter()

    if text is not None:
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 4:
                errors.append(f"L{lineno}: 应为 4 列，实际 {len(fields)} 列")
                continue
            orig, kanas_s, cat, note = fields
            if len(orig) != 1 or orig not in common:
                errors.append(f"L{lineno}: 原字非法或不在 GB2312 一二级字: {orig!r}")
            if orig in seen:
                errors.append(f"L{lineno}: 原字重复: {orig}（首次 L{seen[orig]}）")
            seen[orig] = lineno

            ks = kanas_s.split(" ")
            if not (1 <= len(ks) <= 3):
                errors.append(f"L{lineno}: 候选数应为 1–3，实际 {len(ks)}")
            if len(set(ks)) != len(ks):
                errors.append(f"L{lineno}: 行内候选重复: {ks}")
            for k in ks:
                if len(k) != 1 or not (0x3040 <= ord(k) <= 0x30FF):
                    errors.append(f"L{lineno}: 非假名字符: {k!r}")
            if cat not in VALID_CATS:
                errors.append(f"L{lineno}: 未知分类: {cat!r}")
            else:
                by_cat[cat][orig] = ks
                counts[cat] += 1
            if not note:
                errors.append(f"L{lineno}: 说明为空")

    jtext = _read_no_bom(JSON_PATH, errors)
    if jtext is not None:
        try:
            data = json.loads(jtext)
        except json.JSONDecodeError as exc:
            errors.append(f"export/kana_dictionary.json 解析失败: {exc}")
        else:
            if data != by_cat:
                errors.append("export/kana_dictionary.json 与 TSV 不一致")

    print("=" * 60)
    print(f"和风假名词库: {TSV_PATH.name}")
    print(
        f"总条数      : {len(seen)}  "
        f"(particle={counts['particle']}, cursive={counts['cursive']}, etymology={counts['etymology']})"
    )
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条（最多列 30 条）:")
        for err in errors[:30]:
            print("  ✗", err)
        print("=" * 60)
        return 1
    print("✓ 和风假名词库与导出校验全部通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
