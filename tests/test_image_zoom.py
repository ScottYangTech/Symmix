"""图片墙滚轮缩放 / 放大拖动 / 自动暂停（T139）。

用户确认的行为口径：

1. 滚轮以鼠标位置为锚点放大，1× → 8×；缩小最小回到 1×；
2. 1× 时左键拖动无效；放大后左键拖动平移，不能把图片拖出可视区；
3. 光标：1× 箭头、放大后张开的小手、拖动时握紧的小手；
4. **真正改变缩放**的滚轮、点「↺ 逆时针 / ↻ 顺时针」会自动暂停轮播；
   「◀ 上一张 / 下一张 ▶」只是快看，不改变 timer / 暂停状态；
5. 放大查看时说明行显示「正在查看 N% · 已暂停 · 随机显示全部 N 张」；
6. 点「继续图片」恢复轮播，但当前缩放保留到换图；
7. 换图 / 旋转 / 删除 / 文件丢失 / 切换图片集合时缩放与平移清零；
8. 1× 走原来的 `_pixmap / _compose` 路径；放大时单独解码一张细节图，
   不进轮播缓存，放大期间不做下一张预解码。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QMouseEvent, QPixmap, QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.slideshow import SlideshowWidget  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_png(path: str, color: str = "#3366cc", size=(800, 600)) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(*size)
    pm.fill(QColor(color))
    pm.save(path)


def make_wav(path: str, seconds: float = 2.0) -> None:
    import numpy as np
    import soundfile as sf

    os.makedirs(os.path.dirname(path), exist_ok=True)
    sr = 8000
    t = np.arange(int(sr * seconds)) / sr
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), sr)


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 5.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def send_wheel(widget, pos: QPointF, delta: int = 120) -> None:
    """给控件发一个真的滚轮事件（正数 = 上滚放大）。"""
    global_pos = QPointF(widget.mapToGlobal(QPoint(int(pos.x()), int(pos.y()))))
    ev = QWheelEvent(
        pos,
        global_pos,
        QPoint(0, 0),
        QPoint(0, int(delta)),
        Qt.NoButton,
        Qt.NoModifier,
        Qt.ScrollUpdate,
        False,
    )
    QApplication.sendEvent(widget, ev)
    QApplication.processEvents()


def send_mouse(widget, kind, pos: QPointF, button, buttons) -> None:
    global_pos = QPointF(widget.mapToGlobal(QPoint(int(pos.x()), int(pos.y()))))
    ev = QMouseEvent(kind, pos, global_pos, button, buttons, Qt.NoModifier)
    QApplication.sendEvent(widget, ev)
    QApplication.processEvents()


def drag(widget, start: QPointF, end: QPointF) -> None:
    send_mouse(widget, QEvent.MouseButtonPress, start, Qt.LeftButton, Qt.LeftButton)
    send_mouse(widget, QEvent.MouseMove, end, Qt.NoButton, Qt.LeftButton)
    send_mouse(widget, QEvent.MouseButtonRelease, end, Qt.LeftButton, Qt.NoButton)


@pytest.fixture()
def widget(app, tmp_path):
    """独立的图片墙（4 张 800×600），缩放 / 拖动测试不需要扫曲库。"""
    folder = tmp_path / "相册"
    paths = []
    for i, color in enumerate(("#3366cc", "#cc3366", "#33cc66", "#ccaa33")):
        p = str(folder / f"IMG_{i}.png")
        make_png(p, color)
        paths.append(p)
    sh = SlideshowWidget()
    sh.resize(640, 420)
    sh.set_interval(60.0)
    sh.show()
    app.processEvents()
    sh._paths = paths
    sh._prefetch_timer.setInterval(10)
    sh.set_images(paths, randomize=False)
    sh.set_prefetch(0)                     # 默认关掉预热，个别用例自己打开
    app.processEvents()
    yield sh
    sh.deleteLater()


def zoom_in(sh: SlideshowWidget, times: int = 1, pos: QPointF | None = None) -> None:
    pos = pos or QPointF(sh.width() / 2.0, sh.height() / 2.0)
    for _ in range(times):
        send_wheel(sh, pos, 120)


# ------------------------------------------------------------ 1. 基本缩放
def test_wheel_zoom_in_and_out_with_cursor_and_auto_pause(app, widget):
    """上滚放大到 1.25×、自动暂停并换手型；下滚回到 1× 后释放细节图与光标。"""
    sh = widget
    pauses: list[bool] = []
    sh.pauseChanged.connect(pauses.append)
    assert sh.zoom == 1.0 and not sh.is_zoomed
    assert sh.cursor().shape() == Qt.ArrowCursor
    assert not sh.is_paused

    # 1× 时继续往下滚：不能更小，也不该暂停（用户确认的口径）
    send_wheel(sh, QPointF(320, 210), -120)
    assert sh.zoom == 1.0, "已经 1× 还往下滚不该改变缩放"
    assert not sh.is_paused, "1× 往下滚没有变化，不该触发自动暂停"

    send_wheel(sh, QPointF(400, 250), 120)
    assert abs(sh.zoom - 1.25) < 1e-6, f"一格滚轮应放大到 1.25×，实际 {sh.zoom}"
    assert sh.zoom_percent == 125
    assert sh.is_zoomed
    assert sh._zoom_detail is not None, "放大时应按需解码一张细节图"
    assert sh.cursor().shape() == Qt.OpenHandCursor, "放大后光标应是张开的小手"
    assert sh.is_paused, "滚轮真的改变了缩放就该自动暂停"
    assert pauses == [True], "自动暂停要发 pauseChanged，按钮文字才会立刻跟上"

    send_wheel(sh, QPointF(400, 250), -120)
    assert sh.zoom == 1.0 and not sh.is_zoomed
    assert sh._zoom_detail is None, "回到 1× 应释放高分辨率细节图"
    assert sh.cursor().shape() == Qt.ArrowCursor
    assert (sh.pan.x(), sh.pan.y()) == (0.0, 0.0)
    assert sh.is_paused, "回到 1× 不自动恢复轮播（要用户点继续）"


def test_zoom_clamps_between_one_and_the_max(app, widget):
    """缩放范围夹在 1× ~ 8×，不会越滚越大 / 越滚越小。"""
    sh = widget
    zoom_in(sh, 20)
    assert abs(sh.zoom - sh.ZOOM_MAX) < 1e-6, f"放大上限应是 {sh.ZOOM_MAX}×"
    assert sh.zoom_percent == int(round(sh.ZOOM_MAX * 100))

    for _ in range(30):
        send_wheel(sh, QPointF(320, 210), -120)
    assert sh.zoom == 1.0, "缩小最小回到 1×"
    assert not sh.is_zoomed and sh._zoom_detail is None


def test_zoom_is_anchored_at_the_mouse_position(app, widget):
    """以鼠标位置为锚点：缩放前后鼠标下面那个基准图坐标不变。"""
    sh = widget
    center = QPointF(sh.width() / 2.0, sh.height() / 2.0)
    pos = QPointF(center.x() + 60.0, center.y() + 40.0)
    v = pos - center
    world_before = (v - sh.pan) / sh.zoom

    zoom_in(sh, 1, pos)

    world_after = (v - sh.pan) / sh.zoom
    assert abs(world_after.x() - world_before.x()) < 0.01
    assert abs(world_after.y() - world_before.y()) < 0.01
    assert abs(sh.zoom - 1.25) < 1e-6


# ------------------------------------------------------------ 2. 拖动与边界
def test_drag_only_works_when_zoomed_and_stays_inside_bounds(app, widget):
    """1× 拖动无效；放大后拖动平移，但不能把图片拖出可视区。"""
    sh = widget
    first = sh.current_path
    center = QPointF(sh.width() / 2.0, sh.height() / 2.0)

    # 1×：拖一下什么都不变（也不换图）
    drag(sh, center, center + QPointF(180, 120))
    assert sh.zoom == 1.0
    assert (sh.pan.x(), sh.pan.y()) == (0.0, 0.0)
    assert sh.current_path == first
    assert sh.cursor().shape() == Qt.ArrowCursor

    zoom_in(sh, 3, center)                 # 约 1.95×，图片已经比窗口大
    assert sh.is_zoomed
    assert sh.cursor().shape() == Qt.OpenHandCursor

    start = center
    send_mouse(sh, QEvent.MouseButtonPress, start, Qt.LeftButton, Qt.LeftButton)
    assert sh.cursor().shape() == Qt.ClosedHandCursor, "拖动时应收成握紧的小手"
    send_mouse(
        sh,
        QEvent.MouseMove,
        start + QPointF(5000, 5000),
        Qt.NoButton,
        Qt.LeftButton,
    )
    bw, bh = sh._zoom_base_size()
    max_x = (bw * sh.zoom - sh.width()) / 2.0
    max_y = (bh * sh.zoom - sh.height()) / 2.0
    assert abs(sh.pan.x()) <= max_x + 0.01, "横向拖出了可视区，会露出空白"
    assert abs(sh.pan.y()) <= max_y + 0.01, "纵向拖出了可视区，会露出空白"
    assert sh.pan.x() != 0.0 or sh.pan.y() != 0.0, "放大后拖动应该真的发生平移"
    send_mouse(
        sh,
        QEvent.MouseButtonRelease,
        start + QPointF(5000, 5000),
        Qt.LeftButton,
        Qt.NoButton,
    )
    assert sh.cursor().shape() == Qt.OpenHandCursor
    assert sh.current_path == first, "拖动不该换图"


def test_drag_release_keeps_the_timer_paused_while_zoomed(app, widget):
    """放大查看中松开拖动是兜底：确保轮播仍停着；继续后再拖一次又会暂停。"""
    sh = widget
    center = QPointF(sh.width() / 2.0, sh.height() / 2.0)
    zoom_in(sh, 2, center)
    assert sh.is_paused

    sh.set_paused(False)                   # 用户点「继续图片」
    assert not sh.is_paused
    assert sh.is_zoomed, "点继续不强制清掉当前缩放（换图时才恢复）"

    drag(sh, center, center + QPointF(30, 20))
    assert sh.is_paused, "放大状态下拖动松开后 timer 必须停着"


# ------------------------------------------------------------ 3. 继续与换图
def test_continue_resumes_timer_and_zoom_resets_when_the_photo_changes(app, widget):
    """点继续恢复轮播，当前缩放保留；自动换到下一张时缩放才恢复 1×。"""
    sh = widget
    sh.set_interval(1.0)
    first = sh.current_path
    zoom_in(sh, 1, QPointF(sh.width() / 2.0, sh.height() / 2.0))
    assert sh.is_paused and sh.is_zoomed

    sh.set_paused(False)
    assert not sh.is_paused and sh.is_zoomed

    assert wait_until(app, lambda: sh.current_path != first, timeout=4.0), \
        "继续之后轮播没有恢复"
    assert wait_until(app, lambda: sh._transition is None, timeout=3.0)
    assert sh.zoom == 1.0, "换到下一张后缩放必须归零"
    assert sh._zoom_detail is None
    assert sh.cursor().shape() == Qt.ArrowCursor


def test_zoom_resets_on_rotate_delete_and_set_images(app, widget):
    """旋转 / 删除 / 切换图片集合时缩放和平移一起清零。"""
    sh = widget
    center = QPointF(sh.width() / 2.0, sh.height() / 2.0)

    zoom_in(sh, 2, center)
    assert sh.is_zoomed
    sh.rotate_current(90)
    assert sh.rotation == 90
    assert sh.zoom == 1.0 and sh._zoom_detail is None, "旋转后应回到 1×"
    assert sh.cursor().shape() == Qt.ArrowCursor

    zoom_in(sh, 2, center)
    target = sh.current_path
    os.remove(target)
    sh.drop_current()                      # 模拟删除当前这张
    assert sh.zoom == 1.0 and sh._zoom_detail is None, "删图换下一张后应回到 1×"

    zoom_in(sh, 2, center)
    sh.set_images(sh._paths, randomize=False)
    assert sh.zoom == 1.0 and sh._zoom_detail is None, "换了一套图应回到 1×"

    zoom_in(sh, 2, center)
    gone = sh.current_path
    os.remove(gone)
    assert sh._drop_gone(gone), "文件被删掉时 `_drop_gone` 应报告摘除"
    assert sh.zoom == 1.0 and sh._zoom_detail is None, "文件丢失后应回到 1×"


def test_wheel_is_ignored_while_a_transition_is_running(app, widget):
    """切换动画途中不接受滚轮缩放（和旋转同一规矩），也不该顺手暂停。"""
    sh = widget
    sh.next_image()
    assert sh._transition is not None
    send_wheel(sh, QPointF(sh.width() / 2.0, sh.height() / 2.0), 120)
    assert sh.zoom == 1.0
    assert not sh.is_paused
    assert wait_until(app, lambda: sh._transition is None, timeout=3.0)


# ------------------------------------------------------------ 4. 细节图与预解码
def test_zoom_detail_is_separate_and_blocks_prefetch_while_zoomed(app, widget):
    """细节图不进轮播缓存；放大期间不预解码下一张，回到 1× 后恢复。"""
    sh = widget
    sh.set_prefetch(2)
    sh._cache.clear()
    cand = sh._prefetch_candidate()
    assert cand
    assert wait_until(app, lambda: bool(sh._cache)), "预热没跑起来"
    sh._cache.clear()
    sh._src.clear()                        # 连解码缓存一起清，确认回到 1× 真的重解了

    calls: list[str] = []
    orig = sh._load_scaled

    def spy(path, rotation=0):
        calls.append(path)
        return orig(path, rotation)

    sh._load_scaled = spy
    zoom_in(sh, 1, QPointF(sh.width() / 2.0, sh.height() / 2.0))
    assert sh._zoom_detail is not None, "放大时应单独解出了细节图"
    assert sh._cache == {}, "细节图不该塞进轮播缓存 `_cache`"
    assert not sh._prefetch_timer.isActive()

    sh._prefetch_next()
    sh._prefetch_prev()
    assert calls == [], "放大查看期间不该再去解码下一张 / 上一张"

    send_wheel(sh, QPointF(sh.width() / 2.0, sh.height() / 2.0), -120)
    assert sh.zoom == 1.0 and sh._zoom_detail is None
    assert wait_until(app, lambda: bool(sh._cache)), "回到 1× 后应重新预热下一张"
    assert calls, "回到 1× 后预热应重新工作"


def test_zoomed_rendering_and_drag_shift_the_picture(app, tmp_path):
    """放大 / 拖动真的画在屏幕上：分色图拖一下，分界线跟着移动。"""
    from PySide6.QtGui import QImage, QPainter

    folder = tmp_path / "paint"
    os.makedirs(folder, exist_ok=True)
    path = str(folder / "half.png")
    pm = QPixmap(800, 600)
    p = QPainter(pm)
    p.fillRect(0, 0, 400, 600, QColor("#cc0000"))
    p.fillRect(400, 0, 400, 600, QColor("#0000cc"))
    p.end()
    pm.save(path)

    sh = SlideshowWidget()
    sh.resize(640, 420)
    sh.set_interval(60.0)
    sh.set_fit("cover")
    sh.show()
    app.processEvents()
    sh.set_images([path], randomize=False)
    sh.set_prefetch(0)
    app.processEvents()

    center = QPointF(sh.width() / 2.0, sh.height() / 2.0)
    zoom_in(sh, 2, center)                 # 1.5625×
    assert sh.is_zoomed

    def pixel(x: int, y: int) -> QColor:
        img = sh.grab().toImage().convertToFormat(QImage.Format_RGB32)
        return QColor(img.pixel(x, y))

    # 缩放围绕窗口中心：红 / 蓝分界线仍在正中，x=380 应还是蓝
    before = pixel(380, 210)
    assert before.blue() > before.red(), f"放大后分界线没在中心附近：{before.name()}"

    drag(sh, center, center + QPointF(100, 0))   # 往右拖：画面右移，分界线也右移
    after = pixel(380, 210)
    assert after.red() > after.blue(), f"拖动后画面没有跟着平移：{after.name()}"
    sh.deleteLater()


# ------------------------------------------------------------ 5. 主窗口界面联动
@pytest.fixture()
def window(app, tmp_path):
    images = tmp_path / "img"
    music = tmp_path / "music"
    for i, color in enumerate(("#3366cc", "#cc3366", "#33cc66")):
        make_png(str(images / f"pic{i + 1}.png"), color)
    make_wav(str(music / "a.wav"))

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.set("image_interval", 60.0)
    cfg.set("volume", 0.0)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    pump(app, 0.3)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    assert win.slideshow.image_count == 3
    yield win
    win.exit_photo_fullscreen()
    win.close()


def test_rotate_auto_pauses_but_next_and_prev_do_not(app, window):
    """旋转按钮自动暂停；上一张 / 下一张只是快看，不改变 timer / 暂停状态。"""
    win = window
    sh = win.slideshow
    assert not sh.is_paused

    before = sh.current_path
    win.btn_img_next.click()
    assert wait_until(app, lambda: sh.current_path != before, timeout=4.0)
    assert not sh.is_paused, "点「下一张」不该暂停自动轮播"

    win.btn_img_prev.click()
    assert wait_until(app, lambda: sh.current_path == before, timeout=4.0)
    assert not sh.is_paused, "点「上一张」不该暂停自动轮播"

    win.btn_rot_cw.click()
    pump(app, 0.2)
    assert sh.rotation == 90
    assert sh.is_paused, "点旋转按钮表示用户要仔细看，应自动暂停"
    assert "继续" in win.btn_slide.text(), "暂停后按钮文字应变成「继续图片」"
    assert win.slide_caption.count_text() == "已暂停 · 随机显示全部 3 张"

    win.btn_slide.click()                  # 继续图片
    pump(app, 0.2)
    assert not sh.is_paused
    assert "暂停" in win.btn_slide.text()
    assert win.slide_caption.count_text() == "随机显示全部 3 张"


def test_zoomed_caption_button_and_english_translation(app, window):
    """放大时说明行写「正在查看 N% · 已暂停 · …」，继续后保留缩放并去掉「已暂停」。"""
    win = window
    sh = win.slideshow
    send_wheel(sh, QPointF(sh.width() / 2.0, sh.height() / 2.0), 120)
    pump(app, 0.25)

    assert sh.is_zoomed and sh.is_paused
    assert "继续" in win.btn_slide.text()
    assert win.slide_caption.count_text() == "正在查看 125% · 已暂停 · 随机显示全部 3 张"

    win.set_language("en")
    pump(app, 0.25)
    try:
        assert win.slide_caption.count_text() == (
            "Viewing 125% · Paused · Random order · all 3 photos"
        ), "英文界面下缩放说明也要翻译"
    finally:
        win.set_language("zh")
        pump(app, 0.2)

    win.btn_slide.click()                  # 继续图片
    pump(app, 0.25)
    assert not sh.is_paused
    assert sh.is_zoomed, "点继续不强制清掉当前缩放"
    assert win.slide_caption.count_text() == "正在查看 125% · 随机显示全部 3 张"


def test_zoom_and_drag_work_in_fullscreen(app, window):
    """全屏模式下同样可以滚轮缩放和拖动。"""
    win = window
    win.enter_photo_fullscreen()
    pump(app, 0.25)
    sh = win.slideshow
    try:
        center = QPointF(sh.width() / 2.0, sh.height() / 2.0)
        zoom_in(sh, 3, center)
        assert sh.is_zoomed, "全屏里应该可以滚轮缩放"
        assert sh.is_paused, "全屏里缩放也应自动暂停"

        before = sh.pan
        drag(sh, center, center + QPointF(120, 80))
        after = sh.pan
        assert (after.x(), after.y()) != (before.x(), before.y()), \
            "全屏里放大后应该可以拖动查看"
    finally:
        win.exit_photo_fullscreen()
