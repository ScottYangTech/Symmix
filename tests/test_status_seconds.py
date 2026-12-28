"""左下角状态栏回执的停留时间：可配置 + 到点自动收起（T48 续）。

用户提的两件事：
1. 扫描结果（「音乐 3624 首 · 图片 64345 张 · 已跳过 440 个不支持的音频…」）这类
   信息**必须留着**——它是有用的，只是不能永远赖在屏幕上；
2. 那这行到底留多久要能自己定：设置里给一个「状态栏提示停留时间」，到点整行收起，
   把高度还给界面（收起后左列底部那行操作说明自动贴到窗口底部，和图片墙按钮排平）。

规矩：范围 **5~60 秒**（上界只到 60：能停两分钟就等于常驻）；**失败 / 出错类不受这个值限制**（`seconds=0` 钉住），
"文件还在硬盘上"这种话自己消失才是最糟的。**不再提供 0 = 常驻** —— 用户设成常驻
就再也收不回去，而这行本来就是"说完就走"的回执（T68）。
"""
from __future__ import annotations

import json
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import (  # noqa: E402
    DEFAULTS,
    STATUS_SECONDS,
    STATUS_SECONDS_MAX,
    STATUS_SECONDS_MIN,
    Config,
)
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.settings_dialog import SettingsDialog  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 10.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def make_wav(path: str, seconds: float = 1.0) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * seconds)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)


def open_window(app, tmp_path, *, status_seconds=None) -> MainWindow:
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("volume", 0.0)
    if status_seconds is not None:
        cfg.set("status_seconds", status_seconds)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    win._refresh_status()       # 清掉启动时那条「音乐 1 首」，从干净的状态开始
    return win


# --------------------------------------------------------------- 配置项
def test_config_has_a_default_status_seconds(tmp_path):
    """新配置项必须有默认值（不变量 7）：10 秒，且第一次运行就落盘。

    默认值是用户定的（T110）：回执现在最多折成两行，8 秒读不完。
    """
    cfg_path = tmp_path / "config.json"
    cfg = Config(str(cfg_path))
    assert cfg.get("status_seconds") == STATUS_SECONDS == 10.0
    raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert raw["status_seconds"] == 10.0, "首次运行就该带这一项，方便用户直接改"


def test_old_default_eight_seconds_migrates_to_ten(tmp_path):
    """v7 配置里还停在老默认 8 秒的跟着新默认变成 10；自己调过的（6 / 30）一个字都不动。

    和前面几次改默认值的规矩一致（T68 / T85 / T110）：程序分不出"从没改过"和
    "特意选了 8"，按产品默认走，用户随时能在设置窗口改回去。
    """
    path = tmp_path / "old.json"
    path.write_text('{"version": 7, "status_seconds": 8.0}', encoding="utf-8")
    cfg = Config(str(path))
    assert cfg.get("status_seconds") == 10.0
    assert cfg.get("version") == DEFAULTS["version"]

    for keep in (6.0, 30.0):
        other = tmp_path / f"keep-{int(keep)}.json"
        other.write_text(
            json.dumps({"version": 7, "status_seconds": keep}), encoding="utf-8"
        )
        assert Config(str(other)).get("status_seconds") == keep


def test_hand_edited_values_are_clamped(app, tmp_path):
    """手改 config.json 写个 99999 / 负数 / 0：一律夹回 6~60，别让提示收不回去。

    0 尤其要抓：以前它表示"常驻"，现在**不再允许**（T68）——
    用户手改也得回到合理区间。
    """
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("status_seconds", 99999.0)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    try:
        assert win._status_seconds() == STATUS_SECONDS_MAX
    finally:
        win.close()

    for bad, expected in ((-5.0, STATUS_SECONDS_MIN), (0.0, STATUS_SECONDS_MIN)):
        cfg.set("status_seconds", bad)
        cfg.save()
        win = MainWindow(Config(cfg_path))
        try:
            assert win._status_seconds() == expected
        finally:
            win.close()


# --------------------------------------------------------------- 到点收起
def test_receipt_clears_after_the_configured_seconds(app, tmp_path):
    """扫描结果 / 删除回执这类信息按配置到点收起（连那一行高度一起还回去）。

    配置下限现在是 5 秒（T68），所以这里分两半验：定时器按配置的秒数排，
    到点收起那一半用一个显式的短 `seconds` 走同一条路。
    """
    win = open_window(app, tmp_path, status_seconds=30.0)
    try:
        win.set_status("音乐 3624 首 · 图片 64345 张")
        assert not win.status_label.isHidden()
        assert win._status_timer.isActive()
        assert win._status_timer.interval() == 30_000, "定时器得按配置的秒数排"

        win.set_status("音乐 3624 首 · 图片 64345 张", seconds=0.3)
        assert wait_until(app, lambda: win.status_label.text() == "", timeout=3.0), \
            "回执到点该自动收起"
        assert win.status_label.isHidden(), "收起时整行隐藏，不留一行空白（T48）"
    finally:
        win.close()


def test_zero_seconds_is_no_longer_allowed(app, tmp_path):
    """0 = 常驻被取消（T68）：配置写 0 会夹到下限 6 秒，回执照样会自己收起。

    用户提的：设成 0 之后这行就永远赖在屏幕上，"灵活"变成了收不回去。
    """
    win = open_window(app, tmp_path, status_seconds=0.0)
    try:
        assert win._status_seconds() == STATUS_SECONDS_MIN == 6.0
        win.set_status("音乐 1 首")
        assert win._status_timer.isActive()
        assert win._status_timer.interval() == 6_000, "0 秒要按 6 秒算"
    finally:
        win.close()


def test_error_messages_never_expire(app, tmp_path):
    """失败 / 出错类信息不受停留时间影响：用户还没看到就消失是最糟的。"""
    win = open_window(app, tmp_path, status_seconds=30.0)
    try:
        win.set_status("删除失败：a.wav（权限不足）· 文件还在硬盘上", seconds=0)
        pump(app, 0.8)
        assert "文件还在硬盘上" in win.status_label.text()
        assert not win.status_label.isHidden()
    finally:
        win.close()


# --------------------------------------------------------------- 设置界面
def test_settings_dialog_reads_and_saves_the_duration(app, tmp_path):
    """设置窗口：数字框显示当前值（6~60，单位「秒」），保存后写回配置。

    下限是 6 秒不是 0：0 = 常驻被取消（T68），标签里也把范围写出来。
    """
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("status_seconds", 30.0)
    cfg.save()
    dialog = SettingsDialog(Config(cfg_path))
    try:
        assert dialog.status_spin.value() == 30
        assert dialog.status_spin.minimum() == int(STATUS_SECONDS_MIN) == 6, \
            "0 = 常驻不再允许"
        assert dialog.status_spin.maximum() == int(STATUS_SECONDS_MAX)
        assert dialog.status_spin.suffix() == " 秒"
        dialog.status_spin.setValue(0)      # 手改 / 老配置里的 0 一律夹到下限
        assert dialog.status_spin.value() == 6
        dialog._save()
        assert dialog.cfg.get("status_seconds") == 6.0
    finally:
        dialog.deleteLater()
        app.processEvents()
