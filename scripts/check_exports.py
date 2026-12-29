#!/usr/bin/env python3
"""导出产物一致性校验（仅依赖仓库已提交文件，供本地与 CI 运行）。

检查项:
  1. export/opencc_dict.txt       —— UTF-8 无 BOM、无注释、与 own_dictionary.tsv 逐行一致
  2. export/dictionary.json       —— UTF-8 无 BOM、合法 JSON、键值与顺序与主词库完全一致
  3. export/zang_ai_sans.dict.yaml —— UTF-8 无 BOM、有效 YAML 头、每条为 3 列（写法/拼音/正整数权重），
                                     且包含主词库全部写法集合（不多不少）
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DICT_PATH = ROOT / "own_dictionary.tsv"
EXPORT_DIR = ROOT / "export"
PINYIN_RE = re.compile(r"^[a-z]+$")


def read_utf8_no_bom(path: Path, errors: list[str]) -> str | None:
    if not path.exists():
        errors.append(f"文件不存在: {path.relative_to(ROOT)}")
        return None
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append(f"文件带 UTF-8 BOM: {path.relative_to(ROOT)}")
    if b"\r" in raw:
        errors.append(f"文件含 CR/CRLF 换行（要求纯 LF）: {path.relative_to(ROOT)}")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"非 UTF-8 编码 ({path.relative_to(ROOT)}): {exc}")
        return None


def load_main_dictionary(errors: list[str]) -> list[tuple[str, list[str]]]:
    text = read_utf8_no_bom(DICT_PATH, errors)
    if text is None:
        return []
    rows: list[tuple[str, list[str]]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != 2:
            errors.append(f"own_dictionary.tsv L{lineno}: 列数不是 2")
            continue
        rows.append((fields[0], fields[1].split(" ")))
    return rows


def check_opencc(rows: list[tuple[str, list[str]]], errors: list[str]) -> int:
    path = EXPORT_DIR / "opencc_dict.txt"
    text = read_utf8_no_bom(path, errors)
    if text is None:
        return 0
    lines = text.splitlines()
    expected = [f"{orig}\t{' '.join(ws)}" for orig, ws in rows]
    if len(lines) != len(expected):
        errors.append(
            f"opencc_dict.txt 行数不一致: 实际 {len(lines)}, 期望 {len(expected)}"
        )
    for idx, (got, want) in enumerate(zip(lines, expected), 1):
        if got != want:
            errors.append(
                f"opencc_dict.txt L{idx} 不一致: 实际 {got!r}, 期望 {want!r}"
            )
            break
    return len(lines)


def check_json(rows: list[tuple[str, list[str]]], errors: list[str]) -> int:
    path = EXPORT_DIR / "dictionary.json"
    text = read_utf8_no_bom(path, errors)
    if text is None:
        return 0
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        errors.append(f"dictionary.json 解析失败: {exc}")
        return 0
    if not isinstance(data, dict):
        errors.append("dictionary.json 根节点不是 JSON 对象")
        return 0
    expected_items = [(orig, ws) for orig, ws in rows]
    actual_items = list(data.items())
    if len(actual_items) != len(expected_items):
        errors.append(
            f"dictionary.json 键数不一致: 实际 {len(actual_items)}, 期望 {len(expected_items)}"
        )
    for idx, (got, want) in enumerate(zip(actual_items, expected_items), 1):
        if got != want:
            errors.append(
                f"dictionary.json 第 {idx} 项不一致: 实际 {got!r}, 期望 {want!r}"
            )
            break
    return len(actual_items)


def check_rime(rows: list[tuple[str, list[str]]], errors: list[str]) -> int:
    path = EXPORT_DIR / "zang_ai_sans.dict.yaml"
    text = read_utf8_no_bom(path, errors)
    if text is None:
        return 0
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        errors.append("zang_ai_sans.dict.yaml 缺少起始 YAML 分隔线 '---'")
        return 0
    try:
        header_end = lines.index("...")
    except ValueError:
        errors.append("zang_ai_sans.dict.yaml 缺少 YAML 头结束标记 '...'")
        return 0

    header_lines = lines[1:header_end]
    if "name: zang_ai_sans" not in header_lines:
        errors.append("zang_ai_sans.dict.yaml YAML 头缺少 'name: zang_ai_sans'")

    body = lines[header_end + 1 :]
    rime_writings: set[str] = set()
    entry_count = 0
    for offset, line in enumerate(body, header_end + 2):
        if not line or line.startswith("#"):
            continue
        entry_count += 1
        fields = line.split("\t")
        if len(fields) != 3:
            errors.append(f"zang_ai_sans.dict.yaml L{offset}: 应为 3 列，实际 {len(fields)} 列")
            continue
        writing, pinyin, weight = fields
        if len(writing) != 1:
            errors.append(f"zang_ai_sans.dict.yaml L{offset}: 写法不是单字符: {writing!r}")
        if not PINYIN_RE.match(pinyin):
            errors.append(f"zang_ai_sans.dict.yaml L{offset}: 非法拼音: {pinyin!r}")
        if not weight.isdigit() or int(weight) <= 0:
            errors.append(f"zang_ai_sans.dict.yaml L{offset}: 非法权重: {weight!r}")
        rime_writings.add(writing)

    expected_writings = {w for _, ws in rows for w in ws}
    missing = expected_writings - rime_writings
    extra = rime_writings - expected_writings
    if missing:
        errors.append(f"zang_ai_sans.dict.yaml 缺失写法 {len(missing)} 种")
    if extra:
        errors.append(f"zang_ai_sans.dict.yaml 多出主词库之外写法 {len(extra)} 种")
    return entry_count


def main() -> int:
    errors: list[str] = []
    rows = load_main_dictionary(errors)
    n_opencc = check_opencc(rows, errors)
    n_json = check_json(rows, errors)
    n_rime = check_rime(rows, errors)

    print("=" * 60)
    print(f"主词库行数             : {len(rows)}")
    print(f"export/opencc_dict.txt : {n_opencc} 行")
    print(f"export/dictionary.json : {n_json} 键")
    print(f"export/zang_ai_sans.dict.yaml : {n_rime} 条目")
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条（最多列 30 条）:")
        for err in errors[:30]:
            print("  ✗", err)
        print("=" * 60)
        return 1
    print("✓ 导出一致性检查通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
