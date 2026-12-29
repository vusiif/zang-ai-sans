"""构建可溯源的象形 Emoji 火星文字库，完全基于 Unicode CLDR 官方中文标注（Unicode License v3）。

独立交付，绝不混入单字一对一主词库 own_dictionary.tsv（遵守 mars.md 红线）。

数据来源:
  - data/raw/cldr_annotations_zh.xml（由 scripts/download_data.py 从 unicode-org/cldr 下载并记录 SHA-256）

分级规则:
  - phrase（词组象形，2–4 字纯中文词，最长匹配优先）:
      源自 CLDR 官方 TTS 标准名或低歧义核心关键词，例如：
      星星 -> ⭐⭐ ⭐ 🌟、月亮 -> 🌙、太阳 -> ☀️、樱花 -> 🌸、雪花 -> ❄️、
      下雨 -> 🌧️、闪电 -> ⚡、彩虹 -> 🌈、爱心 -> ❤️、音乐 -> 🎵、微笑 -> 😊。
      对于 2 字叠词（如 星星、花花、猫猫），首选提供双倍象形（⭐⭐）以呼应叠字韵味。
  - char（单字象形，1 字纯中文）:
      仅收录 CLDR 官方标注直接命中的高具象度实体/情感单字（不替换虚词），
      例如：星 -> ⭐、月 -> 🌙、花 -> 🌸、火 -> 🔥、水 -> 💧、心 -> ❤️、爱 -> ❤️、
      雪 -> ❄️、雨 -> 🌧️、云 -> ☁️、猫 -> 🐱、狗 -> 🐶、鱼 -> 🐟、树 -> 🌳。

全部 Emoji 均校验 Windows Segoe UI Emoji (seguiemj.ttf) cmap 支持，并自动补齐 U+FE0F 彩色呈现符。

输出:
  - emoji_dictionary.tsv          （词条<TAB>Emoji1 Emoji2…<TAB>级别<TAB>数据来源）
  - export/emoji_dictionary.json  （{"phrase": {...}, "char": {...}}）
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLDR_XML = ROOT / "data" / "raw" / "cldr_annotations_zh.xml"
CJK_RE = re.compile(r"^[\u4e00-\u9fff]+$")

# 需要补充 U+FE0F 以强制彩色 Emoji 呈现的文本默认 Emoji 基础码点（BMP + SMP）
TEXT_DEFAULT_EMOJI = frozenset(
    "\u23f1\u23f2"
    "\u2600\u2601\u2602\u2603\u2604\u260e\u2611\u2614\u2615\u2618\u261d"
    "\u2620\u2622\u2623\u2626\u262a\u262e\u262f\u2638\u2639\u263a\u2640\u2642"
    "\u2660\u2663\u2665\u2666\u2668\u267b\u267e\u267f\u2692\u2693\u2694\u2695"
    "\u2696\u2697\u2699\u269b\u269c\u26a0\u26b0\u26b1\u26c8\u26cf\u26d1\u26d3"
    "\u26e9\u26f0\u26f1\u26f4\u26f7\u26f8\u26f9\u2702\u2708\u2709\u270c\u270d"
    "\u270f\u2712\u2714\u2716\u271d\u2721\u2733\u2734\u2744\u2747\u2763\u2764"
    "\u27a1\u2b05\u2b06\u2b07\u3030\u303d\u3297\u3299"
    "\U0001f321\U0001f324\U0001f325\U0001f326\U0001f327\U0001f328\U0001f329"
    "\U0001f32a\U0001f32b\U0001f32c\U0001f336\U0001f37d\U0001f396\U0001f397"
    "\U0001f399\U0001f39a\U0001f39b\U0001f39e\U0001f39f\U0001f3cb\U0001f3cc"
    "\U0001f3cd\U0001f3ce\U0001f3d4\U0001f3d5\U0001f3d6\U0001f3d7\U0001f3d8"
    "\U0001f3d9\U0001f3da\U0001f3db\U0001f3dc\U0001f3dd\U0001f3de\U0001f3df"
    "\U0001f3f3\U0001f3f5\U0001f3f7\U0001f43f\U0001f441\U0001f4fd\U0001f549"
    "\U0001f54a\U0001f56f\U0001f570\U0001f573\U0001f574\U0001f575\U0001f576"
    "\U0001f577\U0001f578\U0001f579\U0001f587\U0001f58a\U0001f58b\U0001f58c"
    "\U0001f58d\U0001f590\U0001f5a5\U0001f5a8\U0001f5b1\U0001f5b2\U0001f5bc"
    "\U0001f5c2\U0001f5c3\U0001f5c4\U0001f5d1\U0001f5d2\U0001f5d3\U0001f5dc"
    "\U0001f5dd\U0001f5de\U0001f5e1\U0001f5e3\U0001f5e8\U0001f5ef\U0001f5f3"
    "\U0001f5fa\U0001f6cb\U0001f6cd\U0001f6ce\U0001f6cf\U0001f6e0\U0001f6e1"
    "\U0001f6e2\U0001f6e3\U0001f6e4\U0001f6e5\U0001f6e9\U0001f6f0\U0001f6f3"
)

# 排除不适合做趣味象形替换的泛化/抽象/类别/国旗/键帽词
STOP_PHRASES = frozenset(
    {
        "表情", "脸", "符号", "箭头", "方块", "圆圈", "按钮", "旗帜", "国旗",
        "红色", "橙色", "黄色", "绿色", "蓝色", "紫色", "棕色", "黑色", "白色",
        "男人", "女人", "人类", "人物", "动物", "植物", "食物", "饮料", "水果",
        "蔬菜", "运动", "工具", "天气", "自然", "时间", "数字", "字母", "标志",
        "警告", "禁止", "危险", "高压", "男性", "女性", "家庭", "孩子", "成人",
        "老人", "身体", "手指", "肤色", "手势", "宗教", "星座", "办公", "邮件",
        "电话", "电脑", "交通", "建筑", "地方", "旅游", "节日", "庆祝", "活动",
        "音乐符号", "方向", "左", "右", "上", "下", "东西", "物品", "东西南北",
        "中性", "开心", "高兴", "难过", "伤心", "生气", "愤怒", "害怕", "惊讶",
        "害羞", "满意", "无语", "思考", "困惑", "睡眠", "睡觉", "生病", "受伤",
        "热饮", "冷饮", "快餐", "甜点", "餐具", "衣物", "服装", "鞋子", "帽子",
        "眼镜", "包包", "货币", "银行", "医院", "学校", "酒店", "商店", "教堂",
        "白星", "黑星", "实心", "空心", "正面", "反面", "左侧", "右侧",
        # 误伤高频日常短语/敏感/不雅/无意义符号词
        "一点", "两点", "三点", "四点", "五点", "六点", "七点", "八点", "九点", "十点",
        "十一点", "十二点", "不说", "宝宝", "法轮", "竖中指", "骨灰缸", "庵点",
        "卷发", "白发", "秃顶", "红发",
    }
)

# 精选高具象度单字（仍严格要求该单字必须在 CLDR 官方标注中真实命中对应 Emoji）
CURATED_SINGLE_CHARS = (
    "星月日阳火水雪雨云风雷电花树叶草竹松枫"
    "心爱泪笑哭梦歌乐酒茶饭面糖果瓜桃梨瓜麦"
    "猫狗猪龙虎兔熊蛇马羊猴鸡牛鼠鸟鱼蝶蛙鲸龟蜂蚁虫"
    "山海河岛浪剑刀盾箭王冠钱币家房车船桥钟灯书笔"
    "眼手嘴吻耳鼻脚骨牙伞帽鞋衣裙包锁钥球鼓琴画"
)

# 经典叠词或高频词组优先指定最贴切的基础 Emoji（仍强制核验 CLDR 官方标注命中）
PRIORITY_PHRASES: dict[str, tuple[str, ...]] = {
    "星星": ("⭐", "🌟"),
    "月亮": ("🌙",),
    "太阳": ("☀️",),
    "晴天": ("☀️",),
    "火焰": ("🔥",),
    "水滴": ("💧",),
    "眼泪": ("💧", "😢"),
    "樱花": ("🌸",),
    "玫瑰": ("🌹",),
    "向日葵": ("🌻",),
    "雪花": ("❄️",),
    "下雨": ("🌧️",),
    "闪电": ("⚡",),
    "彩虹": ("🌈",),
    "爱心": ("❤️",),
    "红心": ("❤️",),
    "碎心": ("💔",),
    "心碎": ("💔",),
    "音乐": ("🎵", "🎶"),
    "音符": ("🎵",),
    "微笑": ("😊",),
    "大哭": ("😭",),
    "猫咪": ("🐱",),
    "小狗": ("🐶",),
    "熊猫": ("🐼",),
    "蝴蝶": ("🦋",),
    "皇冠": ("👑",),
    "王冠": ("👑",),
    "礼物": ("🎁",),
    "蛋糕": ("🎂",),
    "生日": ("🎂",),
    "咖啡": ("☕",),
    "奶茶": ("🧋",),
    "宝石": ("💎",),
    "钻石": ("💎",),
    "火箭": ("🚀",),
    "飞机": ("✈️",),
    "汽车": ("🚗",),
    "手机": ("📱",),
    "相机": ("📷",),
    "吉他": ("🎸",),
    "钢琴": ("🎹",),
    "魔法": ("✨",),
    "闪亮": ("✨",),
    "烟花": ("🎆",),
    "气球": ("🎈",),
    "幽灵": ("👻",),
    "外星人": ("👽",),
    "机器人": ("🤖",),
    "雪人": ("⛄",),
    "圣诞树": ("🎄",),
    "南瓜": ("🎃",),
    "西瓜": ("🍉",),
    "草莓": ("🍓",),
    "樱桃": ("🍒",),
    "葡萄": ("🍇",),
    "苹果": ("🍎",),
    "香蕉": ("🍌",),
    "柠檬": ("🍋",),
    "桃子": ("🍑",),
    "汉堡": ("🍔",),
    "披萨": ("🍕",),
    "拉面": ("🍜",),
    "寿司": ("🍣",),
    "冰淇淋": ("🍦",),
    "巧克力": ("🍫",),
    "棒棒糖": ("🍭",),
    "啤酒": ("🍺",),
    "红酒": ("🍷",),
    "太阳镜": ("🕶️",),
    "口红": ("💄",),
    "戒指": ("💍",),
    "书本": ("📖",),
    "铅笔": ("✏️",),
    "剪刀": ("✂️",),
    "钥匙": ("🔑",),
    "闹钟": ("⏰",),
    "灯泡": ("💡",),
    "地球": ("🌍",),
    "火山": ("🌋",),
    "海浪": ("🌊",),
    "四叶草": ("🍀",),
    "仙人掌": ("🌵",),
    "蘑菇": ("🍄",),
    "脚印": ("👣",),
    "翅膀": ("🪽",),
}

# 单字优先 Emoji（同样强制核验在 CLDR 中真实命中该单字）
PRIORITY_CHARS: dict[str, str] = {
    "星": "⭐",
    "月": "🌙",
    "日": "☀️",
    "阳": "☀️",
    "火": "🔥",
    "水": "💧",
    "雪": "❄️",
    "雨": "🌧️",
    "云": "☁️",
    "风": "🌬️",
    "雷": "⚡",
    "电": "⚡",
    "花": "🌸",
    "树": "🌳",
    "叶": "🍃",
    "草": "🌿",
    "竹": "🎍",
    "松": "🌲",
    "枫": "🍁",
    "心": "❤️",
    "爱": "❤️",
    "泪": "💧",
    "笑": "😊",
    "哭": "😭",
    "梦": "💭",
    "歌": "🎵",
    "酒": "🍷",
    "茶": "🍵",
    "饭": "🍚",
    "面": "🍜",
    "糖": "🍬",
    "瓜": "🍉",
    "桃": "🍑",
    "梨": "🍐",
    "猫": "🐱",
    "狗": "🐶",
    "猪": "🐷",
    "龙": "🐉",
    "虎": "🐯",
    "兔": "🐰",
    "熊": "🐻",
    "蛇": "🐍",
    "马": "🐴",
    "羊": "🐑",
    "猴": "🐵",
    "鸡": "🐔",
    "牛": "🐮",
    "鼠": "🐭",
    "鸟": "🐦",
    "鱼": "🐟",
    "蝶": "🦋",
    "蛙": "🐸",
    "鲸": "🐳",
    "龟": "🐢",
    "蜂": "🐝",
    "蚁": "🐜",
    "虫": "🐛",
    "山": "⛰️",
    "海": "🌊",
    "岛": "🏝️",
    "浪": "🌊",
    "剑": "⚔️",
    "刀": "🔪",
    "盾": "🛡️",
    "箭": "🏹",
    "王": "👑",
    "钱": "💰",
    "家": "🏠",
    "房": "🏠",
    "车": "🚗",
    "船": "⛵",
    "桥": "🌉",
    "钟": "⏰",
    "灯": "💡",
    "书": "📖",
    "笔": "✏️",
    "眼": "👀",
    "手": "✋",
    "嘴": "👄",
    "吻": "💋",
    "耳": "👂",
    "鼻": "👃",
    "脚": "🦶",
    "骨": "🦴",
    "牙": "🦷",
    "伞": "☂️",
    "帽": "👒",
    "鞋": "👟",
    "衣": "👕",
    "裙": "👗",
    "包": "👜",
    "锁": "🔒",
    "球": "⚽",
    "鼓": "🥁",
    "琴": "🎹",
    "画": "🎨",
}


def _cldr_ref() -> str:
    prov = json.loads((ROOT / "data" / "provenance.json").read_text(encoding="utf-8"))
    for rec in prov["sources"]:
        if rec["id"] == "cldr-zh":
            return rec["version"].split()[-1][:8]
    return "unknown"


def _emoji_cmap() -> set[int] | None:
    p = Path(r"C:\Windows\Fonts\seguiemj.ttf")
    if not p.exists():
        return None
    from fontTools.ttLib import TTFont

    with TTFont(str(p), lazy=True) as tf:
        return set(tf.getBestCmap() or ())


def normalize_emoji(raw: str) -> str:
    """为单码点与 ZWJ 序列中的文本默认 Emoji 补齐彩色呈现选择符 U+FE0F。"""
    base = raw.replace("\ufe0f", "")
    if "\u200d" in base:
        parts = [
            (p + "\ufe0f" if len(p) == 1 and p in TEXT_DEFAULT_EMOJI else p)
            for p in base.split("\u200d")
        ]
        return "\u200d".join(parts)
    if len(base) == 1 and base in TEXT_DEFAULT_EMOJI:
        return base + "\ufe0f"
    return base


def is_clean_emoji(raw: str, cmap: set[int] | None) -> bool:
    """过滤非图形 Emoji（ASCII、纯标点、区域指示国旗、独立发色组件、过长复合序列）。"""
    if not raw or len(raw) > 3:
        return False
    first = ord(raw[0])
    # 排除 ASCII、拉丁、方块键帽、国旗区域指示符、独立 Emoji_Component（发色/秃顶）
    if first < 0x2300 or (0x1F1E6 <= first <= 0x1F1FF) or (0x1F9B0 <= first <= 0x1F9B3):
        return False
    # 排除纯方向箭头与数学杂项几何块（除常见天气/星/心/雪等）
    if 0x25A0 <= first <= 0x25FF:
        return False
    if cmap is not None and first not in cmap:
        return False
    return True


def load_cldr() -> tuple[dict[str, str], dict[str, set[str]]]:
    """返回 (normalized_emoji -> tts_name, normalized_emoji -> all_keywords_set)。"""
    tree = ET.parse(CLDR_XML)
    root = tree.getroot()
    tts: dict[str, str] = {}
    kws: dict[str, set[str]] = defaultdict(set)
    for el in root.findall(".//annotation"):
        raw = el.attrib.get("cp", "")
        txt = (el.text or "").strip()
        if not raw or not txt:
            continue
        em = normalize_emoji(raw)
        if el.attrib.get("type") == "tts":
            tts[em] = txt
            kws[em].add(txt)
        else:
            for item in txt.split("|"):
                item = item.strip()
                if item:
                    kws[em].add(item)
    return tts, kws


def main() -> None:
    if not CLDR_XML.exists():
        raise SystemExit("缺少 data/raw/cldr_annotations_zh.xml，请先运行 scripts/download_data.py")

    cmap = _emoji_cmap()
    tts_map, kw_map = load_cldr()
    source_tag = f"Unicode CLDR zh @{_cldr_ref()}"

    # 仅保留 Windows Segoe UI Emoji 支持的干净 Emoji
    valid_emojis = [em for em in tts_map if is_clean_emoji(em.replace("\ufe0f", ""), cmap)]
    valid_set = set(valid_emojis)

    # 反向索引：中文词 -> [命中的 Emoji]
    tts_to_emojis: dict[str, list[str]] = defaultdict(list)
    kw_to_emojis: dict[str, list[str]] = defaultdict(list)
    kw_freq: Counter[str] = Counter()

    for em in valid_emojis:
        t = tts_map[em]
        if CJK_RE.match(t):
            tts_to_emojis[t].append(em)
        for k in kw_map[em]:
            if CJK_RE.match(k):
                kw_to_emojis[k].append(em)
                kw_freq[k] += 1

    # ---- 1. 词组象形（phrase: 2–4 字） ----
    phrase_entries: dict[str, list[str]] = {}

    # 1a) 优先精选词组（严格校验 CLDR 命中：词或叠字单字必须出现在该 Emoji 的 CLDR 标注里）
    for word, ems in PRIORITY_PHRASES.items():
        verified: list[str] = []
        for raw_em in ems:
            em = normalize_emoji(raw_em)
            if em not in valid_set:
                continue
            ann = kw_map.get(em, set())
            is_redup = len(word) == 2 and word[0] == word[1]
            # 确认 CLDR 标注命中原词、单字全命中（如 爱心 -> 爱+心），或叠词单字命中
            if (
                word in ann
                or any(word in a for a in ann)
                or (is_redup and word[0] in ann)
                or (len(word) == 2 and all(c in ann for c in word))
            ):
                if is_redup and not verified:
                    # 叠词如“星星”首选双倍象形 ⭐⭐，再附单颗 ⭐
                    verified.append(em + em)
                if em not in verified:
                    verified.append(em)
        if verified:
            phrase_entries[word] = verified[:3]

    # 1b) 自动收录 CLDR 官方 TTS 精确 2–3 字纯中文具象词（未在黑名单且未收录）
    for word, ems in sorted(tts_to_emojis.items()):
        if word in phrase_entries or word in STOP_PHRASES:
            continue
        if not (2 <= len(word) <= 3):
            continue
        if len(ems) > 2:
            continue
        # 跳过带“的/着/脸/人/手势/旗/键/符号/色”后缀的描述性长名
        if any(bad in word for bad in ("的", "着", "旗", "色", "键", "人", "男", "女", "手势", "脸", "头", "标志", "箭头", "按钮", "符号", "方框", "圆")):
            continue
        is_redup = len(word) == 2 and word[0] == word[1]
        out: list[str] = []
        if is_redup:
            out.append(ems[0] + ems[0])
        for em in ems:
            if em not in out:
                out.append(em)
        phrase_entries[word] = out[:3]

    # ---- 2. 单字象形（char: 1 字） ----
    char_entries: dict[str, list[str]] = {}
    for ch in dict.fromkeys(CURATED_SINGLE_CHARS):
        chosen: list[str] = []
        pref = PRIORITY_CHARS.get(ch)
        if pref:
            pref = normalize_emoji(pref)
        if pref and pref in valid_set:
            ann = kw_map.get(pref, set())
            if ch in ann or any(ch in a for a in ann):
                chosen.append(pref)
        # 补充 CLDR TTS 恰好等于该单字的 Emoji
        for em in tts_to_emojis.get(ch, ()):
            if em not in chosen:
                chosen.append(em)
        if chosen:
            char_entries[ch] = chosen[:2]

    # 2b) 对单字象形中常见可爱叠词（如 花花/猫猫/狗狗/鱼鱼/心心/糖糖），自动派生双倍象形词组
    for ch in ("星", "花", "心", "猫", "狗", "鱼", "兔", "熊", "猪", "糖", "云", "雪", "雨", "梦", "火"):
        redup = ch + ch
        if ch in char_entries and redup not in phrase_entries:
            base = char_entries[ch][0]
            phrase_entries[redup] = [base + base, base]

    # ---- 输出 TSV + JSON ----
    header = [
        "# emoji_dictionary.tsv —— 象形 Emoji 火星文字库（GPL-3.0-or-later）",
        "# 独立于单字主词库 own_dictionary.tsv；全部基于 Unicode CLDR 官方中文标注，Windows Segoe UI Emoji 可显示",
        "# columns: 词条<TAB>Emoji候选（空格分隔）<TAB>级别(phrase/char)<TAB>数据来源",
    ]
    rows: list[str] = []
    # 按长度降序（便于最长匹配）、同长按词条排序
    for word in sorted(phrase_entries, key=lambda w: (-len(w), w)):
        ems = phrase_entries[word]
        rows.append("\t".join((word, " ".join(ems), "phrase", source_tag)))
    for ch in sorted(char_entries):
        ems = char_entries[ch]
        rows.append("\t".join((ch, " ".join(ems), "char", source_tag)))

    (ROOT / "emoji_dictionary.tsv").write_text(
        "\n".join(header + rows) + "\n", encoding="utf-8", newline="\n"
    )

    out_dir = ROOT / "export"
    out_dir.mkdir(exist_ok=True)
    payload = {
        "phrase": {k: phrase_entries[k] for k in sorted(phrase_entries, key=lambda w: (-len(w), w))},
        "char": {k: char_entries[k] for k in sorted(char_entries)},
    }
    (out_dir / "emoji_dictionary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    print(
        f"emoji_dictionary.tsv: total={len(rows)}  "
        f"phrase={len(phrase_entries)}  char={len(char_entries)}"
    )
    print("Sample phrases:", "  ".join(f"{k}->{phrase_entries[k][0]}" for k in ["星星", "月亮", "太阳", "樱花", "雪花", "下雨", "闪电", "彩虹", "爱心", "音乐", "微笑", "猫猫", "花花"] if k in phrase_entries))
    print("Sample chars  :", "  ".join(f"{k}->{char_entries[k][0]}" for k in list(char_entries)[:20]))


if __name__ == "__main__":
    main()
