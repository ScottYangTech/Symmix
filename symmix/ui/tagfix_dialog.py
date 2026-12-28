"""乱码标签批量修复窗口：左边是现在的乱码，右边是修好的样子，改完可一键回退。

三个刻意的设计：
* **模态窗口**：处理完关掉它才回得到播放首页，避免边修边播看到半截状态；
* **左侧现状 / 右侧效果** 并排，一眼就能判断"这改得对不对"，不用逐首点开看；
* 所有按钮都在底部明摆着，**不做右键菜单**（右键要两次点击，按钮一次）。
"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from .. import tagfix
from . import threads as ui_threads


class _ScanThread(QThread):
    progress = Signal(int, int)
    done = Signal(list)

    def __init__(self, paths: list, parent=None) -> None:
        super().__init__(parent)
        self.paths = paths
        ui_threads.track(self)      # 退出时统一停机，见 symmix/ui/threads.py（T44）

    def run(self) -> None:
        try:
            items = tagfix.scan_paths(
                self.paths,
                progress=self.progress.emit,
                cancel=self.isInterruptionRequested,   # 关窗口时别硬扫完再退
            )
        except Exception:
            items = []
        self.done.emit(items)


class _ApplyThread(QThread):
    progress = Signal(int, int)
    done = Signal(list)

    def __init__(self, items: list, parent=None) -> None:
        super().__init__(parent)
        self.items = items
        ui_threads.track(self)

    def run(self) -> None:
        try:
            tagfix.apply_items(
                self.items,
                progress=lambda done, total, item: self.progress.emit(done, total),
                # 停在两个文件之间是安全的（每个文件的写入 + 校验 + 回滚自成一体）
                cancel=self.isInterruptionRequested,
            )
        finally:
            self.done.emit(self.items)


class _RevertThread(QThread):
    progress = Signal(int, int)
    done = Signal(list)

    def __init__(self, items: list, only_bad: bool, parent=None) -> None:
        super().__init__(parent)
        self.items = items
        self.only_bad = only_bad
        ui_threads.track(self)

    def run(self) -> None:
        try:
            tagfix.revert_items(
                self.items,
                only_bad=self.only_bad,
                progress=lambda done, total, item: self.progress.emit(done, total),
                cancel=self.isInterruptionRequested,
            )
        finally:
            self.done.emit(self.items)


class TagFixDialog(QDialog):
    """独立窗口：扫描 → 勾选 → 修复 → 播放自检 → 报告 / 回退。"""

    changed = Signal()      # 真的写过（或回退过）文件时发一次，主窗口据此重扫

    def __init__(self, paths: list, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("修复中文乱码标签")
        self.setModal(True)
        self.resize(1120, 730)

        self.items: list = []
        self._thread = None
        self._active: list = []
        self._row_of: dict = {}
        self._busy = False
        self._dirty = False

        self._build_ui()
        self._start_scan(list(paths))

    # ------------------------------------------------------------ 界面
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        title = QLabel(
            "左侧是文件里现在存的乱码，右侧是修复后要写入的内容。\n"
            "确认无误再点「开始修复」：改之前会把原标签备份到程序目录；"
            "只要这个窗口没关，随时可以在右下角「全部回退」。"
        )
        title.setWordWrap(True)
        layout.addWidget(title)

        # 英语注释（界面本身保持中文）：这个窗口修的是"中文标签被当成西文编码"的乱码，
        # 外文曲目基本用不上。先说清楚，免得英文用户对着满屏中文发懵、更不敢点。
        note = QLabel(
            "English: this tool repairs mojibake ID3 tags — a problem specific to Chinese "
            "(and other CJK) metadata. If your music has no Chinese tags, you can close "
            "this window."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color:#9aa7b0;")
        layout.addWidget(note)

        self.info = QLabel("正在扫描…")
        self.info.setStyleSheet("color:#8fdcff;")
        layout.addWidget(self.info)

        self.table = QTableWidget(0, 3, self)
        self.table.setHorizontalHeaderLabels(["当前显示（乱码）", "修复后", "状态"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(True)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        layout.addWidget(self.table, 1)

        self.progress = QProgressBar(self)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.tip = QLabel("")
        self.tip.setStyleSheet("color:#9aa7b0;")
        layout.addWidget(self.tip)

        self.result = QLabel("")
        self.result.setWordWrap(True)
        self.result.setStyleSheet("color:#c8d4dc;")
        layout.addWidget(self.result)

        bottom = QHBoxLayout()
        self.btn_all = QPushButton("全选", self)
        self.btn_all.clicked.connect(lambda: self._check_all(True))
        self.btn_none = QPushButton("全不选", self)
        self.btn_none.clicked.connect(lambda: self._check_all(False))
        bottom.addWidget(self.btn_all)
        bottom.addWidget(self.btn_none)
        bottom.addStretch(1)

        self.btn_fix = QPushButton("开始修复", self)
        self.btn_fix.setDefault(True)
        self.btn_fix.clicked.connect(self._start_fix)
        bottom.addWidget(self.btn_fix)

        self.btn_revert_bad = QPushButton("只回退异常项", self)
        self.btn_revert_bad.clicked.connect(lambda: self._start_revert(True))
        bottom.addWidget(self.btn_revert_bad)

        self.btn_revert_all = QPushButton("全部回退", self)
        self.btn_revert_all.clicked.connect(lambda: self._start_revert(False))
        bottom.addWidget(self.btn_revert_all)

        self.btn_report = QPushButton("导出报告…", self)
        self.btn_report.clicked.connect(self._export)
        bottom.addWidget(self.btn_report)

        self.btn_close = QPushButton("关闭", self)
        self.btn_close.clicked.connect(self.reject)
        bottom.addWidget(self.btn_close)
        layout.addLayout(bottom)

        for button in (
            self.btn_all, self.btn_none, self.btn_fix, self.btn_revert_bad,
            self.btn_revert_all, self.btn_report,
        ):
            button.setEnabled(False)

    # ------------------------------------------------------------ 扫描
    def _start_scan(self, paths: list) -> None:
        self._busy = True
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)            # 扫描阶段不知道总数，用"忙碌"样式
        self.info.setText(f"正在扫描 {len(paths)} 个文件的标签，请稍候…")
        self._refresh_buttons()
        thread = _ScanThread(paths, self)
        thread.progress.connect(self._on_scan_progress)
        thread.done.connect(self._on_scan_done)
        self._thread = thread
        thread.start()

    def _on_scan_progress(self, done: int, total: int) -> None:
        self.tip.setText(f"已扫描 {done} / {total} 个文件…")

    def _on_scan_done(self, items: list) -> None:
        self.items = items
        self._row_of = {item.path: row for row, item in enumerate(items)}
        self._busy = False
        self.progress.setVisible(False)
        self.progress.setRange(0, 100)
        self.tip.setText("")
        self._fill_table()
        count, size = tagfix.backup_stats()
        backup_note = (
            f"备份目录已有 {count} 个文件（{size / 1048576:.1f} MB，更早的备份不会被自动回退）"
            if count
            else "备份目录为空"
        )
        if items:
            fixable = sum(1 for item in items if item.status == "pending")
            note = f"发现 {len(items)} 首标签乱码"
            if fixable < len(items):
                note += f"（可修复 {fixable} 首，{len(items) - fixable} 首是只读文件）"
            self.info.setText(f"{note} · {backup_note}")
        else:
            self.info.setText(f"没有发现乱码标签，不需要修复 · {backup_note}")
        self._refresh_buttons()

    def _fill_table(self) -> None:
        self.table.setRowCount(len(self.items))
        for row, item in enumerate(self.items):
            before = QTableWidgetItem(item.before_text())
            before.setFlags(before.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            before.setCheckState(Qt.Checked)
            before.setForeground(QColor("#ff9b9b"))
            before.setToolTip(item.path)
            self.table.setItem(row, 0, before)

            after = QTableWidgetItem(item.after_text())
            after.setForeground(QColor("#6ee7b7"))
            self.table.setItem(row, 1, after)

            status = QTableWidgetItem(tagfix.STATUS_LABELS.get(item.status, item.status))
            self.table.setItem(row, 2, status)
        self.table.resizeRowsToContents()

    def _check_all(self, checked: bool) -> None:
        for row, item in enumerate(self.items):
            if item.status != "pending":
                continue
            cell = self.table.item(row, 0)
            if cell is not None:
                cell.setCheckState(Qt.Checked if checked else Qt.Unchecked)

    def _selected(self) -> list:
        out = []
        for row, item in enumerate(self.items):
            cell = self.table.item(row, 0)
            if cell is not None and cell.checkState() == Qt.Checked and item.status == "pending":
                out.append(item)
        return out

    def _refresh_row(self, row: int) -> None:
        if not (0 <= row < len(self.items)):
            return
        item = self.items[row]
        cell = self.table.item(row, 0)
        if cell is not None and item.status != "pending":
            cell.setCheckState(Qt.Unchecked)
            cell.setFlags(cell.flags() & ~Qt.ItemIsUserCheckable)
        status = self.table.item(row, 2)
        if status is not None:
            status.setText(tagfix.STATUS_LABELS.get(item.status, item.status))
            status.setToolTip(item.message)
            color = {
                "fixed": "#6ee7b7",
                "warned": "#f5d67b",
                "failed": "#ff8080",
                "reverted": "#9aa7b0",
                "skipped": "#f5d67b",
                "missing": "#f5d67b",     # 文件已经不在硬盘上，回退时被跳过
            }.get(item.status, "#c8d4dc")
            status.setForeground(QColor(color))

    # ------------------------------------------------------------ 修复
    def _start_fix(self) -> None:
        chosen = self._selected()
        if not chosen:
            QMessageBox.information(self, "没有勾选", "请先勾选要修复的文件（默认全部勾选）。")
            return
        answer = QMessageBox.question(
            self,
            "确认修复",
            f"即将修改 {len(chosen)} 个文件的 ID3 标签（只动标题 / 艺术家 / 专辑）。\n\n"
            "· 封面、歌词、ID3v1 等其它内容原样保留，音频数据一个字节都不会动；\n"
            "· 写之前先把原标签备份到程序目录，任何一首出错都会自动回滚；\n"
            "· 每首写完都回读校验 + 解码自检（相当于试播放开头 3 秒）；\n"
            "· 只读文件会自动跳过（在资源管理器里去掉「只读」后可再修）；\n"
            "· 全部完成会出一份报告，也可以随时「全部回退」。\n\n继续吗？",
        )
        if answer != QMessageBox.Yes:
            return
        self._active = chosen
        self._busy = True
        self.progress.setVisible(True)
        self.progress.setRange(0, len(chosen))
        self.progress.setValue(0)
        self._refresh_buttons()
        thread = _ApplyThread(chosen, self)
        thread.progress.connect(self._on_fix_progress)
        thread.done.connect(self._on_fix_done)
        self._thread = thread
        thread.start()

    def _on_fix_progress(self, done: int, total: int) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        if 0 < done <= len(self._active):
            item = self._active[done - 1]
            row = self._row_of.get(item.path)
            if row is not None:
                self._refresh_row(row)
            self.tip.setText(f"正在修复 {done} / {total}：{item.name}")

    def _on_fix_done(self, items: list) -> None:
        self._busy = False
        self._dirty = True
        self.progress.setVisible(False)
        self.tip.setText("")
        for item in self.items:
            row = self._row_of.get(item.path)
            if row is not None:
                self._refresh_row(row)
        self.result.setText("修复完成 —— " + tagfix.summary_text(self.items))
        self._refresh_buttons()

    # ------------------------------------------------------------ 回退
    def _start_revert(self, only_bad: bool) -> None:
        """回退**本次窗口里修复过**的文件（「只回退异常项」= 只回退自检有警告的）。

        为什么不再"把备份目录里的历史备份一起还原"（T48）：那些文件是上一轮、
        甚至上一次开机修的，这期间很可能被改名、移动、删除过 —— 用户在眼前这张
        列表里根本看不到它们，点一下却会改动一堆看不见的文件（用户原话：
        "对客户不可见和不可预知"）。所以回退只对"列表里刚修过、状态还写着已修复"
        的条目生效，动作和屏幕上看到的一一对应。
        """
        wanted = ("warned",) if only_bad else ("fixed", "warned")
        targets = [item for item in self.items if item.status in wanted]
        if not targets:
            if only_bad:
                QMessageBox.information(
                    self,
                    "没有异常项",
                    "没有自检异常的文件。\n写入失败的条目在写入当时就已经自动回滚了，不用再处理。",
                )
                return
            count, _ = tagfix.backup_stats()
            extra = (
                f"\n\n备份目录里还有 {count} 个更早的备份（上一次修复留下的）。"
                "那些文件现在可能已经被改名或删除，所以程序不会替你批量还原；"
                f"确需找回请到：\n{tagfix.BACKUP_DIR}"
                if count
                else ""
            )
            QMessageBox.information(
                self,
                "没有可回退的文件",
                "这个窗口里没有刚修复过、还能回退的文件。\n"
                "「全部回退」只回退本窗口里修复过的条目；关掉窗口或重启程序之后，"
                "旧备份不再被自动恢复（那样会改动你看不见的文件）。" + extra,
            )
            return

        label = "异常项" if only_bad else "已修复的文件"
        names = [item.name for item in targets]
        shown = "\n".join(f"· {n}" for n in names[:5])
        if len(names) > 5:
            shown += f"\n· …等 {len(names)} 个"
        gone = [item for item in targets if not os.path.isfile(item.path)]
        note = (
            f"\n\n其中 {len(gone)} 个文件已经不在硬盘上了，会被跳过（不会新建文件）。"
            if gone
            else ""
        )
        answer = QMessageBox.question(
            self,
            "确认回退",
            f"将把下面 {len(targets)} 个{label}恢复成修复前的标签（又会变成乱码）：\n"
            f"{shown}{note}\n\n继续吗？",
        )
        if answer != QMessageBox.Yes:
            return
        self._active = targets
        self._busy = True
        self.progress.setVisible(True)
        self.progress.setRange(0, len(targets))
        self.progress.setValue(0)
        self._refresh_buttons()
        thread = _RevertThread(targets, only_bad, self)
        thread.progress.connect(self._on_revert_progress)
        thread.done.connect(self._on_revert_done)
        self._thread = thread
        thread.start()

    def _on_revert_progress(self, done: int, total: int) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        if 0 < done <= len(self._active):
            item = self._active[done - 1]
            row = self._row_of.get(item.path)
            if row is not None:
                self._refresh_row(row)
            self.tip.setText(f"正在回退 {done} / {total}：{item.name}")

    def _on_revert_done(self, items: list) -> None:
        self._busy = False
        self._dirty = True
        self.progress.setVisible(False)
        self.tip.setText("")
        for item in self.items:
            row = self._row_of.get(item.path)
            if row is not None:
                self._refresh_row(row)
        self.result.setText("回退完成 —— " + tagfix.summary_text(self.items))
        self._refresh_buttons()

    # ------------------------------------------------------------ 报告 / 关闭
    def _export(self) -> None:
        default = os.path.join(os.path.expanduser("~"), "Desktop", "symmix_tagfix_报告.csv")
        path, _ = QFileDialog.getSaveFileName(self, "导出修复报告", default, "CSV 文件 (*.csv)")
        if not path:
            return
        try:
            tagfix.write_report(self.items, path)
        except OSError as exc:
            QMessageBox.warning(self, "导出失败", f"写不了这个位置：{exc}")
            return
        self.result.setText(f"报告已导出：{path}")

    def _refresh_buttons(self) -> None:
        if self._busy:
            for button in (
                self.btn_all, self.btn_none, self.btn_fix, self.btn_revert_bad,
                self.btn_revert_all, self.btn_report,
            ):
                button.setEnabled(False)
            self.btn_close.setEnabled(False)
            return
        has = bool(self.items)
        self.btn_all.setEnabled(has)
        self.btn_none.setEnabled(has)
        self.btn_fix.setEnabled(any(item.status == "pending" for item in self.items))
        self.btn_revert_bad.setEnabled(any(item.status == "warned" for item in self.items))
        # 「全部回退」只回退**本窗口里刚修过**的条目（T48）：列表里没有就置灰。
        # 以前这里看的是"备份目录里有没有文件"，于是列表空着、按钮照样亮，
        # 点下去会把上一次修复留下的备份悄悄还原 —— 用户看不到、也预料不到。
        self.btn_revert_all.setEnabled(
            any(item.status in ("fixed", "warned") for item in self.items)
        )
        self.btn_report.setEnabled(has)
        self.btn_close.setEnabled(True)

    def _confirm_close(self) -> bool:
        if self._busy:
            QMessageBox.information(self, "正在处理", "这一批还没处理完，请等进度条走完再关闭。")
            return False
        if self._dirty:
            count, size = tagfix.backup_stats()
            if count:
                box = QMessageBox(self)
                box.setWindowTitle("备份怎么处理")
                box.setText(
                    "备份保存在：\n"
                    f"{tagfix.BACKUP_DIR}\n"
                    f"（{count} 个文件，{size / 1048576:.1f} MB）\n\n"
                    "保留备份：文件留在上面这个目录里，需要时可以手工找回"
                    "（程序不会再自动回退更早的备份）。\n"
                    "删除备份：省空间，但改完就定下来了。"
                )
                keep = box.addButton("保留备份", QMessageBox.AcceptRole)
                drop = box.addButton("删除备份", QMessageBox.DestructiveRole)
                box.addButton("取消", QMessageBox.RejectRole)
                box.exec()
                if box.clickedButton() is drop:
                    tagfix.clear_backups()
                elif box.clickedButton() is not keep:
                    return False
            self._dirty = False
            self.changed.emit()
        return True

    def reject(self) -> None:
        if self._confirm_close():
            super().reject()

    def closeEvent(self, event) -> None:  # noqa: ANN001
        if self._confirm_close():
            event.accept()
        else:
            event.ignore()




