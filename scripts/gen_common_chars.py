"""按 GB2312 区位码生成二级字清单（56–87 区）与常用字白名单。

GB2312 汉字分区：
    16–55 区 = 一级常用字 3755 个（见 gen_chars.py）
    56–87 区 = 二级常用字 3008 个
两级合计 6763 个，构成"常用字白名单"——火星文写法必须在此之外（生僻方向）。
"""
import sys

LEVEL1_FILE = "chars_level1.txt"
LEVEL2_FILE = "chars_level2.txt"
OUT_WHITELIST = "common_chars.tsv"


def decode_zone_range(start: int, end: int) -> list[str]:
    chars: list[str] = []
    for zone in range(start, end + 1):
        for pos in range(1, 95):
            raw = bytes([0xA0 + zone, 0xA0 + pos])
            try:
                chars.append(raw.decode("gb2312"))
            except UnicodeDecodeError:
                continue  # 空位
    return chars


def main() -> None:
    level1 = [ln for ln in open(LEVEL1_FILE, encoding="utf-8").read().splitlines() if ln]
    if len(level1) != 3755:
        print(f"{LEVEL1_FILE} 数量异常: {len(level1)}", file=sys.stderr)
        sys.exit(1)

    level2 = decode_zone_range(56, 87)
    if len(level2) != 3008:
        print(f"二级字数量异常: {len(level2)} (应为 3008)", file=sys.stderr)
        sys.exit(1)

    with open(LEVEL2_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(level2) + "\n")

    # 白名单：原字<Tab>级别（1=一级, 2=二级）
    with open(OUT_WHITELIST, "w", encoding="utf-8", newline="\n") as f:
        for ch in level1:
            f.write(f"{ch}\t1\n")
        for ch in level2:
            f.write(f"{ch}\t2\n")

    overlap = set(level1) & set(level2)
    print(f"level1: {len(level1)}  level2: {len(level2)}  白名单: {len(level1) + len(level2)}")
    print(f"一二级重复(应为空): {sorted(overlap)}")
    print(f"二级字前 10: {''.join(level2[:10])}")


if __name__ == "__main__":
    main()
