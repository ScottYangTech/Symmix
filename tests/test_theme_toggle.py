"""标题栏那颗「暗 / 亮」按钮：暗 / 亮主题的一键切换（用户反馈"黑白模式切换没做"）。

功能其实早就在设置窗口「播放与显示 → 界面主题」里了，但藏得深、用户找不到，
于是一口咬定"功能没做"。这里补的是**看得见的一键入口**，钉住五件事：

1. 按钮状态跟着当前主题走：勾上 = 现在就是亮色；
2. **文字写的是"现在哪套"**（暗 / 亮，英文 Dark / Light）—— 和「A 波形 / B 频谱」
   那颗一个规矩：一个按钮身兼两态时，文字固定写「亮」会让人读成"点一下才变亮"（T70）；
3. 点一下真的换了主题 —— `theme` 的模块级色值、整窗 QSS 都得变成亮色那份，
   不是只改按钮；
4. 换完写进 `config.json`（下次启动还是这套），再点一下回得去；
5. 英文界面下按钮和提示也翻过来。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


@pytest.fixture()
def window(app, tmp_path):
    """空库（没有音乐 / 图片目录）就够用：主题是纯界面的事，不必等扫描。"""
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("ui_theme", "dark")
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    pump(app, 0.3)
    try:
        yield win
    finally:
        # 主题是**进程级**的（theme.set_mode 就地改模块常量）：
        # 测试碰过它就必须还原暗色，否则后面的用例会拿到亮色色值（见 T37）。
        theme.set_mode(theme.MODE_DARK)
        win.cfg.set("ui_theme", "dark")
        win._apply_theme()
        win.close()


def test_button_reflects_and_switches_the_theme(app, window):
    """点「暗 / 亮」= 真的切主题（模块色值 + QSS 一起换），按钮文字跟着变。"""
    win = window
    dark = theme.PALETTES[theme.MODE_DARK]
    light = theme.PALETTES[theme.MODE_LIGHT]

    assert win.btn_theme.isEnabled()
    assert win.btn_theme.isCheckable()
    assert win.btn_theme.isChecked() is False, "启动是暗色，按钮不该是勾上的"
    assert win.btn_theme.text() == "暗", "暗色主题下按钮上写的是\"现在是暗\""
    assert "亮" in win.btn_theme.toolTip(), win.btn_theme.toolTip()
    assert theme.mode() == theme.MODE_DARK
    assert theme.BG == dark["bg"]

    win.btn_theme.click()
    pump(app, 0.2)
    assert theme.mode() == theme.MODE_LIGHT, "点了按钮主题没变"
    assert win.btn_theme.isChecked() is True
    assert win.btn_theme.text() == "亮", "切到亮色后按钮上写的得是\"现在是亮\""
    assert "暗" in win.btn_theme.toolTip(), win.btn_theme.toolTip()
    assert win.cfg.get("ui_theme") == "light", "切换后没写进配置，重启就丢了"
    # 自绘控件读的是模块级色值，必须真的换了
    assert theme.BG == light["bg"] and theme.TEXT == light["text"]
    # 整套 QSS 也得重套（播放键 / 音量条 / 勾选框都是它画的）。
    # 套的是窗口自己的样式表，不是 QApplication（T72：整应用重套会攥 GIL 十几毫秒）。
    qss = win.styleSheet()
    assert light["bg"] in qss and dark["bg"] not in qss

    win.btn_theme.click()
    pump(app, 0.2)
    assert theme.mode() == theme.MODE_DARK, "再点一下没回到暗色"
    assert win.btn_theme.isChecked() is False
    assert win.btn_theme.text() == "暗"
    assert win.cfg.get("ui_theme") == "dark"


def test_theme_choice_is_saved_to_disk(app, window):
    """写进 config.json：下次启动不用再点一遍。"""
    win = window
    win.btn_theme.click()
    pump(app, 0.1)
    win.cfg.save()
    again = Config(win.cfg.path)
    assert again.get("ui_theme") == "light"


def test_theme_button_is_bilingual(app, window):
    """英文界面下按钮是 Dark / Light，提示语也说明"点了会变成哪种"。"""
    win = window
    win.set_language("en")
    pump(app, 0.2)
    assert win.btn_theme.text() == "Dark"
    assert "light" in win.btn_theme.toolTip().lower(), win.btn_theme.toolTip()

    win.btn_theme.click()
    pump(app, 0.2)
    assert win.btn_theme.isChecked() is True
    assert win.btn_theme.text() == "Light"
    assert "dark" in win.btn_theme.toolTip().lower(), win.btn_theme.toolTip()

    win.set_language("zh")
    pump(app, 0.1)
    assert win.btn_theme.text() == "亮"
