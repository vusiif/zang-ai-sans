#!/usr/bin/env python3
"""拼音首字母缩写词库与单字首字母映射校验（仅依赖仓库已提交文件，可供本地与 CI 运行）。

检查项:
  1. abbrev_dictionary.tsv 与 export/abbrev_dictionary.json 为 UTF-8 无 BOM 且使用 LF 换行
  2. abbrev_dictionary.tsv 每行恰为 4 列（词组<TAB>缩写<TAB>分类<TAB>数据来源）
  3. 词组唯一、纯汉字、长度 2–5；缩写为小写字母数字（含至少 1 个字母），长度与词组一致
  4. 分类为 phrase，数据来源非空
  5. export/abbrev_dictionary.json 顶层仅含 phrase / initial：
     - phrase 与 abbrev_dictionary.tsv 完全一致
     - initial 含 >= 3750 条单字映射，键属于 GB2312 一级字，值为单个小写字母 a–z
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TSV_PATH = ROOT / "abbrev_dictionary.tsv"
JSON_PATH = ROOT / "export" / "abbrev_dictionary.json"

CJK_RE = re.compile(r"^[\u4e00-\u9fff]+$")
ABBREV_RE = re.compile(r"^[a-z0-9]+$")
INITIAL_RE = re.compile(r"^[a-z]$")
VALID_CATS = frozenset({"phrase"})
MIN_INITIAL_COUNT = 3750


def _read_no_bom(path: Path, errors: list[str]) -> str | None:
    if not path.exists():
        errors.append(f"文件不存在: {path.relative_to(ROOT)}")
        return None
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append(f"文件带 UTF-8 BOM: {path.relative_to(ROOT)}")
    if b"\r" in raw:
        errors.append(f"文件包含 CRLF/CR 换行符: {path.relative_to(ROOT)}")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"非 UTF-8 编码 ({path.relative_to(ROOT)}): {exc}")
        return None


def main() -> int:
    errors: list[str] = []
    level1 = {
        ln
        for ln in (ROOT / "chars_level1.txt").read_text(encoding="utf-8").splitlines()
        if ln
    }

    text = _read_no_bom(TSV_PATH, errors)
    seen: dict[str, int] = {}
    phrase_map: dict[str, str] = {}
    hybrid_count = 0

    if text is not None:
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 4:
                errors.append(f"L{lineno}: 应为 4 列，实际 {len(fields)} 列")
                continue
            phrase, abbrev, cat, source = fields
            if not CJK_RE.match(phrase) or not (2 <= len(phrase) <= 5):
                errors.append(f"L{lineno}: 词组非法或长度不在 2–5: {phrase!r}")
            if phrase in seen:
                errors.append(f"L{lineno}: 词组重复: {phrase}（首次 L{seen[phrase]}）")
            seen[phrase] = lineno

            if not ABBREV_RE.match(abbrev) or not any("a" <= c <= "z" for c in abbrev):
                errors.append(f"L{lineno}: 缩写非小写字母数字: {abbrev!r}")
            if len(abbrev) != len(phrase):
                errors.append(
                    f"L{lineno}: 缩写长度与词组不一致: {phrase!r} -> {abbrev!r}"
                )
            if any("0" <= c <= "9" for c in abbrev):
                hybrid_count += 1
            if cat not in VALID_CATS:
                errors.append(f"L{lineno}: 未知分类: {cat!r}")
            if not source.strip():
                errors.append(f"L{lineno}: 数据来源为空")
            phrase_map[phrase] = abbrev

    initial_count = 0
    jtext = _read_no_bom(JSON_PATH, errors)
    if jtext is not None:
        try:
            data = json.loads(jtext)
        except json.JSONDecodeError as exc:
            errors.append(f"export/abbrev_dictionary.json 解析失败: {exc}")
        else:
            if not isinstance(data, dict) or set(data.keys()) != {"phrase", "initial"}:
                errors.append(
                    "export/abbrev_dictionary.json 顶层键应恰好为 {'phrase', 'initial'}"
                )
            else:
                if data["phrase"] != phrase_map:
                    errors.append(
                        "export/abbrev_dictionary.json 的 phrase 字段与 TSV 不一致"
                    )
                init_obj = data["initial"]
                if not isinstance(init_obj, dict):
                    errors.append("export/abbrev_dictionary.json 的 initial 字段应为对象")
                else:
                    initial_count = len(init_obj)
                    if initial_count < MIN_INITIAL_COUNT:
                        errors.append(
                            f"initial 映射数量不足: {initial_count} (< {MIN_INITIAL_COUNT})"
                        )
                    for ch, ini in init_obj.items():
                        if not isinstance(ch, str) or len(ch) != 1 or ch not in level1:
                            errors.append(
                                f"initial 含非 GB2312 一级字键: {ch!r}"
                            )
                        if not isinstance(ini, str) or not INITIAL_RE.match(ini):
                            errors.append(
                                f"initial 值非法（应为单个 a–z）: {ch!r} -> {ini!r}"
                            )

    print("=" * 60)
    print(f"拼音缩写词库: {TSV_PATH.name}")
    print(
        f"词组条数    : {len(seen)}  "
        f"(pure={len(seen) - hybrid_count}, hybrid={hybrid_count})"
    )
    print(f"单字首字母  : {initial_count} / {len(level1)}")
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条（最多列 30 条）:")
        for err in errors[:30]:
            print("  ✗", err)
        print("=" * 60)
        return 1
    print("✓ 拼音缩写词库与导出校验全部通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
