"""未处理异常必须留下证据（`symmix_error.log`）。

防的是什么：原来的崩溃日志只包住 `main()` 那一层 `try/except`，而真正会出事的
地方全在回调里 —— 按钮的槽、`QTimer.timeout`、`QThread.run`。PySide6 对它们的
处理是"打印到 stderr 然后继续"，可 `Symmix.bat` 隐藏控制台启动、打包后的 exe 连控制台
都没有（`sys.stderr` 被顶上 devnull），于是用户看到的是"点了按钮没反应 / 程序
闪退"，而日志里一个字都没有 —— 反馈只能靠猜。

这里钉住五件事：
1. 主线程未处理异常 → 追加一段带时间戳的堆栈；
2. **Qt 槽**里抛的异常也走 `sys.excepthook`（实测 PySide6 6.7 会），必须落盘；
3. `QThread.run` 与普通 `threading.Thread` 里的异常（走两条不同的钩子）都要落盘；
4. 日志**追加**而不是覆盖：一次会话踩两次坑，两次都在；
5. 超过上限只留最近一半 —— 别让这文件跟用户目录跑几年后占满磁盘。
"""
from __future__ import annotations

import os
import sys
import threading

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_HEADLESS", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import QThread, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import main as entry  # noqa: E402
from symmix import config  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


@pytest.fixture()
def log(tmp_path, monkeypatch):
    """把日志目录改到 tmp_path，装好钩子，用完把全局钩子还原。"""
    monkeypatch.setattr(config, "APP_DIR", str(tmp_path))
    monkeypatch.delattr(sys, "_symmix_excepthooks", raising=False)
    old_sys, old_thread = sys.excepthook, threading.excepthook
    entry._install_excepthooks()
    try:
        yield tmp_path / "symmix_error.log"
    finally:
        sys.excepthook, threading.excepthook = old_sys, old_thread
        monkeypatch.undo()


def test_main_thread_exception_is_appended(log):
    """主线程里的未处理异常要写进日志，且带时间戳（方便对"哪一次、什么时候"）。"""
    try:
        raise RuntimeError("boom-main")
    except RuntimeError:
        sys.excepthook(*sys.exc_info())

    text = log.read_text(encoding="utf-8")
    assert "boom-main" in text and "RuntimeError" in text
    assert "20" in text.split("\n")[1], "第二行应该是 yyyy-mm-dd hh:mm:ss 时间戳"


def test_qt_slot_exception_is_logged(app, log):
    """**槽里**抛的异常也要落盘 —— 这是用户最常踩到、原来最查不到的一条路。"""

    def boom() -> None:
        raise ValueError("boom-slot")

    QTimer.singleShot(0, boom)
    app.processEvents()

    assert "boom-slot" in log.read_text(encoding="utf-8")


def test_thread_exception_is_logged(app, log):
    """后台解码线程（`threading.Thread`）与 `QThread.run` 走的钩子不同，两条都得管。"""
    def plain() -> None:
        raise RuntimeError("boom-plain-thread")

    t = threading.Thread(target=plain, name="symmix-test-thread")
    t.start()
    t.join()

    class Worker(QThread):
        def run(self) -> None:            # noqa: D102
            raise ValueError("boom-qthread")

    w = Worker()
    w.start()
    w.wait(3000)

    text = log.read_text(encoding="utf-8")
    assert "boom-plain-thread" in text
    assert "boom-qthread" in text
    assert "symmix-test-thread" in text, "线程名要写进去，否则看不出是哪条线程出事"


def test_log_appends_and_trims_instead_of_growing_forever(log):
    """追加 + 封顶：前面的记录不丢（同一会话踩两次都留着），但文件不会无限长大。"""
    sys.excepthook(RuntimeError, RuntimeError("first"), None)
    sys.excepthook(RuntimeError, RuntimeError("second"), None)
    assert "first" in log.read_text(encoding="utf-8")
    assert "second" in log.read_text(encoding="utf-8")

    big = "x" * 20000
    for i in range(40):
        entry._append_crash_log("压测 %d" % i, big)
    size = log.stat().st_size
    assert size <= entry._CRASH_LOG_MAX, "超过上限必须先截断，别让日志占满磁盘"
    assert "压测 39" in log.read_text(encoding="utf-8"), "截断要留最近的记录，不能把新的也丢掉"


def test_installing_twice_does_not_stack_hooks(log):
    """装两次不要套成洋葱（否则一次异常会写两遍、还被上一个钩子再打一遍）。"""
    entry._install_excepthooks()
    sys.excepthook(RuntimeError, RuntimeError("once"), None)
    assert log.read_text(encoding="utf-8").count("once") == 1
