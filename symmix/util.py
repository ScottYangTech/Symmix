"""通用小工具：时间格式化等。"""
from __future__ import annotations

import os
import subprocess


def format_time(seconds: float | None) -> str:
    """把秒格式化成 m:ss / h:mm:ss。"""
    if seconds is None or seconds < 0:
        return "--:--"
    seconds = int(round(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def ellipsize(text: str, limit: int = 60) -> str:
    text = text or ""
    return text if len(text) <= limit else text[: limit - 1] + "…"


def size_text(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def basename(path: str) -> str:
    return os.path.basename(path)


def headless() -> bool:
    """是否处于无界面环境（离屏渲染 / 自动化测试）：此时不应弹模态对话框。"""
    return (
        os.environ.get("QT_QPA_PLATFORM", "") == "offscreen"
        or os.environ.get("SYMMIX_HEADLESS") == "1"
    )


def explorer_select_command(path: str) -> str:
    """`explorer /select,<path>` 的完整命令行（抽出来是为了能单测，见 T33）。

    引号**只能包住路径**：`/select,` 必须留在引号外面。
    踩过的坑：用 `Popen(["explorer", f"/select,{path}"])` 时 Python 会把整个参数
    当成一个含空格的 token 加引号，变成 `"explorer" "/select,C:\\a b\\x.mp3"`；
    explorer 认不出被引号包住的开关，于是**打开「文档」而不是目标目录** ——
    用户看到的就是"跳转后的路径不对"。
    """
    return f'explorer /select,"{path}"'


def _shell_open_and_select(path: str) -> bool:
    """用 Shell 的 `SHOpenFolderAndSelectItems` 打开目录并**把这一项选中**（T105）。

    为什么不再只靠 `explorer /select,<path>`：那条命令行交出去以后，是**已经在跑的
    那个 explorer 进程**去处理它 —— 它正忙、或者那个文件夹本来就开着的时候，经常
    只把窗口拉到前面而**不选中**那一行（用户报的现象："打开目录以后文件没有被高亮，
    还得自己在一千多首里找"）。这个 Shell API 是官方做法：窗口打开、目标那一行
    高亮、已有的窗口就复用，不再往任务栏里堆第二个窗口。

    实测（1024 帧缓冲、44.1 kHz 下边放边调）：首次 ~150 ms（要加载 shell 扩展），
    之后 ~12 ms；ctypes 调用期间**放开 GIL**，采样线程的最大空档 3.5 ms，
    音频回调一次欠载都没有 —— 所以放在界面线程里调是安全的。

    任何异常都返回 False（非 Windows、COM 起不来、路径解析不出来）：
    调用方会退回 `explorer /select` 那条老路，绝不能因为"高亮"把打开目录弄坏。
    """
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        ole32 = ctypes.WinDLL("ole32")
        shell32 = ctypes.WinDLL("shell32")
        ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        ole32.CoInitializeEx.restype = ctypes.c_long
        ole32.CoUninitialize.argtypes = []
        ole32.CoUninitialize.restype = None
        ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole32.CoTaskMemFree.restype = None
        shell32.SHParseDisplayName.argtypes = [
            wintypes.LPCWSTR,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
        ]
        shell32.SHParseDisplayName.restype = ctypes.c_long
        shell32.SHOpenFolderAndSelectItems.argtypes = [
            ctypes.c_void_p,
            wintypes.UINT,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        shell32.SHOpenFolderAndSelectItems.restype = ctypes.c_long

        # 0 = S_OK（本线程刚初始化，要和 CoUninitialize 配对），
        # 1 = S_FALSE（本线程早就初始化过，也是"这次的 +1"，同样要配对）。
        # 主线程是 Qt 初始化的 STA，一般拿到的是 S_FALSE。
        hr = ole32.CoInitializeEx(None, 0x2)      # COINIT_APARTMENTTHREADED
        paired = hr in (0, 1)                     # RPC_E_CHANGED_MODE 就不配对
        try:
            pidl = ctypes.c_void_p()
            attrs = wintypes.DWORD(0)
            hr = shell32.SHParseDisplayName(
                ctypes.c_wchar_p(path), None, ctypes.byref(pidl), 0, ctypes.byref(attrs)
            )
            if hr != 0 or not pidl.value:
                return False
            try:
                # cidl = 0 且 apidl = NULL 时 shell 认的是"整个路径 ID 列表"，
                # 也就是"选中这一项"（微软文档里明写的那条捷径）
                return shell32.SHOpenFolderAndSelectItems(pidl, 0, None, 0) == 0
            finally:
                ole32.CoTaskMemFree(pidl)
        finally:
            if paired:
                ole32.CoUninitialize()
    except Exception:       # 非 Windows / 缺接口 / COM 起不来：交给调用方兜底
        return False


def reveal_in_explorer(path: str, *, select: bool = True) -> bool:
    """在资源管理器里打开 `path` 所在目录（select=True 时顺便把该文件选中）。

    为什么要有这一步：音乐 / 图片常常散在很深的子目录里，界面上看到的是一批
    "都不想要"的文件 —— 挨个删太慢，用户更想跳到那个目录里自己批量清理。
    无头环境（自动化测试）直接返回 False：绝不能给测试弹出真的资源管理器窗口。

    选中走 `_shell_open_and_select()`（T105：用户要的是"打开以后那一行高亮着"）；
    它不行才退回 `explorer /select` 那条命令行。
    """
    if headless() or not path:
        return False
    target = os.path.normpath(str(path))
    try:
        if os.path.isdir(target):
            os.startfile(target)          # noqa: S606 - Windows 专用
            return True
        if not os.path.exists(target):
            # 文件已经不在硬盘上了：宁可什么也不做，也不能乱开一个目录骗用户
            return False
        if select:
            if _shell_open_and_select(target):
                return True
            # 传**字符串**（不是 list）：见 explorer_select_command 的注释
            subprocess.Popen(explorer_select_command(target))
        else:
            os.startfile(os.path.dirname(target))   # noqa: S606 - Windows 专用
        return True
    except OSError:
        return False


def open_url(url: str) -> bool:
    """用系统默认浏览器打开一个网址（「关于」窗口里那条 GitHub 链接）。

    为什么必须自己判 `headless()`：自动化测试里点一下链接就真的会弹出浏览器，
    一次截图冒烟能在开发者桌面上堆出十几个标签页；而 `os.startfile` 对 URL 的处理
    就是\"交给 Shell 的默认关联程序\"，正是我们要的（不比 `webbrowser` 差，
    还少了先探测浏览器的那几十毫秒）。
    """
    if headless() or not url:
        return False
    try:
        os.startfile(url)          # noqa: S606 - Windows 专用
        return True
    except (OSError, AttributeError):   # 非 Windows 没有 startfile
        return False

