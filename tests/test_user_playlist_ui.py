"""自建歌单界面链路：新建 / 切换视图 / 右键加入 / 维护窗口 / 与删除移动联动。

在防什么：
* 音乐侧只有三种视图（全部 / 收藏 / 歌单），切歌单必须把收藏开关关掉，反之亦然；
* 切视图只换内存里的曲目集合，**绝不重扫磁盘**；正在播的歌还在新集合里就接着放，
  不在就跟着断（同 T94 的收藏视图）；
* 右键多选加入歌单要去重，已经存在的歌自动跳过并如实回执；
* 歌单是用户数据：写盘失败要说一句；维护窗口点「保存」才落盘，点「取消」一个字节都不动；
* 我们自己删除 / 移动文件时才联动歌单记录（拔盘不改记录）。
"""
import json
import os
import sys
import time

import numpy as np
import pytest
import soundfile as sf
from PySide6.QtWidgets import QAbstractItemView, QApplication

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix import theme  # noqa: E402
from symmix import user_playlists as up  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.playlist_manager_dialog import PlaylistManagerDialog  # noqa: E402
from symmix.ui.playlist_name_dialog import PlaylistNameDialog  # noqa: E402

os.environ.setdefault("SYMMIX_TRASH", "0")

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_wav(path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * 2)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 8.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture()
def window(app, tmp_path):
    """一个真窗口：三首歌（a / b / c），配置与歌单都放在临时目录。"""
    music = tmp_path / "music"
    for name in ("a.wav", "b.wav", "c.wav"):
        make_wav(str(music / name))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    pump(app, 0.2)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    yield win, music, cfg_path
    win.close()
    pump(app, 0.1)


def paths_of(music):
    return [str(music / n) for n in ("a.wav", "b.wav", "c.wav")]


# ---------------------------------------------------------------- 新建 / 切换
def test_create_playlist_switches_view_and_persists(app, window):
    """新建歌单后立刻切到歌单视图：顺序按用户给的来，落盘文件与配置同步记下。"""
    win, music, _cfg_path = window
    a, b, c = paths_of(music)
    item, code = win.create_playlist("通勤", [c, a])
    assert code == up.NAME_OK and item is not None
    pump(app, 0.1)

    assert [t.path for t in win.playlist.tracks] == [c, a], "歌单顺序 = 用户加进来的顺序"
    assert win.playlist_panel._title.text() == "播放列表（通勤）"
    assert win.playlist_panel.playlist_view_name() == "通勤"
    assert win.cfg.get("active_playlist_id") == item["id"]
    assert win.cfg.get("favorites_only_music") is False
    with open(win.user_playlists.path, "r", encoding="utf-8") as fh:
        saved = json.load(fh)
    assert saved["playlists"][0]["name"] == "通勤"
    assert saved["playlists"][0]["tracks"] == [c, a]


def test_favorites_and_playlist_views_are_mutually_exclusive(app, window):
    """切进歌单会关掉收藏视图；点「只听收藏」或「播放全部」都会退出歌单视图。"""
    win, music, _cfg_path = window
    a, b, _c = paths_of(music)
    win.toggle_track_favorite(win.playlist.index_of(a))
    item, _ = win.create_playlist("一张", [a, b])
    pid = item["id"]

    win.set_favorites_mode(True)
    pump(app, 0.1)
    assert win.playlist_panel.favorites_mode() is True
    assert win.playlist_panel.playlist_view_name() == ""
    assert win.cfg.get("active_playlist_id") == ""
    assert [t.path for t in win.playlist.tracks] == [a]
    assert win.playlist_panel._title.text() == "播放列表（收藏）"

    win.play_playlist(pid)
    pump(app, 0.1)
    assert win.playlist_panel.favorites_mode() is False
    assert win.playlist_panel.playlist_view_name() == "一张"
    assert win.cfg.get("favorites_only_music") is False
    assert [t.path for t in win.playlist.tracks] == [a, b]

    win.set_favorites_mode(True)
    win.set_favorites_mode(False)
    pump(app, 0.1)
    assert win.cfg.get("active_playlist_id") == ""
    assert win.playlist_panel._title.text() == "播放列表（全部）"
    assert len(win.playlist.tracks) == 3


def test_empty_playlist_has_its_own_hint_and_message(app, window):
    """空歌单视图：标题写歌单名，列表中间写清「右键加入」，状态行也解释一句。"""
    win, _music, _cfg_path = window
    item, _ = win.create_playlist("空的", [])
    pump(app, 0.1)
    assert win.playlist.tracks == []
    assert "歌单" in win._empty_hint_text() and "右键" in win._empty_hint_text()
    assert "右键" in win.status_label.text(), "刚建完空歌单就要告诉用户下一步怎么加歌"
    assert win.playlist_panel.playlist_view_name() == item["name"]
    win.play_playlist(item["id"])
    pump(app, 0.1)
    assert "还是空的" in win.status_label.text()


def test_switching_playlist_keeps_playing_track_when_it_belongs(app, window):
    """正在播的那首还在新歌单里：切视图不打断播放；不在：立刻接下一首（同 T94）。"""
    win, music, _cfg_path = window
    a, b, _c = paths_of(music)
    one, _ = win.create_playlist("含a", [a])
    two, _ = win.create_playlist("含b", [b])
    win.play_playlist(one["id"])
    pump(app, 0.1)
    win.play_index(0)
    assert wait_until(app, lambda: win.engine.is_playing)
    assert win.engine.path == a

    win.play_playlist(two["id"])
    pump(app, 0.2)
    assert win.engine.path == b, "a 不在新歌单里，要换成 b"
    assert win.engine.is_playing
    assert "已切换" in win.status_label.text()
    assert win.playlist_panel.playlist_view_name() == "含b"


def test_switching_to_empty_playlist_stops_orphan_playback(app, window):
    """切到一张空歌单：列表 0 首，声音必须跟着停，别出现「列表空、歌还在响」。"""
    win, music, _cfg_path = window
    a = str(music / "a.wav")
    win.create_playlist("含a", [a])
    win.play_index(0)
    assert wait_until(app, lambda: win.engine.is_playing)

    win.create_playlist("空", [])
    pump(app, 0.2)
    assert win.playlist.tracks == []
    assert not win.engine.path
    assert not win.engine.is_playing
    assert win.title_label.text() == "未在播放"
    assert "播放已停止" in win.status_label.text()
    assert win._resume_playback is None, "切视图停掉的歌不该记进「插回盘接着放」"


def test_active_playlist_restored_on_restart(app, tmp_path):
    """重开程序：配置里记的 active_playlist_id 还在，启动扫描完直接是那张歌单的曲目。"""
    music = tmp_path / "music"
    for name in ("a.wav", "b.wav"):
        make_wav(str(music / name))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    try:
        win.resize(1000, 640)
        win.show()
        pump(app, 0.2)
        assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
        b = str(music / "b.wav")
        win.create_playlist("只放b", [b])
        win.cfg.save()
    finally:
        win.close()
        pump(app, 0.1)

    again = MainWindow(Config(cfg_path))
    try:
        again.resize(1000, 640)
        again.show()
        pump(app, 0.2)
        assert wait_until(app, lambda: again._scan_thread is None and again._last_counts is not None)
        assert again.playlist_panel.playlist_view_name() == "只放b"
        assert [t.path for t in again.playlist.tracks] == [str(music / "b.wav")]
    finally:
        again.close()
        pump(app, 0.1)


def test_clearing_all_music_dirs_makes_playlist_unplayable_but_keeps_records(app, window):
    """清空全部音乐目录后：歌单记录保留，但列表里不许再凭 os.path.isfile() 把歌塞回来（T156）。"""
    win, music, _cfg_path = window
    a, b, c = paths_of(music)
    item, _ = win.create_playlist("整张", [a, b, c])
    pid = item["id"]
    pump(app, 0.1)
    assert [t.path for t in win.playlist.tracks] == [a, b, c]

    win.cfg.set("music_dirs", [])
    win.reload_library()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts == (0, 0))
    pump(app, 0.1)

    assert os.path.isfile(a), "文件还在硬盘上，只是目录不在曲库里"
    assert win.user_playlists.tracks(pid) == [a, b, c], "歌单记录是用户数据，不因为移出目录自动删除"
    assert win.playlist.tracks == [], "目录全清空后歌单里不该还有能播的歌"
    assert win._music_tracks() == []
    assert "不在当前音乐目录" in win._empty_hint_text()

    menu = win.playlist_panel._playlist_menu
    action = next(act for act in menu.actions() if act.text().startswith("整张（"))
    assert action.isEnabled() is False
    assert action.text() == "整张（当前没有可播的歌曲）"
    # 禁用的歌单必须显示成灰色（不是高亮色），鼠标划过也不亮强调底纹（T156 续）
    for mode in (theme.MODE_DARK, theme.MODE_LIGHT):
        qss = theme.stylesheet("pink", mode)
        muted = theme.PALETTES[mode]["muted"]
        selected_at = qss.index("QMenu::item:selected")
        disabled_at = qss.index("QMenu::item:disabled {")
        assert disabled_at > selected_at, "禁用规则要写在 :selected 后面才能盖住高亮色"
        disabled_block = qss[disabled_at:qss.index("}", disabled_at) + 1]
        assert f"color: {muted}" in disabled_block, "禁用歌单的文字要用主题的灰色 MUTED"
        assert "background: transparent" in disabled_block
        hover_at = qss.index("QMenu::item:disabled:selected")
        hover_block = qss[hover_at:qss.index("}", hover_at) + 1]
        assert f"color: {muted}" in hover_block and "background: transparent" in hover_block

    win.set_favorites_mode(False)
    win.play_playlist(pid)
    pump(app, 0.05)
    assert "不在当前音乐目录" in win.status_label.text()


def test_removing_one_music_dir_hides_only_its_playlist_tracks(app, window):
    """移除一个音乐目录、保留另一个：歌单只显示仍在曲库里的歌，不会被 out-of-scope 文件顶回来（T156）。"""
    win, music, _cfg_path = window
    other = music.parent / "other"
    make_wav(str(other / "d.wav"))
    entries = win.cfg.entries("music")
    win.cfg.set("music_dirs", list(entries) + [{"path": str(other), "enabled": True}])
    win.reload_library()
    assert wait_until(app, lambda: win._scan_thread is None and len(win._all_tracks) == 4)

    a, b, c = paths_of(music)
    d = str(other / "d.wav")
    item, _ = win.create_playlist("混合", [a, d, b])
    pid = item["id"]
    pump(app, 0.1)
    assert [t.path for t in win.playlist.tracks] == [a, d, b]

    # 把第一个音乐目录移出清单，只留下 other
    win.cfg.set("music_dirs", [{"path": str(other), "enabled": True}])
    win.reload_library()
    assert wait_until(app, lambda: win._scan_thread is None and len(win._all_tracks) == 1)
    pump(app, 0.1)

    assert os.path.isfile(a), "被移出清单的目录里的文件仍在硬盘上"
    assert win.user_playlists.tracks(pid) == [a, d, b], "歌单记录保留"
    assert [t.path for t in win.playlist.tracks] == [d], "只剩仍在当前音乐目录里的那首"
    menu = win.playlist_panel._playlist_menu
    action = next(act for act in menu.actions() if act.text().startswith("混合（"))
    assert action.text() == "混合（1 首）" and action.isEnabled() is True

    win.play_index(0)
    assert wait_until(app, lambda: win.engine.path == d)
    assert win.engine.path == d

    # 再把原目录加回清单：记录没删，歌单顺序原样回来
    win.cfg.set("music_dirs", [
        {"path": str(music), "enabled": True},
        {"path": str(other), "enabled": True},
    ])
    win.reload_library()
    assert wait_until(app, lambda: win._scan_thread is None and len(win._all_tracks) == 4)
    assert [t.path for t in win.playlist.tracks] == [a, d, b]


# ---------------------------------------------------------------- 加入歌单 / 右键
def test_add_tracks_dedupes_and_updates_active_view(app, window):
    """多选加入歌单：已在里面的自动跳过，回执说清跳过几首；当前正看着它时列表当场变。"""
    win, music, _cfg_path = window
    a, b, _c = paths_of(music)
    item, _ = win.create_playlist("歌单", [])
    pid = item["id"]
    pump(app, 0.1)

    added, skipped = win.add_tracks_to_playlist(pid, [a, b, a.upper()])
    pump(app, 0.1)
    assert (added, skipped) == (2, 1)
    assert win.user_playlists.tracks(pid) == [a, b]
    assert [t.path for t in win.playlist.tracks] == [a, b]
    assert "已加入歌单" in win.status_label.text() and "跳过" in win.status_label.text()

    added, skipped = win.add_tracks_to_playlist(pid, [b])
    pump(app, 0.1)
    assert (added, skipped) == (0, 1)
    assert "都已经在歌单" in win.status_label.text()


def test_playlist_dropdown_menu_reflects_playlists_and_active(app, window):
    """「播放歌单 ▾」菜单：歌单名带首数、空歌单置灰、当前那张打勾，末尾有新建 / 维护。"""
    win, music, _cfg_path = window
    a, _b, _c = paths_of(music)
    one, _ = win.create_playlist("有歌", [a])
    win.create_playlist("空的", [])
    win.play_playlist(one["id"])
    pump(app, 0.1)

    menu = win.playlist_panel._playlist_menu
    actions = [act for act in menu.actions() if not act.isSeparator()]
    labels = [act.text() for act in actions]
    assert labels[0] == "我的收藏", "收藏是隐含歌单，永远排在最上面"
    assert "有歌（1 首）" in labels
    assert "空的（空）" in labels
    by_label = {act.text(): act for act in actions}
    assert by_label["有歌（1 首）"].isChecked() is True
    assert by_label["有歌（1 首）"].isEnabled() is True
    assert by_label["空的（空）"].isEnabled() is False, "空歌单没得播，灰着"
    assert "新建歌单…" in labels and "维护歌单…" in labels


def test_dropdown_action_switches_to_that_playlist(app, window):
    """从下拉菜单点一张歌单（走 playlistChosen 信号）→ 主窗口切过去并写进配置。"""
    win, music, _cfg_path = window
    a, b, _c = paths_of(music)
    one, _ = win.create_playlist("一", [a])
    two, _ = win.create_playlist("二", [b])
    win.play_playlist(one["id"])
    menu = win.playlist_panel._playlist_menu
    target = next(act for act in menu.actions() if act.text().startswith("二（"))
    target.trigger()
    pump(app, 0.1)
    assert win.cfg.get("active_playlist_id") == two["id"]
    assert [t.path for t in win.playlist.tracks] == [b]
    assert win.playlist_panel._title.text() == "播放列表（二）"


def test_track_context_menu_adds_selected_tracks(app, window):
    """右键曲目行的菜单：「加入已有歌单 ▸」里点一张就把这几首加进去。"""
    win, music, _cfg_path = window
    a, b, _c = paths_of(music)
    target, _ = win.create_playlist("目标", [])
    menu = win.track_context_menu([a, b])
    assert menu.actions()[0].text() == "加入已有歌单"
    submenu = menu.actions()[0].menu()
    assert submenu is not None
    labels = [act.text() for act in submenu.actions() if act.text()]
    assert labels[0] == "收藏", "「加入已有歌单」子菜单最上面必须是「收藏」"
    entry = next(act for act in submenu.actions() if act.text() == "目标")
    entry.trigger()
    pump(app, 0.1)
    assert win.user_playlists.tracks(target["id"]) == [a, b]
    labels = [act.text() for act in menu.actions() if act.text()]
    assert "创建新歌单…" in labels and "维护歌单…" in labels


def test_track_context_menu_without_playlists_shows_disabled_placeholder(app, window):
    """一张歌单都还没有时：子菜单里写「还没有歌单」并置灰，不给一个点了没反应的假条目。"""
    win, music, _cfg_path = window
    menu = win.track_context_menu([str(music / "a.wav")])
    submenu = menu.actions()[0].menu()
    labels = [act.text() for act in submenu.actions() if act.text()]
    assert labels == ["收藏", "还没有歌单"]
    placeholder = next(act for act in submenu.actions() if act.text() == "还没有歌单")
    assert placeholder.isEnabled() is False


# ---------------------------------------------------------------- 维护窗口 / 取名框
def test_name_dialog_validates_live_and_returns_clean_name():
    """取名框：实时校验（空 / 重名都在标签里说清），合法时给出去掉首尾空白的名字。"""
    dialog = PlaylistNameDialog(
        title="新建歌单",
        validate=lambda value: up.validate_name(value, ["已存在"]),
    )
    try:
        assert dialog.validate_now("") == up.ERR_EMPTY
        assert dialog.error_label.text() and not dialog.error_label.isHidden()
        assert dialog.validate_now("已存在") == up.ERR_DUPLICATE
        assert "同名" in dialog.error_label.text()
        assert dialog.validate_now("  新歌单  ") == up.NAME_OK
        assert dialog.name() == "新歌单"
        assert dialog.error_label.isHidden()

        # 超过上限不用等点「确定」：输入时就显示「最多 20 个字符」，删回范围内立刻收起。
        dialog.edit.setText("x" * (up.NAME_MAX + 1))
        assert not dialog.error_label.isHidden()
        assert f"最多 {up.NAME_MAX} 个字符" in dialog.error_label.text()
        dialog.edit.setText("x" * up.NAME_MAX)
        assert dialog.error_label.isHidden()
    finally:
        dialog.deleteLater()


def test_manager_dialog_edits_copy_and_main_window_applies_on_save(app, window):
    """维护窗口改的是内存副本；主窗口 apply 之后才写文件，并按新顺序重建当前歌单视图。"""
    win, music, _cfg_path = window
    a, b, _c = paths_of(music)
    item, _ = win.create_playlist("原", [a, b])
    pid = item["id"]
    pump(app, 0.1)

    dialog = PlaylistManagerDialog(win.user_playlists.playlists(), win)
    try:
        assert dialog.create_playlist("临时") == up.NAME_OK
        assert dialog.rename_current("改名了") == up.NAME_OK
        assert dialog.delete_current(confirm=False) is True
        # 删除后回到「原」，把第 1 首移到最后
        assert dialog.current_id() == pid
        assert dialog.move_current_track(1) is True
        assert dialog.playlists()[0]["tracks"] == [b, a]
    finally:
        dialog.deleteLater()
    assert win.user_playlists.tracks(pid) == [a, b], "没点保存之前主窗口的记录不该变"

    win.apply_playlists(dialog.playlists())
    pump(app, 0.1)
    assert win.user_playlists.tracks(pid) == [b, a]
    assert [t.path for t in win.playlist.tracks] == [b, a]
    with open(win.user_playlists.path, "r", encoding="utf-8") as fh:
        assert json.load(fh)["playlists"][0]["tracks"] == [b, a]


def test_deleting_active_playlist_in_manager_falls_back_to_all(app, window):
    """维护窗口删掉正在看的歌单：退出歌单视图、回到完整列表，标题不能停在旧名字上。"""
    win, music, _cfg_path = window
    a = str(music / "a.wav")
    win.create_playlist("要删的", [a])
    dialog = PlaylistManagerDialog(win.user_playlists.playlists(), win)
    try:
        assert dialog.delete_current(confirm=False) is True
        remaining = dialog.playlists()
    finally:
        dialog.deleteLater()
    assert remaining == []
    win.apply_playlists(remaining)
    pump(app, 0.1)
    assert win.cfg.get("active_playlist_id") == ""
    assert win.playlist_panel.playlist_view_name() == ""
    assert win.playlist_panel._title.text() == "播放列表（全部）"
    assert len(win.playlist.tracks) == 3


def _manager_with_tracks(count: int):
    tracks = [f"D:\\Music\\{i:02d}.mp3" for i in range(1, count + 1)]
    dialog = PlaylistManagerDialog(
        [{"id": "pl_test", "name": "测试", "tracks": tracks}]
    )
    return dialog, tracks


def test_manager_tracks_are_multiselectable_and_edge_moves_keep_order(app):
    """维护窗口右侧列表支持 Ctrl / Shift 多选；多选置顶 / 置底按原选择次序整体摆放。"""
    dialog, tracks = _manager_with_tracks(10)
    try:
        assert dialog._tracks.selectionMode() == QAbstractItemView.ExtendedSelection
        dialog._select_rows([3, 6, 8])  # 原来的第 4、7、9 首
        dialog.btn_top.click()
        assert dialog.playlists()[0]["tracks"] == [
            tracks[3], tracks[6], tracks[8],
            tracks[0], tracks[1], tracks[2], tracks[4], tracks[5], tracks[7], tracks[9],
        ]
        assert dialog._selected_rows() == [0, 1, 2]
        dialog.btn_bottom.click()
        assert dialog.playlists()[0]["tracks"] == [
            tracks[0], tracks[1], tracks[2], tracks[4], tracks[5], tracks[7], tracks[9],
            tracks[3], tracks[6], tracks[8],
        ]
        assert dialog._selected_rows() == [7, 8, 9]
    finally:
        dialog.deleteLater()


def test_manager_multiselect_up_and_down_moves_each_item_by_one(app):
    """多选上移 / 下移：每个选中项各挪一格、相对次序不变，选择跟着走。"""
    dialog, tracks = _manager_with_tracks(6)
    try:
        dialog._select_rows([1, 3, 4])  # 第 2、4、5 首
        dialog.btn_up.click()
        assert dialog.playlists()[0]["tracks"] == [
            tracks[1], tracks[0], tracks[3], tracks[4], tracks[2], tracks[5],
        ]
        assert dialog._selected_rows() == [0, 2, 3]
        dialog.btn_down.click()
        assert dialog.playlists()[0]["tracks"] == tracks
        assert dialog._selected_rows() == [1, 3, 4]
    finally:
        dialog.deleteLater()


def test_manager_multiselect_remove_deletes_all_selected_and_updates_count(app):
    """多选「从歌单移除」一次删掉所有选中项，硬盘文件不动、左侧首数同步。"""
    dialog, tracks = _manager_with_tracks(5)
    try:
        dialog._select_rows([1, 3])
        dialog.btn_remove.click()
        assert dialog.playlists()[0]["tracks"] == [tracks[0], tracks[2], tracks[4]]
        assert dialog._selected_rows() == [1]
        assert dialog._playlists.item(0).text() == "测试（3 首）"
    finally:
        dialog.deleteLater()


# ---------------------------------------------------------------- 与删除 / 移动联动
def test_deleting_a_track_removes_it_from_playlists(app, window):
    """删除按钮删掉的歌：歌单里的那条记录跟着撤掉（否则歌单里挂着放不了的歌）。"""
    win, music, _cfg_path = window
    a, b, _c = paths_of(music)
    item, _ = win.create_playlist("歌单", [a, b])
    pump(app, 0.1)
    idx = win.playlist.index_of(a)
    win.delete_track(idx)
    pump(app, 0.2)
    assert win.user_playlists.tracks(item["id"]) == [b]
    assert [t.path for t in win.playlist.tracks] == [b]
    assert not os.path.exists(a)


def test_moving_a_track_updates_playlist_paths(app, window):
    """「移动文件」移到监控目录内的子目录：歌单里的旧路径跟着换成新路径。"""
    win, music, _cfg_path = window
    a, b, _c = paths_of(music)
    item, _ = win.create_playlist("歌单", [a, b])
    pump(app, 0.1)
    dest = music / "sub"
    dest.mkdir()
    win.cfg.set("move_enabled", True)
    win.cfg.set("move_dir", str(dest))
    win._sync_move_button()

    win.move_track(win.playlist.index_of(a))
    pump(app, 0.3)
    new_path = str(dest / "a.wav")
    assert os.path.isfile(new_path)
    assert win.user_playlists.tracks(item["id"]) == [new_path, b]
    assert [t.path for t in win.playlist.tracks] == [new_path, b]
    assert win.playlist_panel.playlist_view_name() == "歌单"


def test_save_failure_is_reported_and_keeps_in_memory_change(app, window):
    """歌单写盘失败：界面当场说一句并钉住，内存里的改动仍然有效（同收藏 / 配置的规矩）。"""
    win, music, _cfg_path = window
    a = str(music / "a.wav")
    item, _ = win.create_playlist("歌单", [a])
    pid = item["id"]
    blocked = music / "blocked-dir"
    blocked.mkdir()
    win.user_playlists.path = str(blocked)
    added, skipped = win.add_tracks_to_playlist(pid, [str(music / "b.wav")])
    pump(app, 0.1)
    assert (added, skipped) == (1, 0)
    assert "没有保存成功" in win.status_label.text()
    assert not win.notice_bar.isHidden()
    assert len(win.user_playlists.tracks(pid)) == 2



