"""复选框要画出「对勾」，而不是只有一个填色方块。

用户反馈的原话：「启用不是在方框里 ☑️ 勾选的样子，而是填充颜色，这个不直观」。
根因：QSS 只能给 `QCheckBox::indicator:checked` 换底色（QSS 画不了折线），
所以勾没勾全靠"方块颜色变没变"来分辨 —— 在深色主题里两个方块差得不够明显。
修法：`symmix/ui/check_box.py` 里的 `CheckBox` 在样式表画完的方框上补一笔对勾。

这里钉住三件事：
1. 勾选状态下方框里**同时**有强调色填充和一笔深色对勾；
2. 未勾选时方框里没有强调色（不能把"没勾"画成"勾了"）；
3. 主窗口的「对比」和设置窗口的「启用移动文件」用的都是这个 CheckBox。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.ui.check_box import TICK_COLOR, CheckBox  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def render(box: CheckBox) -> QImage:
    """把控件画进一张图里（离屏，不需要真的显示出来）。"""
    img = QImage(box.size(), QImage.Format_ARGB32)
    img.fill(QColor("#101318"))
    painter = QPainter(img)
    box.render(painter, QPoint(0, 0))
    painter.end()
    return img


def close_to(color: QColor, want: str, tol: int = 26) -> bool:
    ref = QColor(want)
    return (
        abs(color.red() - ref.red()) <= tol
        and abs(color.green() - ref.green()) <= tol
        and abs(color.blue() - ref.blue()) <= tol
    )


def count_pixels(img: QImage, box, want: str) -> int:
    """方框里有多少个像素接近 `want` 这个颜色。"""
    total = 0
    for x in range(box.left(), box.left() + box.width()):
        for y in range(box.top(), box.top() + box.height()):
            if close_to(QColor(img.pixel(x, y)), want):
                total += 1
    return total


def test_checked_box_draws_a_tick_over_the_fill(app):
    """勾上以后：方框仍是强调色的填充，但上面压着一笔深色对勾。"""
    box = CheckBox("启用")
    box.setStyleSheet(theme.stylesheet("green"))
    box.resize(box.sizeHint())
    box.setChecked(True)

    img = render(box)
    indicator = box.indicator_rect()
    assert indicator.width() > 4 and indicator.height() > 4

    accent = count_pixels(img, indicator, "#2ecc71")
    tick = count_pixels(img, indicator, TICK_COLOR)
    assert accent > 20, "勾选时方框应该有强调色填充"
    assert tick > 10, "勾选时方框里必须有一笔对勾，不能只有一块颜色"

    # 对勾是"斜着的一道"：三个折点里最左那个点附近必须是对勾色，右上是填充色
    points = box.tick_points(indicator)
    left_pt = QColor(img.pixel(round(points[0].x()), round(points[0].y())))
    assert close_to(left_pt, TICK_COLOR), f"对勾左端没画出来：{left_pt.name()}"


def test_unchecked_box_has_no_accent_fill(app):
    """没勾的时候方框里不该有强调色（否则"没勾"看起来像"勾了"）。"""
    box = CheckBox("启用")
    box.setStyleSheet(theme.stylesheet("green"))
    box.resize(box.sizeHint())
    box.setChecked(False)

    img = render(box)
    assert count_pixels(img, box.indicator_rect(), "#2ecc71") == 0


def test_window_and_settings_use_the_ticked_checkbox():
    """主窗口的「对比」、设置窗口的「启用移动文件」都得是带对勾的 CheckBox。"""
    import inspect

    from symmix.ui import main_window as mw
    from symmix.ui import settings_dialog as sd

    assert "CheckBox(" in inspect.getsource(mw.MainWindow._build_ui)
    assert "CheckBox(" in inspect.getsource(sd.MoveOptions)
    assert not any(
        "QCheckBox(" in line
        for path in (inspect.getsource(mw), inspect.getsource(sd))
        for line in path.splitlines()
        if not line.lstrip().startswith("#")
    ), "还有裸 QCheckBox：它会退化成只有填色、没有对勾"
