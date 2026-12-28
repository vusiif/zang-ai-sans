# SPDX-License-Identifier: GPL-3.0-or-later
"""构建可溯源的谐音梗/中式英语/数字字母谐音风格词库（pun_dictionary.tsv），独立风格层。

设计原则（风格层隔离）:
  - 独立风格层，允许与其他层（单字主词库、拆字、合字、假名、Emoji、缩写）重叠，不视作冲突。
  - 全程洁净室原创，不参考任何外部火星文字表；单字字母数字谐音由 Unihan kMandarin 与字频表程序化生成。

四类分级:
  - chinglish     （中式英语 / 字母数字混合谐音梗，如 大步流星→W星、看看你的→cancanneed、加油→+U）
  - slang         （中文口语合音 / 网络谐音词组，如 不要→表、这样子→酱紫、知道→造、什么→神马）
  - num           （经典中文数字谐音词组，如 我爱你→520、一生一世→1314、就是→94、不是→84）
  - char_phonetic （高频 GB2312 一级单字的数字/字母谐音，由 Unihan 18.0.0 kMandarin + char_freq.tsv 自动生成）

输出:
  - pun_dictionary.tsv          （词条<TAB>替换写法(空格分隔)<TAB>分类<TAB>说明与来源）
  - export/pun_dictionary.json  （{"chinglish": {...}, "slang": {...}, "num": {...}, "char_phonetic": {...}}）
"""
from __future__ import annotations

import json
import unicodedata
from collections import Counter
from pathlib import Path

from . import unihan_io

ROOT = Path(__file__).resolve().parents[1]

# 单字无调拼音基式 -> 单个数字或大写英文字母谐音映射
CHAR_PHONETIC_MAP: dict[str, str] = {
    "yi": "1",
    "er": "2",
    "san": "3",
    "si": "4",
    "wu": "5",
    "liu": "6",
    "qi": "7",
    "ba": "8",
    "jiu": "9",
    "you": "U",
    "yu": "U",
    "ai": "I",
    "wai": "Y",
    "xi": "C",
    "ou": "O",
    "bi": "B",
    "pi": "P",
    "di": "D",
    "ti": "T",
    "ji": "G",
    "ke": "K",
    "en": "N",
}

# char_phonetic 高频阈值（kHanyuPinlu 频次）；每个拼音桶至少保留最高频 1 字以保证全音节覆盖
CHAR_PHONETIC_MIN_FREQ = 50

# (词条, 替换候选元组(每项不含空格), 分类, 说明与来源)
CURATED_PHRASES: tuple[tuple[str, tuple[str, ...], str, str], ...] = (
    # 1) chinglish: 中式英语 / 字母数字混合谐音梗（32 条）
    ("大步流星", ("W星",), "chinglish", "中英谐音梗（大步≈double→W + 星）；原创整理"),
    ("看看你的", ("cancanneed",), "chinglish", "中英谐音梗（看→can、你的→need）；原创整理"),
    ("加油", ("+U",), "chinglish", "符号字母谐音（加→+、油→U）；原创整理"),
    ("谢谢", ("3Q", "THX"), "chinglish", "英语谐音与缩写（thank you→3Q/THX）；原创整理"),
    ("谢谢你", ("栓Q",), "chinglish", "英语谐音梗（thank you→栓Q）；原创整理"),
    ("你行你上", ("UcanUup",), "chinglish", "经典中式英语（you can you up）；原创整理"),
    ("好久不见", ("long-time-no-C",), "chinglish", "经典中式英语（long time no see→C）；原创整理"),
    ("好好学习", ("goodgoodstudy",), "chinglish", "经典中式英语直译；原创整理"),
    ("天天向上", ("daydayup",), "chinglish", "经典中式英语直译；原创整理"),
    ("不作不死", ("noZuoNoDie",), "chinglish", "经典中式英语混拼；原创整理"),
    ("真的吗", ("尊嘟假嘟",), "chinglish", "网络谐音萌化句式；原创整理"),
    ("再见", ("bye", "88"), "chinglish", "英语借词与数字谐音（bye/88）；原创整理"),
    ("好吧", ("OK",), "chinglish", "英语高频应答借词；原创整理"),
    ("好的", ("OK", "K1"), "chinglish", "英语借词与字母数字谐音；原创整理"),
    ("宝贝", ("BB",), "chinglish", "英语谐音缩写（baby→BB）；原创整理"),
    ("厉害", ("NB", "666"), "chinglish", "拼音字母缩写与数字谐音；原创整理"),
    ("为什么", ("Y",), "chinglish", "英语单字母谐音（why→Y）；原创整理"),
    ("不知道", ("IDK", "8知道"), "chinglish", "英语缩写（I don't know）与数字谐音（不→8）；原创整理"),
    ("等等", ("w8",), "chinglish", "英语字母数字谐音（wait→w8）；原创整理"),
    ("给你", ("4U",), "chinglish", "英语数字字母谐音（for you→4U）；原创整理"),
    ("想你", ("missU",), "chinglish", "英语字母谐音（miss you→missU）；原创整理"),
    ("爱你", ("loveU",), "chinglish", "英语字母谐音（love you→loveU）；原创整理"),
    ("早安", ("GM",), "chinglish", "英语首字母缩写（good morning）；原创整理"),
    ("晚安", ("GN",), "chinglish", "英语首字母缩写（good night）；原创整理"),
    ("对不起", ("sry", "sorry"), "chinglish", "英语致歉缩写与借词；原创整理"),
    ("没问题", ("NP",), "chinglish", "英语首字母缩写（no problem）；原创整理"),
    ("笑死", ("LOL",), "chinglish", "英语首字母缩写（laugh out loud）；原创整理"),
    ("今天", ("2day",), "chinglish", "英语数字谐音（today→2day）；原创整理"),
    ("明天", ("2moro",), "chinglish", "英语数字谐音（tomorrow→2moro）；原创整理"),
    ("今晚", ("2nite",), "chinglish", "英语数字谐音（tonight→2nite）；原创整理"),
    ("永远", ("4ever",), "chinglish", "英语数字谐音（forever→4ever）；原创整理"),
    ("顺便", ("BTW",), "chinglish", "英语首字母缩写（by the way）；原创整理"),

    # 2) slang: 中文口语合音 / 谐音词组（49 条）
    ("不要", ("表",), "slang", "汉语口语快读合音（bù+yào→biǎo）；原创整理"),
    ("这样子", ("酱紫",), "slang", "汉语口语连读谐音（这样子→酱紫）；原创整理"),
    ("这样", ("酱",), "slang", "汉语口语连读合音（zhè+yàng→jiàng）；原创整理"),
    ("知道", ("造",), "slang", "汉语口语快读合音（zhī+dào→zào）；原创整理"),
    ("什么", ("神马",), "slang", "汉语常见近音谐音（什么→神马）；原创整理"),
    ("什么鬼", ("神马鬼",), "slang", "汉语近音谐音词组（什么鬼→神马鬼）；原创整理"),
    ("怎么", ("肿么",), "slang", "汉语近音谐音（怎么→肿么）；原创整理"),
    ("怎么了", ("肿么了",), "slang", "汉语近音谐音（怎么了→肿么了）；原创整理"),
    ("怎么样", ("肿么样",), "slang", "汉语近音谐音（怎么样→肿么样）；原创整理"),
    ("怎么办", ("肿么办",), "slang", "汉语近音谐音（怎么办→肿么办）；原创整理"),
    ("没有", ("木有",), "slang", "方言口语谐音（没有→木有）；原创整理"),
    ("非常", ("灰常",), "slang", "声母 f/h 谐音（非常→灰常）；原创整理"),
    ("可以", ("阔以",), "slang", "口语圆唇谐音（可以→阔以）；原创整理"),
    ("可爱", ("阔爱",), "slang", "口语圆唇谐音（可爱→阔爱）；原创整理"),
    ("喜欢", ("喜翻", "稀饭"), "slang", "口语近音谐音（喜欢→喜翻/稀饭）；原创整理"),
    ("朋友", ("盆友",), "slang", "前后鼻音谐音（朋友→盆友）；原创整理"),
    ("同学", ("童鞋",), "slang", "近音谐音（同学→童鞋）；原创整理"),
    ("兄弟", ("兄dei",), "slang", "口语混拼谐音（兄弟→兄dei）；原创整理"),
    ("然后", ("蓝后",), "slang", "声母 r/l 谐音（然后→蓝后）；原创整理"),
    ("但是", ("蛋是",), "slang", "同音谐音（但是→蛋是）；原创整理"),
    ("如果", ("乳果",), "slang", "近音谐音（如果→乳果）；原创整理"),
    ("其实", ("企实",), "slang", "同音谐音（其实→企实）；原创整理"),
    ("为啥", ("为毛",), "slang", "口语俚语替换（为啥→为毛）；原创整理"),
    ("大家", ("大噶",), "slang", "粤普/方言谐音（大家→大噶）；原创整理"),
    ("老师", ("老湿",), "slang", "同音谐音（老师→老湿）；原创整理"),
    ("讨厌", ("讨厌啦",), "slang", "口语语气萌化（讨厌→讨厌啦）；原创整理"),
    ("帅哥", ("衰哥",), "slang", "同音调侃谐音（帅哥→衰哥）；原创整理"),
    ("美女", ("霉女",), "slang", "同音调侃谐音（美女→霉女）；原创整理"),
    ("孩子", ("孩纸",), "slang", "平翘舌谐音（孩子→孩纸）；原创整理"),
    ("妹子", ("妹纸",), "slang", "平翘舌谐音（妹子→妹纸）；原创整理"),
    ("汉子", ("汉纸",), "slang", "平翘舌谐音（汉子→汉纸）；原创整理"),
    ("悲剧", ("杯具",), "slang", "同音谐音（悲剧→杯具）；原创整理"),
    ("喜剧", ("洗具",), "slang", "同音谐音（喜剧→洗具）；原创整理"),
    ("那么", ("辣么",), "slang", "声母 n/l 谐音（那么→辣么）；原创整理"),
    ("这么", ("介么",), "slang", "方言口语谐音（这么→介么）；原创整理"),
    ("真的", ("尊嘟",), "slang", "网络谐音萌化（真的→尊嘟）；原创整理"),
    ("假的", ("假嘟",), "slang", "网络谐音萌化（假的→假嘟）；原创整理"),
    ("是不是", ("系不系",), "slang", "方言口语谐音（是不是→系不系）；原创整理"),
    ("开心", ("开森",), "slang", "口语谐音（开心→开森）；原创整理"),
    ("难受", ("蓝瘦",), "slang", "方言谐音梗（难受→蓝瘦）；原创整理"),
    ("想哭", ("香菇",), "slang", "方言谐音梗（想哭→香菇）；原创整理"),
    ("睡觉", ("碎觉",), "slang", "平翘舌谐音（睡觉→碎觉）；原创整理"),
    ("出来", ("粗来",), "slang", "平翘舌谐音（出来→粗来）；原创整理"),
    ("出去", ("粗去",), "slang", "平翘舌谐音（出去→粗去）；原创整理"),
    ("不错", ("不戳",), "slang", "平翘舌谐音（不错→不戳）；原创整理"),
    ("确实", ("雀食",), "slang", "同音谐音（确实→雀食）；原创整理"),
    ("觉得", ("脚得",), "slang", "方言口语谐音（觉得→脚得）；原创整理"),
    ("自己", ("寄几",), "slang", "儿语/口语谐音（自己→寄几）；原创整理"),
    ("吃饭", ("干饭",), "slang", "网络口语俚语（吃饭→干饭）；原创整理"),

    # 3) num: 经典中文数字谐音词组（34 条）
    ("我爱你", ("520",), "num", "经典数字谐音（我爱你→520）；原创整理"),
    ("一生一世", ("1314",), "num", "经典数字谐音（一生一世→1314）；原创整理"),
    ("我想你", ("530",), "num", "经典数字谐音（我想你→530）；原创整理"),
    ("喜欢你", ("750",), "num", "经典数字谐音（喜欢你→750）；原创整理"),
    ("气死我了", ("7456",), "num", "经典数字谐音（气死我了→7456）；原创整理"),
    ("就是", ("94",), "num", "数字谐音（就→9、是→4）；原创整理"),
    ("不是", ("84",), "num", "数字谐音（不→8、是→4）；原创整理"),
    ("一起", ("17",), "num", "数字谐音（一→1、起→7）；原创整理"),
    ("拜拜", ("88", "886"), "num", "数字谐音（拜拜/拜拜喽→88/886）；原创整理"),
    ("抱抱", ("88",), "num", "数字谐音（抱抱→88）；原创整理"),
    ("久久", ("99",), "num", "数字谐音（长长久久→99）；原创整理"),
    ("哈哈", ("233",), "num", "经典数字大笑代码（233）；原创整理"),
    ("哈哈哈", ("2333",), "num", "经典数字大笑代码（2333）；原创整理"),
    ("呜呜", ("555",), "num", "数字拟声（呜呜哭泣→555）；原创整理"),
    ("六六六", ("666",), "num", "数字谐音（溜溜溜→666）；原创整理"),
    ("发财", ("888",), "num", "数字谐音（发发发→888）；原创整理"),
    ("救命", ("9命",), "num", "数字混拼谐音（救→9）；原创整理"),
    ("生气", ("生7",), "num", "数字混拼谐音（气→7）；原创整理"),
    ("不用", ("8用",), "num", "数字混拼谐音（不→8）；原创整理"),
    ("不好", ("8好",), "num", "数字混拼谐音（不→8）；原创整理"),
    ("不行", ("8行",), "num", "数字混拼谐音（不→8）；原创整理"),
    ("不会", ("8会",), "num", "数字混拼谐音（不→8）；原创整理"),
    ("不能", ("8能",), "num", "数字混拼谐音（不→8）；原创整理"),
    ("不见不散", ("8见8散",), "num", "数字混拼谐音（不→8）；原创整理"),
    ("一直", ("1直",), "num", "数字混拼谐音（一→1）；原创整理"),
    ("一点", ("1点",), "num", "数字混拼谐音（一→1）；原创整理"),
    ("一定", ("1定",), "num", "数字混拼谐音（一→1）；原创整理"),
    ("一样", ("1样",), "num", "数字混拼谐音（一→1）；原创整理"),
    ("一下", ("1下",), "num", "数字混拼谐音（一→1）；原创整理"),
    ("一辈子", ("1辈子",), "num", "数字混拼谐音（一→1）；原创整理"),
    ("一心一意", ("1心1意",), "num", "数字混拼谐音（一→1）；原创整理"),
    ("千万", ("千W",), "num", "字母数字谐音（万→W）；原创整理"),
    ("无语", ("5语",), "num", "数字混拼谐音（无→5）；原创整理"),
    ("无聊", ("5聊",), "num", "数字混拼谐音（无→5）；原创整理"),
)


def _strip_tone(pinyin: str) -> str:
    """将带声调的拼音转为小写无调基式。"""
    decomposed = unicodedata.normalize("NFD", pinyin.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _unihan_version() -> str:
    prov_path = ROOT / "data" / "provenance.json"
    if prov_path.exists():
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
        for rec in prov.get("sources", ()):
            if rec.get("id") == "unihan":
                ver = str(rec.get("version", "")).split("（", 1)[0].strip()
                if ver:
                    return ver
    return "18.0.0"


def _load_freq() -> dict[str, int]:
    freq: dict[str, int] = {}
    for ln in (ROOT / "char_freq.tsv").read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        ch, cnt = ln.split("\t")
        freq[ch] = int(cnt)
    return freq


def _build_char_phonetic() -> list[tuple[str, tuple[str, ...], str, str]]:
    """从 Unihan kMandarin + char_freq.tsv 程序化生成高频单字数字/字母谐音映射。"""
    l1 = {
        ln.strip()
        for ln in (ROOT / "chars_level1.txt").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    freq = _load_freq()
    readings = unihan_io.load_readings()
    ver = _unihan_version()

    by_py: dict[str, list[tuple[int, str, str, str]]] = {}
    for ch in l1:
        rec = readings.get(ch)
        if not rec:
            continue
        mandarin: list[str] = rec.get("mandarin", [])  # type: ignore[assignment]
        if not mandarin:
            continue
        py0 = mandarin[0]
        base = _strip_tone(py0)
        target = CHAR_PHONETIC_MAP.get(base)
        if target is None:
            continue
        by_py.setdefault(base, []).append((freq.get(ch, 0), ch, py0, target))

    selected: list[tuple[int, str, str, str]] = []
    for base, items in by_py.items():
        items.sort(key=lambda x: (-x[0], ord(x[1])))
        above = [x for x in items if x[0] >= CHAR_PHONETIC_MIN_FREQ]
        if above:
            selected.extend(above)
        elif items:
            # 频次表未覆盖的拼音桶（如 en→恩）至少保留首字，保证全部音节规则可落地
            selected.append(items[0])

    selected.sort(key=lambda x: (-x[0], ord(x[1])))
    return [
        (
            ch,
            (target,),
            "char_phonetic",
            f"Unihan {ver} kMandarin ({py0}→{target})",
        )
        for _cnt, ch, py0, target in selected
    ]


def main() -> None:
    seen: set[str] = set()
    rows: list[str] = []
    by_cat: dict[str, dict[str, list[str]]] = {
        "chinglish": {},
        "slang": {},
        "num": {},
        "char_phonetic": {},
    }
    counts: Counter[str] = Counter()

    all_entries = list(CURATED_PHRASES) + _build_char_phonetic()
    for term, targets, cat, note in all_entries:
        if term in seen:
            raise SystemExit(f"重复词条: {term}")
        if cat not in by_cat:
            raise SystemExit(f"未知分类: {cat}")
        if not targets:
            raise SystemExit(f"替换候选为空: {term}")
        for t in targets:
            if not t or " " in t or "\t" in t:
                raise SystemExit(f"候选非法（含空白或为空）: {term} -> {t!r}")
            if t == term:
                raise SystemExit(f"候选与原词条相同: {term}")
        if len(set(targets)) != len(targets):
            raise SystemExit(f"行内候选重复: {term} -> {targets}")
        seen.add(term)
        rows.append("\t".join((term, " ".join(targets), cat, note)))
        by_cat[cat][term] = list(targets)
        counts[cat] += 1

    header = [
        "# pun_dictionary.tsv —— 谐音梗/中式英语/数字字母谐音风格词库（GPL-3.0-or-later）",
        "# 独立风格层，与其他词库层互不冲突；含 chinglish/slang/num 词组与 Unihan kMandarin 单字谐音",
        "# columns: 词条<TAB>替换写法(空格分隔)<TAB>分类(chinglish/slang/num/char_phonetic)<TAB>说明与来源",
    ]
    (ROOT / "pun_dictionary.tsv").write_text(
        "\n".join(header + rows) + "\n", encoding="utf-8", newline="\n"
    )

    out_dir = ROOT / "export"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "pun_dictionary.json").write_text(
        json.dumps(by_cat, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    print(
        f"pun_dictionary.tsv: total={len(rows)}  "
        f"chinglish={counts['chinglish']}  slang={counts['slang']}  "
        f"num={counts['num']}  char_phonetic={counts['char_phonetic']}"
    )


if __name__ == "__main__":
    main()
