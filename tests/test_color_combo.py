"""配色下拉框里的色块（T71）：名字和颜色必须对得上，一眼看得见。

症状回归：设置窗口那三颗配色下拉框原来只有文字（「护眼绿」「藕紫」…），
用户原话是"文字描述的是一个颜色，看起来可能是另一个颜色" —— 选色时只能靠记忆
把名字和颜色对上，选完才发现屏幕上画的是另一个色。现在每一项右端直接给一块色，
折叠状态也有，方块的颜色**就是屏幕上真正画出来的那个色值**（亮色主题下是压暗一档
的同色相色值）。
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QImage,
    QPainter,
    QPalette,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QStyle,
    QStyleOptionViewItem,
)

from symmix import theme  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui.color_combo import (  # noqa: E402
    CHIP_GAP,
    CHIP_H,
    CHIP_RIGHT,
    CHIP_W,
    COLOR_ROLE,
    ColorCombo,
    _ChipDelegate,
    _text_color,
    chip_rect,
)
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


BG = QColor("#202020")      # 测试画布底色：和任何预设色都不一样，便于找像素


def make_combo() -> ColorCombo:
    box = ColorCombo()
    for key in theme.WAVE_PRESET_ORDER:
        box.add_preset(key)
    return box


# ------------------------------------------------------------------ 数据
def test_every_item_carries_its_own_color(app):
    """每一项都带着自己的色号，而且十八个预设的颜色两两不同。"""
    box = make_combo()
    assert box.count() == len(theme.WAVE_PRESET_ORDER)
    colors = []
    for i, key in enumerate(theme.WAVE_PRESET_ORDER):
        assert box.itemData(i) == key, "业务数据（预设名）要留在 UserRole 里"
        assert box.itemData(i, COLOR_ROLE) == theme.wave_preset(key)
        colors.append(box.itemData(i, COLOR_ROLE))
    assert len(set(colors)) == len(colors), "有两个预设拿到了同一个色号，看不出区别"


def test_chip_colors_follow_the_theme(app):
    """亮色主题下色块要用压暗一档的色值 —— 和屏幕上真正画出来的那个色一致。"""
    box = make_combo()
    dark_yellow = box.preset_color("yellow")
    box.set_preset_mode(theme.MODE_LIGHT)
    light_yellow = box.itemData(theme.WAVE_PRESET_ORDER.index("yellow"), COLOR_ROLE)
    assert dark_yellow == theme.WAVE_PRESETS["yellow"]
    assert light_yellow == theme.wave_preset("yellow", theme.MODE_LIGHT)
    assert light_yellow != dark_yellow, "亮色主题下浅黄必须压暗，否则白底上看不见"


def test_unknown_preset_still_gets_a_chip(app):
    """手改 config.json 写了个认不出的名字：退回默认色，但色块照样画得出来。"""
    box = ColorCombo()
    box.add_preset("no-such-colour")
    assert box.itemData(0, COLOR_ROLE) == theme.wave_preset(theme.DEFAULT_WAVE_COLOR)



# ------------------------------------------------------------------ 绘制
def test_collapsed_combo_draws_a_chip_on_the_right(app):
    """折叠状态右侧要有一块当前色（名字在左、方块在右）。"""
    box = make_combo()
    box.setCurrentIndex(box.findData("cyan"))
    box.resize(150, 28)
    image = box.grab().toImage()
    rect = chip_rect(QRect(0, 0, box.width(), box.height()), box.width() - CHIP_RIGHT)
    got = QColor(image.pixel(rect.center()))
    assert got.name() == QColor(theme.wave_preset("cyan")).name(), (
        f"色块位置画错了颜色：{got.name()}"
    )


def test_list_row_paints_name_left_and_chip_right(app):
    """列表项：文字在左半边，色块贴在右端（QComboBox 的图标只会排在名字左边）。"""
    model = QStandardItemModel(1, 1)
    item = QStandardItem("藕紫")
    item.setData(theme.wave_preset("plum"), COLOR_ROLE)
    model.setItem(0, 0, item)
    index = model.index(0, 0)

    width, height = 160, 24
    image = QImage(width, height, QImage.Format_ARGB32)
    image.fill(BG)
    painter = QPainter(image)
    opt = QStyleOptionViewItem()
    opt.rect = QRect(0, 0, width, height)
    opt.state = QStyle.State_Enabled
    opt.font = QApplication.font()
    _ChipDelegate(None).paint(painter, opt, index)
    painter.end()

    chip = chip_rect(QRect(0, 0, width, height), width - CHIP_GAP + 1)
    assert chip.width() == CHIP_W and chip.height() == CHIP_H
    got = QColor(image.pixel(chip.center()))
    assert got.name() == QColor(theme.wave_preset("plum")).name()

    # 左半边必须有字（不管有没有中文字体，字形总会画出一些像素）
    painted = any(QColor(image.pixel(x, height // 2)) != BG for x in range(6, chip.left() - 10))
    assert painted, "名字没画出来（文字被色块挤没了？）"
    assert chip.left() > width // 2, "色块应该贴在右端，不能跑到中间"


def test_item_size_hint_reserves_room_for_the_chip(app):
    """每一项的 sizeHint 要给右边的色块留够位置，否则下拉列表里名字压在方块上。"""
    model = QStandardItemModel(1, 1)
    model.setItem(0, 0, QStandardItem("护眼绿"))
    opt = QStyleOptionViewItem()
    opt.font = QApplication.font()
    size = _ChipDelegate(None).sizeHint(opt, model.index(0, 0))
    assert size.height() >= CHIP_H
    assert size.width() >= CHIP_W + CHIP_GAP



def test_selected_row_text_is_readable(app):
    """选中行底色是强调色的时候，文字必须能在上面读清（否则选中的那行像空白的）。

    T96 补的注：字色现在**一律是主题文字色**，读得清靠的是"底纹由
    `theme.popup_select_color()` 算过"（见下面两条）。这条留着当兜底：
    万一以后有人把底纹改回 `accent_dark`，这里就会红。
    """
    bg = theme.shade(theme.WAVE_PRESETS["orange"], -0.4)
    palette = QApplication.palette()
    palette.setColor(QPalette.Highlight, QColor(bg))
    opt = QStyleOptionViewItem()
    opt.state = QStyle.State_Selected | QStyle.State_Enabled
    opt.palette = palette
    fg = _text_color(opt).name()
    assert theme.contrast_ratio(fg, bg) >= 3.0, f"选中行文字 {fg} 在 {bg} 上读不清"


def test_popup_selection_tint_keeps_the_text_readable_in_both_themes():
    """弹层当前项的底纹：十八个预设 × 两套主题，都要和主题文字色有 4.5:1（T96）。

    症状回归：暗色主题 + 藕紫强调色时，当前项那行是"深灰字压在紫条上"（用户：
    "字体不是白色，黑色的"）；亮色主题 + 琥珀强调色时又变成"浅色字压在浅黄条上"
    （用户："跟背景一致了，导致它不可见了"）。根因是底纹 `accent_dark` 落在中等明度，
    第 108 行那套"挑对比度大的那个"的判断正好在分界线上左右摇摆。
    """
    for mode in (theme.MODE_DARK, theme.MODE_LIGHT):
        text = theme.palette(mode)["text"]
        for key in (theme.RANDOM_PRESET,) + theme.WAVE_PRESET_ORDER:
            bg = theme.popup_select_color(theme.wave_preset(key, mode), mode)
            ratio = theme.contrast_ratio(text, bg)
            assert ratio >= theme.POPUP_SELECT_MIN_CONTRAST, (
                f"{mode} / {key}: 文字 {text} 压在 {bg} 上只有 {ratio:.1f}:1"
            )


def test_popup_selection_tint_is_still_tinted():
    """底纹不能退化成纯面板色：换个强调色当前项要看得出来（否则"选中了哪一项"读不出）。"""
    panel = theme.palette(theme.MODE_DARK)["panel_hi"]
    plum = theme.popup_select_color(theme.wave_preset("plum"), theme.MODE_DARK)
    cyan = theme.popup_select_color(theme.wave_preset("cyan"), theme.MODE_DARK)
    assert plum != panel and cyan != panel, "底纹和面板色一样：看不出哪一项是当前值"
    assert plum != cyan, "两种强调色算出同一个底纹：色相被吃掉了"


def test_popup_current_row_shows_the_text(app):
    """真截一张弹层：当前项那一行里得有读得清的字（T96 的症状就是那行看着是空的）。"""
    box = make_combo()
    box.add_random()
    box.setCurrentIndex(0)                       # 「随机（默认）」—— 用户报的那一行
    box.setStyleSheet(theme.stylesheet("plum"))
    box.resize(200, 28)
    box.show()
    QApplication.processEvents()
    box.showPopup()
    QApplication.processEvents()
    try:
        view = box.view()
        image = view.viewport().grab().toImage()
        row = view.visualRect(view.model().index(0, 0))
        bg = image.pixelColor(row.left() + 2, row.center().y())
        readable = any(
            theme.contrast_ratio(image.pixelColor(x, y).name(), bg.name()) >= 4.5
            for y in range(row.top(), row.bottom())
            for x in range(row.left() + 6, row.left() + 120)
        )
        assert readable, f"当前项那行只有一条 {bg.name()} 的色带，字没画出来 / 被吃掉了"
    finally:
        box.hidePopup()


# ------------------------------------------------------------------ 设置窗口
def test_settings_dialog_uses_color_combo_and_follows_theme_choice(app, tmp_path):
    """设置窗口里三颗下拉框都带色块；改「界面主题」时色块当场按新主题重算。"""
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("viz_color_wave", "yellow")
    cfg.set("ui_theme", "dark")
    cfg.save()

    dialog = SettingsDialog(Config(cfg_path))
    try:
        for box in (dialog.color_wave, dialog.color_bar, dialog.color_accent):
            assert isinstance(box, ColorCombo)
            # 三颗都多一项「随机（默认）」，并且排在第一位（T83）
            assert box.count() == len(theme.WAVE_PRESET_ORDER) + 1
            assert box.itemData(0) == theme.RANDOM_PRESET
            for i in range(box.count()):
                assert box.itemData(i, COLOR_ROLE), "每一项都要有色号（随机项存的是哨兵值）"

        yellow = theme.WAVE_PRESETS["yellow"]
        assert dialog.color_wave.chip_color() == yellow
        assert yellow in dialog.color_hint.text(), "提示里的色号要和色块一致"

        # 选「亮色」：色块立刻变成白底上真正会画的那个（压暗一档）
        light_yellow = theme.wave_preset("yellow", theme.MODE_LIGHT)
        dialog.theme_combo.setCurrentIndex(dialog.theme_combo.findData(theme.MODE_LIGHT))
        assert dialog.color_wave.chip_color() == light_yellow
        assert light_yellow in dialog.color_hint.text()
    finally:
        dialog.close()
