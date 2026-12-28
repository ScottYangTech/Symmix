"""QSS 画不出的那些小箭头：数字框的上下三角、下拉框的下拉三角。

**为什么需要这个模块**：`theme._QSS` 给 `QSpinBox` / `QComboBox` 设了背景 / 边框 / 圆角，
一旦 Qt 接管了它们的外观，就不再画默认箭头（`::up-arrow` / `::down-arrow` 只认
`image: url(...)`，QSS 的 border 拼不出三角形），结果右侧只剩空方块、下拉框看着像
一个普通输入框 —— 用户原话是"那个小箭头看不清楚，能不能让这箭头清楚了"。

修法和 `ui/check_box.py` 画对勾是同一套思路：**QSS 只管填色，图形由 `paintEvent`
补一笔**。这里补的是三角，颜色取 `theme.TEXT`（暗色浅、亮色深，换主题自动跟随），
数字框的按钮底色与分隔线仍由 QSS（`theme._QSS` 里的 `::up-button` / `::down-button`）
负责，两边用同一个宽度常量对齐。

用法：设置窗口里所有数字框 / 下拉框都用这里的类，别直接用 `QSpinBox` / `QComboBox`。
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPolygonF
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QSpinBox,
    QStyle,
    QStyleOptionSpinBox,
)

from .. import theme

# 右侧那一条按钮的宽度，必须和 `theme._QSS` 里 `::up-button { width: 18px }` 一致。
ARROW_BUTTON_W = 18
ARROW_W = 7          # 三角底边
ARROW_H = 4          # 三角高
COMBO_ARROW_X = 13   # 下拉框三角中心距右边缘（要和 QSS 的 padding-right 协调）


def _rect(x, y, w, h):  # noqa: ANN001
    return QRect(int(x), int(y), int(w), int(h))


def _arrow_color(widget) -> QColor:  # noqa: ANN001
    color = QColor(theme.TEXT)
    color.setAlpha(255 if widget.isEnabled() else 110)
    return color


def _triangle(cx: float, cy: float, pointing_up: bool) -> QPolygonF:
    half = ARROW_W / 2.0
    up = QPolygonF([
        QPointF(cx - half, cy + ARROW_H / 2.0),
        QPointF(cx + half, cy + ARROW_H / 2.0),
        QPointF(cx, cy - ARROW_H / 2.0),
    ])
    if pointing_up:
        return up
    return QPolygonF([
        QPointF(cx - half, cy - ARROW_H / 2.0),
        QPointF(cx + half, cy - ARROW_H / 2.0),
        QPointF(cx, cy + ARROW_H / 2.0),
    ])


def _button_rects(widget):  # noqa: ANN001
    """数字框上下两颗按钮的矩形（先问样式，问不到就按 QSS 里的固定宽度算）。"""
    rects = []
    try:
        opt = QStyleOptionSpinBox()
        widget.initStyleOption(opt)
        style = widget.style()
        for control in (QStyle.SC_SpinBoxUp, QStyle.SC_SpinBoxDown):
            rects.append(style.subControlRect(QStyle.CC_SpinBox, opt, control, widget))
    except Exception:      # pragma: no cover - 某些样式不实现，退回几何估算
        rects = []
    if len(rects) != 2 or rects[0].isEmpty() or rects[1].isEmpty():
        width = widget.width()
        height = widget.height()
        half = height // 2
        rects = [
            _rect(width - ARROW_BUTTON_W, 0, ARROW_BUTTON_W, half),
            _rect(width - ARROW_BUTTON_W, half, ARROW_BUTTON_W, height - half),
        ]
    return rects


def paint_arrows(widget) -> None:  # noqa: ANN001
    """在上下按钮中间各补一个三角（`paintEvent` 里 `super()` 之后调用）。"""
    if widget.width() < ARROW_BUTTON_W * 3 or widget.height() < 16:
        return
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(_arrow_color(widget))
    up, down = _button_rects(widget)
    for rect, pointing_up in ((up, True), (down, False)):
        painter.drawPolygon(
            _triangle(rect.center().x() + 0.5, rect.center().y() + 0.5, pointing_up)
        )
    painter.end()


def paint_combo_arrow(widget) -> None:  # noqa: ANN001
    """在下拉框右端补一个向下的三角（`paintEvent` 里 `super()` 之后调用）。"""
    if widget.width() < COMBO_ARROW_X * 3 or widget.height() < 16:
        return
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(_arrow_color(widget))
    painter.drawPolygon(
        _triangle(widget.width() - COMBO_ARROW_X, widget.height() / 2.0, False)
    )
    painter.end()


class SpinBox(QSpinBox):
    """整数数字框：箭头由 `paint_arrows()` 补画（QSS 画不出来）。"""

    def paintEvent(self, event):  # noqa: ANN001, N802
        super().paintEvent(event)
        paint_arrows(self)


class DoubleSpinBox(QDoubleSpinBox):
    """小数数字框（切换间隔这类）—— 同 `SpinBox`。"""

    def paintEvent(self, event):  # noqa: ANN001, N802
        super().paintEvent(event)
        paint_arrows(self)


class ComboBox(QComboBox):
    """下拉框：右侧补一个下三角（否则和普通输入框长得一样，看不出能点开）。"""

    def paintEvent(self, event):  # noqa: ANN001, N802
        super().paintEvent(event)
        paint_combo_arrow(self)
