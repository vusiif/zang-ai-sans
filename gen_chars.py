"""按 GB2312 区位码生成一级常用字清单。

区位码 16-55 区对应 GB2312 双字节编码：
    字节1 = 0xA0 + 区号, 字节2 = 0xA0 + 位号
16-55 区共 40 区 x 94 位 = 3760 个位置，其中 3755 个为一级常用字，
末尾 5 个位置为空位（解码失败即跳过）。
"""
import sys

ZONE_START, ZONE_END = 16, 55  # 一级常用字所在区（含）


def main() -> None:
    chars: list[str] = []
    for zone in range(ZONE_START, ZONE_END + 1):
        for pos in range(1, 95):
            raw = bytes([0xA0 + zone, 0xA0 + pos])
            try:
                ch = raw.decode("gb2312")
            except UnicodeDecodeError:
                continue  # 空位
            chars.append(ch)

    if len(chars) != 3755:
        print(f"数量异常: {len(chars)} (应为 3755)", file=sys.stderr)
        sys.exit(1)

    with open("chars_level1.txt", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(chars) + "\n")

    print(f"total: {len(chars)}")
    print(f"前 10: {''.join(chars[:10])}")
    print(f"后 10: {''.join(chars[-10:])}")


if __name__ == "__main__":
    main()
