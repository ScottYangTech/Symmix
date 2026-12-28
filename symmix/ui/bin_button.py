"""标题栏那颗「回收站」：点一下弹出 Windows 自己的回收站（T80）。

为什么要有个按钮：删歌 / 删图都是先送进系统回收站（`symmix/recycle.py`），
可用户删完才发现删错了时，界面上没有任何入口能回到那儿 —— 得自己开资源管理器、
在左边找「回收站」。UI 里给了入口，"能从回收站还原"这句话才真的成立。

为什么**不自己写一个回收站界面**：那等于要记一份账（谁、什么时候、从哪删的、
备份放在哪），还得自己实现还原 / 彻底清空；而系统回收站本来就在那儿，
连用户在资源管理器里删掉的东西也在里面。我们只做"把那个窗口打开"这一件事。

图标为什么自己画、不抠 Windows 的回收站图：那是微软的图形资源（版权在人家手里）。
这里用 `paintEvent` 画一个**通用的垃圾桶**（盖子 + 桶身 + 三条竖纹），
颜色取 `theme.TEXT` / `theme.MUTED`，换主题自动跟随（不变量 19）。
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QToolButton

from .. import theme


class RecycleBinButton(QToolButton):
    """只有图标的小按钮：画一个垃圾桶，点一下打开系统回收站。

    为什么不写文字「回收站」：标题栏那一行已经有「对比 / ⟳ / ⚙ / 暗 / 中 / EN」，
    再加三个汉字会把左上角的曲名挤短（英文 `Recycle bin` 更宽）；
    图标 + tooltip 已经说清了。
    """

    SIDE = 30          # 定宽定高：标题栏那一行是定高的，别让 sizeHint 随字体变
    ICON_BOX = 17.0    # 图标本身占的方形边长（边长 30 的按钮里居中）

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("binButton")
        self.setCursor(Qt.ArrowCursor)
        self.setFixedSize(QSize(self.SIDE, self.SIDE))
        self.setToolTip("打开系统回收站（删掉的音乐 / 图片都能在那里还原）")

    # -------------------------------------------------------------- 画
    def sizeHint(self) -> QSize:      # noqa: N802 - Qt 命名
        return QSize(self.SIDE, self.SIDE)

    def minimumSizeHint(self) -> QSize:   # noqa: N802 - Qt 命名
        return QSize(self.SIDE, self.SIDE)

    def paintEvent(self, event) -> None:   # noqa: ANN001 - Qt 签名
        super().paintEvent(event)          # QSS 的 hover / pressed 底纹先画上
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        color = QColor(theme.MUTED if not self.isEnabled() else theme.TEXT)
        pen = QPen(color, 1.5)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        box = QRectF(0, 0, self.ICON_BOX, self.ICON_BOX)
        box.moveCenter(QRectF(self.rect()).center())
        left, right = box.left(), box.right()
        top, bottom = box.top(), box.bottom()
        cx = box.center().x()

        # 盖子上的提手（一个小环）+ 盖沿
        painter.drawLine(QPointF(cx - 2.6, top), QPointF(cx + 2.6, top))
        painter.drawLine(QPointF(cx - 2.6, top), QPointF(cx - 2.6, top + 1.8))
        painter.drawLine(QPointF(cx + 2.6, top), QPointF(cx + 2.6, top + 1.8))
        painter.drawLine(QPointF(left, top + 1.8), QPointF(right, top + 1.8))

        # 桶身：上宽下窄的梯形
        body_top = top + 3.4
        inset = 1.6
        painter.drawPolygon(
            QPolygonF(
                [
                    QPointF(left + inset, body_top),
                    QPointF(right - inset, body_top),
                    QPointF(right - inset - 1.4, bottom),
                    QPointF(left + inset + 1.4, bottom),
                ]
            )
        )

        # 三条竖纹（垃圾桶侧面的棱）：画短一点，底部留白，看着才不挤
        rib_top = body_top + 2.2
        rib_bottom = bottom - 1.6
        for frac in (0.30, 0.50, 0.70):
            x = left + box.width() * frac
            painter.drawLine(QPointF(x, rib_top), QPointF(x + 0.4, rib_bottom))
        painter.end()
