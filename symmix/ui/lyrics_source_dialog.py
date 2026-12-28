"""歌词来源选择窗口（T154）：顶层三类 + 本地歌词二级选择。

顶层只给用户三件事：**本地歌词 / 联网（LRCLIB）/ 本地生成**（外加取消）。
「本地歌词」按钮上直接写清现在有几份可用；有多份时再开第二个窗口，把
「类型 / 文件名 / 有没有时间轴 / 几行」摊开让用户挑。上次选过的那一份只做
默认高亮，不锁死 —— 用户随时能改选别的本地来源。

这一层只画界面：候选由 `lyrics.collect_local_lyrics_sources()` 只读探测好，
主窗口把用户选中的那份原样拿回去写镜像；无头环境由主窗口直接短路，不建本窗口。
"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from .i18n import tr, trf


def local_kind_label(kind: str) -> str:
    """本地来源类型的人话名字（界面与状态行共用）。"""
    if kind == "embedded":
        return tr("内嵌歌词")
    if kind == "sidecar":
        return tr("歌曲旁边的文件")
    if kind == "reference":
        return tr("参考歌词目录")
    return tr("本地歌词")


def local_source_line(candidate: dict) -> str:
    """二级选择里的一行：类型 · 文件名 · 时间轴 · 行数。"""
    kind = local_kind_label(str(candidate.get("kind") or ""))
    name = str(candidate.get("name") or os.path.basename(str(candidate.get("path") or "")))
    timing = tr("带时间轴") if candidate.get("timed") else tr("纯文本（无时间轴）")
    try:
        lines = int(candidate.get("lines") or 0)
    except (TypeError, ValueError):
        lines = 0
    return f"{kind} · {name} · {timing} · {trf('{n} 行', n=lines)}"




class LocalLyricsChoiceDialog(QDialog):
    """本地歌词二级选择：列出每一份的元数据，上次选过的默认高亮。"""

    def __init__(self, candidates, *, preferred_key: str = "", parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setWindowTitle(tr("选择本地歌词"))
        self.setModal(True)
        self.setMinimumWidth(560)
        self._candidates = [dict(item) for item in (candidates or [])]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        title = QLabel(tr("这首歌有多份本地歌词，请选择这次使用哪一份："))
        title.setWordWrap(True)
        layout.addWidget(title)

        self.list = QListWidget(self)
        self.list.setObjectName("localLyricsChoices")
        self.list.setSelectionMode(QListWidget.SingleSelection)
        self.list.setMinimumHeight(140)
        select_row = 0
        for index, candidate in enumerate(self._candidates):
            item = QListWidgetItem(local_source_line(candidate))
            item.setData(Qt.UserRole, index)
            item.setToolTip(str(candidate.get("path") or ""))
            self.list.addItem(item)
            if preferred_key and str(candidate.get("key") or "") == preferred_key:
                select_row = index
        self.list.setCurrentRow(select_row)
        self.list.itemDoubleClicked.connect(lambda _item: self.accept())
        layout.addWidget(self.list, 1)

        hint = QLabel(tr("选好以后程序只把这一份抄进歌词目录；音乐目录里的文件不会被改动。"))
        hint.setObjectName("timeLabel")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_cancel = QPushButton(tr("取消"))
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_ok = QPushButton(tr("使用这一份"))
        self.btn_ok.setObjectName("accent")
        self.btn_ok.clicked.connect(self.accept)
        row.addWidget(self.btn_cancel)
        row.addWidget(self.btn_ok)
        layout.addLayout(row)

    @property
    def candidates(self) -> list[dict]:
        return [dict(item) for item in self._candidates]

    def selected_index(self) -> int:
        row = self.list.currentRow()
        if 0 <= row < len(self._candidates):
            return row
        return 0

    def selected_candidate(self) -> dict | None:
        if not self._candidates:
            return None
        return dict(self._candidates[self.selected_index()])

    def choose(self, index: int) -> None:
        """测试 / 代码里直接指定选哪一行（越界夹回第一行）。"""
        if not self._candidates:
            return
        self.list.setCurrentRow(max(0, min(len(self._candidates) - 1, int(index))))

def regenerate_local_label(candidates) -> str:
    """顶层「本地歌词」按钮文字：0 份不可用 / 1 份写明类型 / 多份写数量。"""
    items = list(candidates or [])
    if not items:
        return tr("本地歌词（没有可用来源）")
    if len(items) == 1:
        return trf("本地歌词（{kind}）", kind=local_kind_label(str(items[0].get("kind") or "")))
    return trf("本地歌词（{n} 份可选）", n=len(items))



class RegenerateChoiceDialog(QDialog):
    """「重新生成」顶层选择：本地歌词 / 联网（LRCLIB）/ 本地生成 / 取消。"""

    def __init__(self, candidates=None, *, online_available: bool = True, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setWindowTitle(tr("重新生成歌词"))
        self.setModal(True)
        self.setMinimumWidth(520)
        self._candidates = [dict(item) for item in (candidates or [])]
        self.choice = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        title = QLabel(tr("请选择这次使用哪一份歌词："))
        title.setWordWrap(True)
        layout.addWidget(title)

        hint = QLabel(
            tr("确认后会先清空程序里这首歌的旧歌词（包括你手改过的副本），再按所选来源重建；"
               "音乐目录里的文件不会动。")
        )
        hint.setObjectName("timeLabel")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.btn_local = QPushButton(regenerate_local_label(self._candidates))
        self.btn_local.setEnabled(bool(self._candidates))
        self.btn_local.clicked.connect(lambda: self._pick("local"))
        layout.addWidget(self.btn_local)

        self.btn_online = QPushButton(tr("联网（LRCLIB）"))
        self.btn_online.setEnabled(bool(online_available))
        self.btn_online.clicked.connect(lambda: self._pick("online"))
        layout.addWidget(self.btn_online)

        self.btn_analyze = QPushButton(tr("本地生成"))
        self.btn_analyze.clicked.connect(lambda: self._pick("analyze"))
        layout.addWidget(self.btn_analyze)

        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_cancel = QPushButton(tr("取消"))
        self.btn_cancel.clicked.connect(self.reject)
        row.addWidget(self.btn_cancel)
        layout.addLayout(row)

    def _pick(self, choice: str) -> None:
        self.choice = choice
        self.accept()
