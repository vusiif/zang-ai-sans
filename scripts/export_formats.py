"""从 own_dictionary.tsv 导出其他格式（mars.md 第五节）。

导出目标（均写入 export/）：
  1. opencc_dict.txt       —— OpenCC 文本词典：`原字<TAB>写法1 写法2`（无注释行）
  2. dictionary.json       —— JSON 映射：{"原字": ["写法1", "写法2"], ...}
  3. zang_ai_sans.dict.yaml —— Rime 输入法词典：
        头部 YAML（name/version/sort/use_preset_vocabulary）
        正文每行 `写法<TAB>原字拼音<TAB>权重`
        拼音 = 原字读音（Unihan kMandarin，缺省回退 kHanyuPinlu），
        去声调、ü→v（Rime 拼音惯例），多音字按读音各出一条；
        权重按推荐度降序（首选拿最高分），sort: original 保持字频序。

来源溯源不随格式走：每条写法的来源仍见 own_dictionary_sources.tsv。
依赖：data/raw/Unihan/（先跑 scripts/download_data.py）。
"""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "export"


def load_dictionary() -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = {}
    for ln in (ROOT / "own_dictionary.tsv").read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        o, ws = ln.split("\t")
        mapping[o] = ws.split(" ")
    return mapping


def to_rime_pinyin(pinyin: str) -> str:
    """带调拼音 -> Rime 拼音：小写、去声调、ü→v。"""
    s = unicodedata.normalize("NFD", pinyin.lower().strip())
    s = s.replace("u\u0308", "v")          # ü 先转 v，避免与 u 混淆
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s


def load_readings() -> dict[str, list[str]]:
    """原字 -> 归一化读音列表（kMandarin 优先，回退 kHanyuPinlu，去重保序）。"""
    sys_path = ROOT / "pipeline"
    if str(sys_path) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from pipeline.unihan_io import load_readings as _load

    readings: dict[str, list[str]] = {}
    for ch, rec in _load().items():
        pinyins = list(rec["mandarin"]) + [py for py, _ in rec["pinlu"]]
        norm: list[str] = []
        for py in pinyins:
            rime_py = to_rime_pinyin(py)
            if rime_py and rime_py not in norm:
                norm.append(rime_py)
        if norm:
            readings[ch] = norm
    return readings


def export_opencc(mapping: dict[str, list[str]]) -> int:
    lines = [f"{o}\t{' '.join(ws)}" for o, ws in mapping.items()]
    (OUT / "opencc_dict.txt").write_text("\n".join(lines) + "\n",
                                         encoding="utf-8", newline="\n")
    return len(lines)


def export_json(mapping: dict[str, list[str]]) -> int:
    text = json.dumps(mapping, ensure_ascii=False, indent=2)
    (OUT / "dictionary.json").write_text(text + "\n", encoding="utf-8",
                                         newline="\n")
    return len(mapping)


def export_rime(mapping: dict[str, list[str]],
                readings: dict[str, list[str]]) -> tuple[int, int]:
    header = [
        "---",
        "name: zang_ai_sans",
        'version: "1.2"',
        "sort: original",
        "use_preset_vocabulary: false",
        "...",
    ]
    entries: list[str] = []
    skipped = 0
    for o, ws in mapping.items():
        pinyins = readings.get(o)
        if not pinyins:
            skipped += 1
            continue
        for rank, w in enumerate(ws):
            weight = (len(ws) - rank) * 10   # 首选最高
            for py in pinyins:
                entries.append(f"{w}\t{py}\t{weight}")
    (OUT / "zang_ai_sans.dict.yaml").write_text(
        "\n".join(header + entries) + "\n", encoding="utf-8", newline="\n")
    return len(entries), skipped


def main() -> None:
    OUT.mkdir(exist_ok=True)
    mapping = load_dictionary()
    readings = load_readings()

    n1 = export_opencc(mapping)
    n2 = export_json(mapping)
    n3, skipped = export_rime(mapping, readings)

    print(f"opencc_dict.txt        : {n1} 行（原字）")
    print(f"dictionary.json        : {n2} 键")
    print(f"zang_ai_sans.dict.yaml : {n3} 条目（无拼音跳过 {skipped} 字）")


if __name__ == "__main__":
    main()
