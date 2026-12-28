"""配置写不进去时**必须说出来**（B5 / T73）。

症状（用户视角）：把 Symmix 解到 `C:\\Program Files` 或者一个只读的网络盘上，
改完设置、换个主题、加个目录，当时都生效，下次打开全回原样 —— 一个字都不提示。
原来的代码里这几条落盘路径全是 `except OSError: pass`：异常被吃掉，用户只能猜
"是不是程序有毛病"。

现在 `Config.save()` 返回 bool 并记下 `last_error`，`MainWindow._flush_config()`
在失败时把「设置没能保存到 <路径>（<原因>）」钉在左半红条 + 状态栏上，
**说一次就够**（每 3 秒一次的自动落盘不能把红条刷成滚屏），
真正写成功之后自动撤掉。

（挂 tooltip / 弹模态框都不行：这条要一直看得见，又不能挡住播放流程。）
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


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def wait_until(app, cond, timeout: float = 10.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


# ---------------------------------------------------------------- Config.save()
def test_save_reports_success(tmp_path):
    """正常写盘返回 True，`last_error` 清空（上一次的失败原因不能一直挂着）。"""
    path = str(tmp_path / "config.json")
    cfg = Config(path)
    cfg.last_error = "上一次的旧错误"
    assert cfg.save() is True
    assert cfg.last_error is None
    assert os.path.isfile(path)


def test_save_reports_failure_instead_of_raising(tmp_path):
    """写不进去时返回 False 并记下原因 —— 不许把异常扔给槽函数（那里只有崩溃日志）。"""
    blocked = tmp_path / "blocked"
    blocked.mkdir()                                   # 目标路径是个目录：os.replace 必失败
    cfg = Config(str(tmp_path / "config.json"))
    cfg.path = str(blocked)
    assert cfg.save() is False
    assert cfg.last_error, "失败原因要留给提示文案用"


def test_failed_save_leaves_no_temp_file(tmp_path):
    """失败时把临时文件删掉：`.cfg-*.tmp` 会跟着用户目录跑几年，还会被 git 看见。"""
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    cfg = Config(str(tmp_path / "config.json"))
    cfg.path = str(blocked)
    assert cfg.save() is False
    assert list(tmp_path.glob(".cfg-*.tmp")) == []


# ---------------------------------------------------------------- 主窗口回执
@pytest.fixture()
def window(app, tmp_path):
    music = tmp_path / "music"
    music.mkdir()
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    assert cfg.save() is True
    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    yield win
    win.close()


def fail_save(win: MainWindow, reason: str = "拒绝访问") -> None:
    """把落盘改成"永远失败"，并让 `last_error` 像是 Windows 说的那句。"""

    def fake() -> bool:
        win.cfg.last_error = reason
        return False

    win.cfg.save = fake          # type: ignore[assignment]


def test_window_reports_unsaved_config(window):
    """红条 + 状态栏都说清"设置没保存、改动不会被记住"，并且钉住不自动消失。"""
    win = window
    fail_save(win)
    assert win._flush_config() is False

    assert win.notice.isVisible(), "配置写不进去必须在左半红条上说一句"
    assert "设置没能保存" in win.notice.text
    assert win.cfg.path in win.notice.text, "路径要写出来，用户才知道该挪到哪儿去"
    assert "拒绝访问" in win.notice.text, "把系统给的原因也带上，别只写「失败」两个字"
    assert win.status_label.text() == win.notice.text
    assert not win._status_timer.isActive(), "这是出错类回执，必须钉住（seconds=0）"


def test_window_warns_only_once(window):
    """每 3 秒一次的自动落盘不能把同一句话刷成滚屏：只提醒第一次。"""
    win = window
    fail_save(win)
    win._flush_config()
    first = win.notice.text
    win.notice.hide_now()                 # 假装用户把红条关掉了（或被别的提示顶掉）
    assert win._flush_config() is False
    assert win.notice.isHidden(), "第二次失败不该再弹一遍"
    win.show_notice(first, side="music", seconds=3)
    assert win._flush_config() is False
    assert win.notice.text == first


def test_warning_clears_after_a_successful_save(window):
    """写成功之后红条要撤掉 —— 一直挂着"保存不了"会让人以为改了也没用。"""
    win = window
    fail_save(win)
    win._flush_config()
    assert win.notice.isVisible()

    def ok() -> bool:
        win.cfg.last_error = None
        return True

    win.cfg.save = ok                    # type: ignore[assignment]
    assert win._flush_config() is True
    assert win.notice.isHidden(), "已经能存了，就别再吓用户"
    assert win.status_label.text() == ""


def test_soon_timer_goes_through_the_warning_path(window, app):
    """`_save_config_soon()`（900 ms 合并落盘）也得走这条会说话的路径。

    用户真正的操作都是 `cfg.set(...)` + `_save_config_soon()`，如果定时器还直接
    连 `cfg.save`，那条"设置没保存"的提醒永远不会出现。
    """
    win = window
    fail_save(win)
    win._save_config_soon()
    pump(app, 1.3)
    assert win._save_warned is True
    assert "设置没能保存" in win.notice.text
