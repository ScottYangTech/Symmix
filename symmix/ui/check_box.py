"""带对勾的复选框。

为什么需要它：QSS 只能把 `QCheckBox::indicator:checked` 画成一个**填色的方块**，
勾没勾全靠"底色变没变"来分辨 —— 在深色主题里，一个亮方块和一个深方块差别不够
直观（用户反馈："看不出是勾选，只看到一块颜色"）。QSS 没法画折线，
所以这里在样式表画完的指示框上补一笔对勾（见 T34）。
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QStyle,
    QStyleOptionButton,
)

# 对勾颜色：和播放键上的前景色一致（深色勾压在亮强调色上最清楚）。
# 强调色目前都是"亮一档"的柔和色（见 theme.WAVE_PRESETS），深色勾在任何一个上都看得见。
TICK_COLOR = "#0a1410"


class CheckBox(QCheckBox):
    """普通 QCheckBox + 一笔画在指示框里的对勾（颜色随主题，不需要图片资源）。"""

    def indicator_rect(self):
        """指示框在控件坐标系里的矩形（15×15，由 QSS 的 width/height 决定）。"""
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        return self.style().subElementRect(QStyle.SE_CheckBoxIndicator, opt, self)

    def tick_points(self, box) -> list[QPointF]:
        """对勾的三个折点：左下 → 底中 → 右上（按指示框等比缩放，留 22% 边距）。"""
        left, top = box.left(), box.top()
        w, h = box.width(), box.height()
        return [
            QPointF(left + w * 0.26, top + h * 0.52),
            QPointF(left + w * 0.43, top + h * 0.70),
            QPointF(left + w * 0.76, top + h * 0.30),
        ]

    def paintEvent(self, event) -> None:  # noqa: ANN001 - Qt 接口
        # 先让样式表把方框（未勾=描边、已勾=填充）和文字画完，再往里补对勾 / 横杠
        super().paintEvent(event)
        state = self.checkState()
        if state == Qt.Unchecked:
            return
        box = self.indicator_rect()
        if box.width() <= 0 or box.height() <= 0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        pen = QPen(QColor(TICK_COLOR), max(1.5, box.height() * 0.13))
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        if state == Qt.PartiallyChecked:
            # 半选（三态复选框）：一横，不用勾 —— 勾会被读成"已全选"
            y = box.top() + box.height() * 0.5
            painter.drawLine(
                QPointF(box.left() + box.width() * 0.26, y),
                QPointF(box.left() + box.width() * 0.74, y),
            )
        else:
            points = self.tick_points(box)
            painter.drawPolyline(points)
        painter.end()


__all__ = ["CheckBox", "TICK_COLOR"]
