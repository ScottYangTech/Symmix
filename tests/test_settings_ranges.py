"""设置窗口里几个数字参数的**合理范围**（T68）。

用户提的两件事：
1. 「切换间隔 / 单曲时长上限 / 内存上限」这类数字框能填到 600 秒、720 分钟、8192 MB，
   那不是"灵活"，是**不知道怎么选**：范围要落在合理区间里，而且**写在标签上**让人
   一眼看见（和「对比波形条数（2~5）」同一个写法）；
2. 「状态栏提示停留时间」能填 0（= 常驻），设一次就再也收不回去 —— 范围定在 6~60 秒。

范围只有一份定义（`symmix/config.py` 顶部的常量）：标签里的数字必须和它一致，
各写一份就会出现"标签说 1~60，实际能填 600"这种自相矛盾的界面。
"""
from __future__ import annotations

import os
import re
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from symmix import engine  # noqa: E402
from symmix.config import (  # noqa: E402
    COMPARE_ROWS_MAX,
    COMPARE_ROWS_MIN,
    IMAGE_INTERVAL_MAX,
    IMAGE_INTERVAL_MIN,
    LYRICS_ONLINE_PARALLEL_MAX,
    LYRICS_ONLINE_PARALLEL_MIN,
    LYRICS_PARALLEL_MAX,
    LYRICS_PARALLEL_MIN,
    STATUS_SECONDS_MAX,
    STATUS_SECONDS_MIN,
    TRACK_MEMORY_MAX,
    TRACK_MEMORY_MIN,
    TRACK_MINUTES_MAX,
    TRACK_MINUTES_MIN,
    WAVE_RANDOM_MAX,
    WAVE_RANDOM_MIN,
    Config,
)
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.i18n_catalog import CATALOG  # noqa: E402
from symmix.ui.settings_dialog import SettingsDialog  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def make_cfg(tmp_path) -> Config:
    music = tmp_path / "music"
    images = tmp_path / "img"
    music.mkdir(exist_ok=True)
    images.mkdir(exist_ok=True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.save()
    return Config(str(tmp_path / "config.json"))


def dialog_labels(dialog: SettingsDialog) -> list[str]:
    return [w.text() for w in dialog.findChildren(QLabel)]


# --------------------------------------------------------------- 数字框的上下限
def test_spin_ranges_are_the_documented_bounds(app, tmp_path):
    """每个数字框的 setRange 都必须等于 config 里的常量（只有一份定义）。"""
    dialog = SettingsDialog(make_cfg(tmp_path))
    try:
        assert (dialog.interval.minimum(), dialog.interval.maximum()) == (
            IMAGE_INTERVAL_MIN, IMAGE_INTERVAL_MAX)
        assert (dialog.status_spin.minimum(), dialog.status_spin.maximum()) == (
            int(STATUS_SECONDS_MIN), int(STATUS_SECONDS_MAX))
        assert (dialog.long_spin.minimum(), dialog.long_spin.maximum()) == (
            TRACK_MINUTES_MIN, TRACK_MINUTES_MAX)
        assert (dialog.mem_spin.minimum(), dialog.mem_spin.maximum()) == (
            TRACK_MEMORY_MIN, TRACK_MEMORY_MAX)
        # 「对比波形条数」是 2~5（T155：1 条等于没有可比对象，5 条以上改走右键固定对比）
        assert (dialog.rows_spin.minimum(), dialog.rows_spin.maximum()) == (
            int(COMPARE_ROWS_MIN), int(COMPARE_ROWS_MAX))
        # 波形「随机」换色的间隔（T83 + 用户定的）：1~60 秒，下限放宽到 1 秒
        assert (dialog.random_spin.minimum(), dialog.random_spin.maximum()) == (
            int(WAVE_RANDOM_MIN), int(WAVE_RANDOM_MAX))
        # 并行歌词识别进程（T121）：1~5，默认 2
        assert (dialog.lyrics_parallel.minimum(), dialog.lyrics_parallel.maximum()) == (
            LYRICS_PARALLEL_MIN, LYRICS_PARALLEL_MAX)
        assert dialog.lyrics_parallel.value() == 2
        # 联网搜索并发上限（T152）：只查 LRCLIB、手动触发，1~5，默认 2
        assert (
            dialog.lyrics_online_parallel.minimum(),
            dialog.lyrics_online_parallel.maximum(),
        ) == (LYRICS_ONLINE_PARALLEL_MIN, LYRICS_ONLINE_PARALLEL_MAX)
        assert dialog.lyrics_online_parallel.value() == 2
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_labels_spell_out_the_range(app, tmp_path):
    """范围要写在标签里：用户不用先把箭头点到头才知道上界是多少。

    顺手钉住英文词表：这些标签改过字（加了「（1~60 秒）」）就得在
    `i18n_catalog.CATALOG` 里补同样一条，否则英文界面下会留半句中文。
    """
    dialog = SettingsDialog(make_cfg(tmp_path))
    try:
        texts = " | ".join(dialog_labels(dialog))
        for expected in (
            "切换间隔（1~60 秒）",
            "状态栏提示停留时间（6~60 秒）",
            "单曲时长上限（60~600 分钟）",
            "内存上限（256~4096 MB）",
            "图片缓存张数（4~24 张）",
            "对比波形条数（2~5）",
            "随机换色间隔（1~60 秒）",
            "并行识别进程（1~5）",
            "同时联网查找歌曲数（1~5）",
        ):
            assert expected in texts, f"标签里没写范围：{expected}"
            english = CATALOG.get(expected, "")
            assert english, f"词表里缺这一条：{expected}"
            assert not re.search(r"[\u4e00-\u9fff]", english), \
                f"{expected} 的英文译文里混进了中文：{english}"
    finally:
        dialog.deleteLater()
        app.processEvents()


# --------------------------------------------------------------- 手改配置也夹回
def open_window(app, tmp_path) -> MainWindow:
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("music_dirs", [])
    cfg.set("image_dirs", [])
    win = MainWindow(cfg)
    win.resize(1000, 620)
    win.show()
    pump(app, 0.2)
    return win


def test_hand_edited_interval_is_clamped(app, tmp_path):
    """手改 config.json 写个 999 秒 / 0 秒：换成 60 / 1，别转到用户看呆。"""
    win = open_window(app, tmp_path)
    try:
        win.cfg.set("image_interval", 999.0)
        win._apply_settings()
        assert win.slideshow._interval == pytest.approx(IMAGE_INTERVAL_MAX)
        win.cfg.set("image_interval", 0.0)
        win._apply_settings()
        assert win.slideshow._interval == pytest.approx(IMAGE_INTERVAL_MIN)
    finally:
        win.close()
        pump(app, 0.1)


def test_hand_edited_long_audio_limits_are_clamped(app, tmp_path):
    """分钟数 / 内存上限超界：夹回 600 分钟 / 4096 MB，而不是"越大越好"。"""
    win = open_window(app, tmp_path)
    old = engine.MAX_SECONDS
    try:
        win.cfg.set("max_track_minutes", 5000)
        win.cfg.set("max_track_memory_mb", 99999)
        win._apply_long_audio_limit()
        # 内存夹到 4096 MB 后约 405 分钟，比 600 分钟小，所以由内存说话
        assert win._long_limit == pytest.approx(engine.seconds_for_bytes(TRACK_MEMORY_MAX),
                                               rel=0.01)
        win.cfg.set("max_track_minutes", 1)          # 小于下限 5 分钟
        win.cfg.set("max_track_memory_mb", 4096)     # 内存足够 → 分钟数说话
        win._apply_long_audio_limit()
        assert win._long_limit == TRACK_MINUTES_MIN * 60
    finally:
        engine.set_max_seconds(old)
        win.close()
        pump(app, 0.1)
