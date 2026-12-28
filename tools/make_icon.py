"""生成 `assets/symmix.ico`（打包 exe 时用作文件图标）。

画法直接复用 `main.app_icon_pixmap()` —— 标题栏图标和 exe 图标必须是同一张图，
所以这里只负责「把一张画成多尺寸 ICO」，不另画一版。

用法（`build_exe.bat` 会自动调用，也可以手工跑）：

    .\\.venv\\Scripts\\python.exe tools\\make_icon.py
"""
from __future__ import annotations

import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# 16/24/32/48 是资源管理器列表 / 任务栏 / Alt+Tab 实际会取的尺寸，
# 256 是 Windows 大图标视图；少一个，系统就会拿别的尺寸硬缩、看着发糊。
SIZES = (16, 24, 32, 48, 64, 128, 256)


def png_bytes(image) -> bytes:  # noqa: ANN001
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice

    # 必须先把 QByteArray 绑到局部变量再交给 QBuffer：写成 QBuffer(QByteArray())
    # 那个临时对象会被 GC，QBuffer 里留的是野指针，第一次解码就 0xC0000005。
    store = QByteArray()
    buf = QBuffer(store)
    buf.open(QIODevice.WriteOnly)
    image.save(buf, "PNG")
    buf.close()
    return bytes(store)


def build_ico(images: list[tuple[int, bytes]]) -> bytes:
    """按 ICO 规范拼字节：6 字节文件头 + 每张 16 字节目录项 + 各自的 PNG 数据。

    用 PNG 而不是 BMP 段（Vista 起系统支持）：体积小一个数量级，256px 那张
    未压缩 BMP 就有 256 KB。
    """
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    blobs = b""
    for size, blob in images:
        dim = 0 if size >= 256 else size          # 256 在目录项里记 0
        entries += struct.pack(
            "<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset + len(blobs)
        )
        blobs += blob
    return header + entries + blobs


def main() -> int:
    from PySide6.QtGui import QGuiApplication

    # QPixmap 需要一个 QGuiApplication；offscreen 就够（不画窗口）
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841

    import main as entry

    images = [
        (size, png_bytes(entry.app_icon_pixmap(size).toImage())) for size in SIZES
    ]
    out_dir = os.path.join(ROOT, "assets")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "symmix.ico")
    data = build_ico(images)
    with open(path, "wb") as fh:
        fh.write(data)
    print("icon -> %s (%d bytes, %d sizes)" % (path, len(data), len(images)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
