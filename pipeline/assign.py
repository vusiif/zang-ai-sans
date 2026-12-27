"""初选装配（策略版）：字频优先 + 分类配额 + 两轮分配（先独占后复用）。

策略（2026-12-27 确认，见 PROGRESS.md / mars.md 第四节）：
  1. 淘汰线：形近 IoU < 0.45 不入草稿；谚文维度不参与（独立文件交付）。
  2. 每字配额，按层优先级依次填充，总数 <= 3：
       形状层 shapeA : 异体（全部子类）+ 形近 IoU >= 0.55   <= 2
       结构层        : 加偏旁 / 换偏旁                      <= 2
       读音层        : 谐音                                <= 2
       弱形近补位    : 形近 0.45–0.55                      <= 1
  3. 分配顺序：char_freq 字频降序（无字频者靠后、同频按码点），
     高频字先抢被争用的写法——替代旧版码点序，修复同音组抢位问题。
  4. 两轮分配：第一轮复用上限 1（尽量一字一写法），未配满的字进入
     第二轮放行到复用上限 2；任何写法最多对应 2 个原字。
     同一写法跨维出现时归入优先级最高的层。
输出：draft_dictionary.tsv + draft_sources.tsv
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from . import rarity

ROOT = Path(__file__).resolve().parents[1]
CAND_DIR = ROOT / "candidates"

STEM2DIM = {"variants": "variants", "homophones": "homophone",
            "ids": "ids", "visual": "visual"}
DIM_TYPE = {"variants": "异体", "homophone": "谐音", "visual": "形近"}
# ids 维度的来源类型直接用子类（加偏旁 / 换偏旁）

VISUAL_FLOOR = 0.45   # 形近淘汰线
VISUAL_HERO = 0.55    # 招牌形近线
MAX_REUSE = 2         # 同一写法最多对应的原字数（两轮：1 -> 2）
TOTAL = 3             # 每字写法总数上限
QUOTA = {"shapeA": 2, "structure": 2, "sound": 2, "shapeB": 1}
PRIORITY = ("shapeA", "structure", "sound", "shapeB")

Pair = tuple[float, str, str, str, str, str]  # (分数, 原字, 写法, 维度, 子类, 来源)


def load_pairs() -> list[Pair]:
    pairs: list[Pair] = []
    for path in sorted(CAND_DIR.glob("*.tsv")):
        dim = STEM2DIM.get(path.stem)
        if dim is None:
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 5:
                continue
            orig, writing, subtype, score, source = parts[:5]
            try:
                s = float(score)
            except ValueError:
                continue
            pairs.append((s, orig, writing, dim, subtype, source))
    return pairs


def load_freq() -> dict[str, int]:
    """char_freq.tsv -> {字: 频次}。"""
    path = ROOT / "char_freq.tsv"
    freq: dict[str, int] = {}
    if not path.exists():
        return freq
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) == 2 and len(parts[0]) == 1:
            try:
                freq[parts[0]] = int(parts[1])
            except ValueError:
                continue
    return freq


def tier_of(pair: Pair) -> str | None:
    """配额层归属；None = 淘汰。"""
    score, _orig, _w, dim, _sub, _src = pair
    if dim == "visual":
        if score < VISUAL_FLOOR:
            return None
        return "shapeA" if score >= VISUAL_HERO else "shapeB"
    if dim == "variants":
        return "shapeA"
    if dim == "ids":
        return "structure"
    if dim == "homophone":
        return "sound"
    return None


def select(cand: list[Pair], used: Counter, got: list[Pair],
           max_reuse: int) -> None:
    """按层优先级 + 配额向 got 追加写法（原地）。

    max_reuse=1 时只允许尚未被占用的写法（独占轮）；
    max_reuse=2 时放行已被 1 字占用的写法（补位轮）。
    """
    # 每个写法归入优先级最高的层；同层保留分数高者
    best: dict[str, tuple[str, Pair]] = {}
    for p in cand:
        t = tier_of(p)
        if t is None:
            continue
        w = p[2]
        prev = best.get(w)
        if prev is None:
            best[w] = (t, p)
        else:
            pt, pp = prev
            if (PRIORITY.index(t) < PRIORITY.index(pt)
                    or (t == pt and p[0] > pp[0])):
                best[w] = (t, p)

    pools: dict[str, list[Pair]] = {t: [] for t in PRIORITY}
    for _w, (t, p) in best.items():
        pools[t].append(p)
    for t in PRIORITY:
        pools[t].sort(key=lambda p: (-p[0], rarity.rarity_rank(p[2]) or 0,
                                     ord(p[2])))

    have = {p[2] for p in got}
    filled: Counter[str] = Counter()
    for p in got:
        t = tier_of(p)
        if t:
            filled[t] += 1
    for t in PRIORITY:
        if len(got) >= TOTAL:
            break
        left = QUOTA[t] - filled[t]
        for p in pools[t]:
            if left == 0 or len(got) >= TOTAL:
                break
            if p[2] in have:
                continue
            if used[p[2]] >= max_reuse:
                continue
            got.append(p)
            used[p[2]] += 1
            have.add(p[2])
            filled[t] += 1
            left -= 1


def main() -> None:
    pairs = [p for p in load_pairs() if tier_of(p) is not None]
    if not pairs:
        raise SystemExit("candidates/ 为空，先运行 python -m pipeline.build_candidates")

    by_orig: dict[str, list[Pair]] = {}
    for p in pairs:
        by_orig.setdefault(p[1], []).append(p)

    level1 = [ln for ln in
              (ROOT / "chars_level1.txt").read_text(encoding="utf-8").splitlines()
              if ln]
    freq = load_freq()
    no_freq = sum(1 for o in level1 if o not in freq)
    order = sorted(level1, key=lambda o: (-freq.get(o, 0), ord(o)))

    assigned: dict[str, list[Pair]] = {}
    used: Counter[str] = Counter()
    tier_counts: Counter[str] = Counter()
    for orig in order:
        cand = by_orig.get(orig)
        if not cand:
            continue
        got: list[Pair] = []
        select(cand, used, got, max_reuse=1)          # 第一轮：独占优先
        if len(got) < TOTAL:
            select(cand, used, got, max_reuse=2)      # 第二轮：复用补位
        if got:
            assigned[orig] = got
            for p in got:
                tier_counts[tier_of(p) or "?"] += 1

    # ---- 输出 ----
    dict_lines = ["# draft_dictionary.tsv —— pipeline/assign.py 策略版初选",
                  "# 策略: 字频降序 | 形近IoU>=0.45 | 形状<=2 结构<=2 "
                  "读音<=2 弱形近<=1 | 总数<=3 | 两轮分配复用 1->2",
                  "# columns: 原字<TAB>写法1 写法2 ...（按层优先级+分数降序）"]
    src_lines = ["# draft_sources.tsv —— 每个写法的来源",
                 "# columns: 原字<TAB>写法<TAB>来源类型<TAB>数据来源及版本"]
    counts: Counter[int] = Counter()
    min_scores: list[float] = []
    for orig in level1:
        got = assigned.get(orig) or []
        if not got:
            continue
        counts[len(got)] += 1
        min_scores.append(min(p[0] for p in got))
        dict_lines.append(orig + "\t" + " ".join(p[2] for p in got))
        for _s, _o, w, dim, subtype, source in got:
            src_type = subtype if dim == "ids" else DIM_TYPE[dim]
            src_lines.append("\t".join((orig, w, src_type, source)))

    (ROOT / "draft_dictionary.tsv").write_text(
        "\n".join(dict_lines) + "\n", encoding="utf-8", newline="\n")
    (ROOT / "draft_sources.tsv").write_text(
        "\n".join(src_lines) + "\n", encoding="utf-8", newline="\n")

    # ---- 报告 ----
    covered = sum(counts.values())
    print(f"covered: {covered}/{len(level1)}  skipped: {len(level1) - covered}"
          f"（无候选），无字频: {no_freq}")
    print("writings per char:",
          " ".join(f"{k}个:{counts[k]}" for k in sorted(counts)))
    print("各层取用:",
          " ".join(f"{t}={tier_counts[t]}" for t in PRIORITY if tier_counts[t]))
    reuse_hist = Counter(used.values())
    print("复用分布:",
          " ".join(f"被{k}字共用:{v}" for k, v in sorted(reuse_hist.items())),
          f"（上限 {MAX_REUSE}）")
    print("top reused writings:",
          ", ".join(f"{w}×{n}" for w, n in used.most_common(8)))
    if min_scores:
        ss = sorted(min_scores)
        weak = sum(1 for x in ss if x < 0.50)
        print(f"每字最低分: p10={ss[int(len(ss)*0.1)]:.2f} "
              f"p50={ss[int(len(ss)*0.5)]:.2f}  最低分<0.50 的字数: {weak}")
    print("written: draft_dictionary.tsv, draft_sources.tsv")


if __name__ == "__main__":
    main()
