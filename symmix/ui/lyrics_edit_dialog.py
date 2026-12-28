"""「编辑歌词」窗口（T120）：像改表格一样改歌词，时间点只读。

用户的原话是"最好像 Excel 表格那样以两列显示：左边时间点（灰色、仅供查看），
右边歌词内容（允许修改）"。所以这里用 `QTableWidget`：

* **左列只读**：时间点是模型对齐出来的，改错了整首歌的歌词就全错位；真要重排时间轴
  应该走「重新生成」而不是手改一个数字；
* **右列可编辑**：一句一行，回车换到下一行；支持自己加行 / 删行（识别漏句时用）；
* 窗口是**应用级模态 + 置顶**：改完才能回去继续操作（用户点名要的，免得被主窗口盖住）。

保存只写 `<程序目录>\\lyrics\\` 里的镜像（`LyricsStore.write_text`），
音乐目录一个字节都不动；写进去之后 `edited=True`，自动识别再也不覆盖它（不变量 40④）。
"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import theme
from ..lyrics import Lyrics, LyricLine
from .i18n import tr

# `03:25.40` / `[03:25.40]` / `3:25`（允许用户从 LRC 里复制粘贴带括号的那种）
_TIME = re.compile(r"^\s*\[?(\d{1,4}):([0-5]?\d)(?:[.:](\d{1,3}))?\]?\s*$")


def parse_time(text: str) -> float | None:
    """把表格里的一格时间读成秒；读不出来返回 `None`（**不猜**）。"""
    hit = _TIME.match(str(text or ""))
    if not hit:
        return None
    fraction = hit.group(3) or ""
    frac = int(fraction) / (10 ** len(fraction)) if fraction else 0.0
    return int(hit.group(1)) * 60 + int(hit.group(2)) + frac


def format_time(seconds: float) -> str:
    value = max(0.0, round(float(seconds or 0.0) * 100) / 100)
    minutes = int(value // 60)
    return "%02d:%05.2f" % (minutes, value - minutes * 60)


class LyricsEditDialog(QDialog):
    """两列表格：时间点（只读灰字）/ 歌词（可改）。`exec()` 返回 `Accepted` 才保存。"""

    def __init__(self, lyrics: Lyrics | None, *, title: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("编辑歌词") if not title else tr("编辑歌词") + "：" + str(title))
        # 用户点名要"保持在最前面"：不然改到一半去点主窗口，这个框就沉到后面去了。
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.resize(760, 480)
        self.setMinimumSize(560, 320)
        self._timed = True if lyrics is None else bool(lyrics.timed)
        self._restore_requested = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(8)
        hint = QLabel(tr(
            "左边的时间点只供查看；改右边一列，保存后另存为副本并立即生效（原歌词保留，可点「恢复原来歌词」回去）。"
            "整首歌词偏早 / 偏晚时，可用下面的时间按钮只给这首歌整体挪动时间轴。"
        ))
        hint.setObjectName("timeLabel")
        hint.setWordWrap(True)
        outer.addWidget(hint)

        self.timing_bar = QWidget(self)
        timing_layout = QVBoxLayout(self.timing_bar)
        timing_layout.setContentsMargins(0, 0, 0, 0)
        timing_layout.setSpacing(6)
        info_row = QHBoxLayout()
        info_row.setSpacing(8)
        info_row.addWidget(QLabel(tr("整首时间偏移（只影响这首歌）：")))
        self.shift_label = QLabel("")
        self.shift_label.setObjectName("timeLabel")
        info_row.addWidget(self.shift_label)
        info_row.addStretch(1)
        self.btn_shift_reset = QPushButton(tr("重置时间"))
        self.btn_shift_reset.clicked.connect(self.reset_times)
        info_row.addWidget(self.btn_shift_reset)
        timing_layout.addLayout(info_row)
        timing_row = QHBoxLayout()
        timing_row.setSpacing(6)
        self.btn_shift_early_1 = QPushButton(tr("提前 1 秒"))
        self.btn_shift_early_h = QPushButton(tr("提前 0.5 秒"))
        self.btn_shift_early_t = QPushButton(tr("提前 0.1 秒"))
        self.btn_shift_late_t = QPushButton(tr("推后 0.1 秒"))
        self.btn_shift_late_h = QPushButton(tr("推后 0.5 秒"))
        self.btn_shift_late_1 = QPushButton(tr("推后 1 秒"))
        self._shift_buttons = [
            self.btn_shift_early_1,
            self.btn_shift_early_h,
            self.btn_shift_early_t,
            self.btn_shift_late_t,
            self.btn_shift_late_h,
            self.btn_shift_late_1,
            self.btn_shift_reset,
        ]
        self.btn_shift_early_1.clicked.connect(lambda: self.shift_all(-1.0))
        self.btn_shift_early_h.clicked.connect(lambda: self.shift_all(-0.5))
        self.btn_shift_early_t.clicked.connect(lambda: self.shift_all(-0.1))
        self.btn_shift_late_t.clicked.connect(lambda: self.shift_all(0.1))
        self.btn_shift_late_h.clicked.connect(lambda: self.shift_all(0.5))
        self.btn_shift_late_1.clicked.connect(lambda: self.shift_all(1.0))
        for button in self._shift_buttons[:-1]:
            timing_row.addWidget(button)
        timing_row.addStretch(1)
        timing_layout.addLayout(timing_row)
        self.shift_bar = self.timing_bar
        outer.addWidget(self.timing_bar)

        self.table = QTableWidget(0, 2, self)
        self.table.setHorizontalHeaderLabels([tr("时间点（只读）"), tr("歌词内容")])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.SelectedClicked
            | QAbstractItemView.EditKeyPressed
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 104)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        outer.addWidget(self.table, 1)

        self.error = QLabel("")
        self.error.setObjectName("timeLabel")
        self.error.setWordWrap(True)
        outer.addWidget(self.error)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.btn_add = QPushButton(tr("加一行"))
        self.btn_add.clicked.connect(self.add_row)
        self.btn_remove = QPushButton(tr("删除选中行"))
        self.btn_remove.clicked.connect(self.remove_selected)
        self.btn_restore = QPushButton(tr("恢复原来歌词"))
        self.btn_restore.clicked.connect(self._on_restore)
        self.btn_restore.setEnabled(False)
        buttons.addWidget(self.btn_add)
        buttons.addWidget(self.btn_remove)
        buttons.addWidget(self.btn_restore)
        buttons.addStretch(1)
        self.btn_cancel = QPushButton(tr("取消"))
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_save = QPushButton(tr("保存"))
        self.btn_save.setObjectName("accent")
        self.btn_save.clicked.connect(self._on_save)
        buttons.addWidget(self.btn_cancel)
        buttons.addWidget(self.btn_save)
        outer.addLayout(buttons)

        self._fill(lyrics)
        self._shift_total = 0.0
        self._sync_shift_label()
        if not self._timed:
            for button in self._shift_buttons:
                button.setEnabled(False)
            self.shift_label.setEnabled(False)
            self.shift_label.setText(tr("纯文本歌词没有时间轴可调"))

    def set_can_restore(self, can_restore: bool) -> None:
        """有没有手改前的原版可恢复（由主窗口按 `LyricsStore.can_restore()` 推进来）。"""
        self.btn_restore.setEnabled(bool(can_restore))

    def _on_restore(self) -> None:
        if not self.btn_restore.isEnabled():
            return
        self._restore_requested = True
        self.accept()

    def restore_requested(self) -> bool:
        return bool(self._restore_requested)

    # ---------------------------------------------------------------- 表格
    def _fill(self, lyrics: Lyrics | None) -> None:
        rows = list(lyrics.lines) if lyrics is not None else []
        if not rows:
            rows = [LyricLine(0.0, "")]
        for line in rows:
            self._append_row(line.text, line.time if self._timed else None)

    def _append_row(self, text: str = "", seconds: float | None = None) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        if self._timed:
            time_text = format_time(0.0 if seconds is None else seconds)
        else:
            time_text = "—"
        stamp = QTableWidgetItem(time_text)
        # 时间点只读：去掉 `ItemIsEditable`，颜色压成次要文字色（灰）。
        stamp.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        stamp.setForeground(QColor(theme.MUTED))
        # 原始时间留在 item 数据里，「重置时间」靠它恢复（反复挪动不会累积误差）。
        stamp.setData(Qt.UserRole, 0.0 if seconds is None else float(seconds))
        self.table.setItem(row, 0, stamp)
        self.table.setItem(row, 1, QTableWidgetItem(str(text or "")))
        self.table.setCurrentCell(row, 1)

    def add_row(self) -> None:
        """加一行：时间默认接在最后一行之后（识别漏句时最常用）。"""
        seconds = 0.0
        if self._timed and self.table.rowCount():
            last = parse_time(self.table.item(self.table.rowCount() - 1, 0).text())
            seconds = (last or 0.0) + 3.0
        self._append_row("", seconds)

    def remove_selected(self) -> None:
        rows = sorted({index.row() for index in self.table.selectedIndexes()}, reverse=True)
        for row in rows:
            self.table.removeRow(row)

    # ---------------------------------------------------------- 整首时间调整
    def _sync_shift_label(self) -> None:
        value = float(getattr(self, "_shift_total", 0.0) or 0.0)
        sign = "+" if value >= 0 else "−"
        self.shift_label.setText(
            tr("当前偏移：{value} 秒").format(value=f"{sign}{abs(value):.2f}")
        )

    def shift_all(self, delta: float) -> None:
        """只给这一首歌的整体时间轴挪动 `delta` 秒（保存进 `.edited.lrc`，不改全局设置）。"""
        if not self._timed:
            return
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is None:
                continue
            seconds = parse_time(item.text())
            if seconds is None:
                continue
            item.setText(format_time(max(0.0, seconds + float(delta))))
        self._shift_total = float(getattr(self, "_shift_total", 0.0) or 0.0) + float(delta)
        self._sync_shift_label()

    def reset_times(self) -> None:
        """恢复到打开窗口时的原始时间点（之后再按整体偏移重新调）。"""
        if not self._timed:
            return
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is None:
                continue
            base = item.data(Qt.UserRole)
            if base is None:
                continue
            item.setText(format_time(float(base)))
        self._shift_total = 0.0
        self._sync_shift_label()

    # ---------------------------------------------------------------- 保存
    def collect(self) -> Lyrics | None:
        """读表格 → `Lyrics`；有任何一格时间读不出来就返回 `None` 并写内联错误。"""
        lines: list[LyricLine] = []
        for row in range(self.table.rowCount()):
            text = str((self.table.item(row, 1) or QTableWidgetItem("")).text()).strip()
            if not text:
                continue
            if not self._timed:
                lines.append(LyricLine(0.0, text))
                continue
            raw = (self.table.item(row, 0) or QTableWidgetItem("")).text()
            seconds = parse_time(raw)
            if seconds is None:
                self.error.setText(
                    tr("第 {row} 行的时间格式不对：写成 03:25.40 这样（分钟:秒.百分秒）").format(
                        row=row + 1
                    )
                )
                self.table.setCurrentCell(row, 0)
                return None
            lines.append(LyricLine(seconds, text))
        lines.sort(key=lambda line: line.time)
        return Lyrics(lines=lines, timed=self._timed, source="imported")

    def _on_save(self) -> None:
        parsed = self.collect()
        if parsed is None:
            return
        self._result = parsed
        self.accept()

    def result_lyrics(self) -> Lyrics | None:
        return getattr(self, "_result", None)
