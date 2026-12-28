"""界面主题（暗色 / 亮色）两套色板的回归测试。

为什么会有这个文件：加亮色主题最大的风险不是"不好看"，而是**波形看不见**——
十八个预设色都是按深色底调的（HSL 亮度 0.45~0.75），直接搬去白底，浅黄
（`#d8c56a`）的对比度只有 1.6:1，等于画了也白画。所以这里钉五件事：

1. 两套色表的键完全一致（少一个键，`stylesheet()` 会 `KeyError` 崩在启动那一步）；
2. 暗色表就是**原来的色值**（老用户升上来必须一个像素都不变）；
3. 亮色主题下每个波形预设都被压暗到对白底的对比度 ≥ 3:1，且**色相不换**
   （还是"浅黄暗一档"，不是"变成深蓝"）；
4. QSS 里不许漏色：亮色表生成的样式表里不能出现暗色的背景色（反之亦然）；
5. 配置 + 设置窗口 + 主窗口这条链能真的把主题存下来、套上去。

注意：`theme.set_mode()` 改的是**进程级全局状态**，所以每个改过它的用例都要在
finally 里还原成暗色，否则后面模块里的颜色断言会莫名其妙地挂。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.config import DEFAULTS, Config  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui.i18n_catalog import CATALOG  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.settings_dialog import SettingsDialog  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst
    i18n.set_language(i18n.ZH)


@pytest.fixture(autouse=True)
def _restore_dark():
    """每个用例结束后把全局主题还原成暗色（`theme.set_mode()` 是进程级状态）。"""
    yield
    theme.set_mode(theme.DEFAULT_THEME)


def _dominant(color: str) -> int:
    """返回最亮通道的下标（0=R 1=G 2=B）：用来验"换主题只压亮度、不换色相"。"""
    r, g, b = theme._rgb(color)
    return (r, g, b).index(max(r, g, b))


def test_both_palettes_have_the_same_keys():
    """两套色表必须一一对应：少一个键，`stylesheet()` 拼串时会 KeyError 崩在启动。"""
    dark = set(theme.PALETTES[theme.MODE_DARK])
    light = set(theme.PALETTES[theme.MODE_LIGHT])
    assert dark == light, f"两套色表的键对不上：{dark ^ light}"
    for mode_name, table in theme.PALETTES.items():
        for key, value in table.items():
            assert str(value).strip(), f"{mode_name} 的 {key} 是空值"


def test_dark_palette_is_the_original_look():
    """暗色表必须还是原来那些色号 —— 老用户升上来不许换皮。"""
    dark = theme.PALETTES[theme.MODE_DARK]
    assert dark["bg"] == "#0d0f12"
    assert dark["panel"] == "#14171c"
    assert dark["panel_hi"] == "#1b1f26"
    assert dark["border"] == "#232830"
    assert dark["text"] == "#e9edf3"
    assert dark["muted"] == "#8790a0"
    assert dark["viz_top"] == "#11151b"
    assert dark["viz_bottom"] == "#080a0d"
    assert dark["image_bg"] == "#070809"


def test_light_palette_is_actually_light():
    """亮色表得真的"亮"：背景比文字亮、文字压得住背景（否则等于只是换了个灰）。"""
    pal = theme.PALETTES[theme.MODE_LIGHT]
    assert theme._relative_luminance(pal["bg"]) > 0.7, "亮色主题的背景不够亮"
    assert theme.contrast_ratio(pal["text"], pal["bg"]) >= 7.0, "亮色主题的字对比度不够"


def test_normalize_mode_falls_back_to_dark():
    """手改 config.json 写个不认识的值：一律退回暗色，不许抛异常、不许半亮半暗。"""
    for value in ("", None, "DARK", "dark", "night", "随便写的", 3):
        assert theme.normalize_mode(value) == theme.MODE_DARK
    assert theme.normalize_mode("light") == theme.MODE_LIGHT
    assert theme.normalize_mode(" LIGHT ") == theme.MODE_LIGHT
    assert theme.normalize_mode("亮色") == theme.MODE_LIGHT


def test_wave_presets_are_readable_in_both_themes():
    """十八个预设换到亮色主题下都还看得见：对比度 ≥ 3:1，而且色相不变。

    这是本文件的核心断言。浅黄 `#d8c56a` 直接画在白底上只有 1.6:1 —— 波形等于消失。
    `theme.wave_preset(key, "light")` 会按同一色相压暗一档，这里逐个验证；
    暗色主题下必须原样返回（不然暗色用户也会被"顺手改配色"）。
    """
    for key in theme.WAVE_PRESET_ORDER:
        dark = theme.wave_preset(key, theme.MODE_DARK)
        light = theme.wave_preset(key, theme.MODE_LIGHT)
        assert dark == theme.WAVE_PRESETS[key], f"{key} 在暗色主题下不该被改动"
        ratio = theme.contrast_ratio(light, theme.WAVE_BG_LIGHT)
        assert ratio >= theme.WAVE_MIN_CONTRAST, f"{key} 在亮色主题下对比度只有 {ratio:.2f}:1"
        # 色相不换：最亮的那个通道还是同一个（黄还是黄、紫还是紫）
        assert _dominant(light) == _dominant(dark), f"{key} 换主题后色相变了"
        # 只会变暗、不会变亮（亮色主题下变亮就等于更看不见了）
        assert theme._relative_luminance(light) <= theme._relative_luminance(dark)


def test_unknown_preset_still_falls_back_in_light_mode():
    """写错预设名 + 亮色主题：退回护眼绿（也要压暗），不许变成透明 / 抛异常。"""
    fallback = theme.wave_preset("nonexistent", theme.MODE_LIGHT)
    assert fallback == theme.wave_preset(theme.DEFAULT_WAVE_COLOR, theme.MODE_LIGHT)
    assert theme.contrast_ratio(fallback, theme.WAVE_BG_LIGHT) >= theme.WAVE_MIN_CONTRAST


def test_stylesheet_does_not_leak_the_other_theme():
    """两套 QSS 必须彻底分开：亮色的样式表里不能残留暗色色号（不然会冒出黑按钮）。"""
    dark_qss = theme.stylesheet("green", theme.MODE_DARK)
    light_qss = theme.stylesheet("green", theme.MODE_LIGHT)
    assert theme.PALETTES[theme.MODE_DARK]["bg"] in dark_qss
    assert theme.PALETTES[theme.MODE_LIGHT]["bg"] in light_qss
    assert theme.PALETTES[theme.MODE_DARK]["bg"] not in light_qss
    assert theme.PALETTES[theme.MODE_LIGHT]["bg"] not in dark_qss
    # 亮色主题下的强调色是压暗过的那一档，两种模式不该给出同一个色值
    assert theme.wave_preset("yellow", theme.MODE_DARK) != theme.wave_preset("yellow", theme.MODE_LIGHT)


def test_set_mode_rewrites_module_level_colours():
    """`set_mode()` 要把 `theme.BG / TEXT / LINE …` 就地改写（自绘控件直接读它们）。"""
    theme.set_mode(theme.MODE_LIGHT)
    assert theme.BG == theme.PALETTES[theme.MODE_LIGHT]["bg"]
    assert theme.LINE == theme.PALETTES[theme.MODE_LIGHT]["line"]
    assert theme.mode() == theme.MODE_LIGHT
    theme.set_mode(theme.MODE_DARK)
    assert theme.BG == theme.PALETTES[theme.MODE_DARK]["bg"]
    assert theme.LINE == "#ffffff"


def test_config_default_is_dark():
    """新配置项默认是暗色：老配置里没有 `ui_theme` 时读出来也得是暗色（不用迁移）。"""
    assert DEFAULTS["ui_theme"] == theme.MODE_DARK
    assert theme.normalize_mode(DEFAULTS["ui_theme"]) == theme.MODE_DARK


def test_theme_labels_are_translated():
    """主题名得能双语：设置窗口里"暗色（默认）/ 亮色"在英文界面下不能还是中文。"""
    for label in theme.THEME_LABELS.values():
        assert label in CATALOG, f"主题名 {label} 没进 i18n_catalog"


def test_settings_dialog_saves_theme(app, tmp_path):
    """设置窗口能把主题存进 config（下拉框 → `_save()`）。"""
    cfg = Config(str(tmp_path / "config.json"))
    dialog = SettingsDialog(cfg, None)
    try:
        assert dialog.theme_combo.count() == len(theme.THEME_ORDER)
        assert dialog.theme_combo.currentData() == theme.MODE_DARK
        dialog.theme_combo.setCurrentIndex(dialog.theme_combo.findData(theme.MODE_LIGHT))
        dialog._save()
        assert dialog.cfg.get("ui_theme") == theme.MODE_LIGHT
    finally:
        dialog.close()


def test_window_applies_light_theme(app, tmp_path):
    """主窗口按配置套亮色主题：QSS 换成亮色底、波形色跟着变深、能再切回暗色。

    这里只真套两次样式表（`setStyleSheet` 会让整棵窗口重新 polish），
    所以只验"套上了"，具体色值由上面那些纯函数用例验。

    样式表套的是**主窗口自己**而不是 `QApplication`（T72）：整应用重套会让
    主线程攥着 GIL 十几毫秒，音频回调被饿住 → 点一次「暗 / 亮」卡两下。
    """
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("ui_theme", theme.MODE_LIGHT)
    cfg.set("volume", 0.0)
    win = MainWindow(cfg)
    try:
        assert theme.mode() == theme.MODE_LIGHT
        qss = win.styleSheet()
        assert theme.PALETTES[theme.MODE_LIGHT]["bg"] in qss, "窗口样式表没换成亮色底"
        # 三处配色的缺省值都是「随机」：屏幕上画的是"这一次抽到的那一个"，不是某个固定色。
        # 所以对照的是窗口自己抽到的预设，而不是 theme.DEFAULT_*（那是哨兵值 `random`）。
        light_wave = theme.wave_preset(win._random_colors["wave"], theme.MODE_LIGHT)
        light_bar = theme.wave_preset(win._random_colors["bar"], theme.MODE_LIGHT)
        light_accent = theme.wave_preset(win._random_colors["accent"], theme.MODE_LIGHT)
        assert win.viz._wave_color.name() == QColor(light_wave).name()
        # 三处各抽各的、界面强调色单独存，别互相串
        assert win.waveform._wave_color.name() == QColor(light_bar).name()
        assert win.playlist_panel._list.accent_color == QColor(light_accent).name()
        # 再切回暗色也要能回去（不能只单向生效）
        win.cfg.set("ui_theme", theme.MODE_DARK)
        win._apply_theme()
        assert theme.mode() == theme.MODE_DARK
        assert theme.PALETTES[theme.MODE_DARK]["bg"] in win.styleSheet()
        dark_wave = QColor(theme.wave_preset(win._random_colors["wave"], theme.MODE_DARK)).name()
        assert win.viz._wave_color.name() == dark_wave
    finally:
        theme.set_mode(theme.DEFAULT_THEME)
        win.close()


def test_transport_bar_icons_are_scaled_up_about_twenty_percent():
    """播放条图标字号要比全局 QToolButton 大一号（14 → 17px，主播放键 18 → 22px）。"""
    qss = theme.stylesheet("green", theme.MODE_DARK)
    assert "QFrame#transportBar QToolButton {\n    font-size: 17px;" in qss
    assert "QFrame#transportBar QToolButton#playButton {\n    font-size: 22px;" in qss
    assert "font-size: 14px;" in qss, "全局 QToolButton 的字号别被一起改掉"
