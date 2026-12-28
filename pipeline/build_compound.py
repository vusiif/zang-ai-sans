"""构建可溯源的合字火星文字库（2~3 字词组 -> 1 个合体字），基于 CHISE IDS（GPL-2.0-or-later）。

典型示例:
  - 否定/方言合字：不好 -> 孬（⿱不好）、不要 -> 嫑（⿱不要）、不用 -> 甭（⿱不用）、
                   不大 -> 奀（⿱不大）、不正 -> 歪（⿱不正）、勿用 -> 甮（⿱勿用）
  - 会意词组合字：真心 -> 㥲（⿱真心）、好心 -> 恏（⿱好心）、有心 -> 㤫（⿱有心）、
                   二心 -> 忈（⿱二心）、明白 -> 㿢（⿱明白）、大小 -> 夵（⿱大小）、
                   山水 -> 汖（⿱山水）、水土 -> 坔（⿱水土）、合手 -> 㧱（⿰合手）
  - 叠字生僻合体：人人 -> 仌、火火 -> 炏、水水 -> 沝、山山 -> 屾、日日 -> 昍、
                   口口 -> 吅、女女 -> 奻、又又 -> 㕛、金金金 -> 鑫、火火火 -> 焱、
                   水水水 -> 淼、土土土 -> 垚、牛牛牛 -> 犇、马马马 -> 骉、心心心 -> 惢、
                   小小小 -> 尛、白白白 -> 皛、田田田 -> 畾、毛毛毛 -> 毳 等

全部条目强制通过 CHISE IDS（扁平或 1 层递归展开）结构验证与 Windows 默认字体可显示校验。

输出:
  - compound_dictionary.tsv          （词组<TAB>合字<TAB>分类<TAB>IDS<TAB>数据来源）
  - export/compound_dictionary.json  （{"词组": "合字", ...}）
"""
from __future__ import annotations

import json
from pathlib import Path

from . import display
from .ids_io import IdsIndex, OP_SET, _leaves

ROOT = Path(__file__).resolve().parents[1]

# 精选高质量合字映射：(词组, 合字, 分类)
# 每条均会在构建时强制核验 CHISE IDS 结构与 Windows 可显示性，不通过直接报错。
CURATED_COMPOUNDS: tuple[tuple[str, str, str], ...] = (
    # 1) 否定/方言经典合字
    ("不好", "孬", "negation"),
    ("不要", "嫑", "negation"),
    ("不用", "甭", "negation"),
    ("不大", "奀", "negation"),
    ("不正", "歪", "negation"),
    ("勿用", "甮", "negation"),
    # 2) 会意/词组合字（合字本身为生僻/趣味字）
    ("大小", "夵", "phrase"),
    ("山水", "汖", "phrase"),
    ("水土", "坔", "phrase"),
    ("真心", "㥲", "phrase"),
    ("好心", "恏", "phrase"),
    ("有心", "㤫", "phrase"),
    ("二心", "忈", "phrase"),
    ("明白", "㿢", "phrase"),
    ("合手", "㧱", "phrase"),
    ("九日", "旮", "phrase"),
    ("金木", "鈢", "phrase"),
    # 3) 二叠/三叠生僻合体字
    ("人人", "仌", "redup"),
    ("火火", "炏", "redup"),
    ("水水", "沝", "redup"),
    ("山山", "屾", "redup"),
    ("日日", "昍", "redup"),
    ("口口", "吅", "redup"),
    ("女女", "奻", "redup"),
    ("又又", "㕛", "redup"),
    ("火火火", "焱", "redup"),
    ("水水水", "淼", "redup"),
    ("金金金", "鑫", "redup"),
    ("土土土", "垚", "redup"),
    ("石石石", "磊", "redup"),
    ("牛牛牛", "犇", "redup"),
    ("马马马", "骉", "redup"),
    ("心心心", "惢", "redup"),
    ("小小小", "尛", "redup"),
    ("白白白", "皛", "redup"),
    ("田田田", "畾", "redup"),
    ("女女女", "姦", "redup"),
    ("毛毛毛", "毳", "redup"),
)

# 偏旁异形归一（仅用于校验如 牪=⿰牜牛 -> 牛牛）
RADICAL_NORM = {"牜": "牛"}


def _ids_ref() -> str:
    prov = json.loads((ROOT / "data" / "provenance.json").read_text(encoding="utf-8"))
    for rec in prov["sources"]:
        if rec["id"] == "ids":
            return rec["version"].split()[-1][:8]
    return "unknown"


def _expand_leaves(ch: str, idx: IdsIndex, depth: int = 0) -> list[tuple[str, str]]:
    """返回 [(展开后的叶子拼接串, 对应原始 IDS)]，支持 0–1 层递归展开（如 焱 = ⿱火炏 -> 火火火）。"""
    out: list[tuple[str, str]] = []
    for ids in idx.ids_of.get(ch, ()):
        leaves = _leaves(ids)
        out.append(("".join(leaves), ids))
        if depth == 0 and len(leaves) == 2:
            # 允许将第 2 个叶子（如 炏/沝/林/吅/牪/奻）再展开一层验证三叠字
            sub_ids_list = idx.ids_of.get(leaves[1], ())
            for sids in sub_ids_list:
                sleaves = _leaves(sids)
                if len(sleaves) == 2:
                    out.append((leaves[0] + "".join(sleaves), ids))
    return out


def _norm(seq: str) -> str:
    return "".join(RADICAL_NORM.get(c, c) for c in seq)


def verify_ids(term: str, target: str, idx: IdsIndex) -> str:
    for seq, raw_ids in _expand_leaves(target, idx):
        if seq == term or _norm(seq) == term:
            return raw_ids
    raise SystemExit(
        f"合字校验失败: {term} -> {target} 在 CHISE IDS 中未找到匹配分解 "
        f"(实际 IDS={idx.ids_of.get(target)})"
    )


def main() -> None:
    idx = IdsIndex.load()
    source = f"chise/ids @{_ids_ref()}"

    rows: list[tuple[str, str, str, str, str]] = []
    mapping: dict[str, str] = {}
    seen: set[str] = set()

    for term, target, cat in CURATED_COMPOUNDS:
        if term in seen:
            raise SystemExit(f"重复词组: {term}")
        if not display.displayable(target):
            raise SystemExit(f"Windows 默认字体不可显示: {term} -> {target}")
        raw_ids = verify_ids(term, target, idx)
        seen.add(term)
        rows.append((term, target, cat, raw_ids, source))
        mapping[term] = target

    # 按词长降序、词条排序（便于最长匹配）
    rows.sort(key=lambda r: (-len(r[0]), r[0]))
    ordered_map = {r[0]: r[1] for r in rows}

    header = [
        "# compound_dictionary.tsv —— 合字火星文字库（2~3 字 -> 1 个合体字，GPL-3.0-or-later）",
        "# 独立于单字一对一主词库 own_dictionary.tsv；全部经 CHISE IDS 结构核验且 Windows 可显示",
        "# columns: 词组<TAB>合字<TAB>分类(negation/phrase/redup)<TAB>IDS<TAB>数据来源",
    ]
    body = ["\t".join(r) for r in rows]
    (ROOT / "compound_dictionary.tsv").write_text(
        "\n".join(header + body) + "\n", encoding="utf-8", newline="\n"
    )

    out_dir = ROOT / "export"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "compound_dictionary.json").write_text(
        json.dumps(ordered_map, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    print(f"compound_dictionary.tsv: total={len(rows)}")
    print("Samples:", "  ".join(f"{r[0]}->{r[1]}" for r in rows[:18]))


if __name__ == "__main__":
    main()
