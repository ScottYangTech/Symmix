"""「打开系统回收站」这颗按钮的测试（T80）。

用户的需求原话：\"在合适的地方增加一个按钮，可弹出系统的回收站，用户自己在里面选择恢复
任何文件……并不用自己写回收站代码。\" 所以这里钉四件事：

1. `recycle.open_bin()` 调的**就是**系统回收站（`explorer.exe shell:RecycleBinFolder`）；
2. 无头环境（自动化测试）里绝不真的弹资源管理器 —— 一跑截图冒烟就满桌面都是窗口；
3. 标题栏那颗按钮存在、tooltip 说清"删掉的音乐 / 图片都能在那里还原"；
4. 点它走 `MainWindow.open_recycle_bin()`，打不开时会在状态栏说一句（而不是点了没反应）。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtGui import QColor, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import recycle, theme, util  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui import main_window as main_window_module  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402


# ------------------------------------------------------------ 领域层：打开回收站
def test_bin_command_targets_the_system_recycle_bin():
    """命令必须是 Shell 的回收站命名空间，不是某个我们自己的目录。"""
    assert recycle.RECYCLE_BIN_TARGET == "shell:RecycleBinFolder"
    assert recycle.bin_command() == "explorer.exe shell:RecycleBinFolder"


def test_open_bin_does_nothing_in_headless(monkeypatch):
    """无头环境里一个进程都不许起：测试跑起来不能给开发者弹资源管理器。"""
    calls: list[str] = []
    monkeypatch.setattr(util, "headless", lambda: True)
    monkeypatch.setattr(recycle.subprocess, "Popen", lambda cmd: calls.append(cmd))

    assert recycle.open_bin() is False
    assert calls == []


def test_open_bin_launches_explorer(monkeypatch):
    """正常环境里起一个 explorer 去开回收站（参数原样传字符串，见 T33 的教训）。"""
    calls: list[str] = []
    monkeypatch.setattr(util, "headless", lambda: False)
    monkeypatch.setattr(recycle.subprocess, "Popen", lambda cmd: calls.append(cmd))

    assert recycle.open_bin() is True
    assert calls == [recycle.bin_command()]


# ------------------------------------------------------------ 界面：那颗按钮
@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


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


@pytest.fixture()
def window(app, tmp_path):
    music = tmp_path / "music"
    music.mkdir()
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    yield win
    win.close()


def test_bin_button_sits_in_the_header_and_says_what_it_does(app, window):
    """按钮在标题栏（曲名那一行）里，提示语写清"删掉的都能在那里还原"。"""
    win = window
    btn = win.btn_bin
    assert btn.isVisible(), "回收站按钮必须真的显示出来"
    assert btn.window() is win, "该挂在主窗口控件树上"
    tip = btn.toolTip()
    assert "回收站" in tip and "还原" in tip, f"提示语没说清点了会怎样：{tip!r}"
    assert btn.text() == "", "这颗只有图标（写文字会把左上角曲名挤短）"


def test_bin_button_click_opens_the_recycle_bin(app, window, monkeypatch):
    """点一下就走 `recycle.open_bin()`（不自己另写一套判定）。"""
    win = window
    calls: list[str] = []
    monkeypatch.setattr(recycle, "open_bin", lambda: (calls.append("open"), True)[1])

    win.btn_bin.click()
    pump(app, 0.05)
    assert calls == ["open"], "点按钮没有去打开回收站"


def test_open_recycle_bin_reports_when_it_cannot(app, window, monkeypatch):
    """打不开时要回一句，别让按钮点了毫无反应（那看着像程序坏了）。"""
    win = window
    # 主窗口是 `from ..util import headless` 直接绑定的，要打补丁得打它自己的名字
    monkeypatch.setattr(main_window_module, "headless", lambda: False)   # 假装有桌面
    monkeypatch.setattr(recycle, "open_bin", lambda: False)

    assert win.open_recycle_bin() is False
    assert "回收站" in win.status_label.text()


def test_bin_button_paints_in_both_themes(app, window):
    """自绘的垃圾桶图标在暗 / 亮两套主题下都要画得出来（不写死色号，不变量 19）。"""
    win = window
    start = theme.mode()
    try:
        for mode in (theme.MODE_DARK, theme.MODE_LIGHT):
            theme.set_mode(mode)
            pixmap = QPixmap(win.btn_bin.size())
            pixmap.fill(QColor(theme.BG))      # 画在主题背景上，才看得出颜色对不对
            win.btn_bin.render(pixmap)     # 崩了这条就红；画出来是空图也不会崩，故下面查像素
            image = pixmap.toImage()
            colors = {
                image.pixelColor(x, y).name()
                for x in range(image.width())
                for y in range(image.height())
            }
            assert len(colors) > 1, f"{mode} 主题下垃圾桶图标一个像素都没画出来"
    finally:
        theme.set_mode(start)
