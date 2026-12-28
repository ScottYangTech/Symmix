"""引擎冒烟测试：生成音频 -> 载入 -> 播放 -> seek -> 峰值波形 -> 播完。

用法：python tests/smoke_engine.py   （会出声几秒）
"""
from __future__ import annotations

import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

from symmix.engine import AudioEngine, compute_peaks, decode_audio  # noqa: E402


def make_tone(path: str, seconds: float = 6.0, sr: int = 44100) -> None:
    t = np.arange(int(sr * seconds)) / sr
    env = np.linspace(0.05, 0.6, len(t))
    sig = (np.sin(2 * np.pi * 440 * t) * env).astype(np.float32)
    sf.write(path, np.stack([sig, sig * 0.8], axis=1), sr)


def wait_loaded(engine: AudioEngine, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if engine.is_loaded or engine.error:
            return
        time.sleep(0.02)
    raise AssertionError("载入超时")


def wait_finished(engine: AudioEngine, timeout: float = 6.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if engine.consume_finished():
            return True
        time.sleep(0.03)
    return False


def check(path: str) -> None:
    print(f"\n=== {os.path.basename(path)} ===")
    t0 = time.time()
    engine = AudioEngine()
    engine.load(path)
    wait_loaded(engine)
    print("  loaded in %.2fs  duration=%.2f  error=%r" % (time.time() - t0, engine.duration, engine.error))
    assert engine.is_loaded, engine.error
    assert abs(engine.duration - 6.0) < 0.15, engine.duration
    assert engine.peaks_ready and engine.peaks.shape == (1600, 2)
    print("  peaks range: %.2f .. %.2f" % (engine.peaks[:, 0].min(), engine.peaks[:, 1].max()))

    time.sleep(1.0)
    print("  position after 1s: %.2f  playing=%s" % (engine.position, engine.is_playing))
    assert engine.position > 0.3
    assert engine.is_playing

    scope = engine.get_scope(2048)
    rms = float(np.sqrt((scope ** 2).mean()))
    print("  2048-sample rms=%.3f" % rms)
    assert rms > 0.02, "示波器数据是静音"

    spec = engine.get_spectrum(4096)
    print("  spectrum max=%.2f mean=%.2f" % (spec.max(), spec.mean()))
    assert spec.max() > 0.2

    engine.seek(3.0)
    time.sleep(0.5)
    print("  after seek pos=%.2f" % engine.position)
    assert 2.8 < engine.position < 3.8

    engine.pause()
    time.sleep(0.25)
    paused_at = engine.position
    time.sleep(0.3)
    print("  paused: is_paused=%s pos frozen=%s" % (engine.is_paused, abs(engine.position - paused_at) < 0.01))
    assert engine.is_paused
    assert abs(engine.position - paused_at) < 0.01

    engine.toggle()
    time.sleep(0.3)
    assert engine.is_playing

    engine.set_volume(0.2)
    engine.seek(5.5)
    ok = wait_finished(engine, timeout=4.0)
    print("  finished=%s pos=%.2f" % (ok, engine.position))
    assert ok, "播放结束没有被检测到"

    engine.close()
    print("  OK")


def check_decode() -> None:
    """整曲解码 + 峰值计算的基本正确性（不经过声卡）。"""
    tmp = tempfile.mkdtemp(prefix="symmix-dec-")
    path = os.path.join(tmp, "tone.wav")
    make_tone(path, 4.0)
    pcm, sr = decode_audio(path)
    assert sr == 44100
    assert pcm.dtype == np.int16 and pcm.shape[1] == 2
    assert abs(len(pcm) / sr - 4.0) < 0.05
    peaks = compute_peaks(pcm)
    assert peaks.shape == (1600, 2)
    assert peaks[:, 1].max() > 0.3, peaks[:, 1].max()
    print("\n decode_audio/compute_peaks OK  frames=%d peaks=%.2f" % (len(pcm), peaks[:, 1].max()))


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="symmix-smoke-")
    wav = os.path.join(tmp, "tone.wav")
    make_tone(wav)
    check(wav)

    mp3 = os.path.join(tmp, "tone.mp3")
    make_tone(mp3)
    check(mp3)

    check_decode()
    print("\n全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
