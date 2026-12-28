# SPDX-License-Identifier: GPL-3.0-or-later
"""构建谚文视觉形近词库（hangul_dictionary.tsv），独立风格层。

数据来源:
  - candidates/visual_hangul.tsv（Noto Sans CJK SC 渲染像素 IoU 预计算候选，37550 行）
  - char_freq.tsv（Unihan kHanyuPinlu 汇总字频）
  - chars_level1.txt（GB2312 一级字 3755 字）

筛选与两阶段分配规则:
  - 按字频降序（同频按 Unicode 码位升序）处理 GB2312 一级字。
  - 仅保留单字谚文音节（U+AC00..U+D7A3），IoU 下限 >= 0.40（优先 >= 0.45）。
  - 每字分配 1–2 个不重复谚文写法；第 2 个写法要求 IoU >= 0.42。
  - 全局复用上限两阶段分配：
      Pass 1：全局复用 <= 1（先为各字分配独占首候选，再补充独占次候选）。
      Pass 2：全局复用 <= 3（补齐首候选空缺，再补充次候选）；严禁任何谚文被 > 3 个汉字共享。

注意:
  - 谚文字符需要系统/浏览器/移动端具备韩文字体回退（如 Malgun Gothic、Noto Sans CJK KR），
    不包含在面向 Windows 默认宋体（SimSun）的主词库 own_dictionary.tsv 中。

输出:
  - hangul_dictionary.tsv          （原字<TAB>谚文1 谚文2<TAB>最高IoU<TAB>数据来源）
  - export/hangul_dictionary.json  （{"原字": ["谚文1", ...]}）
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES_PATH = ROOT / "candidates" / "visual_hangul.tsv"
FREQ_PATH = ROOT / "char_freq.tsv"
LEVEL1_PATH = ROOT / "chars_level1.txt"
OUT_TSV = ROOT / "hangul_dictionary.tsv"
OUT_JSON = ROOT / "export" / "hangul_dictionary.json"

MIN_IOU_PRIMARY = 0.40
PREFER_IOU = 0.45
MIN_IOU_SECOND = 0.42
PASS1_MAX_REUSE = 1
PASS2_MAX_REUSE = 3
HANGUL_LO = 0xAC00
HANGUL_HI = 0xD7A3
DEFAULT_SOURCE = "Noto Sans CJK 渲染 IoU"


def _is_hangul_syllable(ch: str) -> bool:
    return len(ch) == 1 and HANGUL_LO <= ord(ch) <= HANGUL_HI


def _load_level1() -> list[str]:
    return [
        ln for ln in LEVEL1_PATH.read_text(encoding="utf-8").splitlines() if ln
    ]


def _load_freq() -> dict[str, int]:
    freq: dict[str, int] = {}
    if not FREQ_PATH.exists():
        return freq
    for ln in FREQ_PATH.read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        parts = ln.split("\t")
        if len(parts) == 2:
            freq[parts[0]] = int(parts[1])
    return freq


def _load_candidates(
    l1_set: set[str],
) -> dict[str, list[tuple[str, float, str]]]:
    """读取 visual_hangul.tsv，过滤到 U+AC00..U+D7A3 且 IoU >= MIN_IOU_PRIMARY。"""
    best_per_pair: dict[str, dict[str, tuple[float, str]]] = {}
    for ln in CANDIDATES_PATH.read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        parts = ln.split("\t")
        if len(parts) < 5:
            continue
        orig, cand, _sub, score_s, source = parts[:5]
        if orig not in l1_set or not _is_hangul_syllable(cand):
            continue
        score = float(score_s)
        if score < MIN_IOU_PRIMARY:
            continue
        bucket = best_per_pair.setdefault(orig, {})
        prev = bucket.get(cand)
        if prev is None or score > prev[0]:
            bucket[cand] = (score, source or DEFAULT_SOURCE)

    ordered: dict[str, list[tuple[str, float, str]]] = {}
    for orig, pairs in best_per_pair.items():
        # 按分数降序、码位升序稳定排序（自然优先 >= 0.45 的高分候选）
        ordered[orig] = sorted(
            ((cand, sc, src) for cand, (sc, src) in pairs.items()),
            key=lambda item: (-item[1], ord(item[0])),
        )
    return ordered


def _pick_candidate(
    cands: list[tuple[str, float, str]],
    chosen: set[str],
    usage: Counter[str],
    min_score: float,
    max_reuse: int,
) -> tuple[str, float, str] | None:
    """在满足分数与全局复用上限的前提下，优先挑选 >= PREFER_IOU 的最高分候选。"""
    for threshold in (max(min_score, PREFER_IOU), min_score):
        for cand, score, src in cands:
            if score < threshold:
                break
            if cand in chosen:
                continue
            if usage[cand] < max_reuse:
                return cand, score, src
    return None


def main() -> None:
    l1_list = _load_level1()
    l1_set = set(l1_list)
    freq = _load_freq()
    candidates = _load_candidates(l1_set)

    # 按字频降序、码位升序处理 GB2312 一级字
    ordered_chars = sorted(l1_list, key=lambda ch: (-freq.get(ch, 0), ord(ch)))

    selected: dict[str, list[tuple[str, float, str]]] = {}
    usage: Counter[str] = Counter()

    # Pass 1a: 独占首候选（全局复用 <= 1，IoU >= 0.40）
    for ch in ordered_chars:
        cands = candidates.get(ch)
        if not cands:
            continue
        pick = _pick_candidate(
            cands, set(), usage, MIN_IOU_PRIMARY, PASS1_MAX_REUSE
        )
        if pick is not None:
            selected[ch] = [pick]
            usage[pick[0]] += 1

    # Pass 1b: 独占次候选（全局复用 <= 1，IoU >= 0.42）
    for ch in ordered_chars:
        picks = selected.get(ch)
        if not picks or len(picks) >= 2:
            continue
        cands = candidates.get(ch, [])
        chosen = {p[0] for p in picks}
        pick = _pick_candidate(
            cands, chosen, usage, MIN_IOU_SECOND, PASS1_MAX_REUSE
        )
        if pick is not None:
            picks.append(pick)
            usage[pick[0]] += 1

    # Pass 2a: 放宽复用至 <= 3 补齐尚未分配首候选的字（IoU >= 0.40）
    for ch in ordered_chars:
        if ch in selected:
            continue
        cands = candidates.get(ch)
        if not cands:
            continue
        pick = _pick_candidate(
            cands, set(), usage, MIN_IOU_PRIMARY, PASS2_MAX_REUSE
        )
        if pick is not None:
            selected[ch] = [pick]
            usage[pick[0]] += 1

    # Pass 2b: 放宽复用至 <= 3 补充第 2 个写法（IoU >= 0.42）
    for ch in ordered_chars:
        picks = selected.get(ch)
        if not picks or len(picks) >= 2:
            continue
        cands = candidates.get(ch, [])
        chosen = {p[0] for p in picks}
        pick = _pick_candidate(
            cands, chosen, usage, MIN_IOU_SECOND, PASS2_MAX_REUSE
        )
        if pick is not None:
            picks.append(pick)
            usage[pick[0]] += 1

    rows: list[str] = []
    export_map: dict[str, list[str]] = {}
    two_count = 0
    ge45_count = 0

    for ch in ordered_chars:
        picks = selected.get(ch)
        if not picks:
            continue
        picks.sort(key=lambda item: (-item[1], ord(item[0])))
        writings = [p[0] for p in picks]
        max_iou = picks[0][1]
        source = picks[0][2]
        if len(writings) == 2:
            two_count += 1
        if max_iou >= PREFER_IOU:
            ge45_count += 1
        rows.append("\t".join((ch, " ".join(writings), f"{max_iou:.2f}", source)))
        export_map[ch] = writings

    header = [
        "# hangul_dictionary.tsv —— 谚文视觉形近词库（GPL-3.0-or-later）",
        "# 注意：本词库依赖韩文字体回退（浏览器/移动端/Windows Malgun Gothic 等），不纳入面向 Windows SimSun 的主词库 own_dictionary.tsv",
        "# 筛选阈值：首候选 IoU >= 0.40（优先 >= 0.45），次候选 IoU >= 0.42；两阶段全局复用上限 Pass1 <= 1、Pass2 <= 3",
        "# columns: 原字<TAB>谚文1 谚文2<TAB>最高IoU<TAB>数据来源",
    ]
    OUT_TSV.write_text(
        "\n".join(header + rows) + "\n", encoding="utf-8", newline="\n"
    )

    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(
        json.dumps(export_map, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    max_reuse = max(usage.values()) if usage else 0
    reuse_dist = Counter(usage.values())
    print(
        f"hangul_dictionary.tsv: total={len(rows)}  "
        f"one={len(rows) - two_count}  two={two_count}  "
        f"max_iou>=0.45={ge45_count}  unique_hangul={len(usage)}  "
        f"max_reuse={max_reuse}  reuse_dist={dict(sorted(reuse_dist.items()))}"
    )


if __name__ == "__main__":
    main()
