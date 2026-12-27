"""Windows 默认中文字体可显示性检查。

用 fontTools 解析 `simsun.ttc` + `msyh.ttc` 全部子字体的 cmap 取并集，
按"码点是否在并集内"判定——确定性、可复现（不用 GUI 渲染测 □）。
字体不可用时返回 None，调用方按"检查不可用则放行"处理。
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


def _font_paths() -> list[Path]:
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    return [windir / "Fonts" / "simsun.ttc", windir / "Fonts" / "msyh.ttc"]


@lru_cache(maxsize=1)
def windows_cmap() -> frozenset[int] | None:
    """simsun.ttc + msyh.ttc 的 cmap 并集；无字体时返回 None。"""
    from fontTools.ttLib import TTCollection, TTFont

    cps: set[int] = set()
    found = False
    for path in _font_paths():
        if not path.exists():
            continue
        found = True
        try:
            if path.suffix.lower() == ".ttc":
                for font in TTCollection(str(path), lazy=True).fonts:
                    cmap = font.getBestCmap()
                    if cmap:
                        cps.update(cmap)
            else:
                cmap = TTFont(str(path), lazy=True).getBestCmap()
                if cmap:
                    cps.update(cmap)
        except Exception:  # noqa: BLE001 - 单个字体解析失败不影响并集
            continue
    return frozenset(cps) if found else None


def displayable(ch: str) -> bool:
    """该字能否被 Windows 10/11 默认中文字体显示。"""
    cmap = windows_cmap()
    if cmap is None:
        return True  # 检查不可用时放行（build 会打印警告）
    return ord(ch) in cmap
