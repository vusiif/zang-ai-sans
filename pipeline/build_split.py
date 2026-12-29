"""构建分级拆字火星文字库（1 -> 2~3 字），基于 CHISE IDS（GPL-2.0-or-later）。

独立交付，绝不混入单字一对一主词库 own_dictionary.tsv（遵守 mars.md 红线）。

分级规则:
  - pure（Tier 1，纯独立成字）:
      扁平单层结构（⿰/⿱/⿲/⿳ 或常见字框 门/厂/广/尸/户/走/气），
      2–3 个叶子全部为 GB2312 一级常用字且不在纯偏旁黑名单内，
      例如：好->女子、明->日月、鲜->鱼羊、歪->不正、森->木木木、问->门口。
  - radical（Tier 2，含可读偏旁/二级字部件）:
      扁平单层结构（线性或常见包围），2–3 个叶子属于一级/二级字或清晰可读常见偏旁
      （如 亻氵扌艹忄讠钅阝辶彳犭纟饣衤礻疒宀灬攵刂冫 等），全部 Windows 可显示，
      例如：休->亻木、泪->氵目、安->宀女、病->疒丙、边->辶力。

输出:
  - split_dictionary.tsv          （原字<TAB>拆字<TAB>级别<TAB>IDS<TAB>来源）
  - export/split_dictionary.json  （{"pure": {...}, "radical": {...}}）
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from . import display
from .ids_io import IdsIndex, _leaves

ROOT = Path(__file__).resolve().parents[1]

LINEAR_OPS = frozenset("⿰⿱⿲⿳")
ENCLOSE_OPS = frozenset("⿴⿵⿶⿷⿸⿹⿺")
# 直观可拆的独立成字外框（如 问->门口、床->广木、层->尸云、房->户方、超->走召、氛->气分）
PURE_FRAME_CHARS = frozenset("门厂广尸户走气衣")

# 排除不雅拆字（如 咬->口交）与视觉破碎的异形包围拆字
EXCLUDE_ORIGS = frozenset("咬命章街衙威咸戌")

# 单独不成日常独立字的偏旁/笔画（即使在 GB2312 二级字表里也不归入 pure）
NON_STANDALONE_RADICALS = frozenset(
    "亻氵扌艹忄讠钅阝辶彳犭纟饣衤礻疒宀灬攵刂冫冖凵卩厶廴廾弋彐彡"
    "攴爫牜罒耂肀夂夊勹匚匸囗尢巛屮丬爿亠丶丨丿乙亅"
)

# Tier 2 允许的清晰可读偏旁白名单（Windows 默认字体可清晰辨认）
READABLE_RADICALS = frozenset(
    "亻氵扌艹忄讠钅阝辶彳犭纟饣衤礻疒宀灬攵刂冫冖凵卩廴廾彡爫牜罒囗勹夂"
)


def _ids_ref() -> str:
    prov = json.loads((ROOT / "data" / "provenance.json").read_text(encoding="utf-8"))
    for rec in prov["sources"]:
        if rec["id"] == "ids":
            return rec["version"].split()[-1][:8]
    return "unknown"


def _load_chars(name: str) -> list[str]:
    return [ln for ln in (ROOT / name).read_text(encoding="utf-8").splitlines() if ln]


def _load_freq() -> dict[str, int]:
    freq: dict[str, int] = {}
    p = ROOT / "char_freq.tsv"
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln and not ln.startswith("#"):
                parts = ln.split("\t")
                if len(parts) == 2:
                    freq[parts[0]] = int(parts[1])
    return freq


def pick_split(
    ch: str,
    ids_list: list[str],
    l1_set: set[str],
    word_set: set[str],
) -> tuple[str, str, str] | None:
    """为单个汉字挑选最清晰的一条扁平拆字：(split_text, tier, ids)。"""
    # 优先级（数字越小越优）：
    # 0: linear + 全一级纯独立成字
    # 1: 直观外框(PURE_FRAME_CHARS) + 全一级纯独立成字
    # 2: linear/enclose + 全一二级字或可读偏旁（radical）
    best: tuple[int, int, str, str, str] | None = None

    for ids in ids_list:
        op = ids[0]
        leaves = _leaves(ids)
        n = len(leaves)
        if not (2 <= n <= 3):
            continue
        # 只要扁平单层算符，避免嵌套拆出晦涩顺序
        if len(ids) != n + 1:
            continue
        if any(lf == ch or not display.displayable(lf) for lf in leaves):
            continue

        split_text = "".join(leaves)
        all_l1_pure = all(
            (lf in l1_set and lf not in NON_STANDALONE_RADICALS) for lf in leaves
        )

        cand: tuple[int, int, str, str, str] | None = None
        if op in LINEAR_OPS and all_l1_pure:
            cand = (0, n, split_text, "pure", ids)
        elif op in ENCLOSE_OPS and all_l1_pure and leaves[0] in PURE_FRAME_CHARS:
            cand = (1, n, split_text, "pure", ids)
        elif (op in LINEAR_OPS or op in ENCLOSE_OPS) and all(
            (lf in word_set or lf in READABLE_RADICALS) for lf in leaves
        ):
            # 排除全为纯笔画/纯偏旁且无实字核心的拆法
            if any(lf not in NON_STANDALONE_RADICALS for lf in leaves):
                cand = (2, n, split_text, "radical", ids)

        if cand is not None and (best is None or cand[:2] < best[:2]):
            best = cand

    if best is None:
        return None
    return best[2], best[3], best[4]


def main() -> None:
    l1 = _load_chars("chars_level1.txt")
    l1_set = set(l1)
    l2_set = set(_load_chars("chars_level2.txt"))
    word_set = l1_set | l2_set
    freq = _load_freq()
    source = f"chise/ids @{_ids_ref()}"

    idx = IdsIndex.load()
    order = sorted(l1, key=lambda c: (-freq.get(c, 0), ord(c)))

    rows: list[tuple[str, str, str, str, str]] = []
    tier_counts: Counter[str] = Counter()
    pure_map: dict[str, str] = {}
    radical_map: dict[str, str] = {}

    for ch in order:
        if ch in EXCLUDE_ORIGS:
            continue
        ids_list = idx.ids_of.get(ch)
        if not ids_list:
            continue
        res = pick_split(ch, ids_list, l1_set, word_set)
        if res is None:
            continue
        split_text, tier, ids = res
        rows.append((ch, split_text, tier, ids, source))
        tier_counts[tier] += 1
        if tier == "pure":
            pure_map[ch] = split_text
        else:
            radical_map[ch] = split_text

    header = [
        "# split_dictionary.tsv —— 分级拆字火星文字库（1 -> 2~3 字，GPL-3.0-or-later）",
        "# 独立于单字一对一主词库 own_dictionary.tsv；全部出自 CHISE IDS 结构树，Windows 默认字体可显示",
        "# columns: 原字<TAB>拆字写法<TAB>级别(pure/radical)<TAB>IDS<TAB>数据来源",
    ]
    body = ["\t".join(r) for r in rows]
    (ROOT / "split_dictionary.tsv").write_text(
        "\n".join(header + body) + "\n", encoding="utf-8", newline="\n"
    )

    out_dir = ROOT / "export"
    out_dir.mkdir(exist_ok=True)
    payload = {
        "pure": pure_map,
        "radical": radical_map,
    }
    (out_dir / "split_dictionary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    print(
        f"split_dictionary.tsv: total={len(rows)}  "
        f"pure={tier_counts['pure']}  radical={tier_counts['radical']}"
    )
    print(f"export/split_dictionary.json: pure={len(pure_map)}, radical={len(radical_map)}")


if __name__ == "__main__":
    main()
