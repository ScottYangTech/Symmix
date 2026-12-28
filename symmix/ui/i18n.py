"""界面中英双语：一张「中文原文 → 英文」的词表 + 就地翻译控件树。

为什么不用 Qt 的 `tr()` / `.ts` / `.qm`：本项目所有文案都是直接写在代码里的
中文字面量，上 `lupdate` 得先把几百处字面量改成 `self.tr("...")`，还要额外
维护一堆二进制 `.qm` 文件，打包时容易漏。这里改用**中文原文当 key** 的查表法：

* 控件照旧用中文写，`localize(widget)` 在控件树上把文字换成当前语言；
* 换语言时再走一遍同一个函数（原文记在控件的 `_zh_*` 属性里，永远从中文出发，
  不会出现“英译中再译回英”把词表搞丢）；
* 运行期拼出来的句子（状态栏、红色提示条）在**拼的时候**就过 `tr()` / `trf()`，
  不要指望 `localize()` 事后补救 —— 它只认整串原文。

改文案时的两条纪律：
1. 新增 / 修改的中文文案要**同时**往 `i18n_catalog.CATALOG` 里补英文，
   否则英文界面里它会保持中文（不会崩，只是没翻）；
2. 别把已翻译后的文字再喂给 `localize()`：动态控件（标题、状态栏、按钮图标）
   由各自的刷新函数重新赋值，`localize()` 只负责静态部分。
"""
from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractSpinBox,
    QComboBox,
    QGroupBox,
    QLabel,
    QLineEdit,
    QMenu,
    QTabWidget,
    QWidget,
)

from .i18n_catalog import CATALOG

ZH = "zh"
EN = "en"
LANGUAGES = ((ZH, "中文"), (EN, "English"))

_PROP_TEXT = "_zh_text"
_PROP_TIP = "_zh_tip"
_PROP_TITLE = "_zh_title"
_PROP_STATUS = "_zh_status"
_PROP_SUFFIX = "_zh_suffix"      # 数字框的「 秒」这类单位后缀（见 T43）
_PROP_DYNAMIC = "_i18n_dynamic"  # 动态文字控件跳过 text 扫描（T173）
_COMBO_ROLE = 0x01000100      # 自用角色：存下拉项的中文原文（避开 UserRole 的业务数据）

_state = {"lang": ZH}


# ----------------------------------------------------------------- 语言开关
def normalize(code) -> str:
    """把配置里的语言值规整成 "zh" / "en"（认 "en"、"en-US"、"English"）。"""
    text = str(code or "").strip().lower()
    if text.startswith("en") or text in ("english", "英文"):
        return EN
    return ZH


def set_language(code) -> str:
    """切换界面语言，返回规整后的语言码（不落盘，落盘由主窗口负责）。"""
    _state["lang"] = normalize(code)
    return _state["lang"]


def language() -> str:
    return _state["lang"]


# ----------------------------------------------------------------- 翻译
class Rebuildable(str):
    """“按当前语言重拼”的字符串基类（T173）。

    为什么做成 `str` 子类：状态栏 / 提示条里的句子是**当时拼好的整串**，
    换语言之后没法逐字翻回去；要让还挂在屏幕上的回执跟着换语言，又不值得把
    上百处 `set_status(trf(...))` 全改成闭包。这里让 `tr()` / `trf()` 返回的
    子类顺手记下“中文原文 + 参数”，`render()` 就能按新语言重拼。
    行为上和普通 `str` 一样（比较 / 哈希 / 格式化 / JSON 都按 `str` 处理）。
    """

    __slots__ = ()

    def render(self) -> str:
        raise NotImplementedError

    def __add__(self, other):
        if isinstance(other, str):
            return join_text("", [self, other])
        return NotImplemented

    def __radd__(self, other):
        if isinstance(other, str):
            return join_text("", [other, self])
        return NotImplemented


class Translated(Rebuildable):
    """`tr()` / `trf()` 的返回值：记着中文原文（模板）与参数（T173）。"""

    __slots__ = ("_template", "_kwargs")

    def __new__(cls, value: str, template: str, kwargs: dict | None = None):
        obj = super().__new__(cls, value)
        obj._template = template
        obj._kwargs = kwargs
        return obj

    @property
    def template(self) -> str:
        return self._template

    def render(self) -> str:
        """按**当前**语言重拼这句；参数里嵌套的 Translated 也一起重翻。"""
        if not self._kwargs:
            return str(tr(self._template))
        kwargs = {key: render_text(value) for key, value in self._kwargs.items()}
        return str(tr(self._template).format(**kwargs))


class _Joined(Rebuildable):
    """把一串片段拼起来的可重拼字符串（`join_text()` 的返回值，T173）。"""

    __slots__ = ("_sep", "_parts")

    def __new__(cls, value: str, sep: str, parts: tuple):
        obj = super().__new__(cls, value)
        obj._sep = sep
        obj._parts = parts
        return obj

    def render(self) -> str:
        return str(self._sep).join(render_text(part) for part in self._parts)


def render_text(value) -> str:
    """把一条消息按当前语言重拼（能重拼的就重拼，其余按 str 处理，T173）。"""
    if isinstance(value, Rebuildable):
        return value.render()
    return str(value)


def join_text(sep: str, parts) -> str:
    """拼一串消息片段；只要有一片能重拼，拼出来的整串也能重拼（T173）。"""
    items = tuple(parts)
    value = str(sep).join(render_text(part) for part in items)
    if any(isinstance(part, Rebuildable) for part in items):
        return _Joined(value, str(sep), items)
    return value


def tr(text: str) -> str:
    """把一句中文原文翻成当前语言（中文界面原样返回）。"""
    if isinstance(text, Rebuildable):
        return text.render()
    if not text:
        return text
    value = text if _state["lang"] == ZH else CATALOG.get(text, text)
    return Translated(str(value), text)


def trf(template: str, **kwargs) -> str:
    """先翻模板再填参数：`trf("已删除 {name}", name="a.mp3")`。

    动态句子必须走这里，而不是 `f"已删除 {name}"` —— 后者在英文界面里
    整句查不到词表，会原样显示中文。
    """
    return Translated(
        str(tr(template).format(**kwargs)), template, dict(kwargs) or None
    )


# ----------------------------------------------------------------- 控件树
def _swap(obj, text: str, setter, prop: str) -> None:
    """记住原文再换文字。`obj` 是 QWidget / QAction（任何带 property 的 QObject）。"""
    if not text:
        return
    zh = obj.property(prop)
    if not isinstance(zh, str) or not zh:
        zh = text
        obj.setProperty(prop, zh)
    new = tr(zh)
    if new != text:
        setter(new)


def _combo(box: QComboBox) -> None:
    for i in range(box.count()):
        text = box.itemText(i)
        if not text:
            continue
        zh = box.itemData(i, _COMBO_ROLE)
        if not isinstance(zh, str) or not zh:
            zh = text
            box.setItemData(i, zh, _COMBO_ROLE)
        new = tr(zh)
        if new != text:
            box.setItemText(i, new)


def _tabs(tabs: QTabWidget) -> None:
    for i in range(tabs.count()):
        text = tabs.tabText(i)
        if not text:
            continue
        prop = f"{_PROP_TITLE}_tab{i}"
        zh = tabs.property(prop)
        if not isinstance(zh, str) or not zh:
            zh = text
            tabs.setProperty(prop, zh)
        new = tr(zh)
        if new != text:
            tabs.setTabText(i, new)


def localize(root) -> None:
    """把 root（含所有子控件）上的静态文字换成当前语言。幂等，可反复调用。"""
    for w in [root, *root.findChildren(QWidget)]:
        if isinstance(w, QMenu):
            _swap(w, w.title(), w.setTitle, _PROP_TITLE)
        elif isinstance(w, QLabel):
            # 动态文字（状态栏回执等）自己按当前语言重拼（T173）：不能让 `_swap()`
            # 把某一条回执缓存成“中文原文”，换回来时把新回执顶成旧句子。
            if not w.property(_PROP_DYNAMIC):
                _swap(w, w.text(), w.setText, _PROP_TEXT)
        elif isinstance(w, QAbstractButton):
            _swap(w, w.text(), w.setText, _PROP_TEXT)
        elif isinstance(w, QGroupBox):
            _swap(w, w.title(), w.setTitle, _PROP_TITLE)
        elif isinstance(w, QLineEdit):
            _swap(w, w.placeholderText(), w.setPlaceholderText, _PROP_TEXT)
        elif isinstance(w, QAbstractSpinBox):
            # 「1 秒」的单位后缀也得跟着语言走：它不在 text() 里，光翻标签会留下中文「秒」
            _swap(w, w.suffix(), w.setSuffix, _PROP_SUFFIX)
        elif isinstance(w, QComboBox):
            _combo(w)
        elif isinstance(w, QTabWidget):
            _tabs(w)
        _swap(w, w.windowTitle(), w.setWindowTitle, _PROP_TITLE)
        if w.toolTip():
            _swap(w, w.toolTip(), w.setToolTip, _PROP_TIP)
        if w.statusTip():
            _swap(w, w.statusTip(), w.setStatusTip, _PROP_STATUS)

    # 菜单项 / 快捷键动作：QAction 不是 QWidget，得单独走一遍
    for act in root.findChildren(QAction):
        _swap(act, act.text(), act.setText, _PROP_TEXT)
        if act.toolTip():
            _swap(act, act.toolTip(), act.setToolTip, _PROP_TIP)
        if act.statusTip():
            _swap(act, act.statusTip(), act.setStatusTip, _PROP_STATUS)
