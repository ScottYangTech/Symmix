"""后台 QThread 的登记 / 礼貌停机 / 兜底硬退出（T44）。

**为什么需要这个模块**：`QThread` 对象在 `run()` 还没返回时被析构，Qt 不是抛异常，
而是直接 `abort()` —— 进程当场消失（Windows 退出码 `0xC0000409`），`try/except`
拦不住，用户看到的是"程序刚打开就崩了"。曲库可能有几万个文件，启动扫描要跑几十秒
甚至几分钟，这段时间里点关闭就会踩到。三步：

1. `track()`：每个后台 QThread 创建时登记（结束时在下一次调用里被摘掉）；
2. `request_stop()` / `wait_all()`：先 `requestInterruption()` 请它收手（各线程在自己
   的循环里查 `isInterruptionRequested` —— 见 `scanner._walk_files` /
   `library.build_tracks` / `tagfix.*`），再给**一个总的**等待预算；
3. `exit_hard()`：真停不下来（网络盘卡在单次 `scandir`、第三方库不响应中断）时
   直接 `os._exit()`，绕开 Qt 的析构。此刻配置、曲库缓存早就在 `closeEvent` / 扫描线程
   里落盘了，扫描本身是只读的，硬退出不会损坏任何数据 —— 比"崩溃"好得多。

注意：`wait_all()` 由**界面线程**在关闭时调用，会阻塞（最多到超时），这是有意的：
窗口已经在关了，宁可卡 1.5 秒也不要留下一个会 abort 的线程。
"""
from __future__ import annotations

import os
import sys
import time

_LIVE: list = []


def track(thread) -> None:
    """登记一个后台线程（在它的 `__init__` 里调一次即可）。"""
    _LIVE.append(thread)


def _is_running(thread) -> bool:
    try:
        return bool(thread.isRunning())
    except RuntimeError:
        # C++ 对象已经被 deleteLater 回收了，当作已停止
        return False


def running() -> list:
    """还活着的后台线程（顺手把已经结束的从登记表里摘掉，免得一直持有引用）。"""
    _LIVE[:] = [t for t in _LIVE if _is_running(t)]
    return list(_LIVE)


def request_stop() -> None:
    """请所有后台线程收手（它们各自在循环里查 isInterruptionRequested）。"""
    for thread in running():
        try:
            thread.requestInterruption()
        except RuntimeError:
            continue


def wait_all(timeout_ms: int = 1500) -> bool:
    """请所有线程停下并等待；返回是否全部停稳（True = 可以安全地正常退出）。

    超时是**总共**的预算，不是每个线程各算一份 —— 十个线程各等 1.5 秒就是 15 秒。
    """
    request_stop()
    end = time.monotonic() + max(0, int(timeout_ms)) / 1000.0
    for thread in running():
        left = end - time.monotonic()
        if left <= 0:
            break
        try:
            thread.wait(int(left * 1000))
        except RuntimeError:
            continue
    return not running()


def exit_hard(code: int = 0) -> None:
    """跳过 Qt / 解释器收尾直接结束进程（只在还有线程没停稳时用）。

    不这么做的话，正常 `return` 之后解释器会去析构那些还在跑的 `QThread`，
    Qt 直接 abort —— 用户看到"程序崩溃"。这里先把输出刷干净，再 `os._exit()`。
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is not None:
                stream.flush()
        except Exception:
            pass
    os._exit(int(code))
