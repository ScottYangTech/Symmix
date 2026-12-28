"""播放列表"空着的时候说什么"的测试（空库引导，T23 的高度账别被挤坏）。

覆盖的需求：
* 列表空着不再是一片空白，而是按**为什么空**分三种说法：
  ① 一个音乐目录都没加 -> 告诉用户把文件夹拖到左半边 / 去设置里加；
  ② 目录加了但都被取消勾选 -> 说清是勾选的问题；
  ③ 目录在、可就是没扫到歌 -> 顺带列出支持的格式，免得用户以为是格式不支持；
* 搜索把曲目全过滤掉时换成"没有匹配的曲目"，这句话由面板自己判断
  （它才知道有没有被过滤），别让主窗口去猜；
* 这句话是**画在列表里**的，不许额外加 QLabel 占一行 —— 那会把「对比」模式算好的
  高度账挤出一条缝（T23）；所以 `compact_height()` 在有无这句提示时都必须一样；
* 英文界面下翻得出来。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtGui import QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.playlist import Playlist, Track  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.playlist_panel import PlaylistPanel  # noqa: E402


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


def open_window(app, cfg: Config) -> MainWindow:
    win = MainWindow(cfg)
    win.resize(1000, 620)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    return win


def make_playlist(*titles: str) -> Playlist:
    pl = Playlist()
    pl.set_tracks([Track(path=f"C:/music/{t}.mp3", title=t) for t in titles])
    return pl


# --------------------------------------------------------------- 三种空法
def test_hint_asks_for_a_music_folder_when_none_configured(app, tmp_path):
    """一个目录都没加：必须告诉用户下一步点哪里（拖文件夹 / ⚙ 添加目录）。"""
    win = open_window(app, Config(str(tmp_path / "config.json")))
    try:
        hint = win._empty_hint_text()
        assert "拖到窗口左半边" in hint and "添加目录" in hint, hint
        assert win.playlist_panel.empty_text() == hint, "列表中间画的就该是这句话"
    finally:
        win.close()


def test_hint_blames_unchecked_dirs(app, tmp_path):
    """目录加了但全被取消勾选：别写成"目录里没歌"，那是另一回事。"""
    music = tmp_path / "music"
    music.mkdir()
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("music_dirs", [{"path": str(music), "enabled": False}])
    cfg.save()

    win = open_window(app, cfg)
    try:
        hint = win._empty_hint_text()
        assert "取消勾选" in hint, hint
        assert "拖到窗口左半边" not in hint, "已经加过目录了，不该再让用户去加一遍"
        assert win.playlist_panel.empty_text() == hint
    finally:
        win.close()


def test_hint_lists_supported_formats_when_folder_is_empty(app, tmp_path):
    """目录在、就是没歌：把支持的格式列出来，免得用户以为是格式不支持。"""
    music = tmp_path / "music"
    music.mkdir()
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.save()

    win = open_window(app, cfg)
    try:
        hint = win._empty_hint_text()
        assert "mp3" in hint and "flac" in hint, hint
        assert win.playlist_panel.empty_text() == hint
    finally:
        win.close()


# --------------------------------------------------------------- 搜索过滤
def test_search_without_match_has_its_own_sentence(app):
    """搜索把所有曲目都过滤掉 -> "没有匹配的曲目"，不是"去添加音乐目录"。"""
    panel = PlaylistPanel()
    panel.resize(600, 400)
    panel.show()
    try:
        panel.set_empty_hint("这里本来该说'去添加音乐目录'")
        panel.set_playlist(make_playlist("alpha", "beta"))
        assert panel.empty_text() == "", "有曲目时不该画任何提示"

        panel._filter.setText("zzz-not-there")
        assert wait_until(app, lambda: panel.empty_text() != "")
        assert "没有匹配的曲目" in panel.empty_text()

        panel._filter.setText("")
        assert wait_until(app, lambda: panel.empty_text() == ""), "清空搜索后提示要收起来"
    finally:
        panel.close()
        panel.deleteLater()


def test_empty_hint_adds_no_widget_and_keeps_the_height_account(app):
    """提示画在列表里，不许加控件：`compact_height()` 前后必须一模一样（T23）。"""
    panel = PlaylistPanel()
    try:
        before = panel.compact_height(2)
        labels_before = len(panel.findChildren(QLabel))
        panel.set_empty_hint("很长很长的一句话" * 20)
        assert panel.empty_text(), "没曲目时提示要生效"
        assert panel.compact_height(2) == before, \
            "提示不能改变高度账，否则对比模式下波形会压到列表上"
        assert len(panel.findChildren(QLabel)) == labels_before, \
            "别用额外的 QLabel 放这句话（那会多占一行）"
    finally:
        panel.deleteLater()


def test_empty_hint_paints_without_crashing(app, tmp_path):
    """真的跑一遍 paintEvent：把列表画到 QPixmap 上，长句要能省略、不能抛异常。"""
    panel = PlaylistPanel()
    panel.resize(420, 320)
    panel.show()
    panel.set_empty_hint("这些音乐目录里还没扫到可播放的音乐（支持 " + "mp3 / " * 30 + "）")
    try:
        app.processEvents()
        pm = QPixmap(420, 320)
        panel._list.viewport().render(pm)
        assert not pm.isNull()
    finally:
        panel.close()
        panel.deleteLater()


# --------------------------------------------------------------- 双语
def test_empty_hint_is_translated(app, tmp_path):
    """英文界面下这句话也得翻出来（并且不带中文标点）。

    注意主窗口会按 `config.json` 里的 `language` 重设一次语言，所以这里走
    `win.set_language(EN)`（同时也是用户在标题栏点「EN」走的那条路）。
    """
    win = open_window(app, Config(str(tmp_path / "config.json")))
    try:
        win.set_language(i18n.EN)
        hint = win._empty_hint_text()
        assert not any("\u4e00" <= ch <= "\u9fff" for ch in hint), hint
        assert "⚙" in hint, "引导里还得写清下一步点哪里"
    finally:
        win.set_language(i18n.ZH)
        win.close()
