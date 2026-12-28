"""F1「快捷键一览」：一张表说清这个程序到底认哪些键。

为什么要单独做一页：快捷键原来只散落在「关于」的一行字、菜单项后缀和 README 里，
用户按下 F1 什么也不会发生 —— 而"有哪些键"恰恰是最需要一处看全的东西。
（同一条纪律：能在界面上说清的事别只写在文档里。）

文案纪律：
* 每一行的**说明**都走 `tr()`，英文原文记在 `i18n_catalog.CATALOG` 里；
* 只列**真的有实现**的键（`tests/test_shortcuts.py` 会跟 `MainWindow._handle_key` /
  `_build_menu` 里的 QKeySequence 逐条比对），别在这里写"以后可能会有"的键；
* 图片墙的翻页 / 旋转 / 删除**故意不设快捷键**：那些按钮就在图片下面，键鼠两套
  反而让人记两遍。**Delete 键什么都不删**（T81）：删歌 / 删图只能按带"删除"
  字样的按钮，一次误触就少一张照片太糟。
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from .i18n import tr

# (按键, 说明) —— 中文字面量当 key，说明由 `shortcut_rows()` 翻成当前语言。
# 顺序按"上手频率"排：先播放，再跳转，最后才是设置 / 退出这类低频键。
SHORTCUT_ROWS: tuple[tuple[str, str], ...] = (
    ("空格", "播放 / 暂停"),
    ("← / →", "快退 / 快进 5 秒"),
    ("Ctrl+← / Ctrl+→", "上一首 / 下一首"),
    ("Ctrl+M", "切换播放模式"),
    ("Ctrl+V", "切换可视化 A / B"),
    ("F5", "重新扫描音乐 + 图片目录"),
    ("Ctrl+,", "打开设置"),
    ("F1", "打开这个快捷键一览"),
    ("Esc", "退出全屏看图 / 取消当前焦点"),
    ("Ctrl+Q", "退出程序"),
)


def shortcut_rows() -> list[tuple[str, str]]:
    """当前语言下的 (按键, 说明) 两列（按键名本身也要翻：中文「空格」= 英文 Space）。"""
    return [(tr(keys), tr(action)) for keys, action in SHORTCUT_ROWS]


def shortcut_keys() -> list[str]:
    """所有**写上界面**的按键名（原始中文，供测试对照代码里的快捷键）。"""
    return [keys for keys, _action in SHORTCUT_ROWS]


class ShortcutsDialog(QDialog):
    """一页只读的快捷键表 + 一句"图片墙用按钮"的说明。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("快捷键一览"))
        self.setMinimumWidth(460)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(10)

        title = QLabel(tr("键盘能做的事"))
        title.setObjectName("sectionTitle")
        root.addWidget(title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(7)
        grid.setColumnStretch(1, 1)
        self._rows: list[tuple[QLabel, QLabel]] = []
        for row, (keys, action) in enumerate(shortcut_rows()):
            key_label = QLabel(keys)
            key_label.setObjectName("timeLabel")
            key_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            act_label = QLabel(action)
            # 说明按控件宽度省略尾部：窄屏 / 大字号下不至于把对话框撑宽
            act_label.setWordWrap(True)
            self._rows.append((key_label, act_label))
            grid.addWidget(key_label, row, 0)
            grid.addWidget(act_label, row, 1)
        root.addLayout(grid)

        note = QLabel(
            tr("图片墙的「上一张 / 下一张 / 旋转 / 删除图片」都用图片下面那排按钮，"
               "没有快捷键 —— 那些操作只看一眼按钮上的字就够，不必记两个地方。")
        )
        note.setObjectName("timeLabel")
        note.setWordWrap(True)
        root.addWidget(note)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        close = QPushButton(tr("知道了"))
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        root.addLayout(buttons)
