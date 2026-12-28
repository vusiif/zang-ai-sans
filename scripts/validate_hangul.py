#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""谚文视觉形近词库校验（仅依赖 Python 标准库与仓库已提交文件，可供本地与 CI 运行）。

检查项:
  1. hangul_dictionary.tsv 与 export/hangul_dictionary.json 为 UTF-8 无 BOM、LF 换行
  2. hangul_dictionary.tsv 每条数据行恰为 4 列（原字 / 谚文 / 最高IoU / 数据来源）
  3. 原字唯一、单字符、属于 GB2312 一级字（chars_level1.txt）
  4. 每字 1–2 个不重复单字谚文音节（U+AC00..U+D7A3），最高 IoU >= 0.40
  5. 全局谚文复用次数 <= 3
  6. export/hangul_dictionary.json 与 hangul_dictionary.tsv 完全一致
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TSV_PATH = ROOT / "hangul_dictionary.tsv"
JSON_PATH = ROOT / "export" / "hangul_dictionary.json"
LEVEL1_PATH = ROOT / "chars_level1.txt"

HANGUL_LO = 0xAC00
HANGUL_HI = 0xD7A3
MIN_IOU = 0.40
MAX_REUSE = 3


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
    usage: Counter[str] = Counter()
    two_count = 0

    if text is not None:
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 4:
                errors.append(f"L{lineno}: 应为 4 列，实际 {len(fields)} 列")
                continue
            orig, writings_s, iou_s, source = fields
            if len(orig) != 1 or orig not in l1:
                errors.append(f"L{lineno}: 原字非法或不在 GB2312 一级字: {orig!r}")
            if orig in seen:
                errors.append(f"L{lineno}: 原字重复: {orig}（首次 L{seen[orig]}）")
            seen[orig] = lineno

            writings = writings_s.split(" ") if writings_s else []
            if not (1 <= len(writings) <= 2):
                errors.append(f"L{lineno}: 谚文候选数应为 1–2，实际 {len(writings)}")
            if len(set(writings)) != len(writings):
                errors.append(f"L{lineno}: 行内谚文候选重复: {writings}")
            for w in writings:
                if len(w) != 1 or not (HANGUL_LO <= ord(w) <= HANGUL_HI):
                    errors.append(f"L{lineno}: 非谚文音节 (U+AC00..U+D7A3): {w!r}")
                usage[w] += 1
            if len(writings) == 2:
                two_count += 1

            try:
                iou = float(iou_s)
            except ValueError:
                errors.append(f"L{lineno}: 最高IoU 非法数值: {iou_s!r}")
            else:
                if iou < MIN_IOU or iou > 1.0:
                    errors.append(f"L{lineno}: 最高IoU 超出 [{MIN_IOU}, 1.0]: {iou}")

            if not source.strip():
                errors.append(f"L{lineno}: 数据来源为空")

            tsv_map[orig] = writings

    if not seen:
        errors.append("hangul_dictionary.tsv 无有效数据行")

    for ch, cnt in usage.items():
        if cnt > MAX_REUSE:
            errors.append(f"谚文复用超限: {ch} (U+{ord(ch):04X}) 被 {cnt} 字共享（上限 {MAX_REUSE}）")

    jtext = _read_utf8_lf(JSON_PATH, errors)
    if jtext is not None:
        try:
            data = json.loads(jtext)
        except json.JSONDecodeError as exc:
            errors.append(f"export/hangul_dictionary.json 解析失败: {exc}")
        else:
            if data != tsv_map:
                errors.append("export/hangul_dictionary.json 与 hangul_dictionary.tsv 不一致")

    max_reuse = max(usage.values()) if usage else 0
    reuse_dist = dict(sorted(Counter(usage.values()).items()))
    print("=" * 60)
    print(f"谚文形近词库: {TSV_PATH.name}")
    print(
        f"总条数      : {len(seen)}  (1写法={len(seen) - two_count}, 2写法={two_count})"
    )
    print(
        f"唯一谚文数  : {len(usage)}  最大复用={max_reuse}  复用分布={reuse_dist}"
    )
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条（最多列 30 条）:")
        for err in errors[:30]:
            print("  ✗", err)
        print("=" * 60)
        return 1
    print("✓ 谚文形近词库与导出校验全部通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
