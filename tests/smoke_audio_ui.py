"""端到端验证：放着音的同时用 30fps 驱动示波器重绘，确认音频不欠载。

用法：
    python tests/smoke_audio_ui.py          # 正常跑：要求 xruns==0 且播放头连续
    python tests/smoke_audio_ui.py --slow   # 每帧故意拖 150ms，观察缓冲余量（不断言 xruns）
"""
from __future__ import annotations

import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import soundfile as sf
from PySide6.QtWidgets import QApplication

from symmix.engine import AudioEngine
from symmix.ui.viz import VizWidget, WaveformBar

SLOW = "--slow" in sys.argv


def make_tone(path: str, seconds: float = 20.0, sr: int = 44100) -> None:
    t = np.arange(int(sr * seconds)) / sr
    env = 0.5 + 0.35 * np.sin(2 * np.pi * 0.7 * t)
    sig = (np.sin(2 * np.pi * 440 * t) * env * 0.6).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), sr)


class SlowViz(VizWidget):
    """模拟早期实现：一帧绘制要几十上百毫秒。"""

    def paintEvent(self, event) -> None:  # noqa: ANN001
        time.sleep(0.15)
        super().paintEvent(event)


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="symmix-audio-ui-")
    wav = os.path.join(tmp, "tone.wav")
    make_tone(wav)

    app = QApplication.instance() or QApplication(sys.argv[:1])
    engine = AudioEngine()
    engine.load(wav)
    deadline = time.time() + 10
    while time.time() < deadline and not (engine.is_loaded or engine.error):
        time.sleep(0.02)
    assert engine.is_loaded, engine.error

    viz = SlowViz() if SLOW else VizWidget()
    viz.set_engine(engine)
    viz.set_mode("scope")
    viz.resize(1200, 420)
    viz.show()
    bar = WaveformBar()
    bar.set_engine(engine)
    bar.set_peaks(engine.peaks)
    bar.resize(1200, 70)
    bar.show()
    app.processEvents()

    print("播放 5 秒，期间以 30fps 抓帧（模拟界面重绘）…")
    start_pos = engine.position
    frames = 0
    t_end = time.time() + 5.0
    while time.time() < t_end:
        viz.grab()
        bar.grab()
        app.processEvents()
        frames += 1
        time.sleep(0.033)
    elapsed = time.time() - t_end + 5.0
    advanced = engine.position - start_pos
    print("抓帧 %d 次 / %.1fs，播放头前进 %.2fs" % (frames, elapsed, advanced))
    print("PortAudio 欠载计数 xruns =", engine.xruns)
    engine.close()

    ok = True
    if advanced < 4.5 or advanced > 5.6:
        print("!! 播放头前进量异常，说明音频卡顿/跳帧")
        ok = False
    if SLOW:
        print("（压力模式下只观察缓冲余量，不断言 xruns）")
    elif engine.xruns > 0:
        print("!! 出现缓冲区欠载")
        ok = False
    print("OK" if ok else "FAILED")
    del app
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
