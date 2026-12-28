"""歌单命名对话框（新建 / 重命名共用）。

名称校验规则在领域层 `user_playlists.validate_name()`；这里只负责把错误码翻成一句
人话并拦住「确定」—— 用户不用等窗口关掉才知道名字哪里不对。
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from .. import user_playlists as up
from .i18n import tr


def name_error_text(code: str) -> str:
    """把领域层的名称错误码翻成当前语言的一句话（`NAME_OK` 返回空串）。"""
    return {
        up.ERR_EMPTY: tr("歌单名称不能为空"),
        up.ERR_LONG: tr("歌单名称最多 {n} 个字符").format(n=up.NAME_MAX),
        up.ERR_CHARS: tr('歌单名称不能包含 \\ / : * ? " < > | 或控制字符'),
        up.ERR_RESERVED: tr("「全部」和「收藏」是内置视图的名字，请换一个"),
        up.ERR_DUPLICATE: tr("已经有同名的歌单了，请换一个名字"),
        up.ERR_NOT_FOUND: tr("这个歌单已经不在了"),
    }.get(code, tr("歌单名称不可用，请换一个"))


class PlaylistNameDialog(QDialog):
    """一个带校验的取名框；`validate(name) -> (整理后的名字, 错误码)` 由调用方给。"""

    def __init__(self, parent=None, *, title: str, initial: str = "", validate=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self._validate = validate or (lambda value: up.validate_name(value))
        self._result = ""
        self._error_code = up.NAME_OK

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(8)
        layout.addWidget(QLabel(tr("歌单名称：")))
        self.edit = QLineEdit(str(initial or ""))
        self.edit.setPlaceholderText(tr("给歌单起个名字（最多 {n} 个字符）").format(n=up.NAME_MAX))
        self.edit.returnPressed.connect(self._on_ok)
        self.edit.textChanged.connect(self._on_text_changed)
        layout.addWidget(self.edit)
        self.error_label = QLabel("")
        self.error_label.setObjectName("timeLabel")
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_cancel = QPushButton(tr("取消"))
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_ok = QPushButton(tr("确定"))
        self.btn_ok.setObjectName("accent")
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self._on_ok)
        row.addWidget(self.btn_cancel)
        row.addWidget(self.btn_ok)
        layout.addLayout(row)
        self.setMinimumWidth(340)
        self.edit.setFocus()

    def _on_text_changed(self, text: str = "") -> None:
        """输入时清掉旧错误；超过上限立刻提示，不用等点「确定」。"""
        self._error_code = up.NAME_OK
        self.error_label.setText("")
        self.error_label.setVisible(False)
        if len(up.clean_name(text)) > up.NAME_MAX:
            self.error_label.setText(name_error_text(up.ERR_LONG))
            self.error_label.setVisible(True)

    def validate_now(self, text: str | None = None) -> str:
        """校验当前输入并显示错误；返回错误码（`NAME_OK` 表示可以提交）。"""
        value = self.edit.text() if text is None else text
        cleaned, code = self._validate(value)
        self._error_code = code
        if code == up.NAME_OK:
            self._result = cleaned
            self.error_label.setText("")
            self.error_label.setVisible(False)
        else:
            self.error_label.setText(name_error_text(code))
            self.error_label.setVisible(True)
        return code

    def _on_ok(self) -> None:
        if self.validate_now() == up.NAME_OK:
            self.accept()

    def name(self) -> str:
        """点「确定」之后的整理名（没通过校验时是空串）。"""
        return self._result
