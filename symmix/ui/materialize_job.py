"""后台「物化收藏」线程（T99）：把收藏的歌 / 图拷进收藏目录。

为什么要开线程：一次物化可能是几百首歌、几个 GB，`shutil.copy2` 在主线程里跑
等于界面全冻住（不变量 26 / §7「别把同步阻塞操作放进主线程」）。
线程只做纯 IO（`materialize.materialize()`），结果原样交给界面层拼回执 ——
这一层一句话都不拼，所以中英文案只有界面层一份（不变量 13）。
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QImage, QImageReader

from .. import materialize
from ..engine import compute_peaks, decode_audio
from . import threads as ui_threads

# 比对框里那两幅"看得见的东西"（T104）：音乐画整曲波形，图片画缩略图。
# 波形取多少个峰值桶：比对框里的轨道大约 300~400px 宽，1200 桶足够，
# 再大只是白解码、白占内存（`compute_peaks()` 的结果是 (n, 2) 的 float32）。
PREVIEW_PEAKS = 1200
# 缩略图解码时就按这个尺寸降采样（`QImageReader.setScaledSize()`）：
# 一张 1200 万像素的手机照整张解出来要 40 ms + 48 MB，降采样后是零头。
PREVIEW_THUMB = (320, 200)


def load_preview(path: str, kind: str) -> dict:
    """一份文件"长什么样"：音乐给 `{"peaks": 峰值或 None}`，图片给 `{"image": QImage 或 None}`。

    为什么要它：同名冲突光看"大小 31 MB vs 28 MB"判断不了该留哪一份 —— 用户看的是
    "这张照片是不是我修过的那张""这两首歌是不是同一个调子"。所以比对框里除了数字，
    还得把两份摊开给他看（T104）。

    这一层只读、绝不抛：读不出来的那一侧返回 `{"…": None}`，由界面画一句"读不出"。
    它**必须在后台线程里跑**（`ConflictScan`）：`decode_audio()` 是整曲解码，几百毫秒量级。
    """
    if kind == materialize.KIND_MUSIC:
        try:
            pcm, _rate = decode_audio(path)
            return {"peaks": compute_peaks(pcm, PREVIEW_PEAKS)}
        except Exception:              # noqa: BLE001 - 一首读不出来不该挡住这次询问
            return {"peaks": None}
    try:
        reader = QImageReader(path)
        reader.setAutoTransform(True)      # 手机拍的竖图按 EXIF 方向摆正
        size = reader.size()
        if size.isValid() and not size.isEmpty():
            if size.width() > PREVIEW_THUMB[0] or size.height() > PREVIEW_THUMB[1]:
                reader.setScaledSize(
                    size.scaled(QSize(*PREVIEW_THUMB), Qt.KeepAspectRatio)
                )
        image = reader.read()
    except Exception:                  # noqa: BLE001
        return {"image": None}
    return {"image": None if image.isNull() else image}


def conflict_preview(conflict) -> dict:  # noqa: ANN001 - materialize.Conflict
    """一条冲突的左右两份预览：`{"left": load_preview(源), "right": load_preview(现有)}`。

    左右分开取（而不是"只取源文件"）：用户要比的正是"我这份"和"收藏目录里那份"。
    """
    return {
        "left": load_preview(conflict.source, conflict.kind),
        "right": load_preview(conflict.existing, conflict.kind),
    }


def dup_previews(dup) -> dict:  # noqa: ANN001 - materialize.SourceDup
    """一组同名文件的**每一份**的预览：`{"items": [load_preview(...), ...]}`。

    和 `dup.items` 一一对应（顺序就是界面上从左到右的顺序）。第一轮里没有"左右两边"，
    只有 N 份并列，所以键叫 `items` 而不是 `left` / `right`。
    """
    return {"items": [load_preview(item.path, dup.kind) for item in dup.items]}


class SourceDupScan(QThread):
    """第一轮（T107）：收藏里自己就同名的那些，先扫出来再问用户。

    为什么要单独一趟：`find_source_duplicates()` 要给每份文件开一次读时长 / 分辨率
    （mutagen / Pillow），再算一幅预览（整曲解码 / 缩略图）—— 主线程里做等于界面卡一下
    （不变量 26）。扫完由主窗口决定"要不要弹框"，真正拷贝还在后面两趟。

    `jobs` 的形状和另外两个线程完全一样：`[(kind, 源文件路径表, 目标目录), ...]`；
    第一轮只按 kind 分组看名字，目标目录这一轮用不上（第二轮才比）。
    `known`：上次已经定过的名字顺序（配置里的 `favorite_dup_order`，T111）——
    传下去之后这些名字不再重复比对，只把新收藏进来的同名文件接在末尾。
    `done` 交回 `(list[materialize.SourceDup], list[dict])`，两条 list 一一对应。
    """

    done = Signal(list, list)

    def __init__(self, jobs, parent=None, known=None) -> None:  # noqa: ANN001 - Qt parent
        super().__init__(parent)
        self._jobs = list(jobs or [])
        self._known = materialize.dup_order_map(known or {})
        ui_threads.track(self)

    def run(self) -> None:  # noqa: D401 - QThread 入口
        found: list = []
        previews: list = []
        try:
            for kind, paths, _target in self._jobs:
                if self.isInterruptionRequested():
                    return      # 正在退出：半份结果不发给界面
                found.extend(
                    materialize.find_source_duplicates(
                        paths,
                        kind,
                        cancel=self.isInterruptionRequested,
                        known=self._known,
                    )
                )
            for dup in found:
                if self.isInterruptionRequested():
                    return
                previews.append(dup_previews(dup))
        except Exception:      # noqa: BLE001 - 线程里不能让异常外泄
            return
        self.done.emit(found, previews)


class ConflictScan(QThread):
    """先扫一遍：收藏目录里有哪些同名、内容却不一样的文件（T104）。

    为什么要单独一趟：`materialize.find_conflicts()` 要给每个候选开文件读时长 / 分辨率
    （mutagen / Pillow），上百个冲突就是几百毫秒；再给每条算两幅预览（整曲解码 / 缩略图）
    又是几百毫秒 —— 主线程里做等于界面卡一下（不变量 26）。扫完由主窗口决定
    "要不要弹比对框"，真正拷贝是下一趟 `MaterializeScan`。

    `jobs` 和 `MaterializeScan` 完全一样：`[(kind, 源文件路径表, 目标目录), ...]`。
    `done` 交回 `(list[materialize.Conflict], list[dict])`：两条 `list` **一一对应**，
    第二条是 `conflict_preview()` 的结果（可能为空 = 没有冲突，直接拷）。
    """

    done = Signal(list, list)

    def __init__(self, jobs, parent=None) -> None:  # noqa: ANN001 - Qt parent
        super().__init__(parent)
        self._jobs = list(jobs or [])
        ui_threads.track(self)

    def run(self) -> None:  # noqa: D401 - QThread 入口
        found: list = []
        previews: list = []
        try:
            for kind, paths, target in self._jobs:
                if self.isInterruptionRequested():
                    return      # 正在退出：半份结果不发给界面
                found.extend(materialize.find_conflicts(paths, target, kind))
            for conflict in found:
                if self.isInterruptionRequested():
                    return
                previews.append(conflict_preview(conflict))
        except Exception:      # noqa: BLE001 - 线程里不能让异常外泄
            return
        self.done.emit(found, previews)


class MaterializeScan(QThread):
    """一次物化 = 最多两个作业（音乐一个、图片一个），谁配了目录就做谁。

    `jobs` 是 `[(kind, 源文件路径表, 目标目录), ...]`；`decisions` 是用户在比对框里
    逐个挑的结果（`{小写文件名: CONFLICT_*}`，T104），原样交给
    `materialize.materialize()`。`done` 交回的 payload：

    * `music` / `image`：各自的 `MaterializeResult`（没做的那一项是 None）；
    * `cancelled`：关窗口被打断（已经拷好的那些留着，它们是副本，删掉更糟）；
    * `error`：整批出事的异常串（单个文件失败不算，记在各自的 `failed` 里）。
    """

    done = Signal(dict)

    def __init__(self, jobs, decisions=None, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._jobs = list(jobs or [])
        self._decisions = dict(decisions or {})
        ui_threads.track(self)

    def run(self) -> None:  # noqa: D401 - QThread 入口
        payload: dict = {"music": None, "image": None, "error": "", "cancelled": False}
        try:
            for kind, paths, target in self._jobs:
                if self.isInterruptionRequested():
                    payload["cancelled"] = True
                    return
                result = materialize.materialize(
                    paths,
                    target,
                    kind,
                    cancel=self.isInterruptionRequested,
                    decisions=self._decisions,
                )
                if kind in payload:
                    payload[kind] = result
                if result.cancelled:
                    payload["cancelled"] = True
                    return
        except Exception as exc:          # noqa: BLE001 - 线程里不能让异常外泄
            payload["error"] = str(exc)
        finally:
            self.done.emit(payload)
