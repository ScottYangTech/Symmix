"""「对比」右键固定会话 + 2~5 行自适应（T155）的回归测试。

钉五件事：
1. 右键菜单只列出**当前合法**的对比动作（同级、不置灰）：不合法的直接不出现，
   当前已在选中组里时也不重复显示「跟当前播放音乐比对」；
2. 固定组只画选中的那 N 首（当前播放排第 1，不补行）；「对比这 N 个」需要时自动播放选中项第 1 首；
3. 会话是**临时**的：绝不改写保存的 `compare_rows`，也不把临时打开写进 `compare_mode`；
4. 播放离开这一组 / 重扫后成员消失（不足 2 首）/ 用户关掉开关时退出会话并恢复原样；
5. 行数越少行越高：2 行 96 / 3 行 76 / 4~5 行 52，振幅上限 32 / 24 / 16，同屏等高等幅。
"""
from __future__ import annotations

import json
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import (  # noqa: E402
    COMPARE_ROWS_DEFAULT,
    COMPARE_ROWS_MAX,
    COMPARE_ROWS_MIN,
    DEFAULTS,
    Config,
)
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.viz import NextUpPanel  # noqa: E402

SR = 8000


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


def make_tracks(folder, count: int = 8) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    t = np.arange(int(SR * 0.25)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.25).astype(np.float32)
    for i in range(count):
        sf.write(str(folder / f"track{i:02d}.wav"), np.stack([sig, sig], axis=1), SR)


def open_window(app, tmp_path, *, rows: int = 3, compare_mode: bool = False, count: int = 8):
    music = tmp_path / "music"
    make_tracks(music, count)
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("compare_mode", compare_mode)
    cfg.set("compare_rows", rows)
    cfg.set("play_mode", "sequential")
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    assert len(win.playlist.tracks) == count
    pump(app, 0.15)
    return win, cfg_path


@pytest.fixture()
def window(app, tmp_path, monkeypatch):
    win, cfg_path = open_window(app, tmp_path)
    loaded: list[str] = []

    class _FakeEngine:
        def __init__(self, real):
            self._real = real
            self.path = None
            self.duration = 0.0
            self.position = 0.0
            self.peaks = None
            self.peaks_ready = False

        def load(self, path, autoplay=True, start=0.0):
            loaded.append(str(path))
            self.path = str(path)

        def __getattr__(self, name):
            return getattr(self._real, name)

    fake = _FakeEngine(win.engine)
    monkeypatch.setattr(win, "engine", fake)
    win.next_panel.set_engine(fake)
    yield win, loaded, cfg_path
    win.close()


def _actions(menu):
    return {act.text(): act for act in menu.actions() if act.text()}


# ---------------------------------------------------------------- 配置范围 / 迁移
def test_config_default_is_two_rows_and_range_is_2_to_5():
    assert (COMPARE_ROWS_MIN, COMPARE_ROWS_MAX, COMPARE_ROWS_DEFAULT) == (2, 5, 2)
    assert DEFAULTS["compare_rows"] == 2
    assert DEFAULTS["version"] >= 25


def test_migration_clamps_old_compare_rows_to_the_new_range(tmp_path):
    """v24 的老配置：3 原样保留、10/6 夹到 5、非法值回默认 2。"""
    def migrate(payload: dict):
        path = tmp_path / ("cfg_%d.json" % abs(hash(json.dumps(payload, sort_keys=True))))
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return Config(str(path))

    assert migrate({"version": 24, "compare_rows": 3}).get("compare_rows") == 3
    assert migrate({"version": 24, "compare_rows": 10}).get("compare_rows") == 5
    assert migrate({"version": 24, "compare_rows": 6}).get("compare_rows") == 5
    assert migrate({"version": 24, "compare_rows": "bogus"}).get("compare_rows") == 2


# ---------------------------------------------------------------- 右键菜单
def test_menu_lists_only_valid_compare_actions(app, window):
    """不合法的对比项整条不出现（不置灰）；选 1 首不会冒出「对比这 1 个音乐」。

    用户实测：选中 5 首时「跟当前播放音乐比对」还占着一行（置灰但看着像能用），
    选中 1 首时又多出「对比这 1 个音乐」——两者都该直接不显示。
    """
    win, _loaded, _cfg_path = window

    def compare_actions(indices):
        paths = [win.playlist.tracks[i].path for i in indices]
        menu = win.track_context_menu(paths, indices)
        acts = _actions(menu)
        expected = {"跟当前播放音乐比对", "对比这 %d 个音乐" % len(indices)}
        shown = {name for name in expected if name in acts}
        for name in shown:
            # 同级动作（不是子菜单），而且能出现的必须可点（不靠置灰）
            assert acts[name].menu() is None
            assert acts[name].isEnabled(), "能出现的对比动作必须可点"
        texts = [act.text() for act in menu.actions() if act.text()]
        actual = {
            text
            for text in texts
            if text == "跟当前播放音乐比对" or text.startswith("对比这 ")
        }
        assert actual == shown, "菜单里只能出现合法的那几条对比动作"
        assert not menu.actions()[-1].isSeparator(), "没有合法对比项时不能留下空分隔线"
        return shown

    # 没在播放：只能「对比选中的 2~5 首」；1 首 / 6 首连这一项都不出现
    assert compare_actions([0]) == set()
    assert compare_actions([0, 1]) == {"对比这 2 个音乐"}
    assert compare_actions([0, 1, 2, 3, 4]) == {"对比这 5 个音乐"}
    assert compare_actions([0, 1, 2, 3, 4, 5]) == set()

    win.play_index(2, autoplay=False)
    # 当前在选中组里：只保留「对比这 N 个」（它会保留当前并排第 1，前者重复，不显示）；
    # 只选当前 1 首或超过 5 首都不显示
    assert compare_actions([2]) == set()
    assert compare_actions([0, 2]) == {"对比这 2 个音乐"}
    assert compare_actions([0, 1, 2, 3, 4]) == {"对比这 5 个音乐"}
    assert compare_actions([0, 1, 2, 3, 4, 5]) == set()
    # 当前不在选中组里：选 1~4 首可以「跟当前播放」；2~4 首两项都出现；
    # 选满 5 首时当前 + 选中会变成 6 首（超上限），前者直接不出现；6 首都不出现
    assert compare_actions([0]) == {"跟当前播放音乐比对"}
    assert compare_actions([0, 1]) == {"跟当前播放音乐比对", "对比这 2 个音乐"}
    assert compare_actions([0, 1, 3, 4]) == {"跟当前播放音乐比对", "对比这 4 个音乐"}
    assert compare_actions([0, 1, 3, 4, 5]) == {"对比这 5 个音乐"}
    assert compare_actions([0, 1, 3, 4, 5, 6]) == set()


def test_menu_action_trigger_starts_a_fixed_session(app, window):
    win, _loaded, cfg_path = window
    win.play_index(4, autoplay=False)
    indices = [1, 6]
    menu = win.track_context_menu(
        [win.playlist.tracks[i].path for i in indices], indices
    )
    _actions(menu)["跟当前播放音乐比对"].trigger()
    pump(app, 0.2)
    assert win.next_panel.row_count == 3
    assert win.next_panel.targets == [4, 1, 6, None, None]
    assert Config(cfg_path).get("compare_rows") == 3, "临时会话不许写保存的默认条数"


# ---------------------------------------------------------------- 固定对比语义
def test_compare_with_current_puts_current_first_and_never_writes_config(app, window):
    win, _loaded, cfg_path = window
    win.play_index(4, autoplay=False)
    assert win.compare_with_current([1, 6]) is True
    pump(app, 0.2)
    assert win.next_panel.row_count == 3
    assert win.next_panel.targets == [4, 1, 6, None, None]
    assert win.chk_compare.isChecked() is True
    assert win._fixed_compare_paths is not None
    saved = Config(cfg_path)
    assert saved.get("compare_mode") is False, "原本关着对比：临时打开不许落盘"
    assert saved.get("compare_rows") == 3

    # 用户亲手关掉开关：会话结束，配置仍然是关
    win.chk_compare.setChecked(False)
    pump(app, 0.2)
    assert win._fixed_compare_paths is None
    assert win.next_panel.row_count == 0
    assert win.cfg.get("compare_mode") is False


def test_compare_selected_autoplays_first_selected_and_shows_exactly_that_set(app, window):
    win, loaded, _cfg_path = window
    # 传进顺序故意打乱：清洗后按列表顺序，第 1 首 = 列表里靠前的那一首
    assert win.compare_selected([5, 2, 7]) is True
    pump(app, 0.2)
    assert win.playlist.current_index == 2
    assert loaded and loaded[-1] == win.playlist.tracks[2].path, "没选中当前歌时自动播第 1 首"
    assert win.next_panel.row_count == 3
    assert win.next_panel.visible_rows == 3
    assert win.next_panel.targets == [2, 5, 7, None, None], "固定组只画这 3 首，不补行"
    assert win.next_panel.rows()[0].is_current is True


def test_compare_selected_keeps_current_if_it_is_in_the_set(app, window):
    win, loaded, _cfg_path = window
    win.play_index(4, autoplay=False)
    loaded.clear()
    assert win.compare_selected([1, 4, 6]) is True
    pump(app, 0.2)
    assert win.playlist.current_index == 4, "当前播放已在选中组里：不重新起播"
    assert not loaded
    assert win.next_panel.targets == [4, 1, 6, None, None]


def test_temp_session_keeps_saved_row_count_and_restores_normal_auto_compare(app, window):
    """保存默认 3 → 临时对比 5 → 退出后仍是 3（不变量 44）。"""
    win, _loaded, cfg_path = window
    win.cfg.set("compare_mode", True)
    win.set_compare_mode(True, save=False)
    win.play_index(2, autoplay=False)
    pump(app, 0.2)
    assert win._compare_rows == 3

    assert win.compare_selected([0, 1, 2, 3, 4]) is True
    pump(app, 0.2)
    assert win.next_panel.row_count == 5
    assert win.next_panel.targets == [2, 0, 1, 3, 4]
    assert win.cfg.get("compare_rows") == 3, "临时 5 行不能改写保存的 3"

    # 播放离开这一组 → 退出固定会话，回到普通自动对比（还是保存的 3 行）
    win.play_index(7, autoplay=False)
    pump(app, 0.3)
    assert win._fixed_compare_paths is None
    assert win.chk_compare.isChecked() is True, "本来开着对比：退出后仍是开着"
    assert win.next_panel.row_count == 3
    assert win.next_panel.fixed_paths is None
    assert win.cfg.get("compare_rows") == 3
    assert Config(cfg_path).get("compare_rows") == 3


def test_fixed_compare_reorders_when_clicking_another_member(app, window):
    """固定组里点另一首：仍是同一组，只是当前播放移到第 1 条。"""
    win, _loaded, _cfg_path = window
    assert win.compare_selected([1, 3, 5]) is True
    pump(app, 0.2)
    assert win.next_panel.targets == [1, 3, 5, None, None]
    win.play_index(5, autoplay=False)
    pump(app, 0.2)
    assert win._fixed_compare_paths is not None, "还在同一组里，不该退出会话"
    assert win.next_panel.targets == [5, 1, 3, None, None]


def test_fixed_compare_exits_when_members_vanish_after_rescan(app, window):
    win, _loaded, _cfg_path = window
    assert win.compare_selected([2, 4, 6]) is True
    pump(app, 0.2)
    assert win.next_panel.row_count == 3
    # 重扫后只剩当前这首歌还在（另外两个固定成员没了）：退出会话并收起
    tracks = win.playlist.tracks
    win.playlist.set_tracks([tracks[2]], keep_current=True)
    win._refresh_preview()
    pump(app, 0.2)
    assert win._fixed_compare_paths is None
    assert win.chk_compare.isChecked() is False, "本来关着对比：退出时整块收起"
    assert win.next_panel.row_count == 0


# ---------------------------------------------------------------- 自适应行高 / 振幅
def test_adaptive_row_heights_and_amplitude_caps(app, tmp_path):
    """行越少每行越大，同屏等高等幅；4~5 行回到常规 52px / 16px。"""
    expect = {
        2: (96.0, 32.0),
        3: (76.0, 24.0),
        4: (52.0, 16.0),
        5: (52.0, 16.0),
    }
    for rows, (max_h, amp_cap) in expect.items():
        win, _cfg_path = open_window(app, tmp_path / f"r{rows}", rows=rows, count=8)
        try:
            win.set_compare_mode(True, save=False)
            win.play_index(0, autoplay=False)
            pump(app, 0.25)
            panel = win.next_panel
            visible = [r for r in panel.rows() if r.isVisibleTo(panel)]
            assert len(visible) == rows
            assert max(r.height() for r in visible) <= int(max_h), (
                f"{rows} 行的行高不应超过 {max_h}px"
            )
            assert len({r.height() for r in visible}) == 1, "同屏必须等高"
            assert {round(r._amp_cap, 1) for r in visible} == {amp_cap}, (
                f"{rows} 行的振幅上限应为 {amp_cap}px"
            )
            assert NextUpPanel.row_max_height(rows) == max_h
            assert NextUpPanel.row_amp_cap(rows) == amp_cap
        finally:
            win.close()


def test_two_rows_are_taller_than_three_and_many(app, tmp_path):
    """同一窗口下：2 行 > 3 行 > 4/5 行（不是只把上限表写死、实际还是 52px）。"""
    heights = {}
    for rows in (2, 3, 4, 5):
        win, _cfg_path = open_window(app, tmp_path / f"h{rows}", rows=rows, count=8)
        try:
            win.set_compare_mode(True, save=False)
            win.play_index(0, autoplay=False)
            pump(app, 0.25)
            panel = win.next_panel
            visible = [r for r in panel.rows() if r.isVisibleTo(panel)]
            heights[rows] = visible[0].height()
        finally:
            win.close()
    assert heights[2] > heights[3] > heights[4], heights
    # 4~5 行是同一档（上限 52px）；1200×680 下 5 行可能因总高度不够略收缩，
    # 但绝不允许反过来比 4 行更高。
    assert heights[4] >= heights[5], heights
    assert max(heights[4], heights[5]) <= int(NextUpPanel.ROW_MAX_H_MANY), heights
