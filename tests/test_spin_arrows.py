"""数字框的上下箭头必须真的画出来（用户提的"那个小箭头看不清楚"）。

背景：`theme._QSS` 给 `QSpinBox` 设了背景 / 边框之后，Qt 就不再画默认箭头
（`::up-arrow` 只认 `image: url(...)`，QSS 的 border 拼不出三角形），右侧只剩两个
空方块，用户点了才发现在生效。修法是 `ui/arrow_widgets.py` 在 `paintEvent` 里用
`theme.TEXT` 补两个三角（和 checkbox 的对勾同一个套路，T34）。

这里不比对像素长相，只验两件事：
1. 右侧按钮区里**真的有不透明像素**（不是空方块）；
2. 两套主题下都能画出来，且颜色跟随 `theme.TEXT`（亮色下不能还是白箭头）。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import inspect  # noqa: E402

import pytest  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.ui import settings_dialog  # noqa: E402
from symmix.ui.arrow_widgets import (  # noqa: E402
    ARROW_BUTTON_W,
    ComboBox,
    DoubleSpinBox,
    SpinBox,
)


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def _arrow_pixels(widget) -> list[QColor]:
    """取右侧按钮区里所有不透明的像素颜色。"""
    widget.resize(140, 34)
    widget.show()
    image = widget.grab().toImage()
    width = image.width()
    colors: list[QColor] = []
    for x in range(max(0, width - ARROW_BUTTON_W), width):
        for y in range(image.height()):
            color = image.pixelColor(x, y)
            if color.alpha() > 200:
                colors.append(color)
    return colors


@pytest.fixture(autouse=True)
def dark_theme():
    """`theme.set_mode()` 是进程级的，用例结束还原暗色（同 test_theme_mode.py）。"""
    yield
    theme.set_mode(theme.MODE_DARK)


def test_spin_box_draws_arrow_triangles(app):
    """整数框：按钮区里必须有箭头像素（空白方块就是这条要抓的毛病）。"""
    theme.set_mode(theme.MODE_DARK)
    box = SpinBox()
    box.setRange(1, 24)
    box.setValue(4)
    box.setStyleSheet(theme.stylesheet("green", theme.MODE_DARK))
    colors = _arrow_pixels(box)
    assert colors, "右侧按钮区一个箭头像素都没有（又变回空方块了）"
    text = QColor(theme.TEXT)
    close = [c for c in colors if abs(c.red() - text.red()) < 40
             and abs(c.green() - text.green()) < 40 and abs(c.blue() - text.blue()) < 40]
    assert close, "箭头颜色没跟着 theme.TEXT 走"


def test_double_spin_box_draws_arrow_triangles(app):
    """小数框（切换间隔那种）同样要画箭头。"""
    theme.set_mode(theme.MODE_DARK)
    box = DoubleSpinBox()
    box.setRange(0.5, 60.0)
    box.setValue(1.0)
    box.setSuffix(" 秒")
    box.setStyleSheet(theme.stylesheet("green", theme.MODE_DARK))
    assert _arrow_pixels(box), "小数框的右侧按钮区是空方块"


def test_arrows_follow_the_light_theme(app):
    """亮色主题下箭头必须变成深色 —— 不能还是白箭头压在浅灰按钮上。"""
    theme.set_mode(theme.MODE_LIGHT)
    box = SpinBox()
    box.setRange(1, 24)
    box.setStyleSheet(theme.stylesheet("green", theme.MODE_LIGHT))
    colors = _arrow_pixels(box)
    assert colors
    text = QColor(theme.TEXT)
    # 亮色下 TEXT 是深色：箭头像素的亮度必须明显低于背景（浅灰按钮区）
    assert any(c.lightness() < 120 for c in colors), "亮色下箭头还是浅色，看不见"
    close = [c for c in colors if abs(c.red() - text.red()) < 40
             and abs(c.green() - text.green()) < 40 and abs(c.blue() - text.blue()) < 40]
    assert close, "亮色下箭头没跟着 theme.TEXT 走"


def test_settings_dialog_uses_arrow_widgets():
    """设置窗口里不许再直接 new 裸 `QSpinBox` / `QDoubleSpinBox` / `QComboBox`。

    裸类会被 QSS 接管外观、箭头消失，用户就又看见"两个空方块"。这条只查源码，
    成本为零，但能挡住"顺手改回去"。
    """
    source = inspect.getsource(settings_dialog)
    assert "QSpinBox()" not in source
    assert "QDoubleSpinBox()" not in source
    assert "QComboBox()" not in source

    """下拉框右端必须有三角 —— 否则它和普通输入框长得一样。"""
    theme.set_mode(theme.MODE_DARK)
    box = ComboBox()
    box.addItems(["暗色", "亮色"])
    box.setStyleSheet(theme.stylesheet("green", theme.MODE_DARK))
    box.resize(160, 34)
    box.show()
    image = box.grab().toImage()
    text = QColor(theme.TEXT)
    found = False
    for x in range(max(0, image.width() - 26), image.width()):
        for y in range(image.height()):
            color = image.pixelColor(x, y)
            if color.alpha() < 200:
                continue
            if (abs(color.red() - text.red()) < 40
                    and abs(color.green() - text.green()) < 40
                    and abs(color.blue() - text.blue()) < 40):
                found = True
                break
        if found:
            break
    assert found, "下拉框右侧没有下拉三角"
