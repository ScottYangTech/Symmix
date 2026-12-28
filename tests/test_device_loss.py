"""蓝牙音箱**关机之后**程序要自己把声音接回来（T79）。

用户报的：连着蓝牙音箱听歌，把音箱关机，声音就没了；点「刷新设备」、切回「跟随系统默认」
都不出声，**非得先切到别的输出再切回来**才有声音。

三个原因都在 `_sync_device_now()` 里，这里逐条钉住：

* 流没了（设备断开时 PortAudio 会把流停掉，开流也可能失败把 `_stream` 清成 None）→
  原来直接 `return False`，之后**再也没人重开**；
* 只比设备索引：重新枚举之后表整体前移，"蓝牙原来的索引"落到了扬声器头上，
  程序得出"设备没变"的错误结论，声音就永远留在死设备上；
* 流还在但已经被停掉（`active` 为 False）时没人发现。

不碰真实声卡：假 sounddevice 的设备表可以现场改（模拟拔掉 / 关机），
假的流带 `active`（`start()` 置真、`stop()` 置假）。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from symmix import audio_devices  # noqa: E402
from symmix import engine as engine_mod  # noqa: E402

REALTEK = "扬声器 (Realtek(R) Audio)"
BLUETOOTH = "扬声器 (BT Speaker)"
HDMI = "扬声器 (HDMI)"
HEADPHONES = "耳机 (Realtek(R) Audio)"


class FakeStream:
    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs
        self.device = kwargs.get("device")
        self.samplerate = kwargs.get("samplerate")
        self.active = False
        self.closed = False

    def start(self) -> None:
        self.active = True

    def stop(self) -> None:
        self.active = False

    def close(self) -> None:
        self.closed = True


class FakeSD:
    """假 sounddevice：设备表 / 默认设备都能现场改（模拟拔线、关机、重新枚举）。"""

    def __init__(self, names: list[str], default_out: int) -> None:
        self.hostapis = [{"name": "Windows WASAPI"}]
        self.devices = [
            {"name": name, "hostapi": 0, "max_output_channels": 2} for name in names
        ]
        self.default = type("_D", (), {"device": [0, default_out]})()
        self.streams: list[FakeStream] = []
        self.fail_devices: set = set()      # 打不开的索引（模拟设备已经关机 / 被独占）
        self._pending_default = default_out
        self.rescan_calls: list[str] = []

    def query_devices(self):
        return self.devices

    def query_hostapis(self):
        return self.hostapis

    def _terminate(self) -> None:
        self.rescan_calls.append("terminate")

    def _initialize(self) -> None:
        """PortAudio 只有在重新初始化时才会刷新默认索引（T77 / T138）。"""
        self.rescan_calls.append("initialize")
        self.default.device = [0, self._pending_default]

    def RawOutputStream(self, **kwargs):
        device = kwargs.get("device")
        if device is None:
            device = self.default.device[1]   # 跟随系统默认：PortAudio 用的是**当时**的默认设备
        if device in self.fail_devices:
            raise RuntimeError("设备已断开")
        stream = FakeStream(**kwargs)
        self.streams.append(stream)
        return stream


def make_engine(monkeypatch, names: list[str], default_out: int):
    fake = FakeSD(names, default_out)
    monkeypatch.setattr(engine_mod, "sd", fake)
    eng = engine_mod.AudioEngine()
    eng._pcm = np.zeros((4000, 2), dtype=np.int16)
    eng._src_sr = 44100
    eng._playing = True
    return eng, fake


def test_lost_stream_is_reopened_on_the_new_default(monkeypatch):
    """流被设备带走（`_stream` 变 None）之后，轮询要自己重开在新默认设备上。

    原来 `sync_output_device()` 在 `_stream is None` 时直接返回 False，
    于是"蓝牙关机 → 静音 → 怎么点都没用"，只能手动切两下输出。
    """
    eng, fake = make_engine(monkeypatch, [REALTEK, BLUETOOTH], default_out=1)
    assert eng._open_stream_now(44100) is True
    assert fake.streams[-1].device == 1

    # 音箱关机：Windows 把默认切回内置扬声器，PortAudio 把原来的流停掉了
    eng._close_stream_now()
    fake.default.device = [0, 0]

    assert eng.sync_output_device() is True, "流没了必须自己重开，不能等着用户手动切设备"
    assert fake.streams[-1].device == 0
    assert eng.is_playing is True
    eng.shutdown()


def test_reopened_when_index_still_matches_but_device_name_changed(monkeypatch):
    """重新枚举后索引会整体前移：索引一样但**不是同一台设备**时也要重建。

    蓝牙关机后设备表少一项，HDMI 从 2 号位挪到 1 号位，而 1 号位正是原来蓝牙的索引；
    Windows 又把默认换成 HDMI —— 只比索引会得出"设备没变"，声音永远留在死设备上。
    """
    eng, fake = make_engine(monkeypatch, [REALTEK, BLUETOOTH, HDMI], default_out=1)
    assert eng._open_stream_now(44100) is True
    assert eng._stream_dev == 1
    assert eng._stream_name == BLUETOOTH

    # 蓝牙从设备表里消失，HDMI 前移到 1 号位，系统默认也换成了它
    fake.devices = [d for d in fake.devices if d["name"] != BLUETOOTH]
    fake.default.device = [0, 1]
    assert audio_devices.name_at(1, fake) == HDMI

    assert eng.sync_output_device() is True, "索引撞车骗过了判断：必须按设备名再比一次"
    assert fake.streams[-1].device == 1
    assert eng.is_playing is True
    eng.shutdown()


def test_active_stream_is_kept_when_nothing_changed(monkeypatch):
    """一切没变的时候不许瞎重建（每 3 秒重建一次会把声音打断成"咔哒"）。"""
    eng, fake = make_engine(monkeypatch, [REALTEK, BLUETOOTH], default_out=1)
    assert eng._open_stream_now(44100) is True
    created = len(fake.streams)

    for _ in range(3):
        assert eng.sync_output_device() is False
    assert len(fake.streams) == created
    eng.shutdown()


def test_stopped_stream_is_rebuilt(monkeypatch):
    """流对象还在但已经被停掉（`active` False）时，同样要重开。"""
    eng, fake = make_engine(monkeypatch, [REALTEK], default_out=0)
    assert eng._open_stream_now(44100) is True
    fake.streams[-1].active = False          # 设备断开后 PortAudio 把流停了

    assert eng.sync_output_device() is True
    assert fake.streams[-1].active is True
    eng.shutdown()


def test_windows_default_endpoint_change_forces_portaudio_rescan(monkeypatch):
    """外放插耳机：Windows 默认端点变了，但 PortAudio 的默认索引还是旧的（T138）。

    这就是用户报的「插上耳机好几分钟仍不自动切过去」：`sd.default.device` 来自
    `Pa_Initialize()` 那一刻的快照，`wanted == _stream_dev` 看起来"设备没变"。
    必须先问 Windows 当前默认端点（`system_default_output_id()`），端点变了就
    重新枚举 PortAudio，再按新的默认索引重开流。
    """
    current = ["speaker-endpoint"]
    monkeypatch.setattr(audio_devices, "system_default_output_id", lambda: current[0])
    eng, fake = make_engine(monkeypatch, [REALTEK], default_out=0)
    assert eng._open_stream_now(44100) is True
    assert fake.streams[-1].device == 0
    assert eng.sync_output_device() is False       # 第一次只记下基线
    assert fake.rescan_calls == []

    # 插上耳机：设备表多了一项，Windows 默认切到它；PortAudio 的 default 仍是旧的 0。
    fake.devices.append(
        {"name": HEADPHONES, "hostapi": 0, "max_output_channels": 2}
    )
    fake._pending_default = 1
    current[0] = "headphone-endpoint"
    assert eng.sync_output_device() is True, "Windows 默认换了，PortAudio 不重新枚举就切不过去"
    assert fake.rescan_calls == ["terminate", "initialize"]
    assert fake.default.device == [0, 1]
    assert fake.streams[-1].device == 1
    assert fake.streams[0].closed is True
    assert eng.is_playing is True

    # 已经在新设备上了：下一次轮询不许再重建（否则每 3 秒咔哒一次）。
    assert eng.sync_output_device() is False
    assert fake.rescan_calls == ["terminate", "initialize"]
    eng.shutdown()


def test_windows_default_change_does_not_steal_explicit_output(monkeypatch):
    """用户指定了输出设备时，Windows 默认换成耳机也不许把声音抢走（T138）。"""
    current = ["speaker-endpoint"]
    monkeypatch.setattr(audio_devices, "system_default_output_id", lambda: current[0])
    eng, fake = make_engine(monkeypatch, [REALTEK, BLUETOOTH], default_out=0)
    eng.set_output_device(BLUETOOTH)
    assert fake.streams[-1].device == 1

    current[0] = "headphone-endpoint"
    assert eng.sync_output_device() is False
    assert fake.rescan_calls == []
    assert fake.streams[-1].device == 1
    assert fake.streams[-1].closed is False
    eng.shutdown()


def test_no_recovery_without_something_to_play(monkeypatch):
    """没载入曲目 / 已经停止 / 已经播完：一个流都不许凭空建出来。"""
    eng, fake = make_engine(monkeypatch, [REALTEK], default_out=0)
    eng._open_stream_now(44100)
    eng._close_stream_now()
    created = len(fake.streams)

    eng._playing = False                     # 用户按了停止
    assert eng.sync_output_device() is False
    assert len(fake.streams) == created

    eng._pcm = None                          # 程序正在退出 / 曲目已被清掉
    eng._playing = True
    assert eng.sync_output_device() is False
    assert len(fake.streams) == created
    eng.shutdown()


def test_refresh_that_fails_is_healed_by_the_next_poll(monkeypatch):
    """用户报的完整链路：音箱关机 -> 点「刷新设备」也开不出声 -> 之后自己恢复。

    「刷新设备」时如果系统默认还指着那台已经关机的音箱，开流会失败（`_stream` 变 None）；
    等 Windows 把默认换成内置扬声器，**下一次轮询**就该把声音接回来 ——
    原来这条路上没人重开，用户只能"先切到别的输出再切回来"。
    """
    eng, fake = make_engine(monkeypatch, [REALTEK, BLUETOOTH], default_out=1)
    assert eng._open_stream_now(44100) is True
    eng._device_fallback = False
    assert eng.refresh_devices() is True     # 真的重新枚举 + 重开（T77）

    # 音箱已经关机：系统默认还指着它，所以刷新时开不出来
    fake.fail_devices.add(1)
    fake.default.device = [0, 1]
    assert eng.refresh_devices() is False
    assert eng._stream is None

    # Windows 过几秒把默认换成内置扬声器
    fake.default.device = [0, 0]
    assert eng.sync_output_device() is True, "刷新失败之后没人重开 = 一直静音"
    assert fake.streams[-1].device == 0
    assert eng.is_playing is True
    eng.shutdown()
