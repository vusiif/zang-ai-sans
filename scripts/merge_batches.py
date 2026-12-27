"""把 own_batches/b*.tsv 按文件名顺序合并进 own_dictionary.tsv（重建式，保留固定表头）。

批次文件命名约定: b{NN}_{KK}.tsv（NN=分身批次号，KK=分片号），
按文件名字典序合并恰好等于字频降序。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

HEADER = [
    "# own_dictionary.tsv —— 火星文字库主词库（人工精筛产出，GPL-3.0-or-later）",
    "# 原字 = GB2312 一级常用字（chars_level1.txt，3755 字），按 kHanyuPinlu 字频降序写入",
    "# 每行：原字<TAB>写法1 写法2…（1–3 个，按推荐度排序）；写法只从 candidates/*.tsv 池内取舍",
    "# 数据来源见 own_dictionary_sources.tsv，许可与溯源见 NOTICE.txt",
]


def main() -> None:
    batch_dir = ROOT / "own_batches"
    parts = sorted(batch_dir.glob("b*.tsv"))
    if not parts:
        raise SystemExit("own_batches/ 为空，先运行各精筛分身")

    lines = list(HEADER)
    seen: dict[str, str] = {}
    for path in parts:
        for ln in path.read_text(encoding="utf-8").splitlines():
            if not ln or ln.startswith("#"):
                continue
            orig = ln.split("\t", 1)[0]
            if orig in seen:
                raise SystemExit(
                    f"原字重复: {orig}（{seen[orig]} 与 {path.name}）")
            seen[orig] = path.name
            lines.append(ln)

    (ROOT / "own_dictionary.tsv").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"merged {len(parts)} parts -> {len(seen)} rows "
          f"({parts[0].name} .. {parts[-1].name})")


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code not in (0, None):
            print(e, file=sys.stderr)
        raise
