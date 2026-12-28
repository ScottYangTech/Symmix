"""左侧播放列表面板。"""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QStyle,
    QStyledItemDelegate,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import favorites as fav_store
from .. import theme
from .. import typography
from ..playlist import (
    SORT_DEFAULT,
    Playlist,
    parse_sort_choice,
    sort_choice_key,
    sort_choices,
    sort_label,
)
from . import i18n
from .arrow_widgets import ComboBox
from . import text_style
from . import lyrics_status as lyric_status
from .heart import HEART_COLOR, heart_path, paint_heart  # heart_path 只是保留旧名字（原在本模块）
from .i18n import tr, trf

ROLE_SUB = Qt.UserRole + 1
ROLE_DUR = Qt.UserRole + 2
ROLE_INDEX = Qt.UserRole + 3
ROLE_FAV = Qt.UserRole + 4          # 这一行是不是「收藏」（决定行尾那颗心是实心还是空心）
ROLE_LYRIC = Qt.UserRole + 5        # 歌词状态图标（external / generated / edited / instrumental / failed / analyzing / queued）
ROLE_KEY = Qt.UserRole + 6          # `favorites.path_key(path)`，状态图标按它找状态

# 行尾四个操作按钮（收藏 / 打开目录 / 移动文件 / 删除）。画在行右端、由委托统一绘制，
# 绘制与命中测试共用同一组函数，保证"画在哪儿就能点到哪儿"。
# 三条带文字的按钮（"打开目录 / 移动 / 删除"）不用符号：符号要猜，文字不用猜。
# 第一个按钮必须写**动宾**「打开目录」而不是光秃秃的名词「目录」：名词读不出
# "点一下会发生什么"，用户会以为它是"当前目录"之类的状态显示（用户原话：
# "「目录」这个问题还是未解决"）。文字越长按钮越宽，所以宽度一律按字体量
# （`action_button_widths()`），见 T36。
ACTION_BUTTON_W = 38         # 两字按钮的**最小**宽度（四字 / 英文按文字量出来再放宽）
ACTION_BUTTON_H = 24
ACTION_TEXT_PAD = 16         # 文字左右内边距合计
ACTION_FONT_TOKEN = typography.FONT_ACTION   # 行尾按钮字号（绘制与量宽共用，语义基准值）
ROW_BUTTON_MARGIN = 8        # 最右边那个按钮与行右边缘的距离
ACTION_BUTTON_GAP = 4        # 「打开目录」与「移动」之间
# 删除是不可逆操作：和左边几个按钮拉开距离，鼠标连点两下也不会误删
ACTION_DELETE_GAP = 16
ACTION_TEXTS = {"dir": "打开目录", "move": "移动", "del": "删除"}
DELETE_COLOR = "#e0665c"     # 删除按钮的高亮色（红色系只给它和收藏的心）
# 「♥」收藏按钮：只有一颗心、没有文字，所以宽度按图标给一个固定口径
# （它不参与 `ACTION_TEXTS` 的量宽 —— 那不是字）。
# 为什么用**图标**而不是「收藏」两个字：这一列已经有三个文字按钮了，再加两个汉字
# 等于把曲名再挤窄一截；红心是全世界都认的那个意思，用户原话"一目了然"。
ACTION_FAV_W = 22
ACTION_FAV_GAP = 6           # 心 与「打开目录」之间（比文字按钮之间松一点，它没有底框）
# 歌词状态图标：在 ♥ 左边固定占一个**不可点击**的槽。空状态也留着这段宽度，
# 这样同一屏里所有行的曲名 / 时长右边界对齐，不会因为某首有歌词就忽宽忽窄。
ACTION_LYRICS_W = 18
ACTION_LYRICS_GAP = 2        # 状态图标与 ♥ 之间（它是说明，不是按钮，贴近一点不碍事）
# 收藏的红心：色号只有 `heart.HEART_COLOR` 一处定义（图片墙底部那颗收藏按钮画的是同一颗心，
# 用户要求两边"收藏"长得一模一样，T87）。这里保留旧名字，外部脚本 / 测试还在用。
FAV_COLOR = HEART_COLOR

# 单行曲目的高度（两行文字：标题 + 目录）。`compact_height()` 全靠它算"露几行要多少高"
ROW_HEIGHT = 44


def _tint(base: str, alpha: int) -> QColor:
    """本色 + 透明度 -> QColor（悬停底纹走 `theme.LINE`，亮色主题下自动从白变黑）。"""
    col = QColor(base)
    col.setAlpha(alpha)
    return col


def action_font(base: QFont | None = None) -> QFont:
    """行尾按钮的字体（8pt）。

    绘制和"量宽"必须用同一个字体：只给画笔设小字号、却拿界面默认字体去算宽度，
    中文「打开目录」就会量小一截，画出来还是被裁（T36）。
    """
    if base is None:
        # 没有 QApplication 时 `QApplication.font()` 会打警告并拖垮进程，退回默认字体
        app = QApplication.instance()
        base = QApplication.font() if app is not None else QFont()
    return text_style.px_font(base, ACTION_FONT_TOKEN)


def action_button_widths(base_font: QFont | None = None) -> dict[str, float]:
    """每颗按钮要多宽：按**当前语言**的文字量出来（不小于 `ACTION_BUTTON_W`）。

    为什么不能写死一个宽度：中文「打开目录」是四个字，英文 "Open folder" 也不短，
    写死 38px 只能装两个字，剩下半截直接被裁掉 —— 用户看到的正是"目录"那样
    表意不明、或者文字被切一半的按钮（T35 / T36）。

    注意：没有 QApplication 的纯逻辑测试里**不能**碰字体库（`QFontMetrics` 会
    直接把进程带走），所以那种情况下退回最小宽度，只保证几何账成立。
    """
    if base_font is None and QApplication.instance() is None:
        widths = {key: float(ACTION_BUTTON_W) for key in ACTION_TEXTS}
        widths["fav"] = float(ACTION_FAV_W)
        return widths
    metrics = QFontMetrics(action_font(base_font))
    widths = {
        key: max(
            ACTION_BUTTON_W, float(metrics.horizontalAdvance(tr(text)) + ACTION_TEXT_PAD)
        )
        for key, text in ACTION_TEXTS.items()
    }
    # 「♥」没有文字，宽度是固定的图标口径（绘制与命中测试必须拿到同一个数）
    widths["fav"] = float(ACTION_FAV_W)
    return widths


def action_button_rects(
    rect, *, move_enabled: bool, widths: dict[str, float] | None = None
) -> dict[str, QRectF]:
    """某一行行尾几颗按钮的矩形（行矩形右端，垂直居中，从右往左排）。

    rect 用 QRectF / QRect 都行；委托绘制和鼠标命中测试共用这一个函数。
    返回的字典里一定有 "fav" / "dir" / "del"，开了「移动文件」才有 "move"。
    `widths` 由调用方传（绘制时按画笔字体量，命中测试按列表字体量），
    不传就按当前界面字体现量一份。
    """
    widths = widths or action_button_widths()
    fav_w = float(widths.get("fav", ACTION_FAV_W))
    top = rect.top() + (rect.height() - ACTION_BUTTON_H) / 2.0
    left = rect.right() - ROW_BUTTON_MARGIN - widths["del"]
    rects = {"del": QRectF(left, top, widths["del"], ACTION_BUTTON_H)}
    left -= ACTION_DELETE_GAP
    if move_enabled:
        left -= widths["move"]
        rects["move"] = QRectF(left, top, widths["move"], ACTION_BUTTON_H)
        left -= ACTION_BUTTON_GAP
    left -= widths["dir"]
    rects["dir"] = QRectF(left, top, widths["dir"], ACTION_BUTTON_H)
    left -= ACTION_FAV_GAP
    left -= fav_w
    rects["fav"] = QRectF(left, top, fav_w, ACTION_BUTTON_H)
    return rects


def action_buttons_width(*, move_enabled: bool, widths: dict[str, float] | None = None) -> float:
    """行尾按钮 + 歌词状态图标一共占多宽（标题 / 时长要给它们让位）。"""
    widths = widths or action_button_widths()
    width = (
        widths["dir"] + widths["del"] + ROW_BUTTON_MARGIN + ACTION_DELETE_GAP
        + float(widths.get("fav", ACTION_FAV_W)) + ACTION_FAV_GAP
        + ACTION_LYRICS_W + ACTION_LYRICS_GAP
    )
    if move_enabled:
        width += widths["move"] + ACTION_BUTTON_GAP
    return width


def lyric_status_rect(rect, *, move_enabled: bool, widths: dict[str, float] | None = None) -> QRectF:
    """行尾歌词状态图标的矩形：在 ♥ 左边，**不参与点击命中测试**。

    它不放进 `action_button_rects()` 的返回字典里 —— 那个字典只放能点的动作，
    `TrackList._action_at()` 直接遍历它做命中测试；把说明图标混进去会变成
    “点一下没反应”的假按钮。绘制 / 命中测试两边仍用同一份 `rects["fav"]` 做基准。
    """
    rects = action_button_rects(rect, move_enabled=move_enabled, widths=widths)
    fav = rects["fav"]
    return QRectF(
        fav.left() - ACTION_LYRICS_GAP - ACTION_LYRICS_W,
        fav.top(),
        ACTION_LYRICS_W,
        fav.height(),
    )


def move_button_rect(rect) -> QRectF:
    """「移动文件」按钮的矩形（老名字，老脚本/老测试还在用）。"""
    return action_button_rects(rect, move_enabled=True)["move"]


class TrackDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index) -> QSize:  # noqa: ANN001
        return QSize(80, ROW_HEIGHT)

    def paint(self, painter: QPainter, option, index) -> None:  # noqa: ANN001
        painter.save()
        rect = option.rect
        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)
        playing = bool(index.data(Qt.UserRole))
        # 强调色随「界面强调色」配置走：选中底纹、正在播放的竖条、行尾按钮都用它
        accent = QColor(getattr(option.widget, "accent_color", theme.ACCENT))

        if selected or hovered:
            painter.setPen(Qt.NoPen)
            if selected:
                shade = QColor(accent)
                shade.setAlpha(38)
                painter.setBrush(shade)
            else:
                painter.setBrush(_tint(theme.LINE, 12))
            painter.drawRoundedRect(rect.adjusted(2, 1, -2, -1), 7, 7)

        if playing:
            painter.setPen(Qt.NoPen)
            painter.setBrush(accent)
            painter.drawRoundedRect(QRectF(rect.left() + 4, rect.top() + 12, 3, 16), 1.5, 1.5)

        title = index.data(Qt.DisplayRole) or ""
        sub = index.data(ROLE_SUB) or ""
        dur = index.data(ROLE_DUR) or ""
        lyric_kind = str(index.data(ROLE_LYRIC) or "")

        view = option.widget
        move_on = bool(getattr(view, "move_enabled", False))
        hot = getattr(view, "_hover", None)
        hot_action = hot[1] if hot is not None and hot[0] == index else None
        # 按钮占一条竖直带：标题/副标题可用宽度、时长位置都要让出来。
        # 宽度按**画笔字体**量（和下面真正绘制时用的是同一个字体），
        # 语言切换后文字变长，这里会自动跟着变宽，不会被裁（T36）。
        widths = action_button_widths(option.font)
        reserve = action_buttons_width(move_enabled=move_on, widths=widths) + 6

        title_font = text_style.px_font(
            option.font, typography.FONT_LIST_TITLE, bold=playing
        )
        sub_font = text_style.px_font(option.font, typography.FONT_LIST_SUB)

        avail = max(40, rect.width() - 130 - reserve)
        painter.setFont(title_font)
        painter.setPen(QPen(QColor(accent) if playing else QColor(theme.TEXT)))
        metrics = QFontMetrics(title_font)
        painter.drawText(
            QRectF(rect.left() + 14, rect.top() + 3, avail, 20),
            Qt.AlignLeft | Qt.AlignVCenter,
            metrics.elidedText(title, Qt.ElideRight, avail),
        )

        if sub:
            painter.setFont(sub_font)
            painter.setPen(QPen(QColor(theme.MUTED)))
            sub_metrics = QFontMetrics(sub_font)
            painter.drawText(
                QRectF(rect.left() + 14, rect.top() + 22, avail, 16),
                Qt.AlignLeft | Qt.AlignVCenter,
                sub_metrics.elidedText(sub, Qt.ElideRight, avail),
            )

        if dur:
            painter.setFont(sub_font)
            painter.setPen(QPen(QColor(theme.MUTED)))
            painter.drawText(
                QRectF(rect.right() - 68 - reserve, rect.top(), 56, rect.height()),
                Qt.AlignRight | Qt.AlignVCenter,
                dur,
            )

        _paint_action_buttons(
            painter, rect, move_enabled=move_on, hot=hot_action, accent=accent,
            widths=widths, fav=bool(index.data(ROLE_FAV)), lyric=lyric_kind,
        )
        painter.restore()


def _paint_one_button(
    painter: QPainter, box: QRectF, text: str, *, hot: bool, base: QColor, danger: bool = False
) -> None:
    """画一个小圆角按钮（文字居中）：行尾三个操作共用一份画法。

    `danger=True`（就是「删除」）时文字一直是红色调 —— 它不可逆，必须一眼看得出来，
    不能只有鼠标悬停时才变色。
    """
    if hot:
        painter.setPen(QPen(QColor(base), 1))
        painter.setBrush(QColor(base.red(), base.green(), base.blue(), 44))
    else:
        painter.setPen(QPen(QColor(theme.MUTED), 1))
        painter.setBrush(QColor(base.red(), base.green(), base.blue(), 14))
    painter.drawRoundedRect(box, 5, 5)
    painter.setPen(QPen(QColor(base) if (hot or danger) else QColor(theme.TEXT)))
    painter.drawText(box, Qt.AlignCenter, tr(text))


def _paint_heart(painter: QPainter, box: QRectF, *, filled: bool, hot: bool) -> None:
    """行尾那颗 ♥：**已收藏 = 实心红心，未收藏 = 空心灰描边**（用户点名的交互）。

    形状 / 颜色都交给 `heart.paint_heart()` —— 图片墙底部那颗收藏按钮画的是同一颗心，
    两处必须是同一份画法（T87）。这里只负责行尾特有的那层悬停底纹。
    """
    if hot:
        painter.setPen(Qt.NoPen)
        painter.setBrush(_tint(theme.LINE, 12))
        painter.drawRoundedRect(box.adjusted(1, 2, -1, -2), 5, 5)
    paint_heart(painter, box, filled=filled, hot=hot)


def _paint_action_buttons(
    painter: QPainter, rect, *, move_enabled: bool, hot, accent: QColor,
    widths: dict[str, float] | None = None, fav: bool = False, lyric: str = "",
) -> None:
    """行尾几颗小按钮：歌词状态图标 / ♥ / 打开目录 / 移动文件 / 删除。

    状态图标在 ♥ 左边，只说明“这首歌的歌词是哪一种”，**不接点击**（见 `lyric_status_rect`）。
    删除用红字（`DELETE_COLOR`）标出来：它不可逆，和这些"只是挪个位置 /
    改个标记"的操作在视觉上必须区分开。收藏那颗心是唯一一个**图标按钮**
    （空心 / 实心就是一目了然的那件事，见 `_paint_heart`）。
    """
    rects = action_button_rects(rect, move_enabled=move_enabled, widths=widths)
    painter.setFont(action_font(painter.font()))
    status_box = lyric_status_rect(rect, move_enabled=move_enabled, widths=widths)
    lyric_status.paint_status(painter, status_box, lyric, accent)
    for name, box in rects.items():
        if name == "fav":
            _paint_heart(painter, box, filled=fav, hot=hot == "fav")
            continue
        is_del = name == "del"
        base = QColor(DELETE_COLOR) if is_del else QColor(accent)
        _paint_one_button(
            painter, box, ACTION_TEXTS[name], hot=hot == name, base=base, danger=is_del
        )


def _paint_move_button(painter: QPainter, rect, *, hot: bool) -> None:
    """只画「移动文件」一个按钮（老接口，外部脚本可能还在用）。"""
    painter.setFont(action_font(painter.font()))
    _paint_one_button(painter, move_button_rect(rect), "移动", hot=hot,
                      base=QColor(theme.ACCENT))


class TrackList(QListWidget):
    """曲目列表：每行右端三个按钮（打开目录 / 移动文件 / 删除）。

    为什么不再吃 `Delete` 键：Delete 在这里的语义一直是"删掉当前选中项"，
    但用户真正想删的往往不是"选中的那首"（点一下行就换了选中项），一不小心
    就把别的曲目连文件一起删了。改成**每行各自一个「删除」按钮**，删哪首点哪行，
    看得见、点得准。Delete 键现在**整台程序里什么都不删**（T81：图片墙上也取消了，
    误触一次就少一张照片）。按钮点击统一翻成信号，真正的文件操作仍由主窗口执行。
    """

    dirRequested = Signal(int)         # 参数是 playlist.tracks 里的索引
    moveRequested = Signal(int)        # 参数同上
    deleteRequested = Signal(int)      # 参数同上
    favoriteRequested = Signal(int)    # 点行尾那颗 ♥（收藏 / 取消收藏），参数同上
    contextMenuRequested = Signal(int, object)   # 右键某一行（-1 = 空白处），参数 = (索引, 全局坐标)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.move_enabled = False      # 由 PlaylistPanel.set_move_enabled 控制
        self.accent_color = theme.ACCENT   # 行尾按钮的主色（跟界面强调色走）
        self._hover = None             # (QModelIndex, 动作名)：鼠标正压在哪个按钮上
        # 列表空的时候在中间写的一句话（空库引导 / 搜索无结果）。刻意**画在列表里**，
        # 不用额外 QLabel 占一行：那样会把「对比」模式算好的高度账挤出一条缝（T23）。
        self._empty_text = ""
        # 不按键也要收到 mouseMoveEvent，才能把行尾按钮的鼠标指针换成小手
        self.setMouseTracking(True)

    def set_empty_text(self, text: str) -> None:
        """设置"列表空着时中间那句话"（空串 = 什么都不画）。"""
        text = text or ""
        if text == self._empty_text:
            return
        self._empty_text = text
        self.viewport().update()

    @property
    def empty_text(self) -> str:
        return self._empty_text

    def has_visible_rows(self) -> bool:
        """有没有真的露出来的行（被搜索过滤掉的不算）。"""
        return any(not self.item(row).isHidden() for row in range(self.count()))

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        """空列表时在中间画一句引导（"把音乐文件夹拖到左半边…"）。

        为什么要画：一片空白的播放列表什么也不说，第一次打开程序的用户既看不出
        "是没加目录"还是"目录里没歌"，也不知道接下来该干什么 —— 用户只能去翻文档。
        """
        super().paintEvent(event)
        if not self._empty_text or self.has_visible_rows():
            return
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.setPen(QPen(QColor(theme.MUTED)))
        font = text_style.px_font(self.font(), typography.FONT_EMPTY_HINT)
        painter.setFont(font)
        box = self.viewport().rect().adjusted(18, 12, -18, -12)
        painter.drawText(
            box,
            int(Qt.AlignCenter) | int(Qt.TextWordWrap),
            self._empty_text,
        )
        painter.end()

    def set_accent(self, color) -> None:
        """换行尾按钮的主色（播放键 / 音量条用的是同一个强调色）。"""
        col = QColor(color) if color is not None else QColor(theme.ACCENT)
        if not col.isValid():
            col = QColor(theme.ACCENT)
        self.accent_color = col.name()
        self.viewport().update()

    def set_move_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self.move_enabled == enabled:
            return
        self.move_enabled = enabled
        self._hover = None
        self.viewport().setCursor(Qt.ArrowCursor)
        self.viewport().update()

    def reset_hover(self) -> None:
        """列表内容重建后，旧的悬停索引就失效了，清掉免得高亮错行。"""
        self._hover = None
        self.viewport().setCursor(Qt.ArrowCursor)

    # ---------------- 鼠标：行尾按钮的命中测试
    def _action_at(self, pos):  # noqa: ANN001, ANN202
        """pos 处是哪个行尾按钮？是就返回 (QModelIndex, 动作名)。"""
        index = self.indexAt(pos.toPoint())
        if not index.isValid():
            return None
        rects = action_button_rects(
            self.visualRect(index),
            move_enabled=self.move_enabled,
            # 命中测试用的宽度必须和绘制时一致，否则"看得见却点不到"（T36）
            widths=action_button_widths(self.font()),
        )
        for name, box in rects.items():
            if box.contains(pos):
                return index, name
        return None

    def _emit_action(self, action: str, index) -> None:  # noqa: ANN001
        target = index.data(ROLE_INDEX)
        if not isinstance(target, int):
            return
        signal = {
            "fav": self.favoriteRequested,
            "dir": self.dirRequested,
            "move": self.moveRequested,
            "del": self.deleteRequested,
        }[action]
        signal.emit(target)

    def mousePressEvent(self, event) -> None:  # noqa: ANN001
        if event.button() == Qt.LeftButton:
            hit = self._action_at(event.position())
            if hit is not None:
                index, action = hit
                event.accept()
                self.setCurrentIndex(index)
                self._emit_action(action, index)
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: ANN001
        super().mouseMoveEvent(event)
        hit = self._action_at(event.position())
        self.viewport().setCursor(Qt.PointingHandCursor if hit is not None else Qt.ArrowCursor)
        if hit != self._hover:
            self._hover = hit
            self.viewport().update()

    def leaveEvent(self, event) -> None:  # noqa: ANN001
        if self._hover is not None:
            self._hover = None
            self.viewport().update()
        super().leaveEvent(event)

    def contextMenuEvent(self, event) -> None:  # noqa: ANN001
        """右键：把"哪一行 / 在哪儿"交给主窗口拼菜单（面板自己不知道歌单清单）。

        右键落在没选中的行上时先把选中改成那一行（常见列表行为）；已经多选了的
        那些行则原样保留，这样"加入歌单"一次能加好几首。
        """
        pos = event.pos()
        index = self.indexAt(pos)
        target = -1
        if index.isValid():
            item = self.item(index.row())
            if item is not None and not item.isSelected():
                self.clearSelection()
                self.setCurrentItem(item)
                item.setSelected(True)
            value = item.data(ROLE_INDEX) if item is not None else None
            target = value if isinstance(value, int) else -1
        self.contextMenuRequested.emit(target, event.globalPos())
        event.accept()


class PlaylistPanel(QWidget):
    trackActivated = Signal(int)
    deleteRequested = Signal(int)      # 点行尾「删除」按钮，参数是 playlist.tracks 里的索引
    moveRequested = Signal(int)        # 点行尾「移动」按钮，参数同上
    dirRequested = Signal(int)         # 点行尾「打开目录」按钮，参数同上
    favoriteRequested = Signal(int)    # 点行尾那颗 ♥，参数同上
    favoritesToggled = Signal(bool)    # 标题栏那颗收藏开关：参数 = 用户想要的状态（True = 只看收藏）
    favoritesChosen = Signal()         # 「播放歌单 ▾」菜单最上面那条「我的收藏」
    playlistChosen = Signal(str)       # 搜索框右侧「播放歌单 ▾」里选中某张歌单
    playlistsCreateRequested = Signal()   # 下拉菜单里的「新建歌单…」
    playlistsManageRequested = Signal()   # 下拉菜单里的「维护歌单…」
    sortChanged = Signal(str, bool)    # 主列表排序方式 + 是否倒序（自建歌单视图不使用）
    contextMenuRequested = Signal(int, object)   # 右键曲目行（主窗口拼"加入歌单 / 创建歌单"菜单）

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("panel")
        self._playlist: Playlist | None = None
        self._compact = False           # 对比模式：只露 2 行
        self._compact_rows = 2
        self._empty_hint = ""           # 列表空着时中间那句话（主窗口按"为什么空"推进来）
        # 「我的收藏」视图（T86）：True = 只显示收藏的曲目。
        # 集合本身由主窗口换（`playlist.set_tracks()`），这里只管"标题写什么、
        # 那颗 ♥ 是实心还是空心"——控件不碰文件，也不读 favorites.json。
        self._favorites_only = False
        self._favorite_keys: set[str] = set()
        # 当前正在看的自建歌单名（空串 = 不在歌单视图）。标题 / 两颗按钮的底纹都看它。
        self._playlist_name = ""
        # 下拉菜单里的歌单（`[{id, name, tracks}]`）与当前选中的 id，由主窗口推进来。
        self._playlist_items: list[dict] = []
        self._active_playlist_id = ""
        # 歌词状态图标（`path_key -> external / generated / edited / ...`）。
        # 由主窗口从 `LyricsStore` 推过来；面板自己不读歌词表、不碰文件。
        self._lyric_statuses: dict[str, str] = {}
        # “正在识别”的转圈图标要靠时间动起来：只在真有这种行时每 100ms 刷一次
        # 视口（只重画可见行），没有就停表，不白占 CPU。
        self._spin_timer = QTimer(self)
        self._spin_timer.setInterval(100)
        self._spin_timer.timeout.connect(self._spin_step)

        layout = QVBoxLayout(self)
        # 底部只留 6px：说明行是左列最后一项，贴着窗口底部才能和图片墙那排按钮
        # 排在同一水平线上（T48；原来是 10px，看着比右边按钮行高一截）。
        layout.setContentsMargins(12, 10, 12, 6)
        layout.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(8)
        title = QLabel("播放列表")
        title.setObjectName("sectionTitle")
        self._title = title
        # 收藏筛选拆成两颗固定按钮（T140 修订）：只听收藏 / 播放全部。
        # 原来一颗按钮同时管两件事（点一下切过去、文字随之改成「播放全部」再点回来），
        # 用户要求拆开，和图片侧的「只看备注 / 只看收藏 / 显示全部」左右对齐：
        # 每颗只管一件事，当前生效的那颗亮起「整曲波形色」（`accentToggle` + `:checked`，
        # 实心整曲波形色 + 深墨字；跟 `viz_color_bar` 随机换色一起动，不跟歌词 / 强调色走，T141）。
        # tooltip 必须留着（不变量 21 的例外清单）：光看几个字读不出筛选开关。
        # 它们只切视图，不改任何文件（真正的清单是 favorites.json 那份路径白名单）。
        self.btn_favorites = QToolButton()
        self.btn_favorites.setObjectName("headerToggle")
        self.btn_favorites.setProperty("accentToggle", "true")
        self.btn_favorites.setCheckable(True)
        self.btn_favorites.clicked.connect(self._on_favorites_only_clicked)
        self.btn_show_all = QToolButton()
        self.btn_show_all.setObjectName("headerToggle")
        self.btn_show_all.setProperty("accentToggle", "true")
        self.btn_show_all.setCheckable(True)
        self.btn_show_all.clicked.connect(self._on_show_all_clicked)
        self._update_favorites_button()
        self._count = QLabel("0 首")
        self._count.setObjectName("timeLabel")
        header.addWidget(title)
        header.addSpacing(4)
        header.addWidget(self.btn_favorites)
        header.addWidget(self.btn_show_all)
        header.addStretch(1)
        header.addWidget(self._count)
        layout.addLayout(header)

        self._filter = QLineEdit()
        self._filter.setPlaceholderText("搜索标题 / 艺术家 / 唱片集 / 流派 / 年份 / 路径…")
        self._filter.setClearButtonEnabled(True)
        self._filter.textChanged.connect(self._apply_filter)
        # 搜索框右边那颗「播放歌单 ▾」：自建歌单的入口（下拉里是歌单 + 新建 / 维护）。
        # 放在这一排而不是标题行：980 窄窗口的标题行已经挤满（T35 / T18 / T23）。
        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        search_row.addWidget(self._filter, 1)
        self.sort_combo = ComboBox()
        self.sort_combo.setToolTip(
            "主列表排序（↑ 正序 / ↓ 倒序）：只改变列表显示顺序，不改文件，也不改自建歌单的自定义顺序"
        )
        for mode, descending in sort_choices():
            self.sort_combo.addItem(
                sort_label(mode, descending),
                sort_choice_key(mode, descending),
            )
        self.sort_combo.setCurrentIndex(0)
        self.sort_combo.currentIndexChanged.connect(self._on_sort_changed)
        search_row.addWidget(self.sort_combo, 0)
        self.btn_playlists = QToolButton()
        self.btn_playlists.setObjectName("headerToggle")
        self.btn_playlists.setProperty("accentToggle", "true")
        self.btn_playlists.setProperty("active", "false")
        self.btn_playlists.setText("播放歌单 ▾")
        self.btn_playlists.setToolTip("打开歌单菜单：播放一张歌单，或新建 / 维护歌单")
        self._playlist_menu = QMenu(self.btn_playlists)
        self.btn_playlists.setMenu(self._playlist_menu)
        self.btn_playlists.setPopupMode(QToolButton.InstantPopup)
        self._rebuild_playlist_menu()
        search_row.addWidget(self.btn_playlists, 0)
        layout.addLayout(search_row)

        self._list = TrackList()
        self._list.setItemDelegate(TrackDelegate(self._list))
        self._list.setUniformItemSizes(True)
        self._list.setMouseTracking(True)
        # 多选（Ctrl / Shift + 单击）：右键菜单里的「加入歌单」要能一次加好几首。
        # 单点一行仍然是单选（Qt 自带的 ExtendedSelection 行为），原有双击播放 / 行尾按钮不变。
        self._list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._list.itemDoubleClicked.connect(self._on_activated)
        self._list.itemActivated.connect(self._on_activated)
        self._list.deleteRequested.connect(self.deleteRequested)
        self._list.moveRequested.connect(self.moveRequested)
        self._list.dirRequested.connect(self.dirRequested)
        self._list.favoriteRequested.connect(self.favoriteRequested)
        self._list.contextMenuRequested.connect(self.contextMenuRequested)
        layout.addWidget(self._list, 1)
        # 不再有常驻的「点行尾『打开目录』…」说明行：按钮上都写着字，
        # 这行字只会长期占高度、看着碍眼（用户明确要求去掉）。

    # ---------------- 收藏视图（T86 / T140 修订）
    def _on_favorites_only_clicked(self) -> None:
        """点「只听收藏」：切到收藏视图（换集合是主窗口的事）。"""
        self.favoritesToggled.emit(True)

    def _on_show_all_clicked(self) -> None:
        """点「播放全部」：回到完整列表。"""
        self.favoritesToggled.emit(False)

    def set_favorites_mode(self, on: bool, playlist_name: str = "") -> None:
        """同步"现在看的是哪一套"的外观（集合由主窗口换好再 refresh）。

        两件事一起更新：标题（播放列表（收藏）/（全部）/（歌单名））和两颗按钮的高亮底纹。
        `playlist_name` 非空 = 当前是自建歌单视图：两颗按钮都不亮底纹（两种视图都不是）。
        """
        on = bool(on) and not playlist_name
        self._favorites_only = on
        self._playlist_name = str(playlist_name or "")
        # 自建歌单保持用户亲手拖动出来的顺序：排序下拉框在歌单视图里禁用（值不丢）。
        if hasattr(self, "sort_combo"):
            self.sort_combo.setEnabled(not bool(self._playlist_name))
        self._update_favorites_button()
        self._update_playlists_button()
        self._update_title()

    def set_sort_mode(self, mode: str, descending: bool = False) -> None:
        """把配置里的主列表排序方式和方向回填到下拉框（不触发写配置）。"""
        if not hasattr(self, "sort_combo"):
            return
        index = self.sort_combo.findData(sort_choice_key(mode, descending))
        if index < 0:
            index = self.sort_combo.findData(sort_choice_key(SORT_DEFAULT, False))
        if index < 0:
            index = 0
        blocked = self.sort_combo.blockSignals(True)
        self.sort_combo.setCurrentIndex(index)
        self.sort_combo.blockSignals(blocked)

    def sort_mode(self) -> str:
        if not hasattr(self, "sort_combo"):
            return SORT_DEFAULT
        return parse_sort_choice(self.sort_combo.currentData())[0]

    def sort_desc(self) -> bool:
        if not hasattr(self, "sort_combo"):
            return False
        return parse_sort_choice(self.sort_combo.currentData())[1]

    def _on_sort_changed(self, _index: int = -1) -> None:
        if self._playlist_name:
            return
        self.sortChanged.emit(self.sort_mode(), self.sort_desc())

    def playlist_view_name(self) -> str:
        return self._playlist_name

    # ---------------- 自建歌单下拉（搜索框右侧）
    def set_playlists(self, playlists, active_id: str = "") -> None:
        """主窗口把歌单清单与当前选中项推过来（菜单每次重建，语言切换也跟着变）。

        `tracks` 是**当前曲库能播的**路径（主窗口已按当前音乐目录过滤），
        `total_count` 是歌单原始记录数：用来区分「真的空歌单」和「歌都在当前
        音乐目录之外」—— 后者不能写成「（空）」，也不能让用户点进去发现 0 首（T156）。
        """
        items = []
        for item in (playlists or []):
            if not isinstance(item, dict):
                continue
            tracks = list(item.get("tracks") or [])
            total = item.get("total_count")
            try:
                total_count = int(total) if total is not None else len(tracks)
            except (TypeError, ValueError):
                total_count = len(tracks)
            items.append({
                "id": str(item.get("id") or ""),
                "name": str(item.get("name") or ""),
                "tracks": tracks,
                "total_count": max(total_count, len(tracks)),
            })
        self._playlist_items = items
        self._active_playlist_id = str(active_id or "")
        self._rebuild_playlist_menu()
        self._update_playlists_button()

    def _rebuild_playlist_menu(self) -> None:
        menu = self._playlist_menu
        menu.clear()
        # 收藏是「缺省的隐含歌单」，永远排在最上面（用户点名）：它不是自建歌单，
        # 不能重命名 / 删除，但可以像歌单一样一键切过去。
        fav = menu.addAction(tr("我的收藏"))
        fav.setCheckable(True)
        fav.setChecked(bool(self._favorites_only and not self._playlist_name))
        fav.triggered.connect(lambda _checked=False: self.favoritesChosen.emit())
        menu.addSeparator()
        if not self._playlist_items:
            empty = menu.addAction(tr("还没有歌单"))
            empty.setEnabled(False)
        else:
            for item in self._playlist_items:
                name = item["name"]
                count = len(item["tracks"])
                total = int(item.get("total_count", count))
                if count:
                    label = trf("{name}（{count} 首）", name=name, count=count)
                elif total:
                    label = trf("{name}（当前没有可播的歌曲）", name=name)
                else:
                    label = trf("{name}（空）", name=name)
                act = menu.addAction(label)
                act.setCheckable(True)
                act.setChecked(item["id"] == self._active_playlist_id)
                act.setEnabled(count > 0)      # 空歌单 / 当前没有可播曲目的歌单没得播，灰着（维护里还能选它加歌）
                pid = item["id"]
                act.triggered.connect(
                    lambda _checked=False, target=pid: self.playlistChosen.emit(target)
                )
        menu.addSeparator()
        act_new = menu.addAction(tr("新建歌单…"))
        act_new.triggered.connect(lambda _checked=False: self.playlistsCreateRequested.emit())
        act_manage = menu.addAction(tr("维护歌单…"))
        act_manage.triggered.connect(lambda _checked=False: self.playlistsManageRequested.emit())

    def _update_playlists_button(self) -> None:
        self.btn_playlists.setText(tr("播放歌单 ▾"))
        self.btn_playlists.setToolTip(tr("打开歌单菜单：播放一张歌单，或新建 / 维护歌单"))
        # 现在正停在某张歌单视图里时，让这颗按钮和另外两颗一样亮起整曲波形色（T141）。
        active = "true" if (self._playlist_name or self._active_playlist_id) else "false"
        if self.btn_playlists.property("active") != active:
            self.btn_playlists.setProperty("active", active)
            style = self.btn_playlists.style()
            style.unpolish(self.btn_playlists)
            style.polish(self.btn_playlists)

    def _update_favorites_button(self) -> None:
        """两颗按钮固定文字（只听收藏 / 播放全部），按当前视图回填勾选底纹。

        换语言时要重调，且必须排在 `i18n.localize()` **之后**
        （那个缓存会把动态文本写回旧句子）。
        """
        only = bool(self._favorites_only)
        in_playlist = bool(self._playlist_name)
        self.btn_favorites.setText(tr("只听收藏"))
        self.btn_favorites.setToolTip(tr("点这里只播放收藏里的歌曲"))
        self.btn_show_all.setText(tr("播放全部"))
        self.btn_show_all.setToolTip(tr("点这里播放全部歌曲"))
        # 高亮 = 现在就在这一种视图里（只画底纹、不加对勾）。
        # 歌单视图里两颗都不亮：它不是收藏、也不是全部。
        # 用 `blockSignals` 回填，避免以后有人接 `toggled` 时被这次回填再触发一遍。
        for btn, checked in (
            (self.btn_favorites, only and not in_playlist),
            (self.btn_show_all, not only and not in_playlist),
        ):
            blocked = btn.blockSignals(True)
            btn.setChecked(checked)
            btn.blockSignals(blocked)

    def favorites_mode(self) -> bool:
        return bool(self._favorites_only)

    def _update_title(self) -> None:
        """标题按"现在看的是哪一套"写（换语言时也要重调一次）。

        两套都带上括注（T108，用户点名要的）：只写「我的收藏」时，旁边那颗按钮写的
        是「播放全部」，两句话一个说集合、一个说动作，用户得自己猜"现在到底在看哪一套"；
        写成「播放列表（收藏）」/「播放列表（全部）」之后，**同一个标题框**里就同时摆着
        "这是播放列表"和"现在筛的是哪一套"，和图片墙下面那行「随机显示收藏 N 张」同一口径。
        """
        if self._playlist_name:
            self._title.setText(trf("播放列表（{name}）", name=self._playlist_name))
        elif self._favorites_only:
            self._title.setText(tr("播放列表（收藏）"))
        else:
            self._title.setText(tr("播放列表（全部）"))

    def set_favorite_paths(self, paths) -> None:  # noqa: ANN001
        """告诉面板"哪些曲目已收藏"。

        **只改行尾那颗心的形状、不重建列表**：15000 首曲库重建一次要 200+ ms，
        点一下 ♥ 就要等两百毫秒是没法用的（T86）。集合有变化时由主窗口另调 `refresh()`。
        """
        self._favorite_keys = {fav_store.path_key(p) for p in (paths or [])}
        self._list.viewport().update()

    def sync_favorite_flags(self) -> None:
        """按最新的收藏清单刷新每一行的 ♥（不重建列表）。"""
        changed = False
        for row in range(self._list.count()):
            item = self._list.item(row)
            key = str(item.data(ROLE_KEY) or "")
            desired = bool(key) and key in self._favorite_keys
            if bool(item.data(ROLE_FAV)) != desired:
                item.setData(ROLE_FAV, desired)
                changed = True
        if changed:
            self._list.viewport().update()

    def _is_favorite(self, path: str) -> bool:
        key = fav_store.path_key(path)
        return bool(key) and key in self._favorite_keys

    def set_lyric_statuses(self, statuses) -> None:  # noqa: ANN001
        """主窗口把整张歌词状态表推过来：**只改行尾图标的 item 数据，不重建列表**。

        15000 首曲库重建一次要 200+ ms；后台识别完另一首歌、或改了一个状态，
        不该让整张表抖一下。映射键统一按 `favorites.path_key()`（大小写不敏感）。
        """
        raw = statuses or {}
        self._lyric_statuses = {
            fav_store.path_key(path): str(kind)
            for path, kind in raw.items()
            if str(kind or "")
        }
        changed = False
        for row in range(self._list.count()):
            item = self._list.item(row)
            kind = self._lyric_statuses.get(str(item.data(ROLE_KEY) or ""), "")
            if str(item.data(ROLE_LYRIC) or "") != kind:
                item.setData(ROLE_LYRIC, kind)
                changed = True
        self._sync_lyric_spin_timer()
        if changed:
            self._list.viewport().update()

    def set_row_lyric_status(self, path: str, kind: str) -> None:
        """只更新一首歌的歌词状态图标（切歌 / 刚写完一首 / 纯音乐标记 / 手改保存）。"""
        key = fav_store.path_key(path)
        if not key:
            return
        kind = str(kind or "")
        if kind:
            self._lyric_statuses[key] = kind
        else:
            self._lyric_statuses.pop(key, None)
        self._sync_lyric_spin_timer()
        for row in range(self._list.count()):
            item = self._list.item(row)
            if str(item.data(ROLE_KEY) or "") == key:
                if str(item.data(ROLE_LYRIC) or "") != kind:
                    item.setData(ROLE_LYRIC, kind)
                    self._list.viewport().update()
                return

    def _has_analyzing_status(self) -> bool:
        return any(
            kind == lyric_status.LYRIC_ANALYZING
            for kind in self._lyric_statuses.values()
        )

    def _sync_lyric_spin_timer(self) -> None:
        """有“正在识别”的行就开转圈刷新，没有就停（排队 / 失败都是静态图标）。"""
        timer = getattr(self, "_spin_timer", None)
        if timer is None:
            return
        want = self._has_analyzing_status()
        if want and not timer.isActive():
            timer.start()
        elif not want and timer.isActive():
            timer.stop()

    def _spin_step(self) -> None:
        # 控件被隐藏（比如主窗口最小化 / 全屏看图）时不必重画不可见的东西。
        if self.isVisible():
            self._list.viewport().update()

    def stop_lyric_spinner(self) -> None:
        """停掉转圈刷新（主窗口 / 面板关闭时调用，别让定时器活在关掉的窗口里）。"""
        timer = getattr(self, "_spin_timer", None)
        if timer is not None and timer.isActive():
            timer.stop()

    def closeEvent(self, event) -> None:  # noqa: ANN001 - Qt 命名
        self.stop_lyric_spinner()
        super().closeEvent(event)

    def set_row_favorite(self, index: int, on: bool) -> None:
        """点完 ♥ 之后只刷那一行（不重建整张表，理由同上）。"""
        on = bool(on)
        for row in range(self._list.count()):
            item = self._list.item(row)
            if item.data(ROLE_INDEX) == index:
                if bool(item.data(ROLE_FAV)) != on:
                    item.setData(ROLE_FAV, on)
                    self._list.viewport().update()
                return

    def set_move_enabled(self, enabled: bool, target: str = "") -> None:
        """开关打开 -> 每行右边出现移动按钮；关闭 -> 按钮消失（点不到）。"""
        self._list.set_move_enabled(enabled)

    def retranslate(self) -> None:
        """语言切换后重写本面板的文字（标题 / 搜索框 / 说明行 / 曲目计数）。

        这些都是“按播放列表算出来的”动态文字，只有本类知道该怎么算，
        所以不靠 `localize()` 的整树扫描，而是显式重算一遍。
        """
        i18n.localize(self)
        self._update_title()        # 「播放列表 / 我的收藏」是动态标题，localize 翻不回来
        # 收藏开关的文字写的是**点一下会变成哪样**（「只听收藏 / 播放全部」），
        # 也是动态的；必须排在 localize 之后，否则会被 `_zh_text` 缓存写回旧那一句（T90）
        self._update_favorites_button()
        self._update_playlists_button()
        self.sort_combo.setToolTip(tr(
            "主列表排序（↑ 正序 / ↓ 倒序）：只改变列表显示顺序，不改文件，也不改自建歌单的自定义顺序"
        ))
        self._rebuild_playlist_menu()
        self.refresh()

    def move_enabled(self) -> bool:
        return bool(self._list.move_enabled)

    # ---------------- 对比模式下的紧凑高度
    def set_compare_compact(self, on: bool, rows: int = 2) -> None:
        """对比模式：列表只露 `rows` 行，把高度让给上面的对比波形。

        具体高度不在这里定（由 `MainWindow._fit_compare_frame()` 按剩余空间
        `setFixedHeight()`），这里只把"最少需要多少"的口径换成紧凑版。
        """
        self._compact = bool(on)
        self._compact_rows = max(1, int(rows))

    def compact_height(self, rows: int | None = None) -> int:
        """表头 + 搜索框 + rows 行曲目，一共要多高（对比模式按这个钉死）。

        直接按各控件的真实尺寸算，别写死数字：改了字体或外边距这里会自动跟上。
        """
        rows = self._compact_rows if rows is None else int(rows)
        box = self.layout()
        if box is None:
            return 0
        m = box.contentsMargins()
        head = max(self._count.sizeHint().height(), 18)
        search = max(self._filter.sizeHint().height(), 28)
        return int(
            m.top() + m.bottom() + head + search + box.spacing() * 2
            + max(0, rows) * ROW_HEIGHT
        )

    def set_accent(self, color) -> None:
        """把界面强调色传给行尾按钮（播放键 / 音量条用的也是这个色）。"""
        self._list.set_accent(color)

    # ---------------- 空列表时中间那句话
    def set_empty_hint(self, text: str) -> None:
        """主窗口告诉这里「库为什么是空的」（没加目录 / 目录里没歌 / 目录都没勾选）。

        搜索框把曲目全过滤掉时的「没有匹配的曲目」由本面板自己判断 ——
        那是本面板知道的事，不该让主窗口猜。
        """
        self._empty_hint = text or ""
        self._update_empty()

    def empty_text(self) -> str:
        """现在列表中间画的是哪句话（空串 = 列表非空，什么都不画）。"""
        return self._list.empty_text

    def _update_empty(self) -> None:
        """按「有没有曲目 / 有没有被过滤掉」决定列表中间画哪句话。"""
        playlist = self._playlist
        has_tracks = bool(playlist is not None and playlist.tracks)
        if has_tracks and self._list.has_visible_rows():
            self._list.set_empty_text("")
        elif has_tracks:
            self._list.set_empty_text(tr("没有匹配的曲目：换个关键词，或点搜索框右边的 × 清空"))
        else:
            self._list.set_empty_text(
                self._empty_hint
                or tr("把音乐文件夹拖到窗口左半边，或点右上角 ⚙ 添加音乐目录")
            )

    # ---------------- 外部接口
    def set_playlist(self, playlist: Playlist) -> None:
        self._playlist = playlist
        self.refresh()

    def refresh(self) -> None:
        self._list.clear()
        self._list.reset_hover()
        playlist = self._playlist
        if playlist is None:
            self._sync_lyric_spin_timer()
            self._count.setText(tr("0 首"))
            return
        for index, track in enumerate(playlist.tracks):
            item = QListWidgetItem(track.title)
            item.setData(Qt.UserRole, False)
            item.setData(ROLE_SUB, track.subtitle)
            item.setData(ROLE_DUR, track.duration_text)
            item.setData(ROLE_INDEX, index)
            item.setData(ROLE_FAV, self._is_favorite(track.path))
            key = fav_store.path_key(track.path)
            item.setData(ROLE_KEY, key)
            item.setData(ROLE_LYRIC, self._lyric_statuses.get(key, ""))
            self._list.addItem(item)
        total = playlist.total_duration()
        hours = int(total // 3600)
        minutes = int(total % 3600 // 60)
        span = (
            trf("{hours} 小时 {minutes} 分", hours=hours, minutes=minutes)
            if hours
            else trf("{minutes} 分", minutes=minutes)
        )
        self._count.setText(
            trf("{count} 首 · {span}", count=len(playlist.tracks), span=span)
            if playlist.tracks
            else tr("0 首")
        )
        self._apply_filter(self._filter.text())
        self.set_current(playlist.current_index)
        self._update_empty()
        self._sync_lyric_spin_timer()

    def set_current(self, index: int | None) -> None:
        for row in range(self._list.count()):
            item = self._list.item(row)
            is_playing = item.data(ROLE_INDEX) == index
            if bool(item.data(Qt.UserRole)) != is_playing:
                item.setData(Qt.UserRole, is_playing)
            if is_playing:
                self._list.setCurrentRow(row)
                self._list.scrollToItem(item, QAbstractItemView.PositionAtCenter)
        self._list.viewport().update()

    # ---------------- 内部
    def _on_activated(self, item: QListWidgetItem) -> None:
        index = item.data(ROLE_INDEX)
        if isinstance(index, int):
            self.trackActivated.emit(index)

    def selected_index(self) -> int | None:
        item = self._list.currentItem()
        if item is None:
            return None
        index = item.data(ROLE_INDEX)
        return index if isinstance(index, int) else None

    def selected_indices(self) -> list[int]:
        """当前**选中且看得见**的曲目索引（按列表顺序；多选时给「加入歌单」用）。"""
        out: list[int] = []
        seen: set[int] = set()
        for item in self._list.selectedItems():
            if item.isHidden():
                continue
            index = item.data(ROLE_INDEX)
            if isinstance(index, int) and index not in seen:
                seen.add(index)
                out.append(index)
        out.sort()
        return out

    def focus_is_list(self) -> bool:
        """键盘焦点是不是在曲目列表上（界面里判断"焦点在不在列表"用）。

        Delete 键自 T81 起**整台程序都不删东西**了，所以这个查询不再参与"Delete
        删哪儿"的分流；留着是因为主窗口 / 测试仍要能问一句"焦点在列表上吗"。
        """
        return bool(self._list.hasFocus())

    def select_index(self, index: int | None) -> None:
        """把某一首设为列表里的当前行（删除后刷新时用来接续选中位置）。"""
        for row in range(self._list.count()):
            item = self._list.item(row)
            if item.data(ROLE_INDEX) == index and not item.isHidden():
                self._list.setCurrentRow(row)
                self._list.scrollToItem(item)
                return
        self._list.setCurrentRow(-1)

    def _apply_filter(self, text: str) -> None:
        playlist = self._playlist
        if playlist is None:
            return
        allowed = set(playlist.search(text))
        for row in range(self._list.count()):
            item = self._list.item(row)
            item.setHidden(item.data(ROLE_INDEX) not in allowed)
        # 搜索条件变了：旧的多选里可能有已经看不见的行，整片清掉更不容易误加歌。
        if self._list.selectedItems():
            self._list.clearSelection()
        # 全被过滤掉时列表中间要说"没有匹配的曲目"，别留一片空白（用户会以为库坏了）
        self._update_empty()

