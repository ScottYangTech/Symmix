"""左下角那行回执（`MainWindow.status_label`）：一行放不下就折成两行（T110）。

用户报的现象：物化收藏的回执很长（「已拷贝 5 首… · 已拷贝 7 张… · 5 首不在目录里…」），
左下角那一行装不下，**尾部直接被截掉**（`QLabel` 不会自己换行，多出来的字既不折行也不提示），
用户只能看到半句话，剩下的信息彻底没有。

为什么不直接 `setWordWrap(True)` 了事：`QLabel` 折行之后，`sizeHint()` 会按"整句铺在一行"
的宽度报上去，主窗口的最小宽度就跟着长 —— 路径长一点（`D:\\Symmix\\Music\\…`）整窗
就被顶宽，和 §5-A 里那些"长文本不许把窗口撑大"的规矩冲突。所以这里自己管三件事：

* **横向永远报 0**（`sizHint()` / `minimumSizeHint()` + `Ignored` 策略）：宽度由布局决定；
* **最多两行**：超过两行就二分找出能塞进两行的最长前缀并补一个「…」——
  这行是"说完就走的回执"，让它长到五行会把左列整个挤扁（`_fit_compare_frame()` 的
  高度账按它占的高度算，见 T23）；
* **高度随文字走**：一行 / 两行都按 `fontMetrics().lineSpacing()` 算，并且在自己高度
  真的变了时回调一次（`on_height_changed`），主窗口据此 `_schedule_fit()` 重算对比模式的
  高度账；到点收起时整行 `hide()`，两行的高度一起还回去。

`text()` 返回的是**完整原文**（`setText()` 存下来的），`shown_text()` 才是画出来的那份
（可能带省略号）：主窗口里有几处拿 `status_label.text()` 和原句比对（撤红条 / 判断这行
有没有消息），比对必须对着原文，否则一句被省略的长回执会让那些判断永远不成立。
"""
from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtGui import QTextLayout, QTextOption
from PySide6.QtWidgets import QLabel, QSizePolicy

# 回执最多折成几行：两行（用户定的）。再长就省略结尾 —— 这一行是"说完就走"的回执，
# 不是可以滚动的日志区。
MAX_LINES = 2


class StatusLine(QLabel):
    """左下角回执标签：自动折行、最多两行、多出来的省略（T110）。"""

    def __init__(self, parent=None, *, on_height_changed=None) -> None:  # noqa: ANN001 - Qt parent
        super().__init__(parent)
        self._full = ""
        self._lines = 0
        self._on_height_changed = on_height_changed
        # 状态栏文字全是运行期回执，由主窗口按当前语言重拼（T173）；
        # 跳过 `i18n.localize()` 的静态 text 扫描，免得它把某条回执缓存成
        # `_zh_text`、换回来时把更新的回执顶成旧句子。
        self.setProperty("_i18n_dynamic", True)
        self.setWordWrap(True)
        # 横向 Ignored：宽度由外层布局给，长路径不许把窗口顶宽（§5-A）。
        # 高度按 `heightForWidth()` 走，所以把 `heightForWidth` 标记也打开。
        policy = QSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    # ---------------------------------------------------------------- 文本
    def setText(self, text) -> None:  # noqa: N802 - Qt 命名
        self._full = str(text or "")
        self._apply()

    def text(self) -> str:  # noqa: N802 - Qt 命名
        """**完整原文**（不是画出来的那份）—— 主窗口要拿它和原句比对。"""
        return self._full

    def shown_text(self) -> str:
        """真正画在屏幕上的那段（超过两行时结尾是「…」）。"""
        return super().text()

    # ---------------------------------------------------------------- 几何
    def sizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        return QSize(0, self.heightForWidth(self._wrap_width()))

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        return QSize(0, self.fontMetrics().lineSpacing())

    def heightForWidth(self, width: int) -> int:  # noqa: N802 - Qt 命名
        text = super().text()
        if not text:
            return self.fontMetrics().lineSpacing()
        lines = max(1, min(MAX_LINES, self._line_count(text, max(1, int(width)))))
        return self.fontMetrics().lineSpacing() * lines

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        super().resizeEvent(event)
        self._apply()          # 宽度变了：省略位置 / 行数跟着重算

    # ---------------------------------------------------------------- 内部
    def _wrap_width(self) -> int:
        """折行用的宽度：内容区宽度，还没布局出来时退回控件宽度（再不行给一个保守值）。"""
        width = self.contentsRect().width()
        if width <= 1:
            width = self.width()
        if width <= 1:
            width = 400        # 第一次 setText 时还没布局：先按 400px 估，resizeEvent 会纠正
        return width

    def _line_count(self, text: str, width: int) -> int:
        """`text` 在 `width` 里折行要占几行（和 `QLabel` 自己的折行口径一致）。"""
        if not text:
            return 0
        layout = QTextLayout(text, self.font())
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(option)
        layout.beginLayout()
        count = 0
        while True:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(float(width))
            count += 1
            if count > MAX_LINES + 2:       # 够判断"超了"就行，别整句排一遍
                break
        layout.endLayout()
        return count

    def _elide_to_lines(self, text: str, width: int) -> str:
        """超过 `MAX_LINES` 行时截成能塞下的最长前缀 + 「…」。"""
        if not text:
            return ""
        if self._line_count(text, width) <= MAX_LINES:
            return text
        low, high = 0, len(text)
        while low < high:
            mid = (low + high + 1) // 2
            probe = text[:mid].rstrip() + "…"
            if self._line_count(probe, width) <= MAX_LINES:
                low = mid
            else:
                high = mid - 1
        return text[:low].rstrip() + "…"

    def _apply(self) -> None:
        width = self._wrap_width()
        shown = self._elide_to_lines(self._full, width)
        if shown != super().text():
            super().setText(shown)
            self.updateGeometry()
        lines = self._line_count(shown, width) if shown else 0
        if lines != self._lines:
            self._lines = lines
            self.updateGeometry()
            if self._on_height_changed is not None:
                # 一行 → 两行（或反过来）会改变左列下半区的高度：对比模式的高度账要重算（T23）。
                self._on_height_changed()
