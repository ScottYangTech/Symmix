"""图片备注的展示条与编辑框（T140 / T140 修订）。

* `SlideNoteBar`：图片下面一条**固定三行高**的展示区（高度按正文 `lineSpacing` 算，
  不写死像素）。布局保留用户自己的换行；**所有可见行**统一加粗并用主窗口配色
  （与歌词同一套色链），不再只高亮"当前行"；不超过三行时静态显示，超过三行时
  开头停 `TOP_HOLD_MS`（1.5 秒）后每 `LINE_SCROLL_MS`（4 秒）平滑上滚一行（行间不停），到底停
  `END_HOLD_MS`（1.5 秒）后跳回开头（方案 A）。轮播暂停时**备注照样滚**（用户明确要求：
  暂停是图片不换，不是备注不能动）。看全文仍走旁边的「备注」按钮。
  它和图片墙、说明行都是独立控件：备注画在图片外面，绝不盖住照片（同 T39）。
* `NoteEditDialog`：`QTextEdit` + `0 / 500` 计数器 + 保存 / 取消 / 清除备注。
  字数上限在这里就截住，保存时 `notes.normalize_text()` 还会再兜一次底。
"""
from __future__ import annotations

import os
import time

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen, QTextLayout, QTextOption
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .. import theme
from ..notes import NOTE_MAX_CHARS
from . import text_style
from .i18n import tr, trf


class SlideNoteBar(QWidget):
    """图片下方固定三行高的备注展示条（没有备注时由主窗口 hide 掉）。"""

    LINES = 3
    PAD_X = 18
    PAD_TOP = 6
    PAD_BOTTOM = 6

    # 自动滚动的时间账（用户定的）：滚一行 4 秒；开头停 1.5 秒再起步，
    # 到底停 1.5 秒后回开头（行与行之间不再另停，否则一行就变成 5.5 秒了）。
    LINE_SCROLL_MS = 4000.0
    TOP_HOLD_MS = 1500.0
    END_HOLD_MS = 1500.0
    TICK_MS = 33

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._text = ""
        self._accent = QColor(theme.ACCENT)
        self._lines: list[str] = []
        self._wrap_width = -1.0
        self._line_h = 0
        self._height = 0
        self._index = 0          # 当前行（静止时就是最上面那一行）
        self._offset = 0.0       # 行内滚动进度 0~1（1 表示已经滚到下一行）
        self._phase = "hold"     # hold / scroll
        self._phase_ms = 0.0
        self._layout_stale = True
        self._last_tick = time.monotonic()
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setVisible(False)
        self._timer = QTimer(self)
        self._timer.setInterval(self.TICK_MS)
        self._timer.timeout.connect(self._on_tick)
        self._ensure_layout(reset=True)

    # ------------------------------------------------------------ Qt 基本接口
    def sizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        return QSize(0, self._height)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        return QSize(0, self._height)

    def line_height(self) -> int:
        """一行占的逻辑高度（正文粗体 `lineSpacing()`，三行总高由它算出来）。"""
        self._ensure_layout()
        return self._line_h

    def expected_height(self) -> int:
        """三行视口应有的高度：上下留白 + 3 × 行高（不写死像素）。"""
        self._ensure_layout()
        return self.PAD_TOP + self.LINES * self._line_h + self.PAD_BOTTOM

    def _fonts(self):
        base = text_style.body_font(self.font())
        bold = text_style.body_font(self.font(), bold=True)
        return base, bold

    def _ensure_layout(self, *, reset: bool = False) -> None:
        """按当前字体 / 宽度重新算行高与折行；只有真的变了才动状态并 `update()`。

        只有明确要求 `reset=True`（换图 / 改备注 / 显式 `reset_scroll()`）才把滚动
        进度清零。字体 / 宽度变化（`resizeEvent`、`changeEvent` 的 `FontChange`
        重套 QSS 时会反复触发）只重算折行并把位置夹回合法范围 —— 以前这里无条件
        `_reset_scroll_state()`，界面每抖一次宽度就把长备注打回第一行，用户永远
        看不到第 4 行之后（T140 修订续）。
        """
        _base, bold = self._fonts()
        fm = QFontMetrics(bold)
        line_h = max(1, fm.lineSpacing())
        changed = False
        if line_h != self._line_h:
            self._line_h = line_h
            height = self.PAD_TOP + self.LINES * line_h + self.PAD_BOTTOM
            if height != self._height:
                self._height = height
                self.setFixedHeight(height)
                self.updateGeometry()
            changed = True
        width = float(max(0, self.width() - 2 * self.PAD_X))
        if width != self._wrap_width:
            self._wrap_width = width
            changed = True
        if changed or reset or self._layout_stale:
            self._lines = self._wrap_text(self._text, width, bold)
            self._layout_stale = False
            if reset:
                self._reset_scroll_state()
            else:
                self._clamp_scroll_state()
            self.update()

    def _wrap_text(self, text: str, width: float, measure_font) -> list[str]:
        """把备注折成视觉行：**保留用户自己的换行**，长段落再按宽度折行。

        用粗体量宽（当前行是粗体）：这样任何一行变成当前行时都不会比量宽时更宽、
        被裁掉一截。逐段用 `QTextLayout` 折行，空段落保留成空行。
        """
        if not text:
            return []
        lines: list[str] = []
        usable = max(40.0, width)
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        for paragraph in text.split("\n"):
            if not paragraph:
                lines.append("")
                continue
            layout = QTextLayout(paragraph, measure_font)
            layout.setTextOption(option)
            layout.beginLayout()
            wrapped: list[str] = []
            while True:
                line = layout.createLine()
                if not line.isValid():
                    break
                line.setLineWidth(usable)
                start = line.textStart()
                raw = paragraph[start:start + line.textLength()]
                wrapped.append(raw.rstrip())
            layout.endLayout()
            lines.extend(wrapped or [""])
        return lines

    # ------------------------------------------------------------ 内容 / 颜色
    def set_note(self, text: str) -> None:
        text = str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
        if text == self._text:
            return
        self._text = text
        self._layout_stale = True
        self._ensure_layout(reset=True)
        self._sync_timer()
        self.update()

    def note_text(self) -> str:
        """完整备注原文（画出来的字读不回来，测试要能断言）。"""
        return self._text

    def set_accent(self, color: str) -> None:
        """当前行的颜色（与歌词当前句同一套色链）。即使色值没变也重画：
        换主题时主窗口会再推一次，非当前行的 `theme.TEXT` 可能已经变了。"""
        col = QColor(color)
        if col.isValid():
            self._accent = col
        self.update()

    def accent_color(self) -> QColor:
        return QColor(self._accent)

    def line_count(self) -> int:
        """折行之后一共有多少视觉行（保留换行、按宽度折行）。"""
        self._ensure_layout()
        return len(self._lines)

    def wrapped_lines(self) -> list[str]:
        self._ensure_layout()
        return list(self._lines)

    def needs_scroll(self) -> bool:
        return self.line_count() > self.LINES

    def timer_active(self) -> bool:
        return self._timer.isActive()

    def current_line(self) -> int:
        """当前高亮行（顶部那一行）的下标。"""
        return self._index

    def scroll_offset(self) -> float:
        return self._offset

    def reset_scroll(self) -> None:
        """回到第一行重新开始（换图 / 改备注 / 首次显示时用）。"""
        self._reset_scroll_state()
        self._last_tick = time.monotonic()
        self._sync_timer()
        self.update()

    def _reset_scroll_state(self) -> None:
        self._index = 0
        self._offset = 0.0
        self._phase = "hold"
        self._phase_ms = 0.0

    def _clamp_scroll_state(self) -> None:
        """宽度 / 字体变了之后把滚动位置夹回新折行的合法范围，不重启计时。"""
        if len(self._lines) <= self.LINES:
            self._reset_scroll_state()
            return
        max_index = self._max_index()
        if self._index > max_index:
            self._index = max_index
            self._offset = 0.0
            self._phase = "hold"
            self._phase_ms = 0.0
        elif self._index >= max_index:
            # 已经在最后一行：停住等 END_HOLD_MS 再回到开头，别停在"滚动中"。
            self._offset = 0.0
            if self._phase != "hold":
                self._phase = "hold"
                self._phase_ms = 0.0

    # ------------------------------------------------------------ 滚动状态机
    def _max_index(self) -> int:
        return max(0, len(self._lines) - self.LINES)

    def _sync_timer(self) -> None:
        """只有**超过三行**且控件看得见时才走表；静态短备注不许空转。"""
        if len(self._lines) > self.LINES and self.isVisible():
            if not self._timer.isActive():
                self._last_tick = time.monotonic()
                self._timer.start()
        else:
            self._timer.stop()

    def _on_tick(self) -> None:
        now = time.monotonic()
        dt = max(0.0, (now - self._last_tick) * 1000.0)
        self._last_tick = now
        if dt <= 0.0:
            return
        # 系统休眠 / 卡顿之后别一口气跳过好几行：一帧最多按 0.25 秒算。
        self.advance(min(dt, 250.0))

    def advance(self, ms: float) -> None:
        """推进滚动状态机 `ms` 毫秒（独立出来给测试确定性驱动）。"""
        if ms <= 0.0 or len(self._lines) <= self.LINES:
            return
        remaining = float(ms)
        changed = False
        guard = 0
        while remaining > 1e-9 and guard < 1000:
            guard += 1
            if self._phase == "hold":
                at_end = self._index >= self._max_index()
                limit = self.END_HOLD_MS if at_end else self.TOP_HOLD_MS
                need = limit - self._phase_ms
                if remaining < need:
                    self._phase_ms += remaining
                    remaining = 0.0
                else:
                    remaining -= need
                    self._phase_ms = 0.0
                    if at_end:
                        # 方案 A：到底停一下，直接跳回第一行（不再反向滚回去）
                        self._index = 0
                        self._offset = 0.0
                        self._phase = "hold"
                        changed = True
                    else:
                        self._phase = "scroll"
            else:
                need = self.LINE_SCROLL_MS - self._phase_ms
                if remaining < need:
                    self._phase_ms += remaining
                    self._offset = self._phase_ms / self.LINE_SCROLL_MS
                    remaining = 0.0
                else:
                    remaining -= need
                    self._phase_ms = 0.0
                    self._offset = 0.0
                    self._index += 1
                    # 还没到底就立刻接着滚下一行：每行 4 秒，行间不另停。
                    at_end = self._index >= self._max_index()
                    self._phase = "hold" if at_end else "scroll"
                    changed = True
                changed = True
        if changed:
            self.update()


    # ------------------------------------------------------------ 绘制
    def paintEvent(self, event) -> None:  # noqa: ANN001
        self._ensure_layout()
        if not self._lines:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        _base, bold = self._fonts()
        body = QRectF(
            self.PAD_X,
            self.PAD_TOP,
            float(max(1, self.width() - 2 * self.PAD_X)),
            float(max(1, self._height - self.PAD_TOP - self.PAD_BOTTOM)),
        )
        line_h = float(self._line_h)
        p.save()
        p.setClipRect(body)
        for i, text in enumerate(self._lines):
            top = self.PAD_TOP + (i - self._index - self._offset) * line_h
            if top + line_h <= body.top() or top >= body.bottom():
                continue
            # 所有可见行统一用备注强调色 + 粗体（与歌词同一套色链），不再只亮"当前行"。
            p.setFont(bold)
            p.setPen(QPen(self._accent))
            if text:
                p.drawText(
                    QRectF(self.PAD_X, top, body.width(), line_h),
                    Qt.AlignLeft | Qt.AlignVCenter,
                    text,
                )
        p.restore()
        p.end()

    # ------------------------------------------------------------ 事件
    def resizeEvent(self, event) -> None:  # noqa: ANN001
        super().resizeEvent(event)
        self._ensure_layout()
        self._sync_timer()

    def showEvent(self, event) -> None:  # noqa: ANN001
        super().showEvent(event)
        self._ensure_layout()
        self._sync_timer()

    def hideEvent(self, event) -> None:  # noqa: ANN001
        self._timer.stop()
        super().hideEvent(event)

    def changeEvent(self, event) -> None:  # noqa: ANN001
        super().changeEvent(event)
        # 字号 / 字体变了（DPI、QSS 重套）要重新量行高与折行，否则三行会被裁掉半行。
        if event is not None and event.type() == QEvent.Type.FontChange:
            self._layout_stale = True
            # 字体 / QSS 变了只重算折行与行高，**不许**把滚动进度清零。
            self._ensure_layout()
            self._sync_timer()


class NoteEditDialog(QDialog):
    """查看 / 编辑一张图片的备注。`action` = save / clear / cancel。"""

    def __init__(self, path: str, text: str = "", parent=None) -> None:
        super().__init__(parent)
        self._path = path
        self.action = "cancel"
        self._clamping = False
        self.setWindowTitle(tr("图片备注"))
        self.setModal(True)
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        name = QLabel(os.path.basename(path) or path)
        name.setToolTip(path)
        layout.addWidget(name)

        hint = QLabel(trf("给这张图片写备注（最多 {limit} 字）：", limit=NOTE_MAX_CHARS))
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.edit = QTextEdit()
        self.edit.setAcceptRichText(False)
        self.edit.setPlainText(str(text or ""))
        self.edit.setMinimumHeight(150)
        self.edit.textChanged.connect(self._on_text_changed)
        layout.addWidget(self.edit, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.counter = QLabel()
        row.addWidget(self.counter)
        row.addStretch(1)
        self.btn_clear = QPushButton(tr("清除备注"))
        self.btn_clear.clicked.connect(self._clear)
        row.addWidget(self.btn_clear)
        self.btn_cancel = QPushButton(tr("取消"))
        self.btn_cancel.clicked.connect(self.reject)
        row.addWidget(self.btn_cancel)
        self.btn_save = QPushButton(tr("保存"))
        self.btn_save.setObjectName("accent")
        self.btn_save.clicked.connect(self._save)
        row.addWidget(self.btn_save)
        layout.addLayout(row)

        self._update_counter()
        self.edit.setFocus()

    def note_text(self) -> str:
        return self.edit.toPlainText()

    def _update_counter(self) -> None:
        self.counter.setText(f"{len(self.edit.toPlainText())} / {NOTE_MAX_CHARS}")

    def _on_text_changed(self) -> None:
        if self._clamping:
            return
        text = self.edit.toPlainText()
        if len(text) > NOTE_MAX_CHARS:
            self._clamping = True
            try:
                self.edit.setPlainText(text[:NOTE_MAX_CHARS])
                cursor = self.edit.textCursor()
                cursor.movePosition(cursor.MoveOperation.End)
                self.edit.setTextCursor(cursor)
            finally:
                self._clamping = False
        self._update_counter()

    def _save(self) -> None:
        self.action = "save"
        self.accept()

    def _clear(self) -> None:
        self.action = "clear"
        self.accept()

