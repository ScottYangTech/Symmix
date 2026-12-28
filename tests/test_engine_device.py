"""音频输出设备的切换（「蓝牙音箱连上了，声音还在电脑里」的回归测试）。

不碰真实声卡：把 symmix.engine 里的 sounddevice 换成一只假的，然后检查
* 同设备 + 同采样率 -> 复用旧流（切歌不卡）；
* 设备变了 -> 关旧流、在新设备上重开、播放状态保持；
* 系统默认输出变了 -> sync_output_device() 把流搬过去；
* 指定设备打不开 -> 退回系统默认，并给出中文提示。

对应 TROUBLESHOOTING T20。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from symmix import engine as engine_mod  # noqa: E402


class FakeStream:
    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs
        self.device = kwargs.get("device")
        self.samplerate = kwargs.get("samplerate")
        self.started = False
        self.closed = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


class FakeSD:
    """假 sounddevice：设备表 + 默认设备 + 记录创建过哪些流。"""

    def __init__(self, default_out: int) -> None:
        self.hostapis = [{"name": "Windows WASAPI"}, {"name": "MME"}]
        self.devices = [
            {"name": "扬声器 (Realtek(R) Audio)", "hostapi": 0, "max_output_channels": 2},
            {"name": "扬声器 (Bose Mini SoundLink)", "hostapi": 0, "max_output_channels": 2},
            {"name": "扬声器 (Bose Mini SoundLink)", "hostapi": 1, "max_output_channels": 2},
            {"name": "扬声器 (Realtek(R) Audio)", "hostapi": 1, "max_output_channels": 2},
        ]
        self.default = type("_D", (), {"device": [0, default_out]})()
        self.streams: list[FakeStream] = []
        self.fail_devices: set = set()

    # --- 供 audio_devices 使用
    def query_devices(self):
        return self.devices

    def query_hostapis(self):
        return self.hostapis

    # --- 供 engine 使用
    def RawOutputStream(self, **kwargs):
        device = kwargs.get("device")
        if device in self.fail_devices:
            raise RuntimeError("设备被独占或已断开")
        stream = FakeStream(**kwargs)
        self.streams.append(stream)
        return stream


BOSE = "Windows WASAPI|扬声器 (Bose Mini SoundLink)"


def make_engine(monkeypatch, default_out: int = 0):
    fake = FakeSD(default_out)
    monkeypatch.setattr(engine_mod, "sd", fake)
    eng = engine_mod.AudioEngine()
    eng._pcm = np.zeros((2000, 2), dtype=np.int16)
    eng._src_sr = 44100
    return eng, fake


def test_same_device_and_samplerate_reuses_stream(monkeypatch):
    eng, fake = make_engine(monkeypatch)
    assert eng._open_stream_now(44100) is True
    assert len(fake.streams) == 1
    assert fake.streams[0].device == 0          # 跟随系统默认（Realtek）
    assert eng._open_stream_now(44100) is True  # 换歌：采样率一样
    assert len(fake.streams) == 1               # 一条流都没新建
    eng.shutdown()


def test_changing_device_reopens_stream_and_keeps_playing(monkeypatch):
    eng, fake = make_engine(monkeypatch)
    eng._open_stream_now(44100)
    eng._playing = True
    eng._paused = False

    eng.set_output_device(BOSE)

    assert len(fake.streams) == 2
    assert fake.streams[0].closed is True       # 旧流被关掉
    assert fake.streams[1].device == 1          # 新流开在蓝牙音箱上
    assert fake.streams[1].samplerate == 44100  # 采样率不变，位置不受影响
    assert eng.is_playing is True               # 播放没被打断
    assert eng._device_spec == BOSE
    eng.shutdown()


def test_sync_follows_new_system_default(monkeypatch):
    eng, fake = make_engine(monkeypatch, default_out=0)
    eng._open_stream_now(44100)
    assert fake.streams[-1].device == 0

    # 用户在 Windows 里把默认输出换成了蓝牙音箱
    fake.default.device = [0, 1]
    assert eng.sync_output_device() is True
    assert fake.streams[-1].device == 1
    assert fake.streams[-1].closed is False
    eng.shutdown()


def test_sync_does_nothing_when_default_unchanged(monkeypatch):
    eng, fake = make_engine(monkeypatch)
    eng._open_stream_now(44100)
    assert eng.sync_output_device() is False
    assert len(fake.streams) == 1
    eng.shutdown()


def test_missing_device_falls_back_to_system_default(monkeypatch):
    eng, fake = make_engine(monkeypatch)
    fake.fail_devices.update({1, 2})  # 蓝牙音箱两个接口都打不开（已经断开 / 被别的程序独占）

    eng.set_output_device(BOSE)

    assert eng.error is not None
    assert "Bose Mini SoundLink" in eng.error      # 提示里点名是哪台设备
    assert "系统默认" in eng.error                 # 并且说明已经退回默认
    assert fake.streams[-1].device is None         # 真的退回了默认设备
    assert eng._stream is not None                 # 仍然能出声，而不是静音
    eng.shutdown()


def test_sibling_hostapi_is_used_when_wasapi_rejects_samplerate(monkeypatch):
    """WASAPI 共享模式只认设备自己的混音采样率（44.1 kHz 的歌会报 Invalid sample rate）。

    这时应该换到**同一台音箱**的 MME 接口继续出声，而不是退回系统默认（那是另一台设备）。
    """
    eng, fake = make_engine(monkeypatch)
    fake.fail_devices.add(1)          # 只有 WASAPI 那个接口打不开

    eng.set_output_device(BOSE)

    assert fake.streams[-1].device == 2            # 开在了 MME|Bose 上
    assert eng.error is None                       # 用户选的音箱确实出声了，不用报警
    assert eng._device_fallback is False
    assert eng._stream_dev == 1                    # 认为“这台设备已满足”，别每 3 秒重建
    assert eng.sync_output_device() is False
    eng.shutdown()


def test_fallback_is_not_retried_on_every_poll(monkeypatch):
    """退回默认设备之后，不能再每 3 秒重试一次——那样会让声音一直被打断。"""
    eng, fake = make_engine(monkeypatch)
    fake.fail_devices.update({1, 2})
    eng.set_output_device(BOSE)
    created = len(fake.streams)

    for _ in range(5):                 # 模拟状态轮询反复调用
        assert eng.sync_output_device() is False
    assert len(fake.streams) == created

    # 用户重新选一次（这次设备好了）应该立刻切过去
    fake.fail_devices.clear()
    eng.set_output_device(BOSE)
    assert fake.streams[-1].device == 1
    assert eng._device_fallback is False
    eng.shutdown()
