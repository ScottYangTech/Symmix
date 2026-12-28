"""「全屏欣赏图片」：整块屏幕只留照片，音乐照放；Esc / 再点一下退回（用户提的需求）。

用户原话：

1. "还需要加一个全屏（或最大化）显示图片的功能……位置放在'继续图片'和'删除图片'之间"；
2. "点击'全屏'，整个界面全屏显示，从而只欣赏图片全屏显示，同时播放音乐
   （音乐的界面在全屏模式下不显示）。等按 Esc 键或者别的键，退回正常模式。"

这里钉住五件事：

1. 「全屏」夹在「暂停图片」和「删除图片」之间（删除不可逆，永远单独靠右）；
2. 进去以后：左半（音乐界面）、菜单栏、状态行全收起，窗口**真的全屏**，
   图片墙还在、底部按钮先露出来（告诉用户怎么翻页 / 怎么退）；
3. 音乐不停：轮询照跑 —— 全屏只是把界面藏起来，引擎和播放列表一个都没动；
4. 鼠标静止一会儿，底部按钮 + 路径行也自己收（只剩照片）；鼠标一动就回来；
5. Esc 退回：左半回来、窗口大小和播放列表的显隐还原、按钮文字变回「全屏」。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QMouseEvent, QPixmap  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_png(path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(200, 120)
    pm.fill(QColor("#3366cc"))
    pm.save(path)


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 6.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def hover(widget) -> None:
    """给控件发一个真的鼠标移动（全屏时靠它把底部按钮叫回来）。

    不用 `QTest.mouseMove()`：离屏平台下它走的是"挪光标"那条路，事件不一定
    送到目标控件上；直接 sendEvent 才能保证经过 QApplication 的事件过滤器。
    """
    local = QPointF(20, 20)
    global_pos = QPointF(widget.mapToGlobal(QPoint(20, 20)))
    event = QMouseEvent(
        QEvent.MouseMove, local, global_pos, Qt.NoButton, Qt.NoButton, Qt.NoModifier
    )
    QApplication.sendEvent(widget, event)
    QApplication.processEvents()


@pytest.fixture()
def window(app, tmp_path):
    images = tmp_path / "相册"
    for i in range(3):
        make_png(str(images / f"IMG_200{i}.JPG"))

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.set("image_interval", 60.0)      # 测试期间别自己换图
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win.slideshow.image_count == 3)
    yield win
    win.exit_photo_fullscreen()
    win.close()


def test_fullscreen_button_sits_between_pause_and_delete(app, window):
    """「全屏」夹在「暂停图片」和「删除图片」之间（用户点名要的位置）。

    删除是不可逆操作，永远单独甩在最右边、前面还有一条 10px 隔离带；
    所以新按钮只能排在「暂停图片」后面，不能跑到删除的右边去。
    """
    win = window
    row = win._action_buttons
    assert row.index(win.btn_full) == row.index(win.btn_slide) + 1
    assert row.index(win.btn_full) < row.index(win.btn_del_image)
    assert win.btn_full.text() == "全屏"
    assert win.btn_full.toolTip() == "", "「全屏」一看就知道干什么，不挂 tooltip（T45）"


def test_fullscreen_leaves_only_the_photo_wall(app, window):
    """全屏以后：音乐界面全不见、图片墙铺满；窗口真的全屏，音乐照放。"""
    win = window
    assert not win._left_widget.isHidden()

    win.btn_full.click()
    pump(app, 0.2)

    assert win._photo_fullscreen
    assert win.isFullScreen(), "要真全屏，不是最大化"
    assert win._left_widget.isHidden(), "音乐的界面在全屏模式下不该显示"
    assert not win.viz.isVisible()
    assert not win._transport.isVisible()
    assert not win.playlist_panel.isVisible()
    assert win.menuBar().isHidden(), "菜单栏也别占那一行"
    assert win.status_label.isHidden()
    assert not win.slideshow.isHidden(), "图片墙还在"
    assert win._footer_bar.isVisible(), "刚进去先露着按钮，用户才知道怎么翻页 / 怎么退"
    assert win.slide_caption.isVisible()
    assert win.btn_full.text() == "退出全屏"
    assert win._poll.isActive(), "全屏只是藏界面，轮询照跑（音乐会自己接下播放）"
    # 左半的定时器也**不能**停：隐藏控件的 update() 本来就不排绘制，停它省不到 CPU，
    # 却很容易在退出全屏时忘了重启、波形就再也不动了（AGENTS §8「全屏」那条）。
    assert win.viz._timer.isActive(), "动态波形的定时器不许为了省 CPU 停掉"

    # 语言切了，这颗按钮的文字也得跟着走
    win.set_language("en")
    pump(app, 0.1)
    try:
        assert win.btn_full.text() == "Exit fullscreen"
    finally:
        win.set_language("zh")
        pump(app, 0.1)
    assert win.btn_full.text() == "退出全屏"


def test_escape_returns_to_the_normal_window(app, window):
    """Esc 退回正常界面：左半回来、窗口大小和播放列表的显隐都还原。"""
    win = window
    win.resize(1200, 680)
    pump(app, 0.1)
    size = win.size()
    win.playlist_panel.setVisible(False)      # 用户自己用 ☰ 收起了列表
    pump(app, 0.1)

    win.enter_photo_fullscreen()
    pump(app, 0.2)
    assert win._left_widget.isHidden()

    QTest.keyClick(win, Qt.Key_Escape)
    pump(app, 0.2)

    assert not win._photo_fullscreen
    assert not win.isFullScreen()
    assert not win._left_widget.isHidden()
    assert not win.menuBar().isHidden()
    assert win.playlist_panel.isHidden(), "进去前列表是收起的，退出来还得收起"
    assert win.btn_full.text() == "全屏"
    assert win._footer_bar.isVisible() and win.slide_caption.isVisible()
    assert win.size() == size


def test_fullscreen_chrome_hides_when_the_mouse_rests(app, window, monkeypatch):
    """静止一会儿只剩照片；鼠标一动，底部按钮和路径行立刻回来。"""
    win = window
    monkeypatch.setattr(type(win), "PHOTO_FULL_IDLE_MS", 120)

    win.enter_photo_fullscreen()
    pump(app, 0.05)
    assert win._footer_bar.isVisible(), "刚进全屏要先露一下"

    assert wait_until(app, lambda: not win._footer_bar.isVisible(), timeout=2.0), \
        "鼠标静止够久，底部按钮该收起来（只剩照片）"
    assert win.slide_caption.isHidden()

    hover(win.slideshow)
    pump(app, 0.05)
    assert win._footer_bar.isVisible(), "鼠标一动，按钮和路径行要回来"
    assert win.slide_caption.isVisible()
