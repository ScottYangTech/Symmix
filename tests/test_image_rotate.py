"""图片墙「旋转 90°」的界面级测试：顺时针 / 逆时针，且**只对当前这张生效**。

用户要的原话：\"增加旋转功能，每次旋转 90 度，分正旋和逆旋，并只对当前的图片管用。
换图之后，就恢复正常的显示。\"

所以这里钉住四件事：

1. 两颗按钮各转一个方向（↻ 顺时针 +90°、↺ 逆时针 −90°），转满一圈回到 0°；
2. 转的是**画面**，不动文件：磁盘上的 png 一字节不变（连修改时间都不变）；
3. 换图（下一张 / 上一张 / 删图）之后角度清零 —— 尤其\"退回刚才那张\"也要归零，
   否则用户会看到同一张图带着上次转过的角度又回来；
4. 转 90° 之后照片还在墙里（竖过来以后按新的宽高重新装进画面，不会被裁成一条）。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# 删图测试一律走物理删除：别往开发者真实回收站里塞临时文件（见 symmix/recycle.py）
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui.i18n_catalog import CATALOG  # noqa: E402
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


def make_png(path: str, color: str = "#3366cc", size=(160, 100)) -> None:
    """造一张横图（宽 > 高）：转 90° 之后应该变成竖的，好判断到底转没转。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(*size)
    pm.fill(QColor(color))
    painter = QPainter(pm)
    painter.end()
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
    """3 张横向图片 + 1 首歌的临时库（轮播间隔压到 1 秒，测起来快）。"""
    images = tmp_path / "img"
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
    assert win.slideshow.current_path
    yield win
    win.close()


def content_bbox(pm: QPixmap) -> tuple[int, int]:
    """量出画面里\"非留白\"那块的宽高（留白色是 theme.IMAGE_BG）。

    用来判断照片是横的还是竖的 —— 转 90° 之后必须宽高互换。
    """
    img = pm.toImage().convertToFormat(QImage.Format_RGBA8888)
    arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(
        img.height(), img.bytesPerLine() // 4, 4
    )[:, : img.width(), :3]
    bg = QColor(theme.IMAGE_BG)
    bg_rgb = np.array([bg.red(), bg.green(), bg.blue()], dtype=np.uint8)
    mask = np.any(arr != bg_rgb, axis=2)
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return 0, 0
    return int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)


def advance_next(win: MainWindow) -> str:
    """点「下一张 ▶」按钮翻页，等这一轮切换真的走完再返回新的路径。

    （左键点图片不再翻页了，所以这里走按钮 —— 和用户的真实操作一致。）
    """
    sh = win.slideshow
    before = sh.current_path
    win.btn_img_next.click()
    pump(QApplication.instance(), 0.05)
    assert wait_until(QApplication.instance(), lambda: sh.current_path != before)
    return sh.current_path



# ------------------------------------------------- 1. 两个方向各转 90°
def test_rotate_clockwise_and_counter_clockwise(app, window):
    """「↻ 顺时针」+90°、「↺ 逆时针」−90°：累计角度按 360 取模。"""
    win = window
    sh = win.slideshow
    assert sh.rotation == 0

    win.btn_rot_cw.click()
    pump(app, 0.1)
    assert sh.rotation == 90, "点「↻ 顺时针」之后应该是 90°"

    win.btn_rot_cw.click()
    pump(app, 0.1)
    assert sh.rotation == 180

    win.btn_rot_ccw.click()
    pump(app, 0.1)
    assert sh.rotation == 90, "「↺ 逆时针」要把角度减回去"

    win.btn_rot_ccw.click()
    app.processEvents()
    assert sh.rotation == 0, "逆时针转回原位后不该变成 270，要规整成 0"


def test_rotating_four_times_returns_the_original_picture(app, window):
    """转满一圈要回到"没转过"的样子（缓存里那张原图），不是差一点点。"""
    win = window
    sh = win.slideshow
    original = sh._cur.toImage()

    for _ in range(4):
        win.btn_rot_cw.click()
        app.processEvents()

    assert sh.rotation == 0
    assert sh._cur.toImage() == original, "转满 360° 后的画面必须和原图一模一样"


def test_rotated_photo_is_upright_not_cropped(app, window):
    """横图转 90° 以后应该**竖过来**，而且整张还在画面里（不能被裁成一条）。

    症状（会踩的坑）：先按原方向缩到刚好装下、再旋转 —— 转过来就超出画面，
    合成时被裁掉两边，用户看到的是一张被切过的竖条。
    """
    win = window
    sh = win.slideshow
    pump(app, 0.2)

    wide, high = content_bbox(sh._cur)
    assert wide > high, f"原图应该是横的：{wide}x{high}"

    win.btn_rot_cw.click()
    pump(app, 0.1)

    wide2, high2 = content_bbox(sh._cur)
    assert high2 > wide2, f"转 90° 之后应该竖过来：{wide2}x{high2}"
    assert wide2 <= sh.width() and high2 <= sh.height(), "转完不能超出画面"
    # 面积不该因为旋转缩水（等比缩放 + 居中，没有裁切）
    assert abs(wide2 * high2 - wide * high) <= max(2000, wide * high * 0.15), (
        f"旋转把画面裁掉了一块：{wide}x{high} -> {wide2}x{high2}"
    )


# ------------------------------------------------- 2. 不动文件
def test_rotation_never_touches_the_file_on_disk(app, window):
    """旋转只改内存里的显示：文件的字节数、修改时间、内容都不能变。"""
    win = window
    path = win.slideshow.current_path
    before = (os.path.getsize(path), os.path.getmtime(path))
    with open(path, "rb") as fh:
        digest = fh.read()

    win.btn_rot_cw.click()
    win.btn_rot_ccw.click()
    pump(app, 0.2)

    assert (os.path.getsize(path), os.path.getmtime(path)) == before, "旋转改到了磁盘上的文件"
    with open(path, "rb") as fh:
        assert fh.read() == digest, "旋转不该重写图片内容"


# ------------------------------------------------- 3. 换图恢复原样
def test_next_photo_is_upright_again(app, window):
    """转过 90° 之后换下一张：新的一张必须是正着的（角度不带走）。"""
    win = window
    sh = win.slideshow
    win.btn_rot_cw.click()
    pump(app, 0.1)
    assert sh.rotation == 90

    advance_next(win)

    assert sh.rotation == 0, "换图之后角度必须清零"
    wide, high = content_bbox(sh._cur)
    assert wide > high, f"下一张应该按原方向显示（横图）：{wide}x{high}"


def test_going_back_to_the_same_photo_does_not_bring_the_angle_back(app, window):
    """转 90° → 下一张 → 「◀ 上一张」退回同一张：角度也不能复活。

    这条最容易写漏：角度如果只按"路径"记，退回同一张时会把上次的 90° 又套上去，
    用户看到的是"我明明换过图了，它怎么还歪着"。
    """
    win = window
    sh = win.slideshow
    first = sh.current_path
    win.btn_rot_cw.click()
    pump(app, 0.1)
    assert sh.rotation == 90

    advance_next(win)
    assert sh.current_path != first

    win.btn_img_prev.click()
    assert wait_until(app, lambda: sh.current_path == first), "「◀ 上一张」没有退回原来那张"
    assert sh.rotation == 0, "退回同一张图时，上次转过的角度必须已经清掉"
    wide, high = content_bbox(sh._cur)
    assert wide > high, f"退回的这张应该正着显示：{wide}x{high}"


def test_deleting_the_rotated_photo_shows_an_upright_one(app, window):
    """转着图直接删掉：换上来那张是正着的，不能让"转过的角度"跟着新图跑。"""
    win = window
    sh = win.slideshow
    win.btn_rot_cw.click()
    pump(app, 0.1)

    removed = win.delete_current_image()
    assert removed
    assert wait_until(app, lambda: bool(sh.current_path) and sh.current_path != removed)

    assert sh.rotation == 0
    wide, high = content_bbox(sh._cur)
    assert wide > high, f"删图之后换上来这张应该正着显示：{wide}x{high}"


# ------------------------------------------------- 4. 没有图 / 双语
def test_rotate_buttons_are_disabled_without_a_photo(app, window):
    """墙上没有图时两颗按钮置灰，点了也不会崩（只给一句提示）。"""
    win = window
    win.slideshow.set_images([])
    win._sync_image_controls()
    pump(app, 0.1)

    assert not win.btn_rot_cw.isEnabled()
    assert not win.btn_rot_ccw.isEnabled()

    win.rotate_image(90)      # 绕过置灰直接调，确认它有兜底
    app.processEvents()
    assert "没有可旋转的" in win.status_label.text()


def test_rotation_is_ignored_while_a_transition_is_running(app, window):
    """切换动画进行中不接受旋转，而且提示说的是"正在切换"而不是"没有图"。

    那时 `_cur` 正在被换成下一张，转了也留不住 —— 与其把角度记成"新图也转 90°"
    （用户会以为新的一张本来是歪的），不如拦住并说明原因。
    """
    win = window
    sh = win.slideshow
    sh._transition = "fade"          # 模拟"正在切换"
    try:
        assert sh.rotate_current(90) is None
        assert sh.rotation == 0

        win.rotate_image(90)
        app.processEvents()
        assert "正在切换" in win.status_label.text()
    finally:
        sh._transition = None


def test_rotate_buttons_are_bilingual(app, window):
    """两颗旋转按钮的中文原文都在词表里，英文界面下不能还是中文。

    这两颗**不挂 tooltip**（T48）：↺ ↻ 加"逆/顺"两个字已经把方向和动作说全，
    用户原话"很直观的，可以不加" —— 原来那句"只对当前这张生效"的提示已经去掉，
    这里顺带钉住"别再挂回来"。
    """
    win = window
    assert "↺ 逆时针" in CATALOG and "↻ 顺时针" in CATALOG
    assert CATALOG["↺ 逆时针"] == "↺ 90°"
    assert CATALOG["↻ 顺时针"] == "↻ 90°"

    win.set_language("en")
    pump(app, 0.1)
    try:
        assert win.btn_rot_cw.text() == "↻ 90°"
        assert win.btn_rot_ccw.text() == "↺ 90°"
        assert win.btn_rot_cw.toolTip() == "", "旋转按钮很直观，不该再挂 tooltip（T48）"
        assert win.btn_rot_ccw.toolTip() == ""
    finally:
        win.set_language("zh")
        pump(app, 0.1)
    assert win.btn_rot_cw.text() == "↻ 顺时针"
    assert win.btn_rot_cw.toolTip() == ""

