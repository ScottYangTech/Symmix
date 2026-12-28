"""左下角状态栏回执随界面语言换新（T173）回归测试。

在防什么：

1. `tr()` / `trf()` 拼出来的回执记着中文模板与参数，换语言后 `render()` 能按新语言
   重拼（嵌套参数、`+` / `join_text()` 拼出来的整串也要能重拼）；
2. 换语言时还挂着的临时回执就地换成新语言，**不重排 `_status_timer`**、不改
   `_status_kind` / `_status_pinned`；
3. `seconds=0` 钉住的错误（「文件还在硬盘上」）换语言也要换字，并且绝不消失；
4. 没有模板的临时回执按「当时那句话」收起（同顶部提示条）；没有模板但钉住的错误
   保留原文（唯一允许留旧语言的情况），并且不能被 `i18n.localize()` 的旧缓存
   顶成更早的那条回执（`StatusLine` 跳过静态 text 扫描）。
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
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst
    i18n.set_language(i18n.ZH)


@pytest.fixture(autouse=True)
def _restore_language():
    yield
    i18n.set_language(i18n.ZH)


def wait_until(app, cond, timeout: float = 10.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def make_wav(path) -> None:
    t = np.arange(SR) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(str(path), np.stack([sig, sig], axis=1), SR)


@pytest.fixture()
def window(app, tmp_path):
    music = tmp_path / "music"
    music.mkdir(parents=True)
    make_wav(music / "a.wav")
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    win._refresh_status()
    yield win
    win.close()
    win.deleteLater()
    i18n.set_language(i18n.ZH)


# ---------------------------------------------------------------- 可重拼字符串
def test_trf_remembers_template_and_nested_kwargs():
    """T173：`trf()` 的结果记着模板与参数，换语言后能重拼，嵌套的 `tr()` 参数也一起翻。"""
    i18n.set_language(i18n.ZH)
    msg = i18n.trf(
        "删除失败：{name}（{reason}）· 文件还在硬盘上",
        name="a.wav",
        reason=i18n.tr("磁盘写入失败"),
    )
    assert msg == "删除失败：a.wav（磁盘写入失败）· 文件还在硬盘上"
    assert isinstance(msg, i18n.Rebuildable)
    i18n.set_language(i18n.EN)
    assert msg.render() == (
        "Delete failed: a.wav (the disk write failed) · the file is still on disk"
    )
    i18n.set_language(i18n.ZH)
    assert msg.render() == "删除失败：a.wav（磁盘写入失败）· 文件还在硬盘上"


def test_joined_and_added_text_stays_rebuildable():
    """T173：`join_text()` 与 `+` 拼出来的整串只要含可重拼片段，也能按新语言重拼。"""
    i18n.set_language(i18n.ZH)
    joined = i18n.join_text("；", [i18n.tr("识别组件"), i18n.tr("播放列表")])
    added = i18n.tr("识别组件") + " / " + i18n.tr("播放列表")
    prefixed = "前缀：" + i18n.tr("识别组件")
    assert joined == "识别组件；播放列表"
    assert added == "识别组件 / 播放列表"
    assert prefixed == "前缀：识别组件"
    i18n.set_language(i18n.EN)
    # 分隔符是调用方给的常量（不翻译）；这里只验证片段本身换成了新语言
    assert joined.render() == "recognition runtime；Playlist"
    assert added.render() == "recognition runtime / Playlist"
    assert prefixed.render() == "前缀：recognition runtime"
    # 纯普通字符串拼起来不会凭空变成可重拼对象
    plain = i18n.join_text(" · ", ["a", "b"])
    assert not isinstance(plain, i18n.Rebuildable)


# ---------------------------------------------------------------- 主窗口回执
def test_visible_receipt_retranslates_without_restarting_the_timer(window):
    """T173：临时回执换语言就地换成新语言，定时器与状态类型都不动。"""
    window.set_status(
        i18n.trf("已在资源管理器里打开：{folder}", folder="D:\\Music"), seconds=30
    )
    zh = window.status_label.text()
    assert "已在资源管理器里打开" in zh
    timer = window._status_timer
    assert timer.isActive() and timer.interval() == 30000
    try:
        window.set_language(i18n.EN, save=False)
        assert window.status_label.text() == "Opened in Explorer: D:\\Music"
        assert timer.isActive() and timer.interval() == 30000, "重拼不能重排停留定时器"
        assert window.status_label.isHidden() is False
        assert window._status_kind == "message"
        assert window._status_pinned is False
        window.set_language(i18n.ZH, save=False)
        assert window.status_label.text() == zh
    finally:
        window.set_language(i18n.ZH, save=False)


def test_pinned_error_retranslates_and_never_disappears(window):
    """T173：`seconds=0` 钉住的错误换语言要换字，而且必须继续钉着、不能消失。"""
    window.set_status(
        i18n.trf(
            "删除失败：{name}（{reason}）· 文件还在硬盘上",
            name="b.wav",
            reason=i18n.tr("磁盘写入失败"),
        ),
        seconds=0,
    )
    zh = window.status_label.text()
    assert window._status_pinned is True and not window.status_label.isHidden()
    try:
        window.set_language(i18n.EN, save=False)
        en = window.status_label.text()
        assert en == "Delete failed: b.wav (the disk write failed) · the file is still on disk"
        assert window._status_pinned is True, "钉住的属性不能被换语言改掉"
        assert window.status_label.isHidden() is False, "文件安全类错误绝不能消失"
        assert not window._status_timer.isActive()
        window.set_language(i18n.ZH, save=False)
        assert window.status_label.text() == zh
    finally:
        window.set_language(i18n.ZH, save=False)


def test_joined_receipt_retranslates_as_a_whole(window):
    """T173：扫描摘要 / 批量回执那种拼起来的整串也要整句换语言。"""
    text = i18n.join_text(" · ", [i18n.tr("识别组件"), i18n.tr("播放列表")])
    window.set_status(text, seconds=60)
    try:
        window.set_language(i18n.EN, save=False)
        assert window.status_label.text() == "recognition runtime · Playlist"
        window.set_language(i18n.ZH, save=False)
        assert window.status_label.text() == "识别组件 · 播放列表"
    finally:
        window.set_language(i18n.ZH, save=False)


def test_temporary_text_without_template_is_collapsed_on_language_switch(window):
    """T173：拼不回来的临时回执按「当时那句话」收起（同顶部提示条），不留旧语言句子。"""
    window.set_status("一条没有模板的临时回执", seconds=30)
    assert window.status_label.isHidden() is False
    try:
        window.set_language(i18n.EN, save=False)
        assert window.status_label.text() == ""
        assert window.status_label.isHidden() is True
    finally:
        window.set_language(i18n.ZH, save=False)


def test_pinned_text_without_template_is_kept_and_not_resurrected_by_localize(window):
    """T173：没有模板的钉住错误保留原文，但不能被 `localize()` 的旧缓存顶成更早那条。

    以前 `localize()` 把状态栏当成静态 QLabel：第一次换语言时把当时那条回执缓存成
    `_zh_text`，之后换成第二条回执再切回中文，`_swap()` 会把缓存里的第一条写回来。
    """
    window.set_status("第一条钉住消息", seconds=0)
    try:
        window.set_language(i18n.EN, save=False)
        assert window.status_label.text() == "第一条钉住消息", "钉住错误不能消失"
        window.set_status("第二条钉住消息", seconds=0)
        window.set_language(i18n.ZH, save=False)
        assert window.status_label.text() == "第二条钉住消息"
        assert window._status_pinned is True
        assert window.status_label.isHidden() is False
    finally:
        window.set_language(i18n.ZH, save=False)
