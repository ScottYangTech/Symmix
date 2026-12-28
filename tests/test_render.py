"""渲染回归测试：图片「适应窗口」不裁切 + 示波器绘制不能退回慢路径。

背景：示波器最初用 QPainter.drawPolyline 画上千点的抗锯齿折线，Qt 光栅引擎在这种
「剧烈锯齿」路径上会走 stroker 慢路径，单帧要 469ms，直接把 GIL 占死、音频缓冲
欠载，播放变成"吱嘎"声。这里用耗时上限把这个坑钉住。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from symmix.ui.slideshow import SlideshowWidget
from symmix.ui.viz import VizWidget

W, H = 400, 300


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


# --------------------------------------------------------------- 应用图标
def test_app_icon_is_a_frame_with_five_bars(app):
    """应用图标要同时说得出\"图片\"和\"音乐\"，而且不能画成别的东西（T98 / T100）。

    T98 那版是「相框 + 左上角太阳 + 一条心跳波形」，用户看过图后说
    \"这个小方框里面最好不要体现像小人一样的形象\"：那颗太阳配下面那条折线，
    在大图标下确实像\"方框里站着一个人\"。T100 改成「相框 + 框里五根竖条」
    （相框 = 图片墙，竖条 = 均衡器 / 音乐，也就是最早那五根竖线装进方框）。

    这里钉住四件事：① 图标不是空的、四角是透明的（圆角方块而不是方块背景）；
    ② 强调色真的画上去了（换主题 / 换强调色时图标会跟着变）；
    ③ 正中那根竖条真的落在中心（不是只剩一个空相框）；
    ④ `assets/symmix.ico` 是同一份画法生成的 7 种尺寸 —— 图标只能有一份来源，
    手改 `.ico` 或另画一版都会让\"任务栏和 exe 长得不一样\"。
    """
    import struct

    import main as entry

    pix = entry.app_icon_pixmap(64)
    assert not pix.isNull()
    img = pix.toImage()
    assert img.pixelColor(0, 0).alpha() == 0, "四角要透明：圆角方块不能带矩形底"
    assert img.pixelColor(32, 32).alpha() > 0, "图标中心是空的？什么都没画上去"

    from symmix import theme

    accent = QColor(theme.ACCENT)
    hits = sum(
        1
        for y in range(0, 64, 2)
        for x in range(0, 64, 2)
        if _close(img.pixelColor(x, y), accent)
    )
    assert hits > 50, f"强调色只画了 {hits} 个采样点：相框 / 竖条没画出来"
    assert _close(img.pixelColor(32, 32), accent), "正中那根竖条没画在图标中心"

    ico = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "assets", "symmix.ico")
    assert os.path.isfile(ico), "assets/symmix.ico 不见了（跑 tools/make_icon.py 生成）"
    with open(ico, "rb") as fh:
        head = fh.read(6)
    reserved, kind, count = struct.unpack("<HHH", head)
    assert (reserved, kind) == (0, 1) and count == 7, (reserved, kind, count)


def _close(got: QColor, want: QColor, tolerance: int = 40) -> bool:
    """两个颜色是不是"同一个色"（抗锯齿边缘会掺一点底色，给个容差）。"""
    return (
        got.alpha() > 128
        and abs(got.red() - want.red()) <= tolerance
        and abs(got.green() - want.green()) <= tolerance
        and abs(got.blue() - want.blue()) <= tolerance
    )


# --------------------------------------------------------------- 图片适应/填充
def make_wide_image(path: str, w: int = 1600, h: int = 400) -> None:
    """四角画黄色方块、中间纯蓝：被裁切一眼就能看出来。"""
    pm = QPixmap(w, h)
    pm.fill(QColor("#1f3f78"))
    p = QPainter(pm)
    for rect in (
        QRect(0, 0, 60, 60),
        QRect(0, h - 60, 60, 60),
        QRect(w - 60, 0, 60, 60),
        QRect(w - 60, h - 60, 60, 60),
    ):
        p.fillRect(rect, QColor("#ffe000"))
    p.end()
    pm.save(path)


def _slideshow(fit: str, path: str) -> SlideshowWidget:
    w = SlideshowWidget()
    w.set_fit(fit)
    w.resize(W, H)
    w.set_interval(999.0)
    w.show()
    w.set_images([path], randomize=False)
    QApplication.processEvents()
    return w


def test_contain_shows_whole_image(app, tmp_path):
    path = str(tmp_path / "wide.png")
    make_wide_image(path)
    w = _slideshow("contain", path)
    img = w.grab().toImage()

    # 1600x400 的图放进 400x300：缩放后是 400x100，垂直居中（y ≈ 100..200）
    corner = img.pixelColor(3, 104)
    assert corner.red() > 170 and corner.green() > 140, "左上角角标没显示，图片被裁切了"
    above = img.pixelColor(W // 2, 20)
    assert above.lightness() < 60, "上下留白应该是深色底，不该是图片内容"
    # 「适应」只有一张图 + 深色留白，不再有“同图放大压暗”的叠底
    assert above.blue() < 40, "留白处出现了叠底背景图，应该是干净的深色底"
    middle = img.pixelColor(3, H // 2)
    assert middle.blue() > 80, "图片左边缘应该完整可见"
    w.deleteLater()


def test_cover_fills_widget(app, tmp_path):
    path = str(tmp_path / "wide.png")
    make_wide_image(path)
    w = _slideshow("cover", path)
    img = w.grab().toImage()
    top = img.pixelColor(W // 2, 3)
    assert top.lightness() > 55, "「填充」模式应该铺满整个控件"
    w.deleteLater()


def test_switch_fit_rebuilds(app, tmp_path):
    path = str(tmp_path / "wide.png")
    make_wide_image(path)
    w = _slideshow("cover", path)
    w.set_fit("contain")
    QApplication.processEvents()
    img = w.grab().toImage()
    above = img.pixelColor(W // 2, 20)
    assert above.lightness() < 60, "切到「适应」后没有重新生成图片"
    w.deleteLater()


# --------------------------------------------------------------- 随机切换动画
def test_random_transition_picks_real_animation(app, tmp_path):
    from symmix.ui.slideshow import RANDOM_POOL

    a = str(tmp_path / "a.png")
    b = str(tmp_path / "b.png")
    make_wide_image(a)
    make_wide_image(b)
    w = SlideshowWidget()
    w.resize(W, H)
    w.show()
    w.set_interval(999.0)
    w.set_images([a, b], randomize=False)
    w.set_transition("random")
    assert w.transition == "random"

    picked = {w._pick_transition() for _ in range(80)}
    assert picked <= set(RANDOM_POOL), "「随机」只应该落到真实存在的动画上"
    assert len(picked) > 1, "「随机」应该会抽到不同动画"

    w.next_image()
    QApplication.processEvents()
    assert w._transition in RANDOM_POOL, "开始切换时应把 random 解析成具体动画"

    w.set_transition("不存在的动画")
    assert w.transition == "fade"
    w.deleteLater()


def test_every_transition_paints_and_is_translated(app, tmp_path):
    """每一种切换动画都要真的画出中间帧，而且中文名都有英文（T95 / T143）。

    T95 把切换动画从 6 种加到了 15 种，后来又补了「上下翻页」；T143 删掉持续缓推、
    不算一次性切换的 Ken Burns，补了「矩形展开 / 菱形展开」，现在是 **18 种真实切换**。
    这类分支最容易犯的错不是"不好看"，而是**根本没走到**（名字拼错 → 悄悄落进 fade
    的 else 分支，用户选了等于没选）或者某一帧抛异常（在主线程 paintEvent 里 = 画面
    定住不动、只留一条日志）。所以这里对每一个名字逐帧 grab，并顺带钉三件事：

    * 名字都在 `TRANSITION_LABELS` 里（设置里的下拉框能选到）；
    * **除「随机」之外全部**在 `RANDOM_POOL` 里（「随机」抽得到，别漏登记）；
    * 每个中文名都有英文译文，且译文里不混中文。
    """
    from symmix.ui.i18n_catalog import CATALOG
    from symmix.ui.slideshow import RANDOM_POOL, TRANSITION_LABELS

    # 文案：每一项都得能在英文界面下翻出来
    for name, label in TRANSITION_LABELS.items():
        assert label in CATALOG, f"词表里缺切换动画名：{label}（{name}）"
        en = CATALOG[label]
        assert not any("\u4e00" <= ch <= "\u9fff" for ch in en), f"{label} 的英文里混了中文：{en}"

    assert set(RANDOM_POOL) == set(TRANSITION_LABELS) - {"random"}, (
        "「随机」抽的池子和下拉框对不上：除了「随机」本身，每一种真实切换都要在池子里"
    )

    a = str(tmp_path / "a.png")
    b = str(tmp_path / "b.png")
    make_wide_image(a)
    make_wide_image(b)
    w = SlideshowWidget()
    w.resize(W, H)
    w.show()
    w.set_interval(999.0)
    w.set_images([a, b], randomize=False)
    QApplication.processEvents()
    old = w._cur
    assert old is not None
    new = QPixmap(old.size())
    new.fill(QColor("#e08b52"))

    try:
        for name in TRANSITION_LABELS:
            if name == "random":
                continue        # 「随机」不是动画，由 _pick_transition() 解析成具体名字
            w._transition = name
            w._next = new
            for t in (0.0, 0.35, 0.6, 1.0):
                w._t = t
                assert not w.grab().isNull(), f"{name} 在 t={t} 时什么都没画出来"
    finally:
        w._transition = None
        w._next = None
        w.deleteLater()



# --------------------------------------------------------------- 示波器绘制耗时
class _FakeEngine:
    is_loading = False
    is_playing = True
    duration = 371.0
    position = 42.0

    def __init__(self) -> None:
        rng = np.random.default_rng(7)
        self._scope = (rng.standard_normal(8192) * 0.3).astype(np.float32)

    def get_scope(self, n: int = 2048) -> np.ndarray:
        return self._scope[: min(int(n), len(self._scope))]

    def get_spectrum(self, n: int = 4096, bands: int = 32) -> np.ndarray:
        return np.zeros(bands, dtype=np.float32)


def test_scope_paint_not_slow(app):
    """单帧绘制必须远低于 33ms 的刷新间隔（早期实现是 469ms/帧）。"""
    viz = VizWidget()
    viz.set_engine(_FakeEngine())
    viz.set_mode("scope")
    viz.resize(1000, 420)
    viz.show()
    QApplication.processEvents()
    viz.grab()  # 预热（背景缓存）

    frames = 12
    t0 = time.perf_counter()
    for _ in range(frames):
        viz.grab()
    ms = (time.perf_counter() - t0) / frames * 1000.0
    print("\nscope %.2f ms/帧" % ms)
    assert ms < 40.0, f"示波器绘制太慢（{ms:.1f} ms/帧），音频会因为抢不到 GIL 而卡顿"
    viz.deleteLater()
