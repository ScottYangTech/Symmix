"""带色块的下拉框：左边是预设名，右边是它**真正会画出来**的颜色（T71）。

**为什么需要它**：设置窗口里那三颗配色下拉框原来只有文字（「护眼绿」「藕紫」…），
用户原话是"文字描述的是一个颜色，看起来可能是另一个颜色" —— 光看名字选色，
选完发现波形是另一个色，只能来回试。现在每一项右端直接给出一块色，折叠状态
也画一块，名字和颜色一眼对得上。

色号一律走 `theme.wave_preset(key)`（或按 `set_preset_mode()` 指定的主题算）：
亮色主题下它返回的是压暗一档的同色相色值，所以这里看到的方块就是屏幕上真正
画出来的那个颜色，而不是色板表里的原始色号。

**为什么不用 `setItemIcon()`**：图标排在名字**左边**，而用户要的是"名字在左、
方块在右"；`QComboBox` 折叠状态的文字由样式自己画，右边那块也只能自己补一笔
（和 `arrow_widgets` 补三角、`check_box` 补对勾同一个路子，T34 / T63）：

* 列表项 —— `_ChipDelegate` 先让样式画好背景 / 选中底纹（用 `text=""` 骗过它），
  再自己排"名字（省略号）+ 右端色块"；
* 折叠框 —— `paintEvent` 里 `super()` 之后补一块，右边缘由 `CHIP_RIGHT` 决定；
  文字区由 QSS `QComboBox#colorChip { padding-right: 46px }` 让出 20px，
  所以长一点的英文预设名（`Apricot orange`）也不会压在色块上。

**「随机」那一项没有单一色号**（T83）：它的值存的是哨兵 `theme.RANDOM_PRESET`，
色块画成四色渐变（`paint_random_chip()`）—— 画成某个具体颜色会让人以为"随机的结果就是它"。
"""
from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPalette, QPen
from PySide6.QtWidgets import QApplication, QStyle, QStyledItemDelegate, QStyleOptionViewItem

from .. import theme
from .arrow_widgets import ComboBox

CHIP_W = 14              # 色块边长
CHIP_H = 14
CHIP_RADIUS = 3
CHIP_GAP = 10            # 列表项里色块与右边缘的距离
CHIP_TEXT_GAP = 8        # 名字与色块之间至少留这么宽
CHIP_RIGHT = 29          # 折叠框里色块右边缘距控件右边缘（躲开 24px 宽的下拉区）
# 色值存在这个角色里（i18n 用的是 0x01000100，业务数据是 UserRole，别撞上）
COLOR_ROLE = int(Qt.UserRole) + 0x11
# 「随机」那一项的色块画成一条小彩虹（四段渐变）：一个颜色没法表示"每隔一会儿换一个"，
# 画成单色反而会让人以为抽到的是那个色（T83）。
RANDOM_CHIP_KEYS = ("green", "sky", "plum", "orange")


def chip_rect(rect: QRect, right_edge: int) -> QRect:
    """在 `rect` 里靠右放一个方形色块（垂直居中）。"""
    return QRect(
        int(right_edge) - CHIP_W,
        rect.center().y() - CHIP_H // 2 + 1,
        CHIP_W,
        CHIP_H,
    )


def paint_chip(painter: QPainter, rect: QRect, color: QColor) -> None:
    """画一块圆角色（带一道浅浅的描边：素白 / 浅黄在白底上不然看不出边界）。"""
    if not color.isValid() or rect.width() <= 0 or rect.height() <= 0:
        return
    border = QColor(theme.LINE)
    border.setAlpha(150)
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QPen(border, 1))
    painter.setBrush(color)
    painter.drawRoundedRect(rect, CHIP_RADIUS, CHIP_RADIUS)
    painter.restore()


def is_random(value) -> bool:  # noqa: ANN001
    """这一项是不是「随机」（配置里存的是哨兵值 `theme.RANDOM_PRESET`，不是色号）。"""
    return str(value or "").strip().lower() == theme.RANDOM_PRESET


def paint_random_chip(painter: QPainter, rect: QRect, mode=None) -> None:  # noqa: ANN001
    """「随机」那一项的色块：四个预设色拼成一条横向渐变。

    为什么不用单色：那一项代表"每隔一会儿换一个颜色"，画成某个具体颜色
    （比如绿）会让人以为随机的结果就是绿。渐变一眼就是"多彩 / 会变"。
    色值同样走 `theme.wave_preset()`，所以亮色主题下压暗一档，跟真正画出来的色一致。
    """
    if rect.width() <= 0 or rect.height() <= 0:
        return
    colors = [QColor(theme.wave_preset(key, mode)) for key in RANDOM_CHIP_KEYS]
    grad = QLinearGradient(rect.left(), rect.top(), rect.right() + 1, rect.top())
    for i, col in enumerate(colors):
        grad.setColorAt(i / (len(colors) - 1), col)
    border = QColor(theme.LINE)
    border.setAlpha(150)
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QPen(border, 1))
    painter.setBrush(grad)
    painter.drawRoundedRect(rect, CHIP_RADIUS, CHIP_RADIUS)
    painter.restore()


def paint_value(painter: QPainter, rect: QRect, value, mode=None) -> None:  # noqa: ANN001
    """按值画色块：`random` → 小彩虹，其余 → 一个色号（认不出就什么都不画）。"""
    if is_random(value):
        paint_random_chip(painter, rect, mode)
        return
    paint_chip(painter, rect, QColor(value) if value else QColor())


def _text_color(opt: QStyleOptionViewItem) -> QColor:
    """列表项文字色：**一律用主题文字色** `theme.TEXT`。

    为什么不再按调色板猜（T96）：上一版拿 `QPalette.Highlight`（选中底纹）分别和
    `theme.BG` / `theme.TEXT` 算对比度、挑大的那个。可底纹是"强调色压暗一档"，
    紫 / 琥珀这类中等明度的色正好落在白字与黑字一样亮的分界线上（相对亮度 ≈0.18）：
    暗色主题下选中行变成深色字、亮色主题下变成浅色字，两种都读不清。
    现在底纹改由 `theme.popup_select_color()` 算（与 `TEXT` 对比度 ≥4.5:1），
    字色就不用猜了 —— 和 QSS 的 `selection-color: {TEXT}` 也是同一条规矩。

    只在"宿主给了个异常底纹"时按对比度兜一次（比如别的窗口把这张 delegate 拿去用）。
    """
    base = QColor(theme.TEXT)
    if not opt.state & QStyle.StateFlag.State_Selected:
        return base
    bg = QColor(opt.palette.color(QPalette.Highlight))
    if not bg.isValid() or bg.name() == "#000000":
        return base
    if theme.contrast_ratio(theme.TEXT, bg.name()) >= 3.0:
        return base
    if theme.contrast_ratio(theme.BG, bg.name()) > theme.contrast_ratio(theme.TEXT, bg.name()):
        return QColor(theme.BG)
    return base


class _ChipDelegate(QStyledItemDelegate):
    """列表项：名字在左、色块在右（QComboBox 自带的图标只会排在名字左边）。"""

    def paint(self, painter, option, index):  # noqa: ANN001, N802
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        style = opt.widget.style() if opt.widget is not None else QApplication.style()
        text = opt.text
        opt.text = ""           # 背景 / 选中底纹照画，文字我们自己排（要给右边腾位置）
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)

        rect = opt.rect
        chip = chip_rect(rect, rect.right() - CHIP_GAP + 1)
        text_rect = QRect(
            rect.left() + 8,
            rect.top(),
            max(0, chip.left() - rect.left() - CHIP_TEXT_GAP - 8),
            rect.height(),
        )
        painter.save()
        painter.setPen(_text_color(opt))
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            opt.fontMetrics.elidedText(text, Qt.TextElideMode.ElideRight, max(0, text_rect.width())),
        )
        painter.restore()

        raw = index.data(COLOR_ROLE)
        if is_random(raw):
            paint_random_chip(painter, chip)
        else:
            paint_chip(painter, chip, QColor(raw) if raw else QColor())

    def sizeHint(self, option, index):  # noqa: ANN001, N802
        size = super().sizeHint(option, index)
        return QSize(
            size.width() + CHIP_W + CHIP_GAP + CHIP_TEXT_GAP,
            max(size.height(), CHIP_H + 8),
        )


class ColorCombo(ComboBox):
    """配色下拉框：名字 + 右端色块（折叠状态里也画一块）。

    `set_preset_mode(mode)` 用来指定"按哪套主题算色"：设置窗口里换了「界面主题」
    就不用等保存，色块立刻变成那一套会画出来的颜色（亮色下会压暗一档）。
    """

    def __init__(self, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        # QSS 靠这个 objectName 把 padding-right 从 26px 放宽到 46px（给色块腾 20px）
        self.setObjectName("colorChip")
        self._preset_mode: str | None = None
        self.setItemDelegate(_ChipDelegate(self))

    # ---------------- 数据
    def add_preset(self, key: str) -> None:
        """加一个预设项：文字取 `theme.WAVE_PRESET_LABELS`，色值按当前主题算。"""
        self.addItem(theme.WAVE_PRESET_LABELS.get(key, key), key)
        self.setItemData(self.count() - 1, self.preset_color(key), COLOR_ROLE)

    def add_random(self) -> None:
        """加「随机」那一项（哨兵值 `theme.RANDOM_PRESET`，色块画成小彩虹）。

        **插在第一位**（用户定的）：它现在是三颗下拉框的默认值，
        一个默认值排在 18 个预设后面、要拉开列表往下滚才看得见，等于没给这个默认。
        三颗（动态波形 / 整曲波形 / 界面强调色）都能选它 —— 强调色每换一次要整窗重套
        QSS（~4 ms，见 T72），所以默认间隔是 8 秒、下限 1 秒由用户自己负责。
        """
        self.insertItem(0, theme.RANDOM_LABEL, theme.RANDOM_PRESET)
        self.setItemData(0, theme.RANDOM_PRESET, COLOR_ROLE)

    def preset_color(self, key) -> str:  # noqa: ANN001
        if is_random(key):
            return theme.RANDOM_PRESET      # 哨兵值：画的时候走渐变那一支
        return theme.wave_preset(key, self._preset_mode)

    def chip_color(self) -> str:
        """当前项的颜色（折叠状态那个色块用）。"""
        return str(self.itemData(self.currentIndex(), COLOR_ROLE) or "")

    def set_preset_mode(self, mode) -> None:  # noqa: ANN001
        """按指定主题算法重算色块（None = 跟着进程当前主题）。"""
        self._preset_mode = mode
        self.refresh_colors()

    def refresh_colors(self) -> None:
        """重新算一遍每一项的色块（换主题 / 换语言之后调）。"""
        for i in range(self.count()):
            self.setItemData(i, self.preset_color(self.itemData(i)), COLOR_ROLE)
        self.update()
        self.view().viewport().update()

    # ---------------- 绘制
    def paintEvent(self, event):  # noqa: ANN001, N802
        super().paintEvent(event)       # 背景 + 当前项文字 + 右侧下拉三角
        raw = self.chip_color()
        if not raw:
            return
        if self.width() < CHIP_RIGHT + CHIP_W + 8 or self.height() < 16:
            return
        painter = QPainter(self)
        paint_value(painter, chip_rect(self.rect(), self.width() - CHIP_RIGHT), raw, self._preset_mode)
        painter.end()
