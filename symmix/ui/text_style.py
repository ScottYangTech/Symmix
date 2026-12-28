"""正文放大字号的共用实现（歌词卡片与图片备注条共用一份倍数，T140 修订）。

为什么单独抽出来：歌词正文是「控件字号 × 1.2」，图片备注现在也要用同样的字号才不
显得比歌词小一号；倍数与算法放两份，迟早会出现「歌词放大了、备注没放大」这种一眼
看得出的不一致。这里只做字体计算，不碰颜色、不写文件、不读配置。
"""
from __future__ import annotations

from PySide6.QtGui import QFont

from .. import typography

BODY_FONT_SCALE = 1.2  # 正文相对控件字号放大 20%（用户嫌原来偏小）


def px_font(base: QFont | None, token: float, *, bold: bool = False) -> QFont:
    """按 `typography` 的基准字号取一份定像素字体（自绘控件都用它，别再写 pt）。"""
    font = QFont(base) if base is not None else QFont()
    font.setPixelSize(typography.font_px(token))
    font.setBold(bool(bold))
    return font


def fixed_px_font(base: QFont | None, px: int, *, bold: bool = False) -> QFont:
    """固定像素字号（播放控制条图标等用户确认不跟着缩放的特例）。"""
    font = QFont(base) if base is not None else QFont()
    font.setPixelSize(max(8, int(px)))
    font.setBold(bool(bold))
    return font


def body_font(base: QFont, *, scale: float = BODY_FONT_SCALE, bold: bool = False) -> QFont:
    """在控件字号基础上按 `scale` 放大，返回新的 `QFont`（不改调用方传进来的那份）。"""
    font = QFont(base)
    font.setBold(bool(bold))
    if font.pixelSize() > 0:
        font.setPixelSize(max(8, round(font.pixelSize() * scale)))
    else:
        font.setPointSizeF(max(7.0, font.pointSizeF() * scale))
    return font
