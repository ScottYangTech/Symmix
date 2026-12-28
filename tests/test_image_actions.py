"""图片墙「点图不动作 / 删图」的界面级测试。

覆盖的需求（用户最终确认的四条）：

1. **左键点一下图片什么都不发生**：翻页已经有「◀ 上一张 / 下一张 ▶」两颗按钮了，
   点图再翻页会让人不敢点（想仔细看时手一抖图就跳走）。点图唯一的副作用是拿键盘焦点；
2. 右下角常驻一个「删除图片」按钮，**任何时候**（跑着 / 暂停）点它都删当前显示的那张图；
3. **Delete 键什么都不删**（T81）：删图只认那颗按钮，误触一次就丢一张照片太糟；
4. 删完之后墙上立刻接上下一张，提示走右半（图片侧）那条红字。

另外钉住两条容易写错的边界：
* 焦点在别处（勾选框 / 按钮）时 Delete 也不删图；
* 焦点在播放列表上时 Delete 同样什么都不删（曲目只认行尾「删除」按钮）。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# 测试一律走“物理删除”：既不想往用户真实的回收站里塞临时文件，也不希望断言
# 依赖 Shell 的行为（见 symmix/recycle.py 的 SYMMIX_TRASH）。
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QColor, QPainter, QPixmap  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_wav(path: str, seconds: float = 3.0) -> None:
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
    """3 张图 + 2 首歌的临时库；切换间隔压到 1 秒，测起来不用等太久。"""
    images = tmp_path / "img"
    music = tmp_path / "music"
    for i, color in enumerate(("#3366cc", "#cc3366", "#33cc66")):
        make_png(str(images / f"pic{i + 1}.png"), color)
    make_wav(str(music / "a.wav"))
    make_wav(str(music / "b.wav"))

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


def click_image(win: MainWindow) -> str:
    """在图片墙正中点一下鼠标左键（和用户的操作完全一致），返回点完的时刻显示的那张图。

    点下去**不该**有任何副作用（不翻页、不暂停），所以这里不等 `current_path` 变化 ——
    等它反而等于假设“点图会换图”。只把事件泵一下，让焦点 / 重绘有机会处理。
    """
    sh = win.slideshow
    QTest.mouseClick(
        sh, Qt.LeftButton, pos=QPoint(sh.width() // 2, sh.height() // 2)
    )
    pump(QApplication.instance(), 0.05)
    return sh.current_path


def pause_via_button(win: MainWindow) -> None:
    """用右下角「⏸ 暂停图片」按钮暂停（点图片已经不是暂停了）。"""
    assert not win.slideshow.is_paused
    win.btn_slide.click()
    pump(QApplication.instance(), 0.1)
    assert win.slideshow.is_paused


# ------------------------------------------------- 1. 左键点图 = 什么都不做
def test_click_on_the_photo_does_nothing(app, window):
    """点一下图片：画面不换、不暂停、轮播照旧按间隔走（点了就该是“没反应”）。

    为什么要钉死：需求原话是“下面已经有「下一张」按钮了，点图片就当没点”。
    以前这版是“点图＝换下一张”，手一抖想仔细看的图就跳走了。
    """
    win, _images = window
    sh = win.slideshow
    first = sh.current_path
    assert first and os.path.isfile(first)

    shown = click_image(win)

    assert shown == first, "左键点图片把画面换掉了（现在点图应该什么都不做）"
    assert os.path.isfile(first), "点图不该动文件"
    assert sh.image_count == 3, "点图不该动图片清单"
    assert not sh.is_paused, "点图不是暂停"
    assert "暂停" in win.btn_slide.text(), "按钮还该是「暂停图片」"

    # 再点一下也一样：连点十下都不会把切换挤在一起
    for _ in range(3):
        click_image(win)
    assert sh.current_path == first, "连点几下之后画面还是不该换"

    # 自动轮播该照常工作（间隔在 fixture 里是 1 秒）
    assert wait_until(app, lambda: sh.current_path != first, 3.0), "点过图片之后轮播不走了"


def test_click_while_paused_keeps_the_same_photo(app, window):
    """暂停中点图：画面不动、暂停状态不变、按钮文字不变。"""
    win, _images = window
    sh = win.slideshow
    pause_via_button(win)
    held = sh.current_path

    shown = click_image(win)
    pump(app, 0.4)
    assert shown == held, "暂停中点图把画面换掉了（现在点图应该什么都不做）"
    assert sh.current_path == held
    assert sh.is_paused, "点图把暂停状态搞丢了"
    assert "继续" in win.btn_slide.text(), "暂停按钮文字不该被点图改掉"


def test_photo_does_not_show_a_hand_cursor(app, window):
    """鼠标停在图片上必须是普通箭头，不能是小手（小手＝骗用户"这里能点"）。

    为什么要钉死：小手只是"看起来能点"，用户点下去毫无反应时会怀疑程序坏了；
    光标必须如实反映"这里点了没用"（T45）。
    """
    win, _images = window
    sh = win.slideshow
    assert sh.cursor().shape() == Qt.ArrowCursor, "图片墙上还是小手光标（点了没反应的手型）"
    # 说明行同理：它只是文字，不是链接 / 按钮
    assert win.slide_caption.cursor().shape() == Qt.ArrowCursor


def test_pause_button_toggles_and_text_follows(app, window):
    """暂停 / 继续按钮与状态文案必须同步，两处不能各说各话。"""
    win, _images = window
    sh = win.slideshow

    pause_via_button(win)
    assert "继续" in win.btn_slide.text()

    win.btn_slide.click()
    pump(app, 0.1)
    assert not sh.is_paused
    assert "暂停" in win.btn_slide.text()

    # 继续之后自动轮播得真的恢复
    first = sh.current_path
    assert wait_until(app, lambda: sh.current_path != first), "继续之后轮播没有恢复"


# ------------------------------------------------- 2. Delete 键什么都不删（T81）
def test_delete_key_after_clicking_image_deletes_nothing(app, window):
    """点过图片（焦点因此落在墙上）后按 Delete：**一个文件都不许删**。

    症状回归（用户报的 bug）：看图时点一下图片，焦点就落在墙上了，此时随手按
    Delete（比如刚在别处删过东西、手指还在那个键上），眼前这张照片就被送进回收站。
    用户要的是"Delete 键不会删除任何图片、音乐和文件，因为有专门的删除按钮"。
    所以现在 Delete 在整台程序里都是空键：墙不换图、文件不动、提示条也不许亮。
    """
    win, _images = window
    sh = win.slideshow

    click_image(win)
    assert sh.hasFocus(), "点完图片焦点应该落在图片墙上（否则这键会落到搜索框里）"

    target = sh.current_path
    assert os.path.isfile(target)

    QTest.keyClick(win, Qt.Key_Delete)
    pump(app, 0.2)

    assert os.path.isfile(target), "焦点在图片墙上时按 Delete 把照片删了（用户报的 bug 复现）"
    assert sh.image_count == 3, "Delete 不该把这张从墙上摘掉"
    assert sh.current_path == target, "Delete 不该换图"
    assert win._handle_key(Qt.Key_Delete, Qt.NoModifier) is False, "Delete 必须是空键"
    assert not win.image_notice_bar.isVisible(), "什么都没做，就不该冒出删图的提示"


def test_delete_key_ignored_when_focus_is_not_on_the_wall(app, window):
    """焦点在别处（勾选框 / 按钮）时按 Delete 谁也不删，免得误触删图。"""
    win, _images = window
    sh = win.slideshow
    win.chk_compare.setFocus()
    pump(app, 0.1)
    assert not sh.hasFocus()

    target = sh.current_path
    assert win._handle_key(Qt.Key_Delete, Qt.NoModifier) is False
    pump(app, 0.2)

    assert os.path.isfile(target), "焦点不在图片墙上时 Delete 把图删了（误触保护没生效）"
    assert sh.image_count == 3
    assert sh.current_path == target, "墙上的图不该被换掉"


def test_delete_key_in_playlist_deletes_nothing(app, window):
    """焦点在播放列表上：Delete 谁也不删（曲目已改成行尾「删除」按钮）。

    这条以前叫 `..._still_deletes_the_track`：那会儿列表吃 Delete 键。
    现在按 Delete 只当普通按键 —— 既不许删曲目，也不许被主窗口抢去删图。
    """
    win, _images = window
    image_path = win.slideshow.current_path
    track = win.playlist.tracks[0]
    win.playlist_panel.select_index(0)
    win.playlist_panel._list.setFocus()
    pump(app, 0.1)

    assert win.playlist_panel.focus_is_list()
    assert win._handle_key(Qt.Key_Delete, Qt.NoModifier) is False
    QTest.keyClick(win.playlist_panel._list, Qt.Key_Delete)
    pump(app, 0.2)

    assert os.path.isfile(track.path), "列表里按 Delete 又把曲目删了"
    assert os.path.isfile(image_path), "焦点在列表上时 Delete 不许删图"


# ------------------------------------------------------- 3. 常驻删除按钮
def test_delete_button_removes_image_while_rotation_runs(app, window):
    """「删除图片」按钮任何时候都能删当前这张 —— 不需要先暂停。"""
    win, _images = window
    sh = win.slideshow
    assert not sh.is_paused, "这条用例要的是“轮播正常跑着”的状态"

    target = sh.current_path
    assert win.btn_del_image.isEnabled()

    win.btn_del_image.click()
    pump(app, 0.2)

    assert not os.path.exists(target), "点「删除图片」没有删掉当前图片"
    assert sh.image_count == 2
    assert sh.current_path != target
    assert not sh.is_paused, "按钮删图不该把轮播停掉"
    assert "已从硬盘物理删除图片" in win.image_notice_text.text()


def test_delete_button_is_disabled_without_images(app, tmp_path):
    """没有图片可删时按钮要置灰：点了没反应最容易被当成程序卡了。"""
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("volume", 0.0)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    try:
        pump(app, 0.3)
        assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
        assert win.slideshow.image_count == 0
        assert not win.btn_del_image.isEnabled()

        win.delete_current_image()          # 真被点到也不能炸
        assert "没有正在显示的图片" in win.status_label.text()
    finally:
        win.close()


def test_deleting_the_last_image_empties_the_wall(app, tmp_path):
    """把最后一张图删掉：墙上回到“还没有图片”，按钮置灰，配置里不留已删的图。"""
    images = tmp_path / "img"
    make_png(str(images / "only.png"))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    try:
        pump(app, 0.3)
        assert wait_until(app, lambda: win.slideshow.image_count == 1)
        target = win.slideshow.current_path
        assert target

        win.btn_del_image.click()
        pump(app, 0.2)

        assert not os.path.exists(target)
        assert win.slideshow.image_count == 0
        assert win.slideshow.current_path == ""
        assert not win.btn_del_image.isEnabled(), "没图了还让人点删除"
        assert "图片墙已经空了" in win.status_label.text()
        saved = Config(cfg_path)
        assert str(saved.get("last_image", "")) != target, "已删的图不该留在“上次看到”里"
    finally:
        win.close()



# ------------------------------------------------- 4. 前进 / 后退按钮（第 9 条需求）
def wait_for_change(app, sh, before: str, timeout: float = 3.0) -> str:
    """等这一轮切换走完（current_path 真的变了），返回新路径。"""
    assert wait_until(app, lambda: sh.current_path != before, timeout), "图片没有切过去"
    return sh.current_path


def test_next_and_prev_buttons_walk_the_history(app, window):
    """「下一张 ▶」能前进，「◀ 上一张」能退回；没历史时上一张置灰。

    这条钉的是“用户看漏了一张想翻回去”的场景：前进要记历史，后退要能回到原图，
    退到最早一张之后按钮重新置灰（点了没反应最容易让人以为程序卡了）。
    """
    win, _images = window
    sh = win.slideshow
    first = sh.current_path
    assert first
    assert not win.btn_img_prev.isEnabled(), "刚打开还没翻过页，「上一张」应该置灰"

    win.btn_img_next.click()
    second = wait_for_change(app, sh, first)
    assert os.path.isfile(second)
    assert win.btn_img_prev.isEnabled(), "翻过一页之后就应该能退回去了"

    win.btn_img_prev.click()
    assert wait_until(app, lambda: sh.current_path == first, 3.0), "「上一张」没有回到刚才那张"
    assert sh.can_go_back is False, "退到最早那张之后历史栈就该空了"


def test_going_back_then_forward_walks_the_same_path(app, window):
    """「◀ 上一张」退回之后，「下一张 ▶」必须回到刚才那张，不能从池子里重抽一张。

    用户报的症状：前进 A→B→C 正常，退回 C→B 也正常；可退到 B 之后再点「下一张」，
    跳出来的常常是 D / E —— 音乐那边退回去再前进回到的是 C，图片墙却像每次都掷一次骰子，
    同一个界面两套规矩。现在的规矩跟音乐一致：**退回来的路先走完，走完了才抽新的**（T53）。
    """
    win, _images = window
    sh = win.slideshow
    sh.set_paused(True)              # 别让自动轮播在两次断言之间插一脚
    pump(app, 0.05)

    first = sh.current_path
    assert first
    win.btn_img_next.click()
    second = wait_for_change(app, sh, first)
    win.btn_img_next.click()
    third = wait_for_change(app, sh, second)
    assert len({first, second, third}) == 3, "三张图应该各不相同"

    # 退回两步：C → B → A
    assert sh.prev_image()
    assert wait_until(app, lambda: sh.current_path == second, 3.0), "退一步应该回到 B"
    assert sh.prev_image()
    assert wait_until(app, lambda: sh.current_path == first, 3.0), "再退一步应该回到 A"

    # 前进两步：必须原路回到 B → C（这条测试的全部意义就在这里）
    win.btn_img_next.click()
    assert wait_until(app, lambda: sh.current_path == second, 3.0), (
        f"退回 A 之后按「下一张」应该回到 B，实际是 {sh.current_path}"
    )
    win.btn_img_next.click()
    assert wait_until(app, lambda: sh.current_path == third, 3.0), (
        f"再按一次「下一张」应该回到 C，实际是 {sh.current_path}"
    )
    assert not sh._forward, "原路走到头之后就没有可前进的了，下一次才该抽新图"


def test_manual_navigation_restarts_the_interval(app, window):
    """手动翻页要把自动轮播的计时清零：刚翻完不该马上又被定时器切走。

    （间隔在 fixture 里压到 1 秒，这里先把计时推到 0.95 秒再点“下一张”。）
    """
    win, _images = window
    sh = win.slideshow
    sh._elapsed = 0.95
    win.btn_img_next.click()
    pump(app, 0.05)
    assert sh._elapsed < 0.2, "手动翻页没有把计时器清零"


def test_navigation_while_paused_keeps_the_photo_frozen(app, window):
    """暂停中前进 / 后退：画面能翻，但自动轮播仍然停着（时间不累计）。"""
    win, _images = window
    sh = win.slideshow
    pause_via_button(win)

    before = sh.current_path
    win.btn_img_next.click()
    after = wait_for_change(app, sh, before)
    assert os.path.isfile(after)

    pump(app, 1.4)               # 超过 fixture 里的 1 秒间隔
    assert sh.is_paused, "手动翻页不该把暂停状态搞丢"
    assert sh.current_path == after, "暂停中居然自己换图了"

