#!/usr/bin/env python3
"""统一组合式火星文转换 CLI：单字替换 + 分级拆字 + Unicode 花纹装饰自由叠加。

示例:
    python scripts/convert.py "我今天好开心，想和你一起看星星" --preset zang_ai_full
    python scripts/convert.py "好明鲜" --split pure --split-rate 1.0 --single off
    python scripts/convert.py "葬爱家族" --single primary --deco chrysanthemum --frame wing_star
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
    if jpath.exists():
        return json.loads(jpath.read_text(encoding="utf-8"))
    return {"pure": {}, "radical": {}}


def load_emoji_dict() -> dict[str, dict[str, list[str]]]:
    jpath = ROOT / "export" / "emoji_dictionary.json"
    if jpath.exists():
        return json.loads(jpath.read_text(encoding="utf-8"))
    return {"phrase": {}, "char": {}}


def load_compound_dict() -> dict[str, str]:
    jpath = ROOT / "export" / "compound_dictionary.json"
    if jpath.exists():
        return json.loads(jpath.read_text(encoding="utf-8"))
    return {}


def load_kana_dict() -> dict[str, dict[str, list[str]]]:
    jpath = ROOT / "export" / "kana_dictionary.json"
    if jpath.exists():
        return json.loads(jpath.read_text(encoding="utf-8"))
    return {"particle": {}, "cursive": {}, "etymology": {}}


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
    cascade: bool = False,
    deco: str = "none",
    deco_rate: float = 1.0,
    frame: str = "none",
    sep: str = "none",
    seed: int = 42,
    single_dict: dict[str, list[str]] | None = None,
    split_dict: dict[str, dict[str, str]] | None = None,
    compound_dict: dict[str, str] | None = None,
    kana_dict: dict[str, dict[str, list[str]]] | None = None,
    emoji_dict: dict[str, dict[str, list[str]]] | None = None,
) -> str:
    """组合转换管线（风格层独立不冲突）：合字 -> Emoji -> 叠字々 -> 和风假名 -> 拆字 -> 单字替换 -> 花纹饰框。"""
    sdict = single_dict if single_dict is not None else load_single_dict()
    sp_all = split_dict if split_dict is not None else load_split_dict()
    comp_map = (
        compound_dict if compound_dict is not None else load_compound_dict()
    ) if compound else {}
    kana_all = kana_dict if kana_dict is not None else load_kana_dict()
    em_all = emoji_dict if emoji_dict is not None else load_emoji_dict()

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

    phrase_emoji = em_all.get("phrase", {}) if emoji in ("phrase", "all") else {}
    char_emoji = em_all.get("char", {}) if emoji == "all" else {}
    max_comp_len = max((len(k) for k in comp_map), default=0)
    max_phrase_len = max((len(k) for k in phrase_emoji), default=0)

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
        pick = _det_int(seed, idx, ch, salt + "_pick") % len(cands)
        return cands[pick]

    def replace_kana(ch: str, idx: int) -> str | None:
        if not active_kana or ch not in active_kana:
            return None
        if _det_float(seed, idx, ch, "kana") >= kana_rate:
            return None
        cands = active_kana[ch]
        if single != "random":
            return cands[0]
        return cands[_det_int(seed, idx, ch, "kpick") % len(cands)]

    stage1: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        # 1) 合字（如 不好->孬、不要->嫑、不用->甭）最长优先
        matched_comp: str | None = None
        matched_comp_len = 0
        if comp_map:
            for length in range(min(max_comp_len, n - i), 1, -1):
                sub = text[i : i + length]
                if sub in comp_map:
                    matched_comp = comp_map[sub]
                    matched_comp_len = length
                    break
        if matched_comp is not None:
            stage1.append(matched_comp)
            i += matched_comp_len
            continue

        # 2) Emoji 词组（如 星星->⭐⭐）最长优先
        matched_emoji: str | None = None
        matched_len = 0
        if phrase_emoji:
            for length in range(min(max_phrase_len, n - i), 1, -1):
                sub = text[i : i + length]
                if sub in phrase_emoji:
                    if _det_float(seed, i, sub[0], "emoji") < emoji_rate:
                        cands = phrase_emoji[sub]
                        matched_emoji = cands[0] if single != "random" else cands[_det_int(seed, i, sub[0], "epick") % len(cands)]
                        matched_len = length
                    break
        if matched_emoji is not None:
            stage1.append(matched_emoji)
            i += matched_len
            continue

        ch = text[i]
        # 3) 和风叠字符 々（AA -> A々，如 慢慢->慢々、天天->天々）
        if (
            iter_mark
            and i + 1 < n
            and text[i + 1] == ch
            and "\u4e00" <= ch <= "\u9fff"
        ):
            first = replace_kana(ch, i) or replace_single(ch, i, "iter")
            stage1.append(first + "\u3005")
            i += 2
            continue

        # 4) 单字象形 Emoji
        if char_emoji and ch in char_emoji and _det_float(seed, i, ch, "emoji_c") < emoji_rate:
            cands = char_emoji[ch]
            stage1.append(cands[0])
            i += 1
            continue

        # 5) 和风假名层（如 的->の、好->ぬ、也->も、世->せ）
        k_out = replace_kana(ch, i)
        if k_out is not None:
            stage1.append(k_out)
            i += 1
            continue

        # 6) 分级拆字 -> 单字替换
        did_split = False
        if active_split and ch in active_split and _det_float(seed, i, ch, "split") < split_rate:
            parts = active_split[ch]
            did_split = True
            if cascade and single != "off":
                stage1.append(
                    "".join(
                        replace_single(p, i * 10 + j, "cascade")
                        for j, p in enumerate(parts)
                    )
                )
            else:
                stage1.append(parts)
        if not did_split:
            stage1.append(replace_single(ch, i, "single"))
        i += 1

    mid = "".join(stage1)
    return apply_decorations(
        mid, deco=deco, deco_rate=deco_rate, frame=frame, sep=sep, seed=seed
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="多样化火星文组合转换器（单字 + 拆字 + 花纹）")
    ap.add_argument("text", nargs="?", help="待转换文本（省略则从 stdin 读取）")
    ap.add_argument("--preset", choices=list(COMBO_PRESETS), help="一键组合预设")
    ap.add_argument("--single", choices=("off", "primary", "random"), default=None,
                    help="单字替换模式（默认 primary）")
    ap.add_argument("--single-rate", type=float, default=None, help="单字替换概率 0..1")
    ap.add_argument("--split", choices=("off", "pure", "all"), default=None,
                    help="拆字级别：off / pure(纯独立字) / all(含偏旁)")
    ap.add_argument("--split-rate", type=float, default=None, help="拆字概率 0..1")
    ap.add_argument("--compound", choices=("on", "off"), default=None,
                    help="合字开关（如 不好->孬、不要->嫑、不用->甭）")
    ap.add_argument("--kana", choices=("off", "particle", "all"), default=None,
                    help="和风假名层：off / particle(の・ぬ・助词) / all(含万叶假名字源)")
    ap.add_argument("--kana-rate", type=float, default=None, help="假名替换概率 0..1")
    ap.add_argument("--iter-mark", choices=("on", "off"), default=None,
                    help="和风叠字 々 开关（如 慢慢->慢々、天天->天々）")
    ap.add_argument("--emoji", choices=("off", "phrase", "all"), default=None,
                    help="象形 Emoji 替换：off / phrase(词组如星星->⭐⭐) / all(词组+单字)")
    ap.add_argument("--emoji-rate", type=float, default=None, help="Emoji 替换概率 0..1")
    ap.add_argument("--cascade", action="store_true", help="对拆出的独立字再叠加单字替换")
    ap.add_argument("--deco", choices=list(GLYPH_DECORATIONS), default=None, help="字符花纹预设")
    ap.add_argument("--deco-rate", type=float, default=None, help="花纹覆盖概率 0..1")
    ap.add_argument("--frame", choices=list(FRAMES), default=None, help="行首尾饰框")
    ap.add_argument("--sep", choices=list(SEPARATORS), default=None, help="字间点缀分隔符")
    ap.add_argument("--seed", type=int, default=42, help="确定性随机种子")
    ap.add_argument("--list-presets", action="store_true", help="列出全部花纹、饰框与组合预设")
    args = ap.parse_args()

    if args.list_presets:
        print("=== 组合预设 (--preset) ===")
        for k, v in COMBO_PRESETS.items():
            print(f"  {k:18s} {v['name']}  (single={v['single']}, split={v['split']}, kana={v['kana']}, emoji={v['emoji']}, deco={v['deco']})")
        print("\n=== 字符花纹 (--deco) ===")
        for k, spec in GLYPH_DECORATIONS.items():
            sample = apply_decorations("葬爱", deco=k, seed=42)
            print(f"  {k:16s} {spec.name:6s} {sample}  — {spec.desc}")
        print("\n=== 行饰框 (--frame) ===")
        for k, (name, lf, rf) in FRAMES.items():
            print(f"  {k:12s} {name:6s} {lf}葬爱{rf}")
        return 0

    cfg = {
        "single": "primary",
        "single_rate": 1.0,
        "split": "off",
        "split_rate": 0.35,
        "compound": True,
        "kana": "off",
        "kana_rate": 1.0,
        "iter_mark": False,
        "emoji": "off",
        "emoji_rate": 1.0,
        "cascade": False,
        "deco": "none",
        "deco_rate": 1.0,
        "frame": "none",
        "sep": "none",
    }
    if args.preset:
        cfg.update(COMBO_PRESETS[args.preset])
    if args.single is not None:
        cfg["single"] = args.single
    if args.single_rate is not None:
        cfg["single_rate"] = args.single_rate
    if args.split is not None:
        cfg["split"] = args.split
    if args.split_rate is not None:
        cfg["split_rate"] = args.split_rate
    if args.compound is not None:
        cfg["compound"] = args.compound == "on"
    if args.kana is not None:
        cfg["kana"] = args.kana
    if args.kana_rate is not None:
        cfg["kana_rate"] = args.kana_rate
    if args.iter_mark is not None:
        cfg["iter_mark"] = args.iter_mark == "on"
    if args.emoji is not None:
        cfg["emoji"] = args.emoji
    if args.emoji_rate is not None:
        cfg["emoji_rate"] = args.emoji_rate
    if args.cascade:
        cfg["cascade"] = True
    if args.deco is not None:
        cfg["deco"] = args.deco
    if args.deco_rate is not None:
        cfg["deco_rate"] = args.deco_rate
    if args.frame is not None:
        cfg["frame"] = args.frame
    if args.sep is not None:
        cfg["sep"] = args.sep

    text = args.text if args.text is not None else sys.stdin.read()
    print(
        transform_text(
            text,
            single=cfg["single"],
            single_rate=cfg["single_rate"],
            split=cfg["split"],
            split_rate=cfg["split_rate"],
            compound=cfg["compound"],
            kana=cfg["kana"],
            kana_rate=cfg["kana_rate"],
            iter_mark=cfg["iter_mark"],
            emoji=cfg["emoji"],
            emoji_rate=cfg["emoji_rate"],
            cascade=cfg["cascade"],
            deco=cfg["deco"],
            deco_rate=cfg["deco_rate"],
            frame=cfg["frame"],
            sep=cfg["sep"],
            seed=args.seed,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
