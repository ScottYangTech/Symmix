"""统一导出播放列表：选择「我的收藏」或某张自建歌单，再另存为 M3U / M3U8。"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from .i18n import tr
from .arrow_widgets import ComboBox


class ExportPlaylistDialog(QDialog):
    """只负责选择导出来源；真正的列表内容与写盘在主窗口。"""

    def __init__(self, choices, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("导出播放列表"))
        self.setModal(True)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(10)
        root.addWidget(QLabel(tr("选择要导出的播放列表：")))
        self.combo = ComboBox()
        for choice_id, label in (choices or []):
            self.combo.addItem(str(label), str(choice_id))
        root.addWidget(self.combo)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.btn_cancel = QPushButton(tr("取消"))
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_export = QPushButton(tr("导出…"))
        self.btn_export.setObjectName("accent")
        self.btn_export.setDefault(True)
        self.btn_export.clicked.connect(self.accept)
        buttons.addWidget(self.btn_cancel)
        buttons.addWidget(self.btn_export)
        root.addLayout(buttons)

    def choice(self) -> str:
        return str(self.combo.currentData() or "")
