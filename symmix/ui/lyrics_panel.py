"""左列的歌词面板：自绘一张"跟着唱"的歌词卡片（T113）。

位置在整曲波形和「对比」面板之间（用户定的竖向顺序），高度账由主窗口统一发
（见 `MainWindow._fit_compare_frame()` 里 **优先级最低** 的那一项）。

为什么自己画、而不是塞一个 `QTextEdit`：

* 歌词是**逐行滚动 + 当前行高亮**，不是一段可编辑文本：`QTextEdit` 要自己算
  `QTextCursor` 位置、每 100 毫秒搬一次光标，滚动条还会闪；
* 定高控件（本项目的一贯做法，见 `viz.MiniWaveform`）：高度由布局钉死，
  被压小之后也不许"内容自己决定高度"，否则对比模式的高度账当场错（T23）；
* 颜色只有 `theme` 那一份（不变量 19）：强调色 / 文字色 / 线条色全部现读，
  换主题、换强调色都不需要额外通知，重画一次就是新的。

三种状态：

* `timed`（有 `.lrc` 时间轴）：当前句亮起来，两句之间按**比例**滚动
  （不是一格一格跳，跳着看很晕）；
* `plain`（`.txt` / 内嵌歌词没有时间轴）：从第一行静态显示，不高亮、不滚动；
* `empty`：中间一行灰色说明（「暂无歌词」/「正在识别…」）；
* `instrumental`：像当前歌词句那样居中显示一句固定的「此歌曲为没有填词的纯音乐，
  请您欣赏。」（粗体 + 跟强调色走，T138）；界面不该把"没词"和"纯音乐"混成一句 ——
  后者是我们**确认过**的结论，也不该用灰色小字让人以为是缺数据。
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QToolButton, QWidget

from .. import theme, typography
from ..lyrics import Lyrics
from . import lyrics_status as lyric_status
from . import text_style
from .i18n import tr, trf


def _c(color, alpha: int) -> QColor:
    """主题色 + alpha（和 `viz._c` 同一个口径，见不变量 19）。"""
    col = QColor(color) if not isinstance(color, QColor) else QColor(color)
    col.setAlpha(max(0, min(255, int(alpha))))
    return col


class LyricsPanel(QWidget):
    """一张定高的歌词卡片：当前行高亮、两句之间平滑滚动。"""

    # 右下角四颗动作按钮（T120 / T130 / T135）：用户对识别结果不满意时的出口。
    # 文字写在按钮上（「重新生成」「编辑歌词」「繁简体转换」「这是纯音乐」），所以不挂
    # tooltip（不变量 21）。在线歌词只剩手动入口：点「重新生成」后在来源框里选
    # 「在线查找歌词（LRCLIB）」（T152），不再给单独的「联网源…」按钮。
    regenRequested = Signal()
    editRequested = Signal()
    convertRequested = Signal()
    instrumentalRequested = Signal()

    HEIGHT = 136          # 常规模式下的固定高度（对比模式由 `_fit_compare_frame()` 另算）
    MIN_H = 56            # 比这还矮就整个收起（压到几十像素只能看见半行字）
    COMPARE_H = 92        # 对比模式下"想要"的高度（有富余才给）
    PAD_X = 18.0
    PAD_Y = 8.0
    LINE_GAP = 8.0
    CORNER = 8.0
    BTN_H = 22            # 四颗按钮挤在 HEIGHT 里且不压到顶部图例（最上面那颗从 28px 起）
    BTN_GAP = 4
    ACTIONS_MIN_H = 112   # 低于这个高度（对比模式的 92px）整栏收起，正文恢复满宽
    SOURCE_H = 18.0        # 左下角「来源：…」占的高度（有歌词且来源文字非空时）
    BODY_FONT_SCALE = text_style.BODY_FONT_SCALE  # 歌词正文相对控件字号放大 20%（用户嫌小）
    PROGRESS_H = 18.0      # 卡片底部识别进度条占的高度（T122 续）
    # 卡片顶部一行图标图例：说明播放列表行尾那七种图标各是什么意思（只画形状 + 短词）。
    LEGEND_H = 18.0
    LEGEND_GAP = 4.0
    LEGEND_MIN_HEIGHT = 108.0   # 对比模式压到 92px 及以下时整行收起，把高度还给歌词
    LEGEND_ICON = 13.0
    LEGEND_ICON_GAP = 4.0
    LEGEND_SPACING = 10.0
    LEGEND_ITEMS = (
        (lyric_status.LYRIC_EXTERNAL, "外部"),
        (lyric_status.LYRIC_GENERATED, "本机"),
        (lyric_status.LYRIC_EDITED, "手改"),
        (lyric_status.LYRIC_INSTRUMENTAL, "纯音乐"),
        (lyric_status.LYRIC_FAILED, "失败"),
        (lyric_status.LYRIC_ANALYZING, "识别中"),
        (lyric_status.LYRIC_QUEUED, "排队"),
    )

    def __init__(self, parent=None) -> None:  # noqa: ANN001 - Qt parent
        super().__init__(parent)
        self.setObjectName("lyricsPanel")
        self._lyrics: Lyrics | None = None
        self._state = "empty"          # empty / timed / plain / instrumental
        self._hint = ""                # 「怎么拿到歌词」那一行（没有词时由主窗口推进来）
        self._source = ""              # 「来源：…」左下角那一行（T121 续）
        self._pos = 0.0
        self._anchor = 0.0             # 当前滚到第几行（带小数：两句之间按比例插值）
        self._plain_scroll = 0.0       # 无时间轴歌词的滚动像素（滚轮控制，T131）
        self._progress = -1            # 识别进度 0~100；-1 = 没有在识别（不画）
        self._progress_elapsed = ""    # 识别已用时间（m:ss，主窗口按秒推进；空 = 不显示）
        self._progress_remaining = ""  # 估算剩余时间（如「2 分钟」；空 = 还在估算）
        self._color = QColor(theme.ACCENT)
        self._actions_w = 0            # 右下角按钮列占的宽度（给正文让位）
        self.setMinimumHeight(self.MIN_H)
        self.setMaximumHeight(self.HEIGHT)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

        # 四颗动作按钮是**子控件**（不是画出来的），点起来有 Qt 的默认反馈。
        # 位置在 `_place_actions()` 里按右下角算，正文宽度跟着让出这一栏。
        self.btn_regen = QToolButton(self)
        self.btn_regen.setObjectName("lyricsAction")
        self.btn_regen.setAutoRaise(True)
        self.btn_regen.clicked.connect(self.regenRequested.emit)
        self.btn_edit = QToolButton(self)
        self.btn_edit.setObjectName("lyricsAction")
        self.btn_edit.setAutoRaise(True)
        self.btn_edit.clicked.connect(self.editRequested.emit)
        self.btn_convert = QToolButton(self)
        self.btn_convert.setObjectName("lyricsAction")
        self.btn_convert.setAutoRaise(True)
        self.btn_convert.clicked.connect(self.convertRequested.emit)
        self.btn_instrumental = QToolButton(self)
        self.btn_instrumental.setObjectName("lyricsAction")
        self.btn_instrumental.setAutoRaise(True)
        self.btn_instrumental.clicked.connect(self.instrumentalRequested.emit)
        self.retranslate()
        self._place_actions()
        self._update_actions()

    def retranslate(self) -> None:
        """换语言时重写按钮（主窗口 `retranslate()` 会调到这里）。"""
        self.btn_regen.setText(tr("重新生成"))
        self.btn_edit.setText(tr("编辑歌词"))
        self.btn_convert.setText(tr("繁简体转换"))
        self.btn_instrumental.setText(tr("这是纯音乐"))
        self._place_actions()
        self.update()          # 顶部图例的短词也要跟着换语言

    def _update_actions(self) -> None:
        """动作按钮的可用性。

        识别中「重新生成」和「这是纯音乐」必须保持可点（T138）：
        * 「重新生成」= 明确要重做这一首，点了就叫停旧任务从头重跑；置灰的话
          用户只能眼睁睁等一首选错源 / 跑偏的歌走完几分钟（截图里 19% 时两颗全灰）。
        * 「这是纯音乐」= 别让一首古筝 / 钢琴曲白跑几分钟，没词 / 识别中 / 排队时
          正是最想点它的时刻；只有已经标过（且没在识别）才置灰，撤销走「文件」菜单。
        * 「编辑歌词 / 繁简体转换」仍等识别结束：识别中既没有新歌词可编辑，转换也会
          和随后写回的识别结果打架。
        **纯音乐只留「重新生成」，不许「编辑歌词」（T168）**：只要认定这首歌没有
        歌词（本机分析判成 / 手动标记 / 联网查到的结果是纯音乐都一样），再让人手工
        编一份歌词就自相矛盾 —— 用户实测一首钢琴曲被认定成纯音乐后「编辑歌词」
        竟然还亮着。误判 / 想再找一遍的出口是「重新生成」（可重新选来源再查一次），
        所以「重新生成」对纯音乐保持可点（T128 续）。
        **T152 起「重新生成」对空曲目也保持可点**：它是手动触发「在线查找歌词
        （LRCLIB）」的唯一界面入口（来源选择框里选在线查找 / 重新分析）。
        """
        recognizing = self._progress >= 0
        instrumental = self._state == "instrumental"
        # 「重新生成」现在也是**手动触发在线查找**的入口（T152）：空曲目、没词时
        # 也必须能点开来源选择框（选在线查找 / 重新分析），否则用户找不到手动联网
        # 的办法。其余按钮按"有没有词 / 是否识别中"决定；纯音乐没有歌词，
        # 所以「编辑歌词」自然置灰（T168）。
        self.btn_regen.setEnabled(True)
        self.btn_edit.setEnabled(bool(self.has_lyrics() and not recognizing))
        # 简繁转换要有词才可点（纯音乐没词可转），识别中同样置灰。
        self.btn_convert.setEnabled(bool(self.has_lyrics() and not recognizing))
        # 识别中即使面板还残留「纯音乐」字样，也要能点它叫停任务、落成纯音乐标记。
        self.btn_instrumental.setEnabled(bool(recognizing or not instrumental))

    # ---------------------------------------------------------------- 数据
    def set_lyrics(self, lyrics: Lyrics | None, *, instrumental: bool = False) -> None:
        """推进当前这首歌的歌词（`None` = 没有歌词）。

        **故意不清零 `_pos`**（T119）：识别途中每听出一句，主窗口都会把整份歌词重推
        一次（`_lyrics_partial`），清零之后要等调用方补一次 `set_position()` 才有正确
        的高亮 —— 对用户就是"当前这句闪回第一句、再跳回来"。播放位置本来就没变，
        留着它、只按新歌词重算滚动位置（`_target_anchor()`）才对。
        换歌时紧接着就会 `set_position(0)`，不会把上一首的位置带过去。
        """
        previous = self._lyrics
        self._lyrics = lyrics
        if lyrics is None or lyrics.empty:
            self._lyrics = None
            self._state = "instrumental" if instrumental else "empty"
            self._source = ""
            self._pos = 0.0
        else:
            self._state = "timed" if lyrics.timed else "plain"
        if previous is not lyrics or self._state != "plain":
            self._plain_scroll = 0.0
        self._anchor = self._target_anchor()
        self._update_actions()
        self.update()

    def set_source(self, text: str) -> None:
        """左下角写清这份歌词用的是哪一份（T121 续）。

        自动复用歌曲自带 / 参考目录歌词时要让用户一眼知道来源；换歌 / 没词时
        传空串收起。只影响显示，不改任何文件。
        """
        text = str(text or "")
        if text == self._source:
            return
        self._source = text
        self.update()

    def source(self) -> str:
        return self._source

    def set_hint(self, text: str) -> None:
        """没有歌词时画的那一行说明（T114）。

        为什么由主窗口推进来、而不是在这里自己拼：那句话要**跟着本机组件装没装、
        当前曲目有没有旁边 `.lrc`** 变，面板只负责画。空串 = 退回「暂无歌词」。
        """
        text = str(text or "")
        if text == self._hint:
            return
        self._hint = text
        self.update()

    def hint(self) -> str:
        return self._hint

    def set_position(self, seconds: float) -> None:
        """播放进度（秒）：只用来算高亮行与滚动位置，不触发任何 IO。

        T136 起按歌词原时间轴显示（全局时间偏移已删除）；单首需要微调时在
        「编辑歌词」里改整首偏移并保存成手改副本。
        """
        try:
            value = max(0.0, float(seconds))
        except (TypeError, ValueError):
            value = 0.0
        self._pos = value
        anchor = self._target_anchor()
        # 滚动位置变化不到半个像素就不重画：`_on_poll()` 是 10Hz，
        # 而长句可能好几秒都停在同一个 anchor 上。
        if abs(anchor - self._anchor) < 0.01:
            return
        self._anchor = anchor
        self.update()

    # ---------------------------------------------------------------- 动作按钮
    def resizeEvent(self, event) -> None:  # noqa: ANN001 - Qt 命名
        super().resizeEvent(event)
        self._place_actions()

    # ---------------------------------------------------------------- 无时间轴滚动
    def _plain_row_height(self) -> float:
        fm = QFontMetrics(self._body_font())
        return float(fm.lineSpacing()) + self.LINE_GAP

    def plain_max_scroll(self) -> float:
        """无时间轴歌词最多能滚多远（像素）；不需要滚动时返回 0。"""
        lyrics = self._lyrics
        if lyrics is None or lyrics.timed or not lyrics.lines:
            return 0.0
        body = self._lyrics_rect(float(self.width()), float(self.height()))
        total = len(lyrics.lines) * self._plain_row_height()
        return max(0.0, total - body.height())

    def scroll_plain_lines(self, lines: float) -> bool:
        """按行数滚动无时间轴歌词（负数向上 / 正数向下），返回是否真的动了。"""
        try:
            delta = float(lines) * self._plain_row_height()
        except (TypeError, ValueError):
            return False
        limit = self.plain_max_scroll()
        value = max(0.0, min(limit, self._plain_scroll + delta))
        if abs(value - self._plain_scroll) < 0.01:
            return False
        self._plain_scroll = value
        self.update()
        return True

    def plain_scroll(self) -> float:
        return self._plain_scroll

    def wheelEvent(self, event) -> None:  # noqa: ANN001 - Qt 命名
        if self._state == "plain" and self.has_lyrics():
            steps = float(event.angleDelta().y()) / 120.0
            if steps:
                # 滚轮向上（正值）= 看前面的行 → 内容往下移，滚动量减小。
                self.scroll_plain_lines(-steps * 3.0)
            event.accept()
            return
        super().wheelEvent(event)

    def _place_actions(self) -> None:
        """把四颗动作按钮摆到右下角，并给正文让出一栏宽度（T120 / T128 / T130 / T135）。

        为什么是子控件而不是画出来的字：这几颗是**真按钮**，要有 hover / 键盘焦点 /
        无障碍语义。面板本身是自绘的，但\"自绘\"不等于\"所有东西都得画\"。
        面板太窄 / 太矮时（对比模式被压到 88px 或更矮）整栏收起，正文恢复满宽。
        """
        buttons = (
            self.btn_regen,
            self.btn_edit,
            self.btn_convert,
            self.btn_instrumental,
        )
        visible = self.width() >= 300 and self.height() >= self.ACTIONS_MIN_H
        for button in buttons:
            button.setVisible(visible)
        if not visible:
            self._actions_w = 0
            return
        width = max(max(button.sizeHint().width() for button in buttons), 64)
        right = int(self.width() - self.PAD_X)
        bottom = int(self.height() - self.PAD_Y)
        x = right - width
        # 自下而上排：最靠近底部的是「这是纯音乐」，最上面是「重新生成」；
        # 四颗总高 4×20 + 3×4 = 92px，128px 面板里从 y=28 起，顶部图例到 y=24，
        # 中间还留 4px，不会压到图例。
        for index, button in enumerate(reversed(buttons)):
            y = bottom - self.BTN_H * (index + 1) - self.BTN_GAP * index
            button.setGeometry(x, y, width, self.BTN_H)
        self._actions_w = width + 8
        self.update()

    def _legend_visible(self, w: float, h: float) -> bool:
        """图例只在常规高度下占一行；对比模式压矮之后收起来。"""
        return h >= self.LEGEND_MIN_HEIGHT and w >= 240.0

    def legend_visible(self) -> bool:
        """当前尺寸下图例是不是露着（测试直接看它）。"""
        return self._legend_visible(float(self.width()), float(self.height()))

    def _legend_rect(self, w: float, h: float) -> QRectF:
        return QRectF(
            self.PAD_X, self.PAD_Y,
            max(1.0, w - 2 * self.PAD_X), self.LEGEND_H,
        )

    def _body_rect(self, w: float, h: float) -> QRectF:
        """正文区域：右边扣掉动作按钮那一栏、顶部扣掉图例那一行。"""
        right = w - self.PAD_X - (self._actions_w if self._actions_w else 0)
        top = self.PAD_Y
        if self._legend_visible(w, h):
            top += self.LEGEND_H + self.LEGEND_GAP
        return QRectF(
            self.PAD_X, top,
            max(1.0, right - self.PAD_X), max(1.0, h - self.PAD_Y - top),
        )

    def _lyrics_rect(self, w: float, h: float) -> QRectF:
        """滚动歌词的裁切区域：底部给来源行 / 进度条让位（T122 续）。

        原来的账只把 `body` 的高度减了 `SOURCE_H`，可定时歌词是按
        `center ± 行高` 往外多画几行做淡出效果的，而且没有 `setClipRect()` ——
        最下面那行会直接画进「来源：…」那一行，两段文字叠在一起。这里把底部
        预留量统一算清楚，绘制时再按这个矩形裁一刀。
        """
        body = self._body_rect(w, h)
        reserve = 0.0
        if self._source:
            reserve += self.SOURCE_H
        if self._progress >= 0:
            reserve += self.PROGRESS_H
        return QRectF(
            body.left(), body.top(), body.width(),
            max(1.0, body.height() - reserve),
        )

    def _source_rect(self, w: float, h: float) -> QRectF:
        """左下角「来源：…」的位置（底部固定一行，在进度条下面）。"""
        area = self._body_rect(w, h)
        return QRectF(
            area.left(), h - self.PAD_Y - self.SOURCE_H,
            area.width(), self.SOURCE_H,
        )

    def _progress_rect(self, w: float, h: float) -> QRectF:
        """识别进度条的位置：贴着底部；有来源行时摆在它上面，不许互相压住。"""
        area = self._body_rect(w, h)
        bottom = h - self.PAD_Y
        if self._source:
            bottom -= self.SOURCE_H
        return QRectF(
            area.left(), bottom - self.PROGRESS_H,
            area.width(), self.PROGRESS_H,
        )

    def set_progress(self, percent: int) -> None:
        """识别进度（0~100，-1 = 没有在识别）：画在卡片右上角（T119）。

        为什么进度要画在面板里、而不是只写左下角状态行：用户这会儿正盯着这块
        "还没有歌词"的说明牌，状态行那行字在窗口最底部，眼睛不会往那儿跑。
        """
        try:
            value = int(percent)
        except (TypeError, ValueError):
            value = -1
        value = -1 if value < 0 else min(100, value)
        if value == self._progress:
            return
        self._progress = value
        if value < 0:
            self._progress_elapsed = ""
            self._progress_remaining = ""
        self._update_actions()
        self.update()

    def set_progress_time(self, elapsed: str = "", remaining: str = "") -> None:
        """推进进度条旁的耗时 / 估算剩余时间（T128）。

        `elapsed` 是 `m:ss`，`remaining` 是「2 分钟」这类已翻译好的时长；
        任一为空就只显示已有的那一半（估算不出来时写「估算中」）。
        文案的取舍在 `_paint_progress()` 里按可用宽度决定，这里只存值。
        """
        elapsed = str(elapsed or "")
        remaining = str(remaining or "")
        if (elapsed, remaining) == (self._progress_elapsed, self._progress_remaining):
            return
        self._progress_elapsed = elapsed
        self._progress_remaining = remaining
        self.update()

    def progress_elapsed(self) -> str:
        return self._progress_elapsed

    def progress_remaining(self) -> str:
        return self._progress_remaining

    def progress(self) -> int:
        return self._progress

    def set_color(self, color) -> None:
        """当前句的颜色（空串 / 非法值都退回强调色，绝不画成看不见的色）。"""
        col = QColor(color) if color not in ("", None) else QColor(theme.ACCENT)
        if not col.isValid():
            col = QColor(theme.ACCENT)
        if col == self._color:
            return
        self._color = col
        self.update()

    def has_lyrics(self) -> bool:
        return self._lyrics is not None and not self._lyrics.empty

    def instrumental_text(self) -> str:
        """纯音乐时居中显示的固定一句话（不做时间轴、不随播放进度变化，T138）。"""
        return tr("此歌曲为没有填词的纯音乐，请您欣赏。")

    def state(self) -> str:
        return self._state

    def lyrics(self) -> Lyrics | None:
        return self._lyrics

    def current_line(self) -> int:
        """当前高亮第几行（-1 = 前奏 / 没有歌词）。测试直接看它。"""
        if not self._lyrics or not self._lyrics.timed:
            return -1
        return self._lyrics.line_at(self._pos)

    # ---------------------------------------------------------------- 几何
    def sizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        # 横向报 0：歌词再长也不许把左列顶宽（长路径那一套规矩，§5-A）
        return QSize(0, self.HEIGHT)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        return QSize(0, self.MIN_H)

    def _target_anchor(self) -> float:
        """滚动位置：当前行下标 + 到下一行的比例（前奏时恒 0）。"""
        lyrics = self._lyrics
        if lyrics is None or not lyrics.timed or not lyrics.lines:
            return 0.0
        idx = lyrics.line_at(self._pos)
        if idx < 0:
            return 0.0
        if idx >= len(lyrics.lines) - 1:
            return float(idx)
        start = lyrics.lines[idx].time
        end = lyrics.lines[idx + 1].time
        if end <= start:
            return float(idx)
        ratio = (self._pos - start) / (end - start)
        return idx + max(0.0, min(1.0, ratio))

    # ---------------------------------------------------------------- 绘制
    def paintEvent(self, event) -> None:  # noqa: ANN001 - Qt 命名
        w = float(self.width())
        h = float(self.height())
        if w < 40 or h < 20:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        outer = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        p.setPen(Qt.NoPen)
        p.setBrush(_c(theme.LINE, 10))
        p.drawRoundedRect(outer, self.CORNER, self.CORNER)
        p.setPen(QPen(_c(theme.LINE, 30), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(outer, self.CORNER, self.CORNER)
        if self._legend_visible(w, h):
            self._paint_legend(p, w, h)

        if not self.has_lyrics():
            instrumental = self._state == "instrumental"
            body = self._body_rect(w, h)
            if self._progress >= 0:
                # 进度条要占一行：说明文字往上收，别让两者叠在一起（T120）
                body.setHeight(max(1.0, body.height() - 22.0))
            if instrumental:
                # 纯音乐是"确认过的结论"，按当前歌词句的样式显示（粗体 + 强调色），
                # 换主题 / 换歌词色时跟 `_color` 一起变（T138）。
                p.setFont(self._bold_body_font())
                p.setPen(QPen(_c(self._color, 255)))
                p.drawText(body, Qt.AlignCenter | Qt.TextWordWrap, self.instrumental_text())
            else:
                p.setPen(QPen(_c(theme.MUTED, 190)))
                # 折行：这句说明可能长到\"点「文件 → 本机识别歌词」……\"，
                # 一行装不下就折，别让用户只看到前半句（面板是定高的，最多两行）。
                p.drawText(body, Qt.AlignCenter | Qt.TextWordWrap, self._hint or tr("暂无歌词"))
            if self._progress >= 0:
                self._paint_progress(
                    p, QRectF(self.PAD_X, h - self.PAD_Y - self.PROGRESS_H,
                               body.width(), self.PROGRESS_H)
                )
            p.end()
            return

        lyrics = self._lyrics
        assert lyrics is not None
        base = self._body_font()
        p.setFont(base)
        fm = p.fontMetrics()
        row_h = fm.lineSpacing() + self.LINE_GAP
        body = self._lyrics_rect(w, h)

        if not lyrics.timed:
            # 无时间轴：整段静态，滚轮控制看哪几行（T131）；原来只能看到第一屏，
            # 长歌词后面的行根本读不到。这里只画落在裁剪区里的那几行。
            p.save()
            p.setClipRect(body)
            p.setFont(base)
            total_h = len(lyrics.lines) * row_h
            max_scroll = max(0.0, total_h - body.height())
            if self._plain_scroll > max_scroll:
                self._plain_scroll = max_scroll
            start = max(0, int(self._plain_scroll // row_h))
            top = body.top() - self._plain_scroll + start * row_h
            for line in lyrics.lines[start:]:
                if top > body.bottom():
                    break
                if top + row_h >= body.top():
                    p.setPen(QPen(_c(theme.TEXT, 190)))
                    p.drawText(
                        QRectF(body.left(), top, body.width(), row_h),
                        Qt.AlignHCenter | Qt.AlignTop,
                        fm.elidedText(line.text, Qt.ElideRight, int(body.width())),
                    )
                top += row_h
            if max_scroll > 0.0:
                # 细滚动条：让用户一眼知道下面还有，不是卡在这里了。
                bar_h = max(16.0, body.height() * (body.height() / max(1.0, total_h)))
                travel = max(1.0, body.height() - bar_h)
                bar_y = body.top() + travel * (self._plain_scroll / max_scroll)
                p.fillRect(
                    QRectF(body.right() - 2.0, bar_y, 2.0, bar_h),
                    _c(theme.LINE, 55),
                )
            p.restore()
            if self._progress >= 0:
                self._paint_progress(p, self._progress_rect(w, h))
            self._paint_source(p, w, h)
            p.end()
            return

        bold = self._bold_body_font()
        center = body.center().y()
        # 只画看得见的那几行（current ± 屏内行数），几万行的长歌词也不会每帧全量排版
        half = int(h / row_h) + 2
        first = max(0, int(self._anchor) - half)
        last = min(len(lyrics.lines) - 1, int(self._anchor) + half)
        current = self.current_line()
        p.save()
        p.setClipRect(body)
        for index in range(first, last + 1):
            line = lyrics.lines[index]
            y = center + (index - self._anchor) * row_h
            if y < body.top() - row_h or y > body.bottom() + row_h:
                continue
            distance = abs(index - self._anchor)
            is_current = index == current and distance < 0.75
            if is_current:
                p.setFont(bold)
                p.setPen(QPen(_c(self._color, 255)))
            else:
                p.setFont(base)
                # 离当前行越远越淡：一眼能看出"现在唱到哪儿"，又不会把别的行压得看不见
                alpha = int(max(60, min(200, 200 - distance * 40)))
                p.setPen(QPen(_c(theme.TEXT, alpha)))
            text = fm.elidedText(line.text or " ", Qt.ElideRight, int(body.width()))
            p.drawText(
                QRectF(body.left(), y - fm.ascent(), body.width(), row_h),
                Qt.AlignHCenter | Qt.AlignTop,
                text,
            )
        p.restore()
        if self._progress >= 0:
            self._paint_progress(p, self._progress_rect(w, h))
        self._paint_source(p, w, h)
        p.end()

    def _paint_legend(self, p: QPainter, w: float, h: float) -> None:
        """卡片顶部一行：mini 图标 + 短词，说明行尾那七种图标各代表什么。"""
        area = self._legend_rect(w, h)
        small = text_style.px_font(self.font(), typography.FONT_LYRICS_SOURCE)
        p.save()
        p.setFont(small)
        fm = p.fontMetrics()
        p.setClipRect(QRectF(0.0, 0.0, w, h))
        x = area.left()
        icon = self.LEGEND_ICON
        for kind, label in self.LEGEND_ITEMS:
            text = tr(label)
            text_w = float(fm.horizontalAdvance(text))
            item_w = icon + self.LEGEND_ICON_GAP + text_w
            if x + item_w > area.right() + 0.5:
                break
            box = QRectF(x, area.center().y() - icon / 2.0, icon, icon)
            lyric_status.paint_status(
                p, box, kind, QColor(self._color), phase=0.25
            )
            p.setPen(QPen(_c(theme.MUTED, 200)))
            p.drawText(
                QRectF(x + icon + self.LEGEND_ICON_GAP, area.top(),
                       text_w + 4.0, area.height()),
                Qt.AlignLeft | Qt.AlignVCenter,
                text,
            )
            x += item_w + self.LEGEND_SPACING
        p.restore()

    def _body_font(self) -> QFont:
        """歌词正文用字：在控件字号基础上放大 20%（用户嫌原来偏小）。"""
        return text_style.body_font(self.font())

    def _bold_body_font(self) -> QFont:
        """当前句（以及纯音乐那句固定说明）用的粗体正文。"""
        return text_style.body_font(self.font(), bold=True)

    def _paint_source(self, p: QPainter, w: float, h: float) -> None:
        """左下角那行来源：完整路径过长时中间省略，不把卡片顶宽。"""
        if not self._source:
            return
        rect = self._source_rect(w, h)
        if rect.width() < 24:
            return
        small = text_style.px_font(self.font(), typography.FONT_LYRICS_SOURCE)
        p.setFont(small)
        fm = p.fontMetrics()
        p.setPen(QPen(_c(theme.MUTED, 190)))
        p.drawText(
            rect,
            Qt.AlignLeft | Qt.AlignVCenter,
            fm.elidedText(self._source, Qt.ElideMiddle, int(rect.width())),
        )

    def _progress_texts(self) -> tuple[str, str, str]:
        """进度旁的三档文案（从长到短）：全量 / 省略已用 / 只有百分比（T128）。

        统一在这里拼，测试直接核对文案；`_paint_progress()` 再按可用宽度挑一档。
        """
        pct = "%d%%" % max(0, min(100, self._progress))
        elapsed = self._progress_elapsed
        remaining = self._progress_remaining
        if elapsed and remaining:
            full = pct + " · " + trf(
                "已用 {elapsed} · 预计还需约 {remaining}",
                elapsed=elapsed, remaining=remaining,
            )
            short = pct + " · " + trf(
                "还剩约 {remaining}", remaining=remaining,
            )
            return full, short, pct
        if elapsed:
            full = pct + " · " + trf(
                "已用 {elapsed} · 估算中", elapsed=elapsed,
            )
            short = pct + " · " + trf("已用 {elapsed}", elapsed=elapsed)
            return full, short, pct
        if remaining:
            text = pct + " · " + trf("还剩约 {remaining}", remaining=remaining)
            return text, text, pct
        return pct, pct, pct

    def _fit_progress_label(self, fm, width: float) -> tuple[str, int]:
        """挑一条放得下、且给进度条留出至少 24px 的文案；返回 (文案, 文字宽)。"""
        full, short, narrow = self._progress_texts()
        for label in (full, short, narrow):
            text_w = fm.horizontalAdvance(label) + 8
            if width - text_w >= 24:
                return label, text_w
        label = narrow
        return label, fm.horizontalAdvance(label) + 8

    def _paint_progress(self, p: QPainter, area: QRectF) -> None:
        """识别进度：一条细进度条 + 百分比 + 耗时 / 估算剩余（T120 / T128）。

        用户的要求是"在当前文字后面加个进度条、显示百分比"，而且**到 100% 才显示歌词**。
        所以这条只画在说明牌下方（没有词时）/ 卡片底部（重新生成时），不再写成右上角
        一个小角标 —— 角标和"还没开始 / 已结束"分不清，进度条一眼就知道走到哪了。
        剩余时间只写「约」：最后 10% 可能还要重听开头那一段（T125），不可能给出精确秒数。
        """
        if area.width() < 24 or self._progress < 0:
            return
        small = text_style.px_font(self.font(), typography.FONT_LYRICS_SOURCE)
        p.setFont(small)
        fm = p.fontMetrics()
        label, text_w = self._fit_progress_label(fm, area.width())
        bar = QRectF(area.left(), area.center().y() - 3.0,
                     max(24.0, area.width() - text_w), 6.0)
        p.setPen(Qt.NoPen)
        p.setBrush(_c(theme.LINE, 30))
        p.drawRoundedRect(bar, 3.0, 3.0)
        ratio = max(0, min(100, self._progress)) / 100.0
        fill = QRectF(bar.left(), bar.top(), bar.width() * ratio, bar.height())
        p.setBrush(_c(self._color, 220))
        p.drawRoundedRect(fill, 3.0, 3.0)
        p.setPen(QPen(_c(theme.MUTED, 210)))
        p.drawText(
            QRectF(bar.right() + 6.0, area.top(), text_w, area.height()),
            Qt.AlignLeft | Qt.AlignVCenter,
            label,
        )
