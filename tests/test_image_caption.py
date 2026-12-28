"""图片墙说明文字与图片**分开显示**、旋转按钮挪到「下一张」后面（用户反馈的布局）。

用户原话：

1. "图片的文件名，和随机多少张的提示得往下放，不能盖住图片。即图片显示跟文字显示分开。"
2. "把逆时针和顺时针按钮下移，放在下一张按钮的后面。"

改之前：那两行字画在照片底部的 78px 黑色渐隐带上（`_paint_caption`），
竖图 / 亮照片的下沿等于被盖掉一截；旋转两颗自己占一行、在底部按钮的**上面**。

这里钉住四件事：

1. 说明行是独立控件，几何上**排在图片墙下面**（不是画在图片里，也不是它的子控件）；
2. 图片墙本身不再画任何字幕（`_paint_caption` 删掉了），照片最下面一行像素
   必须还是照片原色 —— 用 `cover` 铺满一张纯色图，被黑带压过就会变暗；
3. 说明行显示**完整路径**（不是文件名）和「随机 N 张」，换图 / 暂停会跟着变；
4. 「↺ 逆时针 / ↻ 顺时针」在翻页那一行、紧跟在「下一张」后面。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.slideshow import SlideCaption, SlideshowWidget  # noqa: E402

PHOTO = "#3366cc"          # 纯色照片：被黑带压过就会明显变暗


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_png(path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(200, 120)
    pm.fill(QColor(PHOTO))
    pm.save(path)


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 4.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture()
def window(app, tmp_path):
    """3 张纯色图片的临时库；`image_fit=cover` 让照片铺满整块，方便查像素。"""
    images = tmp_path / "相册" / "2012_01_23_30_玩积木"
    for i in range(3):
        make_png(str(images / f"IMG_120{i}.JPG"))

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("image_dirs", [{"path": str(images.parent), "enabled": True}])
    cfg.set("image_interval", 60.0)        # 测试期间别自己换图
    cfg.set("image_fit", "cover")
    cfg.set("volume", 0.0)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    assert wait_until(app, lambda: win.slideshow.image_count == 3)
    pump(app, 0.3)
    yield win
    win.close()


# ------------------------------------------------- 1. 文字不压在图片上
def test_caption_is_a_separate_row_below_the_photo(app, window):
    """说明行必须是独立控件，且几何位置在图片墙**下面**（不重叠）。"""
    win = window
    cap = win.slide_caption
    assert isinstance(cap, SlideCaption)
    assert cap is not win.slideshow, "说明行不该再画在图片里"
    assert win.slideshow.findChild(SlideCaption) is None, "说明行不能是图片墙的子控件"

    top = cap.mapTo(win, QPoint(0, 0)).y()
    photo = win.slideshow.mapTo(win, QPoint(0, 0))
    photo_bottom = photo.y() + win.slideshow.height()
    assert top >= photo_bottom, f"说明行压在图片上了：{top} < {photo_bottom}"
    assert cap.height() > 0 and cap.isVisible()


def test_photo_bottom_rows_are_not_covered_by_any_scrim(app, window):
    """照片最底下几行像素仍是照片原色：原来那条 78px 黑色渐隐带已经删掉。

    这是"不盖住图片"的硬指标 —— 只要还有谁往图片上糊一层半透明黑，
    纯色照片的底部像素就会变暗，这里立刻抓到。
    """
    win = window
    assert not hasattr(SlideshowWidget, "_paint_caption"), "字幕方法不该留在图片墙里"
    pump(app, 0.2)
    pm = win.slideshow.grab()
    assert not pm.isNull()
    img = pm.toImage().convertToFormat(QImage.Format_RGB32)
    want = QColor(PHOTO)
    y = img.height() - 2                     # 贴着底边的那一行
    for x in (img.width() // 4, img.width() // 2, img.width() * 3 // 4):
        got = QColor(img.pixel(x, y))
        assert abs(got.red() - want.red()) <= 6, f"照片底部被压暗了：{got.name()} @x={x}"
        assert abs(got.green() - want.green()) <= 6, f"照片底部被压暗了：{got.name()} @x={x}"
        assert abs(got.blue() - want.blue()) <= 6, f"照片底部被压暗了：{got.name()} @x={x}"


# ------------------------------------------------- 2. 文字内容与联动
def test_caption_shows_full_path_and_random_count(app, window):
    """说明行给的是**完整路径** + 「随机显示全部 N 张」（同名照片要靠目录才分得清）。

    N 前面必须写清它是**全部的还是收藏的**（T108）：只写「随机 3 张」时，用户在
    整库几千张的情况下看到 3 会以为数字坏了 —— 左边说"现在看到的是哪一套"、
    右端那颗按钮说"点一下会变成哪样"，两句话分工。
    """
    win = window
    path = win.slideshow.current_path
    assert win.slide_caption.caption_text() == path
    assert os.sep in win.slide_caption.caption_text()
    assert win.slide_caption.count_text() == "随机显示全部 3 张"
    # 路径已经整行画出来了，**不再挂 tooltip**（T45：鼠标扫过去弹一个同内容的
    # 悬浮框纯属打扰，还挡住照片）
    assert win.slide_caption.toolTip() == "", "说明行不该再弹路径 tooltip"


def test_caption_says_whether_the_count_is_all_or_favorites_only(app, window):
    """切到「只看收藏」之后那句要改口成「随机显示收藏 N 张」（T108）。

    只有 3 张里收藏 1 张：全部视图写「随机显示全部 3 张」、收藏视图写
    「随机显示收藏 1 张」—— 用户一眼能对上"我这几个收藏"和屏幕上的数字。
    """
    win = window
    assert win.toggle_image_favorite() is True, "先给眼前这张点个 ♥"
    win.set_image_favorites_only(True)
    pump(app, 0.2)

    assert win.slideshow.favorites_only
    assert win.slide_caption.count_text() == "随机显示收藏 1 张"
    assert win.slide_caption.caption_text() == win.slideshow.current_path

    win.set_image_favorites_only(False)
    pump(app, 0.2)
    assert win.slide_caption.count_text() == "随机显示全部 3 张"


def test_caption_follows_the_next_photo_and_pause(app, window):
    """换图 / 暂停时说明行跟着变（它由主窗口在轮询里推，不会停在旧内容上）。"""
    win = window
    before = win.slideshow.current_path
    win.next_image()
    assert wait_until(app, lambda: win.slideshow.current_path != before)
    pump(app, 0.2)                            # 等一次 _on_poll
    after = win.slideshow.current_path
    assert win.slide_caption.caption_text() == after, "换了图，说明行还停在上一张"

    win.slideshow.set_paused(True)
    pump(app, 0.2)
    assert win.slide_caption.count_text() == "已暂停 · 随机显示全部 3 张"



# ------------------------------------------------- 3. 旋转按钮的位置
def test_rotate_buttons_follow_the_next_button(app, window):
    """「↺ 逆时针 / ↻ 顺时针」和翻页按钮同一行，顺序紧跟「下一张」。

    按钮条现在按宽度自动收敛（宽 → 一排、窄 → 两排，见 T42），
    所以两种排法都要验一遍：只有"跟着下一张"这条是硬要求，
    排几排由窗口宽度决定。
    """
    win = window
    bar = win._footer_bar

    def assert_after_next(row):
        i_next = row.index(win.btn_img_next)
        assert row.index(win.btn_rot_ccw) == i_next + 1, "逆时针没跟在「下一张」后面"
        assert row.index(win.btn_rot_cw) == i_next + 2, "顺时针没跟在「下一张」后面"
        assert row.index(win.btn_img_prev) == i_next - 1

    # 窄窗口（默认 1200 的右半栏放不下七颗）：两排，翻页 + 旋转在上面
    win.resize(980, 680)
    pump(app, 0.25)
    rows = bar.rows()
    assert len(rows) == 2, f"980 宽时应该退回两排：{[[b.text() for b in r] for r in rows]}"
    assert_after_next(rows[0])
    nav = win.btn_img_next.mapTo(win, QPoint(0, 0)).y()
    act = win.btn_del_image.mapTo(win, QPoint(0, 0)).y()
    assert act > nav, "第二排（打开目录 / 暂停 / 删除）应该在翻页那排下面"

    # 宽窗口：七颗收进一排，顺序不变、全部在同一条水平线上
    win.resize(1900, 780)
    pump(app, 0.3)
    rows = bar.rows()
    assert len(rows) == 1, f"窗口放得下时应该排成一排：{[[b.text() for b in r] for r in rows]}"
    seq = rows[0]
    assert_after_next(seq)
    assert seq.index(win.btn_del_image) == len(seq) - 1, "「删除图片」永远在最右边"
    assert len({b.mapTo(win, QPoint(0, 0)).y() for b in seq}) == 1, "一排时按钮没对齐"
