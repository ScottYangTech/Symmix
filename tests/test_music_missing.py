"""音乐侧"东西已经不在了"的两种表现（T64）。

用户在真机上拔掉 U 盘（整批歌都在上面）报了三条：

1. 图片侧是**顶部红字**，音乐侧却弹一个模态「播放出错了」框 —— 两个半边的同一件事
   长了两种样子；而且自动下一首会一首接一首失败，模态框一个接一个，用户只能一直点确定。
   → 改成一模一样的顶部红条（音乐侧走左半）；停多久按「状态栏提示停留时间」，
   重扫又扫到歌了立刻撤（T66）。
2. 拔盘之后**播放列表已经 0 首**，左上角却还挂着上一首的歌名、完整路径，整曲波形
   还画着那份峰值 —— 像"歌还在、只是没声音"。图片侧早就清空了（"还没有图片"）。
   → 重扫完发现"没有正在播放的曲目"就把这一路状态整个清掉，并说明怎么恢复。
"""
from __future__ import annotations

import os
import shutil
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui import main_window as main_window_module  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_wav(path: str, seconds: float = 1.0) -> None:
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


def test_play_error_shows_red_notice_instead_of_a_modal_box(app, tmp_path, monkeypatch):
    """播放出错只走"左侧红字 + 状态栏"，一个模态框都不许弹（问题 6）。

    模态框会把整条播放链路卡在那儿：拔了 U 盘的机器上自动下一首会连着失败十几次。
    """
    media = tmp_path / "music"
    make_wav(str(media / "a.wav"))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(media), "enabled": True}])
    cfg.save()

    modals: list[str] = []
    monkeypatch.setattr(
        main_window_module.QMessageBox,
        "warning",
        staticmethod(lambda *a, **k: modals.append(str(a[2]) if len(a) > 2 else "")),
    )
    win = open_window(app, cfg_path)
    try:
        message = "无法解码：读不到文件：[WinError 3] 系统找不到指定的路径。：'E:\\gone\\a.mp3'"
        win.engine.error = message
        win._on_poll()
        assert modals == [], "播放出错不许弹模态框"
        assert message in win.notice.text, "音乐侧的提示条（左半顶部）要写出错原因"
        assert not win.notice.isHidden(), "红字当场要看得见（停多久按 status_seconds，T66）"
        assert message in win.status_label.text()
    finally:
        win.close()
        pump(app, 0.1)


def test_current_track_gone_but_others_left_points_at_the_playlist(app, tmp_path):
    """只有正在听的那首没了、别的歌还在：副标题要让用户去列表里点一首，不许说"没歌了"。"""
    media = tmp_path / "music"
    make_wav(str(media / "a.wav"))
    make_wav(str(media / "b.wav"))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(media), "enabled": True}])
    cfg.save()

    win = open_window(app, cfg_path)
    try:
        assert len(win.playlist.tracks) == 2
        current = win.playlist.tracks[0]
        win.playlist.set_current(0)
        win.title_label.setText(current.title)
        win._set_sub(current.path)
        win.engine.path = current.path

        os.remove(current.path)
        win.reload_library()
        assert wait_until(app, lambda: win._scan_thread is None and len(win.playlist.tracks) == 1)

        assert win.title_label.text() == "未在播放"
        assert "点一首继续播放" in win._sub_full
    finally:
        win.close()
        pump(app, 0.1)


def test_unplugged_library_clears_the_stale_now_playing(app, tmp_path):
    """重扫之后"一首都没有了"：歌名 / 路径 / 整曲波形必须一起清空（问题 7）。

    旧行为只把播放列表刷成 0 首，左上角还留着上一首的样子，用户以为"歌还在、只是没声音"。
    """
    media = tmp_path / "music"
    make_wav(str(media / "a.wav"))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(media), "enabled": True}])
    cfg.save()

    win = open_window(app, cfg_path)
    try:
        assert len(win.playlist.tracks) == 1
        # 造出"正在播这首"的样子（不解码真文件：这里只关心显示状态会不会被清掉）
        path = str(media / "a.wav")
        win.playlist.set_current(0)
        win.title_label.setText("旧歌")
        win._set_sub(path)
        win.engine.path = path
        win._shown_peaks = np.zeros((32, 2), dtype=np.float32)
        win.waveform.set_peaks(win._shown_peaks)

        shutil.rmtree(media)            # 等效于拔掉 U 盘
        win.reload_library()
        assert wait_until(app, lambda: win._scan_thread is None and not win.playlist.tracks)

        assert win.title_label.text() == "未在播放", "没有歌了就不许再显示旧歌名"
        assert "连不上" in win._sub_full, "要写清为什么放不了、怎么恢复"
        assert win.waveform._peaks is None, "整曲波形不许留着上一首的峰值"
        assert win._shown_peaks is None
        assert win.cfg.paths("music") == [str(media)], "目录清单仍然只报告、不替用户删（T60）"
    finally:
        win.close()
        pump(app, 0.1)
