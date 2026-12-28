"""播放列表「行尾删除按钮物理删除文件」的界面级测试。

覆盖的需求：
* 点某一行的「删除」按钮 -> 那个文件真的从硬盘上消失（进回收站都不算，是物理删除）；
* 删完自动刷新播放列表（条目、计数都跟着变），界面顶部有红字提示；
* 删的正好是正在播放的那首 -> 按当前播放模式自动接上下一首并直接接着播放；
* 后面确实没有下一首时（顺序播放到末尾 / 列表只剩这一首）才停播；
* 删不掉（只读 / 被占用）时文件保留，红字提示写明「删除失败」；
* **Delete 键不再删曲目**（改成每行各自的「删除」按钮，见 `TrackList`）——
  按下去只当普通按键，文件必须还在。

为什么要从 Delete 键改成每行按钮：Delete 删的永远是"当前选中项"，而点一下行、
tab 一下都会换选中项，误删一次就再也不敢用了。按钮"删哪首点哪行"，看得见、点得准。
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
from PySide6.QtWidgets import QApplication

from symmix.config import Config
from symmix.playlist import MODE_REPEAT_ALL, MODE_SEQUENTIAL, MODE_SHUFFLE
from symmix.ui.main_window import MainWindow
from symmix.ui.playlist_panel import (  # noqa: E402
    ROLE_INDEX,
    action_button_rects,
    action_button_widths,
)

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


def prepare(tmp_path, names=("a.wav", "b.wav")):
    music = tmp_path / "music"
    for name in names:
        make_wav(str(music / name))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()
    return music, cfg_path


def select_row(win: MainWindow, path: str) -> int:
    index = win.playlist.index_of(path)
    assert index is not None
    win.playlist_panel.select_index(index)
    pump(QApplication.instance(), 0.05)
    return index


def delete_by_button(win: MainWindow) -> None:
    """点列表里**当前选中那一行**的「删除」按钮（曲目不再吃 Delete 键）。

    走真实的鼠标点击（不是直接 emit 信号）：命中测试、按钮矩形和委托绘制
    共用 `action_button_rects()`，这样才真的验到"画在哪儿就能点到哪儿"。
    """
    index = win.playlist_panel.selected_index()
    assert index is not None, "没有选中行，删不了"
    lst = win.playlist_panel._list
    row = next(r for r in range(lst.count()) if lst.item(r).data(ROLE_INDEX) == index)
    rect = lst.visualRect(lst.model().index(row, 0))
    # 宽度跟着列表实际字体走（T36：绘制与命中测试共用一份宽度）
    box = action_button_rects(
        rect, move_enabled=lst.move_enabled, widths=action_button_widths(lst.font())
    )["del"]
    QTest.mouseClick(lst.viewport(), Qt.LeftButton, Qt.NoModifier, box.center().toPoint())
    pump(QApplication.instance(), 0.2)


# --------------------------------------------------------------- 删文件
def test_delete_button_removes_file_and_refreshes_list(app, tmp_path):
    music, cfg_path = prepare(tmp_path)
    win = open_window(app, cfg_path)
    try:
        assert len(win.playlist.tracks) == 2
        target = str(music / "a.wav")
        select_row(win, target)

        delete_by_button(win)

        assert not os.path.exists(target), "文件没有被物理删除"
        assert len(win.playlist.tracks) == 1, "播放列表没有同步删除该条目"
        assert win.playlist.index_of(target) is None
        assert win.playlist_panel._list.count() == 1, "列表控件没有刷新"
        # 顶部红字提示
        assert win.notice_bar.isVisible()
        assert "已从硬盘物理删除" in win.notice_text.text()
        assert "a.wav" in win.notice_text.text()
        assert "#ff4d4f" in win.notice_bar.styleSheet(), "提示必须是红色字体"
        assert "已从硬盘删除" in win.status_label.text()
    finally:
        win.close()


def test_deleting_playing_track_plays_next_automatically(app, tmp_path):
    """删掉正在播放的这首：按播放模式自动接上下一首并直接出声，不用再点列表。"""
    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav", "c.wav"))
    win = open_window(app, cfg_path)
    try:
        win.playlist.mode = MODE_SEQUENTIAL
        first = str(music / "a.wav")
        win.play_index(select_row(win, first))
        assert wait_until(app, lambda: win.engine.is_playing)

        delete_by_button(win)

        assert not os.path.exists(first), "文件没有被物理删除"
        assert "接着播放" in win.notice_text.text()
        nxt = str(music / "b.wav")
        assert wait_until(app, lambda: win.engine.path == nxt and win.engine.is_playing), \
            "删掉正在播放的曲目后应该自动播放下一首"
        assert win.playlist.current is not None
        assert win.playlist.current.path == nxt
        assert win.title_label.text() == "b", "标题应该换成新的这首"
        assert win.playlist_panel.selected_index() == win.playlist.index_of(nxt)
        assert len(win.playlist.tracks) == 2
        assert "接着播放" in win.status_label.text()
    finally:
        win.close()

    saved = Config(cfg_path)
    assert saved.get("last_track") != first, "下次启动不该再去恢复一个已删除的文件"


def test_deleting_playing_track_wraps_in_repeat_all(app, tmp_path):
    """列表循环模式下删掉最后一首（正在播的）：回头接着放第一首。"""
    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav", "c.wav"))
    win = open_window(app, cfg_path)
    try:
        win.playlist.mode = MODE_REPEAT_ALL
        last = str(music / "c.wav")
        win.play_index(select_row(win, last))
        assert wait_until(app, lambda: win.engine.is_playing)

        delete_by_button(win)

        assert not os.path.exists(last)
        assert wait_until(app, lambda: win.engine.is_playing), "循环模式下不能停播"
        assert win.engine.path in (str(music / "a.wav"), str(music / "b.wav"))
        assert len(win.playlist.tracks) == 2
    finally:
        win.close()


def test_deleting_last_playing_track_in_sequential_mode_stops(app, tmp_path):
    """顺序播放到最后一首时删掉它：后面确实没歌了，才停下并说明原因。"""
    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav"))
    win = open_window(app, cfg_path)
    try:
        win.playlist.mode = MODE_SEQUENTIAL
        last = str(music / "b.wav")
        win.play_index(select_row(win, last))
        assert wait_until(app, lambda: win.engine.is_playing)

        delete_by_button(win)

        assert not os.path.exists(last)
        pump(app, 0.2)
        assert not win.engine.is_playing
        assert win.engine.path is None
        assert "没有下一首" in win.notice_text.text()
        assert "播放已停止" in win.status_label.text()
        assert len(win.playlist.tracks) == 1
    finally:
        win.close()


def test_deleting_playing_track_in_shuffle_keeps_playing(app, tmp_path):
    """随机模式下删掉正在播放的那首：继续随机放剩下的，不会停。"""
    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav", "c.wav", "d.wav"))
    win = open_window(app, cfg_path)
    try:
        win.playlist.mode = MODE_SHUFFLE
        first = str(music / "b.wav")
        win.play_index(select_row(win, first))
        assert wait_until(app, lambda: win.engine.is_playing)

        delete_by_button(win)

        assert not os.path.exists(first)
        assert wait_until(app, lambda: win.engine.is_playing), "随机模式下也不能停播"
        assert win.engine.path != first
        assert win.playlist.index_of(win.engine.path) is not None, "接着放的必须是列表里还存在的曲目"
        assert len(win.playlist.tracks) == 3
    finally:
        win.close()


def test_delete_status_is_replaced_once_playback_starts(app, tmp_path):
    """删掉最后一首后状态栏写着“播放已停止”；一旦从列表里重新开始播放，
    这条过时的提示必须立刻消失 —— 状态栏只留“刚才那件事的回执”，
    播放中它应该是空的（曲名常驻左上角标题，不再重复，见 T46）。"""
    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav"))
    win = open_window(app, cfg_path)
    try:
        win.playlist.mode = MODE_SEQUENTIAL
        last = str(music / "b.wav")
        win.play_index(select_row(win, last))
        assert wait_until(app, lambda: win.engine.is_playing)

        delete_by_button(win)
        assert "播放已停止" in win.status_label.text()

        # 用户接着从列表最上面开始播放
        win.play_index(select_row(win, str(music / "a.wav")))
        pump(app, 0.1)
        text = win.status_label.text()
        assert "已从硬盘删除" not in text, "开始播放新歌后，删除提示必须让位"
        assert "播放已停止" not in text
        assert wait_until(app, lambda: win.engine.is_playing)
        assert wait_until(app, lambda: win.status_label.text() == ""), \
            "播放中状态栏应该是空的：曲名已经在上方标题里，不再重复"
    finally:
        win.close()


def test_delete_status_expires_by_itself(app, tmp_path):
    """删除提示是临时消息：没人理它也会自己回落成当前播放状态。"""
    music, cfg_path = prepare(tmp_path)
    win = open_window(app, cfg_path)
    try:
        # 0.2 秒太短：点按钮本身就要 pump 一小会儿，提示可能在断言之前就过期了
        short_delete_status(win, 1.0)
        target = str(music / "a.wav")
        select_row(win, target)
        delete_by_button(win)
        assert "已从硬盘删除" in win.status_label.text()

        assert wait_until(
            app,
            lambda: "已从硬盘删除" not in win.status_label.text(),
            timeout=3.0,
        ), "删除提示应该到点自动消失"
        assert win.status_label.text() == "", "回执到点后状态栏该收回空（不再写“正在播放 X”）"
    finally:
        win.close()


def short_delete_status(win: MainWindow, seconds: float) -> None:
    """把“删除提示在状态栏留多久”调短，便于测试（不改全局默认值）。"""
    win._delete_status_seconds = seconds


def test_delete_failure_keeps_file_and_warns(app, tmp_path):
    music, cfg_path = prepare(tmp_path)
    win = open_window(app, cfg_path)
    target = str(music / "a.wav")
    try:
        select_row(win, target)
        os.chmod(target, 0o444)          # 只读文件：Windows 下 os.remove 会拒绝
        delete_by_button(win)

        assert os.path.exists(target), "删除失败时不能把文件弄丢"
        assert len(win.playlist.tracks) == 2
        assert win.notice_bar.isVisible()
        assert "删除失败" in win.notice_text.text()
    finally:
        os.chmod(target, 0o666)
        win.close()


def test_delete_last_track_empties_playlist(app, tmp_path):
    music, cfg_path = prepare(tmp_path, names=("only.wav",))
    win = open_window(app, cfg_path)
    try:
        target = str(music / "only.wav")
        select_row(win, target)
        delete_by_button(win)

        assert not os.path.exists(target)
        assert win.playlist.tracks == []
        assert win.playlist_panel._list.count() == 0
        assert win.playlist_panel.selected_index() is None
    finally:
        win.close()


def test_notice_auto_hides(app, tmp_path):
    """红字提示到点自己消失（不用一直霸着窗口顶部）。"""
    music, cfg_path = prepare(tmp_path)
    win = open_window(app, cfg_path)
    try:
        win.show_notice("测试提示", seconds=0.1)
        assert win.notice_bar.isVisible()
        assert wait_until(app, lambda: not win.notice_bar.isVisible(), timeout=3.0)
        win.show_notice("再显示一次", seconds=0)
        assert win.notice_bar.isVisible()
        win.hide_notice()
        assert not win.notice_bar.isVisible()
    finally:
        win.close()


def test_second_delete_overwrites_notice_immediately(app, tmp_path):
    """连删两个文件：第二条提示立刻覆盖第一条，不用等前一条消失，也不用点任何按钮。"""
    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav", "c.wav"))
    win = open_window(app, cfg_path)
    try:
        first = str(music / "a.wav")
        select_row(win, first)
        delete_by_button(win)
        assert win.notice_bar.isVisible()
        assert "a.wav" in win.notice_text.text()

        pump(app, 0.2)                    # 1 秒之内接着删第二个
        second = str(music / "b.wav")
        assert win.playlist.index_of(second) is not None
        select_row(win, second)
        delete_by_button(win)

        text = win.notice_text.text()
        assert "b.wav" in text
        assert "a.wav" not in text, "旧提示应该被新提示直接覆盖"
        assert win.notice_bar.isVisible()
        assert not os.path.exists(first) and not os.path.exists(second)
        assert len(win.playlist.tracks) == 1
    finally:
        win.close()


def test_loaded_file_is_not_locked(app, tmp_path):
    """整曲解码进内存、文件句柄早就关了：播放中也能改名/删除，不会“正在被引用”。"""
    music, cfg_path = prepare(tmp_path, names=("a.wav",))
    win = open_window(app, cfg_path)
    try:
        target = str(music / "a.wav")
        win.play_index(0)
        assert wait_until(app, lambda: win.engine.is_playing)
        renamed = target + ".bak"
        os.rename(target, renamed)        # 文件被占用时 Windows 会抛 PermissionError
        assert os.path.exists(renamed)
        os.rename(renamed, target)

        win.engine.pause()                # 暂停状态下删也一样
        select_row(win, target)
        delete_by_button(win)
        assert not os.path.exists(target)
        assert win.playlist.tracks == []
    finally:
        win.close()


def test_delete_key_no_longer_deletes_tracks(app, tmp_path):
    """Delete 键不再删曲目：文件必须留在硬盘上（改成每行「删除」按钮了）。

    症状回归：以前在列表里误按一下 Delete，**当前选中**的那首连文件一起没了；
    现在曲目只认行尾的「删除」按钮，Delete 只归图片墙。
    """
    music, cfg_path = prepare(tmp_path)
    win = open_window(app, cfg_path)
    try:
        target = str(music / "a.wav")
        index = select_row(win, target)
        win.playlist_panel._list.setFocus()
        pump(app, 0.1)

        QTest.keyClick(win.playlist_panel._list, Qt.Key_Delete)
        pump(app, 0.2)

        assert os.path.isfile(target), "列表里按 Delete 还把文件删了"
        assert len(win.playlist.tracks) == 2
        assert win.playlist.index_of(target) == index
        # 焦点在列表上时，主窗口也不许把这次 Delete 抢去删图
        assert win._handle_key(Qt.Key_Delete, Qt.NoModifier) is False
    finally:
        win.close()


def test_delete_goes_to_trash_and_says_so(app, tmp_path, monkeypatch):
    """回收站可用时：提示必须写明“已移入回收站、可以还原”，状态栏也一样。

    这条用假的 `_shell_trash`（真删文件、返回 True）：测试不能往用户真实回收站里
    塞东西，要验的是**文案与流程**——用户得知道自己还有一次后悔的机会。
    """
    from symmix import recycle

    music, cfg_path = prepare(tmp_path)
    win = open_window(app, cfg_path)
    try:
        target = str(music / "a.wav")
        index = select_row(win, target)

        def fake_trash(path: str) -> bool:
            os.remove(path)
            return True

        monkeypatch.setenv("SYMMIX_TRASH", "1")
        monkeypatch.setattr(recycle, "_shell_trash", fake_trash)

        win.delete_track(index)

        assert not os.path.exists(target)
        assert "回收站" in win.notice_text.text(), "进回收站要写清东西去了哪儿"
        assert "还原" in win.notice_text.text(), "要告诉用户还能从回收站还原"
        assert "回收站" in win.status_label.text()
    finally:
        win.close()



# --------------------------------------------------------------- 右键批量删除
def test_batch_delete_entry_only_appears_with_two_or_more_selected(app, tmp_path):
    """右键菜单的「删除所选…」只在多选（≥2 首）时出现；单首仍走行尾的删除按钮。"""
    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav", "c.wav"))
    win = open_window(app, cfg_path)
    try:
        paths = [str(music / name) for name in ("a.wav", "b.wav")]
        single = win.track_context_menu([paths[0]], [0])
        labels = [act.text() for act in single.actions() if act.text()]
        assert "删除所选 1 首…" not in labels
        assert not any("纯音乐" in label for label in labels)

        pair = win.track_context_menu(paths, [0, 1])
        labels = [act.text() for act in pair.actions() if act.text()]
        assert "删除所选 2 首…" in labels
        assert "将所选 2 首标记为纯音乐…" not in labels, "歌词功能默认关着，不该出现这个入口"
        assert pair.actions()[-1].text() == "删除所选 2 首…", "删除永远排在菜单最末"
    finally:
        win.close()


def test_batch_delete_cancel_changes_nothing(app, tmp_path, monkeypatch):
    """确认框默认「否」：点否之后文件、列表一个都不动。"""
    from PySide6.QtWidgets import QMessageBox
    from symmix.ui import main_window as mw_module

    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav", "c.wav"))
    win = open_window(app, cfg_path)
    try:
        seen = {}

        def fake_question(parent, title, text, buttons, default):
            seen.update(title=title, text=text, buttons=buttons, default=default)
            return QMessageBox.No

        monkeypatch.setattr(mw_module, "headless", lambda: False)
        monkeypatch.setattr(mw_module.QMessageBox, "question", fake_question)
        assert win.delete_tracks([0, 1]) is False
        assert "回收站" in seen["text"] and "还原" in seen["text"]
        assert seen["default"] == QMessageBox.No
        assert len(win.playlist.tracks) == 3
        assert all((music / name).is_file() for name in ("a.wav", "b.wav", "c.wav"))
    finally:
        win.close()


def test_batch_delete_playing_track_and_its_next_plays_a_surviving_track(app, tmp_path):
    """正在播的那首和「下一首」都在所选里：一次删完，接着放的是没被选中的下一首。

    顺序必须是先删非当前曲目、当前曲目最后删，否则 `_next_path_after()` 会把
    已经被选中要删的 b 算成下一首，删完就停在空处。
    """
    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav", "c.wav", "d.wav"))
    win = open_window(app, cfg_path)
    try:
        win.playlist.mode = MODE_SEQUENTIAL
        a = str(music / "a.wav")
        b = str(music / "b.wav")
        c = str(music / "c.wav")
        win.play_index(select_row(win, a))
        assert wait_until(app, lambda: win.engine.is_playing)

        assert win.delete_tracks([0, 1], confirm=False) is True

        assert not os.path.exists(a) and not os.path.exists(b)
        assert win.playlist.index_of(a) is None and win.playlist.index_of(b) is None
        assert wait_until(app, lambda: win.engine.path == c and win.engine.is_playing), \
            "应该接上列表里还活着的 c，而不是已经被删掉的 b"
        assert len(win.playlist.tracks) == 2
        text = win.notice_text.text()
        assert "2 首" in text and "接着播放" in text
        assert "c" in text
        assert win.status_label.text() == text
    finally:
        win.close()


def test_batch_delete_partial_failure_keeps_file_and_pins_message(app, tmp_path):
    """批量里有一首删不掉：删掉的那首正常移除，失败的留在列表，提示钉住且点名文件和原因。"""
    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav", "c.wav"))
    win = open_window(app, cfg_path)
    a = str(music / "a.wav")
    b = str(music / "b.wav")
    try:
        os.chmod(b, 0o444)          # 只读文件：Windows 下 os.remove 会拒绝
        assert win.delete_tracks([0, 1], confirm=False) is True

        assert not os.path.exists(a)
        assert os.path.exists(b), "删不掉的文件必须留在硬盘上"
        assert win.playlist.index_of(a) is None
        assert win.playlist.index_of(b) is not None
        assert len(win.playlist.tracks) == 2
        text = win.notice_text.text()
        assert "b.wav" in text and "文件还在硬盘上" in text
        assert win.status_label.text() == text
        assert win._status_pinned is True, "失败信息不能自己消失"
    finally:
        os.chmod(b, 0o666)
        win.close()


def test_batch_delete_missing_file_removes_entry_and_reports_it(app, tmp_path):
    """选中的文件早就被删掉了：只从播放列表移除并计数，不算删除失败。"""
    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav", "c.wav"))
    win = open_window(app, cfg_path)
    try:
        a = str(music / "a.wav")
        b = str(music / "b.wav")
        os.remove(a)               # 程序外被删掉了

        assert win.delete_tracks([0, 1], confirm=False) is True

        assert win.playlist.index_of(a) is None and win.playlist.index_of(b) is None
        assert len(win.playlist.tracks) == 1
        assert not os.path.exists(b)
        text = win.notice_text.text()
        assert "本来就不在了" in text and "1 个文件" in text
        assert win._status_pinned is False
    finally:
        win.close()


def test_batch_delete_cleans_favorites_playlists_and_lyrics(app, tmp_path):
    """批量删除也走全套清理：收藏、自建歌单、歌词任务 / 等待 / 镜像文件一起清掉。"""
    from symmix import lyrics_store as lyr_store

    music, cfg_path = prepare(tmp_path, names=("a.wav", "b.wav", "c.wav"))
    win = open_window(app, cfg_path)
    try:
        a = str(music / "a.wav")
        b = str(music / "b.wav")
        c = str(music / "c.wav")
        assert win.favorites.toggle_track(a) is True
        item, _code = win.create_playlist("清理", [a, b, c])
        assert item is not None
        pid = item["id"]

        mirror = win.lyrics.write_text(
            a, "[00:01.00]要一起清掉的镜像\n", state=lyr_store.STATE_GENERATED
        )
        assert mirror and os.path.isfile(mirror)
        key = win._lyrics_key(a)
        queued_job = type("FakeJob", (), {
            "interrupted": False,
            "isRunning": lambda self: True,
            "requestInterruption": lambda self: setattr(self, "interrupted", True),
        })()
        win._lyrics_jobs[key] = queued_job
        win._lyrics_queue = [(a, False)]
        win._lyrics_wait_key = key
        win._lyrics_wait_path = a

        indices = [i for i, t in enumerate(win.playlist.tracks) if t.path in (a, b)]
        assert len(indices) == 2
        assert win.delete_tracks(indices, confirm=False) is True

        assert not os.path.exists(mirror)
        assert win.lyrics.entry(a) is None
        assert queued_job.interrupted is True
        assert key not in win._lyrics_jobs
        assert win._lyrics_queue == []
        assert win._lyrics_wait_key == ""
        assert win.favorites.is_track(a) is False
        assert win.user_playlists.tracks(pid) == [c]
        assert win._all_tracks and all(t.path != a for t in win._all_tracks)
    finally:
        win.close()

