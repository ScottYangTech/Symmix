"""设置对话框：音乐目录 / 图片目录 / 播放与显示。"""
from __future__ import annotations

import copy
import os
from collections import Counter

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import (
    audio_devices,
    dirs,
    downloader,
    favorites as fav_store,
    hardware,
    lyrics,
    lyrics_online,
    lyrics_store,
    materialize,
    theme,
    zhconv,
)
from ..config import (
    COMPARE_ROWS_DEFAULT,
    COMPARE_ROWS_MAX,
    COMPARE_ROWS_MIN,
    DEFAULTS,
    IMAGE_INTERVAL_MAX,
    IMAGE_INTERVAL_MIN,
    LYRICS_DEVICE_DEFAULT,
    LYRICS_ONLINE_PARALLEL_DEFAULT,
    LYRICS_ONLINE_PARALLEL_MAX,
    LYRICS_ONLINE_PARALLEL_MIN,
    LYRICS_PARALLEL_DEFAULT,
    LYRICS_PARALLEL_MAX,
    LYRICS_PARALLEL_MIN,
    LYRICS_START_DELAY,
    LYRICS_START_DELAY_MAX,
    LYRICS_START_DELAY_MIN,
    STATUS_SECONDS,
    data_dir,
    STATUS_SECONDS_MAX,
    STATUS_SECONDS_MIN,
    TRACK_MEMORY_MAX,
    TRACK_MEMORY_MIN,
    TRACK_MINUTES_MAX,
    TRACK_MINUTES_MIN,
    WAVE_RANDOM_MAX,
    WAVE_RANDOM_MIN,
    WAVE_RANDOM_SECONDS,
    Config,
    clamp_number,
)
from .. import ffmpeg_support
from ..library import TagCache, build_tracks
from .arrow_widgets import ComboBox, DoubleSpinBox, SpinBox
from .color_combo import ColorCombo
from . import folder_picker
from ..playlist import MODE_LABELS, MODE_ORDER, MODE_SHUFFLE
from ..scanner import (
    SUPPORTED_AUDIO_EXTS,
    SUPPORTED_IMAGE_EXTS,
    scan_audio,
    scan_images,
    scan_many,
)
from ..util import headless
from . import i18n, threads as ui_threads
from .check_box import CheckBox
from .i18n import tr, trf
from .slideshow import TRANSITIONS

# 下拉框里"这就是默认值"那一项的后缀（T94）：标签不再写「默认播放模式 / 默认可视化」，
# 改成标签只说"这是什么"、默认项自己标出来 —— 用户不用去猜哪个选项是默认。
# 英文见 i18n_catalog（"随机播放（默认）" → "Shuffle (default)"）。
DEFAULT_SUFFIX = "（默认）"


def _component_display_path(path: str, base: str) -> str:
    """把组件路径写成相对程序目录的短路径（`extras\\whisper\\…`、`models`）。

    设置页那一行以前直接显示绝对路径，等于把用户的 Windows 用户名写进了界面截图；
    组件本来就装在程序目录下面，写相对路径既看得懂、又不泄露本机信息。
    不在程序目录里（测试 monkeypatch 过 root、或异常情况）就原样返回，不猜。
    """
    try:
        rel = os.path.relpath(path, base)
    except (ValueError, OSError):
        return path
    if rel.startswith("..") or os.path.isabs(rel):
        return path
    return rel


def _ext_list(exts) -> str:
    return " ".join(sorted(e.lstrip(".").upper() for e in exts))


def settings_initial_y(y: int, font_height: int, screen_top: int | None = None) -> int:
    """设置窗口首次显示时的纵坐标：比 Qt 默认位置往上提两行半字的高度。

    用户反馈两行略少，要求再向上半行字；半行用 ``5 * h // 2`` 整数算，
    避免不同 DPI 下 ``int()`` 截断出不一致的结果。顶边仍夹在屏幕可用区域内。
    """
    shifted = int(y) - (5 * max(0, int(font_height))) // 2
    if screen_top is not None:
        shifted = max(shifted, int(screen_top))
    return shifted


# 设置窗口的固定尺寸口径（T144）：宽取内容最窄宽度与 900 的较大者，高最多 640，
# 再按屏幕可用区域收窄；左右 / 上下各留一点余量，别贴住屏幕边缘，也给标题栏和任务栏让位。
SETTINGS_DIALOG_WIDTH = 900
SETTINGS_DIALOG_HEIGHT = 640
SETTINGS_DIALOG_MIN_WIDTH = 640
SETTINGS_DIALOG_MIN_HEIGHT = 420
SETTINGS_DIALOG_MARGIN_X = 40
SETTINGS_DIALOG_MARGIN_Y = 80
# 页面最窄宽度之外还要给根布局左右留白、标签页边框和滚动条让位。
SETTINGS_DIALOG_CHROME_W = 48


def settings_dialog_size(
    content_w: int, content_h: int, avail_w: int, avail_h: int
) -> tuple[int, int]:
    """算出设置窗口的固定尺寸：内容装得下、又不超出屏幕可用区域（T144）。

    ``content_w`` 是各页最窄宽度（已含页面自身留白），``content_h`` 是各页自然高度。
    宽取 ``max(900, content_w)``、高取 ``clamp(content_h, 420, 640)`` —— 再按
    ``avail_w - 40`` / ``avail_h - 80`` 收窄。屏幕真的太小（连最小宽高都放不下）时
    宁可贴着屏幕边缘，也不许把窗口推到屏幕外面去。
    """
    avail_w = max(1, int(avail_w))
    avail_h = max(1, int(avail_h))
    want_w = max(SETTINGS_DIALOG_WIDTH, int(content_w or 0))
    want_h = max(SETTINGS_DIALOG_MIN_HEIGHT, min(int(content_h or 0), SETTINGS_DIALOG_HEIGHT))

    max_w = avail_w - SETTINGS_DIALOG_MARGIN_X
    if max_w >= SETTINGS_DIALOG_MIN_WIDTH:
        width = max(SETTINGS_DIALOG_MIN_WIDTH, min(want_w, max_w))
    else:
        width = max(1, min(want_w, avail_w))

    max_h = avail_h - SETTINGS_DIALOG_MARGIN_Y
    if max_h >= SETTINGS_DIALOG_MIN_HEIGHT:
        height = max(SETTINGS_DIALOG_MIN_HEIGHT, min(want_h, max_h))
    else:
        height = max(1, min(want_h, avail_h))
    return int(width), int(height)


def settings_dialog_position(
    x: int, y: int, width: int, height: int, font_height: int,
    screen_left: int, screen_top: int, screen_width: int, screen_height: int,
) -> tuple[int, int]:
    """在 ``settings_initial_y`` 的两行半上移之后，再把窗口整个夹进屏幕可用区域。"""
    x = int(x)
    y = settings_initial_y(y, font_height, screen_top)
    max_x = int(screen_left) + max(0, int(screen_width) - int(width))
    max_y = int(screen_top) + max(0, int(screen_height) - int(height))
    return (
        max(int(screen_left), min(x, max_x)),
        max(int(screen_top), min(y, max_y)),
    )


def screen_available_size(widget: QWidget) -> tuple[int, int]:
    """当前屏幕的可用逻辑宽高（测试里可以 monkeypatch 成 1280×680 / 1920×1080）。"""
    screen = widget.screen() or QApplication.primaryScreen()
    if screen is None:
        return 1920, 1080
    rect = screen.availableGeometry()
    return max(1, int(rect.width())), max(1, int(rect.height()))


def _scan_summary(result, limit: int = 4) -> str:
    """不支持文件的扩展名汇总，跟着界面语言走。

    为什么不直接用 `ScanResult.unsupported_summary()`：那是领域层的纯中文串
    （`mp3×2、flac×1 等 3 种`），英文界面里会混进中文顿号和「等 N 种」。
    领域层不该 import ui，所以翻译这一步放在这里做（见 T43）。
    """
    counter = Counter(os.path.splitext(p)[1].lower() for p in result.unsupported)
    if not counter:
        return ""
    parts = [
        f"{ext or tr('(无扩展名)')}×{n}" for ext, n in counter.most_common(limit)
    ]
    text = tr("、").join(parts)
    if len(counter) > limit:
        text += trf(" 等 {n} 种", n=len(counter))
    return text


def scan_message(result, kind: str) -> str:
    """把扫描结果拼成一句提示（模板走词表，`kind` 已经翻好）。"""
    count = result.count
    bad = len(result.unsupported)
    summary = _scan_summary(result)
    if count and bad:
        return trf(
            "可播放{kind} {count} 个；\n发现 {bad} 个不支持的文件（{exts}），已自动排除。",
            kind=kind, count=count, bad=bad, exts=summary,
        )
    if count:
        return trf("可播放{kind} {count} 个。", kind=kind, count=count)
    if bad:
        return trf(
            "该目录下没有可播放的{kind}。\n发现 {bad} 个不支持的文件（{exts}）。",
            kind=kind, bad=bad, exts=summary,
        )
    return trf("该目录下没有找到任何{kind}文件。", kind=kind)


def drop_scan_summary(results, side: str) -> tuple[str, list[str]]:
    """把「刚拖进来（或刚选进来）的几个目录各有多少东西」拼成扫描结果。

    返回 `(要说的话, 可以加进清单的目录)`，纯函数 —— 弹窗、状态栏、测试都直接调它，
    不读配置、不碰界面。

    唯一一条判定：**一个可播放文件都没有的目录不加**（用户提的：拖进来的目录里
    一首歌都没有，加进 config.json 只是多一条永远扫不出东西的元数据）。
    `results` 里每项是 `(path, ScanResult | None)`；`None` 表示这个目录读不了。

    为什么放在这一层（而不是主窗口）：主窗口的拖放和**设置窗口的「添加目录…」**
    必须是同一套判定 —— 两个入口给出两种结论（一个拦、一个放）才是真的乱。
    """
    kind = tr("音乐") if side == "music" else tr("图片")
    lines: list[str] = []
    keep: list[str] = []
    for path, result in results or []:
        name = os.path.basename(str(path).rstrip("\\/")) or str(path)
        if result is None:
            lines.append(trf("{name}：读不了这个目录，已跳过", name=name))
            continue
        count = int(getattr(result, "count", 0) or 0)
        bad = len(getattr(result, "unsupported", []) or [])
        if count <= 0:
            if bad:
                lines.append(
                    trf(
                        "{name}：没有可播放的{kind}（{bad} 个文件格式不支持），已跳过",
                        name=name, kind=kind, bad=bad,
                    )
                )
            else:
                lines.append(
                    trf("{name}：没有找到{kind}文件，已跳过", name=name, kind=kind)
                )
            continue
        keep.append(str(path))
        if bad:
            lines.append(
                trf(
                    "{name}：可播放{kind} {count} 个（另有 {bad} 个不支持的文件，已排除）",
                    name=name, kind=kind, count=count, bad=bad,
                )
            )
        else:
            lines.append(
                trf("{name}：可播放{kind} {count} 个", name=name, kind=kind, count=count)
            )
    total = len(list(results or []))
    head = trf(
        "扫描了 {total} 个目录：可以加入 {keep} 个，跳过 {skip} 个。",
        total=total, keep=len(keep), skip=total - len(keep),
    )
    return "\n".join([head] + lines), keep


def fill_wave_colors(box: ColorCombo, current) -> None:
    """往配色下拉框里塞波形配色预设（键存在 itemData 里，显示的是预设名 + 右端色块）。

    只给预设不给自由取色：波形是长时间盯着看的东西，自由取色多半会选到刺眼的
    高饱和色（见 theme.WAVE_PRESETS 的说明）。色块由 `ColorCombo` 画 ——
    光有名字时"文字说一个色、看起来是另一个色"，用户对不上号（T71）。

    **第一项固定是「随机（默认）」**（T83）：三颗下拉框的默认值都是它，主窗口每隔
    `viz_random_seconds` 秒给选了它的位置换一个预设。顺序是「随机 → 18 个预设」，
    别再把随机塞到末尾（用户点名要它排第一）。
    """
    box.add_random()
    for key in theme.WAVE_PRESET_ORDER:
        box.add_preset(key)
    box.setCurrentIndex(max(0, box.findData(str(current or theme.RANDOM_PRESET))))


class DroppedDirScan(QThread):
    """把「刚拖进窗口 / 刚选进设置」的几个目录逐个扫一遍，只数可播放的文件（不读标签、不写缓存）。

    为什么要单独一个线程类、而且**按目录分开扫**：

    * 主线程里扫不行 —— 拖进来一个装着上万张照片的目录，界面会卡住（连拖放高亮都掉帧）；
    * 用 `scan_many()` 合并成一个总数也不行 —— 回执要写清"哪个目录里没有音乐、已跳过"，
      合并之后就没法把空目录单独摘出来了（用户提的：别再往 config.json 里堆扫不出东西的目录）。

    扫到的结果原样交给界面，由 `drop_scan_summary()` 拼成给人看的话。
    """

    done = Signal(object)       # list[(path, ScanResult | None)]

    def __init__(self, paths, which: str = "music", parent=None, *,
                 extra_audio_exts=None) -> None:
        super().__init__(parent)
        self._paths = [str(p) for p in (paths or [])]
        self._which = "image" if which == "image" else "music"
        self._extra_audio_exts = tuple(extra_audio_exts or ())
        ui_threads.track(self)      # 退出时统一停机，见 symmix/ui/threads.py（T44）

    def run(self) -> None:
        cancel = self.isInterruptionRequested      # 用户关窗口时能让扫描立刻收手
        scan = scan_images if self._which == "image" else scan_audio
        results: list = []
        for path in self._paths:
            if cancel():
                return          # 正在退出：半份结果不发给界面
            try:
                if self._which == "music":
                    result = scan_audio(path, cancel=cancel, extra_exts=self._extra_audio_exts)
                else:
                    result = scan(path, cancel=cancel)
            except Exception:   # pragma: no cover - 单个目录读不了不该拖垮整批
                result = None
            if result is not None and result.cancelled:
                return
            results.append((path, result))
        self.done.emit(results)


def _entries(items) -> list[dict]:
    """把 list[str] / list[dict] 统一成 [{"path":..., "enabled":...}]。"""
    out: list[dict] = []
    for item in items or []:
        if isinstance(item, dict):
            path = str(item.get("path", "") or "")
            enabled = bool(item.get("enabled", True))
        else:
            path, enabled = str(item), True
        if path:
            out.append({"path": path, "enabled": enabled})
    return out


class LibraryScan(QThread):
    """后台扫描全部目录 + 读取标签，供主窗口重建播放列表使用。

    同时检查每个**勾选的**配置目录是否还存在：连不上的目录记进 payload["missing"]，
    主窗口只在状态栏如实说一句「清单已保留」，**不替用户删条目**（T60）——
    拔掉的 U 盘再插回来时，用户不该发现自己得重新添加一遍目录。
    """

    progress = Signal(str)
    done = Signal(object)

    def __init__(self, music, images, parent=None, *, extended_audio: bool = False) -> None:
        super().__init__(parent)
        self.music = _entries(music)
        self.images = _entries(images)
        self.cache = TagCache()
        self.extended_audio = bool(extended_audio)
        ui_threads.track(self)      # 退出时统一停机，见 symmix/ui/threads.py（T44）

    def _roots(self, which: str, payload: dict) -> list[str]:
        roots: list[str] = []
        for entry in (self.music if which == "music" else self.images):
            if not entry["enabled"]:
                continue        # 没勾选的目录本来就不扫，磁盘上在不在都没有意义（T60）
            if not os.path.isdir(entry["path"]):
                payload["missing"][which].append(entry["path"])
            else:
                roots.append(entry["path"])
        return roots

    def run(self) -> None:
        payload: dict = {
            "tracks": [],
            "image_files": [],
            "music_scan": None,
            "image_scan": None,
            "missing": {"music": [], "image": []},
        }
        # 所有长循环都把"还要不要继续"传下去：用户在扫描途中关窗口时，这个线程
        # 必须能在几十毫秒内收手 —— 否则 QThread 在运行中被析构会让进程 abort（T44）。
        cancel = self.isInterruptionRequested
        try:
            music_paths = self._roots("music", payload)
            image_paths = self._roots("image", payload)
            if music_paths:
                self.progress.emit("正在扫描音乐目录…")
                extra = ffmpeg_support.extended_audio_exts() if self.extended_audio else ()
                if extra:
                    scan = scan_many(
                        music_paths, "music", cancel=cancel, extra_audio_exts=extra
                    )
                else:
                    scan = scan_many(music_paths, "music", cancel=cancel)
                # 被叫停就**什么都不发**：半份结果会把播放列表和 cache.json 写成残缺状态。
                if scan.cancelled or cancel():
                    return
                payload["music_scan"] = scan
                if scan.files:
                    self.progress.emit(trf("正在读取 {count} 首曲目的标签…", count=len(scan.files)))
                    tracks = build_tracks(scan.files, self.cache, cancel=cancel)
                    if cancel():
                        return
                    payload["tracks"] = tracks
            if image_paths:
                self.progress.emit("正在扫描图片目录…")
                scan = scan_many(image_paths, "image", cancel=cancel)
                if scan.cancelled or cancel():
                    return
                payload["image_scan"] = scan
                payload["image_files"] = scan.files
        except Exception as exc:  # pragma: no cover
            payload["error"] = str(exc)
        self.done.emit(payload)


class MoveOptions(QWidget):
    """「移动文件」设置：开关 + 目标目录（开关关掉时目录可以不填）。"""

    def __init__(self, cfg: Config, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.check = CheckBox("启用「移动文件」按钮（播放列表每行右侧出现「移动」按钮）")
        self.check.setToolTip("打开后：播放时点行尾的「移动」就能把这个文件移到下面指定的目录")
        self.check.setChecked(bool(cfg.get("move_enabled", False)))
        layout.addWidget(self.check)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("目标目录"))
        self.path_edit = QLineEdit(str(cfg.get("move_dir", "") or ""))
        self.path_edit.setPlaceholderText("开关打开时必须选一个目录，例如 D:\\Music\\收藏")
        row.addWidget(self.path_edit, 1)
        self.pick = QPushButton("选择目录…")
        self.pick.clicked.connect(self._pick)
        row.addWidget(self.pick)
        layout.addLayout(row)

        self.hint = QLabel()
        self.hint.setObjectName("timeLabel")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

        self.check.toggled.connect(self._sync)
        self.path_edit.textChanged.connect(lambda _t: self._sync())
        self._sync()

    # ---------------- 内部
    def _pick(self) -> None:
        start = self.path_edit.text().strip()
        path = folder_picker.pick_dir(self, tr("选择「移动文件」的目标目录"), start)
        if not path:
            return
        self.path_edit.setText(path)
        problem = dirs.check_move_target(path)
        if problem and not headless():
            QMessageBox.warning(self, tr("目标目录不可用"), problem)

    def _sync(self) -> None:
        """这一行**只报挡住保存的问题**，一切正常就整行收起（T51）。

        以前这里还会回显一句「✔ 移动目标：D:\…」，把上面那颗勾选框和右边
        目标目录框里的同一串路径再抄一遍 —— 用户的原话是"看着本来就重复嘛"。
        开关关着时也不写「开关打开后才能选目录」：两个输入框当场就是灰的，
        那句话只是把界面已经说清的事再读一遍。
        真正影响保存的（还没选目录 / 目录不可用）仍然要说，说不清就保存不成。
        """
        on = self.check.isChecked()
        self.path_edit.setEnabled(on)
        self.pick.setEnabled(on)
        text = ""
        if on:
            raw = self.path_edit.text().strip()
            problem = dirs.check_move_target(raw)
            if not raw:
                text = tr("还没选目录：选一个有效目录后才能保存。")
            elif problem:
                text = "⚠ " + problem
        self.hint.setText(text)
        # 没话说就把这一行连着高度一起收起来，别空着一行把下面的「取消 / 保存」顶下去
        self.hint.setVisible(bool(text))

    # ---------------- 外部
    def enabled(self) -> bool:
        return bool(self.check.isChecked())

    def target(self) -> str:
        """返回规范化后的目标目录（没填就返回空串）。"""
        raw = self.path_edit.text().strip()
        if not raw:
            return ""
        try:
            return dirs.clean(raw)
        except (OSError, ValueError):
            return raw

    def problem(self) -> str:
        """开关打开但目录不可用时的原因（可用时返回空串）。"""
        if not self.enabled():
            return ""
        return dirs.check_move_target(self.target())


class FavDirsOptions(QWidget):
    """「收藏目录」：物化收藏时歌曲 / 图片各自拷到哪儿（T99）。

    为什么是两个**独立**的目录、而不是填一个根目录由程序在下面建 `音乐/` `图片/`
    子目录：这两个位置是用户自己的资料（一个可能就在曲库旁边、另一个在 NAS 上），
    替他决定位置只会在某个盘上多出两个他不知道在哪的文件夹 —— 用户点名要的形态。

    这两个目录只是**导出目的地**，默认**不会**自动加进音乐 / 图片目录清单；
    想在播放列表 / 图片墙里看到物化出来的副本，用户自己在对应目录页「添加目录…」
    （T151：收藏目录可以放在 E 盘 / 备份盘，不该强行变成曲库的一部分）。
    """

    def __init__(self, cfg: Config, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        title = QLabel(
            "「物化收藏」= 把收藏的歌曲 / 图片再拷贝一份到下面这两个目录里："
            "原文件一个字节都不动，所以删错了、拷坏了都不会伤到源头。"
        )
        title.setObjectName("timeLabel")
        title.setWordWrap(True)
        layout.addWidget(title)

        self.music_edit, self.music_pick = self._add_row(layout, "收藏音乐目录", "选择收藏音乐目录")
        self.image_edit, self.image_pick = self._add_row(layout, "收藏图片目录", "选择收藏图片目录")

        self.hint = QLabel()
        self.hint.setObjectName("timeLabel")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        layout.addStretch(1)

        self.music_edit.textChanged.connect(lambda _t: self._sync())
        self.image_edit.textChanged.connect(lambda _t: self._sync())
        self.music_edit.setText(str(cfg.get("favorites_music_dir", "") or ""))
        self.image_edit.setText(str(cfg.get("favorites_image_dir", "") or ""))
        self._sync()

    # ---------------- 内部
    def _add_row(self, layout: QVBoxLayout, label: str, title: str) -> tuple[QLineEdit, QPushButton]:
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel(label))
        edit = QLineEdit()
        edit.setPlaceholderText("点右边「选择目录…」挑一个文件夹")
        row.addWidget(edit, 1)
        pick = QPushButton("选择目录…")
        pick.clicked.connect(lambda: self._pick(edit, title))
        row.addWidget(pick)
        layout.addLayout(row)
        return edit, pick

    def _pick(self, edit: QLineEdit, title: str) -> None:
        start = edit.text().strip()
        path = folder_picker.pick_dir(self, tr(title), start)
        if not path:
            return
        edit.setText(path)

    def _code(self, edit: QLineEdit) -> str:
        raw = edit.text().strip()
        if not raw:
            return materialize.TARGET_EMPTY
        return materialize.check_target(self._clean(raw))

    @staticmethod
    def _clean(raw: str) -> str:
        try:
            return dirs.clean(raw)
        except (OSError, ValueError):
            return raw

    def _problem_text(self, edit: QLineEdit, label: str) -> str:
        code = self._code(edit)
        if code == materialize.TARGET_RELATIVE:
            return trf("⚠ {label}：请填完整的绝对路径（例如 D:\\Music\\收藏）", label=label)
        if code == materialize.TARGET_NOT_DIR:
            return trf("⚠ {label}：这个路径被一个文件占用了，请换一个文件夹", label=label)
        if code == materialize.TARGET_UNWRITABLE:
            return trf("⚠ {label}：没有写入权限，换一个能写的位置", label=label)
        return ""

    def _sync(self) -> None:
        """把"配了哪个就物化哪个 / 不会重复拷 / 不动源文件"说清楚，并报出挡住保存的问题。

        用户对这页的意见（T103）：原来那段"两个目录都可以先空着……"读起来绕，
        真正该一眼看到的只有四件事 ——
        ① 配了哪一类就物化哪一类，没配的不物化；② 已经物化过的不重复拷；
        ③ 物化只是再放一份副本（源文件、收藏清单都不动）；
        ④ 这两个目录只是导出目的地，不会自动进音乐 / 图片目录（T151）。
        "目录可以不存在"从输入框的占位文字里删掉了，只在下面这句里提一次。
        """
        problems = [t for t in (self._problem_text(self.music_edit, tr("收藏音乐目录")),
                                self._problem_text(self.image_edit, tr("收藏图片目录"))) if t]
        lines = [
            tr("配了哪个目录就物化哪一类：只配了收藏音乐目录就只拷收藏的歌曲，"
               "图片一张都不动；没配的那一类不物化。"),
            tr("已经物化过的文件再点一次不会重复拷贝。"),
            tr("物化只是再放一份副本：源文件、收藏清单都不动。这两个目录只是导出目的地，"
               "不会自动加入上面的音乐 / 图片目录；想在播放列表和图片墙里看到，"
               "请到对应目录页自己添加。"),
            tr("目录还不存在不要紧：第一次物化时会自动建出来。"),
        ]
        lines.extend(problems)
        self.hint.setText("\n".join(lines))

    # ---------------- 外部
    def paths(self) -> tuple[str, str]:
        """(收藏音乐目录, 收藏图片目录)，没填的一项返回空串。"""
        out = []
        for edit in (self.music_edit, self.image_edit):
            raw = edit.text().strip()
            out.append(self._clean(raw) if raw else "")
        return out[0], out[1]

    def problem(self) -> str:
        """挡住保存的第一个问题（都正常就返回空串）。空着不算问题。"""
        for edit, label in ((self.music_edit, "收藏音乐目录"), (self.image_edit, "收藏图片目录")):
            text = self._problem_text(edit, label)
            if text:
                return text
        return ""


class AudioOptions(QWidget):
    """「音频输出」：跟随系统默认，或者指定某一块声卡 / 蓝牙音箱。

    为什么要能选：Windows 里把默认输出换成蓝牙音箱之后，**已经打开的**音频流不会
    自己搬家（PortAudio 的默认设备是建流那一刻定下来的），声音会继续留在旧设备上。
    见 TROUBLESHOOTING T20。
    """

    def __init__(self, cfg: Config, parent=None, *, on_rescan=None) -> None:
        super().__init__(parent)
        self._on_rescan = on_rescan      # 让引擎"真正重新枚举"（T77）
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("音频输出"))
        self.combo = ComboBox()
        self.combo.setMinimumWidth(320)
        row.addWidget(self.combo, 1)
        self.refresh_btn = QPushButton("刷新设备")
        self.refresh_btn.setToolTip("蓝牙音箱刚连上时，先在 Windows 里连接好，再点这里重新枚举")
        self.refresh_btn.clicked.connect(self.refresh)
        row.addWidget(self.refresh_btn)
        layout.addLayout(row)

        self.hint = QLabel()
        self.hint.setObjectName("timeLabel")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

        self._current = str(cfg.get("audio_device", "") or "")
        self._fill()

    # ---------------- 内部
    def _fill(self) -> None:
        """重建下拉列表；配置里那台设备如果已经拔掉，也保留它并标注出来。"""
        current = self._current
        devices = audio_devices.outputs()
        self.combo.clear()
        self.combo.addItem(tr("跟随系统默认（推荐）"), audio_devices.FOLLOW_DEFAULT)
        found = False
        for item in devices:
            self.combo.addItem(f"{item['hostapi']} · {item['name']}", item["spec"])
            if item["spec"] == current:
                found = True
        if current and not found:
            # 设备当前不在：保留用户的设置，别在保存时把它悄悄清掉
            self.combo.addItem(
                trf("{label}（当前未连接）", label=audio_devices.spec_label(current)), current
            )
        index = self.combo.findData(current)
        self.combo.setCurrentIndex(max(0, index))

        if not devices:
            self.hint.setText(
                tr("没有枚举到可播放的设备（可能没装 sounddevice，或声卡驱动异常）。"
                   "保存后会使用系统默认设备。")
            )
        elif current:
            self.hint.setText(
                trf("固定使用：{label}。设备断开时会自动退回系统默认设备。",
                    label=audio_devices.spec_label(current))
            )
        else:
            self.hint.setText(
                tr("跟随系统默认：Windows 里换输出设备（比如接上蓝牙音箱）后，"
                   "正在放的音乐会自动跟着切过去。"
                   "如果列表里还没有蓝牙音箱，先在 Windows 里连接好，再点「刷新设备」。")
            )

    # ---------------- 外部
    def reset_to(self, spec: str) -> None:
        """把选择改回某个设备（「恢复默认」用：空串 = 跟随系统默认）。"""
        self._current = str(spec or audio_devices.FOLLOW_DEFAULT)
        self._fill()

    def refresh(self) -> None:
        """重新枚举设备（蓝牙刚连上时必须"整段重来"一次，PortAudio 才会看到新设备）。

        只再调一次 `query_devices()` 是刷不出来的 —— 设备表是 `Pa_Initialize()` 那一刻的
        快照（T77）。所以先请引擎在音频线程里关流 → 重新初始化 PortAudio → 重开流，
        再重建下拉列表：这一步做完，刚连上的蓝牙音箱才会出现在列表里，声音也会跟着过去。
        """
        if self._on_rescan is not None:
            try:
                self._on_rescan()
            except Exception:   # 设备子系统出问题也不能让设置窗口跟着崩
                pass
        self._current = self.combo.currentData() or audio_devices.FOLLOW_DEFAULT
        self._fill()

    def current_spec(self) -> str:
        return str(self.combo.currentData() or audio_devices.FOLLOW_DEFAULT)


def _local_dirs(mime) -> list[str]:  # noqa: ANN001
    """从拖放数据里挑出本机**目录**（文件一律忽略：播放列表只认目录）。"""
    paths: list[str] = []
    if mime is None or not mime.hasUrls():
        return paths
    for url in mime.urls():
        try:
            local = url.toLocalFile()
        except (AttributeError, RuntimeError):
            continue
        if local and os.path.isdir(local):
            paths.append(local)
    return paths


class DropDirList(QListWidget):
    """设置里的目录清单：直接接受"从资源管理器拖进来的文件夹"。

    为什么单独做一个类：`QListWidget` 默认支持**内部拖拽排序**，而目录清单的顺序
    对用户没有意义 —— 误拖一下顺序就变了，看着像 bug。这里把内部拖拽关掉
    （`DropOnly`），只接外部拖入，交给 `on_drop` 走和「添加目录…」按钮同一套判定。
    """

    def __init__(self, on_drop, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._on_drop = on_drop
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)
        # 只接外部拖入、不做内部拖拽排序；同时打开多选：单击单选，
        # Ctrl / Shift + 单击、按住鼠标拖动都能选多行（「移除所选」按这个选中的走）。
        self.setDragEnabled(False)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setDropIndicatorShown(False)

    def dragEnterEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if _local_dirs(event.mimeData()):
            event.acceptProposedAction()
            return
        event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if _local_dirs(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        paths = _local_dirs(event.mimeData())
        if not paths:
            event.ignore()
            return
        event.acceptProposedAction()
        self._on_drop(paths)



class DirListEditor(QWidget):
    """可勾选启用的目录列表 + 添加/移除（含嵌套检测与不支持文件提示）。"""

    changed = Signal()

    def __init__(
        self, cfg: Config, which: str, parent=None, *, favorites=None
    ) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.which = which
        # 收藏清单（可能为 None：单元测试 / 不关心收藏的调用方）——
        # 只用来**数**"这个目录里有多少条已经收藏"，绝不在这里动它（T109）。
        self._favorites = favorites
        self._scan_thread = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # 直接把文件夹拖到这个列表里也能加（和主界面左/右半拖放是同一套逻辑）
        self._list = DropDirList(self._drop_dirs)
        self._list.setObjectName("dirList")
        self._list.setMinimumHeight(150)
        layout.addWidget(self._list, 1)


        row = QHBoxLayout()
        row.setSpacing(8)
        add = QPushButton("添加目录…")
        add.setObjectName("accent")
        add.clicked.connect(self._add)
        # 「全部勾选 / 全部取消」排在「移除所选」**前面**：目录一多，一个个点太烦，
        # 而这两颗只是"批量改勾选状态"的编辑工具；「移除所选」是不可逆操作，
        # 永远留在这一排的最后（用户点名的顺序）。
        self.btn_check_all = QPushButton("全部勾选")
        self.btn_check_all.clicked.connect(lambda: self.set_all_checked(True))
        self.btn_check_none = QPushButton("全部取消")
        self.btn_check_none.clicked.connect(lambda: self.set_all_checked(False))
        remove = QPushButton("移除所选")
        remove.clicked.connect(self._remove)
        row.addWidget(add)
        row.addWidget(self.btn_check_all)
        row.addWidget(self.btn_check_none)
        row.addWidget(remove)
        row.addStretch(1)
        layout.addLayout(row)

        self._hint = QLabel()
        self._hint.setObjectName("timeLabel")
        self._hint.setWordWrap(True)
        layout.addWidget(self._hint)
        self._update_hint()
        self.reload()

    # ---------------- 列表
    def _update_hint(self, missing: int = 0) -> None:
        exts = SUPPORTED_AUDIO_EXTS if self.which == "music" else SUPPORTED_IMAGE_EXTS
        kind = tr("音乐") if self.which == "music" else tr("图片")
        text = trf(
            "支持格式（本机实际可解码）：{exts}\n其他格式的{kind}文件会被自动跳过，并在添加目录时给出提示。",
            exts=_ext_list(exts),
            kind=kind,
        )
        # 说清两套状态的分工（T64 / T137）：勾选只表示"参与扫描"；「移除所选」
        # 移除的是列表里**选中的**行，支持单击、Ctrl / Shift 多选和拖动多选。
        text += "\n" + tr(
            "勾上的目录会参与扫描；「移除所选」移除的是列表里选中的目录"
            "（点选，按住 Ctrl / Shift 可多选，也可以拖动多选）。"
        )
        if missing:
            text += "\n" + trf(
                "⚠ 有 {count} 个目录现在连不上（已删除 / 改名 / 盘没插）：清单先保留，"
                "不要了可以选中后点「移除所选」。",
                count=missing,
            )
        self._hint.setText(text)

    def reload(self) -> None:
        self._list.clear()
        missing = 0
        for entry in self.cfg.entries(self.which):
            path = entry["path"]
            gone = not os.path.isdir(path)
            missing += 1 if gone else 0
            item = QListWidgetItem(
                trf("⚠ {path}（目录不存在）", path=path) if gone else path
            )
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if entry.get("enabled", True) else Qt.Unchecked)
            item.setToolTip(path)
            item.setData(Qt.UserRole, path)
            self._list.addItem(item)
        self._update_hint(missing)

    def _paths(self) -> list[str]:
        return [e["path"] for e in self.cfg.entries(self.which)]

    def add_paths(self, paths: list[str], *, confirm_merge: bool = False) -> list[str]:
        """批量把目录写进配置，返回真正加进去的路径（**不扫、不查空**）。

        这是最后那一步"落盘"。要不要加、里面有没有东西，由调用方先过一遍：
        `_add()` / `_drop_dirs()` 一律先交给 `DroppedDirScan` 扫，`drop_scan_summary()`
        把空目录摘掉之后才走到这里（用户提的：清单里不许留一条扫不出任何东西的目录）。

        判定本身复用 `dirs.plan_add`：已在清单里 / 落在已有目录内部 → 跳过；
        包含已有子目录 → 由 `confirm_merge` 决定是"直接合并"（拖放走这条：拖拽本身
        就是明确动作，再弹模态确认会把流程卡住）还是"问一句"。
        """
        existing = self._paths()
        added: list[str] = []
        for path in paths or []:
            if not path or not os.path.isdir(path):
                continue
            plan = dirs.plan_add(existing, path, confirm_merge=confirm_merge)
            if plan.ok:
                existing = plan.dirs
                added.append(plan.added or path)
        if added:
            self.cfg.set_paths(self.which, existing)
            self.reload()
            self.changed.emit()
        return added

    def _drop_dirs(self, paths: list[str]) -> None:
        """从资源管理器拖进来的文件夹：**先扫一遍再决定加不加**（空目录不进清单）。"""
        roots = self._drive_roots(paths)
        keep = self._candidates(paths)
        if not keep:
            # 拖的是整个磁盘（E:\）之类：明确说一句，别静默什么都没发生（T67）
            if roots and not headless():
                QMessageBox.information(self, tr("提示"), self._drive_root_text(roots))
            return
        self._begin_scan_add(keep)

    @staticmethod
    def _drive_roots(paths: list[str]) -> list[str]:
        """里面有几个是"整个磁盘"（`E:/`）—— 交给 `dirs.is_drive_root()` 判（纯函数）。"""
        return [p for p in (paths or []) if dirs.is_drive_root(p)]

    @staticmethod
    def _drive_root_text(roots: list[str]) -> str:
        """"不支持整个磁盘"那句话：点名到盘符，并说清下一步该选什么（T67）。"""
        return trf(
            "不支持直接添加整个磁盘：{paths}\n"
            "请选择里面的某个文件夹（例如它的「音乐」「图片」子目录）。",
            paths="、".join(roots[:3]),
        )

    def _pick_dirs(self, title: str) -> list[str]:
        """弹「选目录」框，**一次可以选多个**（T66 / T102）。

        走 `folder_picker.pick_dirs()`：先试 **Windows 原生的**文件夹框（`IFileOpenDialog`
        + `FOS_ALLOWMULTISELECT`，就是「收藏目录」那两个框现在的长相，Ctrl / Shift 照样能多选），
        原生这条路走不通才退回 Qt 自绘框。用户的原话是把两种长相摆在一起：
        "同一个软件当中有两种不同的目录选择方式，这不合理"（T102）。
        """
        start = ""
        for path in self._paths():
            if os.path.isdir(path):
                start = path
                break
        return folder_picker.pick_dirs(self, title, start)

    def _add(self) -> None:
        """「添加目录…」按钮：可以一次选好几个目录，和拖放走同一条"先扫再加"的路（T64/T66）。

        为什么手工选进来的目录也要扫：用户的原话是"要确保我们能看到的目录里面，
        都是有我们想要的原数据（音乐和图片）的"。手工选一个空目录如果照样进清单，
        界面上就多一条永远扫不出东西的目录，而且用户还得自己再点一次「移除所选」。
        """
        picks = self._pick_dirs(tr("选择目录（可按住 Ctrl / Shift 多选）"))
        if not picks:
            return
        roots = self._drive_roots(picks)
        keep: list[str] = []
        for path in self._candidates(picks):
            plan = dirs.plan_add(self._paths(), path)
            if plan.action == dirs.ACTION_PARENT:
                ret = QMessageBox.question(
                    self, tr("确认合并"), plan.message, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
                )
                if ret != QMessageBox.Yes:
                    continue
            elif not plan.ok:
                continue
            keep.append(path)
        if not keep:
            if not headless():
                if roots:
                    # 选的是整个磁盘（E:\）：扫一遍几十万个文件既慢又没意义（T67）
                    QMessageBox.information(self, tr("提示"), self._drive_root_text(roots))
                else:
                    QMessageBox.information(
                        self, tr("提示"), tr("选中的目录都已经在清单里了，没有可以添加的目录。")
                    )
            return
        self._begin_scan_add(keep)

    def _candidates(self, paths: list[str]) -> list[str]:
        """先按 `dirs.plan_add` 过一遍：已在清单里 / 落在已有目录内部 / 整个磁盘 → 不白扫一趟。"""
        existing = self._paths()
        skip = (dirs.ACTION_DUPLICATE, dirs.ACTION_CHILD, dirs.ACTION_DRIVE_ROOT)
        keep: list[str] = []
        for path in paths or []:
            if not path or not os.path.isdir(path):
                continue
            if dirs.plan_add(existing, path).action in skip:
                continue
            keep.append(path)
        return keep

    # ---------------- 先扫一遍再加
    def _begin_scan_add(self, paths: list[str]) -> None:
        """把这几个目录交给后台线程数一数，扫完才决定往不往清单里写。

        为什么要等扫完才写：空目录一旦进了 `config.json`，就只能靠用户自己再点
        「移除所选」清掉（用户提的问题：提示说"没找到文件"，目录却已经在列表里了）。
        线程在 `__init__` 里已经登记到 `ui_threads`（退出时统一停机，见 T44）。
        """
        paths = [p for p in (paths or []) if p]
        if not paths:
            return
        if self._scan_thread is not None and self._scan_thread.isRunning():
            QMessageBox.information(self, tr("提示"), tr("上一次扫描还没结束，稍等一下再试。"))
            return
        extra = ()
        box = getattr(self, "extended_audio", None)
        if self.which == "music" and box is not None and box.isChecked():
            extra = ffmpeg_support.extended_audio_exts()
        thread = DroppedDirScan(paths, self.which, self, extra_audio_exts=extra)
        thread.done.connect(self._scan_add_done)
        self._scan_thread = thread
        thread.start()

    def _scan_add_done(self, results) -> None:  # noqa: ANN001
        """扫完了：只把"真有音乐/图片"的目录写进清单，其余当场说明原因。"""
        self._scan_thread = None
        summary, keep = drop_scan_summary(results, self.which)
        kind = tr("音乐") if self.which == "music" else tr("图片")
        added = self.add_paths(keep, confirm_merge=True) if keep else []
        if not added:
            summary += "\n\n" + trf("这些目录里没有可播放的{kind}，一个都没加（清单没动）", kind=kind)
        elif len(added) < len(keep):
            summary += "\n\n" + trf("其中 {n} 个已在清单里，没有重复添加。", n=len(keep) - len(added))
        if not headless():
            QMessageBox.information(self, tr("扫描结果"), summary)

    def _checked_paths(self) -> list[str]:
        """清单里**勾着**的目录（只表示"参与扫描"，不是「移除所选」的作用对象）。"""
        out: list[str] = []
        for row in range(self._list.count()):
            item = self._list.item(row)
            if item.checkState() == Qt.Checked:
                out.append(item.data(Qt.UserRole))
        return out

    def checked_paths(self) -> list[str]:
        """清单里勾着的目录（只读视图；"收藏跟着目录走"的检查共用）。"""
        return self._checked_paths()

    def _selected_paths(self) -> list[str]:
        """列表里**高亮选中**的目录（「移除所选」按这个走，见 `_remove`）。

        多选由列表的 `ExtendedSelection` 提供：单选、Ctrl / Shift + 单击、
        按住鼠标拖动都可以；按行号排好，确认框和删除顺序与列表一致。
        """
        items = sorted(self._list.selectedItems(), key=self._list.row)
        return [item.data(Qt.UserRole) for item in items]

    def favorited_note(self, roots) -> str:
        """这几个目录里有多少条已经收藏（一句话，给确认框用；不改变任何状态，T109）。

        为什么不在这里删收藏：移出目录只是"不扫描了"，用户点的并不是"取消收藏"。
        真正要不要取消由保存时那个三选一的框决定（`SettingsDialog._ask_scope_choice`），
        而且只在他选了「移出并取消这些收藏」时才动 `favorites.json`。
        """
        tracks, images = self._favorited_counts(roots)
        if self.which == "music" and tracks:
            return trf(
                "其中 {count} 首已经收藏：移出后它们会暂时不显示（收藏记录保留，点「保存」时还可以选择一起取消）。",
                count=tracks,
            )
        if self.which == "image" and images:
            return trf(
                "其中 {count} 张已经收藏：移出后它们会暂时不显示（收藏记录保留，点「保存」时还可以选择一起取消）。",
                count=images,
            )
        return ""

    def _favorited_counts(self, roots) -> tuple[int, int]:
        """`roots` 里已收藏的（歌曲数, 图片数）—— 判据同 `_in_scope()`（`dirs.covers`）。"""
        store = self._favorites
        if store is None:
            return (0, 0)
        roots = list(roots or [])
        if not roots:
            return (0, 0)
        tracks = len(fav_store.paths_under(store.track_paths(), roots))
        images = len(fav_store.paths_under(store.image_paths(), roots))
        return (tracks, images)

    def _remove(self) -> None:
        """移除列表里**选中**的目录（支持多选，一次删掉）。

        两套状态分工（T64 / T137）：

        * 勾选（✓）= 这个目录参与扫描；
        * 高亮选中 = 「移除所选」的作用对象。

        列表开了 `ExtendedSelection`（单选 / Ctrl、Shift + 单击 / 拖动多选），
        用户看得到自己选了什么，再点「移除所选」才按选中的这几行删。一个都没选
        就明说一句，绝不猜用户想删哪一条。
        """
        targets = self._selected_paths()
        if not targets:
            QMessageBox.information(
                self,
                tr("移除目录"),
                tr(
                    "列表里还没有选中任何目录。\n先点一下要移除的目录"
                    "（按住 Ctrl / Shift 可多选，也可以拖动多选），再点「移除所选」。"
                ),
            )
            return
        if len(targets) == 1:
            question = trf("确定要移除这个目录吗？\n{path}", path=targets[0])
        else:
            question = trf(
                "确定要移除这 {count} 个目录吗？\n{paths}", count=len(targets), paths="\n".join(targets)
            )
        # 这些目录里已收藏的东西不会被这里删掉（点「保存」时才问），但用户有权在上钩之前
        # 就知道"移出之后收藏视图里会少 N 首"（T109）。
        note = self.favorited_note(targets)
        if note:
            question += "\n\n" + note
        ret = QMessageBox.question(self, tr("移除目录"), question)
        if ret != QMessageBox.Yes:
            return
        remaining = self._paths()
        for path in targets:
            remaining = dirs.plan_remove(remaining, path)
        self.cfg.set_paths(self.which, remaining)
        self.reload()
        self.changed.emit()

    def set_all_checked(self, checked: bool) -> int:
        """把所有目录一次勾上 / 取消（返回真正改变的条数）。

        只改**控件**状态，不写配置：和单个勾选框一样，点「保存」才通过
        `sync_states()` 落盘。这样"手滑点错了"还能直接点「取消」退回来，
        而不是已经写进 config.json 才发现勾没了。
        """
        changed = 0
        state = Qt.Checked if checked else Qt.Unchecked
        for row in range(self._list.count()):
            item = self._list.item(row)
            if item.checkState() != state:
                item.setCheckState(state)
                changed += 1
        if changed:
            self.changed.emit()
        return changed

    def sync_states(self) -> None:
        """把勾选状态写回配置。"""
        for row in range(self._list.count()):
            item = self._list.item(row)
            self.cfg.set_enabled(
                self.which, item.data(Qt.UserRole), item.checkState() == Qt.Checked
            )


class SettingsDialog(QDialog):
    """设置窗口。取消会回滚为打开前的配置。"""

    @staticmethod
    def _scroll_page(page: QWidget) -> QScrollArea:
        """把一页设置包进滚动区（T144）：内容再高也只会滚动，不会把底部按钮挤出屏幕。

        页面里的列表（`DirListEditor` 的 `QListWidget`）自己已经会滚；外层滚动区只在
        整页内容都放不下（小屏 / 歌词页那种长页）时才出现滚动条，不抢内层列表的滚轮。
        `widgetResizable=True` 是必需的：折行的 `QLabel` 要先知道实际宽度才算得出高度。
        """
        area = QScrollArea()
        area.setFrameShape(QFrame.NoFrame)
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        area.setWidget(page)
        return area

    def __init__(
        self, cfg: Config, parent=None, *, on_rescan=None, page: str = "", favorites=None,
        ffmpeg_running: bool = False, ffmpeg_message: str = "",
        on_ffmpeg_update=None, on_ffmpeg_cancel=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Symmix 设置")
        self.resize(680, 580)
        self._placed = False
        self.cfg = cfg
        self._on_rescan = on_rescan      # 「刷新设备」要真的重新枚举 PortAudio（T77）
        # 扩展音频组件（FFmpeg）的「重新下载 / 更新」与取消：由主窗口把后台任务接上，
        # 这个窗口只负责按钮状态 / 文案（下载线程不在界面层）。
        self._on_ffmpeg_update = on_ffmpeg_update
        self._on_ffmpeg_cancel = on_ffmpeg_cancel
        self._ffmpeg_running = bool(ffmpeg_running)
        self._ffmpeg_message = str(ffmpeg_message or "")
        self._start_page = page          # "favorites" = 直接停在「收藏目录」页（T100）
        # 收藏清单（可能为 None）：本窗口**只读**它来数"这个目录里有几条收藏"，
        # 真的要取消也只能来自用户在保存框里亲手选的那一下（T109）。
        self.favorites = favorites
        # 打开设置**不再**替用户删目录：拔了 U 盘 / 网络盘没连上时，目录只是"暂时不存在"，
        # 以前一进设置就把它从清单里抹掉，插回去还得重新添加一遍 —— 用户分不清
        # "我删的"和"程序删的"（T60）。现在清单原样保留，`DirListEditor.reload()`
        # 给不存在的目录标 ⚠，要不要删由用户自己点「移除所选」。
        self._backup = copy.deepcopy(cfg.data)

        # 打开这一刻"勾着的目录"快照：保存时跟控件现状一比，就知道哪些目录被移出清单 /
        # 取消勾选了（T109）。用 `(which, path_key)` 当键 —— Windows 路径不区分大小写。
        self._roots_before = self._enabled_roots()
        # 这次保存的结果，给主窗口拼回执用：
        #   unfavorited       真的取消掉的条数（歌曲, 图片）
        #   kept_out_of_scope 用户选了"收藏留着"、因此暂时不显示的条数（歌曲, 图片）
        #   dropped_dirs      这次移出清单（或取消勾选）的目录个数
        #   fav_error         写 favorites.json 失败的原因（空 = 没出错）
        self.unfavorited: tuple[int, int] = (0, 0)
        self.kept_out_of_scope: tuple[int, int] = (0, 0)
        self.dropped_dirs = 0
        self.fav_error = ""
        # 每个标签页的**内容根控件**（不含外层滚动区）：量最窄宽度 / 自然高度用（T144）
        self._page_contents: list[QWidget] = []
        self._content_width = SETTINGS_DIALOG_WIDTH
        self._content_height = SETTINGS_DIALOG_HEIGHT

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 12)
        root.setSpacing(12)

        tabs = QTabWidget()
        self.tabs = tabs

        # ---------------- 音乐目录
        music_page = QWidget()
        music_layout = QVBoxLayout(music_page)
        music_layout.setContentsMargins(10, 10, 10, 10)
        music_layout.setSpacing(10)
        self.music_editor = DirListEditor(cfg, "music", music_page, favorites=favorites)
        music_layout.addWidget(self.music_editor, 1)

        move_title = QLabel("移动文件")
        move_title.setObjectName("sectionTitle")
        music_layout.addWidget(move_title)
        self.move_options = MoveOptions(cfg, music_page)
        music_layout.addWidget(self.move_options)
        self._page_contents.append(music_page)
        tabs.addTab(self._scroll_page(music_page), "音乐目录")

        # ---------------- 图片目录
        image_page = QWidget()
        image_layout = QVBoxLayout(image_page)
        image_layout.setContentsMargins(10, 10, 10, 10)
        image_layout.setSpacing(10)
        self.image_editor = DirListEditor(cfg, "image", image_page, favorites=favorites)
        image_layout.addWidget(self.image_editor, 1)

        options = QHBoxLayout()
        options.setSpacing(8)
        # 范围写进标签（和「对比波形条数（1–10）」一个写法）：数字框能填多大，
        # 用户一眼就该看得见，不用上下点一顿才发现上界（T68）。
        # 括号里的数字必须和 config 里的 `IMAGE_INTERVAL_MIN/MAX` 一致（tests/test_settings_ranges.py 会抓）。
        options.addWidget(QLabel("切换间隔（1~60 秒）"))
        self.interval = DoubleSpinBox()
        self.interval.setRange(IMAGE_INTERVAL_MIN, IMAGE_INTERVAL_MAX)
        self.interval.setSingleStep(1.0)
        self.interval.setDecimals(0)
        self.interval.setSuffix(" 秒")
        self.interval.setValue(float(cfg.get("image_interval", 4.0)))
        options.addWidget(self.interval)
        options.addSpacing(14)
        # 「切换动画」→「切换模式」（T94）：这一项挑的是"换图时怎么换"，
        # 不是调速度 / 时长，"动画"两个字容易让人以为是"动画快慢"。
        options.addWidget(QLabel("切换模式"))
        self.transition = ComboBox()
        for key, label in TRANSITIONS:
            self.transition.addItem(label, key)
        index = self.transition.findData(cfg.get("image_transition", "fade"))
        self.transition.setCurrentIndex(max(0, index))
        options.addWidget(self.transition)
        options.addStretch(1)
        image_layout.addLayout(options)

        fit_row = QHBoxLayout()
        fit_row.setSpacing(8)
        fit_row.addWidget(QLabel("图片显示"))
        self.fit_combo = ComboBox()
        self.fit_combo.addItem("适应窗口（完整显示整张图）", "contain")
        self.fit_combo.addItem("填充窗口（铺满，多余裁切）", "cover")
        self.fit_combo.setCurrentIndex(
            max(0, self.fit_combo.findData(cfg.get("image_fit", "contain")))
        )
        fit_row.addWidget(self.fit_combo)
        fit_hint = QLabel("「适应」完整显示整张图（两侧留深色底，不裁切）")
        fit_hint.setObjectName("timeLabel")
        fit_row.addWidget(fit_hint)
        fit_row.addStretch(1)
        image_layout.addLayout(fit_row)

        # 缓存与预解码（用户要求"前后翻都缓存、且缓存张数可见可调"）：
        # 换图是主线程同步解码（1200 万像素约 40 ms），缓存得多就按下去即出；
        # 但每张位图 ≈ 窗口面积 × 4 字节（900×620 ≈ 2.2 MB），所以上限做成可调的 4~24。
        cache_row = QHBoxLayout()
        cache_row.setSpacing(8)
        cache_row.addWidget(QLabel("图片缓存张数（4~24 张）"))
        self.cache_spin = SpinBox()
        self.cache_spin.setRange(4, 24)          # 和 slideshow.set_cache_limit 的夹值一致
        self.cache_spin.setSingleStep(2)
        self.cache_spin.setToolTip("最多记住多少张已缩放好的图；每张约占 2~3 MB 内存")
        try:
            self.cache_spin.setValue(int(cfg.get("image_cache", 8)))
        except (TypeError, ValueError):
            self.cache_spin.setValue(8)
        cache_row.addWidget(self.cache_spin)
        cache_row.addSpacing(14)
        cache_row.addWidget(QLabel("提前解码"))
        self.prefetch_combo = ComboBox()
        self.prefetch_combo.addItem("关闭", 0)
        self.prefetch_combo.addItem("下一张", 1)
        self.prefetch_combo.addItem("下一张 + 上一张", 2)
        try:
            prefetch = int(cfg.get("image_prefetch", 2))
        except (TypeError, ValueError):
            prefetch = 2
        self.prefetch_combo.setCurrentIndex(max(0, self.prefetch_combo.findData(prefetch)))
        self.prefetch_combo.setToolTip(
            "每张显示好、静下来之后先把下一张（可选上一张）解码进缓存：按下按钮就是查表"
        )
        cache_row.addWidget(self.prefetch_combo)
        cache_row.addSpacing(12)
        cache_hint = QLabel("缓存越多翻页越顺，内存也越多；「提前解码」开着时翻页几乎无延迟")
        cache_hint.setObjectName("timeLabel")
        # 一律允许折行：中文这句原来没折行，把这一排顶到 844px、整页 864px（T144 续）。
        # 允许折行后最窄宽度只按最长单词算，窗口宽 900 时中文仍然是一行显示。
        cache_hint.setWordWrap(True)
        cache_row.addWidget(cache_hint, 1)
        image_layout.addLayout(cache_row)
        self._page_contents.append(image_page)
        tabs.addTab(self._scroll_page(image_page), "图片目录")


        # ---------------- 收藏目录（T99）
        fav_page = QWidget()
        fav_layout = QVBoxLayout(fav_page)
        fav_layout.setContentsMargins(16, 16, 16, 16)
        fav_layout.setSpacing(12)
        self.fav_options = FavDirsOptions(cfg, fav_page)
        fav_layout.addWidget(self.fav_options, 1)
        self._page_contents.append(fav_page)
        self.fav_page = self._scroll_page(fav_page)
        tabs.addTab(self.fav_page, "收藏目录")

        # ---------------- 歌词（T113）
        lyrics_page = QWidget()
        lyrics_layout = QVBoxLayout(lyrics_page)
        lyrics_layout.setContentsMargins(16, 16, 16, 16)
        lyrics_layout.setSpacing(12)
        lyrics_title = QLabel("歌词")
        lyrics_title.setObjectName("sectionTitle")
        self.lyrics_title = lyrics_title
        # 已收录统计放在「歌词」后面、用括号括起来（T137）：只占标题行同一排，
        # 不单独吃一行，也一眼能和标题对上。
        header_row = QHBoxLayout()
        header_row.setSpacing(4)
        header_row.addWidget(lyrics_title)
        self.lyrics_stats = QLabel("")
        self.lyrics_stats.setObjectName("timeLabel")
        self.lyrics_stats.setWordWrap(False)
        header_row.addWidget(self.lyrics_stats)
        header_row.addStretch(1)
        lyrics_layout.addLayout(header_row)

        # 只有**一颗**开关（T116）：用户原话"歌词开关其实就一个就够" ——
        # 打开 = 显示歌词面板 + 自动收录歌曲旁边的 / 内嵌的歌词 + 没有词就在本机自动识别，
        # 识别组件也在这一步自动下载。"露不露面板"和"要不要识别"本来就是一件事的两面，
        # 拆成两颗只会让人猜"我该勾哪个"（两个都勾、组件却没装时还是一片空白）。
        self.lyrics_enabled = CheckBox("开启歌词功能")
        self.lyrics_enabled.setChecked(bool(cfg.get("lyrics_enabled", False)))
        # 总开关说明合并成一句（T130 / T136 续）：原来「优先联网」和页面下方
        # 「打开后：显示歌词面板…」说的是同一件事，两行合并后省掉一行高度。
        enable_row = QHBoxLayout()
        enable_row.setSpacing(10)
        enable_row.addWidget(self.lyrics_enabled)
        self.lyrics_online_hint = QLabel(
            "打开后显示歌词面板：先找本地歌词（内嵌 → 歌曲旁边同名 .lrc / .srt / .txt → 参考目录），"
            "有多份会先让你选并记住；本地没有时，按设定等待后自动联网查 LRCLIB，"
            "再没有才本机识别（到 100% 后一次性显示）。也可以在歌词卡片点「重新生成」手动选择来源。"
        )
        self.lyrics_online_hint.setObjectName("timeLabel")
        self.lyrics_online_hint.setWordWrap(True)
        enable_row.addWidget(self.lyrics_online_hint, 1)
        lyrics_layout.addLayout(enable_row)

        # 下面所有选项都收进一个容器：总开关关掉时整块置灰（值原样保留，T130）。
        self.lyrics_options = QWidget(lyrics_page)
        options_layout = QVBoxLayout(self.lyrics_options)
        options_layout.setContentsMargins(0, 0, 0, 0)
        options_layout.setSpacing(12)
        lyrics_layout.addWidget(self.lyrics_options, 1)
        self.lyrics_enabled.toggled.connect(self._sync_lyrics_enabled)

        # 在线歌词源由程序内置、写死（T130）：不再给「联网源…」按钮，也不让用户增删。
        # 网址直接写出来，用户一眼知道查的是哪几家。
        self.lyrics_online_sources_label = QLabel("")
        self.lyrics_online_sources_label.setObjectName("timeLabel")
        self.lyrics_online_sources_label.setWordWrap(True)
        options_layout.addWidget(self.lyrics_online_sources_label)
        self._sync_online_sources_label()

        # 识别设备（T126）：只有 CPU 时下拉框就一项；检测到可用 NVIDIA 显卡时多一项
        # 「GPU（显卡型号）」，并在下面加一行说明（含安全策略拦截时自动退回 CPU）。
        # CPU 型号 / 核数 / 内存、其他显示适配器不再单独摆设，省出设置页高度。
        self._hardware_info = hardware.detect(refresh=True)
        gpus = list(self._hardware_info.get("gpus") or [])
        self._gpu_name = str(gpus[0].get("name") or "").strip() if gpus else ""
        device_row = QHBoxLayout()
        device_row.setSpacing(8)
        device_row.addWidget(QLabel("歌词识别设备"))
        self.lyrics_device = ComboBox()
        self.lyrics_device.addItem("CPU（默认）", hardware.DEVICE_CPU)
        if self._hardware_info.get("gpu_available"):
            gpu_label = trf("GPU（{name}）", name=self._gpu_name or tr("NVIDIA GPU"))
            self.lyrics_device.addItem(gpu_label, hardware.DEVICE_GPU)
        self.lyrics_device.setSizeAdjustPolicy(ComboBox.AdjustToContents)
        self.lyrics_device.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        saved_device = hardware.normalize_device(
            cfg.get("lyrics_device", LYRICS_DEVICE_DEFAULT)
        )
        index = self.lyrics_device.findData(saved_device)
        self.lyrics_device.setCurrentIndex(max(0, index))
        device_row.addWidget(self.lyrics_device)
        device_row.addStretch(1)
        options_layout.addLayout(device_row)

        self.lyrics_device_hint = QLabel("")
        self.lyrics_device_hint.setObjectName("timeLabel")
        self.lyrics_device_hint.setWordWrap(True)
        options_layout.addWidget(self.lyrics_device_hint)
        self.lyrics_device.currentIndexChanged.connect(self._sync_lyrics_device)

        # 中文简繁设置（T119 / T135）：只管**程序本机解析生成**的歌词；旁挂 .lrc /
        # 内嵌标签 / 参考目录 / 联网歌词一律按原文保存。默认简体，只留简体 / 繁体两档；
        # 保存设置不会批量重写已有歌词，单首需要转换走歌词卡片上的「繁简体转换」。
        script_row = QHBoxLayout()
        script_row.setSpacing(8)
        script_row.addWidget(QLabel("程序本地解析的中文简繁设置"))
        self.lyrics_script = ComboBox()
        for key, name in (
            (zhconv.SCRIPT_SIMPLIFIED, "简体中文（默认）"),
            (zhconv.SCRIPT_TRADITIONAL, "繁体中文"),
        ):
            self.lyrics_script.addItem(name, key)
        saved_script = zhconv.normalize_setting(cfg.get("lyrics_script", zhconv.SCRIPT_DEFAULT))
        index = self.lyrics_script.findData(saved_script)
        self.lyrics_script.setCurrentIndex(max(0, index))
        # 下拉框按自身选项的最长长度收窄（T130）：原来给了 stretch=1，整条横到页面右边，
        # 左边三个字、右边一大片空白。用 AdjustToContents 跟着字长走。
        self.lyrics_script.setSizeAdjustPolicy(ComboBox.AdjustToContents)
        self.lyrics_script.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        script_row.addWidget(self.lyrics_script, 0)
        script_row.addStretch(1)
        options_layout.addLayout(script_row)

        # 中文简繁设置的适用范围说明（T135 / T137）：统计放回标题行括号里，
        # 这里只留适用范围说明，不再和统计挤在同一段。
        self.lyrics_script_hint = QLabel(
            tr(
                "中文简繁设置只影响本程序本机解析生成的中文歌词；旁挂 .lrc、内嵌标签、"
                "参考目录和联网歌词按原文显示，不会被改写。单首需要转换时，点歌词卡片上的"
                "「繁简体转换」（保存为手改副本，原版保留）。"
            )
        )
        self.lyrics_script_hint.setObjectName("timeLabel")
        self.lyrics_script_hint.setWordWrap(True)
        options_layout.addWidget(self.lyrics_script_hint)

        # 并行识别进程数（T121）：切歌后旧任务继续在后台跑，新歌另开一路；
        # 1 路 = 排队等前面做完，5 路 = 每路约 2.3 GB 内存（默认 2）。
        parallel_row = QHBoxLayout()
        parallel_row.setSpacing(8)
        parallel_row.addWidget(QLabel("并行识别进程（1~5）"))
        self.lyrics_parallel = SpinBox()
        self.lyrics_parallel.setRange(LYRICS_PARALLEL_MIN, LYRICS_PARALLEL_MAX)
        self.lyrics_parallel.setValue(int(clamp_number(
            cfg.get("lyrics_parallel", LYRICS_PARALLEL_DEFAULT),
            low=LYRICS_PARALLEL_MIN, high=LYRICS_PARALLEL_MAX,
            fallback=LYRICS_PARALLEL_DEFAULT,
        )))
        parallel_row.addWidget(self.lyrics_parallel)
        parallel_row.addStretch(1)
        options_layout.addLayout(parallel_row)
        parallel_hint = QLabel(
            "同时最多识别几首（默认 2）：切歌后未完成的那首会在后台继续识别；"
            "每路约 2.3 GB 内存，机器内存不大就设 1（新歌排队等前面做完）。"
        )
        parallel_hint.setObjectName("timeLabel")
        parallel_hint.setWordWrap(True)
        options_layout.addWidget(parallel_hint)

        # 联网搜索并发上限（T152）：只查 LRCLIB、手动触发，并且每次请求之间有
        # 0.75 秒节流（遵守其约 90 次/分钟的公开指引）。这个并发只作兜底，默认 2。
        online_row = QHBoxLayout()
        online_row.setSpacing(8)
        online_row.addWidget(QLabel("同时联网查找歌曲数（1~5）"))
        self.lyrics_online_parallel = SpinBox()
        self.lyrics_online_parallel.setRange(
            LYRICS_ONLINE_PARALLEL_MIN, LYRICS_ONLINE_PARALLEL_MAX
        )
        self.lyrics_online_parallel.setValue(int(clamp_number(
            cfg.get("lyrics_online_parallel", LYRICS_ONLINE_PARALLEL_DEFAULT),
            low=LYRICS_ONLINE_PARALLEL_MIN,
            high=LYRICS_ONLINE_PARALLEL_MAX,
            fallback=LYRICS_ONLINE_PARALLEL_DEFAULT,
        )))
        online_row.addWidget(self.lyrics_online_parallel)
        online_row.addStretch(1)
        options_layout.addLayout(online_row)
        online_hint = QLabel(
            "同时最多联网查几首（默认 2）：联网只查 LRCLIB 公开 API，本地没有歌词时在自动获取等待后"
            "自动查询，也可以在「重新生成」里手动选择；每次请求之间会自动间隔约 0.75 秒"
            "（全局限流，不因并发数调大而变快），遇到 429 / 503 会按 Retry-After 退避重试。"
            "不要把这个数调大 —— 公共 API 的频率限制要由客户端自己守。"
        )
        online_hint.setObjectName("timeLabel")
        online_hint.setWordWrap(True)
        options_layout.addWidget(online_hint)

        # 开唱后再自动识别的等待秒数（10~30，默认 15）：没歌词的歌先显示倒计时提示，
        # 按实际播放时间累计满才起识别；暂停冻结、切歌 / 停止清零。
        start_row = QHBoxLayout()
        start_row.setSpacing(8)
        start_row.addWidget(QLabel("自动获取歌词等待（10~30 秒）"))
        self.lyrics_start_delay = SpinBox()
        self.lyrics_start_delay.setRange(LYRICS_START_DELAY_MIN, LYRICS_START_DELAY_MAX)
        self.lyrics_start_delay.setValue(int(clamp_number(
            cfg.get("lyrics_start_delay", LYRICS_START_DELAY),
            low=LYRICS_START_DELAY_MIN,
            high=LYRICS_START_DELAY_MAX,
            fallback=LYRICS_START_DELAY,
        )))
        start_row.addWidget(self.lyrics_start_delay)
        start_row.addStretch(1)
        options_layout.addLayout(start_row)
        start_hint = QLabel(
            "没歌词的歌不会切过去就立刻联网或识别：按实际播放时间累计满这个秒数后才开始"
            "（暂停冻结、切歌或停止重新计时）。本地没有歌词时先自动联网查 LRCLIB，"
            "没有结果再本机识别；本地有多份时到点让你选择用哪一份（不会自动挑）。"
            "已经有歌词、纯音乐、失败到上限的歌不用等；手动点「重新生成」立即开始。"
        )
        start_hint.setObjectName("timeLabel")
        start_hint.setWordWrap(True)
        options_layout.addWidget(start_hint)

        # 行尾图标图例（完整文字版）：主窗口歌词卡片顶部只有一条精简图例，
        # 这里把七种图标的含义写全，用户不用猜形状。
        legend_hint = QLabel(
            "播放列表行尾歌词状态图标的含义：文档 = 外部歌词（旁边 .lrc / 参考目录 / 内嵌）；"
            "竖条波形 = 程序本机识别生成；文档+铅笔 = 你手改过的副本；"
            "音符加斜杠 = 纯音乐；圆圈感叹号 = 识别失败；开口圆环 = 正在识别；沙漏 = 排队等待。"
        )
        legend_hint.setObjectName("timeLabel")
        legend_hint.setWordWrap(True)
        options_layout.addWidget(legend_hint)

        # 多语言说明（T122 续）：只在这里和 README「已知限制」说清楚，不弹框、
        # 不在播放流程里时不时打断用户。模型本身是多语言的，但中英文之外没做过
        # 大面积实测，用户应该在做决定之前看到这一句。
        lang_hint = QLabel(
            "语言说明：本机识别以中文、英文实测为主；日文、韩文等其他语言由模型自行判断，"
            "尚未逐一验证。"
        )
        lang_hint.setObjectName("timeLabel")
        lang_hint.setWordWrap(True)
        options_layout.addWidget(lang_hint)

        # 组件状态**只读一行**：不再给「下载识别组件…」按钮（T116）——
        # 开关一打开就自动下，用户没必要再点第二颗按钮、也不需要先弄懂"组件"是什么。
        self.lyrics_component = QLabel("")
        self.lyrics_component.setObjectName("timeLabel")
        self.lyrics_component.setWordWrap(True)
        options_layout.addWidget(self.lyrics_component)
        self._sync_lyrics_device()

        lyrics_root_row = QHBoxLayout()
        lyrics_root_row.setSpacing(8)
        lyrics_root_row.addWidget(QLabel("程序生成的歌词目录（可选）"))
        self.lyrics_root = QLineEdit(str(cfg.get("lyrics_root", "") or ""))
        self.lyrics_root.setPlaceholderText("留空 = 程序目录下 data/lyrics")
        lyrics_root_row.addWidget(self.lyrics_root, 1)
        self.btn_lyrics_root = QPushButton("选择…")
        self.btn_lyrics_root.clicked.connect(self._pick_lyrics_root)
        lyrics_root_row.addWidget(self.btn_lyrics_root)
        options_layout.addLayout(lyrics_root_row)
        # 统计要等 `lyrics_root` 控件建好之后再读（这里才是实际歌词目录）；
        # 原来放在标题处提前调用，`self.lyrics_root` 还不存在，异常被吞掉后永远显示 0。
        self._refresh_lyrics_stats()

        lyrics_ref_row = QHBoxLayout()
        lyrics_ref_row.setSpacing(8)
        lyrics_ref_row.addWidget(QLabel("用户指定的参考歌词目录（可选）"))
        self.lyrics_ref_root = QLineEdit(str(cfg.get("lyrics_ref_root", "") or ""))
        self.lyrics_ref_root.setPlaceholderText("留空 = 不查找参考歌词")
        lyrics_ref_row.addWidget(self.lyrics_ref_root, 1)
        self.btn_lyrics_ref_root = QPushButton("选择…")
        self.btn_lyrics_ref_root.clicked.connect(self._pick_lyrics_ref_root)
        lyrics_ref_row.addWidget(self.btn_lyrics_ref_root)
        options_layout.addLayout(lyrics_ref_row)

        lyrics_hint = QLabel(
            "程序生成的歌词只写进上面那个目录；音乐 / 图片目录始终保持只读。"
            "歌曲旁边有同名 .lrc / .srt / .txt，或者音频里带内嵌歌词，都会自动收录一份。"
            "下面的参考歌词目录只读：程序按歌名 / 文件名去里面找 .lrc / .srt / .txt（含子目录）。"
        )
        lyrics_hint.setObjectName("timeLabel")
        lyrics_hint.setWordWrap(True)
        options_layout.addWidget(lyrics_hint)

        options_layout.addStretch(1)
        self._sync_lyrics_enabled()
        self._page_contents.append(lyrics_page)
        self.lyrics_page = self._scroll_page(lyrics_page)
        tabs.addTab(self.lyrics_page, "歌词")



        # ---------------- 播放与显示
        play_page = QWidget()
        play_layout = QVBoxLayout(play_page)
        play_layout.setContentsMargins(16, 16, 16, 16)
        play_layout.setSpacing(14)

        audio_title = QLabel("音频输出")
        audio_title.setObjectName("sectionTitle")
        play_layout.addWidget(audio_title)
        self.audio = AudioOptions(cfg, play_page, on_rescan=self._on_rescan)
        play_layout.addWidget(self.audio)

        # 「默认播放模式」→「播放模式」+ 默认那一项自己带「（默认）」后缀（T94）：
        # 标签里写"默认"、选项里不标，用户得先在选项里猜"哪个是默认"；
        # 现在标签只说"这是什么"，默认值标在选项上（`config.DEFAULTS["play_mode"]`，
        # 就是随机播放；哪天默认换了这里跟着变，不许两边各写一份）。
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("播放模式"))
        self.mode_combo = ComboBox()
        for key in MODE_ORDER:
            label = MODE_LABELS[key]
            if key == DEFAULTS.get("play_mode", MODE_SHUFFLE):
                label += DEFAULT_SUFFIX
            self.mode_combo.addItem(label, key)
        self.mode_combo.setCurrentIndex(max(0, self.mode_combo.findData(cfg.get("play_mode"))))
        mode_row.addWidget(self.mode_combo)
        mode_row.addStretch(1)
        play_layout.addLayout(mode_row)

        viz_row = QHBoxLayout()
        viz_row.addWidget(QLabel("可视化"))
        self.viz_combo = ComboBox()
        self.viz_combo.addItem("A · 实时波形（示波器）", "scope")
        # 默认是 B（频谱，向 Winamp 致敬，T71）：后缀写在原来那个括号里
        # （「（Winamp，默认）」），比末尾再叠一个「（默认）」好读。
        self.viz_combo.addItem("B · 频谱柱（Winamp，默认）", "spectrum")
        self.viz_combo.setCurrentIndex(max(0, self.viz_combo.findData(cfg.get("viz_mode"))))
        viz_row.addWidget(self.viz_combo)
        viz_row.addStretch(1)
        play_layout.addLayout(viz_row)

        # 「对比」同屏几条波形：2 = 1 播 + 1 比，5 = 1 播 + 4 比（默认 2，范围 2~5，T155）。
        # **下限是 2 不是 1**（用户定的）：只留 1 条时屏幕上没有"可比的第二首"，
        # 可界面仍会切成对比模式那套较小的行高，看着像"对比开了却没生效"。
        rows_row = QHBoxLayout()
        rows_row.addWidget(QLabel("对比波形条数（2~5）"))
        self.rows_spin = SpinBox()
        self.rows_spin.setRange(COMPARE_ROWS_MIN, COMPARE_ROWS_MAX)
        self.rows_spin.setValue(int(cfg.get("compare_rows", COMPARE_ROWS_DEFAULT)))
        self.rows_spin.setToolTip(
            "只有打开「对比」时才有用：2 条＝正在播放 + 1 首待比较，5 条＝正在播放 + 4 首待比较。"
        )
        rows_row.addWidget(self.rows_spin)
        rows_hint = QLabel(
            "只有打开「对比」时才有用：2 条＝正在播放 + 1 首待比较，5 条＝正在播放 + 4 首待比较。"
        )
        rows_hint.setObjectName("timeLabel")
        # 这句在英文下比中文长一倍，和左侧下拉框 / 数字框同排时必须允许折行，
        # 否则 `minimumSizeHint()` 会把整个设置窗口顶宽（T84）。
        rows_hint.setWordWrap(True)
        rows_row.addWidget(rows_hint, 1)
        play_layout.addLayout(rows_row)

        # 波形配色：上下两块各选一个预设（动态波形 = 上面那块示波器/频谱，
        # 整曲波形 = 下面那条进度波形，连「对比」面板的那一摞一起）。
        # 下拉框是 `ColorCombo`：每一项右边直接画一块颜色，名字和颜色对得上（T71）。
        color_row = QHBoxLayout()
        color_row.addWidget(QLabel("动态波形颜色"))
        self.color_wave = ColorCombo()
        fill_wave_colors(self.color_wave, cfg.get("viz_color_wave", theme.DEFAULT_WAVE_COLOR))
        color_row.addWidget(self.color_wave)
        color_row.addSpacing(16)
        color_row.addWidget(QLabel("整曲波形颜色"))
        self.color_bar = ColorCombo()
        fill_wave_colors(self.color_bar, cfg.get("viz_color_bar", theme.DEFAULT_BAR_COLOR))
        color_row.addWidget(self.color_bar)
        color_row.addStretch(1)
        self.color_wave.currentIndexChanged.connect(self._sync_color_hint)
        self.color_bar.currentIndexChanged.connect(self._sync_color_hint)
        play_layout.addLayout(color_row)

        # 这串色号提示**单独占一行**（不跟两颗下拉框同排）：它是参考值（"动态 #2e8b57 ·
        # 整曲 #c08081"），英文里那两颗下拉框各自要 222px（第一项「Random (default)」比较长）、
        # 两个标签再加 240 + 252，同排时这一行天然要 1230px 上下 —— 1366 的笔记本屏
        # 会被顶出去。单独一行之后窗口宽度由"最宽的那排"决定，这行随便折行都不会顶宽（T84）。
        self.color_hint = QLabel()
        self.color_hint.setObjectName("timeLabel")
        self.color_hint.setWordWrap(False)
        hint_row = QHBoxLayout()
        hint_row.addWidget(self.color_hint, 1)
        play_layout.addLayout(hint_row)

        # 界面强调色：播放键、音量条已播部分、勾选框、列表选中底纹都是它。
        # 和波形配色共用一份预设色板（同一套护眼区间），但**单独保存**：
        # 有人喜欢波形用紫色、按钮保持绿色。
        # **它也能选「随机（默认）」**（用户定的，三颗一律）：代价是每换一次都要整窗重套
        # 一遍 QSS（~4 ms，见 T72），所以间隔默认 8 秒、下限 1 秒由用户自己拿捏。
        accent_row = QHBoxLayout()
        accent_row.addWidget(QLabel("界面强调色（播放键 / 音量条）"))
        self.color_accent = ColorCombo()
        fill_wave_colors(self.color_accent, cfg.get("ui_accent", theme.DEFAULT_UI_ACCENT))
        accent_row.addWidget(self.color_accent)
        self.accent_hint = QLabel()
        self.accent_hint.setObjectName("timeLabel")
        self.accent_hint.setWordWrap(True)      # 同 color_hint：英文那句会把整行顶宽
        accent_row.addSpacing(12)
        accent_row.addWidget(self.accent_hint, 1)
        self.color_accent.currentIndexChanged.connect(self._sync_color_hint)
        play_layout.addLayout(accent_row)

        # 「随机」换色的间隔（T83）：只要**任意一颗**配色下拉框选了「随机」就生效，
        # 所以一颗都没选时把这一行灰掉 —— 摆着一个能填的数字框却什么也不影响更让人困惑。
        # 位置在强调色**下面**（用户定的行序，先选颜色、再调多久换一次）。
        # 范围写进标签，和 config 的 `WAVE_RANDOM_MIN/MAX` 一致（tests/test_settings_ranges.py 会抓）。
        random_row = QHBoxLayout()
        random_row.addWidget(QLabel("随机换色间隔（1~60 秒）"))
        self.random_spin = SpinBox()
        self.random_spin.setRange(int(WAVE_RANDOM_MIN), int(WAVE_RANDOM_MAX))
        # 步长 1：下限就是 1 秒，用户要能一格一格试 "1 秒换一个色" 是什么样。
        self.random_spin.setSingleStep(1)
        self.random_spin.setSuffix(" 秒")
        try:
            random_seconds = float(cfg.get("viz_random_seconds", WAVE_RANDOM_SECONDS))
        except (TypeError, ValueError):
            random_seconds = WAVE_RANDOM_SECONDS
        # setValue 自己会夹进 1~60：手改 config.json 写个 0 / 9999 也不会让波形疯换或再也不换
        self.random_spin.setValue(int(round(random_seconds)))
        random_row.addWidget(self.random_spin)
        self.random_hint = QLabel("选了「随机」才生效：到点自动换一个预设，抽到哪个不记进配置")
        self.random_hint.setObjectName("timeLabel")
        self.random_hint.setWordWrap(True)      # 英文那句比中文长一倍，不换行会把整个窗口顶宽
        random_row.addSpacing(12)
        random_row.addWidget(self.random_hint, 1)
        play_layout.addLayout(random_row)
        self.color_wave.currentIndexChanged.connect(self._sync_random_enabled)
        self.color_bar.currentIndexChanged.connect(self._sync_random_enabled)
        self.color_accent.currentIndexChanged.connect(self._sync_random_enabled)
        self._sync_random_enabled()

        # 界面主题：暗色（默认，原来的样子）/ 亮色（白底）。只给两套、不给自由配色 ——
        # 波形色是按深色底调的，亮色主题下 `theme.wave_preset()` 会按同一色相自动
        # 压暗到对比度 ≥ 3:1，所以"白底 + 浅黄波形"这种看不见的组合不会出现。
        theme_row = QHBoxLayout()
        theme_row.addWidget(QLabel("界面主题"))
        self.theme_combo = ComboBox()
        for key in theme.THEME_ORDER:
            self.theme_combo.addItem(theme.mode_label(key), key)
        self.theme_combo.setCurrentIndex(
            max(0, self.theme_combo.findData(theme.normalize_mode(cfg.get("ui_theme", theme.DEFAULT_THEME))))
        )
        theme_row.addWidget(self.theme_combo)
        theme_row.addSpacing(12)
        theme_hint = QLabel("亮色适合白天或投屏；波形会自动加深，保证看得清")
        theme_hint.setObjectName("timeLabel")
        theme_row.addWidget(theme_hint, 1)
        play_layout.addLayout(theme_row)
        # 主题一换，配色下拉框右边那些色块要跟着换（亮色下预设会被压暗一档）——
        # 否则用户在这个窗口里看到的方块和保存后屏幕上的颜色不是一个（T71）。
        self.theme_combo.currentIndexChanged.connect(self._sync_preset_mode)
        self._sync_preset_mode()
        self._sync_color_hint()

        # 左下角状态栏回执停留多久（秒），范围 6~60 —— **不给 0**：
        # "一直显示到下一个操作"等于把这行永远钉在屏幕上，用户设一次就再也收不回去。
        # 出错类提示本来就不受这个值影响（程序自己用 `set_status(..., seconds=0)` 钉住），
        # 所以放心调短；上界也只到 60（用户反馈：能停两分钟就等于常驻，T68）。
        status_row = QHBoxLayout()
        status_row.addWidget(QLabel("状态栏提示停留时间（6~60 秒）"))
        self.status_spin = SpinBox()
        self.status_spin.setRange(int(STATUS_SECONDS_MIN), int(STATUS_SECONDS_MAX))
        # 默认 10 秒是"正好读完一句回执"的长度（回执可能折成两行），步长 1 让用户能一格一格试着调。
        self.status_spin.setSingleStep(1)
        self.status_spin.setSuffix(" 秒")
        try:
            seconds = float(cfg.get("status_seconds", STATUS_SECONDS))
        except (TypeError, ValueError):
            seconds = STATUS_SECONDS
        # setValue 会自己夹进 6~60：手改过 config.json 写个 0 / 999 也不会让提示收不回去
        self.status_spin.setValue(int(round(seconds)))
        status_row.addWidget(self.status_spin)
        status_row.addSpacing(12)
        status_hint = QLabel("扫描结果 / 删除 / 移动这类回执到点自动收起；出错提示不受这个值影响")
        status_hint.setObjectName("timeLabel")
        status_row.addWidget(status_hint, 1)
        play_layout.addLayout(status_row)

        # 长音频闸门：整曲解码进内存，所以"能放多长"由内存决定（约 10.6 MB/分钟）。
        # 两个上限取小者：分钟数直观，内存上限才是真约束。
        # 分成两行（T144 续）：英文标签 + 数字框并排时最小宽度 920px，加上边距整页 952px，
        # 会把设置窗口在 1597×839 / 150% 的屏幕上一路撑到屏幕右边；拆开后两行各自不到 470px。
        long_row = QHBoxLayout()
        long_row.addWidget(QLabel("单曲时长上限（60~600 分钟）"))
        self.long_spin = SpinBox()
        self.long_spin.setRange(TRACK_MINUTES_MIN, TRACK_MINUTES_MAX)
        self.long_spin.setSingleStep(5)
        self.long_spin.setSuffix(" 分钟")
        try:
            self.long_spin.setValue(int(cfg.get("max_track_minutes", 180)))
        except (TypeError, ValueError):
            self.long_spin.setValue(180)
        long_row.addWidget(self.long_spin)
        long_row.addStretch(1)
        play_layout.addLayout(long_row)

        mem_row = QHBoxLayout()
        mem_row.addWidget(QLabel("内存上限（256~4096 MB）"))
        self.mem_spin = SpinBox()
        self.mem_spin.setRange(TRACK_MEMORY_MIN, TRACK_MEMORY_MAX)
        self.mem_spin.setSingleStep(256)
        self.mem_spin.setSuffix(" MB")
        try:
            self.mem_spin.setValue(int(cfg.get("max_track_memory_mb", 2048)))
        except (TypeError, ValueError):
            self.mem_spin.setValue(2048)
        mem_row.addWidget(self.mem_spin)
        mem_row.addStretch(1)
        play_layout.addLayout(mem_row)

        # 这两种界限的说明**单独占一行**：挤在两个数字框右边只剩 78px，
        # `wordWrap` 会把它折成四行、最后一截压到下面「提示」那行上（截图里一眼能看出来）。
        # 说法必须两种界限分开（用户提的）：「超过一半」会被读成"在上限基础上再多一半"，
        # 而程序实际做的是 ① 达到上限一半以上 → 只在标题旁提示占用（照常播放）；
        # ② 超过上限 → 不播放、自动跳下一首（T67）。
        self.long_hint = QLabel(
            "两个上限取小者；达到上限的一半以上就在标题旁提示占用（只提示，照常播放），"
            "超过上限则不播放、自动跳下一首"
        )
        self.long_hint.setObjectName("timeLabel")
        self.long_hint.setWordWrap(True)
        play_layout.addWidget(self.long_hint)

        # 可选扩展音频格式（m4a / aac / wma / ape 等）：默认关，打开后自动下载 FFmpeg。
        self.extended_audio = CheckBox("启用扩展音频格式（m4a / aac / wma / ape 等，需下载 FFmpeg）")
        self.extended_audio.setChecked(bool(cfg.get("extended_audio_enabled", False)))
        play_layout.addWidget(self.extended_audio)
        self.extended_audio_hint = QLabel("")
        self.extended_audio_hint.setObjectName("timeLabel")
        self.extended_audio_hint.setWordWrap(True)
        play_layout.addWidget(self.extended_audio_hint)
        ffmpeg_row = QHBoxLayout()
        self.extended_audio_ffmpeg_btn = QPushButton("重新下载 / 更新 FFmpeg…")
        self.extended_audio_ffmpeg_btn.setToolTip(
            "重新下载并校验 FFmpeg（SHA-256 与版本号）；校验通过后才替换现有组件"
        )
        self.extended_audio_ffmpeg_btn.clicked.connect(self._on_extended_audio_button)
        ffmpeg_row.addWidget(self.extended_audio_ffmpeg_btn)
        self.extended_audio_ffmpeg_status = QLabel("")
        self.extended_audio_ffmpeg_status.setObjectName("timeLabel")
        self.extended_audio_ffmpeg_status.setWordWrap(True)
        ffmpeg_row.addWidget(self.extended_audio_ffmpeg_status, 1)
        play_layout.addLayout(ffmpeg_row)
        self.extended_audio.toggled.connect(self._sync_extended_audio_hint)
        self._sync_extended_audio_hint()

        tip = QLabel(
            "提示：主界面底部的模式按钮可以随时切换 随机 / 顺序 / 列表循环 / 单曲循环 / 单曲播放；\n"
            "可视化右上角的小按钮可以在 A（波形）和 B（频谱）之间切换。"
        )
        tip.setObjectName("timeLabel")
        tip.setWordWrap(True)
        play_layout.addWidget(tip)
        play_layout.addStretch(1)
        self._page_contents.append(play_page)
        tabs.addTab(self._scroll_page(play_page), "播放与显示")

        root.addWidget(tabs, 1)

        buttons = QHBoxLayout()
        # 「恢复默认」靠左、常规操作靠右：它是个"会把上面全改一遍"的按钮，
        # 和「取消 / 保存」挤在一起太容易点错（同类操作在图片墙底部也是这个排法）。
        reset = QPushButton("恢复默认")
        reset.setToolTip("把所有选项恢复为默认值；所有目录路径不受影响（点「保存」后生效）")
        reset.clicked.connect(lambda: self.reset_to_defaults())
        self.btn_reset = reset
        buttons.addWidget(reset)
        self.reset_hint = QLabel("")
        self.reset_hint.setObjectName("timeLabel")
        self.reset_hint.setVisible(False)
        buttons.addSpacing(10)
        buttons.addWidget(self.reset_hint, 1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        self.btn_cancel = cancel
        save = QPushButton("保存")
        save.setObjectName("accent")
        save.clicked.connect(self._save)
        self.btn_save = save
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        root.addLayout(buttons)

        # 静态文字一起过一遍语言表：设置窗口是“每次打开重建”的，
        # 所以在这里就地翻译一次就够，不用维护 retranslate。
        i18n.localize(self)

        # 从「物化收藏」跳进来（T100）：直接停在「收藏目录」页，光标落在第一个输入框上 ——
        # 用户点了「去设置…」就该看见那两个要填的框，不用自己在标签里找。
        if self._start_page == "favorites":
            self.tabs.setCurrentWidget(self.fav_page)
            self.fav_options.music_edit.setFocus()

        # 提示类文字（objectName = timeLabel）允许折行：英文句子常常比中文长一倍，
        # 不换行就会把整个对话框顶到 1900px 宽（比 1366 的笔记本屏还宽，右边的「保存」看不见）。
        # 这一步必须**在本地化之后**、按实际宽度判（>560px 才折）：中文那几句都短，
        # 保持一行显示、对话框宽度不动；短提示（「动态 #2ecc71 · 整曲 #c491d8」）也不会被拆行。
        for hint in self.findChildren(QLabel):
            if hint.objectName() == "timeLabel" and hint.sizeHint().width() > 560:
                hint.setWordWrap(True)

    # ------------------------------------------------------------ 窗口位置
    def _measure_content(self) -> None:
        """量所有页面内容的最窄宽 / 自然高（T144）。

        必须在**本地化 + 折行之后**、并且先让布局失效再激活：`QLabel.setText()`
        只是给布局排了一条 `LayoutRequest`，马上读 `minimumSizeHint()` 拿到的还是
        翻译前的旧缓存 —— 英文下会量成中文的 864px，窗口定窄 100 多像素、页面就
        横向滚了。``invalidate()`` + ``activate()`` 把缓存清掉按新文案重算一次。
        """
        for page in self._page_contents:
            layout = page.layout()
            if layout is not None:
                layout.invalidate()
                layout.activate()
        self._content_width = max(
            (p.minimumSizeHint().width() for p in self._page_contents), default=0
        ) + SETTINGS_DIALOG_CHROME_W
        self._content_height = max(
            (p.sizeHint().height() for p in self._page_contents), default=0
        )

    def _fit_to_screen(self) -> None:
        """按当前屏幕可用区域定成固定尺寸，并把位置夹进屏幕（T144）。

        为什么固定大小：设置窗口不是给人反复拖拽调整的工作区，拖小了内容挤成一团、
        拖大了底部「保存」反而被屏幕裁掉；按屏幕一次算准更省事。内容再高都只在
        标签页里滚动，底部那排按钮永远留在窗口内（不变量：按钮所在行不参与滚动）。
        """
        self._measure_content()
        avail_w, avail_h = screen_available_size(self)
        width, height = settings_dialog_size(
            self._content_width, self._content_height, avail_w, avail_h
        )
        self.setFixedSize(width, height)
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            rect = screen.availableGeometry()
            x, y = settings_dialog_position(
                self.x(), self.y(), width, height, self.fontMetrics().height(),
                rect.left(), rect.top(), rect.width(), rect.height(),
            )
            self.move(x, y)

    def showEvent(self, event) -> None:  # noqa: ANN001
        """首次显示时定好固定尺寸，并把位置往上提两行半字、夹进屏幕可用区域。"""
        if not self._placed:
            self._placed = True
            self._fit_to_screen()
        super().showEvent(event)

    def _sync_preset_mode(self, *_) -> None:  # noqa: ANN002
        """配色下拉框的色块按「本窗口里选中的主题」算，而不是按保存前的旧主题。

        亮色主题下 `theme.wave_preset()` 会把预设压暗一档（保证白底看得清），
        所以色块必须跟着这个下拉框走，用户选「亮色」当场就能看到"实际会画成什么样"。
        """
        mode = self.theme_combo.currentData() or theme.DEFAULT_THEME
        for box in (self.color_wave, self.color_bar, self.color_accent):
            box.set_preset_mode(mode)
        # 色号提示跟着色块走：主题一换，右边那串 #rrggbb 也要是新主题下的值
        self._sync_color_hint()

    def _sync_color_hint(self, *_) -> None:  # noqa: ANN002
        """把当前选中的几个预设的色值显示出来（参考用，方便对照截图 / 对色号）。

        取的是**下拉框里那块色块的颜色**（`chip_color()`），所以和右边看到的方块、
        以及亮色主题下压暗一档的实际值完全一致。选了「随机」时没有固定色号可写，
        这里写一句「随机」—— 显示 `random` 或留空都只会让人以为设置坏了。
        """
        self.color_hint.setText(
            trf(
                "动态 {wave} · 整曲 {bar}",
                wave=self._color_text(self.color_wave),
                bar=self._color_text(self.color_bar),
            )
        )
        self.accent_hint.setText(
            trf("界面 {accent}", accent=self._color_text(self.color_accent))
        )

    @staticmethod
    def _color_text(box: ColorCombo) -> str:
        """下拉框当前值是色号就显示色号，是「随机」就显示「随机」。

        这里只写「随机」、不写下拉框里那串「随机（默认）」：这行是右上角的**参考值**
        （"动态 #2ecc71 · 整曲 #c491d8"），每个位置都跟一句"（默认）"只是噪音。
        """
        value = str(box.chip_color() or "")
        return tr("随机") if value == theme.RANDOM_PRESET else value

    def _sync_random_enabled(self, *_) -> None:  # noqa: ANN002
        """没选「随机」时把间隔那一行灰掉（选上就可用），免得用户对着一个没用的数字框发愣。

        三颗下拉框都算：任意一颗选了「随机」，间隔就是有意义的（强调色换了也要按它计时）。
        """
        on = any(
            str(box.currentData() or "") == theme.RANDOM_PRESET
            for box in (self.color_wave, self.color_bar, self.color_accent)
        )
        self.random_spin.setEnabled(on)
        self.random_hint.setEnabled(on)

    def _select_preset(self, combo, name) -> None:  # noqa: ANN001
        """按预设名选中下拉框里那一项（名字认不出就退回第一项，别让下拉框停在别人身上）。"""
        index = combo.findData(name)
        combo.setCurrentIndex(max(0, index))

    def reset_to_defaults(self, *, confirm: bool = True) -> bool:
        """把所有**选项**拉回出厂默认值，返回 True = 真的重置了。

        为什么只做在界面里：一点就写进 config.json 太凶 —— 用户可能只是想
        "先看看默认是什么样"。这里只改控件，仍然要点「保存」才生效（和改其它项一致）。

        **所有目录路径都不动**：音乐 / 图片目录清单、移动目录、收藏目录、
        歌词目录与参考歌词目录都是用户选过的资料，不是"设置值"；一键恢复默认
        把它们清空，是没人敢再点的按钮。只改数字 / 颜色 / 开关这类选项。
        """
        if confirm and not headless():
            ret = QMessageBox.question(
                self,
                tr("恢复默认设置"),
                tr("把所有选项恢复为默认值？\n\n"
                   "所有目录路径（音乐 / 图片清单、移动目录、收藏目录、歌词目录）不受影响。\n"
                   "点「保存」后才会生效。"),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if ret != QMessageBox.Yes:
                return False
        d = DEFAULTS
        # 注意：这里**不碰**任何目录路径输入框（move_dir / favorites_* / lyrics_*）。
        # 只恢复开关与数字 / 颜色选项；目录路径是用户资料，同音乐 / 图片目录清单（T122 续）。
        self.move_options.check.setChecked(bool(d.get("move_enabled", False)))
        self.interval.setValue(float(d.get("image_interval", 4.0)))
        self.transition.setCurrentIndex(
            max(0, self.transition.findData(d.get("image_transition", "random")))
        )
        self.fit_combo.setCurrentIndex(max(0, self.fit_combo.findData(d.get("image_fit", "contain"))))
        self.cache_spin.setValue(int(d.get("image_cache", 8)))
        self.prefetch_combo.setCurrentIndex(
            max(0, self.prefetch_combo.findData(int(d.get("image_prefetch", 2))))
        )
        self.audio.reset_to(str(d.get("audio_device", "") or ""))
        self.mode_combo.setCurrentIndex(max(0, self.mode_combo.findData(d.get("play_mode", "shuffle"))))
        self.viz_combo.setCurrentIndex(max(0, self.viz_combo.findData(d.get("viz_mode", "spectrum"))))
        self._select_preset(self.color_wave, d.get("viz_color_wave"))
        self._select_preset(self.color_bar, d.get("viz_color_bar"))
        self._select_preset(self.color_accent, d.get("ui_accent"))
        self.random_spin.setValue(int(round(float(d.get("viz_random_seconds", WAVE_RANDOM_SECONDS)))))
        self.theme_combo.setCurrentIndex(
            max(0, self.theme_combo.findData(theme.normalize_mode(d.get("ui_theme", theme.DEFAULT_THEME))))
        )
        self.rows_spin.setValue(int(d.get("compare_rows", COMPARE_ROWS_DEFAULT)))
        self.status_spin.setValue(int(round(float(d.get("status_seconds", STATUS_SECONDS)))))
        self.long_spin.setValue(int(d.get("max_track_minutes", 180)))
        self.mem_spin.setValue(int(d.get("max_track_memory_mb", 2048)))
        self.extended_audio.setChecked(bool(d.get("extended_audio_enabled", False)))
        # 歌词那几项也要回到默认（T119）：少了这一块，「恢复默认」之后字形还留着上一轮的
        # 繁体，用户以为复位没生效。
        self.lyrics_enabled.setChecked(bool(d.get("lyrics_enabled", False)))
        self.lyrics_script.setCurrentIndex(
            max(0, self.lyrics_script.findData(zhconv.normalize_setting(
                d.get("lyrics_script", zhconv.SCRIPT_DEFAULT)
            )))
        )
        self.lyrics_parallel.setValue(int(clamp_number(
            d.get("lyrics_parallel", LYRICS_PARALLEL_DEFAULT),
            low=LYRICS_PARALLEL_MIN, high=LYRICS_PARALLEL_MAX,
            fallback=LYRICS_PARALLEL_DEFAULT,
        )))
        self.lyrics_online_parallel.setValue(int(clamp_number(
            d.get("lyrics_online_parallel", LYRICS_ONLINE_PARALLEL_DEFAULT),
            low=LYRICS_ONLINE_PARALLEL_MIN, high=LYRICS_ONLINE_PARALLEL_MAX,
            fallback=LYRICS_ONLINE_PARALLEL_DEFAULT,
        )))
        self.lyrics_start_delay.setValue(int(clamp_number(
            d.get("lyrics_start_delay", LYRICS_START_DELAY),
            low=LYRICS_START_DELAY_MIN, high=LYRICS_START_DELAY_MAX,
            fallback=LYRICS_START_DELAY,
        )))
        device = hardware.normalize_device(d.get("lyrics_device", LYRICS_DEVICE_DEFAULT))
        self.lyrics_device.setCurrentIndex(max(0, self.lyrics_device.findData(device)))
        self._sync_preset_mode()
        self._sync_color_hint()
        self._sync_random_enabled()
        # 说清楚"按了什么、还要做什么、什么没被碰"：这三件事少一件用户就要猜
        self.reset_hint.setText(tr("已恢复为默认值 —— 点「保存」后生效；目录路径没动"))
        self.reset_hint.setVisible(True)
        return True

    # ---------------- 收藏跟着目录走（T109）
    def _enabled_roots(self) -> dict[tuple[str, str], str]:
        """现在勾着的目录：`{(which, path_key): 原样路径}`。"""
        out: dict[tuple[str, str], str] = {}
        for which in ("music", "image"):
            for entry in self.cfg.entries(which):
                if not entry.get("enabled", True):
                    continue
                path = str(entry.get("path") or "")
                key = fav_store.path_key(path)
                if key:
                    out[(which, key)] = path
        return out

    def _dropped_roots(self) -> dict[str, list[str]]:
        """跟打开时比，这次**不再参与扫描**的目录（移出清单 + 取消勾选，T109）。

        必须在 `sync_states()` **之前**调用：勾选状态还没写进配置，只能从控件现状取。
        """
        now: set[tuple[str, str]] = set()
        for which, editor in (("music", self.music_editor), ("image", self.image_editor)):
            for path in editor.checked_paths():
                key = fav_store.path_key(str(path))
                if key:
                    now.add((which, key))
        out: dict[str, list[str]] = {"music": [], "image": []}
        for (which, key), path in self._roots_before.items():
            if (which, key) not in now:
                out[which].append(path)
        return out

    def _favorited_counts(self, roots) -> tuple[int, int]:
        """这些目录里已收藏的（歌曲数, 图片数）；判据同 `dirs.covers`（`_in_scope()`）。"""
        store = self.favorites
        tracks_roots = list(roots.get("music") or [])
        image_roots = list(roots.get("image") or [])
        if store is None:
            return (0, 0)
        tracks = len(fav_store.paths_under(store.track_paths(), tracks_roots))
        images = len(fav_store.paths_under(store.image_paths(), image_roots))
        return (tracks, images)

    def _ask_scope_choice(self, roots) -> str:
        """问一次"这些目录里的收藏怎么办"，返回 `"keep"` / `"drop"` / `""`（取消这次保存）。

        为什么要问（T104 留下的缺口，T109 补上）：`favorites.json` 是路径白名单、不自动清理，
        可屏幕上的收藏是"白名单 ∩ 清单"。用户把整个盘 / 一个大目录移出清单之后，
        「只听收藏」里凭空少了一大批，他既不知道原因、也没有地方可以决定。三条底线：

        * **默认是"移出目录，收藏留着"** —— 移出目录并不等于取消收藏；
        * 只有用户亲手点「移出并取消这 N 条收藏」才动 `favorites.json`，而且是在
          `_save()` 全部校验通过、`accept()` 之前才执行（点「取消」关窗一个字节都不动）；
        * 无头环境一律按默认走（不变量 8：自动化测试不许卡在模态框上）。
        """
        tracks, images = self._favorited_counts(roots)
        if not (tracks or images):
            self.kept_out_of_scope = (0, 0)
            return "keep"
        if headless():
            # 无头环境："收藏留着"就是默认值，一个字节都不动
            self.kept_out_of_scope = (tracks, images)
            return "keep"
        bits = []
        if tracks:
            bits.append(trf("{count} 首歌", count=tracks))
        if images:
            bits.append(trf("{count} 张图", count=images))
        text = trf(
            "{dirs} 个目录这次不参与扫描了：其中 {body} 已经收藏。",
            dirs=len(roots.get("music") or []) + len(roots.get("image") or []),
            body="、".join(bits),
        )
        text += "\n\n" + trf(
            "「移出目录，收藏留着」（默认）：收藏记录不动，把目录加回清单它们就回来；物化也不会拷它们。"
        )
        text += "\n" + tr("「移出并取消这些收藏」：现在就从收藏里去掉，硬盘上的文件都还在原处。")

        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle(tr("这些收藏怎么办"))
        box.setText(text)
        keep = box.addButton(tr("移出目录，收藏留着"), QMessageBox.AcceptRole)
        drop = box.addButton(
            trf("移出并取消这 {count} 条收藏", count=tracks + images),
            QMessageBox.DestructiveRole,
        )
        box.addButton(tr("取消这次保存"), QMessageBox.RejectRole)
        box.setDefaultButton(keep)      # 默认"留着"：回车按下去不会删收藏
        box.exec()
        clicked = box.clickedButton()
        if clicked is drop:
            return "drop"
        if clicked is keep:
            self.kept_out_of_scope = (tracks, images)
            return "keep"
        return ""

    def _drop_their_favorites(self, roots) -> None:
        """把移出清单的那些目录下的收藏真的去掉（只在用户选了「移出并取消」时调用）。"""
        store = self.favorites
        if store is None:
            return
        dropped_tracks = fav_store.paths_under(store.track_paths(), roots.get("music") or [])
        dropped_images = fav_store.paths_under(store.image_paths(), roots.get("image") or [])
        tracks = store.remove_tracks(dropped_tracks)
        images = store.remove_images(dropped_images)
        self.unfavorited = (tracks, images)
        if not (tracks or images):
            return
        # 原子写、绝不抛（不变量 32）：失败就如实记下来，由主窗口弹红条 + 钉住状态栏
        if not store.save():
            self.fav_error = str(store.last_error or "")

    # ------------------------------------------------------------ 歌词（T113）
    def _lyrics_store(self) -> "lyrics_store.LyricsStore":
        box = getattr(self, "lyrics_root", None)
        if box is not None:
            root = box.text().strip()
        else:
            # 控件还没建好时（构造顺序变动 / 测试直接调）按配置值算，别静默报 0。
            root = str(self.cfg.get("lyrics_root", "") or "").strip()
        if not root:
            base = os.path.dirname(os.path.abspath(self.cfg.path)) or "."
            root = os.path.join(data_dir(base), lyrics.LYRICS_DIRNAME)
        return lyrics_store.LyricsStore(root)

    def _refresh_lyrics_stats(self) -> None:
        """数一眼当前歌词目录里已经收了多少（纯读，不写任何文件）。

        统计放在「歌词」标题后面、用括号括起来（T137）；「中文简繁设置」的
        适用范围说明单独留在下拉框下面，两段各说一件事。
        """
        try:
            counts = self._lyrics_store().counts()
        except Exception:            # 目录还没建 / 读不了：就报 0，保存不受影响
            counts = {}
        total = sum(counts.get(state, 0) for state in lyrics_store.WITH_LYRIC)
        quiet = counts.get(lyrics_store.STATE_INSTRUMENTAL, 0)
        self.lyrics_stats.setText(
            trf("（已收录 {n} 首歌词 · {m} 首判定为纯音乐）", n=total, m=quiet)
        )

    def sync_lyrics_device(self, device: str) -> None:
        """按外部变化（GPU 识别失败自动退回 CPU）同步设备下拉框。

        主窗口把配置改回 CPU 时如果这个窗口正开着，下拉框必须当场跟着变，
        否则用户眼前还写着「GPU（…）」，保存一次又把配置写回 GPU。
        """
        box = getattr(self, "lyrics_device", None)
        if box is None:
            return
        index = box.findData(hardware.normalize_device(device))
        if index >= 0 and index != box.currentIndex():
            box.setCurrentIndex(index)

    def _sync_lyrics_device(self, *_) -> None:  # noqa: ANN002
        """设备下拉框变了：刷新下面那句 GPU 说明与组件状态行。"""
        info = getattr(self, "_hardware_info", None) or hardware.detect()
        has_gpu = bool(info.get("gpu_available"))
        gpus = list(info.get("gpus") or [])
        gpu_name = (
            str(gpus[0].get("name") or "").strip() if gpus else ""
        ) or str(getattr(self, "_gpu_name", "") or "")
        device = str(self.lyrics_device.currentData() or hardware.DEVICE_CPU)
        if not has_gpu:
            device = hardware.DEVICE_CPU
        if has_gpu and device == hardware.DEVICE_GPU:
            hint = trf(
                "当前使用 GPU（{name}）：处理歌词通常比 CPU 快约 10 倍；"
                "如果系统因安全策略等原因无法使用 GPU，将自动切换为 CPU 完成。",
                name=gpu_name or tr("NVIDIA GPU"),
            )
        elif has_gpu:
            hint = trf(
                "检测到 {name}：可选择「GPU」加快歌词分析（通常比 CPU 快约 10 倍；"
                "首次会下载约 423 MB 的 GPU 运行时）；"
                "如果系统因安全策略等原因无法使用 GPU，将自动切换为 CPU 完成。",
                name=gpu_name or tr("NVIDIA GPU"),
            )
        else:
            hint = ""
        self.lyrics_device_hint.setText(hint)
        self.lyrics_device_hint.setVisible(bool(hint))
        self._refresh_component_status()

    def _refresh_component_status(self) -> None:
        """本机识别组件装没装：只查磁盘（不 import 识别引擎、不联网）。

        这里只是一行**状态**，没有按钮（T116）：开关一勾就在后台自动下载，
        用户不需要先弄懂"组件"是什么，更不该被要求"再点一下下载"。

        **把"装了什么、多大、装在哪、跑起来多贵"都写出来**（T119）：1040 MB 的下载
        和一个纯 CPU 的识别引擎，事先不说明白，用户在磁盘上看到 `extras\\whisper`
        会觉得是垃圾文件、开着一首歌等两分钟会觉得程序卡死了。这一行是他唯一能
        对上账的地方，所以引擎名 / 模型名 / 路径 / 耗时 / 内存峰值 / 不上传都在这里。
        """
        device = hardware.DEVICE_CPU
        box = getattr(self, "lyrics_device", None)
        if box is not None:
            device = hardware.normalize_device(box.currentData())
            if device == hardware.DEVICE_GPU and not (
                (getattr(self, "_hardware_info", None) or {}).get("gpu_available")
            ):
                device = hardware.DEVICE_CPU
        if device == hardware.DEVICE_GPU:
            status = downloader.status("gpu")
            exe = downloader.exe_path("gpu")
        else:
            status = downloader.status()
            exe = downloader.exe_path()
        root = downloader.root()
        detail = {
            "ver": downloader.WHISPER_VERSION,
            "model": downloader.MODEL_NAME,
            "mb": downloader.component_mb(device),
            "exe": _component_display_path(exe, root),
            "models": _component_display_path(downloader.models_dir(), root),
        }
        if status["ready"]:
            if device == hardware.DEVICE_GPU:
                text = trf(
                    "本机识别组件：已安装（GPU 加速 · whisper.cpp {ver} + {model}，约 {mb} MB）。"
                    "程序在 {exe}，模型在 {models}。GPU 处理歌词通常比 CPU 快约 10 倍，"
                    "内存峰值仍约 2.3 GB；音频不会上传。",
                    **detail,
                )
            else:
                text = trf(
                    "本机识别组件：已安装（whisper.cpp {ver} + {model}，约 {mb} MB）。"
                    "程序在 {exe}，模型在 {models}。纯 CPU 运行：一首 4 分钟的歌约 1~2 分钟，"
                    "内存峰值约 2.3 GB；音频不会上传。",
                    **detail,
                )
        elif status["lib"] or status["model"]:
            if status["lib"]:
                missing = tr("识别模型")
            else:
                missing = tr("GPU 识别运行时") if device == hardware.DEVICE_GPU else tr("识别组件")
            text = trf(
                "本机识别组件：不完整（缺 {what}），打开「开启歌词功能」时会自动补齐"
                "（合计约 {mb} MB：whisper.cpp {ver} + {model}，装在 {exe}）。",
                what=missing, **detail,
            )
        else:
            if device == hardware.DEVICE_GPU:
                text = trf(
                    "本机识别组件：还没下载。打开「开启歌词功能」时会自动下载（约 {mb} MB，只下一次："
                    "whisper.cpp {ver} + GPU 运行时 + {model}，装在 {exe} 与 {models}），"
                    "之后完全在本机运行、GPU 加速，音频不会上传。",
                    **detail,
                )
            else:
                text = trf(
                    "本机识别组件：还没下载。打开「开启歌词功能」时会自动下载（约 {mb} MB，只下一次："
                    "whisper.cpp {ver} + {model}，装在 {exe} 与 {models}），"
                    "之后完全在本机运行、纯 CPU 识别，音频不会上传。",
                    **detail,
                )
        self.lyrics_component.setText(text)

    def _sync_lyrics_enabled(self, *_) -> None:  # noqa: ANN002
        """总开关关掉时把下面整块选项置灰（T130）；控件里的值原样保留。"""
        options = getattr(self, "lyrics_options", None)
        if options is not None:
            options.setEnabled(bool(self.lyrics_enabled.isChecked()))

    def _sync_extended_audio_hint(self, *_) -> None:  # noqa: ANN002
        """扩展音频格式开关下面的状态说明（是否已装入 FFmpeg）+ 更新按钮状态。"""
        hint = getattr(self, "extended_audio_hint", None)
        if hint is None:
            return
        running = bool(getattr(self, "_ffmpeg_running", False))
        message = str(getattr(self, "_ffmpeg_message", "") or "")
        ready = bool(ffmpeg_support.ready())
        if running:
            hint.setText(tr(
                "FFmpeg 正在下载并校验（SHA-256 与版本号）；校验通过后才会替换现有组件，"
                "完成后自动重新扫描。"
            ))
        elif ready:
            hint.setText(tr(
                "FFmpeg 已就绪（下载包按 SHA-256 与版本号校验通过）：m4a / aac / wma / ape 等格式"
                "可以扫描并播放；关闭后这些文件照旧跳过。"
            ))
        else:
            hint.setText(trf(
                "首次打开会自动下载 FFmpeg（约 {mb} MB）到 {path}，下载完成后核对 SHA-256 与版本号，"
                "通过后重新扫描即可播放 m4a / aac / wma / ape 等格式。音频只在本机解码，不会上传。",
                mb=ffmpeg_support.FFMPEG_COMPONENT_MB,
                path="extras\\ffmpeg",
            ))
        hint.setWordWrap(True)
        button = getattr(self, "extended_audio_ffmpeg_btn", None)
        if button is not None:
            if running:
                button.setText(tr("取消下载"))
            else:
                button.setText(tr("重新下载 / 更新 FFmpeg…"))
            button.setEnabled(running or bool(self.extended_audio.isChecked()))
        status = getattr(self, "extended_audio_ffmpeg_status", None)
        if status is not None:
            text = message
            if not text and running:
                text = tr("正在下载并校验 FFmpeg…")
            status.setText(text)
            status.setVisible(bool(text))

    def set_ffmpeg_running(self, running: bool, message: str = "") -> None:
        """主窗口推进 FFmpeg 下载状态：对话框正开着时当场换文案 / 按钮。"""
        self._ffmpeg_running = bool(running)
        self._ffmpeg_message = str(message or "")
        self._sync_extended_audio_hint()

    def _on_extended_audio_button(self, *_) -> None:  # noqa: ANN002
        """「重新下载 / 更新」或「取消下载」：确认后交给主窗口起 / 停后台线程。"""
        if self._ffmpeg_running:
            if callable(self._on_ffmpeg_cancel):
                self._on_ffmpeg_cancel()
            return
        if not self.extended_audio.isChecked():
            return
        if not callable(self._on_ffmpeg_update):
            return
        if not headless():
            ret = QMessageBox.question(
                self,
                tr("重新下载 FFmpeg"),
                tr(
                    "将重新下载 FFmpeg，并用 SHA-256 与版本号校验；只有校验通过才会替换"
                    "现有组件。如果下载或校验失败，现在这份仍然可用。继续吗？"
                ),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if ret != QMessageBox.Yes:
                return
        self._ffmpeg_running = True
        self._ffmpeg_message = tr("正在重新下载并校验 FFmpeg…")
        self._sync_extended_audio_hint()
        self._on_ffmpeg_update()

    def _sync_online_sources_label(self) -> None:
        """把唯一的在线源和网址写出来（T152：只有 LRCLIB，且手动触发）。"""
        names = []
        for sid in lyrics_online.DEFAULT_SOURCES:
            label = lyrics_online.source_label(sid)
            url = lyrics_online.source_url(sid)
            names.append(f"{label} ({url})" if url else label)
        self.lyrics_online_sources_label.setText(
            trf("在线歌词源（程序内置）：{names}", names=" → ".join(names))
            + "\n"
            + tr(
                "在线歌词只查 LRCLIB 的公开 HTTPS API：本地没有歌词时在自动获取等待后自动查询，"
                "也可以在「重新生成」里手动选择；只按歌名 / 艺术家 / 时长查找，不上传音频；"
                "请求之间全局串行间隔约 0.75 秒，并在 429 / 503 时按 Retry-After 退避。"
                "获取到的歌词仅供个人学习与本地欣赏使用，不得用于商业用途。"
            )
        )

    def _pick_lyrics_root(self) -> None:
        start = self.lyrics_root.text().strip()
        path = folder_picker.pick_dir(self, tr("选择歌词存放目录"), start)
        if path:
            self.lyrics_root.setText(path)
            self._refresh_lyrics_stats()

    def _pick_lyrics_ref_root(self) -> None:
        start = self.lyrics_ref_root.text().strip()
        path = folder_picker.pick_dir(self, tr("选择参考歌词目录"), start)
        if path:
            self.lyrics_ref_root.setText(path)

    def _save(self) -> None:
        # 先问"被移出清单的目录里那些收藏怎么办"（T109）。放在最前面：这一步一个字节
        # 都不写，用户点「取消这次保存」就等于这次保存没发生过。
        roots = self._dropped_roots()
        self.dropped_dirs = len(roots["music"]) + len(roots["image"])
        choice = self._ask_scope_choice(roots) if self.dropped_dirs else "keep"
        if not choice:
            return
        self.music_editor.sync_states()
        self.image_editor.sync_states()
        # 「移动文件」：开关打开就必须有一个可用目录，否则这次保存不生效（对话框不关）
        problem = self.move_options.problem()
        if problem:
            if not headless():
                QMessageBox.warning(
                    self,
                    tr("还没选好移动目录"),
                    problem + "\n\n" + tr("请先选一个有效的目标目录，或者把「移动文件」开关关掉。"),
                )
            return
        self.cfg.set("move_enabled", self.move_options.enabled())
        self.cfg.set("move_dir", self.move_options.target())
        # 「收藏目录」（T99）：两个都得是绝对路径，否则物化时根本不知道该往哪儿拷。
        # **可以留空**（只物化配了的那一种），所以这里不像「移动文件」那样强制必填。
        fav_problem = self.fav_options.problem()
        if fav_problem:
            if not headless():
                QMessageBox.warning(
                    self,
                    tr("收藏目录不可用"),
                    fav_problem + "\n\n" + tr("请换成完整的绝对路径（例如 D:\\Music\\收藏），或者先留空。"),
                )
            return
        fav_music, fav_image = self.fav_options.paths()
        self.cfg.set("favorites_music_dir", fav_music)
        self.cfg.set("favorites_image_dir", fav_image)
        self.cfg.set("image_interval", float(self.interval.value()))
        # 歌词（T113 / T116）：**一颗**总开关 + 汇总目录（留空 = 程序目录下的 lyrics）。
        # `lyrics_show` 是旧键，跟着写同一个值（老配置 / 手改过 config.json 的人
        # 不会看到"我那行设了却没反应"）。
        lyrics_on = self.lyrics_enabled.isChecked()
        self.cfg.set("lyrics_enabled", lyrics_on)
        self.cfg.set("lyrics_show", lyrics_on)
        self.cfg.set("lyrics_root", self.lyrics_root.text().strip())
        self.cfg.set("lyrics_ref_root", self.lyrics_ref_root.text().strip())
        # 字形（T119 / T135）：只影响之后本机新生成的歌词，保存设置不批量改写已有文件。
        self.cfg.set(
            "lyrics_script",
            zhconv.normalize_setting(self.lyrics_script.currentData()),
        )
        self.cfg.set("lyrics_parallel", int(clamp_number(
            self.lyrics_parallel.value(),
            low=LYRICS_PARALLEL_MIN, high=LYRICS_PARALLEL_MAX,
            fallback=LYRICS_PARALLEL_DEFAULT,
        )))
        self.cfg.set("lyrics_online_parallel", int(clamp_number(
            self.lyrics_online_parallel.value(),
            low=LYRICS_ONLINE_PARALLEL_MIN, high=LYRICS_ONLINE_PARALLEL_MAX,
            fallback=LYRICS_ONLINE_PARALLEL_DEFAULT,
        )))
        self.cfg.set("lyrics_start_delay", int(clamp_number(
            self.lyrics_start_delay.value(),
            low=LYRICS_START_DELAY_MIN,
            high=LYRICS_START_DELAY_MAX,
            fallback=LYRICS_START_DELAY,
        )))
        # 识别设备（T126）：只有探测到 NVIDIA 显卡时才可能选 GPU，否则一律写 CPU。
        device = hardware.normalize_device(self.lyrics_device.currentData())
        if device == hardware.DEVICE_GPU and not bool(
            (getattr(self, "_hardware_info", None) or {}).get("gpu_available")
        ):
            device = hardware.DEVICE_CPU
        self.cfg.set("lyrics_device", device)
        self.cfg.set("image_transition", self.transition.currentData())
        self.cfg.set("image_fit", self.fit_combo.currentData())
        self.cfg.set("audio_device", self.audio.current_spec())
        self.cfg.set("play_mode", self.mode_combo.currentData())
        self.cfg.set("viz_mode", self.viz_combo.currentData())
        self.cfg.set("viz_color_wave", self.color_wave.currentData())
        self.cfg.set("viz_color_bar", self.color_bar.currentData())
        self.cfg.set("viz_random_seconds", float(self.random_spin.value()))
        self.cfg.set("ui_accent", self.color_accent.currentData())
        self.cfg.set("ui_theme", self.theme_combo.currentData())
        self.cfg.set("compare_rows", int(self.rows_spin.value()))
        self.cfg.set("status_seconds", float(self.status_spin.value()))
        self.cfg.set("image_cache", int(self.cache_spin.value()))
        self.cfg.set("image_prefetch", int(self.prefetch_combo.currentData()))
        self.cfg.set("max_track_minutes", int(self.long_spin.value()))
        self.cfg.set("max_track_memory_mb", int(self.mem_spin.value()))
        self.cfg.set("extended_audio_enabled", bool(self.extended_audio.isChecked()))
        if choice == "drop":
            # 到这一步所有校验都过了，真的要关窗了才动 `favorites.json`（T109）：
            # 上面任何一条 return 都意味着"这次保存没发生"，收藏也不能先被删掉。
            self._drop_their_favorites(roots)
        self.accept()


    def reject(self) -> None:
        self.cfg.data = self._backup
        super().reject()
