"""一颗红心：播放列表行尾那颗 ♥ 与图片墙那颗 ♥ **共用同一份画法**（T86 / T87）。

为什么单独抽一个模块：同一件"收藏"现在有两个地方要画 ——
① 播放列表每一行行尾（`playlist_panel._paint_heart`，8pt 的一颗小心）；
② 图片墙底部那排里的收藏按钮（`MainWindow.btn_img_fav`）。
用户提过：左边是红心，右边却写着「♥ 已收藏」两个字，两边的"收藏"长得不一样 ——
"以这个左边的红心为主吧，点上红心就是收藏，不点红心就是不是收藏"。
既然说的都是同一件事，形状 / 颜色 / 空心实心就只在 `heart_path()` / `paint_heart()`
里定义一次，两边都调它；想调大小 / 颜色也只改这一处。

**不用「♥」这个字符**：字体里有没有它、字宽多少、会不会落成方框全靠系统字体，
8pt 的行尾按钮既画不精确、也没法单独控制空心 / 实心两种状态（`heart_path` 的注释里有
更早的判断）。形状是纯几何自己画的，不抄任何图标集。
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QToolButton

from .. import theme

HEART_COLOR = "#e8577a"     # 已收藏的实心红（比删除的橙红更粉一档，两者别混）
HEART_WIDTH = 24            # 图片墙那颗心的固定宽度（QSS 的 12px 字号 + 内边距）
HEART_STROKE = 1.3          # 空心描边的粗细（8pt 的心在 1px 下会显脏）


def heart_path(box: QRectF) -> QPainterPath:
    """一颗红心的轮廓（两个半圆 + 一个尖角，**纯几何自己画**，不抄任何图标集）。

    为什么不用「♥」这个字符：字体里有没有它、字宽多少、会不会落成方框全靠系统字体，
    而且行尾按钮是 8pt，一个字符既画不精确也没法单独控制空心 / 实心两种状态。
    """
    size = max(8.0, min(box.width(), box.height()) * 0.92)
    r = size * 0.26
    cx = box.center().x()
    top = box.center().y() - size * 0.10
    path = QPainterPath()
    path.addEllipse(QPointF(cx - r * 0.95, top - r * 0.30), r, r)
    path.addEllipse(QPointF(cx + r * 0.95, top - r * 0.30), r, r)
    tri = QPainterPath()
    tri.moveTo(cx - r * 1.78, top + r * 0.10)
    tri.lineTo(cx + r * 1.78, top + r * 0.10)
    tri.lineTo(cx, top + r * 2.05)
    tri.closeSubpath()
    return path.united(tri)


def paint_heart(painter: QPainter, box: QRectF, *, filled: bool, hot: bool = False) -> None:
    """在 `box` 里画一颗心：**已收藏 = 实心红，未收藏 = 空心灰描边**（用户点名的交互）。

    用户原话："点击一下即为收藏，图标标亮（显示为红心）；再点击一下红心就消失
    （变为空心），表示取消收藏" —— 所以两种状态必须一眼分得开，
    不能只靠颜色深浅：空心 / 实心是形状差异，色弱也看得出来。
    """
    path = heart_path(box.adjusted(1.5, 1.5, -1.5, -1.5))
    if filled:
        colour = QColor(HEART_COLOR)
        painter.setPen(QPen(colour, 1))
        painter.setBrush(colour.lighter(112) if hot else colour)
        painter.drawPath(path)
    else:
        painter.setPen(QPen(QColor(theme.TEXT) if hot else QColor(theme.MUTED), HEART_STROKE))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)


class HeartButton(QToolButton):
    """图片墙底部那颗收藏按钮：**只画心、不写字**（T87）。

    为什么不再是「♥ 收藏 / ♥ 已收藏」两个文字状态：同一件事在行尾是一颗红心、
    在图片墙是一句话，用户要来回对一遍才敢确认"这是同一个收藏"。
    现在两边同一个形状：空心 = 没收藏，实心红 = 已收藏。

    tooltip 得留着：只有一颗心，读不出点下去是"加进收藏"还是"取消收藏"
    （不变量 21 的例外清单 —— 光看图标读不出后果）。文案由主窗口按状态写。
    """

    WIDTH = HEART_WIDTH

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._on = False
        self.setObjectName("slideFooter")     # 字号 / 高度走 QSS，别在这里写死（T35）
        self.setCheckable(False)
        self.setAutoRaise(True)
        self.setFixedWidth(self.WIDTH)
        # 文字给一个空格（**不写字**，只是让 Qt 走"有文字的按钮"那条尺寸分支）：
        # 完全空文字的 QToolButton 实测高 25px，旁边几颗文字按钮是 21px ——
        # 这一颗会把整排按钮顶高 4px，心也看着偏上。一个空格就对齐了。
        self.setText(" ")

    # -------------------------------------------------------- 对外
    def set_on(self, on: bool) -> None:
        """设置"眼前这张图收没收"（只改画法，不碰收藏清单 —— 那是主窗口的事）。"""
        on = bool(on)
        if on != self._on:
            self._on = on
            self.update()

    def is_on(self) -> bool:
        return bool(self._on)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        return QSize(self.WIDTH, super().sizeHint().height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        return self.sizeHint()

    # -------------------------------------------------------- 绘制
    def paintEvent(self, event) -> None:  # noqa: ANN001
        # 先让 QSS 把按钮底子画完（悬停 / 按下的底纹都在那儿），再把心补上去
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        if not self.isEnabled():
            painter.setOpacity(0.35)        # 墙上没图时置灰，别让它看着还能点
        paint_heart(painter, QRectF(self.rect()), filled=self._on,
                    hot=self.underMouse() and self.isEnabled())
