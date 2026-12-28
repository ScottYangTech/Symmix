"""「刷新设备」必须真的重新枚举 PortAudio（蓝牙音箱连上了却刷不出来的 T77）。

三个层面各钉一条：

* `audio_devices.rescan()`：只能是 `terminate()` -> `initialize()`，缺私有接口 /
  缺 sounddevice 时老实返回 False（不许抛）；
* `AudioEngine.refresh_devices()`：**先关流再重新初始化**（`Pa_Terminate()` 会连带
  作废正在用的那条流，顺序反了就白改），做完按原设备设置把流开回来、播放状态保持；
* 设置窗口那颗「刷新设备」按钮：真的走引擎这条路 —— 原来它只是再查一次设备表，
  而设备表是 `Pa_Initialize()` 那一刻的快照，怎么查都查不出刚连上的蓝牙音箱。

不碰真实声卡：sounddevice 换成一只假对象，它的设备表**只在 `_initialize()` 时刷新**，
正好模拟 PortAudio 的行为。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402

from symmix import audio_devices  # noqa: E402
from symmix import engine as engine_mod  # noqa: E402


class _Default:
    """假的 sd.default：只有 .device 这个属性被用到。"""

    def __init__(self, pair) -> None:
        self.device = list(pair)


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
    """假 sounddevice：设备表**只在 initialize 时刷新**（PortAudio 就是这么干的）。"""

    def __init__(self) -> None:
        self.devices = [
            {"name": "扬声器 (Realtek(R) Audio)", "hostapi": 0, "max_output_channels": 2},
        ]
        self.hostapis = [{"name": "Windows WASAPI"}]
        self._snapshot = list(self.devices)
        self._default_out = 0
        self.default = _Default([0, self._default_out])
        self.calls: list[str] = []
        self.streams: list[FakeStream] = []

    # --- sounddevice 的表面
    def query_devices(self):
        return self._snapshot

    def query_hostapis(self):
        return self.hostapis

    def _terminate(self) -> None:
        self.calls.append("terminate")

    def _initialize(self) -> None:
        self.calls.append("initialize")
        self._snapshot = list(self.devices)
        self.default = _Default([0, self._default_out])

    def RawOutputStream(self, **kwargs):
        stream = FakeStream(**kwargs)
        self.streams.append(stream)
        return stream

    # --- 测试用：模拟"用户在 Windows 里刚连上蓝牙音箱"
    def plug_bluetooth(self) -> None:
        self.devices.append(
            {"name": "扬声器 (BT Speaker)", "hostapi": 0, "max_output_channels": 2}
        )
        self._default_out = len(self.devices) - 1


def test_rescan_restarts_portaudio_and_the_new_device_shows_up():
    """蓝牙刚连上时设备表里没有它；重新初始化之后才出现（用户报的那一幕）。"""
    fake = FakeSD()
    fake.plug_bluetooth()
    old = [d["name"] for d in audio_devices.outputs(fake)]
    assert "扬声器 (BT Speaker)" not in old, "假实现没模拟出'旧快照'，这条测试就没意义了"

    assert audio_devices.rescan(fake) is True
    assert fake.calls == ["terminate", "initialize"], (
        "必须先 terminate 再 initialize：顺序反了等于没重新枚举"
    )
    assert "扬声器 (BT Speaker)" in [d["name"] for d in audio_devices.outputs(fake)]


def test_rescan_is_not_fatal_without_private_api():
    """老版本 / 假实现没有 `_terminate` / `_initialize`：返回 False，绝不抛异常。"""
    plain = type("_Plain", (), {"query_devices": lambda self: [], "query_hostapis": lambda self: []})()
    assert audio_devices.rescan(plain) is False
    assert audio_devices.rescan(None) is False     # 没装 sounddevice


def test_engine_refresh_devices_closes_stream_before_reinitialize(monkeypatch):
    """引擎的「刷新设备」= 关流 -> 重新枚举 -> 按原设置重开 -> 接着播。

    顺序不能反：`Pa_Terminate()` 会连带作废正在用的那条流，流必须先关掉；
    而且所有开关流都只许在音频线程上做（不变量 1，`refresh_devices()` 走 `_ctl`）。
    """
    fake = FakeSD()
    monkeypatch.setattr(engine_mod, "sd", fake)
    eng = engine_mod.AudioEngine()
    eng._pcm = np.zeros((2000, 2), dtype=np.int16)
    eng._src_sr = 44100
    try:
        assert eng._open_stream_now(44100) is True
        eng._playing = True
        first = fake.streams[0]
        assert first.device == 0

        fake.plug_bluetooth()      # 用户刚连上蓝牙音箱（系统默认也跟着换了）
        assert eng.refresh_devices() is True

        assert first.closed, "重新枚举之前必须先关流（否则 terminate 会把流弄坏）"
        assert fake.calls == ["terminate", "initialize"]
        assert len(fake.streams) == 2, "流应该在新设备上重开一条"
        assert fake.streams[1].device == 1, "新流要落在重新枚举后的系统默认（蓝牙）上"
        assert eng.is_playing, "刷新设备不该把正在放的音乐停掉"
    finally:
        eng.shutdown()


def test_engine_refresh_devices_without_track_only_rescans(monkeypatch):
    """什么都没载入时：只重新枚举，不开流（别凭空造一条流出来）。"""
    fake = FakeSD()
    monkeypatch.setattr(engine_mod, "sd", fake)
    eng = engine_mod.AudioEngine()
    try:
        assert eng.refresh_devices() is True
        assert fake.calls == ["terminate", "initialize"]
        assert fake.streams == []
    finally:
        eng.shutdown()


# ------------------------------------------------------------ 设置窗口那颗按钮
@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication

    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def test_settings_refresh_button_rescans_through_the_engine(app, tmp_path):
    """「刷新设备」必须真的重新枚举，而不是只再查一次（旧设备表的）快照。"""
    from symmix.config import Config
    from symmix.ui.settings_dialog import SettingsDialog

    calls: list[str] = []
    cfg = Config(str(tmp_path / "config.json"))
    dialog = SettingsDialog(cfg, None, on_rescan=lambda: calls.append("rescan"))
    try:
        dialog.audio.refresh_btn.click()
        assert calls == ["rescan"], "点「刷新设备」没有走引擎那条重新枚举的路"
    finally:
        dialog.deleteLater()
