#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""谐音梗/中式英语/数字字母谐音词库校验（仅依赖标准库与仓库已提交文件，可供本地与 CI 运行）。

检查项:
  1. pun_dictionary.tsv 与 export/pun_dictionary.json 为 UTF-8 无 BOM、LF 换行
  2. 每条数据恰为 4 列（词条<TAB>替换写法(空格分隔)<TAB>分类<TAB>说明与来源）
  3. 词条唯一（全局及 chinglish/slang/num 词组间均无重复）、纯汉字；
     chinglish/slang/num 长度 >= 2，char_phonetic 为 GB2312 一级单字
  4. 替换候选 1–3 个、非空、无行内重复、不等于原词条、无代理区/私用区字符
  5. 分类为 chinglish / slang / num / char_phonetic，说明与来源非空
  6. 核心示例（大步流星→W星、看看你的→cancanneed）与 char_phonetic 溯源标记完整
  7. export/pun_dictionary.json 与 pun_dictionary.tsv 完全一致
退出码: 0=通过, 1=有错误。
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TSV_PATH = ROOT / "pun_dictionary.tsv"
JSON_PATH = ROOT / "export" / "pun_dictionary.json"
VALID_CATS = ("chinglish", "slang", "num", "char_phonetic")
PHRASE_CATS = frozenset({"chinglish", "slang", "num"})
MIN_PHRASE_COUNT = 300
CJK_RE = re.compile(r"^[\u4e00-\u9fff]+$")
_PPA = ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))
REQUIRED_ENTRIES: dict[str, tuple[str, list[str]]] = {
    "大步流星": ("chinglish", ["W星"]),
    "看看你的": ("chinglish", ["cancanneed"]),
    "加油": ("chinglish", ["+U"]),
    "一生一世": ("num", ["1314"]),
}


def _read_no_bom_lf(path: Path, errors: list[str]) -> str | None:
    if not path.exists():
        errors.append(f"文件不存在: {path.relative_to(ROOT)}")
        return None
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append(f"文件带 UTF-8 BOM: {path.relative_to(ROOT)}")
    if b"\r\n" in raw:
        errors.append(f"文件含 CRLF 换行（应为 LF）: {path.relative_to(ROOT)}")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"非 UTF-8 编码 ({path.relative_to(ROOT)}): {exc}")
        return None


def main() -> int:
    errors: list[str] = []
    l1 = {
        ln.strip()
        for ln in (ROOT / "chars_level1.txt").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    text = _read_no_bom_lf(TSV_PATH, errors)
    seen: dict[str, tuple[int, str]] = {}
    phrase_seen: dict[str, tuple[int, str]] = {}
    by_cat: dict[str, dict[str, list[str]]] = {cat: {} for cat in VALID_CATS}
    counts: Counter[str] = Counter()

    if text is not None:
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 4:
                errors.append(f"L{lineno}: 应为 4 列，实际 {len(fields)} 列")
                continue
            term, targets_s, cat, note = fields

            if not CJK_RE.match(term):
                errors.append(f"L{lineno}: 词条非纯汉字: {term!r}")
            if term in seen:
                prev_line, prev_cat = seen[term]
                errors.append(
                    f"L{lineno}: 词条重复: {term}（首次 L{prev_line}, {prev_cat}）"
                )
            seen[term] = (lineno, cat)

            if cat in PHRASE_CATS:
                if term in phrase_seen:
                    prev_line, prev_cat = phrase_seen[term]
                    errors.append(
                        f"L{lineno}: 词组分类间重复: {term}（首次 L{prev_line}, {prev_cat}）"
                    )
                phrase_seen[term] = (lineno, cat)
                if len(term) < 2:
                    errors.append(f"L{lineno}: 词组分类 {cat} 长度应 >= 2: {term!r}")
            elif cat == "char_phonetic":
                if len(term) != 1 or term not in l1:
                    errors.append(
                        f"L{lineno}: char_phonetic 必须为 GB2312 一级单字: {term!r}"
                    )
                if "Unihan" not in note or "kMandarin" not in note:
                    errors.append(
                        f"L{lineno}: char_phonetic 来源缺少 Unihan kMandarin 标注: {note!r}"
                    )
            else:
                errors.append(f"L{lineno}: 未知分类: {cat!r}")

            targets = targets_s.split(" ") if targets_s else []
            if not (1 <= len(targets) <= 3):
                errors.append(f"L{lineno}: 替换候选数应为 1–3，实际 {len(targets)}")
            if len(set(targets)) != len(targets):
                errors.append(f"L{lineno}: 行内替换候选重复: {targets}")
            for t in targets:
                if not t:
                    errors.append(f"L{lineno}: 存在空替换候选")
                    continue
                if t == term:
                    errors.append(f"L{lineno}: 替换候选与原词条相同: {t!r}")
                for ch in t:
                    cp = ord(ch)
                    if 0xD800 <= cp <= 0xDFFF or any(lo <= cp <= hi for lo, hi in _PPA):
                        errors.append(f"L{lineno}: 含代理区/私用区字符: U+{cp:04X}")

            if not note.strip():
                errors.append(f"L{lineno}: 说明与来源为空")

            if cat in by_cat:
                by_cat[cat][term] = targets
                counts[cat] += 1

    if len(phrase_seen) < MIN_PHRASE_COUNT:
        errors.append(
            f"词组词条总数不足：期望 >= {MIN_PHRASE_COUNT}，实际 {len(phrase_seen)}"
        )

    for req_term, (req_cat, req_targets) in REQUIRED_ENTRIES.items():
        actual = by_cat.get(req_cat, {}).get(req_term)
        if actual != req_targets:
            errors.append(
                f"缺少或篡改必备词条 {req_cat}:{req_term}，期望 {req_targets}，实际 {actual}"
            )

    jtext = _read_no_bom_lf(JSON_PATH, errors)
    if jtext is not None:
        try:
            data = json.loads(jtext)
        except json.JSONDecodeError as exc:
            errors.append(f"export/pun_dictionary.json 解析失败: {exc}")
        else:
            if not isinstance(data, dict) or tuple(data.keys()) != VALID_CATS:
                errors.append(
                    f"export/pun_dictionary.json 顶层键应为 {list(VALID_CATS)}，"
                    f"实际 {list(data.keys()) if isinstance(data, dict) else type(data).__name__}"
                )
            elif data != by_cat:
                errors.append("export/pun_dictionary.json 与 pun_dictionary.tsv 不一致")

    print("=" * 60)
    print(f"谐音梗词库  : {TSV_PATH.name}")
    print(
        f"总条数      : {len(seen)}  "
        f"(chinglish={counts['chinglish']}, slang={counts['slang']}, "
        f"num={counts['num']}, char_phonetic={counts['char_phonetic']})"
    )
    print("-" * 60)
    if errors:
        print(f"错误 {len(errors)} 条（最多列 30 条）:")
        for err in errors[:30]:
            print("  ✗", err)
        print("=" * 60)
        return 1
    print("✓ 谐音梗词库与导出校验全部通过")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
