"""退出时后台线程必须被收干净 —— 否则 QThread 在运行中被析构会让进程 abort（T44）。

用户场景：曲库有成千上万个文件，启动扫描要跑几十秒；这时候点关闭，原来的实现只
`thread.wait(2000)`，等不到就继续往下走 —— 解释器随后析构那个**还在跑**的 QThread，
Qt 不是抛异常而是直接 `abort()`，进程以 0xC0000409 消失（实测触发过一次：
`python main.py --selftest` 退出时打出 `QThread: Destroyed while thread '' is still running`）。

这里钉住四件事：
1. `scanner` / `library` / `tagfix` 的长循环都认 `cancel` 回调，能中途收手；
2. `build_tracks` 被叫停时**绝不清缓存**（半份 `seen` 会把没扫到的曲子当"已删除"）；
3. `closeEvent` 之后 `ui_threads.running() == []`，而且不为等它把窗口卡住；
4. 真停不下来时走 `exit_hard()`（`os._exit`），绕开 Qt 的析构。
"""
from __future__ import annotations

import os
import sys
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtCore import QThread  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import tagfix  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.library import TagCache, build_tracks  # noqa: E402
from symmix.scanner import ScanResult, scan_audio, scan_many  # noqa: E402
from symmix.ui import threads as ui_threads  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_wav(path: str, seconds: float = 1.0) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    t = np.arange(int(SR * seconds)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)


def wait_until(app, cond, timeout: float = 5.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    app.processEvents()
    return bool(cond())



# ---------------------------------------------------------------- 扫描可中断
def test_scan_audio_stops_between_directories(tmp_path):
    """扫描必须能在"目录之间"收手：30 个子目录只扫开头几个就返回，且标记 cancelled。"""
    for i in range(30):
        sub = tmp_path / f"d{i:02d}"
        sub.mkdir()
        (sub / f"t{i}.wav").write_bytes(b"x")

    calls = {"n": 0}

    def cancel() -> bool:
        calls["n"] += 1
        return calls["n"] > 3

    result = scan_audio(str(tmp_path), cancel=cancel)
    assert result.cancelled is True, "被叫停了却没打标记，调用方会把半份结果当完整结果"
    assert 0 < len(result.files) < 30, "叫停之后还在继续扫"


def test_scan_many_stops_between_roots(tmp_path):
    """多根目录时在根与根之间也要查一次：第一个根就别扫了。"""
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        (tmp_path / name / f"{name}.wav").write_bytes(b"x")
    result = scan_many([str(tmp_path / "a"), str(tmp_path / "b")], "music", cancel=lambda: True)
    assert result.cancelled is True
    assert result.files == []


def test_scan_without_cancel_is_unchanged(tmp_path):
    """没传 cancel 时行为一模一样（老调用点、老测试都不受影响）。"""
    (tmp_path / "x.wav").write_bytes(b"x")
    (tmp_path / "x.m4a").write_bytes(b"x")
    result = scan_audio(str(tmp_path))
    assert result.cancelled is False
    assert len(result.files) == 1
    assert len(result.unsupported) == 1


# ---------------------------------------------------------------- 标签缓存
def test_build_tracks_keeps_cache_when_cancelled(tmp_path):
    """被叫停时**不清理、不写盘**：否则没轮到的曲子会被当成"硬盘上已经没了"。"""
    wav = str(tmp_path / "a.wav")
    make_wav(wav)
    cache_path = str(tmp_path / "cache.json")
    cache = TagCache(cache_path)
    stat = os.stat(wav)
    cache.put(wav, stat, {"title": "A", "artist": "", "duration": 1.0})
    gone = str(tmp_path / "gone.wav")
    cache.put(gone, stat, {"title": "B", "artist": "", "duration": 1.0})
    snapshot = {k: dict(v) for k, v in cache.data.items()}

    tracks = build_tracks([wav], cache, cancel=lambda: True)
    assert tracks == [], "被叫停时读到一半的结果不该交给调用方"
    assert cache.data == snapshot, "被叫停时把缓存清了（没扫到的曲目会被误判为已删除）"
    assert not os.path.exists(cache_path), "被叫停时不该把半份缓存写盘"


def test_build_tracks_still_prunes_when_not_cancelled(tmp_path):
    """正常跑完时老行为不变：已消失文件的缓存条目照旧被清掉。"""
    wav = str(tmp_path / "a.wav")
    make_wav(wav)
    cache_path = str(tmp_path / "cache.json")
    cache = TagCache(cache_path)
    stat = os.stat(wav)
    cache.put(str(tmp_path / "gone.wav"), stat, {"title": "B", "artist": "", "duration": 1.0})

    tracks = build_tracks([wav], cache)
    assert [t.path for t in tracks] == [wav]
    assert str(tmp_path / "gone.wav") not in cache.data
    assert os.path.exists(cache_path)



# ---------------------------------------------------------------- 标签修复
def test_tagfix_loops_stop_when_cancelled(tmp_path):
    """扫描 / 写入都能中途停下；停在两个文件之间不会留下半修的文件。"""
    paths = [str(tmp_path / f"n{i}.mp3") for i in range(40)]
    calls = {"n": 0}

    def cancel() -> bool:
        calls["n"] += 1
        return calls["n"] > 2

    assert tagfix.scan_paths(paths, cancel=cancel) == []
    assert calls["n"] <= 4, "叫停之后还在继续扫下一首歌"

    items = [tagfix.FixItem(path=paths[i]) for i in range(5)]
    tagfix.apply_items(items, cancel=lambda: True)
    assert all(item.status == "pending" for item in items)


# ---------------------------------------------------------------- 登记表本身
def test_wait_all_gives_up_and_reports_unfinished():
    """卡死的线程（不响应中断）不能让 wait_all 无限等；超时要如实返回 False。"""

    class Stuck(QThread):
        def run(self) -> None:      # 模拟"网络盘卡在一次 scandir 里"
            time.sleep(1.0)

    ui_threads._LIVE[:] = []        # 本用例只关心自己造的这个线程
    thread = Stuck()
    ui_threads.track(thread)
    thread.start()
    try:
        started = time.time()
        assert ui_threads.wait_all(150) is False, "线程没停却说停稳了，主程序会照常退出 → abort"
        assert time.time() - started < 0.9, "超时预算没生效（不能把关闭卡成几十秒）"
    finally:
        thread.wait(5000)           # 收尾：绝不能让它活到解释器退出（那就是 T44 本身）
    assert ui_threads.running() == []


def test_exit_hard_calls_os_exit(monkeypatch):
    """兜底路径必须真的走 os._exit（正常 return 会被 Qt 析构打断成 abort）。"""
    codes = []
    monkeypatch.setattr(ui_threads.os, "_exit", lambda code: codes.append(code))
    ui_threads.exit_hard(130)
    assert codes == [130]


# ---------------------------------------------------------------- 真实关窗
def test_close_stops_a_running_library_scan(app, tmp_path, monkeypatch):
    """核心回归：扫描还在跑时关窗口，必须请它停下并等到它停，且不拖慢关闭。"""
    from symmix.ui import settings_dialog as sd

    started = threading.Event()
    seen = {"cancel_seen": False}

    def slow_scan(roots, kind="music", progress=None, cancel=None):
        """假装在扫几万个文件：一直循环到被叫停为止。"""
        started.set()
        while not cancel():
            time.sleep(0.01)
        seen["cancel_seen"] = True
        return ScanResult(root="; ".join(roots), cancelled=True)

    monkeypatch.setattr(sd, "scan_many", slow_scan)

    cfg = Config(str(tmp_path / "config.json"))
    music = tmp_path / "music"
    music.mkdir()
    make_wav(str(music / "a.wav"))
    cfg.set_paths("music", [str(music)])

    window = MainWindow(cfg)
    window.show()
    app.processEvents()
    window.reload_library()
    assert wait_until(app, started.is_set), "扫描线程没跑起来，这个用例就没意义了"

    started_at = time.time()
    window.close()
    elapsed = time.time() - started_at

    try:
        assert seen["cancel_seen"] is True, "关窗口时没有请扫描线程停下"
        assert ui_threads.running() == [], "关窗口后还有后台线程在跑 —— 退出时进程会 abort"
        assert elapsed < 1.4, f"关窗口被卡了 {elapsed:.2f}s（预算 {MainWindow.CLOSE_WAIT_MS}ms）"
    finally:
        window.deleteLater()
        app.processEvents()
