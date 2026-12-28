"""长音频闸门：能放多长由**内存**决定，而不是写死一个"3 小时"。

当时的三个问题：

1. 上限写死 3 小时（≈1.86 GB，44.1 kHz 立体声），一台 8 GB 机器上放两小时有声书就危险；
   而且用户完全不知道为什么"越用越卡"。
2. 超过上限时弹的是**模态** `QMessageBox`：一个 4 小时的文件就把播放流程卡在弹窗上，
   不点确定程序就停在"载入中"，也不会跳到下一首。
3. 界面上没有任何"这首歌很占内存"的提示。

现在的规矩：

* 上限 = `min(max_track_minutes, max_track_memory_mb 换算出的分钟数)`，
  换算口径固定是 int16 立体声（`采样率 × 4 字节/帧`）；
* 超过上限一半 → 标题旁标一句「长音频 · N 分钟 · 约占 X MB」（**不阻止播放**）；
* 超过上限 → 红字回执 + **自动跳下一首**（不弹模态框），连续跳有次数上限。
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

from symmix import engine as engine_mod  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.playlist import MODE_SEQUENTIAL, Track  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_wav(path: str, seconds: float) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * seconds)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)
    return path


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


# ---------------------------------------------------------------- 纯函数
def test_set_max_seconds_clamps_to_sane_range():
    """手改配置写个 0 或 999999 都不许把它变成"什么都放不了 / 什么都能放"。"""
    assert engine_mod.set_max_seconds(0) == engine_mod.MIN_MAX_SECONDS
    assert engine_mod.set_max_seconds(10**9) == engine_mod.MAX_MAX_SECONDS
    assert engine_mod.set_max_seconds("bad") == engine_mod.DEFAULT_MAX_SECONDS
    # 正常值原样生效（后续用例依赖这一点，用完还原）
    assert engine_mod.set_max_seconds(3600) == 3600
    engine_mod.set_max_seconds(engine_mod.DEFAULT_MAX_SECONDS)


def test_memory_math_matches_documented_10mb_per_minute():
    """README 里写的"约 10.6 MB/分钟"必须和代码口径一致（int16 立体声）。"""
    one_minute = engine_mod.pcm_bytes(60.0, 44100)
    assert abs(one_minute / 1_000_000 - 10.58) < 0.05
    # 1024 MB 预算 ≈ 96 分钟；两小时内都能放，更长就要提醒用户调大
    minutes = engine_mod.seconds_for_bytes(1024) / 60.0
    assert 95 < minutes < 105


def test_too_long_error_carries_numbers_for_the_ui(tmp_path):
    """抛出去的异常要带上"多长 / 上限多少 / 什么采样率"，界面才能拼一句双语提示。"""
    path = make_wav(str(tmp_path / "长.wav"), 6.0)
    old = engine_mod.MAX_SECONDS
    engine_mod.MAX_SECONDS = 2.0
    try:
        with pytest.raises(engine_mod.AudioTooLong) as err:
            engine_mod.decode_audio(path)
    finally:
        engine_mod.MAX_SECONDS = old
    exc = err.value
    assert 5.5 < exc.seconds < 6.5
    assert exc.limit == 2.0
    assert exc.rate == SR
    assert "上限" in str(exc)
    assert exc.memory_mb() > 0


# ---------------------------------------------------------------- 主窗口
def open_window(app, tmp_path) -> MainWindow:
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("music_dirs", [])
    cfg.set("image_dirs", [])
    win = MainWindow(cfg)
    win.resize(1000, 620)
    win.show()
    pump(app, 0.2)
    return win


def test_limit_is_the_stricter_of_minutes_and_ram(tmp_path, app):
    """分钟数与内存预算取小者：内存只够 25 分钟时，写 180 分钟也不作数。"""
    win = open_window(app, tmp_path)
    try:
        win.cfg.set("max_track_minutes", 180)
        win.cfg.set("max_track_memory_mb", 256)      # ≈25 分钟
        win._apply_long_audio_limit()
        assert 24 * 60 < win._long_limit < 26 * 60
        win.cfg.set("max_track_memory_mb", 8192)     # 内存足够 → 分钟数说了算
        win.cfg.set("max_track_minutes", 90)          # 范围 60~600，30 会被夹到 60
        win._apply_long_audio_limit()
        assert win._long_limit == 90 * 60
        assert win._long_warn == pytest.approx(45 * 60)
    finally:
        engine_mod.set_max_seconds(engine_mod.DEFAULT_MAX_SECONDS)
        win.close()
        pump(app, 0.1)



def test_long_track_shows_ram_hint_and_disappears_on_next_track(tmp_path, app):
    """超过预警线（上限一半）→ 标题旁出现「长音频 · 约占 X MB」；换歌就消失。"""
    long_path = make_wav(str(tmp_path / "music" / "长.wav"), 3.0)
    short_path = make_wav(str(tmp_path / "music" / "短.wav"), 1.0)
    win = open_window(app, tmp_path)
    try:
        win.playlist.set_tracks([Track(long_path), Track(short_path)])
        win.playlist.mode = MODE_SEQUENTIAL
        # 上限 4 秒 → 预警线 2 秒：3 秒这首要提示，1 秒那首不提示
        engine_mod.set_max_seconds(4.0)
        win._long_warn = 2.0
        win.play_index(0, autoplay=False, manual=True)
        assert wait_until(app, lambda: win.engine.is_loaded), "长音频没载入成功"
        pump(app, 0.3)
        assert not win.long_hint.isHidden()
        assert "长音频" in win.long_hint.text()
        assert "MB" in win.long_hint.text()

        win.play_index(1, autoplay=False, manual=True)
        assert wait_until(app, lambda: win.engine.is_loaded)
        pump(app, 0.3)
        assert win.long_hint.isHidden(), "换到短曲目后还挂着长音频标记"
    finally:
        engine_mod.set_max_seconds(engine_mod.DEFAULT_MAX_SECONDS)
        win.close()
        pump(app, 0.1)


def test_too_long_track_is_skipped_without_a_modal_box(tmp_path, app, monkeypatch):
    """超过上限：红字回执 + 自动跳下一首。

    这条用例最有价值的地方是**它能跑完**：老代码在这里弹的是模态 `QMessageBox`，
    offscreen 环境下会一直阻塞，测试根本走不到断言。

    上限用 monkeypatch 直接压到 2 秒（`set_max_seconds` 有 5 分钟的下限，
    不该为了写测试去放宽它）。
    """
    long_path = make_wav(str(tmp_path / "music" / "超长.wav"), 4.0)
    short_path = make_wav(str(tmp_path / "music" / "正常.wav"), 1.0)
    win = open_window(app, tmp_path)
    try:
        win.playlist.set_tracks([Track(long_path), Track(short_path)])
        win.playlist.mode = MODE_SEQUENTIAL
        win.play_index(0, autoplay=False, manual=True)
        assert wait_until(app, lambda: win.engine.is_loaded)
        # 现在把上限压到 2 秒：重新载入"超长.wav"必然触发 too_long
        monkeypatch.setattr(engine_mod, "MAX_SECONDS", 2.0)
        win.play_index(0, autoplay=False, manual=True)
        assert wait_until(
            app, lambda: win.playlist.current_index == 1 and win.engine.is_loaded
        ), "超长文件没有被自动跳过"
        assert "超过单曲上限" in win.status_label.text()
        assert not win.status_label.isHidden(), "出错回执不该自己消失"
    finally:
        win.close()
        pump(app, 0.1)



