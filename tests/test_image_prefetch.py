"""「下一张」按下去要立刻动：换图的解码在静下来的时候先做好（T57）。

当时的症状：图片墙点「下一张 ▶」，按钮按下去半天画面才动 ——
因为换图是**主线程同步解码**（`QImageReader` 读 + 平滑缩放 + 合成留白），
实测一张 1200 万像素的手机照要 41 ms，2400 万像素的相机照更久；
轮播每 8 秒也会挨一次同样的卡顿（切换动画的第一帧就晚到）。

修法：每张图显示好、静一会儿（`PREFETCH_DELAY_MS`）之后，把"很可能要显示的
那一张"提前解码进 `_cache`。这里是这笔生意的六条规矩：

1. 预热过之后按「下一张」，**不再解码**（只剩一次查表）；
2. 预热是**只读**的：不 pop 池子、不动历史栈 / 回路栈、不换当前这张；
3. 切换动画正在跑的时候**不**预热 —— 那 40 ms 塞进 0.8 秒的动画里等于把它卡成幻灯片；
4. 预热的文件已经不在了：不炸、也**不**抢先替它报"文件不见了"
   （那是 T50 的活，等真该显示它的时候再由 `_pixmap` → `_drop_gone` 处理）；
5. 「退回来的路」非空时预热的是那条路上的那张（T53：退回 B 之后「下一张」要回到 C）；
6. 换窗口大小 / 换主题把缓存清空之后，会按新尺寸重新预热。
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


def make_png(path: str, color: str = "#3366cc") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(240, 160)
    pm.fill(QColor(color))
    pm.save(path)


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 3.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def make_widget(app, tmp_path, count: int = 4) -> SlideshowWidget:
    """一块独立的图片墙（不套主窗口：不需要扫曲库，测试跑得快）。"""
    folder = tmp_path / "相册"
    colors = ("#3366cc", "#cc3366", "#33cc66", "#ccaa33", "#6633cc")
    paths = []
    for i in range(count):
        p = str(folder / f"IMG_{i}.png")
        make_png(p, colors[i % len(colors)])
        paths.append(p)
    sh = SlideshowWidget()
    sh.resize(640, 420)
    sh.show()
    app.processEvents()
    sh._paths = paths                      # 测试自己拿着，方便挑候选
    sh._prefetch_timer.setInterval(10)     # 别真等 120 ms
    return sh


def spy_decode(sh) -> list[str]:
    """数一数这张图到底有没有真的回磁盘解码（命中缓存就不该进这里）。"""
    calls: list[str] = []
    orig = sh._load_scaled

    def spy(path, rotation=0):
        calls.append(path)
        return orig(path, rotation)

    sh._load_scaled = spy
    return calls


def key_for(sh, path: str) -> tuple:
    return (path, sh.width(), sh.height(), sh._fit, 0)


def wait_transition(app, sh) -> bool:
    return wait_until(app, lambda: sh._transition is None, timeout=3.0)


# ------------------------------------------------------ 1. 预热 = 点击不再解码
def test_prefetch_makes_the_next_click_instant(app, tmp_path):
    """静 10 ms 之后下一张已经算好；按「下一张」不再回磁盘（T57 的主账）。"""
    sh = make_widget(app, tmp_path)
    sh.set_images(sh._paths, randomize=False)

    cand = sh._prefetch_candidate()
    assert cand, "有 4 张图，静下来之后应该能猜出下一张"
    assert wait_until(app, lambda: key_for(sh, cand) in sh._cache), \
        "预热没做（下一张还不在缓存里）"

    calls = spy_decode(sh)
    sh.next_image()
    assert calls == [], f"预热之后按「下一张」还在解码（{calls}）：按钮又慢半拍了"
    assert sh._next_path == cand or sh.current_path == cand


# ------------------------------------------------------- 2. 预热是只读的
def test_prefetch_does_not_touch_the_play_order(app, tmp_path):
    """预热只许往缓存里放一张图：池子 / 历史 / 回路栈 / 当前这张一个都不许动。"""
    sh = make_widget(app, tmp_path)
    sh.set_images(sh._paths, randomize=False)
    wait_until(app, lambda: bool(sh._cache))

    def snapshot():
        return (
            list(sh._images), list(sh._pool), list(sh._history), list(sh._forward),
            sh.current_path, sh.rotation, sh.image_count, sh.can_go_back,
        )

    before = snapshot()
    sh._cache.clear()
    sh._prefetch_next()
    after = snapshot()
    assert before == after, "预热偷偷改了播放顺序 / 当前这张"
    assert sh._cache, "预热应该把图放进缓存"


# ------------------------------------------- 3. 动画进行中不许插一脚
def test_no_prefetch_while_a_transition_is_running(app, tmp_path):
    """切换动画正在跑（0.8 秒）时不预热：那 40 ms 会把动画卡成幻灯片。"""
    sh = make_widget(app, tmp_path)
    sh.set_images(sh._paths, randomize=False)
    wait_until(app, lambda: bool(sh._cache))

    sh.next_image()
    assert sh._transition is not None, "手动翻页应该立刻起一段切换动画"
    sh._cache.clear()
    calls = spy_decode(sh)
    sh._prefetch_next()
    assert calls == [], "动画途中去解码了：这段动画会掉帧"
    assert wait_transition(app, sh)


# --------------------------------- 4. 文件已经没了：不炸、也不抢先报
def test_prefetch_skips_a_file_that_vanished(app, tmp_path):
    """候选那张已经被删 / 目录被改名：预热直接跳过，不提前弹"文件不见了"（T50）。"""
    sh = make_widget(app, tmp_path)
    sh.set_images(sh._paths, randomize=False)
    wait_until(app, lambda: bool(sh._cache))

    cand = sh._prefetch_candidate()
    assert cand
    hits: list[str] = []
    sh.imageMissing.connect(hits.append)
    os.remove(cand)                     # 用户把这张删了 / 目录被改名
    sh._cache.clear()
    calls = spy_decode(sh)

    sh._prefetch_next()
    assert calls == [], "文件都不在了还去解码"
    assert hits == [], "预热抢先替下一张报了「文件不见了」，用户会以为自己弄丢图"
    assert cand in sh._images, "预热不该替 T50 提前把这张摘掉（真正显示时才摘）"


# ------------------------- 5. 退回来的路上那张才是"下一张"（T53 的规矩）
def test_prefetch_follows_the_back_path(app, tmp_path):
    """退回之后「下一张」要回到刚才那张：预热就得预热它，不许拿池子里随便一张充数。"""
    sh = make_widget(app, tmp_path)
    sh.set_images(sh._paths, randomize=False)
    wait_until(app, lambda: bool(sh._cache))

    first = sh.current_path
    sh.next_image()
    assert wait_transition(app, sh)
    second = sh.current_path
    assert second != first

    assert sh.prev_image(), "看过的图应该能退回去"
    assert wait_transition(app, sh)
    assert sh.current_path == first, "「上一张」应该回到刚才那张"
    assert sh._forward and sh._forward[-1] == second

    assert sh._prefetch_candidate() == second, "有回路栈时，预热的必须是回路栈最上面那张"
    assert wait_until(app, lambda: key_for(sh, second) in sh._cache), \
        "回路栈最上面那张没预热"
    calls = spy_decode(sh)
    sh.next_image()
    assert calls == [], "回路栈那张没预热：按「下一张」又回去解码了"
    assert sh._next_path == second or sh.current_path == second


# --------------------------------- 6. 换了窗口大小 / 主题：按新尺寸重来
def test_resize_invalidates_and_reprefetches(app, tmp_path):
    """缓存被清空（改窗口大小 / 换主题）之后，要按新尺寸重新预热一次。"""
    sh = make_widget(app, tmp_path)
    sh.set_images(sh._paths, randomize=False)
    wait_until(app, lambda: bool(sh._cache))

    sh.resize(sh.width() + 120, sh.height() + 80)
    pump(app, 0.05)
    cand = sh._prefetch_candidate()
    assert cand
    assert wait_until(app, lambda: key_for(sh, cand) in sh._cache), \
        "换了窗口大小之后没有按新尺寸重新预热"

    calls = spy_decode(sh)
    sh.next_image()
    assert calls == [], "新尺寸下按「下一张」又回去解码了"
