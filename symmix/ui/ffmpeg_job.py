"""后台安装 FFmpeg 扩展解码组件（打开扩展音频格式开关时自动触发）。"""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from .. import ffmpeg_support
from . import threads as ui_threads


class FfmpegInstallJob(QThread):
    """下载 / 解压 FFmpeg；关闭窗口时能被叫停（`ui_threads.track`）。"""

    progress = Signal(int, int)
    done = Signal(bool, str)

    def __init__(self, parent=None, *, force: bool = False) -> None:
        super().__init__(parent)
        self._force = bool(force)
        ui_threads.track(self)

    def run(self) -> None:  # noqa: D401
        ok, error = ffmpeg_support.install(
            progress=lambda got, total: self.progress.emit(int(got), int(total)),
            cancel=self.isInterruptionRequested,
            force=self._force,
        )
        self.done.emit(bool(ok), str(error or ""))
