"""统一导出 / 歌单维护合并收藏 / 主列表排序 / 右键批量移动。"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np
import pytest
import soundfile as sf
from PySide6.QtWidgets import QAbstractItemView, QApplication, QDialog, QLabel, QMessageBox

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix.config import Config  # noqa: E402
from symmix.playlist import (  # noqa: E402
    SORT_LABELS,
    SORT_ORDER,
    Track,
    normalize_sort,
    parse_sort_choice,
    sort_choice_key,
    sort_choices,
    sort_label,
    sort_tracks,
)
from symmix.ui import i18n  # noqa: E402
from symmix.ui import main_window as main_window_module  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.playlist_manager_dialog import FAVORITES_ID, PlaylistManagerDialog  # noqa: E402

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


# ---------------------------------------------------------------- 统一导出
def test_unified_export_choices_and_user_playlist_writes_order(app, window, tmp_path):
    win, music, _ = window
    a, b, c = paths_of(music)
    win.toggle_track_favorite(win.playlist.index_of(a))
    item, _ = win.create_playlist("通勤", [c, b])
    choices = win.export_choices()
    assert choices[0][0] == win.EXPORT_FAVORITES and "1" in choices[0][1]
    assert any(cid == item["id"] and "2" in label for cid, label in choices[1:])

    target = str(tmp_path / "out")
    written = win.export_playlist(item["id"], target)
    assert written.endswith(".m3u")
    raw = open(written, "rb").read()
    assert raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    assert text.index(c) < text.index(b), "导出顺序必须按歌单顺序"
    assert a not in text
    assert "通勤" in win.status_label.text()


def test_unified_export_empty_playlist_writes_nothing(app, window, tmp_path):
    win, _music, _ = window
    item, _ = win.create_playlist("空的", [])
    target = str(tmp_path / "empty.m3u")
    assert win.export_playlist(item["id"], target) == ""
    assert not os.path.exists(target)
    assert "没有可导出的歌曲" in win.status_label.text()


def test_export_paths_is_wysiwyg_and_does_not_touch_saved_playlist(app, window, tmp_path):
    win, music, _ = window
    a, b, c = paths_of(music)
    item, _ = win.create_playlist("原顺序", [a, b])
    target = str(tmp_path / "edited.m3u8")
    written = win.export_paths_m3u([c, a], "临时编辑", target)
    assert written.endswith(".m3u8")
    raw = open(written, "rb").read()
    assert not raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8")
    assert text.index(c) < text.index(a) and b not in text
    assert win.user_playlists.tracks(item["id"]) == [a, b]


# ---------------------------------------------------------------- 歌单维护合并收藏
def test_manager_shows_favorites_first_and_saves_only_via_main(app, window):
    win, music, _ = window
    a, b, c = paths_of(music)
    win.toggle_track_favorite(win.playlist.index_of(a))
    win.favorites.toggle_image(str(music / "img.png"))
    win._save_favorites()
    item, _ = win.create_playlist("列表", [b, c])
    exported = []
    dialog = PlaylistManagerDialog(
        win.user_playlists.playlists(), win,
        favorites=win.favorites.track_paths(),
        export_callback=lambda paths, name: exported.append((list(paths), name)),
    )
    try:
        assert dialog.current_id() == FAVORITES_ID
        assert dialog._playlists.item(0).text().startswith("我的收藏")
        assert dialog.btn_rename.isEnabled() is False
        assert dialog.btn_delete.isEnabled() is False
        assert dialog.visible_tracks() == [a]

        dialog._tracks.setCurrentRow(0)
        menu = dialog.track_context_menu([0])
        labels = [act.text() for act in menu.actions() if act.text()]
        assert "取消收藏" in labels
        dialog.remove_selected_from_favorites()
        assert dialog.favorites() == []
        assert dialog.favorites_changed() is True

        # 右键把「列表」里的两首加入收藏（只改窗口副本）
        dialog._playlists.setCurrentRow(1)
        dialog._select_rows([0, 1])
        menu = dialog.track_context_menu([0, 1])
        labels = [act.text() for act in menu.actions() if act.text()]
        assert "添加到收藏" in labels
        next(act for act in menu.actions() if act.text() == "添加到收藏").trigger()
        assert dialog.favorites() == [b, c]

        # 导出当前右侧改过的顺序（WYSIWYG）
        dialog._on_export()
        assert exported and exported[0][0] == [b, c]
    finally:
        dialog.deleteLater()

    assert win.favorites.is_track(a), "没点保存之前主窗口 / 磁盘里的收藏不该变"
    assert win.user_playlists.tracks(item["id"]) == [b, c]

    win.apply_favorite_tracks([c, b])
    pump(app, 0.1)
    assert win.favorites.track_paths() == [c, b]
    saved = json.loads(open(win.favorites.path, encoding="utf-8").read())
    assert saved["tracks"] == [c, b]
    assert saved["images"] == [str(music / "img.png")], "歌曲收藏替换不能动图片收藏"


def test_manager_bulk_remove_favorites_and_apply_updates_view(app, window):
    win, music, _ = window
    a, b, _c = paths_of(music)
    win.toggle_track_favorite(win.playlist.index_of(a))
    win.toggle_track_favorite(win.playlist.index_of(b))
    win.set_favorites_mode(True)
    pump(app, 0.1)
    assert [t.path for t in win.playlist.tracks] == [a, b]

    dialog = PlaylistManagerDialog(
        win.user_playlists.playlists(), win,
        favorites=win.favorites.track_paths(),
    )
    try:
        dialog._select_rows([0, 1])
        dialog.btn_remove.click()
        assert dialog.favorites() == []
        assert dialog._playlists.item(0).text() == "我的收藏（0 首）"
    finally:
        dialog.deleteLater()
    win.apply_favorite_tracks(dialog.favorites())
    pump(app, 0.1)
    assert win.favorites.track_paths() == []
    assert win.playlist.tracks == []


# ---------------------------------------------------------------- 主列表排序
def test_sort_tracks_modes_and_manual_playlist_order_is_preserved(app, window):
    win, music, _ = window
    a, b, c = paths_of(music)
    win.set_playlist_sort("title")
    assert win.cfg.get("playlist_sort") == "title"
    win._all_tracks[0].title = "Zulu"
    win._all_tracks[1].title = "Alpha"
    win._all_tracks[2].title = "Mike"
    win._rebuild_music_view()
    assert [t.title for t in win.playlist.tracks] == ["Alpha", "Mike", "Zulu"]

    win.create_playlist("手工", [c, a, b])
    pump(app, 0.1)
    assert win.playlist_panel.sort_combo.isEnabled() is False
    assert [t.path for t in win.playlist.tracks] == [c, a, b]
    win.set_playlist_sort("default")
    assert [t.path for t in win.playlist.tracks] == [c, a, b], "排序不能改歌单手动顺序"

    win.set_favorites_mode(False)
    win.cfg.set("active_playlist_id", "")
    win._active_playlist_id = ""
    win._rebuild_music_view()
    assert [t.path for t in win.playlist.tracks] == [a, b, c]
    assert win.playlist_panel.sort_combo.isEnabled() is True


def test_sort_direction_persists_and_combo_shows_arrows(app, window):
    """下拉框每个选项都带 ↑ / ↓；选倒序写配置并重排，切回正序走的是真实信号路径。"""
    win, music, _ = window
    win._all_tracks[0].title = "Zulu"
    win._all_tracks[1].title = "Alpha"
    win._all_tracks[2].title = "Mike"
    win._rebuild_music_view()
    panel = win.playlist_panel
    texts = [panel.sort_combo.itemText(i) for i in range(panel.sort_combo.count())]
    assert len(texts) == len(SORT_ORDER) * 2
    assert all(text.endswith(("↑", "↓")) for text in texts), texts

    win.set_playlist_sort("title", True)
    assert win.cfg.get("playlist_sort") == "title"
    assert win.cfg.get("playlist_sort_desc") is True
    assert [t.title for t in win.playlist.tracks] == ["Zulu", "Mike", "Alpha"]
    assert panel.sort_mode() == "title" and panel.sort_desc() is True
    assert panel.sort_combo.currentText().endswith("↓")

    index = panel.sort_combo.findData(sort_choice_key("title", False))
    assert index >= 0
    panel.sort_combo.setCurrentIndex(index)
    pump(app, 0.05)
    assert win.cfg.get("playlist_sort_desc") is False
    assert [t.title for t in win.playlist.tracks] == ["Alpha", "Mike", "Zulu"]
    assert panel.sort_combo.currentText().endswith("↑")


def test_sort_tracks_pure_modes_and_genre_replaces_directory():
    tracks = [
        Track(path="D:/b/two.mp3", title="Beta", artist="B", duration=200, album="Y",
              genre="Rock", year="1999"),
        Track(path="D:/a/one.mp3", title="Alpha", artist="A", duration=100, album="X",
              genre="Blues", year="2001"),
        Track(path="D:/c/three.mp3", title="Gamma", artist="", duration=0, album="", year="",
              genre=""),
    ]
    assert [t.title for t in sort_tracks(tracks, "title")] == ["Alpha", "Beta", "Gamma"]
    assert [t.title for t in sort_tracks(tracks, "artist")] == ["Alpha", "Beta", "Gamma"]
    assert [t.title for t in sort_tracks(tracks, "duration")] == ["Alpha", "Beta", "Gamma"]
    assert [t.title for t in sort_tracks(tracks, "album")] == ["Alpha", "Beta", "Gamma"]
    assert [t.title for t in sort_tracks(tracks, "genre")] == ["Alpha", "Beta", "Gamma"]
    assert [t.title for t in sort_tracks(tracks, "year")] == ["Beta", "Alpha", "Gamma"]
    # 「按目录」已去掉（默认顺序就是目录 + 文件名），「按流派」进下拉框。
    assert "directory" not in SORT_ORDER and "genre" in SORT_ORDER
    assert "按目录" not in SORT_LABELS.values() and SORT_LABELS["genre"] == "按流派"
    assert normalize_sort("directory") == "default"


def test_sort_tracks_descending_keeps_missing_last_and_every_option_has_arrow():
    """倒序只反转有值的条目（空值仍排在最后）；每个排序选项都带 ↑ / ↓ 两项。"""
    tracks = [
        Track(path="D:/b/two.mp3", title="Beta", artist="B", duration=200, album="Y",
              genre="Rock", year="1999"),
        Track(path="D:/a/one.mp3", title="Alpha", artist="A", duration=100, album="X",
              genre="Blues", year="2001"),
        Track(path="D:/c/three.mp3", title="Gamma", artist="", duration=0, album="", year="",
              genre=""),
    ]
    titles = lambda items: [t.title for t in items]
    assert titles(sort_tracks(tracks, "default", descending=True)) == ["Gamma", "Beta", "Alpha"]
    assert titles(sort_tracks(tracks, "title", descending=True)) == ["Gamma", "Beta", "Alpha"]
    assert titles(sort_tracks(tracks, "artist", descending=True)) == ["Beta", "Alpha", "Gamma"]
    assert titles(sort_tracks(tracks, "duration", descending=True)) == ["Beta", "Alpha", "Gamma"]
    assert titles(sort_tracks(tracks, "album", descending=True)) == ["Beta", "Alpha", "Gamma"]
    assert titles(sort_tracks(tracks, "genre", descending=True)) == ["Beta", "Alpha", "Gamma"]
    assert titles(sort_tracks(tracks, "year", descending=True)) == ["Alpha", "Beta", "Gamma"]

    choices = sort_choices()
    assert len(choices) == len(SORT_ORDER) * 2
    for mode, desc in choices:
        label = sort_label(mode, desc)
        assert label.endswith("↓" if desc else "↑"), label
        assert parse_sort_choice(sort_choice_key(mode, desc)) == (mode, desc)


def test_config_v26_directory_sort_migrates_to_default(tmp_path):
    """旧配置里选着「按目录」的，v26 -> v27 迁回默认；「按流派」合法保留。"""
    path = tmp_path / "old.json"
    path.write_text('{"version": 26, "playlist_sort": "directory"}', encoding="utf-8")
    old = Config(str(path))
    assert old.get("playlist_sort") == "default"
    assert old.get("playlist_sort_desc") is False, "v28 -> v29 新键默认正序"
    assert int(old.get("version")) == 29
    path.write_text('{"version": 26, "playlist_sort": "genre"}', encoding="utf-8")
    assert Config(str(path)).get("playlist_sort") == "genre"
    path.write_text(
        '{"version": 29, "playlist_sort": "duration", "playlist_sort_desc": true}',
        encoding="utf-8",
    )
    newer = Config(str(path))
    assert newer.get("playlist_sort") == "duration"
    assert newer.get("playlist_sort_desc") is True


def test_manager_layout_has_two_panels_and_export_before_delete(app, window):
    """维护窗口：默认 1200×640，左栏 460 宽；「导出」归到左栏按钮行、排在「删除」前。"""
    win, _music, _ = window
    dialog = PlaylistManagerDialog(win.user_playlists.playlists(), win, favorites=[])
    try:
        dialog.show()
        pump(app, 0.05)
        assert dialog.width() >= 1200 and dialog.height() >= 640
        assert dialog.minimumWidth() >= 1200
        left = dialog.btn_export.parentWidget()
        assert left.objectName() == "panel", "左栏应是一块独立带边框面板"
        assert left.width() >= 460, "左栏要够宽，放下 20 个汉字的最长歌单名"
        assert left is dialog.btn_delete.parentWidget()
        assert dialog.btn_export.geometry().x() < dialog.btn_delete.geometry().x()
        assert dialog.btn_export.geometry().y() == dialog.btn_new.geometry().y()
        # 四颗左栏按钮不带省略号（和界面其它按钮一致），导出按钮的 tooltip 仍是动态说明。
        for btn in (dialog.btn_new, dialog.btn_rename, dialog.btn_export, dialog.btn_delete):
            assert not btn.text().endswith("…"), btn.text()
            assert btn.width() >= btn.sizeHint().width(), btn.text()
        # 排序四颗和「从歌单移除」必须在同一排（不能分成两行）。
        for btn in (dialog.btn_up, dialog.btn_down, dialog.btn_top, dialog.btn_bottom):
            assert btn.geometry().y() == dialog.btn_remove.geometry().y(), btn.text()
        hint_texts = [label.text() for label in dialog.findChildren(QLabel)]
        assert any("上方左右两个列表" in text and "右下角的「保存」" in text for text in hint_texts)
        assert any("才会生效" in text for text in hint_texts)
        assert dialog.btn_remove.width() >= dialog.btn_remove.sizeHint().width()
    finally:
        dialog.deleteLater()


def test_manager_english_buttons_and_longest_name_fit(app):
    """英文界面：按钮文字不被裁、最长 20 个汉字歌单名在左栏能完整显示。"""
    from symmix import user_playlists as up
    i18n.set_language(i18n.EN)
    try:
        long_name = "长" * up.NAME_MAX
        dialog = PlaylistManagerDialog(
            [{"id": "pl_long", "name": long_name, "tracks": []}],
            favorites=["D:/m/fav.mp3"],
        )
        try:
            dialog.show()
            pump(app, 0.05)
            assert dialog.width() >= 1200 and dialog.height() >= 640
            left = dialog.btn_export.parentWidget()
            assert left.width() >= 460
            for btn in (
                dialog.btn_new, dialog.btn_rename, dialog.btn_export, dialog.btn_delete,
                dialog.btn_up, dialog.btn_down, dialog.btn_top, dialog.btn_bottom,
                dialog.btn_remove, dialog.btn_cancel, dialog.btn_save,
            ):
                assert btn.text(), "英文词条不能是空串"
                assert btn.width() >= btn.sizeHint().width(), btn.text()
            for btn in (dialog.btn_new, dialog.btn_rename, dialog.btn_export, dialog.btn_delete):
                assert "..." not in btn.text() and "…" not in btn.text(), btn.text()
            # 英文下五颗曲目按钮仍在同一排，不裁字。
            for btn in (dialog.btn_up, dialog.btn_down, dialog.btn_top, dialog.btn_bottom):
                assert btn.geometry().y() == dialog.btn_remove.geometry().y(), btn.text()

            dialog.select_playlists(["pl_long"])
            pump(app, 0.05)
            item = dialog._playlists.item(1)
            assert long_name in item.text()
            text_width = dialog._playlists.fontMetrics().horizontalAdvance(item.text())
            assert text_width <= dialog._playlists.viewport().width() - 12, item.text()
        finally:
            dialog.deleteLater()
    finally:
        i18n.set_language(i18n.ZH)


# ---------------------------------------------------------------- 批量收藏 / 收藏置顶
def test_batch_add_to_favorites_keeps_existing_order_and_appends_new(app, window):
    """批量收藏：已在收藏里的留在原位，不在的按选中顺序追加到末尾（重复点击幂等）。"""
    win, music, _ = window
    a, b, c = paths_of(music)
    win.toggle_track_favorite(win.playlist.index_of(b))
    assert win.favorites.track_paths() == [b]

    added, skipped = win.add_tracks_to_favorites([a, b, c])
    pump(app, 0.05)
    assert (added, skipped) == (2, 1)
    assert win.favorites.track_paths() == [b, a, c], "旧收藏保持不动，新收藏依次追加"
    assert "已收藏 2 首" in win.status_label.text()
    assert "自动跳过" in win.status_label.text()
    saved = json.loads(open(win.favorites.path, encoding="utf-8").read())
    assert saved["tracks"] == [b, a, c]

    assert win.add_tracks_to_favorites([a, c]) == (0, 2)
    assert win.favorites.track_paths() == [b, a, c], "已经收藏过的不能重复、也不能挪位置"
    assert "都已经在收藏里" in win.status_label.text()


def test_context_menu_favorites_is_first_in_submenu_and_batch_action(app, window):
    """右键：「加入已有歌单」子菜单最上面是「收藏」；多选时主菜单还有批量收藏项。"""
    win, music, _ = window
    a, b, c = paths_of(music)
    menu = win.track_context_menu([a, b], [0, 1])
    assert menu.actions()[0].text() == "加入已有歌单"
    submenu = menu.actions()[0].menu()
    sub_labels = [act.text() for act in submenu.actions() if act.text()]
    assert sub_labels[0] == "收藏"
    assert "将所选 2 首加入收藏" in [act.text() for act in menu.actions() if act.text()]

    # 子菜单的「收藏」对单首 / 多首都生效
    next(act for act in submenu.actions() if act.text() == "收藏").trigger()
    pump(app, 0.05)
    assert win.favorites.track_paths() == [a, b]

    # 多选直接点主菜单的批量收藏：b 已收藏保持不变，c 追加到末尾
    menu2 = win.track_context_menu([b, c], [1, 2])
    batch = next(act for act in menu2.actions() if act.text() == "将所选 2 首加入收藏")
    batch.trigger()
    pump(app, 0.05)
    assert win.favorites.track_paths() == [a, b, c]
    assert "已收藏 1 首" in win.status_label.text()


def test_playlist_dropdown_lists_favorites_first(app, window):
    """「播放歌单 ▾」最上面是「我的收藏」，点一下切到收藏视图。"""
    win, music, _ = window
    a, b, _c = paths_of(music)
    win.toggle_track_favorite(win.playlist.index_of(a))
    win.create_playlist("普通", [b])
    win.set_favorites_mode(False)
    menu = win.playlist_panel._playlist_menu
    actions = [act for act in menu.actions() if not act.isSeparator()]
    assert actions[0].text() == "我的收藏"
    actions[0].trigger()
    pump(app, 0.05)
    assert win.playlist_panel._title.text() == "播放列表（收藏）"
    assert [t.path for t in win.playlist.tracks] == [a]


# ---------------------------------------------------------------- 右键批量移动
def test_batch_move_menu_only_when_move_enabled_and_target_valid(app, window):
    win, music, _ = window
    a, b, _c = paths_of(music)
    menu = win.track_context_menu([a, b], [0, 1])
    assert "移动所选 2 首…" not in [act.text() for act in menu.actions() if act.text()]

    dest = music / "sorted"
    dest.mkdir()
    win.cfg.set("move_enabled", True)
    win.cfg.set("move_dir", str(dest))
    win._sync_move_button()
    menu = win.track_context_menu([a, b], [0, 1])
    labels = [act.text() for act in menu.actions() if act.text()]
    assert "移动所选 2 首…" in labels


def test_batch_move_confirm_defaults_to_no(app, window, tmp_path, monkeypatch):
    win, music, _ = window
    a, b, _c = paths_of(music)
    dest = tmp_path / "outside"
    dest.mkdir()
    win.cfg.set("move_enabled", True)
    win.cfg.set("move_dir", str(dest))
    asked = []

    def fake_question(parent, title, text, buttons, default):
        asked.append((title, text, buttons, default))
        return QMessageBox.No

    monkeypatch.setattr(main_window_module, "headless", lambda: False)
    monkeypatch.setattr(main_window_module.QMessageBox, "question", fake_question)
    assert win.move_tracks([0, 1]) is False
    assert asked and asked[0][3] == QMessageBox.No
    assert os.path.isfile(a) and os.path.isfile(b)
    assert not os.path.exists(dest / "a.wav")


def test_batch_move_conflict_keeps_original_and_reports(app, window):
    win, music, _ = window
    a, b, _c = paths_of(music)
    win.toggle_track_favorite(win.playlist.index_of(a))
    dest = music / "sorted"
    dest.mkdir()
    make_wav(str(dest / "b.wav"))          # 目标里已有同名 b.wav
    win.cfg.set("move_enabled", True)
    win.cfg.set("move_dir", str(dest))
    win._sync_move_button()

    assert win.move_tracks([0, 1], confirm=False) is True
    assert os.path.isfile(dest / "a.wav") and not os.path.exists(a)
    assert os.path.isfile(b) and os.path.isfile(dest / "b.wav"), "冲突文件必须原地不动"
    assert win.playlist.index_of(str(dest / "a.wav")) is not None
    assert win.playlist.index_of(b) is not None, "冲突破败的那首还留在列表里"
    assert win.favorites.is_track(str(dest / "a.wav")), "移动成功的收藏路径也要跟着换"
    assert "没有移动" in win.status_label.text()
    assert not win.notice_bar.isHidden()
    assert "b.wav" in win.notice_bar.text


# ---------------------------------------------------------------- 左栏多选 / 多选删除 / 多选导出
def _multi_dialog(**kwargs):
    playlists = [
        {"id": "p1", "name": "人物Q", "tracks": ["D:/m/a.mp3"]},
        {"id": "p2", "name": "人物G", "tracks": ["D:/m/b.mp3", "D:/m/c.mp3"]},
        {"id": "p3", "name": "粤语", "tracks": []},
    ]
    return PlaylistManagerDialog(playlists, favorites=["D:/m/fav.mp3"], **kwargs)


def test_playlist_manager_left_list_is_multiselect_and_buttons_follow_selection(app):
    """左栏支持 Ctrl / Shift 多选：收藏可选中但不给重命名；含歌单时删除可亮，空歌单不给导出。"""
    dialog = _multi_dialog()
    try:
        assert dialog._playlists.selectionMode() == QAbstractItemView.ExtendedSelection
        dialog.select_playlists([FAVORITES_ID, "p1"])
        assert dialog.selected_ids() == [FAVORITES_ID, "p1"]
        assert dialog.btn_delete.isEnabled() is True, "收藏 + 至少一张歌单时删除必须可点"
        assert dialog.btn_rename.isEnabled() is False, "多选时不能重命名"
        assert dialog.btn_export.isEnabled() is True

        dialog.select_playlists([FAVORITES_ID])
        assert dialog.selected_ids() == [FAVORITES_ID]
        assert dialog.btn_delete.isEnabled() is False, "只选收藏时不能删除"
        assert dialog.btn_rename.isEnabled() is False
        assert dialog.btn_export.isEnabled() is True, "收藏本身可以导出"

        dialog.select_playlists(["p1"])
        assert dialog.btn_rename.isEnabled() is True
        assert dialog.btn_delete.isEnabled() is True

        dialog.select_playlists(["p3"])
        assert dialog.btn_export.isEnabled() is False, "空歌单没有可导出的歌曲"
    finally:
        dialog.deleteLater()


def test_playlist_manager_multi_delete_skips_favorites(app):
    """多选删除同时含收藏和歌单：只删自建歌单，收藏记录与条目原样保留。"""
    dialog = _multi_dialog()
    try:
        dialog.select_playlists([FAVORITES_ID, "p1", "p2"])
        assert dialog.delete_selected(confirm=False) is True
        assert dialog.favorites() == ["D:/m/fav.mp3"], "收藏本身不能被删除"
        assert [item["id"] for item in dialog.playlists()] == ["p3"]
        assert dialog._playlists.item(0).text().startswith("我的收藏")

        dialog.select_playlists([FAVORITES_ID])
        assert dialog.delete_selected(confirm=False) is False
        assert [item["id"] for item in dialog.playlists()] == ["p3"]
    finally:
        dialog.deleteLater()


def test_playlist_manager_context_menu_exports_and_deletes_without_favorites(app):
    """左栏右键菜单：单选（含只选收藏）没有菜单；删除至少两张自建歌单，收藏不计入。"""
    exported = []
    dialog = _multi_dialog(
        export_many_callback=lambda items: exported.append(list(items)),
    )
    try:
        # 单选任何一项（自建歌单或收藏）：右键菜单为空（导出 / 删除走底部按钮）。
        for chosen in (["p1"], [FAVORITES_ID]):
            dialog.select_playlists(chosen)
            labels = [act.text() for act in dialog.playlist_context_menu().actions() if act.text()]
            assert labels == [], f"单选 {chosen} 时右键不应有菜单"

        # 收藏 + 一张歌单：可导出，但可删对象只有一张 -> 不出现删除。
        dialog.select_playlists([FAVORITES_ID, "p1"])
        menu = dialog.playlist_context_menu()
        labels = [act.text() for act in menu.actions() if act.text()]
        assert labels == ["导出所选…"]
        next(act for act in menu.actions() if act.text() == "导出所选…").trigger()
        assert len(exported) == 1
        assert [item[1] for item in exported[0]] == ["Symmix 收藏", "人物Q"]
        assert exported[0][0][0] == ["D:/m/fav.mp3"]
        assert exported[0][1][0] == ["D:/m/a.mp3"]

        # 两张自建歌单：导出 + 删除，文案只数歌单。
        dialog.select_playlists(["p1", "p2"])
        labels = [act.text() for act in dialog.playlist_context_menu().actions() if act.text()]
        assert labels == ["导出所选…", "删除所选 2 张歌单…"]

        # 收藏 + 两张歌单：删除项只数两张自建歌单。
        dialog.select_playlists([FAVORITES_ID, "p1", "p2"])
        labels = [act.text() for act in dialog.playlist_context_menu().actions() if act.text()]
        assert labels == ["导出所选…", "删除所选 2 张歌单…"]
    finally:
        dialog.deleteLater()



def test_manager_single_export_file_dialog_is_parented_to_manager(app, window, tmp_path, monkeypatch):
    """从维护窗口点「导出」时，另存框必须挂在维护窗口下（挂主窗口会被模态窗口挡住）。"""
    win, music, _ = window
    a, b, _c = paths_of(music)
    win.toggle_track_favorite(win.playlist.index_of(a))
    win.toggle_track_favorite(win.playlist.index_of(b))
    seen = {}
    target = tmp_path / "Symmix 收藏.m3u"

    def fake_exec(self):
        seen["dialog"] = self
        self.btn_export.click()
        return QDialog.Rejected

    def fake_save(parent, _title, _default, filters, _selected):
        seen["parent"] = parent
        return str(target), filters.split(";;")[0]

    monkeypatch.setattr(main_window_module, "headless", lambda: False)
    monkeypatch.setattr(PlaylistManagerDialog, "exec", fake_exec)
    monkeypatch.setattr(main_window_module.QFileDialog, "getSaveFileName", fake_save)
    win.manage_playlists()
    assert seen["parent"] is seen["dialog"], "另存框的父窗口必须是正在显示的维护窗口"
    assert target.is_file(), "收藏歌单导出必须真的写出文件"
    raw = target.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    assert a in text and b in text


def test_playlist_manager_multi_export_writes_one_m3u_per_playlist(app, window, tmp_path, monkeypatch):
    """多选导出：只选一次目录，收藏与歌单各写一个 .m3u，空歌单跳过，当前显示的那张走 WYSIWYG 顺序。"""
    win, music, _ = window
    a, b, c = paths_of(music)
    win.toggle_track_favorite(win.playlist.index_of(a))
    item, _ = win.create_playlist("通勤", [b, c])
    empty_item, _ = win.create_playlist("空的", [])
    dialog = PlaylistManagerDialog(
        win.user_playlists.playlists(), win,
        favorites=win.favorites.track_paths(),
        export_many_callback=win.export_paths_m3u_many,
    )
    out = tmp_path / "导出目录"
    out.mkdir()
    asked = []

    def fake_get_dir(parent, title):
        asked.append(title)
        return str(out)

    monkeypatch.setattr(main_window_module, "headless", lambda: False)
    monkeypatch.setattr(main_window_module.QFileDialog, "getExistingDirectory", fake_get_dir)
    try:
        dialog.select_playlists([FAVORITES_ID, item["id"], empty_item["id"]])
        dialog._on_export()
        assert asked == ["选择导出目录"], "多选导出只弹一次目录选择框"
        names = sorted(os.path.basename(p) for p in os.listdir(out))
        assert names == sorted(["Symmix 通勤.m3u", "Symmix 收藏.m3u"]), names
        fav_text = open(out / "Symmix 收藏.m3u", encoding="utf-8-sig").read()
        assert a in fav_text
        commute_text = open(out / "Symmix 通勤.m3u", encoding="utf-8-sig").read()
        assert commute_text.index(b) < commute_text.index(c)
        status = win.status_label.text()
        assert "已导出 2 张歌单" in status and "共 3 首" in status
        assert "跳过 1 张空歌单" in status
        assert win.user_playlists.tracks(item["id"]) == [b, c], "导出不改已保存的歌单"
    finally:
        dialog.deleteLater()


def test_export_paths_m3u_many_avoids_duplicate_file_stems(app, window, tmp_path):
    """批内两张歌单撞到同一个文件名主干时，第二张自动加 (2)，绝不互相覆盖。"""
    win, music, _ = window
    a, b, _c = paths_of(music)
    out = tmp_path / "collide"
    out.mkdir()
    written = win.export_paths_m3u_many(
        [
            ([a], "甲", "Symmix 同名"),
            ([b], "乙", "Symmix 同名"),
            ([], "空", "Symmix 空"),
        ],
        target_dir=str(out),
    )
    assert [os.path.basename(p) for p in written] == ["Symmix 同名.m3u", "Symmix 同名 (2).m3u"]
    assert "（跳过 1 张空歌单）" in win.status_label.text()

