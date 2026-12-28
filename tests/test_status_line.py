"""左下角回执的折行（T110）：一行装不下就折成两行，再长才省略。

用户报的：物化收藏的回执很长（「已拷贝 5 首… · 已拷贝 7 张… · 5 首不在目录里…」），
左下角那一行**尾部直接被截掉**，剩下的信息彻底看不到。

在防什么：

* 长回执要**自动折行**，最多两行（这行会占左列下半区的高度，太长会把播放列表挤没）；
* 超过两行才补「…」，别让用户以为句子本来就这么短；
* 一行装得下就**保持一行**（绝大部分回执都是这样，不能凭空多占一行高度）；
* 时间到了整行收起，两行的高度一起还回去（`_show_status_row(False)`）；
* `text()` 永远是**完整原文**：主窗口有几处拿它和原句比对（撤红条 / 判断有没有消息），
  被省略过的句子不能让那些判断失效。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.status_line import MAX_LINES, StatusLine  # noqa: E402

LONG = (
    "已拷贝 5 首收藏到：D:\\Symmix\\Music\\Symmix收藏音乐 · 已拷贝 7 张收藏图片到："
    "D:\\Symmix\\Media\\Symmix收藏图片 · 5 首收藏的歌曲不在当前的音乐目录里，"
    "这次没有拷（把那些目录加回清单再物化就行）· 42 张收藏的图片不在当前的图片目录里，"
    "这次没有拷（把那些目录加回清单再物化就行）"
)


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 8.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


# ---------------------------------------------------------------- 控件本身
def test_short_receipt_stays_on_one_line(app):
    """一行装得下就一行：别为了"统一"把每条回执都占两行（左列空间很紧）。"""
    label = StatusLine()
    label.resize(900, 100)
    label.setText("音乐 1 首 · 图片 3 张")
    pump(app, 0.05)

    assert label.shown_text() == label.text() == "音乐 1 首 · 图片 3 张"
    assert label.heightForWidth(880) == label.fontMetrics().lineSpacing()


def test_two_lines_are_kept_whole(app):
    """正好两行时一个字都不许省。"""
    label = StatusLine()
    width = 400
    label.resize(width, 100)
    base = "长回执"
    # 按字体实测找"刚好排到两行"的长度：offscreen 下没有中文字体、真实机器上又不一样，
    # 写死字符数会让这条用例在别的环境红掉（脚本自己算，判的还是"两行不省略"这件事）。
    text = ""
    for count in range(8, 400):
        candidate = base * count
        if label._line_count(candidate, width) >= 2:
            text = candidate
            break
    if not text or label._line_count(text, width) != 2:
        pytest.skip("这个字体下找不到正好两行的长度")

    label.setText(text)
    pump(app, 0.05)
    assert label.shown_text() == text


def test_third_line_is_elided_and_height_is_capped(app):
    """超过两行就补省略号，高度封在两行 —— 不许长到把播放列表挤掉。"""
    label = StatusLine()
    width = 400
    label.resize(width, 100)
    base = "长回执"
    text = ""
    for count in range(8, 400):
        candidate = base * count
        if label._line_count(candidate, width) >= 3:
            text = candidate
            break
    if not text:
        pytest.skip("这个字体下排不出三行")

    label.setText(text)
    pump(app, 0.05)

    assert label.shown_text().endswith("…"), label.shown_text()
    assert len(label.shown_text()) < len(text)
    assert label.heightForWidth(width) == label.fontMetrics().lineSpacing() * MAX_LINES
    assert label.text() == text, "原文要留着（主窗口拿它比对原句）"


def test_long_receipt_wraps_to_two_lines(app):
    """真实的物化回执：折成两行、高度两行，不再被截成半句。"""
    label = StatusLine()
    label.resize(760, 100)
    label.setText(LONG)
    pump(app, 0.05)

    assert label.shown_text() != ""
    assert label.heightForWidth(760) == label.fontMetrics().lineSpacing() * 2
    # 这么长的句子两行也放不下：结尾补省略号，但前面的信息都还在
    assert label.shown_text().startswith("已拷贝 5 首收藏到：")


# ---------------------------------------------------------------- 主窗口
@pytest.fixture()
def window(app, tmp_path):
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    pump(app, 0.2)
    assert wait_until(app, lambda: win._scan_thread is None)
    yield win
    win.close()
    pump(app, 0.1)


def test_window_shows_two_line_receipt_then_collapses(app, window):
    """两行回执时状态行真的变高；到点收起，两行高度一起还回去（T110）。"""
    window._refresh_status()
    pump(app, 0.1)
    assert window.status_label.isHidden()

    window.set_status(LONG, seconds=0.3)
    pump(app, 0.1)
    assert not window.status_label.isHidden()
    assert window.status_label.text() == LONG, "原文要完整留在 text() 里"
    assert window.status_label.height() > window.status_label.fontMetrics().lineSpacing(), (
        "两行回执那一行要真的变高，别只画一行"
    )

    assert wait_until(app, lambda: window.status_label.isHidden(), timeout=3.0), \
        "到点整行收起"
    assert window.status_label.text() == ""
