"""「移动文件」功能的测试：配置开关 / 目标目录校验 / 移动后是否还在播放列表。

覆盖的需求：
* 配置里默认关闭；打开时必须有可用目录，否则设置对话框保存不生效；
* 开关关闭时列表里没有移动按钮，打开（且目录可用）才出现；
* 点行尾按钮 -> 文件真的被移到目标目录（不是删除）；
* 目标目录还在音乐目录里 -> 这首仍然留在播放列表里（路径更新，正在放的不中断）；
* 目标目录不在音乐目录里 -> 从播放列表移除，并按播放模式接下一首；
* 移不动（目标里有同名文件）时文件留在原处，提示「移动失败」。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# 测试一律“物理删除”：不往用户真实回收站里塞临时文件，也不让断言依赖 Shell 行为
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pytest
import soundfile as sf
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from symmix import dirs, mover
from symmix.config import Config
from symmix.ui.main_window import MainWindow
from symmix.ui.playlist_panel import move_button_rect
from symmix.ui.settings_dialog import SettingsDialog

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_wav(path: str, seconds: float = 4.0) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * seconds)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 10.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def open_window(app, cfg_path: str) -> MainWindow:
    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    pump(app, 0.3)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    return win


def prepare(tmp_path, *, move_on: bool, inside: bool, names=("a.wav", "b.wav", "c.wav")):
    """造一个音乐目录 + 一个移动目标目录，并写好配置。

    inside=True 时目标目录在音乐目录里面（移过去之后文件仍被监控），
    inside=False 时目标目录在音乐目录之外（移过去之后就不在我们的清单里了）。
    """
    music = tmp_path / "music"
    for name in names:
        make_wav(str(music / name))
    dest = (music / "sorted") if inside else (tmp_path / "outside")
    os.makedirs(dest, exist_ok=True)

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.set("move_enabled", move_on)
    cfg.set("move_dir", str(dest))
    cfg.save()
    return music, dest, cfg_path


# --------------------------------------------------------------- 纯逻辑
def test_config_defaults_move_off(tmp_path):
    cfg = Config(str(tmp_path / "c.json"))
    assert cfg.get("move_enabled") is False
    assert cfg.get("move_dir") == ""


def test_check_move_target_rules(tmp_path):
    assert dirs.check_move_target("") != ""
    assert dirs.check_move_target("   ") != ""
    assert "绝对路径" in dirs.check_move_target("relative/dir")

    missing = str(tmp_path / "nope")
    assert "不存在" in dirs.check_move_target(missing)

    a_file = tmp_path / "x.wav"
    a_file.write_bytes(b"0")
    assert "不是目录" in dirs.check_move_target(str(a_file))

    ok_dir = tmp_path / "ok"
    os.makedirs(ok_dir)
    assert dirs.check_move_target(str(ok_dir)) == ""


def test_covers_tells_if_file_stays_in_library(tmp_path):
    root = str(tmp_path / "music")
    assert dirs.covers(root, os.path.join(root, "a.wav"))
    assert dirs.covers(root, os.path.join(root, "sub", "a.wav"))
    assert not dirs.covers(root, os.path.join(str(tmp_path), "other", "a.wav"))
    assert not dirs.covers(root, os.path.join(str(tmp_path), "musicz", "a.wav"))


def test_move_file_refuses_to_overwrite(tmp_path):
    src = tmp_path / "a.wav"
    src.write_bytes(b"src")
    dest = tmp_path / "dest"
    os.makedirs(dest)
    (dest / "a.wav").write_bytes(b"already here")

    result = mover.move_file(str(src), str(dest))
    assert result.ok is False
    assert "同名文件" in result.error
    assert src.read_bytes() == b"src", "移动失败时原文件必须保持不动"
    assert (dest / "a.wav").read_bytes() == b"already here"


def test_move_file_same_dir_is_rejected(tmp_path):
    src = tmp_path / "a.wav"
    src.write_bytes(b"src")
    result = mover.move_file(str(src), str(tmp_path))
    assert result.ok is False
    assert "已经在目标目录" in result.error
    assert src.exists()


# --------------------------------------------------------------- 按钮显示
def test_move_button_hidden_until_enabled(app, tmp_path):
    _, dest, cfg_path = prepare(tmp_path, move_on=False, inside=True)
    win = open_window(app, cfg_path)
    try:
        assert win.playlist_panel.move_enabled() is False, "开关关闭时不该出现移动按钮"

        win.cfg.set("move_enabled", True)
        win.cfg.set("move_dir", str(dest))
        win._apply_settings()
        assert win.playlist_panel.move_enabled() is True, "开关打开后应该出现移动按钮"
        # 左下角常驻说明行已经移除（用户要求），移动按钮本身写清动作，列表不挂 tooltip
        assert not hasattr(win.playlist_panel, "_hint")
        assert win.playlist_panel._list.toolTip() == ""

        win.cfg.set("move_enabled", False)
        win._apply_settings()
        assert win.playlist_panel.move_enabled() is False
    finally:
        win.close()


def test_move_button_needs_valid_dir(app, tmp_path):
    """开关打开了但目录不存在（比如拔了移动硬盘）：按钮不生效。"""
    _, _, cfg_path = prepare(tmp_path, move_on=True, inside=True)
    win = open_window(app, cfg_path)
    try:
        assert win.playlist_panel.move_enabled() is True
        win.cfg.set("move_dir", str(tmp_path / "拔掉了的盘"))
        win._apply_settings()
        assert win.playlist_panel.move_enabled() is False
    finally:
        win.close()


# --------------------------------------------------------------- 移动文件
def click_move_button(win: MainWindow, row: int) -> None:
    """像用户那样点在行尾的移动按钮上。"""
    lst = win.playlist_panel._list
    assert 0 <= row < lst.count()
    rect = lst.visualRect(lst.model().index(row, 0))
    center = move_button_rect(rect).center().toPoint()
    QTest.mouseClick(lst.viewport(), Qt.LeftButton, Qt.NoModifier, center)
    pump(QApplication.instance(), 0.3)


def test_click_move_button_moves_file_and_keeps_it_listed(app, tmp_path):
    music, dest, cfg_path = prepare(tmp_path, move_on=True, inside=True)
    win = open_window(app, cfg_path)
    try:
        row = win.playlist.index_of(str(music / "a.wav"))
        assert row is not None
        click_move_button(win, row)

        assert not os.path.exists(str(music / "a.wav")), "源文件应该已经被移走"
        moved = str(dest / "a.wav")
        assert os.path.isfile(moved), "文件没有出现在目标目录"

        assert len(win.playlist.tracks) == 3, "目标目录还在音乐目录里，条目应该保留"
        assert win.playlist.index_of(moved) is not None, "列表里的路径没有更新"
        assert win.playlist.index_of(str(music / "a.wav")) is None
        assert "列表保留" in win.status_label.text()
        assert win.notice_bar.isVisible()
        assert "已移动到" in win.notice_text.text()
    finally:
        win.close()


def test_moving_out_of_library_removes_track(app, tmp_path):
    music, dest, cfg_path = prepare(tmp_path, move_on=True, inside=False)
    win = open_window(app, cfg_path)
    try:
        row = win.playlist.index_of(str(music / "b.wav"))
        assert row is not None
        win.move_track(row)

        assert os.path.isfile(str(dest / "b.wav"))
        assert not os.path.exists(str(music / "b.wav"))
        assert len(win.playlist.tracks) == 2, "移出监控范围后应该从播放列表移除"
        assert win.playlist.index_of(str(dest / "b.wav")) is None
        assert win.playlist_panel._list.count() == 2
        assert "已从播放列表移除" in win.notice_text.text()
        assert "已移出" in win.status_label.text()
    finally:
        win.close()


def test_moving_playing_track_inside_library_keeps_playing(app, tmp_path):
    music, dest, cfg_path = prepare(tmp_path, move_on=True, inside=True)
    win = open_window(app, cfg_path)
    try:
        row = win.playlist.index_of(str(music / "a.wav"))
        win.play_index(row)
        assert wait_until(app, lambda: win.engine.is_playing)

        win.move_track(row)
        pump(app, 0.3)

        moved = str(dest / "a.wav")
        assert os.path.isfile(moved)
        assert win.engine.is_playing, "移动到监控目录里不应该中断播放"
        assert os.path.normcase(win.engine.path) == os.path.normcase(moved)
        assert win.playlist.current is not None
        assert os.path.normcase(win.playlist.current.path) == os.path.normcase(moved)
    finally:
        win.close()


def test_moving_playing_track_inside_library_updates_the_header_path(app, tmp_path):
    """移完之后**左上角那条完整路径当场就要换成新的**（T77）。

    用户报的：歌已经从「…\\示例专辑01」搬到「…\\BGM」了，列表里是新目录，
    左上角却还写着旧路径，非得点一次「下一首」再回来才恢复 —— 看起来像"程序没跟上"。
    文件明明还在播放范围里（目标目录也在音乐目录中），路径信息就该立刻对齐。
    """
    music, dest, cfg_path = prepare(tmp_path, move_on=True, inside=True)
    win = open_window(app, cfg_path)
    try:
        row = win.playlist.index_of(str(music / "a.wav"))
        win.play_index(row)
        assert wait_until(app, lambda: win.engine.is_playing)
        pump(app, 0.2)
        before = win.sub_label.text()

        win.move_track(row)
        pump(app, 0.3)

        moved = str(dest / "a.wav")
        assert os.path.normcase(win._sub_full) == os.path.normcase(moved), (
            "左上角还挂着旧路径：文件已经搬走了，标题必须跟着换"
        )
        assert win.sub_label.text() != before, "画出来的那一行也得重画（不能只在内存里改）"
        assert os.path.normcase(win.playlist.current.path) == os.path.normcase(moved)
        assert win.engine.is_playing
    finally:
        win.close()


def test_moving_playing_track_out_of_library_plays_next(app, tmp_path):
    from symmix.playlist import MODE_SEQUENTIAL

    music, dest, cfg_path = prepare(tmp_path, move_on=True, inside=False)
    win = open_window(app, cfg_path)
    try:
        win.playlist.mode = MODE_SEQUENTIAL
        row = win.playlist.index_of(str(music / "a.wav"))
        win.play_index(row)
        assert wait_until(app, lambda: win.engine.is_playing)

        win.move_track(row)
        assert wait_until(app, lambda: bool(win.engine.path) and win.engine.is_playing)
        pump(app, 0.2)

        assert os.path.isfile(str(dest / "a.wav"))
        assert len(win.playlist.tracks) == 2
        assert win.playlist.index_of(str(dest / "a.wav")) is None
        assert win.playlist.index_of(str(music / "b.wav")) is not None
        assert os.path.normcase(win.engine.path) == os.path.normcase(str(music / "b.wav"))
        assert "接着播放" in win.notice_text.text()
    finally:
        win.close()


def test_move_failure_keeps_file(app, tmp_path):
    music, dest, cfg_path = prepare(tmp_path, move_on=True, inside=True)
    win = open_window(app, cfg_path)
    try:
        # 扫描完再往目标目录放一个同名文件：不允许覆盖
        (dest / "a.wav").write_bytes(b"mine")
        row = win.playlist.index_of(str(music / "a.wav"))
        win.move_track(row)

        assert os.path.isfile(str(music / "a.wav")), "移动失败时文件必须留在原处"
        assert (dest / "a.wav").read_bytes() == b"mine"
        assert len(win.playlist.tracks) == 3
        assert win.playlist.index_of(str(music / "a.wav")) is not None
        assert "移动失败" in win.notice_text.text()
        assert "移动失败" in win.status_label.text()
    finally:
        win.close()


# --------------------------------------------------------------- 设置
def test_settings_rejects_enabled_without_target(app, tmp_path):
    music = tmp_path / "music"
    os.makedirs(music)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])

    dialog = SettingsDialog(cfg)
    try:
        dialog.move_options.check.setChecked(True)
        dialog.move_options.path_edit.setText("")
        dialog._save()
        assert dialog.result() != QDialog.Accepted, "没选目录时保存不能生效"
        assert cfg.get("move_enabled") is False
        assert cfg.get("move_dir") == ""

        dialog.move_options.path_edit.setText(str(music))
        dialog._save()
        assert dialog.result() == QDialog.Accepted
        assert cfg.get("move_enabled") is True
        assert os.path.normcase(cfg.get("move_dir")) == os.path.normcase(str(music))
    finally:
        dialog.close()


def test_move_settings_hint_only_reports_real_problems(app, tmp_path):
    """「移动文件」那一块最下面不再回显目标路径，只在真挡着保存时才说话。

    症状（用户反馈）：勾上开关、选好目录之后，目标目录框下面还多写一行
    「✔ 移动目标：D:\\Symmix\\Media\\…」，和上面的输入框完全重复 ——
    "看着本来就重复嘛，把它去掉"（T51）。
    改完之后这一行只剩两类内容：还没选目录、目录不可用；其余情况整行收起。
    """
    music = tmp_path / "music"
    music.mkdir()
    cfg = Config(str(tmp_path / "config.json"))

    dialog = SettingsDialog(cfg)
    try:
        options = dialog.move_options
        options.check.setChecked(True)
        options.path_edit.setText(str(music))
        assert options.problem() == "", "目录可用时不该报问题（否则保存会被挡住）"
        assert not options.hint.isVisibleTo(dialog), "目录可用时那一行要整行收起"
        assert options.hint.text() == ""

        # 没有目录 / 目录不存在：必须明说，否则用户不知道为什么点了保存没反应
        options.path_edit.setText("")
        assert options.hint.isVisibleTo(dialog)
        assert "还没选目录" in options.hint.text()

        options.path_edit.setText(str(tmp_path / "nope" / "media"))
        assert options.hint.isVisibleTo(dialog)
        assert options.hint.text().startswith("⚠ ")

        # 再填回可用目录：那一行重新收起，不留下"⚠ …"的残影
        options.path_edit.setText(str(music))
        assert not options.hint.isVisibleTo(dialog)
        assert options.hint.text() == ""
    finally:
        dialog.close()

