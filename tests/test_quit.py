"""退出路径测试：Ctrl+C（SIGINT）要能优雅退出，而不是被 Qt 吞掉刷屏。"""
from __future__ import annotations

import os
import signal
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from PySide6.QtWidgets import QApplication

import main as entry
from symmix.config import Config
from symmix.ui.main_window import MainWindow


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def test_sigint_closes_window_and_saves_state(app, tmp_path, monkeypatch):
    """模拟 Ctrl+C：信号处理器应关闭窗口（触发 closeEvent 落盘），并且不留 KeyboardInterrupt。"""
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    window = MainWindow(cfg)
    window.show()
    app.processEvents()

    previous = signal.getsignal(signal.SIGINT)
    entry._install_quit_handlers(app, window)
    handler = signal.getsignal(signal.SIGINT)
    try:
        assert handler is not previous, "SIGINT 处理器没有装上"
        handler(signal.SIGINT, None)          # 等价于按了一次 Ctrl+C
        app.processEvents()
        assert window._closed is True, "Ctrl+C 之后 closeEvent 没有执行"
        assert not window.isVisible()
        assert os.path.exists(cfg_path), "退出时没有保存配置"
    finally:
        signal.signal(signal.SIGINT, previous)
        window.deleteLater()
        app.processEvents()


def test_close_is_idempotent(app, tmp_path):
    """closeEvent 重复触发（信号退出 + main() 兜底）不能报错、也不能把状态写坏。"""
    cfg = Config(str(tmp_path / "config.json"))
    window = MainWindow(cfg)
    window.show()
    app.processEvents()
    window.close()
    window.close()
    window.request_quit()
    app.processEvents()
    assert window._closed is True


def test_request_quit_saves_progress(app, tmp_path):
    """request_quit（Ctrl+Q / 信号）路径同样会把当前配置写盘。"""
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    window = MainWindow(cfg)
    window.show()
    app.processEvents()
    window.request_quit()
    app.processEvents()
    reloaded = Config(cfg_path)
    assert reloaded.get("window", {}).get("width", 0) > 0


def test_offscreen_warning(app, monkeypatch, capsys):
    """误设 offscreen 时给出中文提示；显式 headless 时不吵。"""
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.delenv("SYMMIX_HEADLESS", raising=False)
    entry._warn_offscreen()
    assert "窗口不会显示" in capsys.readouterr().err

    monkeypatch.setenv("SYMMIX_HEADLESS", "1")
    entry._warn_offscreen()
    assert capsys.readouterr().err == ""
