"""播放列表行尾的歌词状态图标（在 ♥ 左边）回归测试。

用户要的四种落盘状态：
* 程序本机分析生成；
* 来自外部歌词文件 / 内嵌标签；
* 生成后被用户手改过（副本）；
* 已分析但判定为纯音乐（没有歌词）。
额外补一个 `failed`（试过没结果），避免“分析失败”和“还没分析”看起来一模一样；
再加两个运行期状态 `analyzing`（正在识别，转圈）与 `queued`（排队等待，沙漏），
让用户不用去读左下角汇总也知道列表里哪几首在干活。

这些用例钉着：映射优先级（edited > 来源）、运行期状态优先于落盘状态、图标槽位固定
且不抢点击、`LyricsStore` 变化后只更新对应行的 item 数据（不重建整张 15000 行表）、
转圈定时器只在有“正在识别”的行时运行。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import favorites as fav_store  # noqa: E402
from symmix import lyrics_store as lyr_store  # noqa: E402
from symmix import theme  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.playlist import Playlist, Track  # noqa: E402
from symmix.ui import lyrics_status as ls  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.playlist_panel import (  # noqa: E402
    ACTION_LYRICS_GAP,
    ACTION_LYRICS_W,
    ROLE_FAV,
    ROLE_KEY,
    ROLE_LYRIC,
    PlaylistPanel,
    action_button_rects,
    action_button_widths,
    lyric_status_rect,
)

app = QApplication.instance() or QApplication([])


def test_kind_for_entry_maps_all_states_and_prefers_edited():
    """手改副本优先于来源；五种状态都能翻译成图标 kind；空记录不画。"""
    assert ls.kind_for_entry(None) == ""
    assert ls.kind_for_entry({}) == ""
    assert ls.kind_for_entry({"state": "unknown"}) == ""
    assert ls.kind_for_entry({"state": lyr_store.STATE_GENERATED}) == ls.LYRIC_GENERATED
    for state in (lyr_store.STATE_SIDECAR, lyr_store.STATE_REFERENCE,
                  lyr_store.STATE_EMBEDDED, lyr_store.STATE_IMPORTED):
        assert ls.kind_for_entry({"state": state}) == ls.LYRIC_EXTERNAL
    assert ls.kind_for_entry({"state": lyr_store.STATE_INSTRUMENTAL}) == ls.LYRIC_INSTRUMENTAL
    assert ls.kind_for_entry({"state": lyr_store.STATE_FAILED}) == ls.LYRIC_FAILED
    # 手改过的歌词记录仍保留原 state，但图标应该显示“手改”（最值钱的那份）
    assert ls.kind_for_entry(
        {"state": lyr_store.STATE_GENERATED, "edited": True}
    ) == ls.LYRIC_EDITED


def test_status_map_only_keeps_known_states():
    data = {
        "c:/a.mp3": {"state": lyr_store.STATE_GENERATED},
        "c:/b.mp3": {"state": "weird"},
        "c:/c.mp3": {"state": lyr_store.STATE_INSTRUMENTAL},
    }
    assert ls.status_map(data) == {
        "c:/a.mp3": ls.LYRIC_GENERATED,
        "c:/c.mp3": ls.LYRIC_INSTRUMENTAL,
    }


def test_overlay_live_prefers_running_then_queued_and_does_not_mutate_base():
    """运行期状态叠在落盘状态上：正在识别 > 排队 > 已有状态；不改原字典。"""
    base = {"c:/a.mp3": ls.LYRIC_EXTERNAL, "c:/b.mp3": ls.LYRIC_GENERATED}
    out = ls.overlay_live(
        base,
        running=["c:/a.mp3"],
        queued=["c:/a.mp3", "c:/b.mp3", "c:/c.mp3"],
    )
    assert out == {
        "c:/a.mp3": ls.LYRIC_ANALYZING,
        "c:/b.mp3": ls.LYRIC_QUEUED,
        "c:/c.mp3": ls.LYRIC_QUEUED,
    }
    assert base == {
        "c:/a.mp3": ls.LYRIC_EXTERNAL,
        "c:/b.mp3": ls.LYRIC_GENERATED,
    }, "纯函数不许改调用方的状态表"


def test_status_slot_sits_left_of_heart_and_is_not_a_click_target():
    """固定宽度的说明槽在 ♥ 左边、不挤到 ♥；不放进可点击按钮字典里。"""
    row = QRectF(0, 0, 600, 40)
    widths = action_button_widths()
    rects = action_button_rects(row, move_enabled=True, widths=widths)
    box = lyric_status_rect(row, move_enabled=True, widths=widths)
    assert box.right() <= rects["fav"].left()
    assert rects["fav"].left() - box.right() >= ACTION_LYRICS_GAP - 0.5
    assert box.width() == ACTION_LYRICS_W
    assert "lyric" not in rects, "说明图标不是按钮，不能混进命中测试字典"
    assert box.top() == rects["fav"].top()


def _grab_status(kind: str, phase: float | None = None,
                 accent: QColor | None = None) -> QImage:
    image = QImage(40, 40, QImage.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    ls.paint_status(
        painter, QRectF(9, 9, 22, 22), kind,
        QColor(accent) if accent is not None else QColor(theme.ACCENT),
        phase=phase,
    )
    painter.end()
    return image


def test_every_status_kind_paints_visible_pixels_and_restores_theme():
    """七种图标都要真的画出像素；亮暗两套主题下都不抛异常、状态会还原。"""
    old_mode = theme.mode()
    try:
        for mode in (theme.MODE_DARK, theme.MODE_LIGHT):
            theme.set_mode(mode)
            for kind in (ls.LYRIC_EXTERNAL, ls.LYRIC_GENERATED, ls.LYRIC_EDITED,
                         ls.LYRIC_INSTRUMENTAL, ls.LYRIC_FAILED,
                         ls.LYRIC_ANALYZING, ls.LYRIC_QUEUED):
                image = _grab_status(kind)
                # 只要有一个不是全透明的像素就算画出来了
                assert any(
                    image.pixelColor(x, y).alpha() > 0
                    for y in range(40) for x in range(40)
                ), f"{mode}/{kind} 没有画出任何像素"
            # 空状态不画（避免“没有歌词”的每一行都多一团东西）
            image = _grab_status("")
            assert not any(
                image.pixelColor(x, y).alpha() > 0
                for y in range(40) for x in range(40)
            )
    finally:
        theme.set_mode(old_mode)


def test_analyzing_spinner_actually_rotates_with_phase():
    """转圈的“正在识别”图标要真的动：不同 phase 画出来的像素必须不一样。"""
    def pixels(image: QImage) -> tuple:
        return tuple(
            image.pixelColor(x, y).rgba()
            for y in range(40) for x in range(40)
        )

    first = _grab_status(ls.LYRIC_ANALYZING, phase=0.0)
    half = _grab_status(ls.LYRIC_ANALYZING, phase=0.5)
    again = _grab_status(ls.LYRIC_ANALYZING, phase=1.0)   # 绕回一整圈
    assert pixels(first) != pixels(half), "转圈图标不能是静止的"
    assert pixels(first) == pixels(again), "转一整圈应该回到同一帧"


def test_normal_status_icons_follow_the_accent_but_failed_stays_red():
    """T125 续：除「失败」保留警示红外，其余六种图标都跟着界面强调色走（主题自适应）。"""
    def pixels(image: QImage) -> tuple:
        return tuple(
            image.pixelColor(x, y).rgba()
            for y in range(40) for x in range(40)
        )

    cool = QColor("#4fc3f7")
    warm = QColor("#ffb74d")
    for kind in (
        ls.LYRIC_EXTERNAL, ls.LYRIC_GENERATED, ls.LYRIC_EDITED,
        ls.LYRIC_INSTRUMENTAL, ls.LYRIC_ANALYZING, ls.LYRIC_QUEUED,
    ):
        assert pixels(_grab_status(kind, phase=0.25, accent=cool)) != pixels(
            _grab_status(kind, phase=0.25, accent=warm)
        ), f"{kind} 没有跟着强调色变化"
    assert pixels(_grab_status(ls.LYRIC_FAILED, accent=cool)) == pixels(
        _grab_status(ls.LYRIC_FAILED, accent=warm)
    ), "失败图标必须保持警示红，不能跟着强调色变"


def test_panel_schedules_spinner_refresh_only_for_analyzing_rows(tmp_path):
    """转圈刷新定时器只在“正在识别”时开：排队 / 生成 / 清空都要立刻停。"""
    p1 = str(tmp_path / "a.mp3")
    panel = PlaylistPanel()
    try:
        panel.set_lyric_statuses({p1: ls.LYRIC_ANALYZING})
        assert panel._spin_timer.isActive() is True
        panel.set_lyric_statuses({p1: ls.LYRIC_QUEUED})
        assert panel._spin_timer.isActive() is False, "沙漏是静态图标，不需要定时重画"
        panel.set_row_lyric_status(p1, ls.LYRIC_ANALYZING)
        assert panel._spin_timer.isActive() is True
        panel.set_row_lyric_status(p1, ls.LYRIC_GENERATED)
        assert panel._spin_timer.isActive() is False
        panel.stop_lyric_spinner()
        assert panel._spin_timer.isActive() is False
    finally:
        panel.close()


def test_panel_stores_status_per_row_and_updates_one_row_without_rebuild(tmp_path):
    """状态放在 item 数据里；整表推送 / 单首更新都只改数据，不清空重填列表。"""
    p1 = str(tmp_path / "a.mp3")
    p2 = str(tmp_path / "b.mp3")
    panel = PlaylistPanel()
    panel.set_lyric_statuses({p1: ls.LYRIC_GENERATED, p2: ls.LYRIC_EXTERNAL})
    panel.set_playlist(Playlist([Track(path=p1), Track(path=p2)]))
    lst = panel._list
    items = [lst.item(i) for i in range(lst.count())]
    assert items[0].data(ROLE_LYRIC) == ls.LYRIC_GENERATED
    assert items[1].data(ROLE_LYRIC) == ls.LYRIC_EXTERNAL
    assert items[0].data(ROLE_KEY) == fav_store.path_key(p1)

    # 重建前记住对象身份：更新状态不应该 refresh 整张表
    identity = id(items[0])
    panel.set_row_lyric_status(p1, ls.LYRIC_EDITED)
    assert id(lst.item(0)) == identity
    assert lst.item(0).data(ROLE_LYRIC) == ls.LYRIC_EDITED
    assert lst.item(1).data(ROLE_LYRIC) == ls.LYRIC_EXTERNAL

    # 整表推送也只改数据，不换 item 对象
    panel.set_lyric_statuses({p2: ls.LYRIC_INSTRUMENTAL})
    assert id(lst.item(0)) == identity
    assert lst.item(0).data(ROLE_LYRIC) == ""
    assert lst.item(1).data(ROLE_LYRIC) == ls.LYRIC_INSTRUMENTAL
    panel.close()


def _row_status(window, path: str) -> str:
    lst = window.playlist_panel._list
    key = fav_store.path_key(path)
    for row in range(lst.count()):
        item = lst.item(row)
        if item.data(ROLE_KEY) == key:
            return str(item.data(ROLE_LYRIC) or "")
    raise AssertionError(f"列表里没有 {path}")


def test_main_window_pushes_every_lyrics_state_to_the_row(tmp_path, monkeypatch):
    """主窗口在写完歌词 / 手改 / 纯音乐 / 失败 / 后台完成时，都把图标推到对应行。"""
    import symmix.ui.main_window as mw

    monkeypatch.setattr(mw.asr, "ready", lambda: False)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", False)      # 避免测试里真起识别线程
    win = MainWindow(cfg)
    try:
        paths = []
        for name in ("a.mp3", "b.mp3", "c.mp3", "d.mp3"):
            path = tmp_path / name
            path.write_bytes(b"ID3" + b"0" * 32)
            paths.append(str(path))
        a, b, c, d = paths
        win.playlist.set_tracks([Track(path=p) for p in paths])
        win.playlist.current_index = 0
        win.playlist_panel.set_lyric_statuses(win._lyric_status_map())
        win.playlist_panel.refresh()
        assert all(_row_status(win, p) == "" for p in paths)

        # 1) 程序生成 + 2) 手改（edited 优先于 generated）
        win._write_generated_lyrics(a, [(1.0, "机器听的一句")])
        assert _row_status(win, a) == ls.LYRIC_GENERATED
        win.lyrics.set_edited(a, True)
        win._sync_lyrics(force=True)
        assert _row_status(win, a) == ls.LYRIC_EDITED

        # 3) 后台完成（quiet，不是当前曲目）也要更新那一行；判纯音乐后换图标
        win._write_generated_lyrics(b, [(1.0, "后台一句")], quiet=True)
        assert _row_status(win, b) == ls.LYRIC_GENERATED
        win._mark_instrumental(b, 0.0, quiet=True)
        assert _row_status(win, b) == ls.LYRIC_INSTRUMENTAL

        # 4) 外部歌词文件 → external
        (tmp_path / "c.lrc").write_text("[00:01.00]旁边来的词\n", encoding="utf-8")
        win.playlist.current_index = 2
        win._sync_lyrics()
        assert _row_status(win, c) == ls.LYRIC_EXTERNAL

        # 5) 分析失败 → failed（和“还没分析”区分开）
        win.lyrics.bump_attempts(d)
        win._refresh_lyric_status(d)
        assert _row_status(win, d) == ls.LYRIC_FAILED
    finally:
        win.close()
        win.deleteLater()


def test_main_window_overlays_analyzing_and_queued_on_stored_statuses(
    tmp_path, monkeypatch
):
    """正在识别的行转圈、排队的行沙漏，并且压过旧的外部 / 生成记录；任务没了就恢复。"""
    import symmix.ui.main_window as mw

    monkeypatch.setattr(mw.asr, "ready", lambda: False)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", False)      # 避免测试里真起识别线程
    cfg.set("lyrics_parallel", 1)
    win = MainWindow(cfg)

    class FakeJob:
        def __init__(self) -> None:
            self.interrupted = False

        def isRunning(self) -> bool:            # noqa: N802 - 模拟 QThread
            return True

        def requestInterruption(self) -> None:  # noqa: N802 - 模拟 QThread
            self.interrupted = True

    try:
        paths = []
        for name in ("a.mp3", "b.mp3"):
            path = tmp_path / name
            path.write_bytes(b"ID3" + b"0" * 32)
            paths.append(str(path))
        a, b = paths
        win.playlist.set_tracks([Track(path=p) for p in paths])
        win.playlist.current_index = 0
        win.playlist_panel.set_lyric_statuses(win._lyric_status_map())
        win.playlist_panel.refresh()

        # 已有落盘状态：A 是程序生成
        win._write_generated_lyrics(a, [(1.0, "机器听的一句")])
        assert _row_status(win, a) == ls.LYRIC_GENERATED

        # A 正在识别 → 转圈必须压过旧的 generated
        win._lyrics_jobs[win._lyrics_key(a)] = FakeJob()
        win._refresh_lyric_status(a)
        assert _row_status(win, a) == ls.LYRIC_ANALYZING
        assert win._lyric_status_map()[fav_store.path_key(a)] == ls.LYRIC_ANALYZING
        assert win.playlist_panel._spin_timer.isActive() is True

        # 并行满员（1 路被 A 占着）→ B 进队列，行尾立刻变沙漏
        win._start_lyrics_job(b)
        assert win._lyrics_queued(b) is True
        assert _row_status(win, b) == ls.LYRIC_QUEUED
        assert win._lyric_status_map()[fav_store.path_key(b)] == ls.LYRIC_QUEUED

        # 任务清掉：A 回到 generated、B 回到空状态（没有残留转圈 / 沙漏）
        win._lyrics_jobs.clear()
        win._lyrics_queue.clear()
        win._refresh_lyric_status()
        assert _row_status(win, a) == ls.LYRIC_GENERATED
        assert _row_status(win, b) == ""
        assert win.playlist_panel._spin_timer.isActive() is False

        # 整表叠加：B 在跑、A 在排队 → 队列状态同样压过 A 原有的 generated
        win._lyrics_jobs[win._lyrics_key(b)] = FakeJob()
        win._lyrics_queue = [(a, False)]
        win._refresh_lyric_status()
        assert _row_status(win, b) == ls.LYRIC_ANALYZING
        assert _row_status(win, a) == ls.LYRIC_QUEUED
    finally:
        win._lyrics_jobs.clear()
        win._lyrics_queue.clear()
        win.close()
        win.deleteLater()
