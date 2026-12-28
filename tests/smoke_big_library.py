"""真实大曲库的**整窗冒烟**（B8）：不是基准脚本，是"发版前跑一遍、确认程序真的能起来"。

`tests/perf_playlist.py` 只量领域层 + 列表控件；这里把整个 `MainWindow` 装起来，
用**用户自己的目录**（默认 `D:\\Symmix\\Music`，可用命令行参数指定自己的曲库）走一遍真实路径：

1. 启动扫描（扫目录 + 读标签）+ 播放列表建行 + 「对比」面板按配置条数解预览波形；
2. 连切 30 次歌（每切一次都要重算这几首预览波形，最容易在这里卡住或把线程堆起来）；
3. 搜索框敲一个字 / 清空（大曲库下打字是否跟手）；
4. 「对比」开关来回、暗 / 亮主题来回（像素缓存是否清干净）；
5. 报进程工作集（Windows psapi），确认没有"一启动就吃 2 GB"。

用法::

    .\\.venv\\Scripts\\python.exe tests\\smoke_big_library.py [音乐目录] [图片目录]

**只读**用户目录：不删、不移动、不改标签。配置与标签缓存都写临时目录
（`TagCache` 被临时顶替），跑完不会在仓库根留下 `config.json` / `cache.json`。
"""
from __future__ import annotations

import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import library  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui import settings_dialog as sd  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

DEFAULT_MUSIC = r"D:\Symmix\Music"


def rss_mb() -> float | None:
    """当前进程工作集（MB）。拿不到（非 Windows / psapi 不给）就返回 None。"""
    try:
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        handle = kernel32.GetCurrentProcess()
        if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return None
        return counters.WorkingSetSize / (1024 * 1024)

    except Exception:
        return None


def show_mem(label: str) -> None:
    value = rss_mb()
    print(f"  内存 {label}：{'—' if value is None else f'{value:.0f} MB'}")


def wait_until(app: QApplication, cond, timeout: float = 600.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def main(argv: list[str]) -> int:
    music = argv[1] if len(argv) > 1 else DEFAULT_MUSIC
    images = argv[2] if len(argv) > 2 else ""
    if not os.path.isdir(music):
        print(f"目录不存在：{music}")
        return 2
    print("=" * 78)
    print(f"Symmix 整窗冒烟 · Python {sys.version.split()[0]} · {sys.platform}")
    print("=" * 78)

    app = QApplication.instance() or QApplication(sys.argv[:1])
    work = tempfile.mkdtemp(prefix="symmix-soak-")
    real_cache = library.TagCache
    sd.TagCache = lambda *a, **k: real_cache(os.path.join(work, "cache.json"))  # type: ignore[assignment]

    cfg_path = os.path.join(work, "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": music, "enabled": True}])
    if images and os.path.isdir(images):
        cfg.set("image_dirs", [{"path": images, "enabled": True}])
    cfg.set("compare_mode", True)
    if not cfg.save():
        print(f"配置写不进去：{cfg.last_error}")
        return 3

    show_mem("启动前")
    t0 = time.perf_counter()
    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    ok = wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    startup = time.perf_counter() - t0
    if not ok:
        print("扫描没在 600 秒内完成，后面不测了。")
        return 4
    count = len(win.playlist.tracks)
    print(f"  曲目数：{count}")
    print(f"  启动到可播（扫描 + 读标签 + 建行）：{startup:.2f} s")
    show_mem("启动后")

    # ---- 连切 30 首：每次都要重算预览波形
    switches = max(1, min(30, count))
    t0 = time.perf_counter()
    worst = 0.0
    for i in range(switches):
        one = time.perf_counter()
        win.play_index(i % count, autoplay=False)
        app.processEvents()
        worst = max(worst, time.perf_counter() - one)
    total = time.perf_counter() - t0
    print(f"  切歌 {switches} 次：共 {total * 1000:.0f} ms，最慢一次 {worst * 1000:.0f} ms"
          f"（平均 {total / switches * 1000:.1f} ms）")
    assert wait_until(app, lambda: win.next_panel._pending == set(), 60), "预览队列没清空"
    print(f"  预览缓存：{len(win.next_panel._cache)} 首 / 上限 {win.next_panel.MAX_CACHE}"
          f" · 露 {win.next_panel.visible_rows} 行")
    show_mem("切歌后")

    # ---- 搜索框打字（大曲库下每敲一个字母都要重排行）
    import random

    samples = [t.title for t in win.playlist.tracks if t.title][:2000]
    needle = random.choice(samples)[:1] if samples else "a"
    timing = []
    for text in (needle, needle + "z", ""):
        one = time.perf_counter()
        win.playlist_panel._filter.setText(text)
        win.playlist_panel._apply_filter(text)
        app.processEvents()
        timing.append(time.perf_counter() - one)
    shown = sum(1 for i in range(win.playlist_panel._list.count())
                if not win.playlist_panel._list.item(i).isHidden())
    print("  搜索：" + " / ".join(f"{ms * 1000:.0f} ms" for ms in timing)
          + f"（清空后露出 {shown} 首）")

    # ---- 视图切换来回：对比开关 + 主题
    t0 = time.perf_counter()
    win.chk_compare.setChecked(False)
    win.chk_compare.setChecked(True)
    compare_switch = time.perf_counter() - t0
    t0 = time.perf_counter()
    win.toggle_theme()
    win.toggle_theme()
    theme_switch = time.perf_counter() - t0
    print(f"  对比开关来回 {compare_switch * 1000:.0f} ms · 主题来回 {theme_switch * 1000:.0f} ms")
    assert win.next_panel.visible_rows > 0, "对比模式打开后一条波形都没有"

    show_mem("收尾前")
    win.close()
    for _ in range(10):
        app.processEvents()
    print("\n完成：整窗在真实曲库下可启动、可切歌、可搜索、可换肤。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
