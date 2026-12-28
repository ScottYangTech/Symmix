"""换暗 / 亮主题不许重新解码照片 —— 用户反馈"每点一次「亮」音乐就明显卡一下"（T70）。

症状：点标题栏的「亮」按钮，音频卡顿一下（有时是"嗒"的一声）。
根因：`SlideshowWidget.refresh_theme()` 原本把**合成缓存和解码缓存放在同一个
`_cache` 里一起 `clear()`**，然后立刻重新 `_pixmap()` 眼前这张 + 下一张 ——
等于每切一次主题就把照片重新解一遍 JPEG（一张 1200 万像素手机照约 40 ms，
两张 ~100 ms）。这段时间主线程一直攥着 GIL，PortAudio 回调（`engine._callback`
是 Python 函数）抢不到时间片，缓冲区欠载 → 用户听到卡顿。

修法（`slideshow._src` + `_scaled()`）：解码结果只跟路径 / 尺寸 / fit / 旋转有关、
与主题无关，单独缓存；`refresh_theme()` 只清"铺了留白底色"的合成缓存，
重铺两块画布（实测几毫秒），一张照片都不用重解。

这里钉两件事：① 换主题时解码次数必须是 0；② 换完主题留白底色还是新的
（否则亮色主题下照片四周会留一圈深色边框，那是 T37 的回归）。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.slideshow import SlideshowWidget  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


@pytest.fixture(autouse=True)
def restore_dark_theme():
    """主题是**进程级**的（`theme.set_mode()` 就地改模块常量），用完必须还原（T37）。"""
    yield
    theme.set_mode(theme.MODE_DARK)


def make_jpeg(path: str, w: int = 1600, h: int = 1200) -> str:
    """造一张"够大"的 JPEG：解码一次要几十毫秒，重解一遍在计时上看得见。"""
    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(QColor("#3366cc"))
    p = QPainter(img)
    p.fillRect(0, 0, w // 2, h, QColor("#cc6633"))
    p.end()
    img.save(path, "JPEG", 85)
    return path


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def settle(app, widget: SlideshowWidget, timeout: float = 3.0) -> None:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if widget._transition is None:
            return
        time.sleep(0.01)


def build(app, tmp_path, count: int = 4) -> SlideshowWidget:
    paths = [make_jpeg(str(tmp_path / f"p{i}.jpg")) for i in range(count)]
    widget = SlideshowWidget()
    widget.resize(600, 400)
    widget.show()
    widget.set_images(paths, randomize=False, start_path=paths[0])
    pump(app, 0.4)          # 等预解码（120 ms 后）把下一张也算好
    settle(app, widget)
    return widget


def count_decodes(monkeypatch) -> list[str]:
    """把 `_load_scaled()`（真正解码 + 缩放那一步）包一层计数器。"""
    calls: list[str] = []
    original = SlideshowWidget._load_scaled

    def wrapper(self, path, rotation=0):  # noqa: ANN001, ANN202
        calls.append(path)
        return original(self, path, rotation)

    monkeypatch.setattr(SlideshowWidget, "_load_scaled", wrapper)
    return calls


def test_theme_switch_does_not_decode_photos_again(app, tmp_path, monkeypatch):
    """换主题只重铺画布：一次 JPEG 解码都不许再发生。"""
    widget = build(app, tmp_path)
    try:
        assert widget._cur is not None and widget._src, "前提：眼前这张已经解码并缓存"
        calls = count_decodes(monkeypatch)

        widget.refresh_theme()

        assert calls == [], (
            "换主题又把照片重新解了一遍 —— 主线程会卡上百毫秒，音频回调抢不到 GIL，"
            f"用户听到的就是“一点就卡一下”（T70）：{calls}"
        )
        assert widget._cur is not None, "换主题后墙上不能空着"
        assert widget._cache, "合成缓存要按新主题重建，否则画面是空的"
    finally:
        widget.close()


def test_theme_switch_repaints_the_background(app, tmp_path):
    """留白底色必须跟着主题走：亮色下不能留着一圈深色边框（T37 的老症状）。"""
    widget = build(app, tmp_path)
    try:
        theme.set_mode(theme.MODE_DARK)
        widget.refresh_theme()
        dark_bg = widget._cur.toImage().pixelColor(2, 2).name()

        theme.set_mode(theme.MODE_LIGHT)
        widget.refresh_theme()
        light_bg = widget._cur.toImage().pixelColor(2, 2).name()

        assert dark_bg.lower() == QColor(theme.PALETTES[theme.MODE_DARK]["image_bg"]).name().lower()
        assert light_bg.lower() == QColor(theme.PALETTES[theme.MODE_LIGHT]["image_bg"]).name().lower()
        assert dark_bg != light_bg, "换主题后留白底色没变，照片四周会留一圈旧底色"
    finally:
        widget.close()


def test_theme_switch_is_cheap_enough_for_audio(app, tmp_path):
    """整次换主题（含重铺画布）要远低于音频缓冲能忍的量级。

    门槛故意给得宽（0.2 s）：这不是性能基准，而是"别把解码搬回主线程"的网 ——
    真的重解两张 1600×1200 的 JPEG 就会明显超过它。
    """
    widget = build(app, tmp_path)
    try:
        started = time.perf_counter()
        theme.set_mode(theme.MODE_LIGHT)
        widget.refresh_theme()
        elapsed = time.perf_counter() - started
        assert elapsed < 0.2, f"换主题花了 {elapsed * 1000:.0f} ms，音频会卡（T70）"
    finally:
        widget.close()


def test_toggle_theme_button_does_not_decode_photos(app, tmp_path, monkeypatch):
    """端到端：点标题栏那颗按钮，图片墙一张照片都不重解。"""
    photos = tmp_path / "photos"
    photos.mkdir()
    for i in range(3):
        make_jpeg(str(photos / f"p{i}.jpg"))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("volume", 0.0)
    cfg.set("ui_theme", "dark")
    cfg.set_paths("image", [str(photos)])
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    pump(app, 1.5)          # 等扫描 + 第一张显示好
    try:
        assert win.slideshow._cur is not None, "前提：图片墙上已经有一张"
        calls = count_decodes(monkeypatch)

        win.btn_theme.click()
        pump(app, 0.3)
        win.btn_theme.click()
        pump(app, 0.3)

        assert calls == [], f"点「暗 / 亮」把照片重新解码了：{calls}"
        assert theme.mode() == theme.MODE_DARK, "两次点击应当回到暗色"
    finally:
        theme.set_mode(theme.MODE_DARK)
        win.cfg.set("ui_theme", "dark")
        win.close()


def _restyle_ms(setter, qss: str) -> float:
    """量一次 `setStyleSheet()` 的耗时（毫秒）—— 也就是音频被饿住的时长。"""
    started = time.perf_counter()
    setter(qss)
    return (time.perf_counter() - started) * 1000.0


def test_theme_switch_does_not_restyle_the_whole_app(app, tmp_path):
    """换主题只套**本窗口**的样式表，绝不整应用重套（T72）。

    症状：点「暗 / 亮」，音乐有七成几率"吱嘎"卡两下。
    根因：`QApplication.setStyleSheet()` 在 1600×930 的主窗口上要 16~18 ms，
    而且这整段时间主线程**不放开 GIL**（中间不回到解释器），音频回调
    （`engine._callback` 是 Python 函数）一个时间片都抢不到 → 缓冲区欠载。
    修法：改成 `self.setStyleSheet()`，只有 ~4 ms；像素一模一样（对话框都挂在
    主窗口下面，跟着继承样式表）。
    """
    photos = tmp_path / "photos"
    photos.mkdir()
    for i in range(2):
        make_jpeg(str(photos / f"p{i}.jpg"))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("volume", 0.0)
    cfg.set("ui_theme", "dark")
    cfg.set_paths("image", [str(photos)])
    cfg.save()

    app_sheet_before = QApplication.instance().styleSheet()
    win = MainWindow(Config(cfg_path))
    win.resize(1600, 930)
    win.show()
    pump(app, 1.0)
    try:
        win.btn_theme.click()
        pump(app, 0.2)

        assert theme.mode() == theme.MODE_LIGHT
        assert theme.PALETTES[theme.MODE_LIGHT]["bg"] in win.styleSheet(), (
            "窗口样式表没换成亮色 —— 播放键 / 音量条 / 勾选框都是它画的"
        )
        assert QApplication.instance().styleSheet() == app_sheet_before, (
            "换主题又去整应用重套 QSS 了：那一步会攥着 GIL 十几毫秒，"
            "音频回调被饿住，用户听到的就是“点一下音乐就卡两下”（T72）"
        )
    finally:
        theme.set_mode(theme.MODE_DARK)
        win.cfg.set("ui_theme", "dark")
        win.close()


def test_window_scoped_restyle_is_much_cheaper_than_app_scoped(app, tmp_path):
    """量化：同一份样式表，套在窗口上必须明显比套在整个应用上便宜（T72）。

    为什么盯着"套样式表花了多久"：`setStyleSheet()` 是**不可打断的 C 调用**，
    它跑多久，音频回调（Python）就饿多久 —— 这直接等于用户听到的卡顿时长。
    实测（Win11 / 1600×930 / 约 66 个控件）：窗口 4 ms、整个应用 17 ms。

    门槛取 0.7 倍：机器快慢会等比变化，但两者的比例是结构性的（整应用重套要
    把所有窗口、所有隐藏控件都重新 polish 一遍）。改回 `app.setStyleSheet`
    这条就会红。
    """
    photos = tmp_path / "photos"
    photos.mkdir()
    for i in range(2):
        make_jpeg(str(photos / f"p{i}.jpg"))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("volume", 0.0)
    cfg.set("ui_theme", "dark")
    cfg.set_paths("image", [str(photos)])
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1600, 930)
    win.show()
    pump(app, 1.0)

    qss = theme.stylesheet(theme.DEFAULT_UI_ACCENT, theme.MODE_LIGHT)
    try:
        best_window = min(_restyle_ms(win.setStyleSheet, qss) for _ in range(3))
        best_app = min(_restyle_ms(QApplication.instance().setStyleSheet, qss) for _ in range(3))
        assert best_window < 0.7 * best_app, (
            f"窗口作用域 {best_window:.1f} ms vs 整应用 {best_app:.1f} ms："
            "整应用重套那 16 ms 里主线程不放 GIL，音频会卡（T72）"
        )
    finally:
        QApplication.instance().setStyleSheet("")
        theme.set_mode(theme.MODE_DARK)
        win.cfg.set("ui_theme", "dark")
        win.close()


def test_src_cache_is_dropped_when_size_changes(app, tmp_path):
    """窗口尺寸变了，解码缓存要跟着作废（它是按旧尺寸解的）。"""
    widget = build(app, tmp_path)
    try:
        assert widget._src
        widget.resize(700, 500)
        pump(app, 0.2)
        sizes = {key[1:3] for key in widget._src}
        assert sizes <= {(700, 500)}, f"改完尺寸还留着旧尺寸的解码结果：{sizes}"
    finally:
        widget.close()


def test_src_cache_is_dropped_with_the_image_set(app, tmp_path):
    """换一整套图（重新扫目录 / 换了图片目录）时解码缓存也要清。"""
    widget = build(app, tmp_path)
    try:
        assert widget._src
        widget.set_images([], randomize=False)
        assert widget._src == {}, "换了一整套图还留着上一套的解码结果"
    finally:
        widget.close()
