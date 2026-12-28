"""高 DPI 下的布局探针：把整棵控件树的**逻辑几何**导出成 JSON。

用法：`python tests/dpi_probe.py <输出 json> [缩放倍数]`

为什么要单独一个脚本：`QT_SCALE_FACTOR` 只能在 `QApplication` 创建**之前**定下来，
一个进程里改不了，所以只能开子进程各跑一次，再由
`tests/test_dpi_layout.py` 比对两份几何是否一致。

判据（见那个测试文件）：逻辑坐标下 Qt 是"缩放无关"的 —— 150% / 175% 缩放时
控件的位置和尺寸（逻辑像素）应该和 100% 一模一样；一旦某处用了物理像素的硬编码
或者拿 `devicePixelRatio()` 手算，缩放一变就会错位 / 文字被裁。
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_HEADLESS", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402


def walk(root: QWidget) -> list[list]:
    """按固定的先序遍历导出 (路径, 类名, x, y, w, h)。

    路径用"第几个子控件"拼（`0/2/1` 这种），不用 objectName —— 大多数控件没有名字，
    而顺序在同一份代码里是稳定的，正好用来逐项比对。

    只导出**可见**控件：隐藏的控件（没开对比模式时的对比面板、没消息时的提示条）
    根本没参与布局，比它们的几何等于比"上次留下的残值"，毫无意义。
    窗口自身只记尺寸、不记位置 —— `resize()` 之后的位置由平台决定（离屏下是 2,2 / 1,1），
    和界面是否正确无关。
    """
    out: list[list] = []

    def visit(widget: QWidget, path: str, is_root: bool = False) -> None:
        if not widget.isVisible():
            return
        geo = widget.geometry()
        x, y = (0, 0) if is_root else (geo.x(), geo.y())
        out.append([path, type(widget).__name__, x, y, geo.width(), geo.height()])
        kids = [c for c in widget.children() if isinstance(c, QWidget)]
        for i, child in enumerate(kids):
            visit(child, f"{path}/{i}")

    visit(root, "0", is_root=True)
    return out


def main() -> int:
    out_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), "dpi.json")
    scale = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 1200
    height = int(sys.argv[4]) if len(sys.argv) > 4 else 680
    compare = len(sys.argv) > 5 and sys.argv[5] == "compare"
    if scale != 1.0:
        # 必须在 QApplication 之前设置，Qt 才会按这个比例算逻辑像素
        os.environ["QT_SCALE_FACTOR"] = str(scale)

    app = QApplication(sys.argv[:1])
    i18n.set_language("zh")

    root = tempfile.mkdtemp(prefix="symmix-dpi-")
    cfg = Config(os.path.join(root, "config.json"))
    cfg.set("music_dirs", [])
    cfg.set("image_dirs", [])
    cfg.set("compare_mode", compare)
    if compare:
        # 用上限 5 行做最复杂的高度账（默认 2 行；5 行最容易暴露挤爆 / 重叠）
        cfg.set("compare_rows", 5)
    cfg.save()

    window = MainWindow(Config(os.path.join(root, "config.json")))
    window.resize(width, height)
    window.show()

    end = time.time() + 0.6
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)

    payload = {
        "scale": scale,
        "size": [width, height],
        "compare": compare,
        "ratio": app.primaryScreen().devicePixelRatio() if app.primaryScreen() else 1.0,
        "window": [window.width(), window.height()],
        "tree": walk(window),
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False)
    print("dpi probe ->", out_path, "widgets:", len(payload["tree"]), "ratio:", payload["ratio"])
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
