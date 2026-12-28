"""绘制性能基准：验证 A（示波器）/ B（频谱）每帧绘制耗时。

音频卡顿的根因是「GUI 线程绘制太重 -> 长时间占住 GIL -> PortAudio 的
Python 回调抢不到 GIL -> 缓冲区欠载 -> 吱嘎声」。所以这里直接量化每帧耗时。

用法：
    .venv\\Scripts\\python.exe tests\\perf_viz.py
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from PySide6.QtWidgets import QApplication

from symmix.ui.viz import VizWidget, WaveformBar

BUDGET_MS = 8.0     # 每帧预算（33ms 一帧，绘制要远小于它，给音频回调留 GIL 空档）


class FakeEngine:
    is_loading = False
    is_playing = True
    duration = 371.0
    position = 42.0

    def __init__(self) -> None:
        rng = np.random.default_rng(7)
        self._scope = (rng.standard_normal(8192) * 0.3).astype(np.float32)
        self._bands = rng.random(48).astype(np.float32)
        self.peaks = np.stack(
            [-np.abs(self._scope[:1600]), np.abs(self._scope[:1600])], axis=1
        ).astype(np.float32)

    def get_scope(self, n: int = 2048) -> np.ndarray:
        n = min(int(n), len(self._scope))
        return self._scope[:n]

    def get_spectrum(self, n: int = 4096, bands: int = 32) -> np.ndarray:
        return self._bands[:bands]


def bench(widget, frames: int = 40) -> float:
    widget.resize(1000, 420 if isinstance(widget, VizWidget) else 70)
    widget.show()
    QApplication.processEvents()
    widget.grab()  # 预热
    t0 = time.perf_counter()
    for _ in range(frames):
        widget.grab()
    return (time.perf_counter() - t0) / frames * 1000.0


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    engine = FakeEngine()

    viz = VizWidget()
    viz.set_engine(engine)
    viz.set_mode("scope")
    scope_ms = bench(viz)

    viz.set_mode("spectrum")
    spec_ms = bench(viz)

    bar = WaveformBar()
    bar.set_engine(engine)
    bar.set_peaks(engine.peaks)
    bar_ms = bench(bar)

    print("scope   %.2f ms/帧" % scope_ms)
    print("spectrum %.2f ms/帧" % spec_ms)
    print("wavebar %.2f ms/帧" % bar_ms)

    ok = True
    if scope_ms > BUDGET_MS:
        print("!! scope 超出预算 %.1f ms" % BUDGET_MS)
        ok = False
    if bar_ms > BUDGET_MS:
        print("!! wavebar 超出预算 %.1f ms" % BUDGET_MS)
        ok = False
    print("OK" if ok else "FAILED")
    del app
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
