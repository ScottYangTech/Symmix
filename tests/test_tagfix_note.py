"""「修复中文乱码标签」窗口的英文注释回归测试。

需求：这个功能只对"中文标签被当成西文编码"的乱码有用，英文界面下整窗仍是中文
（术语翻译反而容易翻错）。所以必须**在页面靠前的位置**放一段英文说明，
让不说中文的用户一眼知道这窗口跟自己有没有关系。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from symmix.ui import i18n  # noqa: E402
from symmix.ui.tagfix_dialog import TagFixDialog  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst
    i18n.set_language(i18n.ZH)


@pytest.mark.parametrize("lang", [i18n.ZH, i18n.EN])
def test_dialog_starts_with_an_english_note(app, lang):
    """中英文两种界面下都要有这段英文注释，而且要排在表格前面（用户先看到它）。"""
    i18n.set_language(lang)
    dialog = TagFixDialog([])
    try:
        layout = dialog.layout()
        note = next(
            (w for w in dialog.findChildren(QLabel) if "mojibake" in w.text()), None
        )
        assert note is not None, "「修复中文乱码标签」窗口里没有英文注释"
        assert "Chinese" in note.text() or "CJK" in note.text(), \
            "注释里要说明这个功能是给中文元数据用的"
        assert 0 <= layout.indexOf(note) < layout.indexOf(dialog.table), \
            "英文注释被排到了表格后面，用户看不到"
        assert note.isVisibleTo(dialog)
    finally:
        # 不要调 close()：这个模态窗口从未 show 过，在某些平台插件上 close 会卡住；
        # 测试只关心界面元素，直接收掉即可。
        if dialog._thread is not None:
            dialog._thread.wait(3000)
            dialog._thread = None
        dialog.hide()
        dialog.deleteLater()
        i18n.set_language(i18n.ZH)
