"""构建可溯源的和风假名风格词库（kana_dictionary.tsv），独立风格层，不与主词库构成冲突。

设计原则（风格层隔离）:
  - 不同风格层各自独立，允许目标假名与其他层（如单字主词库 own_dictionary.tsv）重叠，
    不视作冲突；用户按需开关风格或组合预设。

分级与来源分类:
  - particle  （日语助词/语气词语义直通，最高辨识度）:
      如 的->の、和->と、与->と、也->も、吗->か、呢->ね、啊->あ、哦->お、嗯->ん。
  - etymology （万叶假名正统汉字草书/楷书偏旁字源，公开文字学标准）:
      平假名源自汉字草书、片假名源自汉字楷书偏旁，如 世->せ セ、毛->も モ、
      也->や ヤ、女->め メ、奴->ぬ ヌ、加->か カ、天->て テ、止->と ト、
      不->ふ フ、和->わ ワ、礼->れ レ、由->ゆ ユ、千->チ、二->ニ、八->ハ、三->ミ 等。
  - cursive   （手写连笔草书视觉借形，注明原字源）:
      如 好->ぬ（手写连笔视觉似“好”，正统假名字源为“奴”）。

全部假名均强制校验 Windows 默认字体可显示性（simsun/msyh cmap）。

输出:
  - kana_dictionary.tsv          （原字<TAB>假名候选<TAB>分类<TAB>说明与出处）
  - export/kana_dictionary.json  （{"particle": {...}, "etymology": {...}, "cursive": {...}}）
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from . import display

ROOT = Path(__file__).resolve().parents[1]

# (原字, 假名候选元组, 分类, 说明与出处)
CURATED_KANA: tuple[tuple[str, tuple[str, ...], str, str], ...] = (
    # 1) 日语助词/语气词语义直通（particle）
    ("的", ("の",), "particle", "日语属格助词语义直通（草书字源：乃）"),
    ("和", ("と", "わ", "ワ"), "particle", "日语并列助词と + 万叶假名字源（和→わ/ワ）"),
    ("与", ("と", "よ", "ヨ"), "particle", "日语并列助词と + 万叶假名字源（與→よ/ヨ）"),
    ("也", ("も", "や", "ヤ"), "particle", "日语副助词も + 万叶假名字源（也→や/ヤ）"),
    ("吗", ("か",), "particle", "日语疑问终助词语义直通"),
    ("呢", ("ね",), "particle", "日语确认语气终助词语义直通"),
    ("啊", ("あ",), "particle", "日语感叹拟声词语义直通"),
    ("哦", ("お",), "particle", "日语感叹拟声词语义直通"),
    ("嗯", ("ん",), "particle", "日语应答拟声词语义直通"),

    # 2) 手写连笔草书视觉借形（cursive）
    ("好", ("ぬ",), "cursive", "手写连笔草书借形（假名正统字源：奴）"),

    # 3) 万叶假名正统汉字草书/楷书偏旁字源（etymology）
    ("安", ("あ",), "etymology", "万叶假名字源（草书：安→あ）"),
    ("阿", ("ア",), "etymology", "万叶假名字源（楷书偏旁：阿→ア）"),
    ("以", ("い",), "etymology", "万叶假名字源（草书：以→い）"),
    ("伊", ("イ",), "etymology", "万叶假名字源（楷书偏旁：伊→イ）"),
    ("宇", ("う", "ウ"), "etymology", "万叶假名字源（草书/楷书：宇→う/ウ）"),
    ("衣", ("え",), "etymology", "万叶假名字源（草书：衣→え）"),
    ("江", ("エ",), "etymology", "万叶假名字源（楷书偏旁：江→エ）"),
    ("于", ("お", "オ"), "etymology", "万叶假名字源（於→お/オ）"),
    ("加", ("か", "カ"), "etymology", "万叶假名字源（草书/楷书：加→か/カ）"),
    ("几", ("き", "キ"), "etymology", "万叶假名字源（幾→き/キ）"),
    ("久", ("く", "ク"), "etymology", "万叶假名字源（草书/楷书：久→く/ク）"),
    ("计", ("け",), "etymology", "万叶假名字源（草书：計→け）"),
    ("介", ("ケ",), "etymology", "万叶假名字源（楷书偏旁：介→ケ）"),
    ("己", ("こ", "コ"), "etymology", "万叶假名字源（草书/楷书：己→こ/コ）"),
    ("左", ("さ",), "etymology", "万叶假名字源（草书：左→さ）"),
    ("散", ("サ",), "etymology", "万叶假名字源（楷书偏旁：散→サ）"),
    ("之", ("し", "シ"), "etymology", "万叶假名字源（草书/楷书：之→し/シ）"),
    ("寸", ("す",), "etymology", "万叶假名字源（草书：寸→す）"),
    ("须", ("ス",), "etymology", "万叶假名字源（楷书偏旁：須→ス）"),
    ("世", ("せ", "セ"), "etymology", "万叶假名字源（草书/楷书：世→せ/セ）"),
    ("曾", ("そ", "ソ"), "etymology", "万叶假名字源（草书/楷书：曾→そ/ソ）"),
    ("太", ("た",), "etymology", "万叶假名字源（草书：太→た）"),
    ("多", ("タ",), "etymology", "万叶假名字源（楷书偏旁：多→タ）"),
    ("知", ("ち",), "etymology", "万叶假名字源（草书：知→ち）"),
    ("千", ("チ",), "etymology", "万叶假名字源（楷书变形：千→チ）"),
    ("川", ("つ", "ツ"), "etymology", "万叶假名字源（草书/楷书：川→つ/ツ）"),
    ("天", ("て", "テ"), "etymology", "万叶假名字源（草书/楷书：天→て/テ）"),
    ("止", ("と", "ト"), "etymology", "万叶假名字源（草书/楷书：止→と/ト）"),
    ("奈", ("な", "ナ"), "etymology", "万叶假名字源（草书/楷书：奈→な/ナ）"),
    ("仁", ("に",), "etymology", "万叶假名字源（草书：仁→に）"),
    ("二", ("ニ",), "etymology", "万叶假名字源（楷书：二→ニ）"),
    ("奴", ("ぬ", "ヌ"), "etymology", "万叶假名字源（草书/楷书：奴→ぬ/ヌ）"),
    ("乃", ("の", "ノ"), "etymology", "万叶假名字源（草书/楷书：乃→の/ノ）"),
    ("波", ("は",), "etymology", "万叶假名字源（草书：波→は）"),
    ("八", ("ハ",), "etymology", "万叶假名字源（楷书：八→ハ）"),
    ("比", ("ひ", "ヒ"), "etymology", "万叶假名字源（草书/楷书：比→ひ/ヒ）"),
    ("不", ("ふ", "フ"), "etymology", "万叶假名字源（草书/楷书：不→ふ/フ）"),
    ("部", ("へ", "ヘ"), "etymology", "万叶假名字源（草书/楷书：部→へ/ヘ）"),
    ("保", ("ほ", "ホ"), "etymology", "万叶假名字源（草书/楷书：保→ほ/ホ）"),
    ("末", ("ま", "マ"), "etymology", "万叶假名字源（草书/楷书：末→ま/マ）"),
    ("美", ("み",), "etymology", "万叶假名字源（草书：美→み）"),
    ("三", ("ミ",), "etymology", "万叶假名字源（楷书：三→ミ）"),
    ("武", ("む",), "etymology", "万叶假名字源（草书：武→む）"),
    ("女", ("め", "メ"), "etymology", "万叶假名字源（草书/楷书：女→め/メ）"),
    ("毛", ("も", "モ"), "etymology", "万叶假名字源（草书/楷书：毛→も/モ）"),
    ("由", ("ゆ", "ユ"), "etymology", "万叶假名字源（草书/楷书：由→ゆ/ユ）"),
    ("良", ("ら", "ラ"), "etymology", "万叶假名字源（草书/楷书：良→ら/ラ）"),
    ("利", ("り", "リ"), "etymology", "万叶假名字源（草书/楷书：利→り/リ）"),
    ("留", ("る",), "etymology", "万叶假名字源（草书：留→る）"),
    ("流", ("ル",), "etymology", "万叶假名字源（楷书偏旁：流→ル）"),
    ("礼", ("れ", "レ"), "etymology", "万叶假名字源（草书/楷书：礼→れ/レ）"),
    ("吕", ("ろ", "ロ"), "etymology", "万叶假名字源（草书/楷书：呂→ろ/ロ）"),
    ("远", ("を",), "etymology", "万叶假名字源（草书：遠→を）"),
    ("乎", ("ヲ",), "etymology", "万叶假名字源（楷书偏旁：乎→ヲ）"),
    ("无", ("ん",), "etymology", "万叶假名字源（草书：无→ん）"),
    ("尔", ("ン",), "etymology", "万叶假名字源（楷书偏旁：尔→ン）"),
)


def main() -> None:
    common = {
        ln
        for name in ("chars_level1.txt", "chars_level2.txt")
        for ln in (ROOT / name).read_text(encoding="utf-8").splitlines()
        if ln
    }
    seen: set[str] = set()
    rows: list[str] = []
    by_cat: dict[str, dict[str, list[str]]] = {
        "particle": {},
        "cursive": {},
        "etymology": {},
    }
    counts: Counter[str] = Counter()

    for orig, kanas, cat, note in CURATED_KANA:
        if orig in seen:
            raise SystemExit(f"重复原字: {orig}")
        if orig not in common:
            raise SystemExit(f"原字不在 GB2312 一二级字表: {orig}")
        for k in kanas:
            if len(k) != 1 or not display.displayable(k):
                raise SystemExit(f"假名不可显示或非法: {orig} -> {k!r}")
        seen.add(orig)
        rows.append("\t".join((orig, " ".join(kanas), cat, note)))
        by_cat[cat][orig] = list(kanas)
        counts[cat] += 1

    header = [
        "# kana_dictionary.tsv —— 和风假名风格词库（GPL-3.0-or-later）",
        "# 独立风格层，与单字主词库 own_dictionary.tsv 互不冲突；含日语助词语义、草书借形与万叶假名正统字源",
        "# columns: 原字<TAB>假名候选（空格分隔）<TAB>分类(particle/cursive/etymology)<TAB>说明与出处",
    ]
    (ROOT / "kana_dictionary.tsv").write_text(
        "\n".join(header + rows) + "\n", encoding="utf-8", newline="\n"
    )

    out_dir = ROOT / "export"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "kana_dictionary.json").write_text(
        json.dumps(by_cat, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    print(
        f"kana_dictionary.tsv: total={len(rows)}  "
        f"particle={counts['particle']}  cursive={counts['cursive']}  etymology={counts['etymology']}"
    )


if __name__ == "__main__":
    main()
