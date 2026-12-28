"""长时间使用的"水位"测试（B6）：什么东西都不许一直涨。

一万五千首的曲库 + 几千张照片，用户是**开着程序放一整天**的（甚至几天不关）。
这类问题单个功能测试都发现不了，只有"反复做同一件事几百次、再看容器长度"才看得见：

* 图片的解码缓存 `_src` 与合成缓存 `_cache` —— 每张 1200 万像素的照片是几十 MB，
  不设上限就是"放着放着内存满了"（Windows 上表现为越来越卡、最后被杀掉）；
* 「◀ 上一张」的 `_history` 和「下一张 ▶」的 `_forward` 回路栈；
* 「对比」面板按路径缓存的波形峰值 `_cache`（上限 96 首，换歌频繁时最容易漏淘汰）；
* 播放列表每次 `refresh()` 都重建全部 row —— 必须 `clear()` 干净，否则行数越刷越多。

门槛全是"长度 ≤ 上限"，不是"具体等于几"：淘汰策略可以改，但**不能没有上限**。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.playlist import MODE_SEQUENTIAL, Playlist, Track  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.slideshow import SlideshowWidget  # noqa: E402
from symmix.ui.viz import NextUpPanel  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def wait_until(app, cond, timeout: float = 20.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def make_images(tmp_path, count: int = 12) -> list[str]:
    folder = tmp_path / "photos"
    folder.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []
    for i in range(count):
        image = QImage(320, 240, QImage.Format_RGB32)
        image.fill(QColor(20 + i * 15, 80, 200 - i * 10))
        target = folder / f"p{i:02d}.png"
        assert image.save(str(target))
        paths.append(str(target))
    return paths


# ---------------------------------------------------------------- 图片缓存
def test_pixmap_caches_stay_bounded_under_a_long_run(app, tmp_path):
    """连看 200 张（缓存上限 4）：两个缓存都不能超过上限。

    症状（不设上限时）：放一下午图，进程内存从 300 MB 涨到 3 GB，
    用户看到的是"越用越慢，最后被系统杀掉"。
    """
    paths = make_images(tmp_path)
    widget = SlideshowWidget()
    widget.resize(640, 480)
    widget.set_images(paths)
    assert widget.set_cache_limit(4) == 4

    for i in range(200):
        widget._pixmap(paths[i % len(paths)])
    app.processEvents()

    assert len(widget._cache) <= widget.cache_limit, f"合成缓存涨到 {len(widget._cache)}"
    assert len(widget._src) <= max(4, widget.cache_limit), f"解码缓存涨到 {len(widget._src)}"
    widget.close()


def test_history_and_forward_stacks_stay_bounded(app, tmp_path):
    """来回翻 300 次：`_history` / `_forward` 都不许超过 `HISTORY_MAX`。"""
    paths = make_images(tmp_path)
    widget = SlideshowWidget()
    widget.set_images(paths)
    for i in range(300):
        widget._push_history(paths[i % len(paths)])
        widget._push_forward(paths[(i + 3) % len(paths)])
    assert len(widget._history) <= SlideshowWidget.HISTORY_MAX
    assert len(widget._forward) <= SlideshowWidget.HISTORY_MAX
    widget.close()


def test_dropping_image_removes_it_from_every_cache(app, tmp_path):
    """删掉一张之后，它在 4 个容器里都得消失（否则"删了还占内存"+"还能翻回去"）。"""
    paths = make_images(tmp_path, 5)
    widget = SlideshowWidget()
    widget.resize(480, 360)
    widget.set_images(paths)
    for path in paths:
        widget._pixmap(path)
    victim = paths[2]
    widget._push_history(victim)
    widget._push_forward(victim)

    os.remove(victim)                       # 真的不在硬盘上了（`_drop_gone` 会先查 isfile）
    assert widget._drop_gone(victim) is True
    assert victim not in widget._history
    assert victim not in widget._forward
    assert all(key[0] != victim for key in widget._cache)
    assert all(key[0] != victim for key in widget._src)
    widget.close()


# ---------------------------------------------------------------- 对比面板缓存
def test_compare_peak_cache_is_capped():
    """换 150 首歌（比上限还多）：峰值缓存淘汰到 `MAX_CACHE`，没有卡在队里的。"""
    panel = NextUpPanel()
    peaks = np.full((40, 2), 0.5, dtype=np.float32)
    for i in range(NextUpPanel.MAX_CACHE + 60):
        panel._on_peaks(f"D:/m/{i}.mp3", peaks)
    assert len(panel._cache) <= NextUpPanel.MAX_CACHE
    assert panel._pending == set()
    panel.close()


# ---------------------------------------------------------------- 主窗口：连播
def make_window(app, tmp_path, count: int) -> MainWindow:
    """造一个有 count 首真实 wav 的主窗口（对比模式已打开）。"""
    import soundfile as sf

    from symmix.config import Config

    music = tmp_path / "music"
    music.mkdir()
    t = np.arange(int(SR * 0.5)) / SR
    for i in range(count):
        sig = (np.sin(2 * np.pi * (200 + 10 * i) * t) * 0.3).astype(np.float32)
        sf.write(str(music / f"track{i:02d}.wav"), np.stack([sig, sig], axis=1), SR)

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("play_mode", MODE_SEQUENTIAL)
    cfg.set("compare_mode", True)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    assert len(win.playlist.tracks) == count
    return win


def test_fifty_track_switches_keep_every_cache_bounded(app, tmp_path):
    """连切 50 次歌（对比面板每次都解 9 首的波形）：缓存有上限、后台队列会清空。

    这是"一万五千首地听一整天"的最小可用模拟：每切一次歌，第 2~5 条波形都要
    重新解码；漏一个淘汰条件，`_cache` 就是整库的峰值数组。
    """
    win = make_window(app, tmp_path, 12)
    try:
        win.play_index(0, autoplay=False)
        assert wait_until(app, lambda: win.next_panel._pending == set()), "首曲的预览没解完"

        for _ in range(50):
            win.next_track()
            app.processEvents()

        assert len(win.playlist.tracks) == 12, "切歌改变了曲库"
        assert wait_until(app, lambda: win.next_panel._pending == set()), \
            f"对比面板还有 {len(win.next_panel._pending)} 首卡在队列里"
        assert len(win.next_panel._cache) <= NextUpPanel.MAX_CACHE, \
            f"峰值缓存涨到 {len(win.next_panel._cache)}（上限 {NextUpPanel.MAX_CACHE}）"
        assert len(win.slideshow._cache) == 0, "没有图片目录，图片缓存不该有东西"
    finally:
        win.close()


def test_repeated_list_refresh_does_not_pile_up_rows():
    """`refresh()` 连刷 30 次：行数必须还是那么多（每次都得先 clear 干净）。"""
    from symmix.ui.playlist_panel import PlaylistPanel

    tracks = [Track(path=f"D:/m/{i}.mp3", title=f"t{i}") for i in range(30)]
    playlist = Playlist(tracks, mode=MODE_SEQUENTIAL)
    panel = PlaylistPanel()
    panel.resize(480, 600)
    panel.set_playlist(playlist)
    for _ in range(30):
        panel.refresh()
    assert panel._list.count() == 30, f"行数涨到 {panel._list.count()}"
    assert playlist.current_index == panel.selected_index() or panel.selected_index() is None
    panel.close()


