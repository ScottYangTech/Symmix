"""F1「快捷键一览」的测试：这张表不能骗人，也不能漏掉程序真的认的键。

覆盖的需求：
* 表里每一行都对应**真的实现了**的键（菜单里的 QKeySequence，或 `_handle_key` 里那一支）；
* 反过来，程序认的键也必须都在表里（新加快捷键忘了写表 = 用户永远不知道有这回事）；
* `_handle_key` 的每条分支确实接到了对应动作（不是只有一行文档）；
* 无头环境里 `show_shortcuts()` 绝不 exec 模态框（否则自动化测试卡死不返回）；
* 英文界面下按键名和说明都翻得出来（`i18n_catalog.CATALOG` 里没有漏项）。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QAction  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui import i18n, main_window as main_window_module  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.shortcuts_dialog import SHORTCUT_ROWS, ShortcutsDialog, shortcut_keys  # noqa: E402

# 表里那一列"按键"→ 代码里真正实现的键（规范化成 QKeySequence.toString() 的写法）。
# 只写 Qt 里没法直接写成字符串的那几个（空格 / 方向键 / Esc），其余键名本身就该一样。
TABLE_IMPL: dict[str, set[str]] = {
    "空格": {"Space"},
    "← / →": {"Left", "Right"},
    "Ctrl+← / Ctrl+→": {"Ctrl+Left", "Ctrl+Right"},
    "Esc": {"Esc"},
}

# 代码里认的全部键：菜单 QKeySequence + `_handle_key` 里的分支。
# Delete 不在里面：自 T81 起它是**空键**（`_handle_key` 明确 return False），
# 删歌 / 删图只认带"删除"字样的按钮。
CODE_KEYS = {
    "Space", "Left", "Right", "Ctrl+Left", "Ctrl+Right",
    "Ctrl+M", "Ctrl+V", "F5", "Ctrl+,", "F1", "Esc", "Ctrl+Q",
}


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def wait_until(app, cond, timeout: float = 10.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture()
def window(app, tmp_path):
    music = tmp_path / "music"
    music.mkdir()
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    yield win
    win.close()


def menu_shortcuts(win: MainWindow) -> set[str]:
    """菜单里挂着的全部快捷键（这就是"用户能查到"的那部分）。"""
    return {
        act.shortcut().toString()
        for act in win.findChildren(QAction)
        if not act.shortcut().isEmpty()
    }


def fired_keys(win: MainWindow, monkeypatch) -> set[str]:
    """逐个按下键，看 `_handle_key` 把动作派给了谁，返回真被接住的键。

    只替换**动作本身**（toggle_play / _seek_by / …），判断逻辑还是真的 `_handle_key`。
    """
    fired: set[str] = set()
    monkeypatch.setattr(win, "toggle_play", lambda: fired.add("Space"))
    monkeypatch.setattr(win, "_seek_by",
                        lambda step: fired.add("Left" if step < 0 else "Right"))
    monkeypatch.setattr(win, "prev_track", lambda: fired.add("Ctrl+Left"))
    monkeypatch.setattr(win, "next_track", lambda: fired.add("Ctrl+Right"))
    monkeypatch.setattr(win, "show_shortcuts", lambda: fired.add("F1"))
    monkeypatch.setattr(win, "exit_photo_fullscreen", lambda: fired.add("Esc"))

    win._photo_fullscreen = True          # Esc 只在全屏看图时有意义
    try:
        for key, mods in (
            (Qt.Key_Space, Qt.NoModifier),
            (Qt.Key_Left, Qt.NoModifier),
            (Qt.Key_Right, Qt.NoModifier),
            (Qt.Key_Left, Qt.ControlModifier),
            (Qt.Key_Right, Qt.ControlModifier),
            (Qt.Key_F1, Qt.NoModifier),
            (Qt.Key_Escape, Qt.NoModifier),
        ):
            assert win._handle_key(key, mods), f"{key} 没被 _handle_key 接住"
    finally:
        win._photo_fullscreen = False
    return fired


# --------------------------------------------------------------- 表 vs 代码
def test_delete_key_is_a_no_op(window):
    """Delete 不是快捷键（T81）：它什么都不删，也就不该出现在 F1 表里。

    用户报的 bug 是"播放图片过程中按 Delete 会把当前这张删掉"，
    要求是"Delete 键不会删除任何图片、音乐和文件，因为有专门的删除按钮"。
    这里同时钉住两头：`_handle_key` 明确不接这个键，表里也不再写它。
    """
    win = window
    assert "Delete" not in shortcut_keys()
    assert win._handle_key(Qt.Key_Delete, Qt.NoModifier) is False


def test_every_listed_shortcut_is_implemented(window, monkeypatch):
    """表里的每一行都得有人接：用户照着按下 F5 / Ctrl+V，不能什么都不发生。"""
    win = window
    implemented = menu_shortcuts(win) | fired_keys(win, monkeypatch)
    missing = []
    for keys in shortcut_keys():
        expected = TABLE_IMPL.get(keys, {keys})
        if not expected & implemented:
            missing.append(keys)
    assert missing == [], f"这些键写进了 F1 表，但代码里没有实现：{missing}"


def test_no_implemented_shortcut_is_missing_from_the_table(window, monkeypatch):
    """反过来：程序认的键必须都写在表里（新加 Ctrl+X 却没人知道，等于白做）。"""
    win = window
    implemented = menu_shortcuts(win) | fired_keys(win, monkeypatch)
    listed: set[str] = set()
    for keys in shortcut_keys():
        listed |= TABLE_IMPL.get(keys, {keys})

    assert not (implemented - listed), \
        f"这些键程序认，但 F1 表里查不到：{sorted(implemented - listed)}"
    assert implemented == CODE_KEYS, \
        f"实现侧的快捷键变了（多了 / 少了）：{sorted(implemented ^ CODE_KEYS)}"


def test_dialog_shows_the_same_rows(window):
    """窗口里画出来的两列，必须就是 `SHORTCUT_ROWS`（别在 UI 里另写一份）。"""
    dialog = window.shortcuts_dialog()
    try:
        shown = [(k.text(), a.text()) for k, a in dialog._rows]
        assert shown == [(keys, action) for keys, action in SHORTCUT_ROWS]
        assert dialog.windowTitle() == i18n.tr("快捷键一览")
    finally:
        dialog.deleteLater()


def test_show_shortcuts_does_not_exec_under_headless(window, monkeypatch):
    """无头环境（离屏渲染 / 自动化测试）里必须直接返回，别 exec 一个没人关的模态框。

    症状：测试里调用 `show_shortcuts()` 就永远停在 `exec()` 上，整个用例集卡死。
    """
    win = window
    calls: list[int] = []
    monkeypatch.setattr(main_window_module, "headless", lambda: True)
    monkeypatch.setattr(win, "shortcuts_dialog", lambda: calls.append(1))
    win.show_shortcuts()
    assert calls == [], "无头环境下不该建窗口，更不该 exec"


def test_show_shortcuts_opens_the_dialog_when_interactive(window, monkeypatch):
    """有界面时 F1 真的要弹出来（并且是那一页快捷键表）。"""

    class _Recorder:
        def __init__(self) -> None:
            self.executed = 0

        def exec(self):        # noqa: A003 - 跟 QDialog.exec 对齐
            self.executed += 1
            return 0

    win = window
    recorder = _Recorder()
    monkeypatch.setattr(main_window_module, "headless", lambda: False)
    monkeypatch.setattr(win, "shortcuts_dialog", lambda: recorder)
    win.show_shortcuts()
    assert recorder.executed == 1


# --------------------------------------------------------------- 双语
def test_shortcuts_dialog_is_translated(app):
    """英文界面下按键名和说明都要翻出来，不能留半句中文。"""
    i18n.set_language(i18n.EN)
    try:
        dialog = ShortcutsDialog()
        try:
            rows = [(k.text(), a.text()) for k, a in dialog._rows]
            assert dialog.windowTitle() != "快捷键一览"
            for keys, action in rows:
                assert keys, "按键名不能翻成空串"
                assert not any("\u4e00" <= ch <= "\u9fff" for ch in keys + action), \
                    f"英文界面里还有中文：{keys} / {action}"
            assert ("Space", "Play / pause") in rows
        finally:
            dialog.deleteLater()
    finally:
        i18n.set_language(i18n.ZH)


def test_shortcut_rows_are_not_empty():
    """最小完整性：表不能是空的，按键名不能重复（重复 = 有一行是废的）。"""
    assert len(SHORTCUT_ROWS) >= 8
    keys = shortcut_keys()
    assert len(set(keys)) == len(keys)
    assert all(action.strip() for _keys, action in SHORTCUT_ROWS)

