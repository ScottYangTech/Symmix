"""本机硬件探测（CPU / GPU）：给「设置 → 歌词」挑识别设备用。

这一层是**纯标准库**、不 import Qt / 不读配置、不联网，也不做任何耗时操作：
一次探测只读注册表、调两个 Win32 查询，外加（有 NVIDIA 驱动时）跑一次
`nvidia-smi.exe --query-gpu`（通常几十毫秒，结果会缓存）。

为什么单独放一层：界面要先把「我这儿有什么」摆给用户看，再让他选 CPU / GPU；
GPU 加速只认 whisper.cpp 的 CUDA 后端（NVIDIA 显卡 + 驱动里的 `nvcuda.dll`），
所以这里探测的是**能不能真的用 CUDA**，不是"有没有一块亮机卡"。
"""
from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess

DEVICE_CPU = "cpu"
DEVICE_GPU = "gpu"
DEVICES = (DEVICE_CPU, DEVICE_GPU)

# 探测结果缓存：设置页 / 主窗口都问同一份，别每切一首歌都去起一次 nvidia-smi。
_CACHE: dict | None = None
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def normalize_device(value) -> str:
    """配置里的设备名只认 `cpu` / `gpu`，其余（空 / 拼错 / 非字符串）一律回 `cpu`。"""
    text = str(value or "").strip().lower()
    return DEVICE_GPU if text == DEVICE_GPU else DEVICE_CPU


def _registry_cpu() -> tuple[str, int]:
    """注册表里的 CPU 型号与标称频率（MHz）；非 Windows / 读不到就退回 platform。"""
    name, mhz = "", 0
    if os.name == "nt":
        try:
            import winreg  # noqa: PLC0415 - 只在 Windows 上存在

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                try:
                    raw, _kind = winreg.QueryValueEx(key, "ProcessorNameString")
                    name = str(raw or "").strip()
                except OSError:
                    pass
                try:
                    raw, _kind = winreg.QueryValueEx(key, "~MHz")
                    mhz = int(raw or 0)
                except (OSError, TypeError, ValueError):
                    mhz = 0
        except Exception:                    # noqa: BLE001 - 注册表读不了不该让程序起不来
            pass
    if not name:
        name = str(platform.processor() or "").strip() or "Unknown CPU"
    return name, mhz


def _physical_cores() -> int:
    """物理核心数（Windows：`GetLogicalProcessorInformationEx`）；失手就退回逻辑核数。"""
    logical = int(os.cpu_count() or 0)
    if os.name != "nt":
        return logical
    try:
        kernel32 = ctypes.windll.kernel32
        relation_processor_core = 0
        length = ctypes.c_ulong(0)
        kernel32.GetLogicalProcessorInformationEx(
            relation_processor_core, None, ctypes.byref(length)
        )
        if not length.value:
            return logical
        buffer = ctypes.create_string_buffer(length.value)
        ok = kernel32.GetLogicalProcessorInformationEx(
            relation_processor_core, buffer, ctypes.byref(length)
        )
        if not ok:
            return logical
        raw = bytes(buffer[: length.value])
        count, offset = 0, 0
        while offset + 8 <= len(raw):
            relationship = int.from_bytes(raw[offset: offset + 4], "little")
            record_size = int.from_bytes(raw[offset + 4: offset + 8], "little")
            if record_size <= 0:
                break
            if relationship == relation_processor_core:
                count += 1
            offset += record_size
        return count or logical
    except Exception:                        # noqa: BLE001
        return logical


def _total_memory_mb() -> int:
    """物理内存总量（MB）；非 Windows / 查询失败返回 0。"""
    if os.name != "nt":
        return 0
    try:
        class _MemoryStatusEx(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = _MemoryStatusEx()
        status.dwLength = ctypes.sizeof(_MemoryStatusEx)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return 0
        return int(status.ullTotalPhys // (1024 * 1024))
    except Exception:                        # noqa: BLE001
        return 0


def _run_nvidia_smi() -> str:
    """跑一次 `nvidia-smi --query-gpu=name,memory.total,driver_version`；没有就回空串。"""
    exe = shutil.which("nvidia-smi")
    if not exe and os.name == "nt":
        candidates = [
            os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvidia-smi.exe"),
            os.path.join(
                os.environ.get("ProgramFiles", r"C:\Program Files"),
                "NVIDIA Corporation", "NVSMI", "nvidia-smi.exe",
            ),
        ]
        exe = next((path for path in candidates if os.path.isfile(path)), "")
    if not exe:
        return ""
    try:
        result = subprocess.run(
            [exe, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=4,
            creationflags=_NO_WINDOW,
        )
    except Exception:                        # noqa: BLE001
        return ""
    return result.stdout if result.returncode == 0 else ""


def parse_nvidia_smi(text: str) -> list[dict]:
    """`nvidia-smi` 的 CSV 输出 → `[{name, memory_mb, driver}]`（纯函数，方便单测）。"""
    out: list[dict] = []
    for raw in str(text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split(",")]
        if not parts or not parts[0]:
            continue
        try:
            memory_mb = int(float(parts[1])) if len(parts) > 1 and parts[1] else 0
        except (TypeError, ValueError):
            memory_mb = 0
        driver = parts[2] if len(parts) > 2 else ""
        out.append({
            "name": parts[0],
            "memory_mb": memory_mb,
            "driver": driver,
            "cuda": True,
        })
    return out


def _display_adapters() -> list[str]:
    """注册表里全部显示适配器名字（含核显）：给用户看的"本机有什么"，不参与选项。"""
    if os.name != "nt":
        return []
    names: list[str] = []
    try:
        import winreg  # noqa: PLC0415

        base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as root:
            index = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, index)
                except OSError:
                    break
                index += 1
                if not sub.isdigit():
                    continue
                try:
                    with winreg.OpenKey(root, sub) as key:
                        desc, _kind = winreg.QueryValueEx(key, "DriverDesc")
                except OSError:
                    continue
                name = str(desc or "").strip()
                if name and name not in names:
                    names.append(name)
    except Exception:                        # noqa: BLE001
        return []
    return names


def _cuda_driver_present() -> bool:
    """驱动里有没有 `nvcuda.dll` —— CUDA 版 whisper-cli 用它访问显卡。"""
    if os.name != "nt":
        return False
    root = os.environ.get("SystemRoot", r"C:\Windows")
    if os.path.isfile(os.path.join(root, "System32", "nvcuda.dll")):
        return True
    windir = os.environ.get("WINDIR", root)
    return os.path.isfile(os.path.join(windir, "System32", "nvcuda.dll"))


def _gpus(adapters: list[str]) -> list[dict]:
    """能用于 CUDA 加速的 NVIDIA GPU 列表。"""
    gpus = parse_nvidia_smi(_run_nvidia_smi())
    if gpus:
        return gpus
    if not _cuda_driver_present():
        return []
    # nvidia-smi 不在 PATH（少见）但驱动在：按注册表里认得出的 NVIDIA 适配器兜底。
    for name in adapters:
        if "nvidia" in name.lower():
            return [{"name": name, "memory_mb": 0, "driver": "", "cuda": True}]
    return []


def detect(*, refresh: bool = False) -> dict:
    """探测本机 CPU / GPU，返回：`{cpu, gpus, adapters, gpu_available}`。

    `cpu`：`{name, physical, logical, mhz, memory_mb}`
    `gpus`：CUDA 可用的 NVIDIA 显卡（`name` / `memory_mb` / `driver` / `cuda`）
    `adapters`：注册表里全部显示适配器名字（含核显，仅用于展示）
    """
    global _CACHE
    if _CACHE is not None and not refresh:
        return dict(_CACHE)
    name, mhz = _registry_cpu()
    adapters = _display_adapters()
    gpus = _gpus(adapters)
    info = {
        "cpu": {
            "name": name,
            "physical": int(_physical_cores()),
            "logical": int(os.cpu_count() or 0),
            "mhz": int(mhz),
            "memory_mb": int(_total_memory_mb()),
        },
        "gpus": gpus,
        "adapters": adapters,
        "gpu_available": bool(gpus),
    }
    _CACHE = dict(info)
    return dict(info)


def reset_cache() -> None:
    """清掉探测缓存（只在测试 / 手动刷新时用）。"""
    global _CACHE
    _CACHE = None


def gpu_available() -> bool:
    """本机有没有可用于本机识别的 NVIDIA GPU（带缓存）。"""
    return bool(detect().get("gpu_available"))
