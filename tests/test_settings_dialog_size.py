"""设置窗口固定尺寸 / 内容滚动 / 底部按钮永远在屏幕内（T144）。

现场症状（用户 VMware 1597×839，逻辑分辨率和 1280×680 接近）：设置窗口底部那排
「恢复默认 / 取消 / 保存」被屏幕裁掉，必须拖着窗口往上挪才点得到。根因有两条：
① 「歌词」页自然高度 843px 把整个对话框的最小高度顶到 654px；② 底部按钮和
`QTabWidget` 挤在同一个根布局里，高度不够时布局先牺牲它们。

修法：每页包进 `QScrollArea`、底部按钮留在滚动区外面；窗口按屏幕可用区域
算成固定尺寸（`settings_dialog_size`），首次显示时再用 `settings_dialog_position`
把整窗夹进屏幕。这里的用例钉住：小屏按钮完整可见、歌词页能滚、英文不横向滚、
大屏不把窗口撑得比 640 还高、主窗口恢复尺寸也会被屏幕夹住。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication, QScrollArea  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui import settings_dialog as settings_module  # noqa: E402
from symmix.ui.settings_dialog import (  # noqa: E402
    SETTINGS_DIALOG_HEIGHT,
    SETTINGS_DIALOG_MARGIN_X,
    SETTINGS_DIALOG_MARGIN_Y,
    SETTINGS_DIALOG_WIDTH,
    SettingsDialog,
    settings_dialog_position,
    settings_dialog_size,
)
from symmix.ui.main_window import (  # noqa: E402
    clamp_main_window_size,
    effective_main_window_min,
)


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_dialog(app, tmp_path, monkeypatch, avail=(1280, 680), lang=i18n.ZH):
    monkeypatch.setattr(settings_module, "screen_available_size", lambda _w: avail)
    i18n.set_language(lang)
    try:
        dialog = SettingsDialog(Config(str(tmp_path / f"config-{lang}-{avail[0]}.json")))
    finally:
        i18n.set_language(i18n.ZH)
    dialog.show()
    app.processEvents()
    return dialog


def close_dialog(app, dialog) -> None:
    dialog.close()
    dialog.deleteLater()
    app.processEvents()


# ---------------------------------------------------------------- 纯函数
def test_settings_dialog_size_caps_height_and_fits_screen():
    """大屏高最多 640、小屏按可用高度收窄、不会超出屏幕。"""
    assert settings_dialog_size(912, 843, 1920, 1080) == (912, SETTINGS_DIALOG_HEIGHT)
    assert settings_dialog_size(912, 843, 1600, 960) == (912, SETTINGS_DIALOG_HEIGHT)

    width, height = settings_dialog_size(912, 843, 1280, 680)
    assert (width, height) == (912, 680 - SETTINGS_DIALOG_MARGIN_Y)
    assert width <= 1280 - SETTINGS_DIALOG_MARGIN_X

    # 英文页最窄 1058 仍能在 1280 屏上完整显示（留出左右余量）
    assert settings_dialog_size(1058, 899, 1280, 680)[0] == 1058

    # 屏幕小到连最小宽高都放不下：贴着屏幕，不许跑出屏幕外
    width, height = settings_dialog_size(912, 843, 500, 400)
    assert width <= 500 and height <= 400


def test_settings_dialog_position_is_clamped_into_screen():
    """先上移两行半字，再夹进屏幕四边：底边不许露到屏幕外。"""
    x, y = settings_dialog_position(
        1200, 650, 900, 600, 20, 0, 0, 1280, 680
    )
    assert x == 380, "右边超出时往左夹"
    assert y == 80, "底边超出时往上夹"

    x, y = settings_dialog_position(-40, 5, 900, 600, 20, 0, 0, 1280, 680)
    assert (x, y) == (0, 0)


def test_main_window_restored_size_is_clamped_to_screen():
    """主窗口恢复上次尺寸：小屏收窄、留出标题栏 / 任务栏；极小逻辑屏下最小尺寸跟着收。"""
    assert clamp_main_window_size(1200, 680, 1920, 1040) == (1200, 680)
    assert clamp_main_window_size(1200, 680, 1280, 680) == (1200, 640)
    assert clamp_main_window_size(1600, 900, 1600, 860) == (1584, 820)
    # 960×540 逻辑屏（3840×2160@400%）：不许硬撑 980×600 露出屏幕外，整窗落在可用区内
    small = clamp_main_window_size(1200, 680, 960, 540)
    assert small == (960 - 16, 540 - 40)
    assert small[0] <= 960 and small[1] <= 540
    # 比最小尺寸还窄的屏幕：同样按可用区域夹，不把窗口推到屏幕外
    assert clamp_main_window_size(1200, 680, 700, 500) == (700 - 16, 500 - 40)
    # 正常屏仍守 980×600；极小逻辑屏下最小尺寸跟着可用区域收紧
    assert effective_main_window_min(1920, 1040) == (980, 600)
    assert effective_main_window_min(960, 540) == (960 - 16, 540 - 40)


# ---------------------------------------------------------------- 真对话框
def test_small_screen_keeps_footer_buttons_inside_dialog(app, tmp_path, monkeypatch):
    """1280×680 逻辑屏上：固定大小、底部按钮全在窗口内、歌词页可滚。"""
    dialog = make_dialog(app, tmp_path, monkeypatch, avail=(1280, 680))
    try:
        assert dialog.minimumSize() == dialog.maximumSize(), "方案 A：设置窗口是固定尺寸"
        assert dialog.width() <= 1280 - SETTINGS_DIALOG_MARGIN_X
        assert dialog.height() == 680 - SETTINGS_DIALOG_MARGIN_Y
        for button in (dialog.btn_reset, dialog.btn_cancel, dialog.btn_save):
            assert button.isVisible()
            assert dialog.rect().contains(button.geometry()), (
                f"{button.text()} 被挤出窗口：{button.geometry()} / {dialog.rect()}"
            )

        dialog.tabs.setCurrentWidget(dialog.lyrics_page)
        app.processEvents()
        assert isinstance(dialog.lyrics_page, QScrollArea)
        assert dialog.tabs.currentWidget() is dialog.lyrics_page
        assert dialog.lyrics_page.verticalScrollBar().maximum() > 0, (
            "歌词页 843px 高，小屏下必须能滚，否则下面的选项够不着"
        )
        for i in range(dialog.tabs.count()):
            area = dialog.tabs.widget(i)
            dialog.tabs.setCurrentIndex(i)
            app.processEvents()
            assert area.horizontalScrollBar().maximum() == 0, (
                f"第 {i} 页在中文 1280 屏上不该横向滚"
            )
    finally:
        close_dialog(app, dialog)


def test_english_dialog_on_small_screen_has_no_horizontal_scroll(app, tmp_path, monkeypatch):
    """英文文案更宽：量宽度要在本地化 + 折行之后，否则窗口按中文宽度定小、横向滚。"""
    dialog = make_dialog(
        app, tmp_path, monkeypatch, avail=(1280, 680), lang=i18n.EN
    )
    try:
        assert dialog.width() <= 1280 - SETTINGS_DIALOG_MARGIN_X
        assert dialog.height() == 680 - SETTINGS_DIALOG_MARGIN_Y
        assert dialog.rect().contains(dialog.btn_save.geometry())
        for i in range(dialog.tabs.count()):
            area = dialog.tabs.widget(i)
            dialog.tabs.setCurrentIndex(i)
            app.processEvents()
            assert area.horizontalScrollBar().maximum() == 0, (
                f"英文第 {i} 页（{dialog.tabs.tabText(i)}）横向滚了："
                f"viewport={area.viewport().width()} "
                f"content={area.widget().minimumSizeHint().width()}"
            )
    finally:
        close_dialog(app, dialog)


def test_both_languages_stay_within_the_900px_dialog(app, tmp_path, monkeypatch):
    """英文不能把窗口一路撑到屏幕右边（T144 续）：中英文固定 900 宽、各页不横向滚。

    现场（VMware 1597×839 / 150% 缩放）：英文播放页「单曲时长 + 内存上限」并排那行
    最小宽度 920px、整页 952px，窗口被顶到接近全屏；修法是拆行 + 提示文字统一允许折行。
    """
    for lang in (i18n.ZH, i18n.EN):
        dialog = make_dialog(
            app, tmp_path, monkeypatch, avail=(1920, 1080), lang=lang
        )
        try:
            assert dialog.width() == SETTINGS_DIALOG_WIDTH, (
                f"{lang} 窗口被内容撑宽：{dialog.width()}（内容最窄 {dialog._content_width}）"
            )
            assert dialog._content_width <= SETTINGS_DIALOG_WIDTH
            for i in range(dialog.tabs.count()):
                area = dialog.tabs.widget(i)
                dialog.tabs.setCurrentIndex(i)
                app.processEvents()
                assert area.horizontalScrollBar().maximum() == 0, (
                    f"{lang} 第 {i} 页横向滚了：viewport={area.viewport().width()} "
                    f"content={area.widget().minimumSizeHint().width()}"
                )
        finally:
            close_dialog(app, dialog)


def test_large_screen_does_not_make_the_dialog_too_tall(app, tmp_path, monkeypatch):
    """1920×1080 上也不许把设置窗口拉到 800 多高：上限 640，页面内滚动。"""
    dialog = make_dialog(app, tmp_path, monkeypatch, avail=(1920, 1080))
    try:
        assert dialog.height() == SETTINGS_DIALOG_HEIGHT
        assert dialog.rect().contains(dialog.btn_save.geometry())
        # 内容少的页（音乐 / 图片 / 收藏）在大屏上不应该冒出滚动条
        for i in (0, 1, 2):
            area = dialog.tabs.widget(i)
            dialog.tabs.setCurrentIndex(i)
            app.processEvents()
            assert area.verticalScrollBar().maximum() == 0
            assert area.horizontalScrollBar().maximum() == 0
    finally:
        close_dialog(app, dialog)
