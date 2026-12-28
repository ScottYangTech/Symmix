"""音频输出设备：枚举、解析、友好名称。

为什么需要这个模块（真实踩过的坑，见 TROUBLESHOOTING T20）：
sounddevice 不传 ``device=`` 时用的是 PortAudio 的**默认输出设备**，而这个默认值是
在**创建流的那一刻**定下来的；已经打开的流不会因为 Windows 换了默认输出就自动搬家。
程序为了切歌流畅又特意复用同一条流 —— 于是「Windows 里把声音切到蓝牙音箱」之后，
播放器仍旧往旧声卡推数据，声音还留在电脑喇叭里。

所以设备必须能被显式选中，而且：
* 记**名字**不记索引（插拔设备后 PortAudio 的索引会整体偏移）；
* 同一台设备在 MME / DirectSound / WASAPI 下会各出现一次，用「主机 API|设备名」区分；
* 蓝牙刚连上时 PortAudio 未必立刻看得到，界面要有「刷新」。

本模块只做枚举与匹配（无 UI、无全局状态），方便单测。
"""
from __future__ import annotations

import sys

FOLLOW_DEFAULT = ""      # 配置里存空串 = 跟随系统默认输出设备

# 主机 API 优先级：WASAPI 是 Windows 的现代接口，延迟低且和系统音量联动；
# DirectSound 居中；MME 兼容性最好但延迟高（100 ms 起）；WDM-KS 设备名常带空括号，放最后。
HOSTAPI_RANK = {
    "Windows WASAPI": 0,
    "Windows DirectSound": 1,
    "MME": 2,
    "Windows WDM-KS": 3,
}

# MME 下的这两个是“伪设备”：声音映射器 = 当前默认设备，主声音驱动程序 = 系统首选设备。
# 选它们等于又回到“跟随默认”，在设备列表里只会让用户困惑。
_VIRTUAL_NAMES = ("声音映射器", "主声音驱动程序", "Sound Mapper", "Primary Sound Driver")

# WDM-KS 是内核流接口：同一块声卡会以 "Speakers 1/2"、"房间扬声器 ()" 之类的名字
# 重复出现，而且常常独占打不开。默认不展示，只有在别的接口一个设备都列不出来时才用。
_HIDDEN_HOSTAPIS = ("Windows WDM-KS",)


# 用来区分“没传 sd”和“明确没有 sounddevice”（后者返回空结果，不抛异常）
_UNSET = object()


def _import_sd():
    try:
        import sounddevice as sd
    except Exception:  # pragma: no cover - 依赖缺失时由 engine 给出中文提示
        return None
    return sd


def _rank(hostapi: str) -> int:
    return HOSTAPI_RANK.get(hostapi, len(HOSTAPI_RANK))


def _is_virtual(name: str) -> bool:
    return any(mark in name for mark in _VIRTUAL_NAMES)


def _parse(spec: str | None) -> tuple[str, str]:
    """把 ``"主机API|设备名"`` 拆成 (主机API, 设备名)；不带 ``|`` 时只看设备名。"""
    text = str(spec or "").strip()
    if not text:
        return "", ""
    if "|" in text:
        hostapi, name = text.split("|", 1)
        return hostapi.strip(), name.strip()
    return "", text


def spec(hostapi: str, name: str) -> str:
    """配置里存的设备标识：带主机 API，避免同名设备（MME/WASAPI）分不清。"""
    return f"{hostapi}|{name}" if hostapi else name


def spec_label(spec_text: str | None) -> str:
    """把设备标识变成给人看的名字（配置为空时是「系统默认设备」）。"""
    hostapi, name = _parse(spec_text)
    if not name:
        return "系统默认设备"
    return name


def outputs(sd=_UNSET) -> list[dict]:
    """列出所有**可以播放**的设备，按主机 API 优先级排序。

    每项：``{"spec": 配置标识, "name": 设备名, "hostapi": 主机API, "index": 当前索引}``。
    """
    sd = _import_sd() if sd is _UNSET else sd
    if sd is None:
        return []
    try:
        devices = sd.query_devices()
        hostapis = sd.query_hostapis()
    except Exception:  # pragma: no cover - 设备子系统异常时当作“没有设备”
        return []

    items: list[dict] = []
    for index, dev in enumerate(devices):
        try:
            if int(dev.get("max_output_channels") or 0) <= 0:
                continue
            name = str(dev.get("name") or "").strip()
            hostapi_index = int(dev.get("hostapi") or 0)
            hostapi = str(hostapis[hostapi_index].get("name") or "")
        except (TypeError, ValueError, KeyError, IndexError):
            continue
        if not name or _is_virtual(name):
            continue
        items.append(
            {
                "spec": spec(hostapi, name),
                "name": name,
                "hostapi": hostapi,
                "index": index,
                "rank": _rank(hostapi),
            }
        )
    items.sort(key=lambda d: (d["rank"], d["name"], d["index"]))
    if any(d["hostapi"] not in _HIDDEN_HOSTAPIS for d in items):
        items = [d for d in items if d["hostapi"] not in _HIDDEN_HOSTAPIS]
    return items


def rescan(sd=_UNSET) -> bool:
    """让 PortAudio **重新枚举**设备（蓝牙音箱刚连上时必须重来一次，见 T77）。

    为什么"再调一次 `query_devices()`"没用：设备表是 `Pa_Initialize()` 那一刻的
    **快照**，之后系统里多出来 / 断开一台设备，PortAudio 都不会自己更新；
    sounddevice 也只在第一次用到时初始化一次。用户报的就是这个：蓝牙已经能出声了，
    点「刷新设备」却还是刷不到它，**退出重开程序**才看得见 —— 因为重开等于重新
    `Pa_Initialize()`。

    唯一可靠的重来方式是 `Pa_Terminate()` -> `Pa_Initialize()`
    （sounddevice 里是私有的 `_terminate()` / `_initialize()`，0.5.x 稳定存在；
    没有这两个方法的老版本 / 假实现就老实返回 False，别硬来）。

    **流还开着的时候不许调**：terminate 会连带作废正在用的那条流，而流只许在
    创建它的线程里关 / 开（不变量 1）。`AudioEngine.refresh_devices()` 会在音频线程里
    先关流、做完这里再按原设备设置重开。
    """
    sd = _import_sd() if sd is _UNSET else sd
    if sd is None:
        return False
    terminate = getattr(sd, "_terminate", None)
    initialize = getattr(sd, "_initialize", None)
    if not (callable(terminate) and callable(initialize)):
        return False
    try:
        terminate()
        initialize()
    except Exception:   # pragma: no cover - 设备子系统异常时保持现状
        return False
    return True


def system_default_output_id() -> str:
    """Windows 当前默认播放设备的端点 ID（空串 = 取不到 / 非 Windows，T138）。

    为什么不问 `sd.default.device`：PortAudio 的设备表与默认索引都来自
    `Pa_Initialize()` 那一刻的快照。外放时插上耳机（或蓝牙刚连上）之后，Windows
    已经把默认输出切到新设备，PortAudio 却仍指着旧索引 —— 这就是「插耳机好几分钟
    都不自动切过去」的根因（T77 的同一个快照，只是那次靠用户手点「刷新设备」）。
    这里走 Windows Core Audio 的 `IMMDeviceEnumerator::GetDefaultAudioEndpoint`，
    每次问到的都是**此刻**的系统默认端点；它只当「该重新枚举了」的哨兵，不参与
    选设备：真正落到哪一台仍由重新枚举后的 PortAudio 默认索引决定。

    任何失败（非 Windows、COM 起不来、没有默认设备）都只返回空串，绝不抛异常。
    """
    if sys.platform != "win32":
        return ""
    try:
        import ctypes
        import uuid
        from ctypes import wintypes

        class _GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        def _guid(text: str):
            value = uuid.UUID(text)
            item = _GUID()
            item.Data1, item.Data2, item.Data3 = value.fields[0], value.fields[1], value.fields[2]
            for index, byte in enumerate(value.bytes[8:]):
                item.Data4[index] = byte
            return item

        ole32 = ctypes.windll.ole32
        ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        ole32.CoInitializeEx.restype = ctypes.c_long
        ole32.CoUninitialize.argtypes = []
        ole32.CoUninitialize.restype = None
        ole32.CoCreateInstance.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD,
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
        ]
        ole32.CoCreateInstance.restype = ctypes.c_long
        ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole32.CoTaskMemFree.restype = None

        def _method(ptr, index: int, restype, *argtypes):  # noqa: ANN001
            obj = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p))
            table = ctypes.cast(obj.contents, ctypes.POINTER(ctypes.c_void_p))
            proto = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
            return proto(table[index])

        # COINIT_APARTMENTTHREADED：音频线程 / 主线程都可能已经初始化过 COM
        # （此时返回 S_FALSE 或 RPC_E_CHANGED_MODE），只要成功就配对 CoUninitialize。
        hr = ole32.CoInitializeEx(None, 0x0)
        initialized = hr in (0, 1)
        try:
            clsid = _guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")  # CLSID_MMDeviceEnumerator
            iid = _guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")    # IID_IMMDeviceEnumerator
            enumerator = ctypes.c_void_p()
            hr = ole32.CoCreateInstance(
                ctypes.byref(clsid), None, 0x17, ctypes.byref(iid), ctypes.byref(enumerator)
            )
            if hr != 0 or not enumerator.value:
                return ""
            device = ctypes.c_void_p()
            try:
                # IMMDeviceEnumerator::GetDefaultAudioEndpoint(eRender=0, eConsole=0, &dev)
                get_default = _method(
                    enumerator, 4, ctypes.c_long, ctypes.c_int, ctypes.c_int,
                    ctypes.POINTER(ctypes.c_void_p),
                )
                if get_default(enumerator, 0, 0, ctypes.byref(device)) != 0 or not device.value:
                    return ""
                try:
                    # IMMDevice::GetId（IUnknown 3 个方法之后：Activate / OpenPropertyStore / GetId）
                    get_id = _method(
                        device, 5, ctypes.c_long, ctypes.POINTER(ctypes.c_wchar_p)
                    )
                    raw = ctypes.c_wchar_p()
                    if get_id(device, ctypes.byref(raw)) != 0 or not raw.value:
                        return ""
                    try:
                        return str(raw.value)
                    finally:
                        ole32.CoTaskMemFree(ctypes.cast(raw, ctypes.c_void_p))
                finally:
                    _method(device, 2, ctypes.c_ulong)(device)
            finally:
                _method(enumerator, 2, ctypes.c_ulong)(enumerator)
        finally:
            if initialized:
                ole32.CoUninitialize()
    except Exception:   # pragma: no cover - 探测失败只当“不知道”，绝不拖垮播放
        return ""


def default_output(sd=_UNSET) -> int | None:
    """PortAudio 现在的默认输出设备索引；没有可用设备时返回 None。"""
    sd = _import_sd() if sd is _UNSET else sd
    if sd is None:
        return None
    try:
        pair = sd.default.device
        index = int(pair[1])
    except Exception:  # pragma: no cover - 没有默认设备 / 平台差异
        return None
    return index if index >= 0 else None


def name_at(index: int | None, sd=_UNSET) -> str:
    """某个索引**现在**对应的设备名（空串 = 索引无效 / 取不到）。

    为什么不能只比索引：重新枚举（`rescan()`）之后设备表整体前移，"蓝牙音箱原来的索引"
    会落到扬声器头上 —— 只比索引会得出"设备没变"的错误结论，声音就永远留在死设备上（T79）。
    """
    if index is None:
        return ""
    sd = _import_sd() if sd is _UNSET else sd
    if sd is None:
        return ""
    try:
        return str(sd.query_devices()[int(index)].get("name") or "").strip()
    except Exception:   # 索引越界 / 设备表不可用：当作"不知道"
        return ""


def siblings(spec_text: str | None, sd=_UNSET) -> list[int]:
    """同一台物理设备在**其它主机 API** 下的索引（按优先级）。

    为什么要它：Windows WASAPI 是共享模式，只接受设备自己的混音采样率（常见 48 kHz），
    用户选中的音箱在 44.1 kHz 的歌上会报 `Invalid sample rate`；而同一台音箱在
    DirectSound / MME 下能自动重采样、照常出声。所以"打不开就换个接口再试"，
    而不是直接退回系统默认——那会把声音送到用户没选的设备上。
    """
    sd = _import_sd() if sd is _UNSET else sd
    if sd is None:
        return []
    hostapi, name = _parse(spec_text)
    if not name:
        return []
    result = []
    for item in outputs(sd):
        if item["name"] != name or item["hostapi"] == hostapi:
            continue
        result.append(int(item["index"]))
    return result


def resolve(spec_text: str | None, sd=_UNSET) -> tuple[int | None, str]:
    """把配置里的设备标识解析成**当前**的设备索引。

    返回 ``(索引, 提示)``：提示为空表示一切正常；设备没找到时会回退到系统默认设备，
    并给出一句中文说明（由界面展示，避免“选了没生效”这种沉默失败）。
    """
    sd = _import_sd() if sd is _UNSET else sd
    if sd is None:
        return None, ""
    hostapi, name = _parse(spec_text)
    if not name:
        return default_output(sd), ""

    items = outputs(sd)
    same_name = [d for d in items if d["name"] == name]
    if hostapi:
        same_name = [d for d in same_name if d["hostapi"] == hostapi] or same_name
    if same_name:
        return int(same_name[0]["index"]), ""
    return default_output(sd), (
        f"找不到音频输出设备「{name}」，已改用系统默认设备。"
        "（设备可能已经断开；在设置里点「刷新」重新选择即可。）"
    )
