"""把文件夹拖进窗口就能加目录（左半 = 音乐，右半 = 图片）。

需求原话：拖目录比"打开设置 → 添加目录…"更快，但必须满足四条：

1. 判断目录是否已经在清单里（在就提示"已加过"，不加第二次）；
2. 拖的是包含已有子目录的大目录 → 合并（不能把同一批文件导两遍）；
3. 加完自动刷一遍列表（不刷新等于没加）；
4. **不能打断正在播的那首**。

另外两条产品纪律：
* 只接受**目录**：拖单个文件进来没有意义（播放列表由目录扫描生成），一律忽略；
* 设置窗口里的两个目录列表也能拖（和主界面同一套判定）。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

from symmix.ui.settings_dialog import DropDirList, SettingsDialog  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 6.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def make_wav(path: str, seconds: float = 1.0) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * seconds)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)
    return path


def make_photo(path: str) -> str:
    """造一张"只要扩展名对就算图片"的文件（扫描器只看扩展名，不解码内容）。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n")
    return path


def wait_drop_scan(app, win) -> bool:
    """等"拖入即扫描"跑完（扫完线程引用被清空）。"""
    return wait_until(app, lambda: win._drop_scan_thread is None)


def open_window(app, tmp_path, *, music_dirs=None) -> MainWindow:
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set_paths("music", list(music_dirs or []))
    cfg.set_paths("image", [])
    win = MainWindow(cfg)

    win.resize(1000, 620)
    win.show()
    pump(app, 0.2)
    return win



def test_drop_music_dir_adds_it(tmp_path, app):
    """拖到左半 → 先扫一遍，扫到有音乐就加进「音乐目录」，回执写清正在检查。"""
    folder = tmp_path / "m1"
    make_wav(str(folder / "a.wav"))
    win = open_window(app, tmp_path)
    try:
        text = win.add_dirs_from_drop([str(folder)], "music")
        assert "正在检查" in text
        assert wait_drop_scan(app, win), "拖入后的扫描没有结束"
        assert win.cfg.paths("music") == [str(folder)]
        assert win.cfg.paths("image") == []
    finally:
        win.close()
        pump(app, 0.1)


def test_drop_empty_dir_is_skipped(tmp_path, app):
    """空目录（或只有不支持的文件）**不加**：清单里不留一条永远扫不出东西的目录。

    用户原话：拖进来一个目录里一首歌都没有，加进去只是让元数据更冗余。
    所以先扫再决定，并且必须明说"没有音乐、已跳过"，不能悄悄什么都不做。
    """
    empty = tmp_path / "noAudio"
    empty.mkdir()
    win = open_window(app, tmp_path)
    try:
        text = win.add_dirs_from_drop([str(empty)], "music")
        assert text, "拖入空目录也要给一句回执"
        assert wait_drop_scan(app, win)
        assert win.cfg.paths("music") == [], "空目录被加进清单了"
        assert "一个都没加" in win.status_label.text()
    finally:
        win.close()
        pump(app, 0.1)


def test_dropped_dir_receipt_is_a_status_line_not_a_red_notice(tmp_path, app):
    """加目录是"消息"，回执写在左下角；顶部红条是"删掉了什么"的专属位置。"""
    folder = tmp_path / "m1b"
    make_wav(str(folder / "a.wav"))
    win = open_window(app, tmp_path)
    try:
        win.add_dirs_from_drop([str(folder)], "music")
        assert win.notice_text.text() == "", "加目录不该占用顶部红条"
        assert "正在检查" in win.status_label.text()
        assert wait_drop_scan(app, win)
        assert win.notice_text.text() == ""
    finally:
        win.close()
        pump(app, 0.1)


def test_drop_scan_summary_lists_each_dir():
    """扫描结果那段话要一个目录一行：有内容的写数量，空的写明已跳过。"""
    from symmix.scanner import ScanResult
    from symmix.ui.main_window import drop_scan_summary

    ok = ScanResult(root="x", files=["a.mp3", "b.mp3"], unsupported=["c.wma"])
    empty = ScanResult(root="y")
    summary, keep = drop_scan_summary([("D:/m/ok", ok), ("D:/m/empty", empty)], "music")
    assert keep == ["D:/m/ok"]
    assert "2 个" in summary and "已排除" in summary
    assert "已跳过" in summary
    assert "ok" in summary and "empty" in summary
    assert "扫描了 2 个目录" in summary


def test_drop_same_dir_again_is_skipped(tmp_path, app):
    """同一个目录拖两次：第二次只提示"已在清单里"，清单不能出现两条。"""
    folder = tmp_path / "m2"
    make_wav(str(folder / "a.wav"))
    win = open_window(app, tmp_path)
    try:
        win.add_dirs_from_drop([str(folder)], "music")
        assert wait_drop_scan(app, win)
        text = win.add_dirs_from_drop([str(folder)], "music")
        assert "已在清单里" in text
        assert win.cfg.paths("music") == [str(folder)]
    finally:
        win.close()
        pump(app, 0.1)


def test_drop_child_of_existing_dir_is_skipped(tmp_path, app):
    """已有父目录时再拖它的子目录 → 跳过（否则同一批文件会被扫两遍）。"""
    parent = tmp_path / "m3"
    child = parent / "sub"
    make_wav(str(child / "a.wav"))
    win = open_window(app, tmp_path)
    try:
        win.add_dirs_from_drop([str(parent)], "music")
        assert wait_drop_scan(app, win)
        text = win.add_dirs_from_drop([str(child)], "music")
        assert "已被上级目录包含" in text
        assert win.cfg.paths("music") == [str(parent)]
    finally:
        win.close()
        pump(app, 0.1)


def test_drop_parent_merges_children(tmp_path, app):
    """先加了子目录，再拖来父目录 → 合并成父目录一条（子目录被吸收）。"""
    parent = tmp_path / "m4"
    child = parent / "sub"
    make_wav(str(child / "a.wav"))
    win = open_window(app, tmp_path)
    try:
        win.add_dirs_from_drop([str(child)], "music")
        assert wait_drop_scan(app, win)
        assert win.cfg.paths("music") == [str(child)]
        win.add_dirs_from_drop([str(parent)], "music")
        assert wait_drop_scan(app, win)
        assert win.cfg.paths("music") == [str(parent)]
    finally:
        win.close()
        pump(app, 0.1)


def test_drop_on_right_half_goes_to_photo_dirs(tmp_path, app):
    """右半 = 图片目录：不能跑到音乐清单里去。"""
    folder = tmp_path / "p1"
    make_photo(str(folder / "a.jpg"))
    win = open_window(app, tmp_path)
    try:
        win.add_dirs_from_drop([str(folder)], "image")
        assert wait_drop_scan(app, win)
        assert win.cfg.paths("image") == [str(folder)]
        assert win.cfg.paths("music") == []
    finally:
        win.close()
        pump(app, 0.1)


def test_drop_empty_photo_dir_is_skipped(tmp_path, app):
    """图片侧同理：目录里一张图都没有就不加，并说清是"没有图片"。"""
    empty = tmp_path / "noPhoto"
    empty.mkdir()
    win = open_window(app, tmp_path)
    try:
        win.add_dirs_from_drop([str(empty)], "image")
        assert wait_drop_scan(app, win)
        assert win.cfg.paths("image") == []
        assert "图片" in win.status_label.text()
    finally:
        win.close()
        pump(app, 0.1)


def test_dropped_files_are_ignored(tmp_path, app):
    """拖单个音频文件进来：什么都不发生（播放列表只认目录）。"""
    wav = make_wav(str(tmp_path / "loose.wav"))
    win = open_window(app, tmp_path)
    try:
        assert win.add_dirs_from_drop([wav], "music") == ""
        assert win.cfg.paths("music") == []
    finally:
        win.close()
        pump(app, 0.1)


def test_dropping_does_not_interrupt_playback(tmp_path, app):
    """加目录会重扫，但**正在播的那首不能被打断**（曲目与音频流都不动）。

    注意要先把这首所在的目录配好：重扫是按"配置里的目录"重建播放列表的，
    曲目不在任何被监控目录里时，重扫后它当然就没了（那是正常行为，不是 bug）。
    """
    lib = tmp_path / "lib"
    lib.mkdir()
    wav = make_wav(str(lib / "a.wav"), 3.0)
    folder = tmp_path / "m5"
    make_wav(str(folder / "b.wav"))
    win = open_window(app, tmp_path, music_dirs=[str(lib)])
    try:
        assert wait_until(app, lambda: len(win.playlist) == 1), "启动扫描没扫到那首"
        win.play_index(0, autoplay=False, manual=True)
        assert wait_until(app, lambda: win.engine.is_loaded)
        before_path = win.engine.path

        win.add_dirs_from_drop([str(folder)], "music")
        assert wait_drop_scan(app, win)
        pump(app, 0.8)

        assert win.playlist.current is not None
        assert win.playlist.current.path == wav
        assert win.engine.path == before_path, "加目录把正在播放的曲目换掉了"
    finally:
        win.close()
        pump(app, 0.1)



def test_drop_hint_follows_mouse_side(tmp_path, app):
    """拖到左半高亮「音乐目录」，右半高亮「图片目录」；离开就收起来。"""
    from PySide6.QtCore import QPoint

    win = open_window(app, tmp_path)
    try:
        left = win._drop_rect("music")
        win._show_drop_hint("music")
        assert win._drop_hint is not None and not win._drop_hint.isHidden()
        assert "音乐目录" in win._drop_hint.text()
        win._show_drop_hint("image")
        assert "图片目录" in win._drop_hint.text()
        win._hide_drop_hint()
        assert win._drop_hint.isHidden()

        assert win._drop_side_at(QPoint(left.left() + 5, left.center().y())) == "music"
        assert win._drop_side_at(QPoint(left.right() + 400, left.center().y())) == "image"
    finally:
        win.close()
        pump(app, 0.1)


def test_settings_dir_lists_can_check_and_uncheck_all(tmp_path, app):
    """「全部勾选 / 全部取消」：目录一多，一个个点太烦（用户点名要的两颗按钮）。

    两条纪律：① 只改控件状态，**不写配置**（点「保存」才生效，点错了还能取消）；
    ② 位置在「移除所选」**前面**（那颗是不可逆操作，永远排最后）。
    """
    from PySide6.QtCore import Qt

    cfg = Config(str(tmp_path / "config.json"))
    dirs_ = [str(tmp_path / "d1"), str(tmp_path / "d2"), str(tmp_path / "d3")]
    for d in dirs_:
        os.makedirs(d, exist_ok=True)
    cfg.set_paths("music", dirs_)
    dialog = SettingsDialog(cfg)
    try:
        editor = dialog.music_editor
        assert editor.set_all_checked(False) == 3
        assert all(
            editor._list.item(i).checkState() == Qt.Unchecked for i in range(editor._list.count())
        )
        # 只改控件，不动配置
        assert cfg.paths("music") == dirs_
        assert editor.set_all_checked(True) == 3
        assert all(
            editor._list.item(i).checkState() == Qt.Checked for i in range(editor._list.count())
        )
        # 点「保存」才落盘
        dialog._save()
        assert all(entry.get("enabled") for entry in cfg.entries("music"))
    finally:
        dialog.reject()
        pump(app, 0.1)


def test_settings_dir_lists_accept_dropped_dirs(tmp_path, app):
    """设置窗口的两个目录列表也支持拖入（同一个 DropDirList 实现）。"""
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("music_dirs", [])
    cfg.set("image_dirs", [])
    dialog = SettingsDialog(cfg)
    try:
        for editor in (dialog.music_editor, dialog.image_editor):
            assert isinstance(editor._list, DropDirList)
            assert editor._list.acceptDrops()
        folder = tmp_path / "byDrop"
        folder.mkdir()
        added = dialog.music_editor.add_paths([str(folder)], confirm_merge=True)
        assert added == [str(folder)]
        assert cfg.paths("music") == [str(folder)]
    finally:
        dialog.reject()
        pump(app, 0.1)


