"""在文本框里敲键盘**不许**碰到播放控制（B7）。

症状：在播放列表的搜索框里输入 `v` / `m` / `a` / 空格，或者想在歌名里打个空格，
结果歌开播了 / 暂停了、可视化被切了、播放模式被换了 —— 用户是在找歌，不是在点按钮。

根因从来不是"某个键绑错了"，而是**键盘事件被主窗口截走**：
`MainWindow.eventFilter` 只对"焦点不在文本框里"的按键派发快捷键，
`_is_typing()` 就是那道闸门（`QLineEdit` / `QAbstractSpinBox` / `QTextEdit`）。
它一旦被删掉、或者某个新加的键绕开它走 `keyPressEvent`，用户就会在打字时
莫名其妙地开始播放。

三条界限（也是这里的断言）：
① 纯字母键本来就没有绑定（`v` / `m` / `a` 只认 `Ctrl+V` / `Ctrl+M`），
   即使在窗口上直接按也不该有任何动作；
② 空格 / 方向键 / 回车在搜索框里只归搜索框：字要进得去、位置不能跳、播放不能变；
③ 焦点离开文本框之后，空格照旧是"播放 / 暂停"（别把键彻底废掉）。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402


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


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


@pytest.fixture()
def window(app, tmp_path):
    music = tmp_path / "music"
    music.mkdir()
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    assert cfg.save() is True
    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    yield win
    win.close()


@pytest.fixture()
def watched(window, monkeypatch):
    """把"播放控制"的入口全部换成记录器：谁被调用了，一眼就能看出来。"""
    calls: list[str] = []
    monkeypatch.setattr(window, "toggle_play", lambda: calls.append("toggle_play"))
    monkeypatch.setattr(window, "_seek_by", lambda step: calls.append(f"seek:{step}"))
    monkeypatch.setattr(window, "next_track", lambda: calls.append("next_track"))
    monkeypatch.setattr(window, "prev_track", lambda: calls.append("prev_track"))
    monkeypatch.setattr(window, "toggle_viz", lambda: calls.append("toggle_viz"))
    monkeypatch.setattr(window, "cycle_mode", lambda: calls.append("cycle_mode"))
    return calls


def search_box(win: MainWindow):
    """播放列表顶部那个搜索框（曲名 / 艺人 / 路径都能搜到）。"""
    return win.playlist_panel._filter


def snapshot(win: MainWindow) -> tuple:
    """"播放状态"的快照：模式、可视化、当前曲目、引擎是否在出声。"""
    return (
        win.playlist.mode,
        win.viz._mode,
        win.playlist.current_index,
        bool(win.engine.is_playing),
        win.title_label.text(),
    )


# ---------------------------------------------------------------- 在搜索框里打字
def test_typing_letters_and_space_never_touches_playback(app, window, watched):
    """在搜索框里敲 `v` / `m` / `a` / 空格：字要进搜索框，播放一点都不能变。"""
    win = window
    win.play_index(0, autoplay=False)
    pump(app, 0.2)
    before = snapshot(win)
    calls = watched

    box = search_box(win)
    box.setFocus()
    pump(app, 0.1)
    assert win._is_typing() is True, "焦点在搜索框里时必须走「正在打字」那条闸门"

    QTest.keyClicks(box, "v m a")
    pump(app, 0.2)

    assert box.text() == "v m a", f"按键没进到搜索框里：{box.text()!r}"
    assert calls == [], f"打字时这些动作被误触发了：{calls}"
    assert snapshot(win) == before, "在搜索框里打字改变了播放状态"


def test_typing_does_not_move_the_playhead(app, window, watched):
    """方向键在搜索框里是"移光标"，不是"快退 5 秒"。"""
    win = window
    win.play_index(0, autoplay=False)
    pump(app, 0.2)
    box = search_box(win)
    box.setText("abcdef")
    box.setFocus()
    box.setCursorPosition(6)
    pump(app, 0.1)

    QTest.keyClick(box, Qt.Key_Left)
    QTest.keyClick(box, Qt.Key_Left)
    pump(app, 0.1)

    assert watched == [], f"在搜索框里按方向键被当成了跳播：{watched}"
    assert box.cursorPosition() == 4, "方向键应该只移动光标"


def test_enter_in_the_search_box_does_not_start_playback(app, window, watched):
    """回车不是"播放"：搜索框里按回车什么都不该发生（列表里双击才是播）。"""
    win = window
    win.play_index(0, autoplay=False)
    pump(app, 0.2)
    before = snapshot(win)

    box = search_box(win)
    box.setFocus()
    QTest.keyClicks(box, "track")
    QTest.keyClick(box, Qt.Key_Return)
    pump(app, 0.2)

    assert watched == []
    assert snapshot(win) == before


def test_typing_filters_the_list_instead_of_playing(app, window, watched):
    """搜索框的正当作用还在：敲进去的字真的过滤列表（别为了"别误触"把它废掉）。"""
    win = window
    box = search_box(win)
    box.setFocus()
    QTest.keyClicks(box, "track")
    pump(app, 0.2)
    assert box.text() == "track"
    assert watched == []


# ---------------------------------------------------------------- 焦点不在文本框里
def test_letters_are_not_bound_to_anything(window, watched):
    """`v` / `m` / `a` 本来就没绑：窗口上直接按也不该切可视化 / 播放模式。

    真正绑的是 `Ctrl+V` / `Ctrl+M`（菜单项上的 QKeySequence）。这条断言钉的是
    "别哪天顺手加个裸字母快捷键，于是所有人打字都出事"。
    """
    win = window
    for key in (Qt.Key_V, Qt.Key_M, Qt.Key_A, Qt.Key_B):
        assert win._handle_key(key, Qt.NoModifier) is False, f"{key} 被 _handle_key 接住了"
    assert watched == []


def test_space_still_toggles_playback_when_not_typing(app, window, watched):
    """闸门只管"正在打字"：焦点在列表 / 按钮上时，空格还是播放 ↔ 暂停。"""
    win = window
    win.playlist_panel._list.setFocus()
    pump(app, 0.1)
    assert win._is_typing() is False

    QTest.keyClick(win, Qt.Key_Space)
    pump(app, 0.1)
    assert watched == ["toggle_play"], "空格在不打字的时候必须还是播放 / 暂停"

