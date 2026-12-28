"""界面字号统一走 `typography` 的回归测试。

为什么要有这个文件：字号以前是 QSS 的 px、自绘控件的 setPointSize()、
以及 `pointSizeF() - 2` 三套写法，QSS 12px 与自绘 8pt（≈10.7px）肉眼差一号。
现在所有字号都从 `symmix.typography` 的语义 token × FONT_SCALE 推导，这里钉住：
QSS / 行尾按钮 / 列表绘制 / 歌词与备注正文用的是同一份尺度，且播放条图标
（17 / 22px）保持用户确认的原尺寸不被再次放大。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme, typography  # noqa: E402
from symmix.ui import text_style  # noqa: E402
from symmix.ui.playlist_panel import action_font  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def test_font_scale_is_the_single_multiplier():
    """基准 × 1.2：正文 12→14、小字 11→13、列表副标题 10→12、标题 17→20。"""
    assert typography.FONT_SCALE == pytest.approx(1.2)
    assert typography.font_px(typography.FONT_BODY) == 14
    assert typography.font_px(typography.FONT_SMALL) == 13
    assert typography.font_px(typography.FONT_LIST_SUB) == 12
    assert typography.font_px(typography.FONT_ACTION) == 12
    assert typography.font_px(typography.FONT_TITLE) == 20


def test_qss_font_sizes_come_from_typography_tokens():
    """QSS 里的正文字号必须是 token 算出来的值，不能再散落魔法数字。"""
    qss = theme.stylesheet("green", theme.MODE_DARK)
    for token in (
        typography.FONT_BODY,
        typography.FONT_SMALL,
        typography.FONT_TITLE,
        typography.FONT_SECTION,
        typography.FONT_TOOL,
        typography.FONT_FOOTER,
        typography.FONT_DIFF,
    ):
        assert f"font-size: {typography.font_px(token)}px;" in qss
    # 播放条图标是用户确认保留的固定尺寸，不乘 FONT_SCALE
    assert f"font-size: {typography.FONT_TRANSPORT_ICON_PX}px;" in qss
    assert f"font-size: {typography.FONT_PLAY_ICON_PX}px;" in qss


def test_self_painted_fonts_use_pixel_tokens(app):
    """自绘控件的字号必须转成像素并等于 token 算出来的值（不再是 8pt/9pt）。"""
    font = action_font()
    assert font.pixelSize() == typography.font_px(typography.FONT_ACTION)
    for token in (typography.FONT_LIST_TITLE, typography.FONT_LIST_SUB):
        f = text_style.px_font(None, token)
        assert f.pixelSize() == typography.font_px(token)
    # 歌词 / 备注正文仍是在控件字号基础上再放 1.2 倍（同一份 BODY_FONT_SCALE）
    base = text_style.px_font(None, typography.FONT_BODY)
    body = text_style.body_font(base)
    assert body.pixelSize() == round(typography.font_px(typography.FONT_BODY) * 1.2)


def test_no_raw_point_sizes_left_in_self_painted_widgets():
    """自绘控件里不允许再写 setPointSize（QSS 的像素字号和 pt 混用正是旧 bug 根因）。"""
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "symmix")
    offenders = []
    for folder in (root, os.path.join(root, "ui")):
        for name in os.listdir(folder):
            if not name.endswith(".py"):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            if ".setPointSize(" in text:
                offenders.append(name)
    assert offenders == [], f"这些文件还在用 pt 字号：{offenders}"
