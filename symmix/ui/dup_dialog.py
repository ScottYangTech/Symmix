"""收藏里自己就同名的那些，先让用户定（T107）。

为什么要这个窗口：物化是往**一个扁平的收藏目录**里拷，而收藏清单里的文件来自四面八方
—— `D:\\曲库\\歌.mp3` 和 `E:\\备份\\歌.mp3` 都点过 ♥ 的话，两份会争同一个名字。
原来程序按收藏顺序直接拷：谁在前谁占原名，后一份悄悄变成 `歌 (2).mp3`，用户既不知道
收藏里藏着一对同名文件，也没机会说"这两个其实我只留一份"（他报的就是这件事：
`ui/conflict_dialog.py` 只比了"收藏 vs 收藏目录"，没有比"收藏 vs 收藏"）。

所以物化分两轮，这个窗口是第一轮：

1. **先把收藏内部的同名挑出来**（`materialize.find_source_duplicates()`），一条一组、
   **一组一页**（`QStackedWidget`）：一屏塞不下 N 份卡片时卡片自己折行、页里还能上下滚
   —— 用户定完一组就翻到下一组，框不会长到屏幕外面去；
2. 每组里每份文件先给一幅"看得见的东西"（音乐整曲波形 / 图片缩略图）+ 大小 /
   修改日期 / 时长 / 分辨率，点「用这一份」选谁占原名；
3. 两颗按钮决定其余几份怎么办：**「保留这一份，其余取消收藏」**（只是从收藏清单里去掉，
   硬盘上的文件一个字节都不动，也不拷进去）或者**「这一份用原名，其余都留着」**
   （其余拷成 `名字 (2)` / `(3)`…）；
4. 全部定完才进第二轮：跟收藏目录里现有的同名文件比（`ui/conflict_dialog.py`，T104）。

这一层只画界面：同名分组与数字由 `materialize.find_source_duplicates()` 在后台线程里
取好、预览由 `ui/materialize_job.load_preview()` 在同一个后台线程里算好
（`ui/materialize_job.SourceDupScan`），用户的选择原样交回主窗口。
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import materialize, theme
from ..util import format_time, size_text
from .conflict_dialog import ThumbPreview, _c, mtime_text, pixels_text
from .i18n import tr, trf
from .viz import PeakPreview

DIALOG_W = 900
DIALOG_H = 700
CARD_W = 260          # 一份卡片固定这么宽：三张一排刚好，第四张开始折行下移
PER_ROW = 3


def item_facts(item, kind: str) -> list[tuple[str, str]]:  # noqa: ANN001 - materialize.SourceItem
    """一份文件要给用户看的数字：`[(字段名, 值)]`。

    和比对框（`conflict_dialog.field_rows()`）取同一套字段、同一套格式化函数，
    这样第一轮和第二轮里"大小 / 修改日期"看起来是同一件事。
    字段名是中文原文，英文由 `tr()` 查词表（不变量 13）。
    """
    rows = [
        (tr("文件大小"), size_text(item.size)),
        (tr("修改日期"), mtime_text(item.mtime)),
    ]
    if kind == materialize.KIND_MUSIC:
        if item.seconds > 0:
            rows.append((tr("时长"), format_time(item.seconds)))
        return rows
    if item.pixels:
        rows.append((tr("分辨率"), pixels_text(item.pixels)))
    if item.frames > 1:
        rows.append((tr("动图帧数"), trf("{n} 帧", n=item.frames)))
    return rows


def short_path(path: str) -> str:
    """卡片上那行路径：太长的只留末尾几段（完整路径在 tooltip 里）。"""
    raw = str(path or "")
    parts = raw.replace("/", "\\").split("\\")
    tail = "\\".join([p for p in parts[-3:] if p])
    return tail or raw


class _ItemCard(QWidget):
    """同名组里的一份：预览 + 数字 + 「用这一份」按钮。

    选中与否**自己画**（`paintEvent` 里描一圈边框）：这颗按钮的含义是"这一份占原名"，
    光靠按钮文字改一下不够醒目 —— N 份长得差不多的卡片摆在一起，用户得一眼看出自己
    挑的是哪一张（色号一律取主题色，不变量 19）。
    """

    picked = Signal(str)

    def __init__(self, item, kind: str, preview=None, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.item = item
        self.kind = kind
        self.selected = False
        self.setFixedWidth(CARD_W)
        self.setObjectName("dupCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        data = preview or {}
        if kind == materialize.KIND_MUSIC:
            box = PeakPreview(self)
            box.set_peaks(data.get("peaks"))
        else:
            box = ThumbPreview(data.get("image"), self)
        layout.addWidget(box)

        grid = QGridLayout()
        grid.setContentsMargins(0, 2, 0, 2)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(2)
        for row, (name, value) in enumerate(item_facts(item, kind)):
            key = QLabel(name, self)
            key.setObjectName("timeLabel")
            val = QLabel(value, self)
            val.setObjectName("diffValue")
            grid.addWidget(key, row, 0)
            grid.addWidget(val, row, 1)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)

        path = QLabel(short_path(item.path), self)
        path.setObjectName("timeLabel")
        path.setWordWrap(True)
        # 长路径只占这一格：横向策略 Ignored，免得把整个框顶宽（§5-A）
        path.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        path.setToolTip(str(item.path))
        layout.addWidget(path)
        layout.addStretch(1)

        self.button = QPushButton(tr("用这一份"), self)
        self.button.setToolTip(tr("这一份保持原来的文件名，其余的按下面的选择处理"))
        self.button.clicked.connect(lambda: self.picked.emit(self.item.path))
        layout.addWidget(self.button)

    def set_selected(self, on: bool) -> None:
        on = bool(on)
        if on == self.selected:
            return
        self.selected = on
        self.button.setText(tr("✓ 用这一份") if on else tr("用这一份"))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: ANN001
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect().adjusted(1, 1, -2, -2)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(_c(theme.TEXT, 190), 2.0) if self.selected else QPen(_c(theme.LINE, 36), 1.0))
        p.drawRoundedRect(rect, 10.0, 10.0)
        p.end()


class _DupPage(QWidget):
    """一组同名文件占一页：小标题 + 折行的卡片 + 「这一份用原名」的选择。"""

    picked = Signal(str)

    def __init__(self, dup, parent=None, preview=None, wave_color=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.dup = dup
        self.selected = dup.paths[0] if dup.paths else ""
        self.cards: list[_ItemCard] = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)

        head = QLabel(trf("{n} 份文件都叫这个名字", n=len(dup.items)), self)
        head.setObjectName("sectionTitle")
        outer.addWidget(head)

        area = QScrollArea(self)
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        holder = QWidget(area)
        holder_layout = QVBoxLayout(holder)
        holder_layout.setContentsMargins(0, 0, 6, 0)
        holder_layout.setSpacing(0)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        seen = preview.get("items") if isinstance(preview, dict) else None
        for index, item in enumerate(dup.items):
            one = seen[index] if seen and index < len(seen) else None
            card = _ItemCard(item, dup.kind, one, holder)
            if wave_color is not None:
                box = card.findChild(PeakPreview)
                if box is not None:
                    box.set_color(wave_color)
            card.picked.connect(self._pick)
            self.cards.append(card)
            grid.addWidget(card, index // PER_ROW, index % PER_ROW)
        holder_layout.addLayout(grid)
        # 末尾留一块**弹性空白**：卡片按自己的 sizeHint 高（一行两三张一样高），
        # 多出来的高度落在下面那条空白里，别把卡片拉成一大块空板子
        holder_layout.addStretch(1)
        area.setWidget(holder)
        outer.addWidget(area, 1)

        self._refresh_selection()

    def _pick(self, path: str) -> None:
        self.selected = path
        self._refresh_selection()
        self.picked.emit(path)

    def _refresh_selection(self) -> None:
        for card in self.cards:
            card.set_selected(card.item.path == self.selected)


class SourceDupDialog(QDialog):
    """第一轮：收藏里自己就同名的，一组一页，逐组定"谁占原名、其余怎么办"。

    行为约定（`tests/test_dup_dialog.py` 钉着）：

    * 每组默认选**收藏清单里的第一份**占原名（`_DupPage.selected`），用户点一下别的就换；
    * 「保留这一份，其余取消收藏」记 `keep_one`，「这一份用原名，其余都留着」记 `keep_all`；
      记完这一组就从页面栈里摘掉、翻到下一组，全部定完 `accept()`；
    * 「剩下的都按『都保留』」= 剩下的每一组都让第一份占原名、其余都留着（收藏清单不动）；
    * 关窗口 / Esc / 「取消这次物化」= `cancelled=True`，这次一个文件都不拷。
    """

    def __init__(self, dups, parent=None, previews=None, wave_color=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.dups = list(dups or [])
        self.previews = list(previews or [])
        self.wave_color = wave_color
        self.decisions: dict[str, dict] = {}
        self.cancelled = False
        self._total = len(self.dups)
        self._pages: list[_DupPage] = []
        self.setWindowTitle(tr("收藏里有同名文件"))
        self.setMinimumSize(DIALOG_W, DIALOG_H)
        self.resize(DIALOG_W, DIALOG_H)
        self._build_ui()
        self._refresh_footer()
        # 英文那排按钮比中文宽一倍：框的**最小宽度**必须够它，否则最右边那颗会被裁掉
        # （§5-A：一排控件放不下时 QHBoxLayout 会静默压窄，文字被省略成"Cancel thi…"）。
        # 不能只信 `setMinimumSize(DIALOG_W, DIALOG_H)` —— 那只管 900px 这个下限。
        need = max(DIALOG_W, self.minimumSizeHint().width())
        self.setMinimumWidth(need)
        self.resize(need, DIALOG_H)

    # ---------------------------------------------------------------- 界面
    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 12)
        outer.setSpacing(8)

        title = QLabel(trf("收藏里有 {n} 组同名文件", n=self._total), self)
        title.setObjectName("title")
        title.setWordWrap(True)
        title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        outer.addWidget(title)

        hint = QLabel(
            tr("收藏目录是一个平铺的文件夹：名字一样的两份文件放进去，只能有一份用原名，"
               "其余的会变成 名字 (2)、名字 (3)…。所以先把这些名字定下来。"),
            self,
        )
        hint.setObjectName("timeLabel")
        hint.setWordWrap(True)
        # 这句话英文比中文长一倍：横向策略 Ignored，让它按框宽折行（§5-A）
        hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        outer.addWidget(hint)

        self.stack = QStackedWidget(self)
        for index, dup in enumerate(self.dups):
            preview = self.previews[index] if index < len(self.previews) else None
            page = _DupPage(dup, self, preview, self.wave_color)
            self._pages.append(page)
            self.stack.addWidget(page)
        outer.addWidget(self.stack, 1)

        # 进度单独占一行：英文那句「Group 1 of 1 (1 still to decide)」有 380px 宽，
        # 挤在按钮那一排里会把整个框的**最小宽度**顶到 1500px（框会长到屏幕外面去，
        # §5-A 的"这一排最小宽度 = 各控件 minimumSizeHint 之和"）。
        self.count_label = QLabel("", self)
        self.count_label.setObjectName("timeLabel")
        outer.addWidget(self.count_label)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        bottom.addStretch(1)
        keep_all_rest = QPushButton(tr("剩下的都按「都保留」"), self)
        keep_all_rest.setToolTip(
            tr("剩下的每一组都让第一份用原名，其余拷成 名字 (2)…，收藏里一个都不少")
        )
        keep_all_rest.clicked.connect(self.keep_all_rest)
        self.keep_one_button = QPushButton(tr("保留这一份，其余取消收藏"), self)
        self.keep_one_button.setToolTip(
            tr("其余那几份从收藏里去掉（硬盘上的文件不动，只是不再收藏），也不拷进收藏目录")
        )
        self.keep_one_button.clicked.connect(lambda: self.decide(materialize.DUP_KEEP_ONE))
        self.keep_all_button = QPushButton(tr("这一份用原名，其余都留着"), self)
        self.keep_all_button.setToolTip(
            tr("这一份保持原名，其余拷过去时改名为 名字 (2)…，收藏里一个都不少")
        )
        self.keep_all_button.clicked.connect(lambda: self.decide(materialize.DUP_KEEP_ALL))
        cancel = QPushButton(tr("取消这次物化"), self)
        cancel.setToolTip(tr("一个文件都不拷，收藏清单也保持原样"))
        cancel.clicked.connect(self.reject)
        bottom.addWidget(keep_all_rest)
        bottom.addWidget(self.keep_one_button)
        bottom.addWidget(self.keep_all_button)
        bottom.addWidget(cancel)
        outer.addLayout(bottom)

    # ---------------------------------------------------------------- 决定
    def current_page(self) -> _DupPage | None:
        page = self.stack.currentWidget()
        return page if isinstance(page, _DupPage) else None

    def decide(self, how: str) -> None:
        """把当前这一组定下来；翻到下一组，全部定完就关窗。"""
        page = self.current_page()
        if page is None:
            self.accept()
            return
        picked = page.selected or (page.dup.paths[0] if page.dup.paths else "")
        self.decisions[str(page.dup.name).lower()] = {
            "which": picked,
            "how": how if how in materialize.DUP_HOWS else materialize.DUP_KEEP_ALL,
        }
        self.stack.removeWidget(page)
        page.setParent(None)
        page.deleteLater()
        self._pages = [p for p in self._pages if p is not page]
        if self.stack.count() == 0:
            self.accept()
            return
        self._refresh_footer()

    def keep_all_rest(self) -> None:
        """剩下的每一组都按"第一份占原名 + 其余都留着"记下（收藏清单一个字不动）。"""
        for page in list(self._pages):
            if not page.dup.paths:
                continue
            self.decisions[str(page.dup.name).lower()] = {
                "which": page.dup.paths[0],
                "how": materialize.DUP_KEEP_ALL,
            }
        for page in list(self._pages):
            self.stack.removeWidget(page)
            page.setParent(None)
            page.deleteLater()
        self._pages = []
        self.accept()

    def _refresh_footer(self) -> None:
        left = max(0, self.stack.count())
        index = min(self._total, self._total - left + 1)
        self.count_label.setText(
            trf("第 {index} 组 / 共 {total} 组（还有 {left} 组待决定）",
                index=index, total=self._total, left=left)
        )

    def reject(self) -> None:
        # 关窗口 / Esc / 「取消这次物化」都是同一个意思：这次别拷
        self.cancelled = True
        super().reject()
