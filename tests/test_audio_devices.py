"""音频输出设备的枚举与解析（对应「蓝牙音箱连上了但声音还在电脑里」那个坑）。

这里不碰真实声卡：用一只假的 sounddevice 对象喂数据，测试只关心
「列出来的设备对不对」和「配置里的名字能不能解析成当前索引」。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix import audio_devices  # noqa: E402


class _Default:
    """假的 sd.default：只有 .device 这一个属性被用到。"""

    def __init__(self, pair) -> None:
        self.device = pair


class FakeSD:
    """假的 sounddevice：设备表 + 主机 API 表 + 默认设备。"""

    def __init__(self, devices, hostapis, default=(0, 0)) -> None:
        self._devices = devices
        self._hostapis = hostapis
        self.default = _Default(list(default))

    def query_devices(self):
        return self._devices

    def query_hostapis(self):
        return self._hostapis


HOSTAPIS = [
    {"name": "MME"},
    {"name": "Windows DirectSound"},
    {"name": "Windows WASAPI"},
]

DEVICES = [
    # MME
    {"name": "Microsoft 声音映射器 - Input", "hostapi": 0, "max_output_channels": 0},
    {"name": "麦克风阵列", "hostapi": 0, "max_output_channels": 0},
    {"name": "Microsoft 声音映射器 - Output", "hostapi": 0, "max_output_channels": 2},
    {"name": "扬声器 (Bose Mini SoundLink)", "hostapi": 0, "max_output_channels": 2},
    {"name": "扬声器 (Realtek(R) Audio)", "hostapi": 0, "max_output_channels": 2},
    # DirectSound
    {"name": "主声音驱动程序", "hostapi": 1, "max_output_channels": 2},
    {"name": "扬声器 (Bose Mini SoundLink)", "hostapi": 1, "max_output_channels": 2},
    # WASAPI
    {"name": "扬声器 (Realtek(R) Audio)", "hostapi": 2, "max_output_channels": 2},
    {"name": "扬声器 (Bose Mini SoundLink)", "hostapi": 2, "max_output_channels": 2},
]


def fake_sd() -> FakeSD:
    # 假装的“系统默认输出”= 索引 7（Realtek / WASAPI），和蓝牙音箱（索引 8）刻意区分开，
    # 这样“设备找不到时退回默认”才有区分度。
    return FakeSD(DEVICES, HOSTAPIS, default=(1, 7))


# ---------------------------------------------------------------- 枚举
def test_outputs_only_lists_playable_devices():
    items = audio_devices.outputs(fake_sd())
    names = [item["name"] for item in items]
    # 只有输入通道的麦克风、MME 的两个“伪设备”都不该出现
    assert "麦克风阵列" not in names
    assert "Microsoft 声音映射器 - Output" not in names
    assert "主声音驱动程序" not in names
    # 一块声卡在三个主机 API 下各算一个可选设备
    assert names.count("扬声器 (Bose Mini SoundLink)") == 3


def test_outputs_prefers_wasapi_then_directsound_then_mme():
    items = audio_devices.outputs(fake_sd())
    wasapi = [i for i in items if i["hostapi"] == "Windows WASAPI"]
    ds = [i for i in items if i["hostapi"] == "Windows DirectSound"]
    mme = [i for i in items if i["hostapi"] == "MME"]
    assert items.index(wasapi[0]) < items.index(ds[0]) < items.index(mme[0])


def test_outputs_hides_wdm_ks_duplicates():
    hostapis = HOSTAPIS + [{"name": "Windows WDM-KS"}]
    devices = DEVICES + [
        {"name": "Speakers 1 (Realtek HD Audio output with SST)", "hostapi": 3,
         "max_output_channels": 2},
        {"name": "房间扬声器 ()", "hostapi": 3, "max_output_channels": 2},
    ]
    items = audio_devices.outputs(FakeSD(devices, hostapis))
    assert items, "不该把设备列表清空"
    assert all(i["hostapi"] != "Windows WDM-KS" for i in items)


def test_outputs_keeps_wdm_ks_when_it_is_the_only_choice():
    hostapis = [{"name": "Windows WDM-KS"}]
    devices = [{"name": "Speakers 1 (Realtek HD Audio output with SST)", "hostapi": 0,
                "max_output_channels": 2}]
    items = audio_devices.outputs(FakeSD(devices, hostapis))
    assert len(items) == 1
    assert items[0]["hostapi"] == "Windows WDM-KS"


# ---------------------------------------------------------------- 解析
def test_follow_default_resolves_to_system_default():
    index, problem = audio_devices.resolve(audio_devices.FOLLOW_DEFAULT, fake_sd())
    assert (index, problem) == (7, "")


def test_resolve_exact_device_by_hostapi_and_name():
    spec = audio_devices.spec("Windows WASAPI", "扬声器 (Bose Mini SoundLink)")
    index, problem = audio_devices.resolve(spec, fake_sd())
    assert (index, problem) == (8, "")   # DEVICES 里 WASAPI + Bose 的索引


def test_resolve_matches_name_only_when_hostapi_missing():
    # 老配置 / 手写配置里可能只有设备名：取优先级最高的那个（WASAPI）
    index, problem = audio_devices.resolve("扬声器 (Bose Mini SoundLink)", fake_sd())
    assert (index, problem) == (8, "")


def test_resolve_falls_back_to_default_with_readable_hint():
    spec = audio_devices.spec("Windows WASAPI", "已经被拔掉的耳机")
    index, problem = audio_devices.resolve(spec, fake_sd())
    assert index == 7                      # 退回系统默认设备
    assert "已经被拔掉的耳机" in problem    # 提示里点名是哪台设备
    assert "系统默认" in problem


def test_siblings_lists_same_speaker_on_other_hostapis():
    """同一台音箱在其它接口下的索引：WASAPI 不认采样率时可以改走 MME，而不是换设备。"""
    spec_wasapi = audio_devices.spec("Windows WASAPI", "扬声器 (Bose Mini SoundLink)")
    assert audio_devices.siblings(spec_wasapi, fake_sd()) == [6, 3]   # 先 DirectSound，再 MME
    assert audio_devices.siblings(audio_devices.FOLLOW_DEFAULT, fake_sd()) == []


def test_spec_label_is_human_readable():
    assert audio_devices.spec_label("Windows WASAPI|扬声器 (Bose Mini SoundLink)") == (
        "扬声器 (Bose Mini SoundLink)"
    )
    assert audio_devices.spec_label("") == "系统默认设备"


def test_missing_sounddevice_is_not_fatal():
    # 依赖缺失时不要抛异常：返回空列表 + 保留默认设备（None）
    assert audio_devices.outputs(None) == []
    assert audio_devices.resolve("", None) == (None, "")
