"""收藏（♥，T86）：收藏清单本身 + 两处「只看收藏」视图 + M3U8 导出。

在防什么：

* **收藏是用户数据，坏了 / 写不下去都不能把程序带崩**：`favorites.json` 被手改坏、
  磁盘满、目录只读时，`Favorites.save()` 只能回 False + `last_error`，
  界面负责说一句（不变量 32 的同一条规矩）；
* **绝不自动清理**：文件只是"暂时不在"（拔盘 / NAS 没开机）时收藏一条都不许掉 ——
  只有用户自己点 ♥、或者我们用**自己的**按钮真的删 / 移了那个文件才动记录；
* **切视图不重扫磁盘**：全集在内存里存一份，点一下「只看收藏」只是换一套曲目喂给
  `Playlist`（15000 首重扫一次要十几秒，点一下 ♥ 等十几秒是没法用的）；
* **导出的是播放清单，编码由后缀决定**（T89）：`.m3u` = UTF-8 带 BOM（Windows
  「媒体播放器」没有 BOM 时会按系统 ANSI 猜编码，中文歌名全乱码），`.m3u8` = UTF-8 无 BOM
  （VLC / foobar2000 / iTunes / 手机的通行写法）。两种都在「另存为」里选，默认 `.m3u`。
"""
import json
import os
import sys
import time

import numpy as np
import pytest
import soundfile as sf
from PySide6.QtCore import QPoint, QRectF
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QApplication

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix import favorites as fav  # noqa: E402
from symmix import theme  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui import main_window as main_window_module  # noqa: E402
from symmix.ui.slideshow import SlideshowWidget  # noqa: E402
from symmix.ui.playlist_panel import (  # noqa: E402
    ROLE_FAV,
    ROLE_INDEX,
    action_button_rects,
    action_button_widths,
)

# 删图会真的动文件：测试里不走回收站（见 symmix/recycle.py 的 SYMMIX_TRASH）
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


def make_png(path: str, color: str = "#3366cc") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(120, 80)
    pm.fill(QColor(color))
    pm.save(path)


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
    """一个真窗口：两首歌 + 两张图，收藏文件放在配置旁边（和真实运行一致）。"""
    music = tmp_path / "music"
    images = tmp_path / "img"
    make_wav(str(music / "a.wav"))
    make_wav(str(music / "b.wav"))
    make_png(str(images / "p1.png"))
    make_png(str(images / "p2.png"), "#cc3366")

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    pump(app, 0.3)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    yield win, music, images
    win.close()
    pump(app, 0.1)


# ---------------------------------------------------------------- 清单本身
def test_toggle_save_and_reload_roundtrip(tmp_path):
    """点一下收、再点一下取消，落盘之后重开程序还在（换大小写也认得出是同一首）。"""
    path = str(tmp_path / "favorites.json")
    store = fav.Favorites(path)
    song = str(tmp_path / "Music" / "01 歌曲L.flac")
    pic = str(tmp_path / "Photos" / "IMG_0001.jpg")

    assert store.toggle_track(song) is True
    assert store.toggle_image(pic) is True
    assert store.is_track(song) and store.is_image(pic)
    assert store.save() is True

    # 大小写不敏感：Windows 上 D:/Music 与 d:/music 是同一份
    again = fav.Favorites(path)
    assert again.is_track(song.upper())
    assert again.track_paths() == [song]
    assert again.image_paths() == [pic]

    # 再点一下取消，两侧互不牵连
    assert again.toggle_track(song) is False
    assert again.is_track(song) is False
    assert again.is_image(pic) is True
    assert again.save() is True
    assert fav.Favorites(path).track_paths() == []


def test_broken_file_only_loses_favorites(tmp_path):
    """`favorites.json` 被手改坏 / 不是 JSON：当作"还没有收藏"，绝不抛异常。"""
    path = tmp_path / "favorites.json"
    path.write_text("{ 这不是 json", encoding="utf-8")
    store = fav.Favorites(str(path))
    assert store.track_paths() == [] and store.image_paths() == []
    assert store.last_error, "坏值必须留下原因，否则用户永远不知道为什么收藏没了"

    # 条目里有垃圾：只丢掉看不懂的，能读的照读
    path.write_text(
        json.dumps({"tracks": ["D:/a.mp3", 42, {"path": "D:/b.mp3"}, "  "], "images": "no"}),
        encoding="utf-8",
    )
    store = fav.Favorites(str(path))
    assert store.track_paths() == ["D:/a.mp3", "D:/b.mp3"]
    assert store.image_paths() == []


def test_save_failure_returns_false_without_leaving_temp_files(tmp_path, monkeypatch):
    """磁盘写不下去：回 False + 原因，且不许在用户目录里留半个临时文件（不变量 32）。"""
    monkeypatch.setattr(
        fav.os, "replace", lambda *a, **kw: (_ for _ in ()).throw(OSError(28, "磁盘已满"))
    )
    store = fav.Favorites(str(tmp_path / "favorites.json"))
    song = str(tmp_path / "a.mp3")
    store.toggle_track(song)
    assert store.save() is False
    assert "磁盘已满" in store.last_error
    leftovers = [p for p in os.listdir(tmp_path) if p.startswith(".favorites-")]
    assert leftovers == [], f"临时文件没清掉：{leftovers}"
    # 失败也不许把内存里的清单弄丢（用户这次会话里还要能接着用）
    assert store.track_paths() == [song]


def test_rename_and_remove_keep_the_rest_in_order(tmp_path):
    """移动文件改路径（顺序不变）、删掉一条（再删一次是 False）。"""
    store = fav.Favorites(str(tmp_path / "favorites.json"))
    a, b, c = (str(tmp_path / n) for n in ("a.mp3", "b.mp3", "c.mp3"))
    for path in (a, b, c):
        store.toggle_track(path)

    moved = str(tmp_path / "moved" / "b.mp3")
    assert store.rename_track(b, moved) is True
    assert store.track_paths() == [a, moved, c]
    # 不在清单里的路径改名：什么都不改，也别把别的条目弄乱
    assert store.rename_track(str(tmp_path / "nope.mp3"), str(tmp_path / "x.mp3")) is False

    assert store.remove_track(a) is True
    assert store.remove_track(a) is False
    assert store.track_paths() == [moved, c]


def test_write_m3u_is_utf8_with_extinf_lines(tmp_path):
    """导出扩展 M3U：`#EXTINF:秒数,标题` + 路径，标题里的中文不许变成问号。"""
    target = str(tmp_path / "收藏.m3u8")
    ok, error = fav.write_m3u(
        target,
        [
            (str(tmp_path / "01 歌曲L.flac"), "歌曲L", 241.6),
            (str(tmp_path / "02.wav"), "", 0),          # 没标签：那一行只写路径
            "D:/Music/03.mp3",                          # 连元组都不是也能写
            ("", "空路径", 10),                          # 空路径：整条跳过
        ],
    )
    assert ok, error
    text = open(target, encoding="utf-8").read()
    lines = text.splitlines()
    assert lines[0] == "#EXTM3U"
    assert "#EXTINF:241,歌曲L" in lines
    assert str(tmp_path / "01 歌曲L.flac") in lines
    assert "?" not in text, "中文被写成了问号（落盘编码不对）"
    assert "D:/Music/03.mp3" in lines
    assert "空路径" not in text


def test_write_m3u_reports_error_instead_of_raising(tmp_path):
    """目标目录不存在：回 (False, 原因)，绝不抛异常（导出按钮点了不能炸）。"""
    ok, error = fav.write_m3u(str(tmp_path / "no-such-dir" / "x.m3u8"), ["D:/a.mp3"])
    assert ok is False and error


def test_write_m3u_picks_the_encoding_from_the_suffix(tmp_path):
    """后缀决定编码（T89）：`.m3u` 带 BOM、`.m3u8` 不带，两边中文都原样保住。

    用户报的原话是"双击就能用 Windows 媒体播放器打开"：那个播放器（MSIX 那个新版）
    没有 BOM 时按系统 ANSI 猜编码，中文标题一律是乱码；带上 BOM 它就认成 UTF-8。
    而 `.m3u8` 是国际通行写法，按惯例**不带** BOM（有些老播放器会把 BOM 当成第一行的一部分）。
    """
    entries = [(str(tmp_path / "01 歌曲L.flac"), "歌曲L", 241)]
    bom = b"\xef\xbb\xbf"

    plain = str(tmp_path / "收藏.m3u")
    assert fav.write_m3u(plain, entries)[0]
    raw = open(plain, "rb").read()
    assert raw.startswith(bom), "`.m3u` 必须带 UTF-8 BOM，否则 Windows 媒体播放器里中文乱码"
    text = open(plain, encoding="utf-8-sig").read()
    assert text.splitlines()[0] == "#EXTM3U", "BOM 之外不许夹别的东西"
    assert "歌曲L" in text and "?" not in text

    utf8 = str(tmp_path / "收藏.m3u8")
    assert fav.write_m3u(utf8, entries)[0]
    assert not open(utf8, "rb").read().startswith(bom), "`.m3u8` 按惯例不带 BOM"
    assert open(utf8, encoding="utf-8").read().splitlines()[0] == "#EXTM3U"


def test_playlist_suffix_is_completed_but_never_rewritten():
    """补后缀的纯函数：没后缀就补、已经有就**一个字都不改**（T89）。

    最后一条是用户可能踩的坑：他在下拉框里选了 `.m3u8` 却又敲出 `.m3u`，
    那时应该听他的（写完的也是不带 BOM 的那一种），不能偷偷改名。
    """
    assert fav.with_playlist_suffix("C:/Music/收藏", fav.M3U_SUFFIX) == "C:/Music/收藏.m3u"
    assert fav.with_playlist_suffix("C:/Music/收藏", fav.M3U8_SUFFIX) == "C:/Music/收藏.m3u8"
    assert fav.with_playlist_suffix("C:/Music/收藏.M3U8", fav.M3U_SUFFIX) == "C:/Music/收藏.M3U8"
    assert fav.with_playlist_suffix("C:/Music/收藏.m3u", fav.M3U8_SUFFIX) == "C:/Music/收藏.m3u"
    assert fav.with_playlist_suffix("C:/Music/清单.txt", fav.M3U_SUFFIX) == "C:/Music/清单.txt"
    assert fav.with_playlist_suffix("", fav.M3U_SUFFIX) == ""
    # 界面传来个空串（无头环境 / 拿不到选中类型）也要补出个能播的后缀
    assert fav.with_playlist_suffix("C:/Music/收藏", "") == "C:/Music/收藏.m3u"


# ---------------------------------------------------------------- 行尾那颗心
def test_row_buttons_include_a_heart_left_of_the_folder_button():
    """行尾多了一颗 ♥，它排在「打开目录」左边、和它留一点空隙。

    心不是文字按钮（没有底框、也不按两字按钮的 38px 占位），所以宽度只跟
    `ACTION_FAV_W` 对账；位置仍然由 `action_button_rects()` 一份几何算出来，
    绘制与鼠标命中测试共用（T36）。
    """
    rects = action_button_rects(QRectF(0, 0, 600, 40), move_enabled=True,
                                widths=action_button_widths())
    assert "fav" in rects
    assert rects["fav"].right() <= rects["dir"].left()
    assert rects["fav"].width() <= 24


# ---------------------------------------------------------------- 音乐侧视图
def test_favorites_view_switches_without_rescanning(app, window, monkeypatch):
    """点「只听收藏」：列表只剩收藏的那些，标题变「播放列表（收藏）」，**一次盘都不重扫**。

    两颗固定按钮（T140 修订）：只听收藏 / 播放全部 各管一件事，当前那颗亮底纹。
    """
    win, music, _images = window
    calls = []
    monkeypatch.setattr(win, "reload_library", lambda *a, **kw: calls.append(1))

    path = str(music / "a.wav")
    assert win.toggle_track_favorite(win.playlist.index_of(path)) is True

    win.set_favorites_mode(True)
    pump(app, 0.1)
    assert [t.path for t in win.playlist.tracks] == [path]
    assert win.playlist_panel._title.text() == "播放列表（收藏）"
    assert win.playlist_panel.btn_favorites.text() == "只听收藏"
    assert win.playlist_panel.btn_favorites.isChecked()
    assert not win.playlist_panel.btn_show_all.isChecked()
    assert calls == [], "切视图不该重扫磁盘（15000 首要十几秒）"

    win.set_favorites_mode(False)
    pump(app, 0.1)
    assert len(win.playlist.tracks) == 2
    assert win.playlist_panel._title.text() == "播放列表（全部）"
    assert win.playlist_panel.btn_show_all.text() == "播放全部"
    assert win.playlist_panel.btn_show_all.isChecked()
    assert not win.playlist_panel.btn_favorites.isChecked()


def test_favorites_filters_are_worded_and_hinted_the_same(app, window):
    """两侧的「只……收藏」说法要一致，而且都要挂 tooltip（T87）。

    症状：音乐侧写「♥ 收藏」、图片侧写「Favorites only」，中英两边对不上；
    而且两颗都没有提示 —— 用户原话"有这个提示用户才知道有这个功能"。
    现在：中文分别「只听收藏 / 只看收藏」（一边是歌、一边是图），英文两边都
    `Favorites only`；固定按钮都带一句"点它会怎样"。
    """
    win, _music, _images = window
    music_btn = win.playlist_panel.btn_favorites
    assert music_btn.text() == "只听收藏"
    assert win.playlist_panel.btn_show_all.text() == "播放全部"
    assert win.btn_img_only_fav.text() == "只看收藏"
    assert win.btn_img_only_notes.text() == "只看备注"
    assert win.btn_img_show_all.text() == "显示全部"
    assert music_btn.toolTip() != "" and "收藏" in music_btn.toolTip()
    assert "收藏" in win.btn_img_only_fav.toolTip()

    win.set_language("en")
    pump(app, 0.2)
    assert music_btn.text() == "Favorites only"
    assert win.playlist_panel.btn_show_all.text() == "Play all"
    assert win.btn_img_only_fav.text() == "Favorites only", \
        "英文两边必须是同一个说法（用户点名要的一致）"
    assert win.btn_img_only_notes.text() == "Notes only"
    assert win.btn_img_show_all.text() == "Show all"
    assert music_btn.toolTip() != ""
    assert win.btn_img_only_fav.toolTip() != ""
    win.set_language("zh")
    pump(app, 0.1)


def test_favorites_buttons_are_two_fixed_actions(app, window):
    """音乐侧拆成两颗固定按钮：只听收藏 / 播放全部，各管一件事（T140 修订）。"""
    win, _music, _images = window
    only = win.playlist_panel.btn_favorites
    show_all = win.playlist_panel.btn_show_all
    assert only.text() == "只听收藏"
    assert show_all.text() == "播放全部"
    assert "只播放收藏" in only.toolTip()
    assert "播放全部" in show_all.toolTip()
    assert not only.isChecked()
    assert show_all.isChecked(), "默认是全部视图，播放全部亮底纹"

    only.click()          # 走用户真点的那条路：clicked → favoritesToggled → 主窗口
    pump(app, 0.1)
    assert win.playlist_panel.favorites_mode() is True
    assert only.text() == "只听收藏" and show_all.text() == "播放全部"
    assert only.isChecked()
    assert not show_all.isChecked()

    show_all.click()
    pump(app, 0.1)
    assert win.playlist_panel.favorites_mode() is False
    assert not only.isChecked()
    assert show_all.isChecked()

    win.set_language("en")
    pump(app, 0.1)
    assert only.text() == "Favorites only"
    assert show_all.text() == "Play all"
    assert only.toolTip() == "Click to play only favorite tracks"
    assert show_all.toolTip() == "Click to play every track"
    win.set_language("zh")
    pump(app, 0.1)
    assert only.text() == "只听收藏"
    assert show_all.text() == "播放全部"
    assert only.toolTip() == "点这里只播放收藏里的歌曲"
    assert show_all.toolTip() == "点这里播放全部歌曲"


def test_unfavoriting_inside_the_view_drops_the_row(app, window):
    """在「我的收藏」里取消收藏：这一行当场从列表消失，收藏清单也空了。"""
    win, music, _images = window
    path = str(music / "a.wav")
    win.toggle_track_favorite(win.playlist.index_of(path))
    win.set_favorites_mode(True)
    pump(app, 0.1)

    assert win.toggle_track_favorite(0) is False
    pump(app, 0.1)
    assert win.playlist.tracks == []
    assert win.favorites.track_paths() == []
    win.set_favorites_mode(False)
    pump(app, 0.1)


def test_unfavoriting_the_playing_track_stops_it_when_the_view_empties(app, window):
    """「我的收藏」里取消收藏正在播的那首：列表空了，声音也必须跟着停（T94）。

    用户对着截图问的原话：他只听收藏、正放着其中一首，点 ♥ 把收藏全取消了，
    列表变成 0 首、标题写着「未在播放」，**可这首歌还在响** ——
    界面说没在播、耳朵里有声音，两件事同时成立，他说"这个有点不合理吧"。
    现在：列表里没有的歌不许继续放，一首都不剩就停干净、标题与波形一起清掉。
    """
    win, music, _images = window
    path = str(music / "a.wav")
    win.toggle_track_favorite(win.playlist.index_of(path))
    win.set_favorites_mode(True)
    pump(app, 0.1)
    win.play_index(0)
    assert wait_until(app, lambda: win.engine.is_playing)

    assert win.toggle_track_favorite(0) is False
    pump(app, 0.2)

    assert win.playlist.tracks == []
    assert not win.engine.path, "列表里没有的歌不许继续留在播放器里"
    assert not win.engine.is_playing
    assert win.title_label.text() == "未在播放"
    assert "我的收藏" in win._sub_full, "副标题要写清为什么停了、下一步点哪儿"
    assert win.waveform._peaks is None, "整曲波形不许留着这首的峰值"
    assert "播放已停止" in win.status_label.text()
    # 它是被"取消收藏"请出列表的，不是拔盘：别记进"插回盘接着放"（T67）
    assert win._resume_playback is None


def test_unfavoriting_the_playing_track_continues_with_the_next_favorite(app, window):
    """还有别的收藏时取消收藏正在播的那首：接着放下一首，别停在那儿不动（T94）。

    `keep_current=True` 只保得住"还在新集合里"的那首；这首已经离开了集合，
    列表里还剩别的歌时不换歌就会让声音和列表对不上。
    """
    win, music, _images = window
    a, b = str(music / "a.wav"), str(music / "b.wav")
    for path in (a, b):
        win.toggle_track_favorite(win.playlist.index_of(path))
    win.playlist.mode = "sequential"
    win.set_favorites_mode(True)
    pump(app, 0.1)
    win.play_index(win.playlist.index_of(a))
    assert wait_until(app, lambda: win.engine.is_playing)

    assert win.toggle_track_favorite(win.playlist.index_of(a)) is False
    pump(app, 0.2)

    assert [t.path for t in win.playlist.tracks] == [b]
    assert win.engine.path == b, "离开列表的那首要立刻换成列表里剩下的"
    assert win.title_label.text() == "b"
    assert "接着播放" in win.status_label.text()


def test_favorites_button_highlights_while_the_view_is_on(app, window):
    """两颗固定按钮按当前视图亮底纹：只看收藏亮第一颗、显示全部亮第二颗（T94 / T140 修订）。

    高亮是实心强调色 + 深墨字（`accentToggle` + `:checked`），不画对勾。
    """
    win, _music, _images = window
    only = win.playlist_panel.btn_favorites
    show_all = win.playlist_panel.btn_show_all
    assert not only.isChecked()
    assert show_all.isChecked()

    only.click()                       # 走用户真点的那条路
    pump(app, 0.1)
    assert win.playlist_panel.favorites_mode() is True
    assert only.isChecked(), "切进收藏视图了，这颗按钮得亮着"
    assert not show_all.isChecked()

    show_all.click()
    pump(app, 0.1)
    assert win.playlist_panel.favorites_mode() is False
    assert not only.isChecked(), "回到全部视图，收藏那颗底纹要撤掉"
    assert show_all.isChecked()

    # 用代码切视图（启动读配置 / 设置）也要同步，别让底纹漂在错的状态上
    win.set_favorites_mode(True)
    pump(app, 0.1)
    assert only.isChecked() and not show_all.isChecked()
    win.set_favorites_mode(False)
    pump(app, 0.1)
    assert show_all.isChecked() and not only.isChecked()



    """点一下 ♥ 立刻落盘；重开一个窗口读到的还是"已收藏"，那一行的心也是实心的。"""
    win, music, _images = window
    path = str(music / "a.wav")
    win.toggle_track_favorite(win.playlist.index_of(path))
    pump(app, 0.1)

    data = json.loads(open(win.favorites.path, encoding="utf-8").read())
    assert data["tracks"] == [path]

    lst = win.playlist_panel._list
    index = win.playlist.index_of(path)
    row = next(r for r in range(lst.count()) if lst.item(r).data(ROLE_INDEX) == index)
    assert bool(lst.item(row).data(ROLE_FAV)) is True

    other = MainWindow(Config(win.cfg.path))
    try:
        pump(app, 0.2)
        assert wait_until(app, lambda: other._scan_thread is None and other._last_counts is not None)
        assert other.favorites.is_track(path)
    finally:
        other.close()
        pump(app, 0.1)


def test_active_view_buttons_use_the_dynamic_bar_colour(app, window):
    """三种视图的当前生效按钮（只听收藏 / 播放全部 / 播放歌单，以及图片三颗筛选）
    必须用随「整曲波形颜色」变化的实心高亮，而不是固定的灰色底纹，也不是歌词 / 强调色。

    用户要求（图 2）：这 6 颗按钮跟打圈的整曲振幅波形同色，不跟打叉的歌词 / 强调色走；
    只用 `accentToggle` 标记这几类视图按钮，右上角「暗 / 亮」仍保持中性（T67，不变量 38 / 42）。
    """
    qss = theme.stylesheet("plum", theme.MODE_DARK, "amber")
    accent = theme.wave_preset("plum", theme.MODE_DARK)
    bar = theme.wave_preset("amber", theme.MODE_DARK)
    ink = theme.PALETTES[theme.MODE_DARK]["ink"]
    for selector in (
        'QToolButton#headerToggle[accentToggle="true"]:checked',
        'QToolButton#headerToggle[accentToggle="true"][active="true"]',
        'QToolButton#slideFooter[accentToggle="true"]:checked',
    ):
        assert selector in qss
        block = qss.split(selector)[1].split("}")[0]
        assert bar in block, f"{selector} 生效态必须跟着整曲波形颜色"
        assert accent not in block, f"{selector} 不该再跟强调色 / 歌词色走"
        assert ink in block, f"{selector} 生效态要用深墨字（像主播放键）"
        assert "font-weight: 600" in block
    neutral = qss.split("QToolButton#headerToggle:checked")[1].split("}")[0]
    assert accent not in neutral and bar not in neutral, "右上角亮 / 暗开关不能被一起染色（T67）"

    win, music, _images = window
    panel = win.playlist_panel
    only, show_all, playlists = panel.btn_favorites, panel.btn_show_all, panel.btn_playlists
    for btn in (only, show_all, playlists):
        assert btn.property("accentToggle") == "true"
    for btn in (win.btn_img_only_notes, win.btn_img_only_fav, win.btn_img_show_all):
        assert btn.property("accentToggle") == "true"

    # 主窗口真的把 `viz_color_bar` 传进 QSS，而不是拿 `ui_accent` 顶替
    win.cfg.set("ui_accent", "plum")
    win.cfg.set("viz_color_bar", "amber")
    win._apply_theme()
    win_qss = win.styleSheet()
    win_bar = theme.wave_preset("amber", theme.mode())
    win_accent = theme.wave_preset("plum", theme.mode())
    for selector in (
        'QToolButton#headerToggle[accentToggle="true"]:checked',
        'QToolButton#headerToggle[accentToggle="true"][active="true"]',
        'QToolButton#slideFooter[accentToggle="true"]:checked',
    ):
        block = win_qss.split(selector)[1].split("}")[0]
        assert win_bar in block, f"主窗口 QSS 里 {selector} 没用整曲波形色"
        assert win_accent not in block

    assert playlists.property("active") == "false", "启动在全部视图，播放歌单不该亮"
    only.click()
    pump(app, 0.1)
    assert only.isChecked() and not show_all.isChecked()
    assert playlists.property("active") == "false"

    item, _ = win.create_playlist("高亮测试", [str(music / "a.wav")])
    win.play_playlist(item["id"])
    pump(app, 0.1)
    assert playlists.property("active") == "true", "停在歌单视图时播放歌单要亮整曲波形色"
    assert not only.isChecked() and not show_all.isChecked()

    win.set_favorites_mode(False)
    pump(app, 0.1)
    assert playlists.property("active") == "false"
    assert show_all.isChecked() and not only.isChecked()


# ---------------------------------------------------------------- 导出
def test_export_without_favorites_says_so_and_writes_nothing(app, window, tmp_path):
    """一首都没收藏时点导出：说一句"先点 ♥"，返回空串（不写空文件）。

    **走左下角状态行，不上顶部红条**（T92）：红条是"文件出事了"的专用颜色，
    而"还没收藏"只是操作顺序不对 —— 用户原话"导出信息不该用红色"。
    """
    win, _music, _images = window
    target = str(tmp_path / "empty.m3u8")
    assert win.export_favorites_m3u(target) == ""
    assert not os.path.exists(target)
    assert "收藏" in win.status_label.text()
    assert win.notice_text.text() == "", "正常提示不许占顶部那条红字回执"


def test_export_headless_does_not_open_a_dialog(app, window, monkeypatch):
    """无头环境不传目标路径：直接返回空串，不许卡在"另存为"模态框上（不变量 8）。

    `headless()` 读的是环境变量，而单跑这一个文件时 `QT_QPA_PLATFORM` 可能不是
    `offscreen` —— 那样 `getSaveFileName()` 会真的弹出来，**整个测试进程就永远等在那里**
    （整跑 `pytest tests` 时因为别的模块先设了离屏才侥幸通过）。
    所以这里显式把 `headless` 换成"有桌面"的反面：`main_window` 是
    `from ..util import headless` 直接绑定的，补丁要打在**它自己的名字**上。
    """
    win, music, _images = window
    monkeypatch.setattr(main_window_module, "headless", lambda: True)
    win.toggle_track_favorite(win.playlist.index_of(str(music / "a.wav")))
    assert win.export_favorites_m3u() == ""


def test_export_writes_only_songs(app, window, tmp_path):
    """导出只含歌曲、不含图片；回执只说歌曲，一个字都不提图片收藏（T92）。

    用户的原话：\"我们导歌跟收藏图片没关系啊，这里面不应该提收藏的图片是什么\"，
    还发现那个数字根本不对（收藏清单按不变量 38 不自动清理，磁盘上没了也算一份）。
    所以回执里既不写"另有 N 张图片"，也不占顶部那条红字 —— 导出成功是正常消息。
    """
    win, music, images = window
    win.toggle_track_favorite(win.playlist.index_of(str(music / "a.wav")))
    win.favorites.toggle_image(str(images / "p1.png"))
    win._save_favorites()

    target = str(tmp_path / "fav.m3u8")
    assert win.export_favorites_m3u(target) == target
    text = open(target, encoding="utf-8").read()
    assert str(music / "a.wav") in text
    assert "p1.png" not in text
    receipt = win.status_label.text()
    assert "已导出 1 首收藏" in receipt and target in receipt
    assert "图片" not in receipt, f"歌曲导出的回执里又提图片了：{receipt}"
    assert win.notice_text.text() == "", "导出成功不该走顶部红条（那是删 / 移 / 写失败的颜色）"


def test_about_mentions_favorites_and_export(app, window):
    """「关于 → 它能做什么」要写清两颗 ♥ 收藏，以及收藏的歌曲能导出（T92）。

    用户的原话："喜欢的歌曲和图片可以点小心心收藏，这个也可以提一下，
    然后再提一句：收藏的歌曲可以导出成文件给别的播放器使用。"
    这两件事都藏在行尾 / 菜单里，不写出来用户不会去点（同不变量 37 的规矩）。
    """
    win, _music, _images = window
    body = win._about_body()
    assert "♥" in body and "收藏" in body, f"「关于」里没写收藏：{body}"
    assert "M3U" in body and "导出" in body, f"「关于」里没写导出：{body}"

    win.set_language("en")
    pump(app, 0.2)
    body_en = win._about_body()
    assert "favorite" in body_en.lower() and "M3U" in body_en, f"英文「关于」少了收藏 / 导出：{body_en}"
    assert not any("\u4e00" <= ch <= "\u9fff" for ch in body_en), f"英文「关于」里混进了中文：{body_en}"
    win.set_language("zh")
    pump(app, 0.1)


def test_export_without_a_suffix_defaults_to_bom_m3u(app, window, tmp_path):
    """用户把后缀删光了导出：补成默认的 `.m3u`（带 BOM），也就是双击能播的那个（T89）。

    返回值必须是**真正写出去的那个路径**（多带了 `.m3u`），否则界面回执里的文件名
    和磁盘上的对不上；而且这个文件带 BOM —— Windows「媒体播放器」认的就是它。
    """
    win, music, _images = window
    win.toggle_track_favorite(win.playlist.index_of(str(music / "a.wav")))

    typed = str(tmp_path / "我的收藏")
    written = win.export_favorites_m3u(typed)
    assert written == typed + ".m3u", f"没后缀时应该补成 .m3u，实际是 {written!r}"
    assert os.path.isfile(written)
    assert open(written, "rb").read().startswith(b"\xef\xbb\xbf"), "默认导出必须带 BOM"
    assert "我的收藏.m3u" in (win.notice_text.text() + win.status_label.text())


def test_save_dialog_offers_both_suffixes_and_defaults_to_m3u(app, window, monkeypatch, tmp_path):
    """「另存为」里两种后缀都能选、**默认 `.m3u`**，选了 `.m3u8` 就按无 BOM 写（T89）。

    这条钉的是"用户能看见的那一半"：下拉框里必须两者都在（只给一种，用户就以为
    只能这样）；默认那一项必须真的存在于下拉框里（不然 Qt 会退回第一项，
    "默认 .m3u" 就成了空话）；挑 `.m3u8` 之后写出来的文件不带 BOM、挑 `.m3u` 带 BOM。
    保存框本身在无头环境里不许真弹（不变量 8），所以这里把 `QFileDialog` 整个换掉。
    """

    class FakeDialog:
        calls: list = []
        answer = ("", "")

        @staticmethod
        def getSaveFileName(parent, title, start, filters, selected=""):  # noqa: ANN001
            FakeDialog.calls.append(
                {"title": title, "start": start, "filters": filters, "selected": selected}
            )
            return FakeDialog.answer

    win, music, _images = window
    win.toggle_track_favorite(win.playlist.index_of(str(music / "a.wav")))
    monkeypatch.setattr(main_window_module, "headless", lambda: False)
    monkeypatch.setattr(main_window_module, "QFileDialog", FakeDialog)

    # ① 默认类型：`.m3u`（用户把后缀删光时按它补全，写出来的文件带 BOM）
    FakeDialog.answer = (str(tmp_path / "默认"), "")
    first = win.export_favorites_m3u()
    call = FakeDialog.calls[-1]
    parts = call["filters"].split(";;")
    assert len(parts) == 2, f"下拉框里必须有 `.m3u` 和 `.m3u8` 两种：{call['filters']!r}"
    assert "(*.m3u)" in parts[0] and "(*.m3u8)" in parts[1]
    assert call["selected"] == parts[0], "默认那一项必须就是 `.m3u`，而且真的在下拉框里"
    assert call["start"].endswith("Symmix 收藏.m3u"), "默认文件名要带 .m3u（双击能播的那个）"
    assert first == str(tmp_path / "默认.m3u")
    assert open(first, "rb").read().startswith(b"\xef\xbb\xbf")

    # ② 换到 `.m3u8` 那一项：听用户的，写无 BOM 的版本
    FakeDialog.answer = (str(tmp_path / "手机"), parts[1])
    second = win.export_favorites_m3u()
    assert second == str(tmp_path / "手机.m3u8"), "选了 .m3u8 就该补 .m3u8，不能补成 .m3u"
    assert not open(second, "rb").read().startswith(b"\xef\xbb\xbf")


# ---------------------------------------------------------------- 图片侧
def test_image_favorite_filters_the_wall_and_prunes_the_pool(app, window):
    """「只看收藏」只轮播收藏的图；取消收藏 → 眼前这张立刻换掉、池子也一起裁。"""
    win, _music, images = window
    wall = win.slideshow
    assert wall.image_count == 2

    keep = str(images / "p1.png")
    win.favorites.toggle_image(keep)
    win._save_favorites()
    wall.set_favorites(win.favorites.image_paths())

    assert win.set_image_favorites_only(True) is True
    assert wall.image_count == 1
    assert wall.current_path == keep
    assert wall.total_images == 2, "全集要留着：切回「显示全部」不用重新扫目录"

    # 取消收藏这一张：墙上不能再挂着它（否则屏幕停在一张"已经说好不看了"的图）
    win.toggle_image_favorite()
    pump(app, 0.1)
    assert wall.current_path == ""
    assert wall.image_count == 0

    assert win.set_image_favorites_only(False) is False
    assert wall.image_count == 2
    assert wall.current_path, "切回全部要立刻有图"


def test_switching_back_to_all_widens_the_pool_immediately(app, tmp_path):
    """点「显示全部」之后，「下一张」必须能抽到没收藏过的图，不许先把收藏放完（T88）。

    用户报的步骤：收藏几张图 → 只看收藏（一张一张放没问题）→ 点「显示全部」
    → 按「下一张」，它没进入全部图片，而是把剩下那几张收藏**一张张放完**，
    才终于轮到别的图。音乐侧没有这个问题（一取消「只听收藏」，下一首立刻就来自全集）。
    根因：`_apply_favorites()` 原来只对池子做减法 —— 视图变**宽**时池子里仍是
    "收藏的剩余部分"，而 `_take_path()` 只在池子**空了**之后才从 `_images` 补牌，
    所以先放完收藏。现在放宽时会按"这个视图下还没看过的图"补货并重洗。
    """
    img_dir = tmp_path / "img"
    paths = []
    for i in range(6):
        path = str(img_dir / f"i{i}.png")
        make_png(path, f"#{i}{i}{i}{i}{i}{i}")
        paths.append(path)
    favored = paths[:3]

    wall = SlideshowWidget()
    wall.resize(320, 240)
    wall.set_images(paths, randomize=False)
    wall.set_favorites(favored)
    assert wall.set_favorites_only(True) is True
    assert wall.image_count == 3
    # 眼前是其中一张收藏，池子里还压着另外 2 张 —— 这正是出问题的现场：
    # 池子非空，所以"补牌"那一步根本轮不到，剩下的收藏就被一张张放出来。
    assert len(wall._pool) == 2

    assert wall.set_favorites_only(False) is False
    assert wall.image_count == 6
    others = [p for p in paths if p not in favored]
    assert set(wall._pool) >= set(others), "切回全部之后，池子里必须有没收藏过的图"
    assert len(wall._pool) == 5, "池子 = 全集里还没看过的那 5 张（不能被收藏子集卡住）"
    # 走一遍真正取图的那个入口：五张全在池子里，抽出来就该是这五张
    expected = set(wall._pool)
    assert {wall._take_path() for _ in range(5)} == expected
    wall.close()


def test_deleting_an_image_also_forgets_its_favorite(app, window):
    """**我们**自己删掉的图片：收藏里那条一起撤掉（和删曲目一个规矩）。

    注意区分：只在硬盘上不见了（拔盘）绝不动收藏 —— 那是 `_drop_gone`，
    走的是"文件不见了"那条路，收藏要等用户自己点 ♥（T86）。
    """
    win, _music, images = window
    path = win.slideshow.current_path
    assert path

    win.toggle_image_favorite()
    assert win.favorites.is_image(path)
    assert win.btn_img_fav.is_on(), "收藏了那颗心就该是实心（和行尾那颗同一个形状）"

    win.delete_current_image()
    pump(app, 0.2)
    assert not os.path.isfile(path), "图片应该真的被删掉了"
    assert not win.favorites.is_image(path), "删掉的图片还留在收藏里"
    saved = json.loads(open(win.favorites.path, encoding="utf-8").read())
    assert saved["images"] == []
    assert win.slideshow.current_path, "删完要立刻换成下一张，别对着空墙"


def test_image_favorite_buttons_are_in_their_own_places(app, window):
    """图片侧的收藏相关按钮：底部一颗 ♥（只有心、不写字）+ 路径行三颗固定筛选（T86 / T140）。

    为什么不把筛选按钮也塞进底部：那排已经够挤，英文窄窗口会超过右半栏的宽度，
    `QHBoxLayout` 会静默压窄、文字被裁（T35）。所以它们跟着说明行走。
    """
    win, _music, _images = window
    assert win.btn_img_fav in win._slide_footer_buttons
    assert win.btn_img_only_fav not in win._slide_footer_buttons
    assert win.btn_img_only_fav.parent() is win._caption_row
    assert win.btn_img_fav.objectName() == "slideFooter"
    assert win.btn_img_only_fav.objectName() == "slideFooter", "字号靠这个 objectName"
    # 收藏那颗**只有心、没有字**：和播放列表行尾那颗同一个形状（行尾是红心，
    # 这里再写一句「♥ 已收藏」两个字，就是用户说的"两边表达不一致"，T87）。
    # （它 `text()` 里只有一个空格 —— 那是让 Qt 走"文字按钮"的尺寸分支，见 `HeartButton`）
    assert win.btn_img_fav.text().strip() == ""
    # 筛选三颗都挂 tooltip：光看几个字读不出它是个筛选开关（T87，不变量 21 的例外清单）
    assert "收藏" in win.btn_img_fav.toolTip()
    for btn in (win.btn_img_only_notes, win.btn_img_only_fav, win.btn_img_show_all):
        assert btn.toolTip() != ""
    assert "收藏" in win.btn_img_only_fav.toolTip()

    # 三颗是固定文字（不再随着状态改字），互斥单选：点收藏只亮它
    win.btn_img_only_fav.click()
    pump(app, 0.1)
    assert win.slideshow.favorites_only is True
    assert win.btn_img_only_fav.text() == "只看收藏"
    assert win.btn_img_only_fav.isChecked()
    assert not win.btn_img_show_all.isChecked()
    win.btn_img_show_all.click()
    pump(app, 0.1)
    assert win.btn_img_show_all.isChecked()
    assert win.btn_img_only_fav.text() == "只看收藏"

    # 图库里一张图都没有时（没加图片目录 / 目录里没图）三颗都收起来：
    # 说明行这时是空的，只剩按钮挂在那一行尾端，看着像界面出了错（T86）。
    assert win.btn_img_only_fav.isVisible(), "有图时必须在"
    win.slideshow.set_images([])
    win._sync_image_controls()
    pump(app, 0.1)
    assert not win.btn_img_only_fav.isVisible(), "空图库还挂着一颗筛不出东西的按钮"
    assert not win.btn_img_show_all.isVisible()
    # 空墙 + 已切到「只看收藏」：筛选按钮要留着，否则退不回去了
    win.set_image_favorites_only(True)
    win._sync_image_controls()
    pump(app, 0.1)
    assert win.slideshow.favorites_only is True
    assert win.btn_img_only_fav.isVisible()
    assert win.btn_img_show_all.isVisible(), "「显示全部」不能跟着藏掉，否则退不回去了"


def _right_edge(win, widget) -> tuple[int, int]:
    """控件的右边缘、它所在那一行的右边缘（都换算成主窗口坐标）。"""
    pos = widget.mapTo(win, QPoint(0, 0))
    row = win._caption_row
    row_pos = row.mapTo(win, QPoint(0, 0))
    return pos.x() + widget.width(), row_pos.x() + row.width()


def test_image_favorites_button_never_drifts_to_the_middle(app, window):
    """「显示全部」必须永远贴在路径行右端，不管收藏视图里有没有图（T91）。

    现场症状（用户两张截图对着看出来的）：收藏里一张图都没有时点「显示全部」，
    这颗按钮先跑到页面中间；收藏里有图时它又乖乖待在右下角。
    根因：那一行只有两个子项（说明文字 stretch=1、按钮定宽）。说明文字一 `hide()`，
    `QHBoxLayout` 就把多出来的宽度**摊成各项之间的间距**，唯一还看得见的那颗按钮
    被摆到行中间。修法是文字收起时在前面补一个 `Expanding` 的空白项。

    这里连"切过去再切回来"一起钉住：两种状态、来回切两次，右边缘都必须和行尾对齐。
    """
    win, _music, images = window
    btn = win.btn_img_show_all

    # ① 全部视图（有图，说明文字露着）
    assert not win.slide_caption.isHidden()
    btn_edge, row_edge = _right_edge(win, btn)
    assert btn_edge == row_edge, f"有图时按钮没贴右端：{btn_edge} != {row_edge}"

    # ② 切到「只看收藏」但一张都没收藏 —— 就是用户截图 1 那个状态
    win.slideshow.set_favorites([])
    assert win.set_image_favorites_only(True) is True
    pump(app, 0.2)
    assert win.slide_caption.isHidden(), "这个状态下说明文字应该收起（前提条件）"
    assert btn.isVisible()
    btn_edge, row_edge = _right_edge(win, btn)
    assert btn_edge == row_edge, f"收藏为空时按钮跑到中间去了：{btn_edge} != {row_edge}"

    # ③ 收藏里有一张图（用户截图 2）—— 位置不能变
    win.favorites.toggle_image(str(images / "p1.png"))
    win._save_favorites()
    win.slideshow.set_favorites(win.favorites.image_paths())
    pump(app, 0.3)
    btn_edge, row_edge = _right_edge(win, btn)
    assert btn_edge == row_edge, f"收藏里有图时按钮没贴右端：{btn_edge} != {row_edge}"

    # ④ 再退回全部视图，说明文字回来、空白项摘掉，按钮还是原地不动
    win.set_image_favorites_only(False)
    pump(app, 0.2)
    assert not win.slide_caption.isHidden()
    btn_edge, row_edge = _right_edge(win, btn)
    assert btn_edge == row_edge, f"切回全部视图后按钮没贴右端：{btn_edge} != {row_edge}"
