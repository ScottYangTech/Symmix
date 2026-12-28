"""按可用宽度自己省略结尾的 QLabel（T87）。

为什么需要它：左上角那行曲名常常是很长的文件名（"艺术家-曲名(Transcr. …)"）。
如果直接 `setText()` 整句，`QLabel.minimumSizeHint()` 就是整句宽度 —— 一首长标题
会把**左半栏的最小宽度**顶到 1700px，`QHBoxLayout` 只能把右边的图片墙压成一条。
典型的用户报障："屏保放着放着，左右两栏突然不等宽了，过一会儿又自己好了"。

为什么**不能**用"算出省略后的文字再 setText"那套：QLabel 的 `sizeHint()` 是
"当前文字的宽度"，省略之后 sizeHint 跟着变小、布局把标签再压窄一点、于是省略得更多 ——
一个越缩越小的死循环（实测 1200 宽窗口里标题最后只剩 60px，连 "Nothing playing"
都被省略成 "Nothing p…"，`test_i18n` 当场红）。所以：

* `sizeHint()` 永远按**全文**算 —— 有地方就完整显示；
* `minimumSizeHint()` 横向报 0 —— 挤的时候可以缩到任意窄，但绝不参与把整栏顶宽；
* 真正往控件里放的文字才按当前宽度省略（`_refresh()`），省略之后 tooltip 里能读到全文。
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QLabel, QSizePolicy


class ElidedLabel(QLabel):
    """横向能缩到任意窄、按宽度省略结尾、`sizeHint()` 按全文算的标签。"""

    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__("", parent)
        self._full = text or ""
        # 横向 Preferred：布局照 sizeHint（全文宽度）分配空间，挤不下时靠
        # `minimumSizeHint() == 0` 缩窄。竖向往常。
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self._refresh()

    # -------------------------------------------------------------- 对外
    def set_full_text(self, text: str) -> None:
        """设置全文（按当前宽度自动省略；换语言 / 换曲目都走这里）。"""
        self._full = text or ""
        self._refresh()

    def full_text(self) -> str:
        return self._full

    # -------------------------------------------------------------- Qt
    def sizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        base = super().sizeHint()          # 高度 / 边距照样式表来
        adv = self.fontMetrics().horizontalAdvance(self._full)
        return QSize(adv + 4, base.height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        return QSize(0, super().minimumSizeHint().height())

    def resizeEvent(self, event) -> None:  # noqa: ANN001
        super().resizeEvent(event)
        self._refresh()                   # 宽度变了：省略位置重算一次

    # -------------------------------------------------------------- 内部
    def _refresh(self) -> None:
        room = self.width() - 2
        if room <= 20:
            shown = self._full            # 还没布局出来，先原样放着（resizeEvent 会再算）
        else:
            shown = self.fontMetrics().elidedText(self._full, Qt.ElideRight, room)
        if shown != self.text():
            self.setText(shown)
        # 只有真被省略了才给 tooltip：没省略还弹一次等于把同一句话读两遍
        self.setToolTip("" if shown == self._full else self._full)
