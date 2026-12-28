"""「下一首」的预解码缓存（T112）。

用户的原话是「图片已经有了缓存（提前解码下一张），音乐这块模仿做一个缓存吧」。
图片墙是在静下来的时候把**下一张**解进 `_cache`（T57），音乐这边同理：播着这首时把
**下一首**的 PCM 解进内存，真正切歌时只查表 —— 省掉那 0.1~0.3 秒的整曲解码。

四条不能破的规矩（都踩过或差一点踩）：

1. **只留一首**：一首 5 分钟的歌约 50 MB，留十首就是 500 MB，那不叫缓存叫漏内存
   （T19：换歌时上一首的 PCM 必须及时丢掉）；
2. 预解码在**后台线程**里做：不许压主线程，也不许碰音频流（不变量 1）；
3. 解不出来 / 太长 / 文件不在 → 只是「这次没有缓存」，**播放照旧**，绝不报错 ——
   真正切到这首时由 `_load_job` 照常给出错误、界面该提示就提示；
4. 取用即作废（`_take_prefetch`）：同一份 PCM 不许占两次内存。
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


def make_wav(path: str, seconds: float = 0.3) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * seconds)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)
    return path


def wait_for(cond, timeout: float = 6.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def make_engine(monkeypatch) -> engine_mod.AudioEngine:
    """一台不碰真实声卡的引擎（`_open_stream` 换成直接成功）。"""
    eng = engine_mod.AudioEngine()
    monkeypatch.setattr(eng, "_open_stream", lambda samplerate: True)
    return eng


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


# ---------------------------------------------------------------- 引擎
def test_prefetch_lets_the_next_load_skip_decoding(tmp_path, monkeypatch):
    """核心回归：预解码过的那首，切过去时**不许**再解一遍。

    这是"切歌不卡"的全部意义 —— 图片墙那边等价的一条是
    `_prefetch_next()` 之后按下「下一张」只剩查表（41 ms → 0.0x ms）。
    """
    a = make_wav(str(tmp_path / "a.wav"))
    b = make_wav(str(tmp_path / "b.wav"))
    calls: list[str] = []
    real = engine_mod.decode_audio

    def counting(path):
        calls.append(path)
        return real(path)

    monkeypatch.setattr(engine_mod, "decode_audio", counting)
    eng = make_engine(monkeypatch)
    try:
        eng.load(a, autoplay=False)
        assert wait_for(lambda: eng.is_loaded)
        assert calls == [a]

        assert eng.prefetch(b) is True
        assert wait_for(lambda: eng._prefetch is not None), "下一首没被提前解好"
        assert eng._prefetch[0] == b

        eng.load(b, autoplay=False)
        assert wait_for(lambda: eng.is_loaded)
        assert calls == [a, b], "预解码过的那首被又解了一遍"
        assert eng._prefetch is None, "取用之后缓存没腾空：同一份 PCM 占了两份内存"
    finally:
        eng.close()



def test_prefetch_keeps_only_one_track_in_memory(tmp_path, monkeypatch):
    """缓存只留一首：换成另一首时旧的那份立刻丢掉（内存不许随切歌次数上涨）。"""
    b = make_wav(str(tmp_path / "b.wav"))
    c = make_wav(str(tmp_path / "c.wav"))
    eng = make_engine(monkeypatch)
    try:
        assert eng.prefetch(b) is True
        assert wait_for(lambda: eng._prefetch is not None and eng._prefetch[0] == b)
        assert eng.prefetch(c) is True
        assert eng._prefetch is None, "换猜测时旧缓存没丢掉"
        assert wait_for(lambda: eng._prefetch is not None and eng._prefetch[0] == c)
        assert isinstance(eng._prefetch, tuple), "缓存必须是单个元组，不是能越攒越多的字典"
    finally:
        eng.close()


def test_prefetch_skips_the_track_that_is_already_playing(tmp_path, monkeypatch):
    """正在放的这首没必要预解（它的 PCM 就在 `_pcm` 里）。"""
    a = make_wav(str(tmp_path / "a.wav"))
    eng = make_engine(monkeypatch)
    try:
        eng.load(a, autoplay=False)
        assert wait_for(lambda: eng.is_loaded)
        assert eng.prefetch(a) is False
        assert eng._prefetch is None
    finally:
        eng.close()


def test_prefetch_is_idempotent(tmp_path, monkeypatch):
    """同一条路径问两遍不许派两趟活（`_refresh_preview()` 每次切歌都会问一遍）。"""
    b = make_wav(str(tmp_path / "b.wav"))
    eng = make_engine(monkeypatch)
    try:
        assert eng.prefetch(b) is True
        assert eng.prefetch(b) is True
        assert wait_for(lambda: eng._prefetch is not None)
        assert eng.prefetch(b) is True      # 已经备好，直接 True，不重新解
        assert eng._prefetch[0] == b
    finally:
        eng.close()


def test_prefetch_failure_is_silent(tmp_path, monkeypatch):
    """文件不在 / 根本不是音频：缓存留空、`engine.error` 一个字都不写。

    真正切到它时由 `_load_job` 报错（红条 + 自动跳下一首），预解码这一层不许抢在前面
    把错误状态写进去 —— 那会让界面说"这首放不了"，而其实用户根本没点这首。
    """
    missing = str(tmp_path / "没这首.wav")
    broken = str(tmp_path / "坏的.wav")
    with open(broken, "wb") as fh:
        fh.write(b"not audio at all")

    eng = make_engine(monkeypatch)
    try:
        assert eng.prefetch(missing) is False, "文件不在时不该派活"
        assert eng.prefetch(broken) is True
        assert wait_for(lambda: eng._prefetch_pending == ""), "后台那份没结束"
        assert eng._prefetch is None
        assert eng.error is None and eng.error_kind == ""
    finally:
        eng.close()


def test_oversized_track_is_not_prefetched(tmp_path, monkeypatch):
    """解出来会超过预算的（有声书 / 现场）：不预解，免得为了省 0.2 秒翻倍吃内存。"""
    b = make_wav(str(tmp_path / "b.wav"))
    monkeypatch.setattr(engine_mod, "PREFETCH_MAX_BYTES", 1000)
    eng = make_engine(monkeypatch)
    try:
        assert eng.prefetch(b) is False
        assert eng._prefetch is None and eng._prefetch_pending == ""
    finally:
        eng.close()


def test_prefetch_budget_is_measured_on_pcm_not_file_size(tmp_path):
    """预算口径是 **PCM**（采样率 × 4 字节/帧），不是文件大小。

    320 kbps 的 mp3 解成 int16 立体声要涨 20 倍：按文件大小算会放进一个解完
    850 MB 的有声书。
    """
    b = make_wav(str(tmp_path / "b.wav"), 0.3)      # 0.3 s × 8000 × 4 ≈ 9.6 KB
    assert engine_mod.prefetch_size_ok(b, budget=20000) is True
    assert engine_mod.prefetch_size_ok(b, budget=5000) is False
    assert engine_mod.prefetch_size_ok(b, budget=0) is False


def test_close_drops_the_prefetch_cache(tmp_path, monkeypatch):
    """退出程序时把那份 50 MB 还回去。"""
    b = make_wav(str(tmp_path / "b.wav"))
    eng = make_engine(monkeypatch)
    assert eng.prefetch(b) is True
    assert wait_for(lambda: eng._prefetch is not None)
    eng.close()
    assert eng._prefetch is None and eng._prefetch_pending == ""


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


def test_window_prefetches_the_track_that_comes_next(tmp_path, app, monkeypatch):
    """主窗口按 `peek_next()` 的答案预解码 —— 和「对比」预览同一份口径。

    顺序播放到最后一首时后面没有了，不许还去解一首早就不存在的"下一首"。
    """
    a = make_wav(str(tmp_path / "music" / "a.wav"))
    b = make_wav(str(tmp_path / "music" / "b.wav"))
    win = open_window(app, tmp_path)
    monkeypatch.setattr(win.engine, "_open_stream", lambda samplerate: True)
    try:
        win.playlist.set_tracks([Track(a), Track(b)])
        win.playlist.mode = MODE_SEQUENTIAL
        win.play_index(0, autoplay=False, manual=True)
        assert wait_for(lambda: win.engine.is_loaded)
        assert wait_for(lambda: win.engine._prefetch is not None), "没有把下一首提前解好"
        assert win.engine._prefetch[0] == b

        win.play_index(1, autoplay=False, manual=True)
        assert wait_for(lambda: win.engine.is_loaded)
        pump(app, 0.2)
        assert win.engine._prefetch is None, "后面已经没有歌了，不该还预解一首"
    finally:
        win.close()
        pump(app, 0.1)

