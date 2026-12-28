"""构建可溯源的拼音首字母缩写词库与单字首字母映射（独立风格层，GPL-3.0-or-later）。

设计原则（风格层隔离与洁净室合规）:
  - 不参考、不比对任何外部火星文字表；不同风格层各自独立，允许与其他层重叠。
  - 单字首字母表（initial）：基于 Unicode Unihan 18.0.0（kMandarin，缺失时回退
    kHanyuPinlu），去除声调符号后提取首位 ASCII 小写字母 a–z，覆盖全部 GB2312
    一级字（chars_level1.txt）。
  - 高频词组缩写表（phrase）：精选日常与网络高频 2–5 字词组缩写。每条纯字母
    缩写均按字逐一与 Unihan 全部合法读音（含多音字）自动核验；数字/谐音混写
    条目（如 有一说一→u1s1）显式标注混写规则，其余字仍走 Unihan 核验，杜绝拼写错漏。

输出:
  - abbrev_dictionary.tsv          （词组<TAB>缩写<TAB>分类(phrase)<TAB>数据来源）
  - export/abbrev_dictionary.json  （{"phrase": {...}, "initial": {...}}）
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from . import unihan_io

ROOT = Path(__file__).resolve().parents[1]
CJK_RE = re.compile(r"^[\u4e00-\u9fff]+$")
ABBREV_RE = re.compile(r"^[a-z0-9]+$")

# 精选日常与网络高频纯字母拼音首字母缩写：(词组, 缩写)
# 全部条目将在构建时逐字核验 Unihan 读音首字母（兼容多音字），不通过直接中止。
CURATED_PHRASES: tuple[tuple[str, str], ...] = (
    # 1) 高频情绪与网络热词
    ("笑死我了", "xswl"),
    ("永远的神", "yyds"),
    ("啊我死了", "awsl"),
    ("不好意思", "bhys"),
    ("好久不见", "hjbj"),
    ("不知所措", "bzsc"),
    ("怎么回事", "zmhs"),
    ("真的假的", "zdjd"),
    ("差不多得了", "cbddl"),
    ("绝绝子", "jjz"),
    ("破防了", "pfl"),
    ("无语了", "wyl"),
    ("太难了", "tnl"),
    ("太好了", "thl"),
    ("真厉害", "zlh"),
    ("真不错", "zbc"),
    ("好家伙", "hjh"),
    ("没毛病", "mmb"),
    ("喜大普奔", "xdpb"),
    ("不明觉厉", "bmjl"),
    ("细思极恐", "xsjk"),
    ("人艰不拆", "rjbc"),

    # 2) 日常高频对话短语（3 字）
    ("没关系", "mgx"),
    ("对不起", "dbq"),
    ("谢谢你", "xxn"),
    ("不知道", "bzd"),
    ("有道理", "ydl"),
    ("有意思", "yys"),
    ("干什么", "gsm"),
    ("明天见", "mtj"),
    ("不客气", "bkq"),
    ("无所谓", "wsw"),
    ("没问题", "mwt"),
    ("怎么办", "zmb"),
    ("为什么", "wsm"),
    ("差不多", "cbd"),
    ("不得不", "bdb"),
    ("不可能", "bkn"),
    ("不一定", "byd"),
    ("没意思", "mys"),
    ("别这样", "bzy"),
    ("辛苦了", "xkl"),
    ("怎么样", "zmy"),
    ("没什么", "msm"),
    ("没必要", "mby"),
    ("来不及", "lbj"),
    ("看不懂", "kbd"),
    ("听不懂", "tbd"),
    ("受不了", "sbl"),
    ("了不起", "lbq"),
    ("说不定", "sbd"),
    ("怪不得", "gbd"),
    ("还可以", "hky"),
    ("早上好", "zsh"),
    ("晚上好", "wsh"),
    ("哈哈哈", "hhh"),

    # 3) 日常高频 2 字问候与应答
    ("晚安", "wa"),
    ("早安", "za"),
    ("你好", "nh"),
    ("再见", "zj"),
    ("拜拜", "bb"),
    ("谢谢", "xx"),
    ("加油", "jy"),
    ("好的", "hd"),
    ("可以", "ky"),
    ("不行", "bx"),
    ("确实", "qs"),
    ("当然", "dr"),
    ("哈哈", "hh"),

    # 4) 高频四字成语与惯用语
    ("莫名其妙", "mmqm"),
    ("不可思议", "bksy"),
    ("一模一样", "ymyy"),
    ("实话实说", "shss"),
    ("一言难尽", "yynj"),
    ("哭笑不得", "kxbd"),
    ("迫不及待", "pbjd"),
    ("恍然大悟", "hrdw"),
    ("顺其自然", "sqzr"),
    ("理所当然", "lsdr"),
)

# 显式标注的谐音/数字混写缩写：(词组, 缩写, {字符下标: (约定符号, 规则说明)})
# 未在规则字典中的字符下标仍强制走 Unihan 读音首字母核验。
CURATED_HYBRID_PHRASES: tuple[tuple[str, str, dict[int, tuple[str, str]]], ...] = (
    (
        "有一说一",
        "u1s1",
        {
            0: ("u", "有→u"),
            1: ("1", "一→1"),
            3: ("1", "一→1"),
        },
    ),
)


def _unihan_version() -> str:
    prov_path = ROOT / "data" / "provenance.json"
    if prov_path.exists():
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
        for rec in prov.get("sources", []):
            if rec.get("id") == "unihan":
                ver = str(rec.get("version", "")).split("（")[0].strip()
                if ver:
                    return ver
    return "18.0.0"


def _pinyin_initial(pinyin: str) -> str | None:
    """将带调拼音归一化为小写 ASCII 首字母（a–z）。"""
    decomposed = unicodedata.normalize("NFD", pinyin.strip().lower())
    base = "".join(c for c in decomposed if not unicodedata.combining(c))
    if base and "a" <= base[0] <= "z":
        return base[0]
    return None


def _primary_initial(rec: dict[str, object] | None) -> str | None:
    """提取单字主读音首字母：优先 kMandarin，缺失时按频次降序回退 kHanyuPinlu。"""
    if not rec:
        return None
    mandarin: list[str] = rec.get("mandarin", [])  # type: ignore[assignment]
    for py in mandarin:
        ini = _pinyin_initial(py)
        if ini is not None:
            return ini
    pinlu: list[tuple[str, int]] = rec.get("pinlu", [])  # type: ignore[assignment]
    for py, _ in sorted(pinlu, key=lambda pair: -pair[1]):
        ini = _pinyin_initial(py)
        if ini is not None:
            return ini
    return None


def _valid_initials(rec: dict[str, object] | None) -> set[str]:
    """提取单字在 kMandarin 与 kHanyuPinlu 中的全部合法首字母集合（兼容多音字）。"""
    if not rec:
        return set()
    initials: set[str] = set()
    mandarin: list[str] = rec.get("mandarin", [])  # type: ignore[assignment]
    pinlu: list[tuple[str, int]] = rec.get("pinlu", [])  # type: ignore[assignment]
    for py in mandarin:
        ini = _pinyin_initial(py)
        if ini is not None:
            initials.add(ini)
    for py, _ in pinlu:
        ini = _pinyin_initial(py)
        if ini is not None:
            initials.add(ini)
    return initials


def build_initial_map(readings: dict[str, dict[str, object]]) -> dict[str, str]:
    """构建 GB2312 一级字（chars_level1.txt）主读音首字母映射表。"""
    level1 = [
        ln
        for ln in (ROOT / "chars_level1.txt").read_text(encoding="utf-8").splitlines()
        if ln
    ]
    initial_map: dict[str, str] = {}
    for ch in level1:
        ini = _primary_initial(readings.get(ch))
        if ini is not None:
            initial_map[ch] = ini
    if len(initial_map) < 3750:
        raise SystemExit(
            f"GB2312 一级字首字母覆盖不足: {len(initial_map)}/{len(level1)} (< 3750)"
        )
    return initial_map


def _verify_pure_phrase(
    phrase: str, abbrev: str, readings: dict[str, dict[str, object]]
) -> None:
    if not CJK_RE.match(phrase) or not (2 <= len(phrase) <= 5):
        raise SystemExit(f"词组格式或长度非法: {phrase!r}")
    if not abbrev.isascii() or not abbrev.isalpha() or abbrev != abbrev.lower():
        raise SystemExit(f"纯字母缩写格式非法: {phrase} -> {abbrev!r}")
    if len(abbrev) != len(phrase):
        raise SystemExit(f"缩写长度与词组不匹配: {phrase} -> {abbrev!r}")
    for ch, letter in zip(phrase, abbrev):
        valid = _valid_initials(readings.get(ch))
        if letter not in valid:
            raise SystemExit(
                f"拼音首字母核验失败: {phrase} -> {abbrev!r}，"
                f"字 {ch!r} 期望 {letter!r}，Unihan 合法首字母={sorted(valid)}"
            )


def _verify_hybrid_phrase(
    phrase: str,
    abbrev: str,
    rules: dict[int, tuple[str, str]],
    readings: dict[str, dict[str, object]],
) -> str:
    if not CJK_RE.match(phrase) or not (2 <= len(phrase) <= 5):
        raise SystemExit(f"混写词组格式或长度非法: {phrase!r}")
    if not ABBREV_RE.match(abbrev) or len(abbrev) != len(phrase):
        raise SystemExit(f"混写缩写格式或长度非法: {phrase} -> {abbrev!r}")
    notes: list[str] = []
    for idx, (ch, sym) in enumerate(zip(phrase, abbrev)):
        if idx in rules:
            expected_sym, desc = rules[idx]
            if sym != expected_sym:
                raise SystemExit(
                    f"混写规则不匹配: {phrase} -> {abbrev!r} 下标 {idx} "
                    f"实际 {sym!r} != 规则 {expected_sym!r}"
                )
            if desc not in notes:
                notes.append(desc)
        else:
            valid = _valid_initials(readings.get(ch))
            if sym not in valid:
                raise SystemExit(
                    f"混写词组其余字核验失败: {phrase} -> {abbrev!r}，"
                    f"字 {ch!r} 期望 {sym!r}，Unihan 合法首字母={sorted(valid)}"
                )
    return ", ".join(notes)


def main() -> None:
    unihan_ver = _unihan_version()
    readings = unihan_io.load_readings()
    initial_map = build_initial_map(readings)

    pure_source = f"Unihan {unihan_ver} kMandarin/kHanyuPinlu 首字母核验"
    rows: list[tuple[str, str, str, str]] = []
    seen: set[str] = set()

    for phrase, abbrev in CURATED_PHRASES:
        if phrase in seen:
            raise SystemExit(f"重复词组: {phrase}")
        _verify_pure_phrase(phrase, abbrev, readings)
        seen.add(phrase)
        rows.append((phrase, abbrev, "phrase", pure_source))

    for phrase, abbrev, rules in CURATED_HYBRID_PHRASES:
        if phrase in seen:
            raise SystemExit(f"重复词组: {phrase}")
        rule_desc = _verify_hybrid_phrase(phrase, abbrev, rules, readings)
        seen.add(phrase)
        hybrid_source = f"Unihan {unihan_ver} + 显式混写规则核验（{rule_desc}）"
        rows.append((phrase, abbrev, "phrase", hybrid_source))

    # 按词组长度降序、字典序排序，便于最长匹配
    rows.sort(key=lambda r: (-len(r[0]), r[0]))
    phrase_map = {r[0]: r[1] for r in rows}

    header = [
        "# abbrev_dictionary.tsv —— 拼音首字母缩写风格词库（GPL-3.0-or-later）",
        f"# 独立风格层，与主词库互不冲突；全部词组经 Unihan {unihan_ver} 读音首字母或显式混写规则核验",
        "# columns: 词组<TAB>缩写<TAB>分类(phrase)<TAB>数据来源",
    ]
    body = ["\t".join(r) for r in rows]
    (ROOT / "abbrev_dictionary.tsv").write_text(
        "\n".join(header + body) + "\n", encoding="utf-8", newline="\n"
    )

    out_dir = ROOT / "export"
    out_dir.mkdir(exist_ok=True)
    export_obj = {
        "phrase": phrase_map,
        "initial": initial_map,
    }
    (out_dir / "abbrev_dictionary.json").write_text(
        json.dumps(export_obj, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    pure_count = len(CURATED_PHRASES)
    hybrid_count = len(CURATED_HYBRID_PHRASES)
    print(
        f"abbrev_dictionary.tsv: total={len(rows)} "
        f"(pure={pure_count}, hybrid={hybrid_count})  "
        f"initial_map={len(initial_map)}/3755"
    )
    print("Samples:", "  ".join(f"{r[0]}->{r[1]}" for r in rows[:15]))


if __name__ == "__main__":
    main()
