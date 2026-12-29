#!/usr/bin/env python3
"""统一组合式火星文转换 CLI：10 大独立风格层自由叠加，互不冲突。

风格层:
  1. 单字一对一替换（own_dictionary）
  2. 分级拆字（split_dictionary：纯独立字 / 含偏旁）
  3. 合字（compound_dictionary：如 不好->孬、不要->嫑）
  4. 和风假名 & 叠字 々（kana_dictionary：的->の、好->ぬ、万叶字源）
  5. 象形 Emoji（emoji_dictionary：如 星星->⭐⭐、月亮->🌙）
  6. 谐音梗 / 中英空耳 / 数字密码 & Unihan 单字字母数字谐音（pun_dictionary）
  7. 拼音首字母黑话缩写（abbrev_dictionary：如 笑死我了->xswl、永远的神->yyds）
  8. 汉字乱序可读体（Typoglycemia）
  9. Unicode 英文/数字花体（数学花体 / 哥特 / 双线 / 带圈 / 全角）
 10. Unicode 字符花纹 + 行饰框 + 千禧颜文字 + 对称网名包装

示例:
    python scripts/convert.py "大步流星，看看你的，笑死我了，我爱你一生一世" --preset pun_meme
    python scripts/convert.py "研究表明，汉字的顺序并不一定能够影响阅读" --preset typo_chaos
    python scripts/convert.py "不要说不好，好想和你一起看星星" --preset millennium_nick
    python scripts/convert.py --list-presets
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.decorations import (  # noqa: E402
    COMBO_PRESETS,
    FRAMES,
    GLYPH_DECORATIONS,
    SEPARATORS,
    apply_decorations,
)
from pipeline.text_fx import (  # noqa: E402
    FANCY_FONTS,
    KAOMOJIS,
    NICKNAME_WRAPS,
    apply_packaging,
    scramble_hanzi,
    stylize_alnum,
)


def _det_float(seed: int, index: int, ch: str, salt: str) -> float:
    h = hashlib.blake2b(
        f"{seed}:{index}:{ord(ch)}:{salt}".encode("utf-8"), digest_size=8
    ).digest()
    return (int.from_bytes(h, "big") % 10000) / 10000.0


def _det_int(seed: int, index: int, ch: str, salt: str) -> int:
    h = hashlib.blake2b(
        f"{seed}:{index}:{ord(ch)}:{salt}".encode("utf-8"), digest_size=8
    ).digest()
    return int.from_bytes(h, "big")


def load_single_dict() -> dict[str, list[str]]:
    jpath = ROOT / "export" / "dictionary.json"
    if jpath.exists():
        return json.loads(jpath.read_text(encoding="utf-8"))
    out: dict[str, list[str]] = {}
    for ln in (ROOT / "own_dictionary.tsv").read_text(encoding="utf-8").splitlines():
        if ln and not ln.startswith("#"):
            o, ws = ln.split("\t")
            out[o] = ws.split(" ")
    return out


def load_split_dict() -> dict[str, dict[str, str]]:
    jpath = ROOT / "export" / "split_dictionary.json"
    return json.loads(jpath.read_text(encoding="utf-8")) if jpath.exists() else {"pure": {}, "radical": {}}


def load_emoji_dict() -> dict[str, dict[str, list[str]]]:
    jpath = ROOT / "export" / "emoji_dictionary.json"
    return json.loads(jpath.read_text(encoding="utf-8")) if jpath.exists() else {"phrase": {}, "char": {}}


def load_compound_dict() -> dict[str, str]:
    jpath = ROOT / "export" / "compound_dictionary.json"
    return json.loads(jpath.read_text(encoding="utf-8")) if jpath.exists() else {}


def load_kana_dict() -> dict[str, dict[str, list[str]]]:
    jpath = ROOT / "export" / "kana_dictionary.json"
    return json.loads(jpath.read_text(encoding="utf-8")) if jpath.exists() else {"particle": {}, "cursive": {}, "etymology": {}}


def load_pun_dict() -> dict[str, dict[str, list[str]]]:
    jpath = ROOT / "export" / "pun_dictionary.json"
    return (
        json.loads(jpath.read_text(encoding="utf-8"))
        if jpath.exists()
        else {"chinglish": {}, "slang": {}, "num": {}, "char_phonetic": {}}
    )


def load_abbrev_dict() -> dict[str, dict[str, str]]:
    jpath = ROOT / "export" / "abbrev_dictionary.json"
    return json.loads(jpath.read_text(encoding="utf-8")) if jpath.exists() else {"phrase": {}, "initial": {}}


def transform_text(
    text: str,
    *,
    single: str = "primary",
    single_rate: float = 1.0,
    split: str = "off",
    split_rate: float = 0.35,
    compound: bool = False,
    kana: str = "off",
    kana_rate: float = 1.0,
    iter_mark: bool = False,
    emoji: str = "off",
    emoji_rate: float = 1.0,
    pun: str = "off",
    pun_rate: float = 1.0,
    abbrev: str = "off",
    abbrev_rate: float = 1.0,
    scramble: bool = False,
    scramble_rate: float = 0.45,
    fancy: str = "none",
    cascade: bool = False,
    deco: str = "none",
    deco_rate: float = 1.0,
    frame: str = "none",
    sep: str = "none",
    kaomoji: str = "none",
    wrap: str = "none",
    wide_space: bool = False,
    seed: int = 42,
    single_dict: dict[str, list[str]] | None = None,
    split_dict: dict[str, dict[str, str]] | None = None,
    compound_dict: dict[str, str] | None = None,
    kana_dict: dict[str, dict[str, list[str]]] | None = None,
    emoji_dict: dict[str, dict[str, list[str]]] | None = None,
    pun_dict: dict[str, dict[str, list[str]]] | None = None,
    abbrev_dict: dict[str, dict[str, str]] | None = None,
) -> str:
    """10 层自由组合管线（各风格层完全独立，互不冲突）。"""
    sdict = single_dict if single_dict is not None else load_single_dict()
    sp_all = split_dict if split_dict is not None else load_split_dict()
    comp_map = (compound_dict if compound_dict is not None else load_compound_dict()) if compound else {}
    kana_all = kana_dict if kana_dict is not None else load_kana_dict()
    em_all = emoji_dict if emoji_dict is not None else load_emoji_dict()
    pun_all = pun_dict if pun_dict is not None else load_pun_dict()
    ab_all = abbrev_dict if abbrev_dict is not None else load_abbrev_dict()

    # Step 0: 可选 Typoglycemia 汉字乱序（对原文连续汉字生效，不破坏后续词组/花纹）
    work = scramble_hanzi(text, rate=scramble_rate, seed=seed) if scramble else text

    active_split: dict[str, str] = {}
    if split == "pure":
        active_split = dict(sp_all.get("pure", {}))
    elif split == "all":
        active_split = dict(sp_all.get("pure", {}))
        active_split.update(sp_all.get("radical", {}))

    active_kana: dict[str, list[str]] = {}
    if kana in ("particle", "all"):
        active_kana.update(kana_all.get("particle", {}))
        active_kana.update(kana_all.get("cursive", {}))
    if kana == "all":
        for k, v in kana_all.get("etymology", {}).items():
            active_kana.setdefault(k, v)

    phrase_pun: dict[str, list[str]] = {}
    if pun in ("phrase", "all"):
        for cat in ("chinglish", "num", "slang"):
            for k, v in pun_all.get(cat, {}).items():
                phrase_pun.setdefault(k, v)
    char_pun = pun_all.get("char_phonetic", {}) if pun == "all" else {}

    phrase_abbrev = ab_all.get("phrase", {}) if abbrev in ("phrase", "all") else {}
    char_initial = ab_all.get("initial", {}) if abbrev == "all" else {}

    phrase_emoji = em_all.get("phrase", {}) if emoji in ("phrase", "all") else {}
    char_emoji = em_all.get("char", {}) if emoji == "all" else {}

    max_pun_len = max((len(k) for k in phrase_pun), default=0)
    max_ab_len = max((len(k) for k in phrase_abbrev), default=0)
    max_comp_len = max((len(k) for k in comp_map), default=0)
    max_em_len = max((len(k) for k in phrase_emoji), default=0)

    def replace_single(ch: str, idx: int, salt: str) -> str:
        if single == "off":
            return ch
        cands = sdict.get(ch)
        if not cands:
            return ch
        if _det_float(seed, idx, ch, salt) >= single_rate:
            return ch
        if single == "primary":
            return cands[0]
        return cands[_det_int(seed, idx, ch, salt + "_pick") % len(cands)]

    def replace_kana(ch: str, idx: int) -> str | None:
        if not active_kana or ch not in active_kana:
            return None
        if _det_float(seed, idx, ch, "kana") >= kana_rate:
            return None
        cands = active_kana[ch]
        return cands[0] if single != "random" else cands[_det_int(seed, idx, ch, "kpick") % len(cands)]

    max_phrase_global = max(max_pun_len, max_ab_len, max_comp_len, max_em_len)

    stage1: list[str] = []
    i = 0
    n = len(work)
    while i < n:
        # 1) 词组级全局最长匹配（长词优先于短词，同长优先级：pun > abbrev > compound > emoji）
        if max_phrase_global >= 2:
            hit_text: str | None = None
            hit_len = 0
            for length in range(min(max_phrase_global, n - i), 1, -1):
                sub = work[i : i + length]
                if phrase_pun and sub in phrase_pun and _det_float(seed, i, sub[0], "pun") < pun_rate:
                    cands = phrase_pun[sub]
                    hit_text = cands[0] if single != "random" else cands[_det_int(seed, i, sub[0], "ppick") % len(cands)]
                    hit_len = length
                    break
                if phrase_abbrev and sub in phrase_abbrev:
                    if _det_float(seed, i, sub[0], "abbrev") < abbrev_rate:
                        hit_text = phrase_abbrev[sub]
                        hit_len = length
                        break
                if comp_map and sub in comp_map:
                    hit_text = comp_map[sub]
                    hit_len = length
                    break
                if phrase_emoji and sub in phrase_emoji and _det_float(seed, i, sub[0], "emoji") < emoji_rate:
                    cands = phrase_emoji[sub]
                    hit_text = cands[0] if single != "random" else cands[_det_int(seed, i, sub[0], "epick") % len(cands)]
                    hit_len = length
                    break
            if hit_text is not None:
                stage1.append(hit_text)
                i += hit_len
                continue

        ch = work[i]

        # 5) 和风叠字 々（AA -> A々）
        if iter_mark and i + 1 < n and work[i + 1] == ch and "\u4e00" <= ch <= "\u9fff":
            first = replace_kana(ch, i) or replace_single(ch, i, "iter")
            stage1.append(first + "\u3005")
            i += 2
            continue

        # 6) 单字 Emoji
        if char_emoji and ch in char_emoji and _det_float(seed, i, ch, "emoji_c") < emoji_rate:
            cands = char_emoji[ch]
            stage1.append(cands[0] if single != "random" else cands[_det_int(seed, i, ch, "ecpick") % len(cands)])
            i += 1
            continue

        # 7) 和风假名层
        k_out = replace_kana(ch, i)
        if k_out is not None:
            stage1.append(k_out)
            i += 1
            continue

        # 8) Unihan 单字字母/数字谐音
        if char_pun and ch in char_pun and _det_float(seed, i, ch, "pun_c") < pun_rate:
            cands = char_pun[ch]
            stage1.append(cands[0] if single != "random" else cands[_det_int(seed, i, ch, "pcpick") % len(cands)])
            i += 1
            continue

        # 9) 单字拼音首字母半加密
        if char_initial and ch in char_initial and _det_float(seed, i, ch, "ab_c") < abbrev_rate:
            stage1.append(char_initial[ch])
            i += 1
            continue

        # 10) 分级拆字 -> 单字替换
        did_split = False
        if active_split and ch in active_split and _det_float(seed, i, ch, "split") < split_rate:
            parts = active_split[ch]
            did_split = True
            if cascade and single != "off":
                stage1.append("".join(replace_single(p, i * 10 + j, "cascade") for j, p in enumerate(parts)))
            else:
                stage1.append(parts)
        if not did_split:
            stage1.append(replace_single(ch, i, "single"))
        i += 1

    mid = "".join(stage1)
    # 11) Unicode 英数花体（如把 cancanneed / W星 / xswl / 520 变形为花体）
    if fancy and fancy != "none":
        mid = stylize_alnum(mid, fancy)
    # 12) Unicode 字符花纹 + 字间点缀（先于宽间距，防止饰框被宽间距拆散）
    mid = apply_decorations(mid, deco=deco, deco_rate=deco_rate, frame="none", sep=sep, seed=seed)
    # 13) 宽间距（仅作用于正文），再加行饰框、颜文字后缀与对称网名包装
    if wide_space:
        mid = apply_packaging(mid, kaomoji="none", wrap="none", wide_space=True)
    if frame != "none":
        mid = apply_decorations(mid, deco="none", deco_rate=0.0, frame=frame, sep="none", seed=seed)
    if kaomoji != "none" or wrap != "none":
        mid = apply_packaging(mid, kaomoji=kaomoji, wrap=wrap, wide_space=False)
    return mid


def main() -> int:
    ap = argparse.ArgumentParser(description="多样化火星文 10 层组合转换器")
    ap.add_argument("text", nargs="?", help="待转换文本（省略则从 stdin 读取）")
    ap.add_argument("--preset", choices=list(COMBO_PRESETS), help="一键组合预设")
    ap.add_argument("--single", choices=("off", "primary", "random"), default=None)
    ap.add_argument("--single-rate", type=float, default=None)
    ap.add_argument("--split", choices=("off", "pure", "all"), default=None)
    ap.add_argument("--split-rate", type=float, default=None)
    ap.add_argument("--compound", choices=("on", "off"), default=None)
    ap.add_argument("--kana", choices=("off", "particle", "all"), default=None)
    ap.add_argument("--kana-rate", type=float, default=None)
    ap.add_argument("--iter-mark", choices=("on", "off"), default=None)
    ap.add_argument("--emoji", choices=("off", "phrase", "all"), default=None)
    ap.add_argument("--emoji-rate", type=float, default=None)
    ap.add_argument("--pun", choices=("off", "phrase", "all"), default=None,
                    help="谐音梗：off / phrase(中英空耳+口语+数字) / all(含Unihan单字字母数字)")
    ap.add_argument("--pun-rate", type=float, default=None)
    ap.add_argument("--abbrev", choices=("off", "phrase", "all"), default=None,
                    help="拼音首字母缩写：off / phrase(xswl/yyds等) / all(含单字首字母)")
    ap.add_argument("--abbrev-rate", type=float, default=None)
    ap.add_argument("--scramble", choices=("on", "off"), default=None, help="汉字乱序可读体")
    ap.add_argument("--scramble-rate", type=float, default=None)
    ap.add_argument("--fancy", choices=list(FANCY_FONTS), default=None, help="Unicode 英数花体")
    ap.add_argument("--cascade", action="store_true")
    ap.add_argument("--deco", choices=list(GLYPH_DECORATIONS), default=None)
    ap.add_argument("--deco-rate", type=float, default=None)
    ap.add_argument("--frame", choices=list(FRAMES), default=None)
    ap.add_argument("--sep", choices=list(SEPARATORS), default=None)
    ap.add_argument("--kaomoji", choices=list(KAOMOJIS), default=None, help="行尾颜文字")
    ap.add_argument("--wrap", choices=list(NICKNAME_WRAPS), default=None, help="对称网名饰框")
    ap.add_argument("--wide-space", action="store_true", help="宽间距模式")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--list-presets", action="store_true")
    args = ap.parse_args()

    if args.list_presets:
        print("=== 组合预设 (--preset) ===")
        for k, v in COMBO_PRESETS.items():
            print(f"  {k:18s} {v['name']}  (pun={v['pun']}, abbrev={v['abbrev']}, fancy={v['fancy']}, deco={v['deco']})")
        print("\n=== Unicode 英数花体 (--fancy) ===")
        for k, spec in FANCY_FONTS.items():
            print(f"  {k:14s} {spec['name']:6s} {stylize_alnum('cancanneed W520', k)}")
        print("\n=== 字符花纹 (--deco) ===")
        for k, spec in GLYPH_DECORATIONS.items():
            print(f"  {k:16s} {spec.name:6s} {apply_decorations('葬爱', deco=k, seed=42)}  — {spec.desc}")
        print("\n=== 颜文字 (--kaomoji) & 对称网名框 (--wrap) ===")
        print("  kaomoji:", ", ".join(f"{k}({v[1]})" for k, v in KAOMOJIS.items() if k != "none"))
        print("  wrap   :", ", ".join(f"{k}({v[1]}字{v[2]})" for k, v in NICKNAME_WRAPS.items() if k != "none"))
        return 0

    cfg = dict(COMBO_PRESETS["clean_classic"])
    cfg.update({"single_rate": 1.0, "compound": True})
    if args.preset:
        cfg.update(COMBO_PRESETS[args.preset])
    for key in (
        "single", "single_rate", "split", "split_rate", "kana", "kana_rate",
        "emoji", "emoji_rate", "pun", "pun_rate", "abbrev", "abbrev_rate",
        "scramble_rate", "fancy", "deco", "deco_rate", "frame", "sep", "kaomoji", "wrap",
    ):
        val = getattr(args, key)
        if val is not None:
            cfg[key] = val
    if args.compound is not None:
        cfg["compound"] = args.compound == "on"
    if args.iter_mark is not None:
        cfg["iter_mark"] = args.iter_mark == "on"
    if args.scramble is not None:
        cfg["scramble"] = args.scramble == "on"
    if args.cascade:
        cfg["cascade"] = True
    if args.wide_space:
        cfg["wide_space"] = True

    text = args.text if args.text is not None else sys.stdin.read()
    print(transform_text(text, seed=args.seed, **{k: v for k, v in cfg.items() if k != "name"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
