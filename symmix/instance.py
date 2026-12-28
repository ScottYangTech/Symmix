"""单实例互斥：**同一份程序目录只允许跑一个 Symmix**。

为什么非要有（这是\"发版前的必备件\"）：`config.json` 是整窗口内存快照写回去的
（原子写只保证\"不会写成半截文件\"，不保证\"两个窗口的改动都会留下\"）。开两个窗口时：

* A 窗口里刚加的目录、刚改的配色 → 被 B 窗口 900 ms 后的一次落盘整份盖掉；
* 用户在 A 里删了一首歌，B 的列表里那首还在，点下去就是\"文件不见了\"。

用户根本不会想到\"是我开了两个\"。所以第二个实例直接退出并说明原因 ——
**不是崩溃、不是拒绝服务**，是\"你已经在用了，去任务栏找它\"。

为什么要带程序目录的哈希，而不是一个写死的 `Symmix`：`config.json` 是**按文件夹**
各存一份的（便携软件，拷走就能用）。两个不同文件夹里的 Symmix 互不影响，
把它们也拦下来等于\"我明明装了两份，却只能开一份\"。所以互斥名字 = 目录指纹。

为什么要 `Local\\` 前缀而不是 `Global\\`：`Global` 需要额外权限、还会跨用户会话
（同一台机器上另一个 Windows 用户开着，你自己就开不了），而 `Local` 只在本会话内
生效 —— 正合\"这台机器上我这个账户开了一份\"的语义。

`SYMMIX_ALLOW_MULTI=1` 可以放行（自动化测试 / 开发者同时开几个版本对比时用）。
"""
from __future__ import annotations

import hashlib
import os
import sys

ENV_ALLOW_MULTI = "SYMMIX_ALLOW_MULTI"
_MUTEX_PREFIX = "Local\\Symmix-"
_ERROR_ALREADY_EXISTS = 183        # ERROR_ALREADY_EXISTS

_handle = None                     # 拿到的互斥体句柄：只要进程活着就不能关


def mutex_name(app_dir: str | None = None) -> str:
    """这一份程序目录对应的互斥体名字（稳定、可复现、不带路径本身）。"""
    if app_dir is None:
        from .config import APP_DIR

        app_dir = APP_DIR
    base = os.path.normcase(os.path.abspath(app_dir))
    digest = hashlib.sha1(base.encode("utf-8", "replace")).hexdigest()[:16]
    return _MUTEX_PREFIX + digest


def acquire(name: str | None = None) -> bool:
    """尝试成为\"唯一那个实例\"。返回 True = 可以继续启动。

    宁可放行也不许拦住启动：拿不到句柄、系统调用失败、非 Windows 平台
    一律返回 True —— 互斥是\"防误操作\"的便利功能，不能变成\"程序打不开\"。
    """
    global _handle
    if _handle is not None:
        return True                        # 本次进程已经拿到了
    if os.environ.get(ENV_ALLOW_MULTI) == "1":
        return True
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL

        handle = kernel32.CreateMutexW(None, False, name or mutex_name())
        err = ctypes.get_last_error()
        if not handle:
            return True                    # 连句柄都没拿到：别拦用户
        if err == _ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(handle)   # 别人已经开着：把自己这个句柄还回去
            return False
        _handle = handle
        return True
    except Exception:                      # noqa: BLE001 - 互斥失败不该拦住启动
        return True


def running_elsewhere(name: str | None = None) -> bool:
    """只查询、不占用：\"现在是不是已经有一个在跑\"（提示文案 / 测试用）。

    实现就是 acquire 后立刻 release —— 注意它**会占一瞬**，别在启动路径上调，
    启动路径用 `acquire()`。
    """
    if _handle is not None:
        return True
    if not acquire(name):
        return False
    release()
    return False


def release() -> None:
    """放开互斥体（正常使用不必调：进程退出时系统会自动回收）。"""
    global _handle
    handle, _handle = _handle, None
    if handle is None:
        return
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        kernel32.CloseHandle(handle)
    except Exception:                      # noqa: BLE001
        pass
