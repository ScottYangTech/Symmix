"""「对比」同屏条数可配（compare_rows，2~5，默认 2）的回归测试（T155）。

需求：对比波形条数要能设（默认 2，范围 2~5），程序按条数自动重算左列各分区的
高度 —— 不能出现“设成 3 条但动态波形还占着 5 条的高度”或者“条数一变就互相压盖”。

这里钉三件事：
1. 配置写多少就露多少行（下限 2 = 正在播放 + 1 首待比较）；
2. 超出 2~5 的值一律夹回区间（有人手改 config.json 写 99 也不许把界面挤爆）；
3. 设置窗口里的数字框读的是配置、保存会把新值写回去。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.playlist import MODE_REPEAT_ALL  # noqa: E402
from symmix.ui import main_window as main_window_module  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.settings_dialog import SettingsDialog  # noqa: E402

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


def make_tracks(folder, count: int = 12) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    t = np.arange(int(SR * 0.3)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    for i in range(count):
        sf.write(str(folder / f"t{i:02d}.wav"), np.stack([sig, sig], axis=1), SR)


def open_window(app, tmp_path, rows: int, count: int = 12):
    music = tmp_path / "music"
    make_tracks(music, count)
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("compare_mode", True)
    cfg.set("compare_rows", rows)
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    assert len(win.playlist.tracks) == count
    pump(app, 0.2)
    return win


@pytest.mark.parametrize("rows", [5, 3, 2])
def test_row_count_follows_the_setting(app, tmp_path, rows):
    """配置写几条就露几条，而且高度账按“真的露出来的行数”重算。

    条数范围是 2~5（T155）：1 条时屏幕上没有"可比的第二首"，
    可界面仍会切成对比模式那套较小的行高，看着像"对比开了却没生效"。
    """
    win = open_window(app, tmp_path, rows)
    try:
        assert win._compare_rows == rows
        assert win.next_panel.row_count == rows
        # 没开始播时第 1 条没有内容，真正露出来的是“接下来的 rows-1 首”
        assert win.next_panel.visible_rows <= rows
        # 动态波形的高度被显式钉死（min == max），否则它会偷播放列表的高度
        assert win.viz.minimumHeight() == win.viz.maximumHeight()
        assert win.playlist_panel.minimumHeight() == win.playlist_panel.maximumHeight()
    finally:
        win.close()


@pytest.mark.parametrize("raw, expect", [(99, 5), (0, 2), (-3, 2), (7, 5)])
def test_out_of_range_values_are_clamped(app, tmp_path, raw, expect):
    """手改 config.json 写成 99 / 0 也不许把界面挤爆：一律夹回 2~5。"""
    win = open_window(app, tmp_path, raw)
    try:
        assert win._compare_rows == expect
        assert win.next_panel.row_count == expect
    finally:
        win.close()


def test_saving_settings_keeps_the_compare_layout(app, tmp_path, monkeypatch):
    """保存设置（只改了「移动目录」）不能把对比模式的高度账重算歪。

    症状（用户反馈）：对比模式下改一次移动目录、点保存，整列忽然往下缩一截 ——
    动态波形从 180px 缩回 104px，播放列表和左下角那行「点行尾『打开目录』…」
    被顶上去一行，底部凭空多出一条空白。
    根因：`set_compare_mode()` 先把动态波形的 min/max 重新钉成 VIZ_COMPARE_H，
    再调 `_fit_compare_frame()`，而后者因为"算出来跟上次一样"（`_fit_last`）直接返回，
    那条临时的 104px 钉法就留在了界面上（T51）。
    """
    win = open_window(app, tmp_path, 2)
    target = tmp_path / "media"
    target.mkdir()
    try:
        pump(app, 0.2)
        before = (
            win.viz.height(),
            win.playlist_panel.mapTo(win, win.playlist_panel.rect().topLeft()).y(),
        )

        class _FakeSettings:
            """只改「移动文件」的替身设置窗口（`exec()` 里改完就当用户点了保存）。"""

            def __init__(self, cfg, parent=None, *, on_rescan=None, page: str = "",
                         favorites=None, **kwargs) -> None:
                # 真的 SettingsDialog 多了 `page`（从「物化收藏」直接跳「收藏目录」页，T100），
                # 替身必须跟上，否则 `open_settings()` 传参当场 TypeError。
                # `favorites` 只给窗口**数**"这些目录里有多少条收藏"（T109），替身不用它。
                self.cfg = cfg
                self.on_rescan = on_rescan
                self.page = page
                self.favorites = favorites
                # 这次保存没动任何收藏（回执据此决定要不要说话）
                self.unfavorited = (0, 0)
                self.kept_out_of_scope = (0, 0)
                self.dropped_dirs = 0
                self.fav_error = ""

            def exec(self):        # noqa: A003 - 跟 QDialog.exec 对齐
                self.cfg.set("move_enabled", True)
                self.cfg.set("move_dir", str(target))
                return QDialog.Accepted

        monkeypatch.setattr(main_window_module, "SettingsDialog", _FakeSettings)
        win.open_settings()
        pump(app, 0.4)
        after = (
            win.viz.height(),
            win.playlist_panel.mapTo(win, win.playlist_panel.rect().topLeft()).y(),
        )
        assert after == before, "保存设置不该改变对比模式的高度分配（T51）"
        assert win.playlist_panel.minimumHeight() == win.playlist_panel.maximumHeight()
    finally:
        win.close()


def test_settings_dialog_reads_and_saves_the_row_count(app, tmp_path):
    """设置窗口：数字框显示当前值，保存后写回配置。"""
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("compare_rows", 4)
    cfg.save()

    dialog = SettingsDialog(Config(cfg_path))
    try:
        assert dialog.rows_spin.value() == 4
        assert dialog.rows_spin.minimum() == 2
        assert dialog.rows_spin.maximum() == 5
        dialog.rows_spin.setValue(3)
        dialog._save()
        assert dialog.cfg.get("compare_rows") == 3
    finally:
        dialog.close()


# --------------------------------------------------- 曲目不够时不许拿重复的凑数
def test_short_library_is_not_padded_with_repeats(app, tmp_path):
    """只有 4 首歌却设了 5 条：只露 4 行，不把同一首重复排进来。

    症状（用户反馈）：目录里就 4 首歌，设置里「对比波形条数」是上限，打开「对比」后
    左列真的画出了更多条 —— 后面几条是同一批歌循环补上的，用户一眼看出"这些是凑数的"，
    还以为是列表里多了歌。根因：`peek_next()` 在循环 / 随机模式下会绕回去接着数
    （那是"下一首真的会放什么"的正确语义），预览面板却把它当成了"后面还有新歌"。
    """
    win = open_window(app, tmp_path, 5, count=4)
    try:
        win.playlist.mode = MODE_REPEAT_ALL     # 循环模式：peek_next 会绕回列表开头
        win.playlist.set_current(0)
        win.next_panel.refresh()
        assert win.next_panel.targets == [0, 1, 2, 3, None]
        assert win.next_panel.visible_rows == 4
        shown = [idx for idx in win.next_panel.targets if idx is not None]
        assert len(shown) == len(set(shown)) == 4, "同一首不许在一屏里出现两次"
        # 高度账按 4 行算：min == max，别给已经不存在的行留位置
        assert win.next_panel.minimumHeight() == win.next_panel.maximumHeight()
    finally:
        win.close()


def test_short_library_toggle_writes_a_receipt(app, tmp_path):
    """曲目不够时，用户点开「对比」得看到一句"为什么只有 4 条"。

    不弹模态框（弹窗会把播放流程钉住），只写一条会被自动收走的回执：
    否则屏幕上比设置里少 6 条，用户会以为开关没生效 / 还没加载完。
    """
    win = open_window(app, tmp_path, 5, count=4)
    try:
        win.playlist.mode = MODE_REPEAT_ALL
        win.playlist.set_current(0)
        win.set_compare_mode(False)
        win.set_status("")
        win.set_compare_mode(True)
        text = win.status_label.text()
        assert "4" in text and "5" in text, f"回执没把首数 / 设置条数说清：{text!r}"
        assert win.status_label.isHidden() is False
    finally:
        win.close()


def test_compare_toggle_stays_quiet_when_rows_fit(app, tmp_path):
    """曲目够摆满（12 首 vs 5 条）就一个字都不写：屏幕上当场就变了，不用解释（T48）。"""
    win = open_window(app, tmp_path, 5, count=12)
    try:
        win.playlist.set_current(0)
        win.set_compare_mode(False)
        win.set_status("")
        win.set_compare_mode(True)
        assert win.status_label.text() == ""
        assert win.next_panel.visible_rows == 5
    finally:
        win.close()


def test_changing_the_row_count_explains_why_rows_are_short(app, tmp_path, monkeypatch):
    """在设置里把「对比条数」从 2 改到 5、而曲目只有 4 首：得当场说清为什么只露 4 条。

    用户报的现象：设置里写 5、左边只有 4 条，看着像"少了一条 / 还没加载出来"。
    改别的设置（移动目录、配色）仍然一个字都不写（T51），只有**这个数变了**才解释。
    """
    win = open_window(app, tmp_path, 2, count=4)
    try:
        win.playlist.set_current(0)
        win.set_status("")

        class _FakeSettings:
            """只改「对比条数」的替身设置窗口。"""

            def __init__(self, cfg, parent=None, *, on_rescan=None, page: str = "",
                         favorites=None, **kwargs) -> None:
                self.cfg = cfg
                self.on_rescan = on_rescan
                self.page = page
                self.favorites = favorites
                self.unfavorited = (0, 0)      # T109：这次保存没动收藏
                self.kept_out_of_scope = (0, 0)
                self.dropped_dirs = 0
                self.fav_error = ""

            def exec(self):        # noqa: A003 - 跟 QDialog.exec 对齐
                self.cfg.set("compare_rows", 5)
                return QDialog.Accepted

        monkeypatch.setattr(main_window_module, "SettingsDialog", _FakeSettings)
        win.open_settings()
        pump(app, 0.2)

        text = win.status_label.text()
        assert win._compare_rows == 5
        assert win.next_panel.visible_rows == 4
        assert "4" in text and "5" in text, f"没说清为什么只露 4 条：{text!r}"
    finally:
        win.close()


def test_the_hint_names_the_favorites_view(app, tmp_path):
    """在「我的收藏」视图里曲目不够时说「我的收藏」，别让用户以为整个曲库只剩这几首。"""
    win = open_window(app, tmp_path, 5, count=4)
    try:
        win.cfg.set("favorites_only_music", True)
        win.playlist.set_current(0)
        win.set_compare_mode(False)
        win.set_status("")
        win.set_compare_mode(True)
        assert "「我的收藏」" in win.status_label.text()
    finally:
        win.close()


def test_rescan_summary_explains_short_compare_rows(app, tmp_path):
    """启动 / 重扫之后也要解释：那时用户没点过开关，`_compare_short_receipt()` 没机会跑。"""
    win = open_window(app, tmp_path, 5, count=4)
    try:
        win.playlist.set_current(0)
        win.reload_library()
        assert wait_until(app, lambda: win._scan_thread is None)
        pump(app, 0.3)
        text = win.status_label.text()
        assert "4" in text and "5" in text, f"扫描摘要里没解释只露 4 条：{text!r}"
    finally:
        win.close()
