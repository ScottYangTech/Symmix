"""图片墙发现「文件已经不在硬盘上」时的行为（T50）。

当时的症状（用户在 VMware 里测出来的）：把图片目录 `D:/Symmix/Photos/图片2` 改名成 `图片2g`
之后，程序既不换图也不报错 —— 画面定在最后一张能读的图上，而图片下面那行说明
还写着 `D:/Symmix/Photos/图片2/IMG_0001.JPG`，一条已经不存在的路径。

根因两条，缺一不可：

1. 图片清单是**扫目录那一刻的快照**，运行期从不复查文件还在不在；
2. 解码失败被静默吞掉（`_load_scaled` 的 `except` → `None` → 进 `_bad` → 跳过），
   于是"撞到失效文件"这件事既不显示也不上报。

这里钉住四条：
* 目录改名后**不许再显示那条假路径**（说明行收起，画面改成"文件不在硬盘上"）；
* 右半提示条只提醒一次（按目录去重），绝不刷屏；左半（音乐）那条不许被点着；
* 改回来 + 重新扫一遍，图片能恢复（`_bad` 里"其实又回来了"的路径要放回）；
* 换窗口大小这种"重新回磁盘读"的动作也要走同一条路，不能弹回旧画面。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtGui import QColor, QPainter, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_wav(path: str, seconds: float = 2.0) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * seconds)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)


def make_png(path: str, color: str = "#3366cc") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(160, 100)
    pm.fill(QColor(color))
    painter = QPainter(pm)
    painter.end()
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


@pytest.fixture()
def window(app, tmp_path):
    """3 张图（都在同一个目录里）+ 1 首歌；轮播间隔压到 1 秒。"""
    images = tmp_path / "图片2"
    music = tmp_path / "music"
    for i, color in enumerate(("#3366cc", "#cc3366", "#33cc66")):
        make_png(str(images / f"pic{i + 1}.png"), color)
    make_wav(str(music / "a.wav"))

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.set("image_interval", 1.0)
    cfg.set("volume", 0.0)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1100, 660)
    win.show()
    pump(app, 0.3)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    assert win.slideshow.image_count == 3
    yield win, images
    win.close()


def vanish(images) -> str:
    """把图片目录改名（用户的原样操作），返回新路径。"""
    renamed = str(images) + "g"
    os.rename(str(images), renamed)
    return renamed


# ------------------------------------------------- 1. 不显示已经不存在的路径
def test_renaming_the_folder_stops_showing_the_stale_path(app, window):
    """目录改名后：说明行收起、画面提示"文件不在硬盘上"，不许继续演旧照片。

    为什么要钉死：画面定住 + 路径照旧写着，用户看到的是"一切正常"的假象 ——
    照片其实早就不在硬盘上了，而他还在等下一张。
    """
    win, images = window
    sh = win.slideshow
    stale = sh.current_path
    assert stale and os.path.isfile(stale)

    vanish(images)
    win.btn_img_next.click()          # 手动翻页 = 一定会去读下一张的文件

    assert wait_until(app, lambda: sh.current_path == "", 4.0), \
        "目录改名后还在显示一张已经不存在的图（说明行会跟着报假路径）"
    pump(app, 0.3)                    # 让 _on_poll 把说明行 / 按钮同步一遍

    assert sh.image_count == 0, "已经不存在的图片应该从清单里摘掉"
    assert win.slide_caption.caption_text() == "", "说明行还在写一条不存在的路径"
    assert win.slide_caption.isHidden(), "没有图片时那一行说明应该整行收起"
    assert sh._cur is None, "墙上还留着那张图的旧像素"
    assert sh._gone_hint, "空墙时要能说清原因（不是「还没添加目录」而是「文件不在了」）"
    assert not win.btn_del_image.isEnabled(), "墙上没图了还让人点「删除图片」"


# ------------------------------------- 2. 提示条：右半、只一次、钉住不消失
def test_missing_folder_is_reported_once_on_the_photo_side(app, window):
    """撞到失效文件：右半提示条说一次，按目录去重，并且钉住不自动消失。

    为什么要去重：轮播每 1~8 秒就撞到下一张失效的图，同一个目录能连撞十几次；
    每次弹一条红字，提示条就变成刷屏器，用户反而学不到"该按 F5"。
    为什么要钉住：这是"你的图片可能真的没了"，自己消失掉就错过了。
    """
    win, images = window
    sh = win.slideshow
    hits: list[str] = []
    sh.imageMissing.connect(hits.append)

    vanish(images)
    win.btn_img_next.click()
    assert wait_until(app, lambda: sh.current_path == "", 4.0)

    # 三张图都在这个目录里：三张都失效，但只该报一次
    win.btn_img_next.click()
    pump(app, 0.4)

    assert len(hits) == 1, f"同一个目录报了好几次（{len(hits)} 次），会刷屏"
    assert win.image_notice_bar.isVisible(), "提示要出现在右半（图片那一侧）"
    assert not win.notice_bar.isVisible(), "图片的事不该占用左半（音乐）那条提示"
    assert os.path.basename(str(images)) in win.image_notice_text.text()
    assert "F5" in win.image_notice_text.text(), "提示里要说清下一步（按 F5 重扫）"
    assert not win.image_notice._timer.isActive(), "这条提示被设成了自动消失（应钉住）"


# ------------------------------------------- 3. 改回来 + 重扫：图片能恢复
def test_photos_come_back_after_renaming_back_and_rescanning(app, window):
    """目录改回原名再重扫（F5）：图片要能全部回来、墙上重新有图。

    为什么要钉死：`_bad` 里"读不出来"的路径以前从不清空 —— 文件回来了也永远被挡在墙外，
    用户看到的是"我明明有图，墙上却是空的"，只能重启程序。
    """
    win, images = window
    sh = win.slideshow
    renamed = vanish(images)
    win.btn_img_next.click()
    assert wait_until(app, lambda: sh.image_count == 0, 4.0), "改名后清单没清空"

    os.rename(renamed, str(images))          # 用户把名字改回来
    win.reload_library()                     # = 按 F5

    assert wait_until(app, lambda: win._scan_thread is None and sh.image_count == 3), \
        "改回目录名并重扫之后，图片没有恢复"
    assert sh.current_path and os.path.isfile(sh.current_path), "恢复之后墙上应该是真图"
    assert not win.image_notice_bar.isVisible(), "重扫成功之后那条「文件不在了」应该撤掉"


# ----------------------------- 4. 换窗口大小 = 重新回磁盘读，也走同一条路
def test_resizing_after_the_folder_vanished_shows_the_missing_hint(app, window):
    """改窗口大小会让缓存作废、按新尺寸重新解码：这条路也要认出"文件没了"。

    为什么要单列一条：平时画面用的是内存里的 QPixmap，改名之后它看着还"正常"；
    只有重新回磁盘的那一刻会露馅。漏了这条路，用户一拉窗口就看到
    「图片加载失败」+ 一条假路径。
    """
    win, images = window
    sh = win.slideshow
    assert sh.current_path

    vanish(images)
    sh.resize(max(200, sh.width() - 40), max(200, sh.height() - 30))
    pump(app, 0.3)

    assert sh.current_path == "", "换窗口大小之后又弹回了那张已经不存在的图"
    assert sh._gone_hint, "空墙的原因没标出来（应说明是文件不在了）"
