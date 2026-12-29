# SPDX-License-Identifier: GPL-3.0-or-later
"""Extended single-char dictionary for modern high-frequency non-Level-1 chars.

Usage: python -m pipeline.build_ext_dict

Every writing is computed from official local sources only (Unihan,
confusables.txt, chise IDS, local font rendering IoU). No external
Martian-text dictionary is referenced.

Outputs: own_dictionary_ext.tsv, own_dictionary_ext_sources.tsv,
         export/dictionary_ext.json
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from . import (dim_homophone, dim_ids, dim_variants, dim_visual, display,
               rarity, render)
from .assign import load_freq
from .build_candidates import _font_cmap, _provenance
from .ids_io import IdsIndex
from .unihan_io import load_readings, load_variants

ROOT = Path(__file__).resolve().parents[1]
LEVEL1 = rarity.LEVEL1

VISUAL_FLOOR = 0.48
VISUAL_HERO = 0.58
STRUCT_FLOOR = 0.84
TOTAL = 3
QUOTA = {"shapeA": 2, "structure": 2, "sound": 2, "shapeB": 1}
PRIORITY = ("shapeA", "structure", "sound", "shapeB")
HARD_REUSE = 3

# Curated modern everyday / chat / internet / literary simplified chars.
# Filtered at runtime: not Level-1, displayable, not traditional-only.
CURATED = (
    "嗯咱俺啥咋呗咯哒咧喵萌囧怼炫嗨哇喔咦嘿嘻呐呦喽嘛嘟嗷呜噗哼呃靓飙虐撩氪嗑舔蹭侃唠叨嘀咕喃嗦"
    "抠掐揪拽抡砸扔甩扛拎揣攥捂捅拧掰愣懵憨俏飒酷糗尬憋惆怅彷徨沧璀璨朦胧斑斓潋滟旖旎婀娜娉婷妩媚"
    "宠溺娇嗔慵懒惬潇洒逍遥凛冽澄澈氤氲袅阑珊婉约凄哀怨纠踌躇忐忑徘徊唏嘘慨喟哽咽啜泣咆哮嘶吼叽喳"
    "嗒哗啦叮咚啪砰轰咔嚓吱嘎啾咪汪咩哞呱嗡嘤哧啧呸呀哎哟呵哈嚯呔滴嘞呢哦噢喂唔恁侬仨俩甭嫑孬歪呆傻"
    "蠢嫩甜咸辣酸苦涩脆糯酥烫冰凉暖煦晒烤炖焖卤涮腌拌炒炸煎蒸煮煲熬啃嚼咽吞抿吮啖饕餮馋饿饱撑腻醉醺"
    "醒困盹瞌睡梦魇"
    "喵汪萌宅腐肝刷撸蹦嗖哗噔嘭嘣咣嗝噎哆嗦哇嘘喘唬哄诓忽悠甩锅糊弄耍赖賴摸鱼躺卷肝秒懂凉"
    "糙矮胖瘦帅丑屌屁尿屎蛋蛆骚浪撕扯拖拉拽踹踢蹲趴躲藏溜蹿窜逛晃悠荡漾飘浮沉淀"
    "囚笼牢锁链铐鞭棍棒锤斧钉钩锚锥锯凿铲锄镰刃戟矛盾弓弩箭镖"
    "霸宠暧昧纠缠羁绊邂逅眷恋倾慕憧憬痴迷沉醉癫狂疯魔颓废丧佛系鸡娃摆烂破防绝杀上头真香"
    "腻歪嫌弃嫉妒羡慕鄙夷蔑视唾弃憎恨厌恶嗔怪埋怨抱怨嘲讽挖苦调侃戏谑揶揄捉弄逗乐"
    "邪魅狷狂妖孽祸殃咒诅魂魄魑魅魍魉鬼怪妖魔仙侠剑诀符篆阵"
    "璃琉珀琥瑰琼瑶珑玲珊瑚玺珏瑛琪琳琦瑜璇璞"
    "曦曜昕昱煜烨熠焱燚燊瀚澜漪沁汐湄泫涟渺淼潺涓泠"
    "芊芷蓁蕊薇蔷葳蕙兰荷菁茜莓萱蔓薰"
    "翎翩翔翱鹤鸾凰鹰鸢鹏鸳鸯鹊雀鸦鸥鹭"
    "诶欸哔嘎咳嗽嘘噼啪嘁吁呼唉嗟叹噫兮矣焉乎哉耶罢"
    "喇叭嗓嘴唇舌牙喉肛屁臀胸胯腿脖颈肘腕踝腋脐膀胱肺肝脾胆肠胃"
    "彪悍壮硕魁梧矫健敏捷迅猛凶狠毒辣阴险狡猾奸诈憨厚淳朴"
    "囡娃妞崽崽伢佬丫鬟婆媳姥爷妈姨舅叔伯姑"
    "搞整弄搁撂掏捞捡拾掖扒拨撮撵揍揉搓挠捏掀掂掐"
    "蔫蔫儿咂吧嗖溜哧溜咕噜咕咚噗嗤嗖"
)


MORE = (
    "嚎嘲嘱嘹嚷噩噪噜嘈嘘嘚嘶嗅嗜嗲嗓嗔嗤嗬嗫嗳嘁嘣嘬噌噔噶嚏嚓嚼啼啸喘喧喳喉喻喷嗟啬啰啵唾唆唠唧唬唰哆哉哗哝哺哽唁"
    "掷掂掇揩揍揶揄揽搀搂搡搪搽摁摞撂撅撇撬撺擂擞攘攒"
    "拗拴拈拷拼挎捎捋捺捶掣掖掸揉揣揪搐搔搅搓搭携摒摧摹撰撵撼撑擅擎"
    "忖忡忱怂怯怵恍恬恸悄悍悯悻惘惦惮惺愕愠慑慷憔憧憬憾懈懊懦"
    "憋蔑赧羞臊窘窥窃窒窟窿竭竣"
    "婊娴娩婪嫉嫩嫖嫣嬉嬴媲媾嫡嫦"
    "溅溃溜溢溯滞滓漾漱漩澎潦潭潸澜瀑灌灿焕煞熏熠燥爆"
    "狞狰猥猾獗猬猩獠猖狈"
    "瘪瘫瘾癖癣瘤痹痘痒痰痊瘦"
    "睫睁瞟瞥瞪瞩瞰瞳瞄眸眩眯睬睐"
    "蹭蹬蹦蹲蹂蹶蹄蹋踊踌踱踏踝踮蹑蹼"
    "蛊蛮蛙蜓蜕蜗蜘蜜蝉蝇蝠蝶蝴蝎蝙蟹蟀蠕蚀蚣蚌蚪蚓蚯蚜"
    "裸褪褥褶襟裤裙袜袄衩衬袒"
    "颤颓颊颚颠颖颧"
    "饺饼馍馒馅馋馈馏馁饥饪饰"
    "骂骄骇骤骗骚驮驯驭驰驳"
    "鲨鲸鲤鳄鳅鳞鳍鲫鲈鳖鲢"
    "霉霎霓霏霞霹靡靶鞍鞭鞠鞘鞋"
    "魁魄魔魂"
    "徽徜徘徊彷彻"
    "沐泞泌洽浒淌淤渲湃湛溺滔漓漉潘澡"
    "瓢瓮瓣甭甄畸畴疆疤疙瘩疟疮痕痴"
    "矗矫碉碘碰磅磕磺礁"
    "绽绚绮缀缕缚缠缤缭缰缨缅缉"
    "翅翩耸耽聋聆聒聘肆肘肴胀胧胰脯腔腥腮腻腾膏膛膨臀"
    "艳芜芥芽苔苞茉茧荆荔荟莽莠菇菠萎萤萦葱蒜蓬蔽蕴薄藐藕"
    "虏虐虔蛰蜡蝗螃蟆"
    "诀诧诫诱诡诬诲谄谆谍谚谤谬谭谴谱"
    "贬贪赎赘赡赫赭"
    "跺踪踢蹿躁躬躯"
    "轧辐辗辙辫辜辟迁迸逞逛逊逗逮遁遐遛邃邋"
    "酗酣酪酷酿醇醋醒"
    "钝钮钳钻铸锈锋锚锣锤锥锹镀镇镰镶"
    "闺闽阱阐阔阙隧隶雳雹霄霆"
    "颂颅颁颈颇"
    "骸骼髓髦魏鬃鬓鬼"
    "嬉嘻嘿嘛嘟嘎嘘嚯"
)
MORE2 = (
    "嗑嗦嘀嘟噗噢嚯哼哧哎唉呸呢呜咙咽咬咳咯咨哮哟哩哪唷唔啄啡啃啤啦啧喃喂喔喙喝喜喽嗡嗣嗦嗨"
    "僵僻傀儡佞俘俏侈侥侮俭倔倘偎偕偿傲傍"
    "刨剔剐剿劈勋勃匆匈卑卦厄厌叙叨叮叱吆吩吭吮吝吻吼吁"
    "拮拽抨抒抹拭拢拧拄扼扳扒扯扑"
)
CURATED = CURATED + MORE + MORE2

# curated string may contain repeats / chars to be filtered; fine.
EXTRA_REVIEW_DROP = set("賴")


def _load_chars(name: str) -> list[str]:
    return [ln for ln in (ROOT / name).read_text(encoding="utf-8").splitlines()
            if ln]


def _freq_l2() -> list[str]:
    freq = load_freq()
    return [c for c in _load_chars("chars_level2.txt") if c in freq]


def _tghz2013() -> set[str]:
    """Modern general-use set (8105 chars) from Unihan kTGHZ2013."""
    out: set[str] = set()
    path = ROOT / "data" / "raw" / "Unihan" / "Unihan_Readings.txt"
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.split("\t")
            if len(parts) > 2 and parts[1] == "kTGHZ2013":
                out.add(chr(int(parts[0][2:], 16)))
    return out


# Internet/slang chars outside the 8105 list that are still wanted.
TGHZ_EXCEPTIONS = set("囧")


def build_targets(variants: dict) -> list[str]:
    tghz = _tghz2013() | TGHZ_EXCEPTIONS
    trad_only: set[str] = set()
    for s, rec in variants.items():
        for t in rec.get("traditional", []):
            if t != s:
                trad_only.add(t)
    seen: set[str] = set()
    out: list[str] = []
    for ch in _freq_l2() + list(CURATED):
        if ch in seen or ch in EXTRA_REVIEW_DROP:
            continue
        seen.add(ch)
        if len(ch) != 1 or ch in LEVEL1 or ch in trad_only or ch not in tghz:
            continue
        if not display.displayable(ch):
            continue
        if rarity.check_writing("\0", ch) is None:
            continue
        out.append(ch)
    return out


Pair = tuple[float, str, str, str, str, str]  # score, orig, w, dim, sub, src


def tier_of(p: Pair) -> str | None:
    score, _o, _w, dim, sub, _s = p
    if dim == "visual":
        if score < VISUAL_FLOOR:
            return None
        return "shapeA" if score >= VISUAL_HERO else "shapeB"
    if dim == "variants":
        return "shapeA"
    if dim == "ids":
        return "structure" if score >= STRUCT_FLOOR else None
    if dim == "homophone":
        return "sound" if sub == "同音" else None
    return None


def gather(orig: str, ctx, target_set: set[str]) -> list[Pair]:
    gens = (("variants", dim_variants.generate),
            ("ids", dim_ids.generate),
            ("visual", dim_visual.generate),
            ("homophone", dim_homophone.generate))
    out: list[Pair] = []
    for dim, gen in gens:
        for w, sub, score, src in gen(orig, ctx):
            if len(w) != 1 or w == orig or w in LEVEL1 or w in target_set:
                continue
            if rarity.check_writing(orig, w) is None:
                continue
            if not display.displayable(w):
                continue
            out.append((score, orig, w, dim, sub, src))
    return out


def select(cand: list[Pair], used: Counter, got: list[Pair],
           max_reuse: int) -> None:
    best: dict[str, tuple[str, Pair]] = {}
    for p in cand:
        t = tier_of(p)
        if t is None:
            continue
        prev = best.get(p[2])
        if (prev is None or PRIORITY.index(t) < PRIORITY.index(prev[0])
                or (t == prev[0] and p[0] > prev[1][0])):
            best[p[2]] = (t, p)
    pools: dict[str, list[Pair]] = {t: [] for t in PRIORITY}
    for t, p in best.values():
        pools[t].append(p)
    for t in PRIORITY:
        pools[t].sort(key=lambda p: (-p[0], rarity.rarity_rank(p[2]) or 0,
                                     ord(p[2])))
    have = {p[2] for p in got}
    filled: Counter[str] = Counter(tier_of(p) for p in got)
    for t in PRIORITY:
        left = QUOTA[t] - filled[t]
        for p in pools[t]:
            if left <= 0 or len(got) >= TOTAL:
                break
            if p[2] in have or used[p[2]] >= max_reuse:
                continue
            got.append(p)
            used[p[2]] += 1
            have.add(p[2])
            filled[t] += 1
            left -= 1


DIM_TYPE = {"variants": "异体", "homophone": "谐音", "visual": "形近"}
VAR_SRC = {"traditional": "异体", "z": "异体", "semantic": "异体",
           "confusable": "异体"}


def main() -> None:
    prov = _provenance()
    m = re.search(r"\d+\.\d+\.\d+", prov["unihan"]["version"])
    readings = load_readings()
    ctx = SimpleNamespace(
        top=40,
        unihan_ver=m.group(0) if m else "?",
        ids_ref=prov["ids"]["version"].split()[-1][:8],
        variants=load_variants(),
        confusable=dim_variants.load_confusables(),
        readings=readings,
        homophone_index=dim_homophone.build_index(readings),
        ids=IdsIndex.load(),
    )
    pool = dim_visual.build_pool(_font_cmap(render.find_font()))
    ctx.visual = render.VisualEngine(pool)

    targets = build_targets(ctx.variants)
    target_set = set(targets)
    print(f"targets: {len(targets)}")
    freq = load_freq()
    order = sorted(targets, key=lambda o: (-freq.get(o, 0), ord(o)))

    # 同步主词库复用计数与前 500 高频字首写法独占守卫（保证重建后 100% 通过 validate_ext_dict.py）
    main_used: Counter[str] = Counter()
    main_first_reserved: set[str] = set()
    main_path = ROOT / "own_dictionary.tsv"
    if main_path.exists():
        main_entries: dict[str, list[str]] = {}
        for ln in main_path.read_text(encoding="utf-8").splitlines():
            if ln and not ln.startswith("#"):
                f = ln.split("\t")
                if len(f) == 2:
                    ws_m = [mw for mw in f[1].split(" ") if mw]
                    main_entries[f[0]] = ws_m
                    for mw in ws_m:
                        main_used[mw] += 1
        for top_o in rarity.load_top_freq_origs(500, set(main_entries)):
            if main_entries.get(top_o):
                main_first_reserved.add(main_entries[top_o][0])

    by_orig = {
        o: [p for p in gather(o, ctx, target_set) if p[2] not in main_first_reserved]
        for o in order
    }
    assigned: dict[str, list[Pair]] = {}
    used: Counter[str] = Counter(main_used)
    for orig in order:
        cand = by_orig[orig]
        got: list[Pair] = []
        for cap in (1, 2, HARD_REUSE):
            if len(got) < TOTAL:
                select(cand, used, got, cap)
        # prefer reuse <= 2; HARD_REUSE only as last-resort fallback
        if got:
            # 稳定重排：GB2312 区外写法一律排在二级字之前
            got.sort(key=lambda p: 1 if p[2] in rarity.LEVEL2 else 0)
            assigned[orig] = got

    dict_lines = ["# own_dictionary_ext.tsv -- modern high-frequency non-Level-1"
                  " extended dictionary",
                  "# SPDX-License-Identifier: GPL-3.0-or-later",
                  "# columns: 原字<TAB>写法1 写法2 ..."]
    src_lines = ["# own_dictionary_ext_sources.tsv -- per-writing provenance",
                 "# SPDX-License-Identifier: GPL-3.0-or-later",
                 "# columns: 原字<TAB>写法<TAB>来源类型<TAB>数据来源及版本"]
    js: dict[str, list[str]] = {}
    for orig in targets:
        got = assigned.get(orig)
        if not got:
            continue
        dict_lines.append(orig + "\t" + " ".join(p[2] for p in got))
        js[orig] = [p[2] for p in got]
        for _s, _o, w, dim, sub, src in got:
            st = sub if dim == "ids" else DIM_TYPE[dim]
            src_lines.append("\t".join((orig, w, st, src)))

    (ROOT / "own_dictionary_ext.tsv").write_text(
        "\n".join(dict_lines) + "\n", encoding="utf-8", newline="\n")
    (ROOT / "own_dictionary_ext_sources.tsv").write_text(
        "\n".join(src_lines) + "\n", encoding="utf-8", newline="\n")
    (ROOT / "export").mkdir(exist_ok=True)
    (ROOT / "export" / "dictionary_ext.json").write_text(
        json.dumps(js, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8", newline="\n")

    skipped = [o for o in targets if o not in assigned]
    print(f"covered {len(assigned)}/{len(targets)}; skipped {len(skipped)}: "
          + "".join(skipped))
    print("reuse hist:", dict(Counter(used.values())))


if __name__ == "__main__":
    main()
