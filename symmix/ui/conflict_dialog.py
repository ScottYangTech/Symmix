"""同名文件比对窗口（T104）：左边这次要拷进去的，右边收藏目录里现有的。

为什么要这个窗口：物化是**只拷贝**，可收藏目录里可能已经有一份**同名但内容不同**的
文件（用户自己修过那张图、或者两首歌恰好同名）。原来只有一句"X 个同名文件另存了一份"
—— 用户不知道两份差在哪儿，也就没法判断该不该留两份。这里把两份摊开：

* **左 = 这次要拷进去的**（源文件），**右 = 收藏目录里现有的**（会被覆盖的那份）；
* 每一条先给一幅"看得见的东西"：**音乐画整曲波形**（`viz.PeakPreview`，和主界面
  整曲波形同一套画法）、**图片画缩略图**；读不出来的那一侧画一句"读不出…"；
* 图下面列**真的不一样**的那几项（`materialize.diff_fields()`）：大小 / 修改日期是通用的，
  音乐再看时长，图片再看分辨率 / 动图帧数；
* 每个文件两个按钮：「覆盖」= 左压右；「不覆盖」= 右边不动、左边改名 `名字 (2)` 存进去，
  两个都留着。**默认不覆盖**（不变量 39：绝不覆盖是底线，覆盖只能是用户亲手点的）；
* 「全部覆盖」/「全部不覆盖」一次处理剩下的所有条目；
* 关掉窗口 = 「取消这次物化」：一个文件都不拷（比"悄悄按默认值拷了"安全）。

这一层只画界面：比对数据由 `materialize.find_conflicts()` 在后台线程里取好、
预览由 `ui/materialize_job.load_preview()` 在同一个后台线程里算好
（`ui/materialize_job.ConflictScan`），用户的选择原样交回主窗口。
"""
from __future__ import annotations

import os
import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .. import materialize, theme
from ..util import format_time, size_text
from .i18n import tr, trf
from .viz import PeakPreview

DIALOG_W = 880
DIALOG_H = 660
CARD_MIN_H = 120
# 缩略图的高度：比波形高（照片要看得出是同一张图的两个版本），又不至于两张卡
# 就把框撑到屏幕外面去（两张卡 + 标题 + 按钮 ≈ 700px，768 高的笔记本放得下）
THUMB_H = 132


def mtime_text(stamp: float) -> str:
    """修改时间（本地时区，精确到分钟 —— 比对时秒没有意义）。"""
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(float(stamp)))
    except (OSError, ValueError, OverflowError):
        return "?"


def pixels_text(pixels) -> str:  # noqa: ANN001 - (宽, 高) 或 None
    if not pixels:
        return tr("读不出来")
    return f"{int(pixels[0])}×{int(pixels[1])}"


def field_rows(conflict) -> list[tuple[str, str, str]]:  # noqa: ANN001
    """`[(字段名, 左边(这次要拷进去的), 右边(收藏目录里现有的))]`，只列不一样的项。

    纯函数：不建控件、不读配置，测试直接调它（`tests/test_conflict_dialog.py`）。
    字段名是中文原文，英文由 `tr()` 查词表（不变量 13）。
    """
    left = {
        materialize.FIELD_SIZE: size_text(conflict.source_size),
        materialize.FIELD_MTIME: mtime_text(conflict.source_mtime),
        materialize.FIELD_SECONDS: format_time(conflict.source_seconds),
        materialize.FIELD_PIXELS: pixels_text(conflict.source_pixels),
        materialize.FIELD_FRAMES: trf("{n} 帧", n=conflict.source_frames),
    }
    right = {
        materialize.FIELD_SIZE: size_text(conflict.existing_size),
        materialize.FIELD_MTIME: mtime_text(conflict.existing_mtime),
        materialize.FIELD_SECONDS: format_time(conflict.existing_seconds),
        materialize.FIELD_PIXELS: pixels_text(conflict.existing_pixels),
        materialize.FIELD_FRAMES: trf("{n} 帧", n=conflict.existing_frames),
    }
    names = {
        materialize.FIELD_SIZE: tr("文件大小"),
        materialize.FIELD_MTIME: tr("修改日期"),
        materialize.FIELD_SECONDS: tr("时长"),
        materialize.FIELD_PIXELS: tr("分辨率"),
        materialize.FIELD_FRAMES: tr("动图帧数"),
    }
    return [
        (names[key], left[key], right[key]) for key in materialize.diff_fields(conflict)
    ]


def _c(color: str, alpha: int) -> QColor:
    """主题色 + 透明度（自绘控件一律这么取色，别写死色号，不变量 19）。"""
    col = QColor(color)
    col.setAlpha(alpha)
    return col


class ThumbPreview(QWidget):
    """一张缩略图（T104）：比对框里左右各一张，等比缩放、居中。

    只负责画：图像由后台线程用 `QImageReader` 降采样读好（`materialize_job.load_preview()`），
    这里再转成 `QPixmap` —— `QPixmap` 只能在 GUI 线程建，所以不给后台线程碰。
    """

    HEIGHT = THUMB_H

    def __init__(self, image: QImage | None = None, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._pix: QPixmap | None = None
        self._scaled: QPixmap | None = None
        self._scaled_key: tuple[int, int] | None = None
        self.setMinimumHeight(self.HEIGHT)
        self.setMaximumHeight(self.HEIGHT)
        self.set_image(image)

    def set_image(self, image: QImage | None) -> None:
        self._pix = None if image is None or image.isNull() else QPixmap.fromImage(image)
        self._scaled = None
        self._scaled_key = None
        self.update()

    @property
    def has_image(self) -> bool:
        return self._pix is not None

    def _fit(self) -> QPixmap | None:
        """按当前控件尺寸等比缩好的一张（尺寸没变就复用，别在每次重绘里重缩）。"""
        if self._pix is None:
            return None
        key = (self.width(), self.height())
        if self._scaled_key != key or self._scaled is None:
            self._scaled = self._pix.scaled(
                max(1, key[0] - 8), max(1, key[1] - 8),
                Qt.KeepAspectRatio, Qt.SmoothTransformation,
            )
            self._scaled_key = key
        return self._scaled

    def paintEvent(self, event) -> None:  # noqa: ANN001
        w = float(self.width())
        h = float(self.height())
        if w < 24 or h < 8:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        outer = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        p.setPen(Qt.NoPen)
        p.setBrush(_c(theme.LINE, 12))
        p.drawRoundedRect(outer, 8.0, 8.0)
        p.setPen(QPen(_c(theme.LINE, 40), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(outer, 8.0, 8.0)

        pix = self._fit()
        if pix is None:
            # 读不出来也要说一句：一块空框会被当成"这张图是全黑"
            p.setPen(QPen(_c(theme.MUTED, 165)))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, tr("读不出图片"))
            p.end()
            return
        p.drawPixmap(int((w - pix.width()) / 2.0), int((h - pix.height()) / 2.0), pix)
        p.end()


class _ConflictCard(QWidget):
    """一条冲突：文件名 + 左右两份的预览 + "哪里不一样" + 下面两颗按钮。"""

    def __init__(self, conflict, dialog, preview=None, wave_color=None) -> None:  # noqa: ANN001
        super().__init__(dialog)
        self.conflict = conflict
        self.setMinimumHeight(CARD_MIN_H)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 10)
        layout.setSpacing(6)

        name = QLabel(conflict.name, self)
        name.setObjectName("title")
        name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        layout.addWidget(name)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(4)
        left_head = QLabel(tr("这次要拷进去的"), self)
        left_head.setObjectName("sectionTitle")
        right_head = QLabel(tr("收藏目录里现有的"), self)
        right_head.setObjectName("sectionTitle")
        for head in (left_head, right_head):
            head.setWordWrap(True)
            head.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        mark = QLabel("≠", self)
        mark.setObjectName("diffMark")
        mark.setAlignment(Qt.AlignCenter)
        grid.addWidget(left_head, 0, 1)
        grid.addWidget(mark, 0, 2)
        grid.addWidget(right_head, 0, 3)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        # 中间记号列钉一个固定宽度：不然每条冲突的"右边那一列"起点会差几个像素，
        # 上下两张卡片看起来像没对齐
        grid.setColumnMinimumWidth(2, 24)

        # 先摆"看得见的那一份"（音乐 = 整曲波形、图片 = 缩略图），再把不一样的数字
        # 列在它下面 —— 用户是照着图决定该留哪一份的，数字只是注脚（T104）
        left_box, right_box = self._preview_boxes(preview, wave_color)
        first_row = 1
        if left_box is not None:
            grid.addWidget(left_box, 1, 1)
            grid.addWidget(right_box, 1, 3)
            first_row = 2
            self.setMinimumHeight(CARD_MIN_H + left_box.HEIGHT)

        for row, (label, mine, theirs) in enumerate(field_rows(conflict), start=first_row):
            key = QLabel(label, self)
            key.setObjectName("timeLabel")
            mine_label = QLabel(mine, self)
            mine_label.setObjectName("diffValue")
            mine_label.setWordWrap(True)
            row_mark = QLabel("≠", self)
            row_mark.setObjectName("diffMark")
            row_mark.setAlignment(Qt.AlignCenter)
            theirs_label = QLabel(theirs, self)
            theirs_label.setObjectName("diffValue")
            theirs_label.setWordWrap(True)
            for value in (mine_label, theirs_label):
                # 两列等宽、都按框宽折行：Ignored 让"最小宽度"不随文字长短变化，
                # 于是两张卡片的两列起点一致（同不变量 18 的教训）
                value.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            grid.addWidget(key, row, 0)
            grid.addWidget(mine_label, row, 1)
            grid.addWidget(row_mark, row, 2)
            grid.addWidget(theirs_label, row, 3)
        layout.addLayout(grid)

        paths = QLabel(f"{conflict.source}\n{conflict.existing}", self)
        paths.setObjectName("timeLabel")
        paths.setWordWrap(True)
        # 两条绝对路径很长：横向策略必须是 Ignored，否则这个标签会按"最长那一行"把
        # 整个框顶宽（离屏环境没有中文字体时更夸张，同不变量 18 的教训）
        paths.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        layout.addWidget(paths)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        overwrite = QPushButton(tr("覆盖"), self)
        overwrite.setToolTip(tr("用左边这份替换收藏目录里右边那份"))
        overwrite.clicked.connect(
            lambda: dialog.decide(conflict, materialize.CONFLICT_OVERWRITE)
        )
        keep = QPushButton(tr("不覆盖（两个都留着）"), self)
        keep.setObjectName("accent")
        keep.setToolTip(
            trf("右边那份不动，这份改名为 {name} 再放进去", name=dialog.renamed_name(conflict))
        )
        keep.clicked.connect(lambda: dialog.decide(conflict, materialize.CONFLICT_RENAME))
        buttons.addStretch(1)
        buttons.addWidget(overwrite)
        buttons.addWidget(keep)
        layout.addLayout(buttons)

        line = QFrame(self)
        line.setFrameShape(QFrame.HLine)
        line.setObjectName("conflictLine")
        layout.addWidget(line)

    def _preview_boxes(self, preview, wave_color):  # noqa: ANN001 - dict | None, str | None
        """左右两份的预览控件；没有可画的数据就返回 `(None, None)`（卡片退回纯文字）。

        为什么允许退回纯文字：某一侧解码失败 / 后台没算出预览时，框仍然要弹得出来
        （"不能因为一首歌标签坏了就让人没法做决定"），这时只摆数字，用户照样能选。
        """
        data = preview or {}
        left = data.get("left") or {}
        right = data.get("right") or {}
        if self.conflict.kind == materialize.KIND_IMAGE:
            left_image, right_image = left.get("image"), right.get("image")
            if left_image is None and right_image is None:
                return None, None
            return ThumbPreview(left_image, self), ThumbPreview(right_image, self)
        left_peaks, right_peaks = left.get("peaks"), right.get("peaks")
        if left_peaks is None and right_peaks is None:
            return None, None
        boxes = []
        for peaks in (left_peaks, right_peaks):
            box = PeakPreview(self)
            if wave_color is not None:
                # 和主界面整曲波形同一个色：这张框里的波形就是"那首歌的波形"
                box.set_color(wave_color)
            box.set_peaks(peaks)
            boxes.append(box)
        return boxes[0], boxes[1]


class ConflictDialog(QDialog):
    """逐个问「覆盖还是不覆盖」；`decisions` 是结果，`cancelled` 表示这次别拷。"""

    def __init__(self, conflicts, parent=None, previews=None, wave_color=None) -> None:  # noqa: ANN001
        """`previews` 与 `conflicts` 一一对应（`materialize_job.conflict_preview()` 的结果），
        `wave_color` 是主界面整曲波形现在的颜色（两条预览波形跟着它）。
        """
        super().__init__(parent)
        self.setWindowTitle(tr("同名文件：覆盖还是都留着"))
        self.resize(DIALOG_W, DIALOG_H)
        self.decisions: dict[str, str] = {}     # 小写文件名 -> CONFLICT_*
        self.cancelled = False
        self._cards: list[_ConflictCard] = []
        self._build_ui(list(conflicts or []), list(previews or []), wave_color)
        self._refresh_count()

    # ---------------------------------------------------------------- 界面
    def _build_ui(self, conflicts, previews, wave_color=None) -> None:  # noqa: ANN001
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 12)
        outer.setSpacing(8)

        title = QLabel(trf("有 {n} 个同名文件跟收藏目录里的内容不一样", n=len(conflicts)), self)
        title.setObjectName("title")
        title.setWordWrap(True)
        title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        outer.addWidget(title)
        hint = QLabel(
            tr("左边是这次要拷进去的，右边是收藏目录里现有的。"
               "「覆盖」= 用左边替换右边；「不覆盖」= 右边不动、左边改个名再放进去，"
               "两个都留着。"),
            self,
        )
        hint.setObjectName("timeLabel")
        hint.setWordWrap(True)
        # 这句话英文比中文长一倍：横向策略改成 Ignored，让它按框宽折行，
        # 而不是反过来把整个框顶宽（同 §5-A 里设置窗口 hint 的规矩）
        hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        outer.addWidget(hint)

        area = QScrollArea(self)
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        holder = QWidget(area)
        holder_layout = QVBoxLayout(holder)
        holder_layout.setContentsMargins(0, 0, 6, 0)
        holder_layout.setSpacing(0)
        for index, conflict in enumerate(conflicts):
            preview = previews[index] if index < len(previews) else None
            card = _ConflictCard(conflict, self, preview, wave_color)
            self._cards.append(card)
            holder_layout.addWidget(card)
        holder_layout.addStretch(1)
        area.setWidget(holder)
        outer.addWidget(area, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.count_label = QLabel("", self)
        self.count_label.setObjectName("timeLabel")
        bottom.addWidget(self.count_label)
        bottom.addStretch(1)
        all_over = QPushButton(tr("全部覆盖"), self)
        all_over.setToolTip(tr("剩下的都用左边这份替换右边那份"))
        all_over.clicked.connect(lambda: self.decide_all(materialize.CONFLICT_OVERWRITE))
        all_keep = QPushButton(tr("全部不覆盖（都留着）"), self)
        all_keep.setToolTip(tr("剩下的都改个名再放进去，收藏目录里的一份都不动"))
        all_keep.clicked.connect(lambda: self.decide_all(materialize.CONFLICT_RENAME))
        cancel = QPushButton(tr("取消这次物化"), self)
        cancel.setToolTip(tr("一个文件都不拷，收藏目录保持原样"))
        cancel.clicked.connect(self.reject)
        bottom.addWidget(all_over)
        bottom.addWidget(all_keep)
        bottom.addWidget(cancel)
        outer.addLayout(bottom)

    # ---------------------------------------------------------------- 决定
    def renamed_name(self, conflict) -> str:  # noqa: ANN001 - Conflict
        """「不覆盖」时这份会叫什么名字（`名字 (2).mp3`）。

        跟 `materialize.free_name()` 一样从 `(2)` 起 —— 这里只是给用户看个大概，
        真正落盘前后台会再算一次（两个同名源文件同时拷进来时，第二个就是 `(3)`）。
        """
        stem, ext = os.path.splitext(conflict.name)
        return f"{stem} (2){ext}"

    def pending(self) -> list:
        return [card.conflict for card in self._cards]

    def decide(self, conflict, policy: str) -> None:  # noqa: ANN001 - Conflict
        """记下这一个文件怎么办，并把这一条从列表里摘掉；全部决定完就关窗。"""
        self.decisions[str(conflict.name).lower()] = policy
        for card in list(self._cards):
            if card.conflict is conflict:
                self._cards.remove(card)
                card.setParent(None)
                card.deleteLater()
                break
        self._refresh_count()
        if not self._cards:
            self.accept()

    def decide_all(self, policy: str) -> None:
        for conflict in self.pending():
            self.decisions[str(conflict.name).lower()] = policy
        for card in self._cards:
            card.setParent(None)
            card.deleteLater()
        self._cards = []
        self._refresh_count()
        self.accept()

    def _refresh_count(self) -> None:
        self.count_label.setText(trf("还有 {n} 个待决定", n=len(self._cards)))

    def reject(self) -> None:
        # 关窗口 / Esc / 「取消这次物化」都是同一个意思：这次别拷
        self.cancelled = True
        super().reject()
