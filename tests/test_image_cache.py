"""图片缓存张数与预解码档位（原本写死 8 张 / 只预热下一张，用户要求可见可调）。

为什么值得做成配置：换图是**主线程同步解码**（1200 万像素约 40 ms），
缓存张数直接决定"翻回去还顺不顺"；而每张位图 ≈ 窗口面积 × 4 字节（约 2~3 MB），
所以这个数字同时是"手感"和"内存"，必须让用户看得见、调得动。

两条实现红线：

1. 超上限时**只淘汰最老的那一张**。老代码是 `clear()`：写"缓存 8 张"，
   实际效果是"一超过 8 就全没了"，来回翻两张图每张都要重解码；
2. `image_prefetch = 0` 时必须真的不解码（已经排好的那一次也要取消），
   `= 2` 时退回方向（`_history` 栈顶）也要预热。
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

from symmix.ui.slideshow import SlideshowWidget  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_png(path: str, color: str = "#3366cc") -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(240, 160)
    pm.fill(QColor(color))
    pm.save(path)
    return path


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def settle(app, widget: SlideshowWidget, timeout: float = 3.0) -> None:
    """等当前这一轮切换动画走完（0.8 秒），不然 `next_image()` 会被直接忽略。"""
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if widget._transition is None:
            return
        time.sleep(0.01)


def step(app, widget: SlideshowWidget) -> None:
    """翻一张并等它落定。"""
    settle(app, widget)
    widget.next_image()
    settle(app, widget)



def build(app, tmp_path, count: int = 6) -> SlideshowWidget:
    names = ["#3366cc", "#cc6633", "#33cc66", "#cc3366", "#6666cc", "#cccc33"]
    paths = [
        make_png(str(tmp_path / f"p{i}.png"), names[i % len(names)]) for i in range(count)
    ]
    widget = SlideshowWidget()
    widget.resize(600, 400)
    widget.show()
    widget.set_images(paths, randomize=False, start_path=paths[0])
    pump(app, 0.3)
    return widget


def test_cache_limit_is_clamped_and_shrinks_immediately(tmp_path, app):
    """4~24 之外的值夹回来；调小之后立刻瘦身（不能等下次解码才生效）。"""
    widget = build(app, tmp_path, 6)
    try:
        assert widget.set_cache_limit(2) == 4        # 下限
        assert widget.set_cache_limit(999) == 24     # 上限
        for _ in range(5):
            step(app, widget)
        assert len(widget._cache) > 4
        widget.set_cache_limit(4)                    # 立刻淘汰到 4 张
        assert len(widget._cache) <= 4
        assert widget.cache_limit == 4
    finally:
        widget.close()
        pump(app, 0.1)


def test_cache_never_exceeds_the_limit(tmp_path, app):
    """连续翻 6 张之后缓存条目数不许超过上限（老代码会整表 clear，这里只淘汰最老的）。"""
    widget = build(app, tmp_path, 6)
    try:
        widget.set_cache_limit(4)
        for _ in range(6):
            step(app, widget)
        assert len(widget._cache) <= 4
    finally:
        widget.close()
        pump(app, 0.1)


def test_prefetch_off_really_decodes_nothing(tmp_path, app):
    """`image_prefetch = 0`：静下来之后缓存里只有眼前这一张。"""
    widget = build(app, tmp_path, 4)
    try:
        widget.set_prefetch(0)
        assert widget.prefetch_level == 0
        widget._cache.clear()        # 关掉之前已经预热过的那张不算数
        step(app, widget)
        pump(app, 0.5)               # 远超 PREFETCH_DELAY_MS，确认没人偷偷解码
        paths = {key[0] for key in widget._cache}
        assert paths == {widget.current_path}
    finally:
        widget.close()
        pump(app, 0.1)



def test_prefetch_two_also_warms_the_previous_photo(tmp_path, app):
    """档位 2：除了下一张，退回方向（历史栈顶）也先解码好。"""
    widget = build(app, tmp_path, 4)
    try:
        widget.set_prefetch(2)
        first = widget.current_path
        step(app, widget)
        settle(app, widget)
        pump(app, 0.4)             # 让预热定时器（120 ms）跑完
        cached = {key[0] for key in widget._cache}
        assert first in cached, "『上一张』没有被预热"
        assert widget.current_path in cached

    finally:
        widget.close()
        pump(app, 0.1)
