"""波形配色可选（预设色板）的回归测试。

需求：能换波形颜色，但**只给预设、不给自由取色**——波形是长时间盯着看的东西，
调色盘里挑出来的纯红 / 纯蓝在深色底上晃眼，看久了累。所以这里钉六件事：

1. 十八个预设的亮度 / 饱和度都在护眼区间内（0.45 ≤ L ≤ 0.75，S ≤ 0.80），
   以后谁往色板里加个荧光色，这条会先拦住；
2. **任意两个预设的色相至少差 10°**（中性灰不参与）：下拉框里得一眼挑出区别，
   加新色时不许挤在已有颜色旁边；
3. 认不出的预设名（手改 config.json 写错）退回默认护眼绿，不许抛异常、不许变透明；
4. 动态波形（VizWidget）与整曲波形（WaveformBar）**各用各的颜色**，
   但「对比」面板那一摞必须和整曲波形同色（一屏只出现一种静态波形色，
   否则同一时刻的波峰换个颜色，看着像“另一首更响”）；
5. 三个自绘控件都真的能按新颜色画出来（离屏 grab，不能崩）；
6. 设置窗口读配置、保存写回配置，英文界面下预设名也是英文。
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
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.config import DEFAULTS, Config  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui.i18n_catalog import CATALOG  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.settings_dialog import SettingsDialog  # noqa: E402
from symmix.ui.viz import MiniWaveform, VizWidget, WaveformBar  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst
    i18n.set_language(i18n.ZH)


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


def has_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in str(text))


def fake_peaks() -> np.ndarray:
    """一条假波形：够画出亮线和播放头就行。"""
    xs = np.linspace(0, 2 * np.pi, 256)
    amp = (0.15 + 0.6 * np.abs(np.sin(xs))).astype(np.float32)
    return np.stack([-amp, amp], axis=1)



# ---------------------------------------------------------------- 色板本身
def test_presets_are_easy_on_the_eyes():
    """预设色必须落在护眼区间：够亮看得清，又不至于像荧光色那样扎眼。"""
    # 三处配色的**缺省值**现在是「随机」（不是某个固定色），所以"默认色"必须能解析成
    # 一个真色号，而不是直接去色板里找 —— `random` 不在色板表里（T83）。
    for key in (theme.DEFAULT_WAVE_COLOR, theme.DEFAULT_BAR_COLOR, theme.DEFAULT_UI_ACCENT):
        assert key == theme.RANDOM_PRESET, f"默认配色应当是「随机」，实际 {key!r}"
        assert QColor(theme.wave_preset(key)).isValid(), "「随机」的兜底色不是合法色值"
    assert theme.FALLBACK_PRESET in theme.WAVE_PRESETS
    assert set(theme.WAVE_PRESET_ORDER) == set(theme.WAVE_PRESETS)
    for key in theme.WAVE_PRESET_ORDER:
        col = QColor(theme.WAVE_PRESETS[key])
        assert col.isValid(), f"预设 {key} 不是合法色值：{theme.WAVE_PRESETS[key]}"
        assert 0.45 <= col.lightnessF() <= 0.75, (
            f"预设 {key}（{theme.WAVE_PRESETS[key]}）亮度 {col.lightnessF():.2f} 不在 0.45~0.75："
            "太暗看不清波形、太亮刺眼"
        )
        assert col.hslSaturationF() <= 0.80, (
            f"预设 {key}（{theme.WAVE_PRESETS[key]}）饱和度 {col.hslSaturationF():.2f} 超过 0.80："
            "荧光色看久了累眼"
        )
        assert theme.WAVE_PRESET_LABELS[key].strip(), f"预设 {key} 没有中文名（设置窗口会显示空项）"


def test_presets_are_far_apart_on_the_colour_wheel():
    """十八个预设在下拉框里得一眼分得出来：任意两个的色相至少差 10°。

    为什么钉这条：色板是给"想换个心情"的用户挑的，两个只差几度的颜色摆在一起
    等于摆设（选哪个都看不出变化）。现有最挤的一对是琥珀 39° / 浅黄 49°（差 10°），
    所以门槛就是 10°；中性灰（素白，饱和度 0.14）不参与比较 —— 它本来就是"不要颜色"。
    T95 补那 6 个色时最挤的是橄榄绿 77° vs 琥珀 39°（差 38°）与薄荷绿 163° vs
    护眼绿 145°（差 18°），补进来的都是真空档，不是往已有颜色旁边挤。
    """
    hues = {
        key: QColor(theme.WAVE_PRESETS[key]).hue()
        for key in theme.WAVE_PRESET_ORDER
        if QColor(theme.WAVE_PRESETS[key]).hslSaturationF() > 0.2
    }
    assert len(hues) >= 17, "色彩预设太少（中性灰不算）"
    tight = []
    for i, a in enumerate(sorted(hues)):
        for b in sorted(hues)[i + 1:]:
            diff = abs(hues[a] - hues[b])
            diff = min(diff, 360 - diff)
            if diff < 10:
                tight.append(f"{a}({hues[a]}°) vs {b}({hues[b]}°) 只差 {diff}°")
    assert not tight, "有两个预设的色相挤在一起（下拉框里分不出来）：" + "；".join(tight)
    # 用户在 T95 定下 18 个，改数量请同时改 README / AGENTS 里的说明
    assert len(theme.WAVE_PRESET_ORDER) == 18


def test_clay_is_not_the_error_red():
    """陶土是低饱和砖红，不能撞上顶部提示条那条报错红。

    报错红 `#ff4d4f` 是 S 1.00 的鲜红 —— 波形用同一个红，用户会以为"这首歌出错了"。
    这里按饱和度 / 亮度各自拉开距离：陶土必须明显更暗、更不饱和。
    """
    clay = QColor(theme.WAVE_PRESETS["clay"])
    error = QColor("#ff4d4f")          # symmix/ui/notice.py 的 #noticeText
    assert clay.hslSaturationF() <= 0.60, "陶土又开始往鲜红走了"
    assert clay.lightnessF() <= 0.68, "陶土太亮，暗底上会和报错红混淆"
    assert error.hslSaturationF() - clay.hslSaturationF() >= 0.30, (
        "陶土与报错红的饱和度差得不够，两者会被读成同一个意思"
    )


def test_unknown_preset_falls_back_to_green():
    """手改 config.json 把配色写成不存在的名字：退回护眼绿，不许崩、不许画出全透明波形。

    `random` 也走这条路：它必须由**主窗口**解析成真色号（`_color_name`），
    直接喂给 `wave_preset()` 时只能拿到兜底色 —— 绝不能 KeyError。
    """
    default = theme.WAVE_PRESETS[theme.FALLBACK_PRESET]
    for bad in ("hotpink", "", None, "  ", 42, "#123456", theme.RANDOM_PRESET):
        assert theme.wave_preset(bad) == default, f"{bad!r} 没有退回兜底色"
    assert theme.wave_preset("CYAN") == theme.WAVE_PRESETS["cyan"], "预设名应当大小写不敏感"


# ---------------------------------------------------------------- 控件
def test_widgets_repaint_with_the_new_color(app):
    """三个自绘控件换成新颜色后都要能正常画（离屏 grab），非法色值保持原样。"""
    wave = fake_peaks()

    viz = VizWidget()
    viz.resize(420, 160)
    viz.set_mode("spectrum")          # 频谱这条路颜色用得最多（渐变 / 峰值帽 / 底影）
    viz.set_color(theme.WAVE_PRESETS["cyan"])
    assert viz._wave_color.name() == QColor(theme.WAVE_PRESETS["cyan"]).name()
    assert not viz.grab().isNull()

    bar = WaveformBar()
    bar.resize(520, 76)
    bar.set_peaks(wave)
    bar.set_color(theme.WAVE_PRESETS["amber"])
    assert bar._wave_color.name() == QColor(theme.WAVE_PRESETS["amber"]).name()
    assert not bar.grab().isNull()

    row = MiniWaveform(2)
    row.resize(520, 40)
    row.set_track("t", "C:/music/t.wav", "0:30", peaks=wave)
    row.set_color(theme.WAVE_PRESETS["violet"])
    assert row._wave_color.name() == QColor(theme.WAVE_PRESETS["violet"]).name()
    assert not row.grab().isNull()

    before = row._wave_color.name()
    row.set_color("definitely-not-a-color")
    assert row._wave_color.name() == before, "非法色值不该把波形画成透明"

    for w in (viz, bar, row):
        w.close()

# ---------------------------------------------------------------- 主窗口
def open_window(app, tmp_path, wave: str = "cyan", bar: str = "amber"):
    music = tmp_path / "music"
    make_tracks(music)
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("compare_mode", True)
    cfg.set("compare_rows", 5)
    cfg.set("viz_color_wave", wave)
    cfg.set("viz_color_bar", bar)
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    pump(app, 0.2)
    return win


def test_live_and_track_colors_are_independent(app, tmp_path):
    """动态波形和整曲波形各用各的颜色：上面还是青色时，下面已经是琥珀色。"""
    win = open_window(app, tmp_path, wave="cyan", bar="amber")
    try:
        expect_wave = QColor(theme.WAVE_PRESETS["cyan"]).name()
        expect_bar = QColor(theme.WAVE_PRESETS["amber"]).name()
        assert win.viz._wave_color.name() == expect_wave
        assert win.waveform._wave_color.name() == expect_bar
        assert expect_wave != expect_bar
    finally:
        win.close()


def test_compare_rows_share_the_track_waveform_color(app, tmp_path):
    """「对比」面板是整曲波形的复制品：同屏 5 条必须同色，并且跟着 viz_color_bar 走。"""
    win = open_window(app, tmp_path, wave="cyan", bar="violet")
    try:
        expect = QColor(theme.WAVE_PRESETS["violet"]).name()
        rows = win.next_panel.rows()
        assert len(rows) == 5
        assert {r._wave_color.name() for r in rows} == {expect}, (
            "对比面板里出现了两种颜色：同一时刻的波峰换个色，会被误读成“另一首更响”"
        )
        # 换了预设以后老行也要跟着变（不是只有新建的行生效）
        win.cfg.set("viz_color_bar", "gray")
        win._apply_wave_colors()
        assert {r._wave_color.name() for r in win.next_panel.rows()} == {
            QColor(theme.WAVE_PRESETS["gray"]).name()
        }
        # 手改配置写错名字：整块退回护眼绿，不许留一半旧色
        win.cfg.set("viz_color_wave", "  nope  ")
        win._apply_wave_colors()
        assert win.viz._wave_color.name() == QColor(theme.WAVE_PRESETS["green"]).name()
    finally:
        win.close()


# ---------------------------------------------------------------- 设置窗口
def test_settings_dialog_reads_and_saves_colors(app, tmp_path):
    """设置窗口：下拉框显示当前配置，保存把新预设写回 config.json。"""
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("viz_color_wave", "violet")
    cfg.set("viz_color_bar", "gray")
    cfg.save()

    dialog = SettingsDialog(Config(cfg_path))
    try:
        assert dialog.color_wave.currentData() == "violet"
        assert dialog.color_bar.currentData() == "gray"
        # 三颗都多一项「随机（默认）」，而且排在第一（T83）
        for box in (dialog.color_wave, dialog.color_bar, dialog.color_accent):
            assert box.count() == len(theme.WAVE_PRESET_ORDER) + 1
            assert box.itemData(0) == theme.RANDOM_PRESET
        dialog.color_wave.setCurrentIndex(dialog.color_wave.findData("cyan"))
        dialog.color_bar.setCurrentIndex(dialog.color_bar.findData("green"))
        dialog._save()
        assert dialog.cfg.get("viz_color_wave") == "cyan"
        assert dialog.cfg.get("viz_color_bar") == "green"
        assert QColor(theme.wave_preset(dialog.cfg.get("viz_color_bar"))).isValid()
    finally:
        dialog.close()


def test_the_three_colour_boxes_share_one_order(app, tmp_path):
    """三颗配色下拉框（动态波形 / 整曲波形 / 界面强调色）的次序必须一模一样（T95）。

    用户在 T95 明确要求：「三处颜色下拉单里面的内存次序一致」。三颗都靠
    `fill_wave_colors()` 按 `theme.WAVE_PRESET_ORDER` 填，所以这里逐项比对：
    同一位置必须是同一个预设键、同一段文字 —— 谁哪天给某一颗单独排了序（比如
    "强调色就把最常用的几个放前面"），用户在三颗之间来回看就会对不上号。

    顺序本身也钉住：**按色环走一圈**（绿 → 薄荷 → 青 → 湖蓝 → 蓝 → 靛 → 紫 →
    藕紫 → 品红 → 藕粉 → 玫瑰红 → 陶土 → 杏橙 → 琥珀 → 浅黄 → 橄榄绿 → 鼠尾草绿 →
    素白），「随机（默认）」永远排第 0 位。
    """
    dialog = SettingsDialog(Config(str(tmp_path / "config.json")))
    try:
        boxes = (dialog.color_wave, dialog.color_bar, dialog.color_accent)
        orders = []
        for box in boxes:
            orders.append([box.itemData(i) for i in range(box.count())])
        assert orders[0] == orders[1] == orders[2], "三颗配色下拉框的次序不一致"
        assert orders[0][0] == theme.RANDOM_PRESET, "「随机（默认）」必须排第一"
        assert tuple(orders[0][1:]) == theme.WAVE_PRESET_ORDER
        assert orders[0][1:] == [
            "green", "mint", "cyan", "aqua", "sky", "indigo", "violet", "plum",
            "magenta", "pink", "rose", "clay", "orange", "amber", "yellow",
            "olive", "sage", "gray",
        ]
        texts = [[box.itemText(i) for i in range(box.count())] for box in boxes]
        assert texts[0] == texts[1] == texts[2], "三颗下拉框同一位置的文字不一致"
    finally:
        dialog.close()



    """英文界面里配色项与五个预设名都必须是英文（混中文等于没翻译）。"""
    for key in theme.WAVE_PRESET_ORDER:
        label = theme.WAVE_PRESET_LABELS[key]
        assert label in CATALOG, f"词表里缺预设名：{label}"
        assert not has_cjk(CATALOG[label]), f"{label} 的英文译文里混进了中文"
    for text in ("动态波形颜色", "整曲波形颜色"):
        assert text in CATALOG and not has_cjk(CATALOG[text])

    i18n.set_language(i18n.EN)
    try:
        dialog = SettingsDialog(Config(str(tmp_path / "config.json")))
        try:
            labels = [dialog.color_wave.itemText(i) for i in range(dialog.color_wave.count())]
            assert labels and not any(has_cjk(t) for t in labels), f"英文界面里配色是中文：{labels}"
            assert "Amber" in labels
            assert not has_cjk(dialog.color_hint.text()), (
                f"色值提示在英文界面里还是中文：{dialog.color_hint.text()}"
            )
        finally:
            dialog.close()
    finally:
        i18n.set_language(i18n.ZH)


def test_old_config_without_color_keys_gets_defaults(tmp_path):
    """老用户的 config.json 里没有这几个键：读出来必须是新的默认值（三处都「随机」）。

    迁移之后三处配色全是哨兵值 `random`（用户定的："缺省的话三个颜色都是随机变化的"）——
    屏幕上真正的色号由主窗口每次启动抽一次，抽到哪个不落盘。
    """
    path = tmp_path / "config.json"
    path.write_text('{"version": 3, "music_dirs": [], "volume": 0.5}', encoding="utf-8")
    cfg = Config(str(path))
    assert cfg.get("viz_color_wave") == theme.DEFAULT_WAVE_COLOR == theme.RANDOM_PRESET
    assert cfg.get("viz_color_bar") == theme.DEFAULT_BAR_COLOR == theme.RANDOM_PRESET
    assert cfg.get("ui_accent") == theme.DEFAULT_UI_ACCENT == theme.RANDOM_PRESET
    # 「随机」不是颜色，喂给 wave_preset 只能拿到兜底色（调用方必须先过 _color_name）
    assert theme.wave_preset(cfg.get("viz_color_wave")) == theme.WAVE_PRESETS[theme.FALLBACK_PRESET]


def test_v2_config_upgrades_to_the_new_default_colors(tmp_path):
    """老配置（version 2，配色都还停在老默认的 green）升级后就是「随机」。

    只动"还是老默认"的那几个值：已经选过别的预设的用户，配的什么就还是什么 ——
    升级不该把人家挑好的颜色换掉（T70 / T83）。版本号也一起升到当前版本（现为 7），
    别每次启动都迁移一遍。
    """
    path = tmp_path / "config.json"
    path.write_text(
        '{"version": 2, "viz_color_wave": "green", "viz_color_bar": "green", "ui_accent": "green"}',
        encoding="utf-8",
    )
    cfg = Config(str(path))
    assert cfg.get("version") == DEFAULTS["version"]
    assert cfg.get("viz_color_wave") == theme.RANDOM_PRESET
    assert cfg.get("viz_color_bar") == theme.RANDOM_PRESET
    assert cfg.get("ui_accent") == theme.RANDOM_PRESET

    # 已经换过别的预设：一个都不许动
    path2 = tmp_path / "config2.json"
    path2.write_text(
        '{"version": 2, "viz_color_wave": "cyan", "viz_color_bar": "gray", "ui_accent": "pink"}',
        encoding="utf-8",
    )
    other = Config(str(path2))
    assert (other.get("viz_color_wave"), other.get("viz_color_bar"), other.get("ui_accent")) == (
        "cyan",
        "gray",
        "pink",
    )


# ---------------------------------------------------------------- 界面强调色
def test_stylesheet_follows_the_accent():
    """播放键 / 音量条的颜色来自预设：换色要换彻底，写错名字退回护眼绿。

    症状回归：QSS 里的悬停色 / 按下色 / 选中深色原本写死成绿，换成青蓝之后
    一悬停就变回绿色 —— 这里把它们全都钉在"同一条色系"上。
    """
    qss = theme.stylesheet("sky")
    sky = theme.WAVE_PRESETS["sky"]
    assert qss.count(sky) >= 2, "播放键与音量条都该用新的强调色"
    assert theme.ACCENT not in qss, "换色后还残留默认绿"
    assert "#3ee07f" not in qss and "#26b862" not in qss, "悬停色 / 按下色没跟着换"
    # 认不出的名字（手改 config.json 写错）→ 整套回到护眼绿
    assert theme.stylesheet("  no-such-colour ").count(theme.ACCENT) >= 2


def test_settings_dialog_reads_and_saves_accent(app, tmp_path):
    """设置窗口：强调色下拉框显示当前值，保存写回 config.json。"""
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("ui_accent", "yellow")
    cfg.save()

    dialog = SettingsDialog(Config(cfg_path))
    try:
        assert dialog.color_accent.currentData() == "yellow"
        assert dialog.color_accent.count() == len(theme.WAVE_PRESET_ORDER) + 1
        assert dialog.color_accent.itemData(0) == theme.RANDOM_PRESET
        dialog.color_accent.setCurrentIndex(dialog.color_accent.findData("plum"))
        dialog._save()
        assert dialog.cfg.get("ui_accent") == "plum"
    finally:
        dialog.close()


def test_window_applies_accent_to_qss_and_list(app, tmp_path):
    """主窗口把强调色落到整套 QSS 上，行尾按钮也跟着换色。

    样式表套在**主窗口自己**身上（T72），所以验 `win.styleSheet()`，不再验
    `QApplication.instance().styleSheet()`：整应用重套 QSS 会让主线程攥着 GIL
    16~18 ms，音频回调（Python 回调）抢不到时间片 → 用户听到"点一下「亮」音乐就
    吱嘎两下"。窗口作用域只要 ~4 ms，画出来的像素一模一样（对话框都挂在主窗口
    下面，跟着继承）。

    `_apply_theme()` 现在是"主题 + 强调色"一起套的那一个入口（旧名
    `_apply_ui_accent()`）；缓存里记的是 `(主题, 色值)` 二元组 —— 光比色值不够，
    亮色主题下的同一个预设名会得到更深的色值。
    """
    win = open_window(app, tmp_path)
    try:
        win.cfg.set("ui_accent", "pink")
        win._apply_theme()
        pink = QColor(theme.WAVE_PRESETS["pink"]).name()
        assert pink in win.styleSheet(), "窗口样式表没换成新强调色"
        assert win.playlist_panel._list.accent_color == pink

        # 同一个颜色再调一次：必须直接跳过（窗口自己记缓存），别白重刷一遍
        assert win._applied_theme == (theme.MODE_DARK, pink)
        win._apply_theme()
        assert win._applied_theme == (theme.MODE_DARK, pink)
    finally:
        win.close()
