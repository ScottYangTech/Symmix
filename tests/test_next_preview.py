"""「接下来两首」预测 + 预览条（第二波形图下方新增的两条小波形）的回归测试。

三件事必须同时成立，否则这个功能就是错的：
1. `Playlist.peek_next()` 只能**看**，绝不能改播放状态（随机游标、当前曲目、洗牌顺序）——
   否则每刷新一次预览就等于替用户按了一次「下一首」；
2. 预览行显示的必须是"点下一首真的会放到的那首"，模式切换 / 绕回 / 到列表末尾都要对；
3. 点预览行要能跳播（发出该曲目在播放列表里的索引），跳播后预览要换成新的下两首。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.playlist import (  # noqa: E402
    MODE_REPEAT_ALL,
    MODE_REPEAT_ONE,
    MODE_SEQUENTIAL,
    MODE_SHUFFLE,
    MODE_SINGLE,
    Playlist,
    Track,
)
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.viz import NextUpPanel  # noqa: E402

SR = 8000


def make(n: int = 5) -> list[Track]:
    return [Track(path=f"D:/m/{i}.mp3", title=f"t{i}") for i in range(n)]


# ---------------------------------------------------------------- peek_next
def test_peek_next_sequential():
    pl = Playlist(make(5), mode=MODE_SEQUENTIAL)
    pl.set_current(0)
    assert pl.peek_next(2) == [1, 2]
    assert pl.current_index == 0            # 只是看，不许动当前曲目


def test_peek_next_has_no_side_effect_on_shuffle():
    """随机模式最容易写错：预览不能吃掉洗牌游标，真正按「下一首」时顺序要和预览一致。"""
    pl = Playlist(make(8), mode=MODE_SHUFFLE)
    pl.set_current(0)
    order_before = pl.shuffle_order
    expect = pl.peek_next(2)
    assert pl.peek_next(2) == expect                      # 反复看，结果不变
    assert pl.shuffle_order == order_before               # 洗牌顺序没被重排
    assert pl.current_index == 0
    assert expect == [pl.advance(auto=False), pl.advance(auto=False)]


def test_peek_next_shuffle_never_repeats_current():
    pl = Playlist(make(6), mode=MODE_SHUFFLE)
    pl.set_current(2)
    for idx in pl.peek_next(5):
        assert idx != 2


def test_peek_next_before_playback_in_linear_modes_starts_at_first_track():
    """顺序 / 循环模式还没播过：预览的起点必须是第 0 首（真正按下「下一首」会放的那首）。

    症状：对比模式一屏多条波形，未开播时有时只露几行、有时全露，动态波形高度在
    52~180 之间乱跳。根因是 `_order` 在任何模式下都存了一份洗牌顺序，
    `peek_next` 未开播时拿 `_order[0]` 当队首 → 起头随机，往后数到列表末尾就断了。
    """
    for _ in range(20):                       # 洗牌是随机的，多试几次才抓得住
        pl = Playlist(make(12), mode=MODE_SEQUENTIAL)
        assert pl.peek_next(9) == list(range(9))
        assert pl.peek_next(9) == pl.peek_next(9)      # 反复看结果不变
        assert pl.advance(auto=False) == 0            # 真按「下一首」也是第 0 首
        rep = Playlist(make(12), mode=MODE_REPEAT_ALL)
        assert rep.peek_next(9) == list(range(9))


def test_peek_next_stops_at_end_when_not_repeating():
    pl = Playlist(make(3), mode=MODE_SEQUENTIAL)
    pl.set_current(2)
    assert pl.peek_next(2) == []                          # 后面没有了
    single = Playlist(make(3), mode=MODE_SINGLE)
    single.set_current(2)
    assert single.peek_next(2) == []


def test_peek_next_wraps_when_repeating():
    pl = Playlist(make(3), mode=MODE_REPEAT_ALL)
    pl.set_current(2)
    assert pl.peek_next(2) == [0, 1]
    one = Playlist(make(3), mode=MODE_REPEAT_ONE)
    one.set_current(2)
    assert one.peek_next(2) == [0, 1]                     # 点「下一首」是线性走的


def test_peek_next_before_playback_starts_with_queue_head():
    pl = Playlist(make(4), mode=MODE_SHUFFLE)
    head = pl.shuffle_order[0]
    assert pl.peek_next(2)[0] == head
    assert pl.current_index is None                       # 没播过就还是 None


def test_peek_next_handles_empty_and_tiny_lists():
    assert Playlist([]).peek_next(2) == []
    one = Playlist(make(1), mode=MODE_SEQUENTIAL)
    assert one.peek_next(2) == [0]        # 还没播：预览就是队列第一首（点它就开始放）
    one.set_current(0)
    assert one.peek_next(2) == []         # 已经在放它了，后面没有了
    assert Playlist(make(3), mode=MODE_SEQUENTIAL).peek_next(0) == []


# ---------------------------------------------------------------- 预览条
@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 10.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture()
def no_decode(monkeypatch):
    """纯逻辑测试里不必真去解码（这些路径根本不存在）。"""
    monkeypatch.setattr(NextUpPanel, "_start_load", lambda self, path: None)


def test_panel_shows_current_and_four_upcoming(app, no_decode):
    """「对比」打开时：第 1 条是正在播放的那首，后面 4 条是接下来要播的（上限 5 行）。"""
    pl = Playlist(make(12), mode=MODE_SEQUENTIAL)
    pl.set_current(0)
    panel = NextUpPanel()
    panel.set_row_count(panel.TOTAL_ROWS)
    panel.set_playlist(pl)
    assert panel.row_count == NextUpPanel.TOTAL_ROWS == 5
    assert panel.targets == list(range(5))           # 0 = 正在播放，1..4 = 后面 4 首
    assert panel.rows()[0].is_current is True
    for pos in range(1, 5):
        assert panel.rows()[pos].is_current is False
        assert panel.rows()[pos].path == pl.tracks[pos].path


def test_panel_hides_rows_without_content(app, no_decode):
    """后面的曲子不够 9 首时，多出来的行要收起来（露几行就只占几行的高度）。"""
    pl = Playlist(make(3), mode=MODE_SEQUENTIAL)
    pl.set_current(0)
    panel = NextUpPanel()
    panel.set_row_count(panel.TOTAL_ROWS)
    panel.set_playlist(pl)
    assert panel.targets == [0, 1, 2, None, None]
    assert panel.rows()[3].isVisibleTo(panel) is False
    # 最后 1 首：后面没有可比的了，只剩 1 行
    pl.set_current(2)
    panel.refresh()
    assert panel.targets == [2, None, None, None, None]
    assert panel.minimumHeight() == int(round(panel._row_h))


def test_panel_with_zero_rows_takes_no_space(app, no_decode):
    """「对比」关掉 = 0 行：整块不占地方，这才是默认的宽松布局。"""
    pl = Playlist(make(5), mode=MODE_SEQUENTIAL)
    pl.set_current(0)
    panel = NextUpPanel()
    panel.set_playlist(pl)
    assert panel.row_count == 0
    assert panel.targets == [None] * 5
    assert panel.isVisible() is False
    assert panel.minimumHeight() == 0

    panel.set_row_count(3)              # 行数可调：3 行 = 1 播 + 2 比
    assert panel.targets == [0, 1, 2, None, None]


def test_clicking_row_requests_that_track(app, no_decode):
    pl = Playlist(make(5), mode=MODE_SEQUENTIAL)
    pl.set_current(0)
    panel = NextUpPanel()
    panel.set_row_count(panel.TOTAL_ROWS)
    panel.set_playlist(pl)
    got: list[int] = []
    panel.jumpRequested.connect(got.append)
    panel.rows()[1].clicked.emit()          # 用户点的是第 2 条（= 下一首）
    assert got == [1]
    panel.rows()[0].clicked.emit()          # 第 1 条是正在播放的：点它不跳播
    assert got == [1]


def test_compare_rows_are_all_the_same_height(app, no_decode):
    """同屏波形必须等高：差一像素，振幅就会被 `min()` 压得不一样，上下就没法比。"""
    pl = Playlist(make(12), mode=MODE_SEQUENTIAL)
    pl.set_current(0)
    panel = NextUpPanel()
    panel.set_row_count(panel.TOTAL_ROWS)
    panel.set_playlist(pl)
    panel.set_row_height(34)
    heights = {row.minimumHeight() for row in panel.rows()}
    assert heights == {34}
    assert {row.maximumHeight() for row in panel.rows()} == {34}
    # 面板自身高度 = 5 行 + 4 个间距，一行都不许被布局压缩
    assert panel.minimumHeight() == 5 * 34 + 4 * panel.ROW_SPACING
    assert panel.minimumHeight() == panel.maximumHeight()


def test_pending_decodes_are_topped_up(app, monkeypatch):
    """空出来的解码并发位要立刻被下一行接上，否则后面几行永远显示「计算中…」。

    症状：对比模式一屏 10 行，但只有前 4 行能出波形，其余行一直"计算中…" ——
    并发上限是 4，可空出来的位没人去接（只有下一次 refresh 才会重排）。
    """
    started: list[str] = []
    monkeypatch.setattr(NextUpPanel, "_load_job", lambda self, path: started.append(path))
    pl = Playlist(make(12), mode=MODE_SEQUENTIAL)
    pl.set_current(0)
    panel = NextUpPanel()
    panel.set_row_count(panel.TOTAL_ROWS)
    panel.set_playlist(pl)
    assert len(panel._pending) == NextUpPanel.MAX_WORKERS     # 先只排 4 个
    assert len(started) == NextUpPanel.MAX_WORKERS

    first = sorted(panel._pending)[0]
    panel._peaksReady.emit(first, None)                       # 假装这一首算完了
    pump(app, 0.1)
    assert len(panel._pending) == NextUpPanel.MAX_WORKERS, "空出来的并发位应该被补上"
    assert len(started) == NextUpPanel.MAX_WORKERS + 1


def test_peaks_are_cached_between_visits(app, no_decode):
    pl = Playlist(make(3), mode=MODE_SEQUENTIAL)
    pl.set_current(0)
    panel = NextUpPanel()
    panel.set_playlist(pl)
    col = np.linspace(-0.5, 0.5, 1600, dtype=np.float32)
    peaks = np.stack([col, col], axis=1)
    path = pl.tracks[1].path
    panel._peaksReady.emit(path, peaks)
    pump(app, 0.1)
    assert path in panel._cache
    assert path not in panel._pending


# ---------------------------------------------------------------- 主界面接线
def _build_window(app, tmp_path, count: int, rows: int | None = None):
    """造一个有 count 首曲目的真实主窗口（临时目录，不碰真实音乐库）。

    `rows` 给了就把 `compare_rows` 钉成那个值：这几条对齐用例要验的是"同一屏摆满
    最多 5 条"这种最挤的情况，不能跟着出厂默认（2 条）走。
    """
    music = tmp_path / "music"
    music.mkdir(parents=True)
    t = np.arange(SR * 2) / SR
    for i in range(count):
        sig = (np.sin(2 * np.pi * (200 + 10 * i) * t) * 0.3).astype(np.float32)
        sf.write(str(music / f"track{i:02d}.wav"), np.stack([sig, sig], axis=1), SR)

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("play_mode", MODE_SEQUENTIAL)
    if rows is not None:
        cfg.set("compare_rows", rows)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    assert len(win.playlist.tracks) == count
    return win


@pytest.fixture()
def window(app, tmp_path):
    win = _build_window(app, tmp_path, 3)
    yield win
    win.close()


@pytest.fixture()
def window_many(app, tmp_path):
    """12 首曲目的窗口：对比模式要真的摆得下 5 条波形（上限，最挤的情况）。"""
    win = _build_window(app, tmp_path, 12, rows=5)
    yield win
    win.close()



def test_window_previews_follow_playback(app, window):
    """打开「对比」后：播第一首 → 第 1 条是它自己，后面接第 2 首（默认 2 条）；
    跳到最后一首 → 后面没有可比的了，只剩第 1 条。"""
    window.set_compare_mode(True)
    window.play_index(0, autoplay=False)
    pump(app, 0.4)
    assert window.next_panel.targets == [0, 1, None, None, None]
    assert window.next_panel.rows()[0].is_current is True
    assert window.next_panel.rows()[1].path == window.playlist.tracks[1].path

    window.play_index(2, autoplay=False)
    pump(app, 0.4)
    assert window.playlist.current_index == 2
    assert window.next_panel.targets == [2, None, None, None, None]


def test_clicking_preview_row_jumps_to_that_track(app, window, monkeypatch):
    """点第 2 条（= 下一首）= 跳播：当前曲目换过去，引擎载入的也正是这个文件。"""
    loaded: list[str] = []
    monkeypatch.setattr(window.engine, "load", lambda path, **kw: loaded.append(path))

    window.set_compare_mode(True)
    window.play_index(0, autoplay=False)
    pump(app, 0.3)
    want = window.playlist.tracks[1]
    window.next_panel.rows()[1].clicked.emit()
    pump(app, 0.2)

    assert window.playlist.current_index == 1
    assert loaded and loaded[-1] == want.path
    assert window.title_label.text() == want.title


def test_current_row_seek_converts_ratio_to_seconds(app, no_decode):
    """第 1 条是正在播放的那首：点它的波形应该是「跳到这个位置」，不是重新跳播。

    预览行（第 2 条起）不会发 seekRequested —— 点它们是跳播另一首。
    """
    pl = Playlist(make(5), mode=MODE_SEQUENTIAL)
    pl.set_current(0)
    pl.tracks[0].duration = 100.0
    panel = NextUpPanel()
    panel.set_row_count(panel.TOTAL_ROWS)
    panel.set_playlist(pl)
    got: list[float] = []
    panel.seekRequested.connect(got.append)

    panel.rows()[0].seekRequested.emit(0.25)
    assert got == [25.0]
    panel.rows()[1].seekRequested.emit(0.25)
    assert got == [25.0]


def test_compare_mode_is_off_by_default(app, window):
    """默认不对比：开关未勾、0 行、只有一条常规高度的整曲波形（界面和从前一样宽松）。"""
    from symmix.ui.viz import WAVE_BAR_HEIGHT

    assert window.cfg.get("compare_mode") is False
    assert window.chk_compare.isChecked() is False
    assert window.next_panel.row_count == 0
    assert window.next_panel.isVisible() is False
    assert window.waveform.isVisible() is True
    assert window.waveform.minimumHeight() == int(WAVE_BAR_HEIGHT)
    assert window.viz.minimumHeight() == window.VIZ_HEIGHT
    # 常规模式封顶（T149）：不封顶时 stretch=3 会把左列富余高度全吸走
    assert window.viz.maximumHeight() == window.VIZ_NORMAL_MAX_H


def test_compare_mode_toggle_shrinks_and_restores(app, window_many):
    """打开对比：5 条波形同屏、动态波形放大、大波形让位；关掉：全部还原并写回配置。"""
    from symmix.ui.viz import WAVE_BAR_HEIGHT

    window_many.chk_compare.setChecked(True)     # 走真实的开关信号
    pump(app, 0.3)
    assert window_many.cfg.get("compare_mode") is True
    assert window_many.next_panel.row_count == window_many.COMPARE_ROWS == 5
    # 还没开始播：第 1 条（正在播放）空着，其余 4 条是接下来要播的曲目
    assert window_many.next_panel.visible_rows == 4, "12 首曲目、没开播时要露 4 条待比较"
    assert window_many.next_panel.targets[1:] == list(range(4))
    # A 区（动态波形）至少到 VIZ_COMPARE_H（5 行不再占满整列，富余高度会先给它长高）
    viz_h = window_many.viz.minimumHeight()
    assert window_many.VIZ_COMPARE_MIN <= viz_h <= window_many.VIZ_COMPARE_MAX
    assert viz_h == window_many.viz.maximumHeight(), "对比模式下 A 区高度要钉死，不然它会偷列表的高度"
    assert viz_h > 40
    # 正在播放那条改由「对比」面板的第 1 条承担，大波形收起来
    assert window_many.waveform.isVisible() is False
    # 播放列表高度由 _fit_compare_frame() 显式钉死（否则会和对比波形重叠）
    assert window_many.playlist_panel.minimumHeight() == window_many.playlist_panel.maximumHeight()

    window_many.chk_compare.setChecked(False)
    pump(app, 0.3)
    assert window_many.cfg.get("compare_mode") is False
    assert window_many.next_panel.row_count == 0
    assert window_many.viz.minimumHeight() == window_many.VIZ_HEIGHT
    assert window_many.viz.maximumHeight() == window_many.VIZ_NORMAL_MAX_H
    assert window_many.waveform.isVisible() is True
    assert window_many.waveform.minimumHeight() == int(WAVE_BAR_HEIGHT)
    assert window_many.playlist_panel.maximumHeight() == window_many.WIDGET_MAX_H


def test_waveform_bar_is_taller_when_not_comparing(app, window):
    """不对比时整曲波形要够高（68px，T149 从 76 收紧）：纹路仍看得出起伏。"""
    from symmix.ui.viz import WAVE_AMP_MAX, WAVE_BAR_HEIGHT

    window.set_compare_mode(False)
    window.resize(1200, 680)
    pump(app, 0.3)
    assert window.waveform.isVisible() is True
    assert window.waveform.height() >= int(WAVE_BAR_HEIGHT)
    # 高度不够时 amp 会被 (h-22)/2 压小，波形看着就平了
    assert (window.waveform.height() - 22.0) / 2.0 >= WAVE_AMP_MAX


def test_default_window_gives_one_more_row_to_the_live_panel(app, window):
    """常规模式下动态波形封顶 = 120px + 一行曲目（T149 续，用户二次反馈）。

    用户说 T149 封到 120px 之后频谱 / 波纹“比以前小了很多”，宁可播放列表少露一条，
    也要把那条的高度让给动态波形。1200×680 下列表仍要完整露出 3 行（视口约 3.7 行），
    开着歌词的 1400×900 视口约 5.9 行（用户截图里原来约 7 条、现在约 6 条）。
    """
    from symmix.ui.playlist_panel import ROW_HEIGHT

    window.set_compare_mode(False)
    window.resize(1200, 680)
    pump(app, 0.3)
    assert window.VIZ_NORMAL_MAX_H == 120 + ROW_HEIGHT
    assert window.viz.maximumHeight() == window.VIZ_NORMAL_MAX_H
    assert window.viz.height() == window.VIZ_NORMAL_MAX_H
    viewport = window.playlist_panel._list.viewport().height()
    assert viewport >= 3 * ROW_HEIGHT, (
        f"播放列表可视区只有 {viewport}px（{viewport / ROW_HEIGHT:.2f} 行），要至少 3 行"
    )
    assert window.header_widget.height() < 53, "标题栏默认 9px 边距没去掉（应为 35px 左右）"

    # 开歌词的高窗口：6 条上下（5 个完整条目 + 第 6 条露头/大半）仍看得见
    window.cfg.set("lyrics_enabled", True)
    window._set_lyrics_wanted(True)
    window.resize(1400, 900)
    pump(app, 0.4)
    viewport_tall = window.playlist_panel._list.viewport().height()
    assert viewport_tall >= 5 * ROW_HEIGHT, (
        f"1400×900 开歌词时播放列表只有 {viewport_tall}px（{viewport_tall / ROW_HEIGHT:.2f} 行）"
    )


def test_hiding_playlist_lets_the_live_waveform_take_the_freed_height(app, window):
    """☰ 收起播放列表后动态波形要吃掉腾出来的高度，不能留下大空隙（T149 续）。

    症状：把动态波形封顶后，收起列表腾出来的 298px 既没给波形也没给别的块，
    左列中间空出一段、底部多一条空带（1200×680 下动态波形停在 164px 而不是 418px）。
    显隐两条路径（按钮 / 直接 setVisible，例如全屏还原）都要同步封顶状态；
    对比模式仍钉死 104px。
    """
    from symmix.ui.playlist_panel import ROW_HEIGHT

    window.set_compare_mode(False)
    window.resize(1200, 680)
    pump(app, 0.3)
    shown_h = window.viz.height()
    shown_viewport = window.playlist_panel._list.viewport().height()

    window.toggle_playlist_panel()
    pump(app, 0.3)
    assert window.playlist_panel.isHidden()
    assert window.viz.maximumHeight() == window.WIDGET_MAX_H
    assert window.viz.height() > shown_h + shown_viewport // 2, (
        "收起列表腾出来的高度没有交给动态波形"
    )
    # 各分区紧挨着（间距 = LEFT_SPACING），不是把空出来的高度摊成大缝
    chain = [window.header_widget, window.viz, window._transport, window.waveform]
    for upper, lower in zip(chain, chain[1:]):
        gap = lower.geometry().top() - (upper.geometry().top() + upper.height())
        assert gap <= window.LEFT_SPACING + 2, f"{upper} 与 {lower} 之间空出 {gap}px"
    assert window.waveform.geometry().bottom() <= window.playlist_panel.parentWidget().height()

    window.toggle_playlist_panel()
    pump(app, 0.3)
    assert not window.playlist_panel.isHidden()
    assert window.viz.maximumHeight() == window.VIZ_NORMAL_MAX_H
    assert window.viz.height() == window.VIZ_NORMAL_MAX_H
    assert window.playlist_panel._list.viewport().height() >= 3 * ROW_HEIGHT

    # 直接 setVisible 的路径（全屏还原等）也要走同一个同步逻辑
    window.playlist_panel.setVisible(False)
    pump(app, 0.3)
    assert window.viz.maximumHeight() == window.WIDGET_MAX_H
    window.playlist_panel.setVisible(True)
    pump(app, 0.3)
    assert window.viz.maximumHeight() == window.VIZ_NORMAL_MAX_H


def test_compare_mode_playlist_keeps_at_least_two_rows(app, window_many):
    """对比模式下播放列表至少露 2 行（其余下拉滚动）；高窗口的富余先给动态波形，再给列表。

    T155 之后 4~5 行回到 52px 上限，不再像 10 行那样把整列剩余高度全部吃掉：
    1280×1000 这种高窗口里 5 条波形拿满自己的最大行高后，剩下的空间先长动态波形、
    再长播放列表（列表仍然至少 2 行，不会被挤没）。
    """
    window_many.set_compare_mode(True)
    window_many.play_index(0, autoplay=False)
    window_many.resize(1280, 1000)          # 用户实际用的高窗口
    pump(app, 0.4)
    pl = window_many.playlist_panel
    two_rows = pl.compact_height(window_many.PLAYLIST_COMPARE_ROWS)
    assert pl.height() >= two_rows, "2 行曲目 + 表头 + 搜索框必须露得出来"
    rows = [row for row in window_many.next_panel.rows() if row.isVisibleTo(window_many.next_panel)]
    assert len(rows) == 5
    assert max(row.height() for row in rows) <= int(NextUpPanel.ROW_MAX_H_MANY), (
        "4~5 行最高 52px，不许借富余高度偷偷超过常规行高"
    )
    # 高窗口下 A 区该拿到 2.5 倍（原来挤到 40px），且长高不超过它自己的封顶
    assert window_many.viz.height() >= 2 * 40
    assert window_many.viz.height() <= window_many.VIZ_COMPARE_MAX





def test_window_layout_order(app, window):
    """顺序：大波形 → 控制条 → 整曲波形 → 两条预览 → 播放列表。"""
    left = window.viz.parentWidget().layout()
    widgets = [
        left.itemAt(i).widget() for i in range(left.count()) if left.itemAt(i).widget() is not None
    ]
    assert widgets.index(window.viz) < widgets.index(window.waveform)
    assert widgets.index(window.waveform) < widgets.index(window.next_panel)
    assert widgets.index(window.next_panel) < widgets.index(window.playlist_panel)

    parent = window.btn_play.parentWidget()
    while parent is not None and parent.objectName() != "transportBar":
        parent = parent.parentWidget()
    assert parent is not None, "控制条应该住在带边框的 transportBar 里"


# ---------------------------------------------------------------- 十条波形对齐
def test_compare_mode_does_not_overlap_playlist(app, window_many):
    """最小窗口（980×600）下打开「对比」也不能重叠：5 条波形必须完整露出来。

    曾经的症状：`QVBoxLayout` 在高度不够时不会报错，直接把最后一条预览压到播放列表
    标题上，波形被裁掉半截。这条测试按"网格矩形不相交"来钉住布局。
    """
    window_many.set_compare_mode(True)
    window_many.play_index(0, autoplay=False)      # 第 1 条要有"正在播放"才好数满 5 行
    window_many.resize(980, 600)
    pump(app, 0.4)
    window_many._left_layout.activate()     # 窄窗口下标题会重新省略，布局缓存要跟着失效
    pump(app, 0.3)

    panel = window_many.next_panel
    playlist = window_many.playlist_panel
    rows = [row for row in panel.rows() if row.isVisibleTo(panel)]
    assert len(rows) == 5
    need = sum(row.height() for row in rows) + NextUpPanel.ROW_SPACING * 4
    assert panel.height() >= need, "5 条波形被压矮了，最后一条会被裁掉"
    assert panel.geometry().bottom() < playlist.geometry().top(), "波形和播放列表重叠了"
    for row in rows:
        assert row.height() >= int(NextUpPanel.MIN_ROW_H), "行被压得连 3px 的波峰都画不出来"
    viz = window_many.viz
    assert viz.geometry().bottom() < window_many._transport.geometry().top(), "A 区压到控制条上"
    assert window_many.waveform.isVisible() is False


def test_five_waveforms_share_the_same_track(app, window_many):
    """对比模式下 5 条波形必须在同一条"轨道"上：同宽、同高、同起点、同终点。

    曾经的症状：正在播放那条走的是上面的大波形（另一种控件、另一种高度、居中画），
    下面几条预览又带一行标题 —— 同一时刻的波峰上下差几十像素，"哪首更响"根本比不出来。
    现在正在播放那条也由「对比」面板的第 1 条来画：5 条同一个控件、同一个高度。
    """
    from symmix.ui.viz import wave_span

    window_many.set_compare_mode(True)
    window_many.play_index(0, autoplay=False)
    window_many.resize(1200, 680)
    pump(app, 0.4)

    assert window_many.waveform.isVisible() is False, "正在播放那条改由对比面板第 1 条承担"
    panel = window_many.next_panel
    rows = [row for row in panel.rows() if row.isVisibleTo(panel)]
    assert len(rows) == 5
    assert rows[0].is_current is True
    assert len({row.height() for row in rows}) == 1, "5 条波形必须等高"
    assert len({row.width() for row in rows}) == 1, "5 条波形必须同宽"
    spans = {wave_span(float(row.width()), row.font()) for row in rows}
    assert len(spans) == 1, "5 条波形的左右起点必须完全一致"
    x0, x1 = spans.pop()
    width = rows[0].width()
    assert 40.0 < x0 < x1 < width - 40.0, "左右要给时间/序号留出窄栏"


