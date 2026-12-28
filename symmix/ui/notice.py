"""顶部红色提示条：只负责“显眼地写一句要紧的话”，不掺任何业务判断。

为什么单独一个控件：删歌和删图是两件事，提示必须各出现在自己的那半边
（左半音乐、右半图片），否则同一条红字挂在窗口正中，用户分不清到底删了哪个。
于是同款控件建两条实例，谁的事写谁的。
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget


class NoticeBar(QWidget):
    """一条红色提示：新提示立刻覆盖旧的并重新计时，到点自己消失。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("noticeBar")
        self.setStyleSheet(
            "#noticeBar { background: rgba(255, 77, 79, 0.12);"
            " border: 1px solid rgba(255, 77, 79, 0.45); border-radius: 8px; }"
            "#noticeText { color: #ff4d4f; font-weight: 700; }"
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(8)
        self.text_label = QLabel("")
        self.text_label.setObjectName("noticeText")
        self.text_label.setWordWrap(True)
        self.text_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        row.addWidget(self.text_label, 1)
        self.setVisible(False)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide_now)

    def show_text(self, text: str, seconds: float = 0.0) -> None:
        """显示一条提示。`seconds <= 0` 表示一直留着，直到下一条或手动收起。"""
        self.text_label.setText(text)
        self.setVisible(True)
        if seconds and seconds > 0:
            self._timer.start(int(seconds * 1000))
        else:
            self._timer.stop()

    def hide_now(self) -> None:
        self._timer.stop()
        self.setVisible(False)

    @property
    def text(self) -> str:
        return self.text_label.text()
