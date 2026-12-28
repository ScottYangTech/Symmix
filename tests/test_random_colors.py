"""波形配色的「随机」档（T83）：隔一会儿换一个预设，看腻了就自己变。

用户的原话是"这两个波形颜色现在是指定死的，加一个「随机」，再为随机设一个时间，
比如 10~60 秒自动换，会不会很酷"。这条需求里有三个容易做错的地方，正是这里钉住的：

1. **配置里存的是哨兵值 `random`，不是某个色号** —— 存了色号，重开程序就固定成那一个色，
   "随机"等于只生效一次；
2. **换主题 / 重算 QSS 时不能把随机结果冲掉** —— 否则用户点一下「暗 / 亮」，
   随机色就退回护眼绿，看着像"随机坏了"；
3. **抽签结果不落盘、也不许抽到"另一个波形正在用的那个色"** —— 两种波形同色之后，
   "哪条是实时的、哪条是整曲"只能靠形状分辨（默认配色本来就是故意错开的，T70）。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.config import (  # noqa: E402
    DEFAULTS,
    WAVE_RANDOM_MAX,
    WAVE_RANDOM_MIN,
    WAVE_RANDOM_SECONDS,
    Config,
)
from symmix.ui import i18n  # noqa: E402
from symmix.ui.color_combo import (  # noqa: E402
    CHIP_RIGHT,
    ColorCombo,
    chip_rect,
)
from symmix.ui.i18n_catalog import CATALOG  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.settings_dialog import SettingsDialog  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


@pytest.fixture(autouse=True)
def restore_dark_theme():
    """`theme.set_mode()` 是进程级的，用例结束还原暗色（同 test_theme_mode.py）。"""
    yield
    theme.set_mode(theme.DEFAULT_THEME)
    i18n.set_language(i18n.ZH)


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
    return cfg


def open_window(app, tmp_path, **colors) -> MainWindow:
    """按给定的配色打开一个主窗口（`viz_color_wave="random"` 这种）。"""
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("music_dirs", [])
    cfg.set("image_dirs", [])
    for key, value in colors.items():
        cfg.set(key, value)
    win = MainWindow(cfg)
    win.resize(1000, 620)
    win.show()
    pump(app, 0.2)
    return win


# ------------------------------------------------------------------ 配置与色板
def test_defaults_and_bounds():
    """默认 8 秒、范围 1~60 秒（用户定的）；「随机」不在色板表里（它不是一个颜色）。

    下限 1 秒是用户点名要的（"我看看 1 秒换一个色能不能接受"）：越界防护只保证
    不出现 0 / 9999，节奏快慢由用户自己拿捏。
    """
    assert DEFAULTS["viz_random_seconds"] == WAVE_RANDOM_SECONDS == 8.0
    assert (WAVE_RANDOM_MIN, WAVE_RANDOM_MAX) == (1.0, 60.0)
    assert DEFAULTS["viz_color_wave"] == DEFAULTS["viz_color_bar"] == theme.RANDOM_PRESET
    assert DEFAULTS["ui_accent"] == theme.RANDOM_PRESET, "三处配色缺省都是「随机」"
    assert theme.RANDOM_PRESET not in theme.WAVE_PRESETS, (
        "「随机」不是颜色，不许混进色板表 —— 那会让「随机」悄悄变成某个固定色"
    )


# ------------------------------------------------------------------ 下拉框与设置窗口
def test_random_item_is_first_and_has_a_gradient_chip(app):
    """配色下拉框**第一项**是「随机（默认）」，它的色块是一条多色渐变（不是某一格纯色）。

    位置是用户点名的：三颗下拉框现在都默认选它，一个默认值排在 18 个预设后面、
    要拉开列表往下滚才看得见，等于没给这个默认。
    """
    box = ColorCombo()
    box.add_random()
    for key in theme.WAVE_PRESET_ORDER:
        box.add_preset(key)
    box.resize(160, 28)
    assert box.itemData(0) == theme.RANDOM_PRESET
    assert box.itemText(0) == theme.RANDOM_LABEL == "随机（默认）"
    box.setCurrentIndex(0)
    assert box.currentData() == theme.RANDOM_PRESET
    assert box.chip_color() == theme.RANDOM_PRESET

    image = box.grab().toImage()
    rect = chip_rect(QRect(0, 0, box.width(), box.height()), box.width() - CHIP_RIGHT)
    y = rect.center().y()
    samples = {
        QColor(image.pixel(x, y)).name()
        for x in range(rect.left() + 2, rect.right() - 1)
    }
    assert len(samples) >= 3, f"「随机」的色块应该是一条渐变，实际只有 {len(samples)} 种颜色"


def test_settings_dialog_offers_random_and_interval(app, tmp_path):
    """设置窗口：三颗配色都能选「随机」（且它是第一项）；间隔那一行按需可用。"""
    dialog = SettingsDialog(make_cfg(tmp_path))
    try:
        for box in (dialog.color_wave, dialog.color_bar, dialog.color_accent):
            index = box.findData(theme.RANDOM_PRESET)
            assert index == 0, "「随机（默认）」必须排在下拉列表第一项"
            assert box.itemText(index) == theme.RANDOM_LABEL
            assert box.count() == len(theme.WAVE_PRESET_ORDER) + 1

        # 缺省三颗都是随机 → 间隔默认就可用
        assert dialog.color_wave.currentData() == theme.RANDOM_PRESET
        assert dialog.color_accent.currentData() == theme.RANDOM_PRESET
        assert dialog.random_spin.isEnabled()
        assert (dialog.random_spin.minimum(), dialog.random_spin.maximum()) == (
            int(WAVE_RANDOM_MIN), int(WAVE_RANDOM_MAX))
        assert dialog.random_spin.value() == int(WAVE_RANDOM_SECONDS)

        # 三颗都换成固定色 → 间隔灰掉（摆着一个没用的数字框更让人困惑）
        for box in (dialog.color_wave, dialog.color_bar, dialog.color_accent):
            box.setCurrentIndex(box.findData("cyan"))
        assert not dialog.random_spin.isEnabled()

        # 色号提示在选了随机之后要写「随机」，不能留空或写 `random`
        dialog.color_wave.setCurrentIndex(dialog.color_wave.findData(theme.RANDOM_PRESET))
        assert "随机" in dialog.color_hint.text()
        assert theme.RANDOM_PRESET not in dialog.color_hint.text()
    finally:
        dialog.close()


def test_settings_save_writes_the_sentinel(app, tmp_path):
    """保存：配置里写的是 `random`（哨兵值），不是某个具体色号。"""
    cfg_path = tmp_path / "config.json"
    Config(str(cfg_path)).save()
    dialog = SettingsDialog(Config(str(cfg_path)))
    try:
        dialog.color_bar.setCurrentIndex(dialog.color_bar.findData(theme.RANDOM_PRESET))
        dialog.random_spin.setValue(45)
        dialog._save()
        dialog.cfg.save()       # 真正落盘由主窗口负责（_flush_config），这里只是验证写入的值
    finally:
        dialog.close()
    saved = Config(str(cfg_path))
    assert saved.get("viz_color_bar") == theme.RANDOM_PRESET
    assert saved.get("viz_random_seconds") == 45.0


# ------------------------------------------------------------------ 主窗口
def test_random_starts_the_timer_and_rotates(app, tmp_path):
    """选了随机：定时器按配置的间隔跑起来，到点真的换一个色。"""
    win = open_window(app, tmp_path, viz_color_wave=theme.RANDOM_PRESET)
    try:
        win.cfg.set("viz_random_seconds", 12)
        win._apply_settings()
        assert win._random_timer.isActive()
        assert win._random_timer.interval() == 12 * 1000

        palette = {QColor(v).name() for v in theme.WAVE_PRESETS.values()}
        seen = set()
        for _ in range(30):
            win._rotate_random_colors()
            seen.add(win.viz._wave_color.name())
        assert len(seen) >= 6, f"30 次抽签只出现 {len(seen)} 种颜色，随机名存实亡"
        assert seen <= palette, "抽到了色板之外的色号"
    finally:
        win.close()
        pump(app, 0.1)


def test_rotation_never_repeats_the_previous_color(app, tmp_path):
    """「随机」要真的换：每一次都必须和上一次不同，否则用户盯着看就是"没反应"。"""
    win = open_window(app, tmp_path, viz_color_wave=theme.RANDOM_PRESET)
    try:
        last = win.viz._wave_color.name()
        for _ in range(20):
            win._rotate_random_colors()
            now = win.viz._wave_color.name()
            assert now != last, "抽到了和上一次一样的颜色，看起来就像随机没生效"
            last = now
    finally:
        win.close()
        pump(app, 0.1)


def test_two_random_waves_never_share_a_color(app, tmp_path):
    """两块波形都选随机时，不许抽成同一个色（否则分不出哪条是实时的）。"""
    win = open_window(
        app, tmp_path,
        viz_color_wave=theme.RANDOM_PRESET,
        viz_color_bar=theme.RANDOM_PRESET,
    )
    try:
        for _ in range(30):
            win._rotate_random_colors()
            assert win.viz._wave_color.name() != win.waveform._wave_color.name()
    finally:
        win.close()
        pump(app, 0.1)


def test_theme_switch_keeps_the_random_pick(app, tmp_path):
    """换主题（暗 → 亮）不许把随机结果冲掉：抽到的是哪个，换主题后还是那一个色相。"""
    win = open_window(app, tmp_path, viz_color_wave=theme.RANDOM_PRESET)
    try:
        picked = win._random_colors["wave"]
        assert picked in theme.WAVE_PRESETS
        win.cfg.set("ui_theme", theme.MODE_LIGHT)
        win._apply_theme()
        assert win._random_colors["wave"] == picked, "换主题时又重抽了一次（用户会看到颜色乱跳）"
        assert win.viz._wave_color.name() == QColor(
            theme.wave_preset(picked, theme.MODE_LIGHT)).name()
        win.cfg.set("ui_theme", theme.MODE_DARK)
        win._apply_theme()
    finally:
        win.close()
        pump(app, 0.1)


def test_hand_edited_interval_is_clamped(app, tmp_path):
    """手改 config.json 写 0 秒 / 9999 秒 / 坏值：夹回 1 / 60 / 默认 8。"""
    win = open_window(app, tmp_path, viz_color_wave=theme.RANDOM_PRESET)
    try:
        win.cfg.set("viz_random_seconds", 0)
        win._sync_random_timer()
        assert win._random_timer.interval() == int(WAVE_RANDOM_MIN * 1000)
        win.cfg.set("viz_random_seconds", 9999)
        win._sync_random_timer()
        assert win._random_timer.interval() == int(WAVE_RANDOM_MAX * 1000)
        win.cfg.set("viz_random_seconds", "坏值")
        win._sync_random_timer()
        assert win._random_timer.interval() == int(WAVE_RANDOM_SECONDS * 1000)
    finally:
        win.close()
        pump(app, 0.1)


# ------------------------------------------------------------------ 文案
def test_new_labels_are_translated():
    """新加的两句设置文案必须有英文，且英文里没有中文（不变量 13）。"""
    for text in (theme.RANDOM_LABEL, "随机换色间隔（1~60 秒）"):
        assert text in CATALOG, f"词表里缺这一条：{text}"
        english = CATALOG[text]
        assert not any("\u4e00" <= ch <= "\u9fff" for ch in english), (
            f"{text} 的英文译文里混进了中文：{english}"
        )


def test_about_mentions_move_and_drag(app, tmp_path):
    """「关于」要把「移动文件」和「拖目录进来」讲明白 —— 不说用户根本不知道有这两个功能。

    这两句只回答"这个按钮 / 这个手势干什么"。**别在「移动」那句里列"连歌词 / 封面"**：
    用户看的时候只想知道"能不能把歌搬走"，括号里那句反而像"要额外配点啥"（他点名的：
    "它只是把歌搬走就行了，跟歌词封面没关系"）。附属文件跟着走是 `mover.companion_files()`
    的实现细节，写在 README 里就够 —— 所以这里反过来钉住"不许再出现"。
    """
    win = open_window(app, tmp_path)
    try:
        body = win._about_body()
        assert "移动" in body and "拖到" in body
        move_line = next(
            (line for line in body.split("<br>") if "移动文件" in line), ""
        )
        assert move_line, "「关于」里找不到讲「移动文件」的那一句"
        assert "歌词" not in move_line and "封面" not in move_line, (
            "「关于」里又写回「连歌词 / 封面一起搬」了：这一句只讲搬歌"
        )
        # 歌词功能本身要写进「关于」（不变量 40）：多来源 + 本机识别 + 繁简转换；
        # T152 起在线歌词只查 LRCLIB、手动触发，所以钉「在线 / LRCLIB」。
        assert "歌词" in body and "繁" in body
        assert "在线" in body and "LRCLIB" in body and "识别" in body
    finally:
        win.close()
        pump(app, 0.1)


def test_about_never_promises_the_playlist_works_on_a_phone(app, tmp_path):
    """导出清单存的是**本机绝对路径**，「关于」里不许写"拷到手机就能听"（T97）。

    用户当场指出来的：这个程序在 Windows 上跑、音乐来自本机磁盘，导出的 M3U 里
    一行行全是 `E:\\Music\\…`，拷到手机上一条都放不出来 —— 那么写就是承诺了一个
    做不到的事。改了中文原文之后英文也要一起改（`i18n_catalog` 的键就是中文原文，
    中文一改、键不改就查不到英文，那一条会原样显示中文）。
    """
    win = open_window(app, tmp_path)
    try:
        body = win._about_body()
        assert "M3U" in body, "导出这个功能本身要留着"
        assert "手机" not in body, "「关于」里又写了「手机打开」：清单是本机路径，手机上放不出来"
    finally:
        win.close()
        pump(app, 0.1)

    from symmix.ui import i18n_catalog

    zh = (
        "收藏和自建歌单都能导出成曲目清单给这台电脑上的别的播放器用："
        "「文件」菜单 → 「导出播放列表（M3U / M3U8）…」，"
        "双击就能用 Windows 媒体播放器 / VLC 打开。"
    )
    assert zh in i18n_catalog.CATALOG, "中文原文改过了，文案表里那一项没跟着改"
    assert "phone" not in i18n_catalog.CATALOG[zh].lower()



    """强调色选了「随机」：到点换色时 QSS 必须跟着换（播放键 / 音量条真的变色了）。

    强调色是 QSS 画的，只在内存里换一个色号没用 —— 必须重新 `setStyleSheet`。
    这也是它比其他两处「贵」的地方（~4 ms），所以要确认这条链真的接上了。
    """
    win = open_window(app, tmp_path, ui_accent=theme.RANDOM_PRESET)
    try:
        first = win._applied_theme
        assert first is not None
        for _ in range(20):
            win._rotate_random_colors()
            if win._applied_theme != first:
                break
        assert win._applied_theme != first, "强调色随机了 20 次，窗口 QSS 一次都没换"
        # 列表的行尾按钮 / 选中底纹也要拿到同一个新色，别只换播放条
        assert win.playlist_panel._list.accent_color == str(win._applied_theme[1]).lower()
        assert win._random_colors["accent"] in theme.WAVE_PRESETS
    finally:
        win.close()
        pump(app, 0.1)


def test_fixed_colors_keep_the_timer_off(app, tmp_path):
    """三处都是固定色时定时器不许开（白跑一个循环，白耗 CPU）。"""
    win = open_window(
        app, tmp_path,
        viz_color_wave="cyan", viz_color_bar="amber", ui_accent="sky",
    )
    try:
        win._apply_settings()
        assert not win._random_timer.isActive()
        before = (win.viz._wave_color.name(), win.waveform._wave_color.name())
        win._rotate_random_colors()          # 手动叫一次也不该改色
        assert (win.viz._wave_color.name(), win.waveform._wave_color.name()) == before
    finally:
        win.close()
        pump(app, 0.1)
