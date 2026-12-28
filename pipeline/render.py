"""字形渲染与视觉相似度：渲染 -> 二值化 -> 墨迹外接框对齐 -> 位打包 -> IoU。

- 64x64 二值位图打包为 512 字节（np.packbits），候选池带磁盘缓存；
- IoU 用矩阵乘法计算交集（0/1 点积 <= 4096，float32 精确表示），
  暴力精确最近邻——不用 ANN，保证同样输入同样输出。
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = ROOT / "data" / "fonts"
CACHE_DIR = ROOT / "data" / "cache"

SIZE = 76         # 渲染字号
CANVAS = 96       # 渲染画布边长
TARGET = 64       # 对齐后目标边长
THRESHOLD = 96    # 缩放后灰度 >= 该值记为墨迹（覆盖率约 37%）

# 逐字节 popcount 查找表（uint8：索引结果仍为 uint8，省内存）
_POP8 = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)


def find_font() -> Path:
    if FONT_DIR.exists():
        for p in sorted(FONT_DIR.iterdir()):
            if p.suffix.lower() in (".otf", ".ttf", ".ttc"):
                return p
    raise FileNotFoundError(
        "data/fonts/ 下没有字体，请先运行 scripts/download_data.py")


def font_sha12(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def glyph_bits(ch: str, font) -> np.ndarray | None:
    """单字 -> TARGET x TARGET 二值位打包（512 字节）；无墨迹返回 None。"""
    from PIL import Image, ImageDraw

    img = Image.new("L", (CANVAS, CANVAS), 255)  # 白底
    draw = ImageDraw.Draw(img)
    draw.text((CANVAS // 2, CANVAS // 2), ch, fill=0, font=font, anchor="mm")
    arr = np.asarray(img)
    ink = arr < 128
    if not ink.any():
        return None
    ys, xs = np.where(ink)
    crop = ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = crop.shape
    side = max(h, w)
    canvas = np.zeros((side, side), dtype=bool)
    oy, ox = (side - h) // 2, (side - w) // 2
    canvas[oy:oy + h, ox:ox + w] = crop
    gray = Image.fromarray(np.where(canvas, 255, 0).astype(np.uint8))
    small = np.asarray(gray.resize((TARGET, TARGET), Image.BOX))
    binary = small >= THRESHOLD
    if not binary.any():
        binary = small >= 40  # 极细笔画：放宽一档
        if not binary.any():
            return None
    return np.packbits(binary.reshape(-1))


def _dilate_bits(bits: np.ndarray, radius: int = 2) -> np.ndarray:
    """对打包位图 (..., 512) 做半径 radius 的方形膨胀，再打包回 (..., 512)。"""
    single = bits.ndim == 1
    arr = bits[None, :] if single else bits
    grid = np.unpackbits(arr, axis=1).reshape(-1, TARGET, TARGET).astype(bool)
    out = np.zeros_like(grid)
    for dy in range(-radius, radius + 1):
        y_src = slice(max(0, -dy), TARGET - max(0, dy))
        y_dst = slice(max(0, dy), TARGET - max(0, -dy))
        for dx in range(-radius, radius + 1):
            x_src = slice(max(0, -dx), TARGET - max(0, dx))
            x_dst = slice(max(0, dx), TARGET - max(0, -dx))
            out[:, y_dst, x_dst] |= grid[:, y_src, x_src]
    packed = np.packbits(out.reshape(arr.shape[0], -1), axis=1)
    return packed[0] if single else packed


class VisualEngine:
    """候选池位图 + 暴力 IoU / 软覆盖度检索。"""

    def __init__(self, pool_cps: list[str], *, soft: bool = False) -> None:
        from PIL import ImageFont

        self.font_path = find_font()
        self.font = ImageFont.truetype(str(self.font_path), SIZE)
        self.pool_cps = pool_cps
        self.bits = _load_pool(pool_cps, self.font_path, self.font)  # (N,512) 打包位
        self.pops = _POP8[self.bits].sum(axis=1)                     # (N,) 墨迹位数
        fill_ratio = self.pops / float(TARGET * TARGET)
        # 软匹配剔除实心块/实心圆点（放大后占空比 > 0.68）以免干扰结构匹配
        self.valid = (self.pops > 0) & ((not soft) | (fill_ratio <= 0.68))
        self.dilated = _dilate_bits(self.bits, radius=2) if soft else None

    def top(self, ch: str, k: int) -> list[tuple[str, float]]:
        q = glyph_bits(ch, self.font)
        if q is None:
            return []
        q_pop = float(_POP8[q].sum())
        # 交集 = popcount(按位与)：先按位与，再逐字节查表求和
        inter = _POP8[np.bitwise_and(self.bits, q)].sum(axis=1)
        union = q_pop + self.pops - inter
        iou = np.where(union > 0, inter / np.maximum(union, 1.0), 0.0)
        iou = np.where(self.valid, iou, 0.0)
        k = min(k, len(self.pool_cps))
        idx = np.argpartition(iou, -k)[-k:]
        idx = idx[np.argsort(-iou[idx], kind="stable")]
        return [(self.pool_cps[i], float(iou[i])) for i in idx]

    def top_soft(self, ch: str, k: int) -> list[tuple[str, float]]:
        """对称膨胀覆盖度（容忍跨语种符号 2px 笔画偏移/粗细差异），完全确定性。"""
        if self.dilated is None:
            self.dilated = _dilate_bits(self.bits, radius=2)
        q = glyph_bits(ch, self.font)
        if q is None:
            return []
        q_pop = float(_POP8[q].sum())
        if q_pop <= 0:
            return []
        q_dil = _dilate_bits(q, radius=2)
        # 精确 IoU + 对称 2px 膨胀覆盖率（类 Chamfer / 软 F1）
        exact_inter = _POP8[np.bitwise_and(self.bits, q)].sum(axis=1)
        union = q_pop + self.pops - exact_inter
        iou = np.where(union > 0, exact_inter / np.maximum(union, 1.0), 0.0)
        cov_q = _POP8[np.bitwise_and(self.dilated, q)].sum(axis=1) / q_pop
        cov_p = np.where(
            self.valid,
            _POP8[np.bitwise_and(self.bits, q_dil)].sum(axis=1) / np.maximum(self.pops, 1.0),
            0.0,
        )
        soft_f1 = np.where(
            (cov_q + cov_p) > 0,
            2.0 * cov_q * cov_p / np.maximum(cov_q + cov_p, 1e-9),
            0.0,
        )
        score = np.where(self.valid, 0.70 * soft_f1 + 0.30 * iou, 0.0)
        k = min(k, len(self.pool_cps))
        idx = np.argpartition(score, -k)[-k:]
        idx = idx[np.argsort(-score[idx], kind="stable")]
        return [(self.pool_cps[i], float(score[i])) for i in idx]


def _load_pool(cps: list[str], font_path: Path, font) -> np.ndarray:
    """批量渲染候选池（磁盘缓存，键含字体摘要、参数与池内容摘要）。"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    base_key = f"{font_sha12(font_path)}_{SIZE}_{TARGET}_{THRESHOLD}"
    pool_hash = hashlib.sha256("".join(cps).encode("utf-8")).hexdigest()[:8]
    cache = CACHE_DIR / f"glyphs_{base_key}_{len(cps)}_{pool_hash}.npz"
    legacy_cache = CACHE_DIR / f"glyphs_{base_key}.npz"
    want = np.asarray(cps)
    for cand_cache in (cache, legacy_cache):
        if cand_cache.exists():
            try:
                data = np.load(cand_cache, allow_pickle=False)
                saved = data["cps"]
                if saved.shape == want.shape and (saved == want).all():
                    return data["bits"]
            except Exception:  # noqa: BLE001 - 缓存损坏则重渲染
                pass
    rows: list[np.ndarray] = []
    for i, ch in enumerate(cps):
        bits = glyph_bits(ch, font)
        rows.append(bits if bits is not None
                    else np.zeros(TARGET * TARGET // 8, dtype=np.uint8))
        if (i + 1) % 5000 == 0:
            print(f"    rendered {i + 1}/{len(cps)}", flush=True)
    arr = np.stack(rows)
    np.savez(cache, cps=want, bits=arr)
    return arr
