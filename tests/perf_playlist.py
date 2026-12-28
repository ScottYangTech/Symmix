"""万首级曲库的计时基准（**不是 pytest 用例**，不进 `pytest tests`）。

为什么单独一个脚本：`tests/perf_viz.py` 只量绘制，而"一万五千首歌"这件事真正
危险的地方不在画，而在**列表与搜索**这几条 O(n) 路径 ——

* `Playlist.search()` 每敲一个字就要把全部曲目拼一遍 `title artist path`；
* `PlaylistPanel.refresh()` 是**一万五千个 QListWidgetItem**（不能改成虚拟列表，
  因为行尾那三个按钮、双击播放、选中底纹都挂在 item 上）；
* `Playlist.index_of()` 每次都 `normcase(abspath())` 一遍全表（`set_tracks`
  保留当前曲目时走它）。

这些操作都在后台扫描完成后的一次性路径上，慢一点可以接受，但**慢到几秒**
用户就会以为程序卡死了。这个脚本把每条路径的耗时打出来，便于对比改动前后。

用法（PowerShell）：

    # 1) 合成 15000 首，不碰磁盘（改完代码先跑这个）
    .\\.venv\\Scripts\\python.exe tests\\perf_playlist.py

    # 2) 真扫一个目录并读标签（缓存写临时目录，不碰你的真实 cache.json）
    .\\.venv\\Scripts\\python.exe tests\\perf_playlist.py D:\\Symmix\\Music

判读标准（经验值，不是硬门槛）：搜索 < 80 ms（每敲一个字都跑一次）、
`refresh()` < 2000 ms（只在扫描完成后来一次）、其它各项 < 100 ms。
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
import tracemalloc

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.playlist import Playlist, Track  # noqa: E402

DEFAULT_COUNT = 15000


def synth_tracks(count: int) -> list[Track]:
    """合成 `count` 首（路径带中文 / 空格 / 不同层级），不生成任何文件。"""
    artists = ["人物N", "Artist B", "人物U", "Artist C", "人物A", "Artist D"]
    albums = ["专辑B", "Album 1", "专辑E", "专辑F", "歌曲Q", "Album 2"]
    tracks: list[Track] = []
    for i in range(count):
        artist = artists[i % len(artists)]
        album = albums[i % len(albums)]
        name = f"{i:05d} 曲目 {i % 977}"
        tracks.append(
            Track(
                path=f"D:\\Music\\{artist}\\{album}\\{name}.mp3",
                title=name,
                artist=artist,
                duration=180.0 + (i % 120),
            )
        )
    return tracks


def scan_tracks(roots: list[str]) -> tuple[list[Track], float, float]:
    """真扫 + 真读标签（缓存写临时目录）。返回 (曲目, 扫描秒, 建表秒)。"""
    from symmix import library, scanner

    t0 = time.perf_counter()
    files: list[str] = []
    for root in roots:
        if not os.path.isdir(root):
            print(f"  跳过（不是目录）：{root}")
            continue
        print(f"  扫描 {root} …", flush=True)
        part = scanner.scan_audio(root)
        print(f"    → 可播放 {part.count} 个，不支持 {len(part.unsupported)} 个")
        files.extend(part.files)
    scan_seconds = time.perf_counter() - t0

    cache_dir = tempfile.mkdtemp(prefix="symmix-perf-")
    cache = library.TagCache(os.path.join(cache_dir, "cache.json"))
    state = {"last": 0.0}

    def progress(i: int, total: int) -> None:
        now = time.perf_counter()
        if now - state["last"] > 2.0:
            state["last"] = now
            print(f"    读标签 {i}/{total} …", flush=True)

    t1 = time.perf_counter()
    tracks = library.build_tracks(files, cache, progress=progress)
    build_seconds = time.perf_counter() - t1
    return tracks, scan_seconds, build_seconds


def best_ms(fn, repeats: int = 3) -> float:
    """跑 `repeats` 次取最快的一次（毫秒）：单次结果太容易被系统抖动带偏。"""
    best = float("inf")
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t0)
    return best * 1000.0


def report(label: str, ms: float, budget: float) -> None:
    flag = "OK  " if ms <= budget else "SLOW"
    print(f"  [{flag}] {label:<40} {ms:9.1f} ms   （预算 {budget:.0f} ms）")


def main(argv: list[str] | None = None) -> int:
    args = [a for a in (sys.argv[1:] if argv is None else argv) if a]
    print("=" * 78)
    print(f"Symmix 曲库基准 · Python {sys.version.split()[0]} · {sys.platform}")
    print("=" * 78)

    scan_seconds = build_seconds = 0.0
    if args:
        tracks, scan_seconds, build_seconds = scan_tracks(args)
    else:
        print(f"  合成 {DEFAULT_COUNT} 首（不碰磁盘）…", flush=True)
        tracks = synth_tracks(DEFAULT_COUNT)
    if not tracks:
        print("没有曲目，结束。")
        return 1

    print(f"\n曲目数：{len(tracks)}")
    if args:
        print(f"  扫描目录：{scan_seconds:.2f} s")
        print(f"  读标签建表：{build_seconds:.2f} s")

    playlist = Playlist()

    def set_tracks() -> None:
        playlist.set_tracks(tracks, keep_current=False)

    report("set_tracks（不保留当前曲目）", best_ms(set_tracks), 600)
    playlist.set_tracks(tracks, keep_current=False)
    playlist.set_current(0)

    def set_tracks_keep() -> None:
        playlist.set_tracks(tracks, keep_current=True)

    # 保留当前曲目要多走一次 `index_of()`（全表 abspath + normcase）
    report("set_tracks（保留当前曲目）", best_ms(set_tracks_keep), 900)

    report('search("")（清空搜索框）', best_ms(lambda: playlist.search("")), 80)
    report('search("人物N")（有结果的词）', best_ms(lambda: playlist.search("人物N")), 80)
    report('search("zzzz")（无结果的词）', best_ms(lambda: playlist.search("zzzz")), 80)
    report("index_of（最后一个）", best_ms(lambda: playlist.index_of(tracks[-1].path)), 150)
    report("peek_next(9) ×1", best_ms(lambda: playlist.peek_next(9)), 20)

    def advance_many() -> None:
        for _ in range(len(tracks)):
            playlist.advance(auto=True)

    report(f"advance(auto) ×{len(tracks)}（一轮随机）", best_ms(advance_many, 1), 300)

    def remove_many() -> None:
        work = Playlist(list(tracks[:1000]))
        work.set_current(500)
        for _ in range(100):
            work.remove(len(work.tracks) // 2)

    report("remove ×100（1000 首里）", best_ms(remove_many, 1), 150)

    # ---- 列表控件：15000 个 QListWidgetItem 的真实代价
    app = QApplication.instance() or QApplication(sys.argv[:1])
    from symmix.ui.playlist_panel import PlaylistPanel

    panel = PlaylistPanel()
    panel.resize(520, 620)
    panel.set_playlist(playlist)
    panel.show()
    app.processEvents()
    report("PlaylistPanel.refresh()（建全部行）", best_ms(panel.refresh, 1), 2000)

    def filter_word() -> None:
        panel._filter.setText("人物N")
        panel._apply_filter("人物N")
        app.processEvents()

    report("播放列表过滤（敲一个字）", best_ms(filter_word, 2), 200)

    def filter_clear() -> None:
        panel._filter.setText("")
        panel._apply_filter("")
        app.processEvents()

    report("清空过滤（全部重新露出）", best_ms(filter_clear, 2), 200)
    panel._update_empty()

    # ---- 内存：曲目表本身（QListWidgetItem 的占用不计在内，Qt 侧不好量）
    tracemalloc.start()
    before = tracemalloc.get_traced_memory()[0]
    big = Playlist(synth_tracks(len(tracks)))
    after = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    print(f"\n  {len(big)} 首 Track 列表 ≈ {(after - before) / 1024 / 1024:.1f} MB")

    panel.close()
    print("\n完成（数值仅供参考：同一台机器上改动前后对比才有意义）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

