"""主窗口：左半播放器（波形 + 控制 + 列表），右半随机图片墙。"""
from __future__ import annotations

import os
import random
import time

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer

from PySide6.QtGui import QAction, QFontMetrics, QKeySequence
from PySide6.QtWidgets import (
    QAbstractSlider,
    QAbstractSpinBox,
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpacerItem,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import __version__ as APP_VERSION
from .. import PROJECT_URL, asr, dirs, downloader, engine, favorites as fav_store, hardware, lyrics as lrc, lyrics_online, lyrics_store as lyr_store, lyrics_timing, materialize, notes as notes_store, recycle, theme, typography, user_playlists as user_pl_store, zhconv
from ..config import (
    COMPARE_ROWS_DEFAULT,
    COMPARE_ROWS_MAX,
    COMPARE_ROWS_MIN,
    IMAGE_INTERVAL_MAX,
    IMAGE_INTERVAL_MIN,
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
    data_dir,
)
from ..engine import AudioEngine
from .. import ffmpeg_support

from ..mover import move_file, plan_target
from ..playlist import (
    MODE_ICONS, MODE_LABELS, MODE_ORDER, Playlist, Track,
    normalize_sort, sort_tracks,
)
from ..recycle import DELETE, TRASH, remove_file
from ..scanner import SUPPORTED_AUDIO_EXTS
from ..util import format_time, headless, open_url, reveal_in_explorer
from . import i18n, lyrics_status as lyric_status, threads as ui_threads
from .bin_button import RecycleBinButton
from .check_box import CheckBox
from .conflict_dialog import ConflictDialog
from .dup_dialog import SourceDupDialog
from .elided_label import ElidedLabel
from .export_dialog import ExportPlaylistDialog
from .ffmpeg_job import FfmpegInstallJob
from .heart import HeartButton
from .i18n import tr, trf
from .lyrics_job import (
    ComponentDownload,
    InstrumentalSampleJob,
    LyricsJob,
    OnlineLyricsJob,
)
from .lyrics_edit_dialog import LyricsEditDialog
from .lyrics_panel import LyricsPanel
from .lyrics_source_dialog import (
    LocalLyricsChoiceDialog,
    RegenerateChoiceDialog,
    local_kind_label,
    local_source_line,
    regenerate_local_label,
)
from .materialize_job import ConflictScan, MaterializeScan, SourceDupScan
from .notice import NoticeBar
from .note_bar import NoteEditDialog, SlideNoteBar
from .playlist_manager_dialog import PlaylistManagerDialog
from .playlist_name_dialog import PlaylistNameDialog
from .playlist_panel import ROW_HEIGHT, PlaylistPanel
from .status_line import StatusLine
from .settings_dialog import (
    DroppedDirScan,
    LibraryScan,
    SettingsDialog,
    drop_scan_summary,
)
from .shortcuts_dialog import ShortcutsDialog
from .slideshow import SlideCaption, SlideshowWidget
from .tagfix_dialog import TagFixDialog
from .viz import (
    WAVE_BAR_HEIGHT,
    NextUpPanel,
    VizWidget,
    WaveformBar,
)

NOTICE_SECONDS = 12.0   # 顶部红字提示自动消失的时间；期间有新提示就直接覆盖，不用等

# 恢复上次进度时，距离结尾不到这么多秒就当作"已经放完了"，从 0 开始（见 _restore_last_track）
RESTORE_TAIL_GUARD = 3.0

# 主窗口最小尺寸 + 标题栏 / 边框的大致占位（T144）：恢复上次窗口大小时按屏幕
# 可用区域收一收，避免 1280×680 这类小逻辑屏上标题栏 / 底部被任务栏挡住。
MAIN_WINDOW_MIN_W = 980
MAIN_WINDOW_MIN_H = 600
MAIN_WINDOW_FRAME_W = 16
MAIN_WINDOW_FRAME_H = 40


def effective_main_window_min(
    avail_w: int, avail_h: int,
    *, min_w: int = MAIN_WINDOW_MIN_W, min_h: int = MAIN_WINDOW_MIN_H,
) -> tuple[int, int]:
    """本屏实际能用主窗口最小尺寸：正常屏是 980×600，逻辑屏更小时跟着收紧。

    极端缩放（例如 3840×2160@400% 只有 960×540 逻辑像素）下硬守 980×600
    会让标题栏 / 底部直接露到屏幕外面，所以最小尺寸也只能取"屏幕装得下"的值。
    """
    room_w = max(1, int(avail_w) - MAIN_WINDOW_FRAME_W)
    room_h = max(1, int(avail_h) - MAIN_WINDOW_FRAME_H)
    return min(int(min_w), room_w), min(int(min_h), room_h)


def clamp_main_window_size(
    width: int, height: int, avail_w: int, avail_h: int,
    *, min_w: int = MAIN_WINDOW_MIN_W, min_h: int = MAIN_WINDOW_MIN_H,
) -> tuple[int, int]:
    """把恢复出来的主窗口尺寸夹到屏幕可用区域内（小逻辑屏下最小尺寸跟着收）。"""
    eff_w, eff_h = effective_main_window_min(
        avail_w, avail_h, min_w=min_w, min_h=min_h
    )
    want_w = max(eff_w, int(width or 0))
    want_h = max(eff_h, int(height or 0))
    max_w = max(eff_w, int(avail_w) - MAIN_WINDOW_FRAME_W)
    max_h = max(eff_h, int(avail_h) - MAIN_WINDOW_FRAME_H)
    return min(want_w, max_w), min(want_h, max_h)

# ⚠️ 换主题**不许**再调 `QApplication.setStyleSheet()`（T72）。
# 实测（Win11 / PySide6 / 1600×930 主窗口，约 66 个控件）：整应用重套 QSS 要
# **16~18 ms**，而这段时间主线程**全程攥着 GIL**（`QApplication.setStyleSheet`
# 中间不会回到解释器，Python 的另一条线程一点时间片都抢不到），音频回调
# （`engine._callback` 是 Python 函数）就这么被饿住 → 缓冲区欠载 → 用户听到
# "点一下「亮」音乐就吱嘎两下"。同样的样式表只套在**本窗口**上只要 ~4 ms，
# 少了 3~4 倍 —— 这才是"点一下换配色"该付的钱。
#
# 为什么作用域是本窗口也照样对：QSS 沿控件树往下继承，而这个程序里所有对话框
# （设置 / 打不开的标签修复 / 快捷键 / QMessageBox / QFileDialog）都是用主窗口
# 当 parent 建出来的，所以它们跟着主窗口那份样式表走，不会漏成系统默认灰。
# 记着上次套的是什么，颜色没变就别重刷（`(主题, 色值)` 二元组：光比色值不够，
# 亮色主题下同一个预设名会得到更深的色值）。这是**每个窗口自己**的一份缓存 ——
# 以前是模块级的（`_APPLIED_ACCENT`），那等于"第二个窗口不许跟第一个不同"。


class SlideFooterBar(QWidget):
    """图片墙底部那排按钮：**放得下就排成一排，放不下才拆成两排**（T42）。

    为什么不再写死两排：用户反馈"窗口拉宽之后按钮还是两行，看着像布局出错"。
    为什么也不能写死一排：七颗按钮加间距要 500~720px（随语言 / 字体 / DPI 变），
    而 1200px 窗口的右半栏只有 ~540px，`QHBoxLayout` 遇到空间不够**不会报错**，
    而是把每颗按钮压到 sizeHint 以下、文字被裁成"Open fold…"（T35）。
    所以按**实际宽度**二选一：

    * 宽度 ≥ `single_width()` → 一排：``◀ 上一张 / 下一张 ▶ / ↺ / ↻ / 打开目录 /
      暂停图片 ......... 删除图片``（删除单独靠右，不可逆操作不和常规操作挤一起）；
    * 否则 → 两排：上面翻页 + 旋转，下面打开目录 / 暂停，删除仍靠右。

    两个关键点，改动前务必理解：

    1. **`minimumSizeHint()` 只报两排的最小宽度**（行的最小宽度由 `QHBoxLayout` 自己算，
       这里只把水平方向放开成 0）。若按"一排"的宽度报最小值，窗口一旦拉宽就再也缩不回来
       —— 布局不允许小于最小值，`resizeEvent` 也就永远轮不到把按钮收回两排。
       真正的宽度下限由 `MainWindow._fit_slide_footer()` 钉在图片墙的最小宽度上。
    2. 只搬**已有的按钮**，四颗翻页/旋转的先后顺序（逆时针、顺时针紧跟「下一张」）
       在任何排法下都必须成立 —— 用户点名要的位置。
    """

    SPACING = 4         # 按钮间距，和原来 QHBoxLayout 里的一致
    DELETE_GAP = 10     # 「删除图片」前面额外空出来的隔离带

    def __init__(self, lead, action, tail, parent=None) -> None:
        super().__init__(parent)
        self.lead = tuple(lead)         # ◀ 上一张 / 下一张 ▶ / ↺ 逆时针 / ↻ 顺时针
        self.action = tuple(action)     # 打开目录 / 暂停图片
        self.tail = tail                # 删除图片（永远靠右）
        self._mode = ""                 # "" | "single" | "double"

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(self.SPACING)
        # 每一排用一个 QWidget 包着：`QHBoxLayout` 本身没有 visible 开关，
        # 排成一排时要把第二排整条（连同它的间距）收起来，只能靠容器控件。
        self._row0_w = QWidget(self)
        self._row0 = QHBoxLayout(self._row0_w)
        self._row0.setContentsMargins(0, 0, 0, 0)
        self._row0.setSpacing(self.SPACING)
        self._row1_w = QWidget(self)
        self._row1 = QHBoxLayout(self._row1_w)
        self._row1.setContentsMargins(0, 0, 0, 0)
        self._row1.setSpacing(self.SPACING)
        outer.addWidget(self._row0_w)
        outer.addWidget(self._row1_w)
        self._reflow(0)

    # -------------------------------------------------------- 对外
    def buttons(self) -> tuple:
        return (*self.lead, *self.action, self.tail)

    def single_width(self) -> int:
        """一排放下这些按钮需要多宽（含每段间距和删除前那条隔离带）。"""
        buttons = self.buttons()
        return (
            sum(btn.sizeHint().width() for btn in buttons)
            + self.SPACING * (len(buttons) - 1)
            + self.DELETE_GAP
        )

    def rows(self) -> tuple:
        """当前**实际**的排法（一排/两排），测试用它判断有没有按宽度收敛。"""
        if self._mode == "single":
            return ((*self.lead, *self.action, self.tail),)
        return (tuple(self.lead), (*self.action, self.tail))

    def refresh(self) -> None:
        """按当前宽度重算一次（换语言后文字长短变了要调；宽度没变就不做任何事）。"""
        self._reflow(self.width())

    # -------------------------------------------------------- 内部
    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt 命名
        hint = super().minimumSizeHint()
        # 水平方向放开：能缩到多窄由图片墙的最小宽度（_fit_slide_footer）说了算，
        # 否则窗口拉宽过一次就再也缩不回两排（见类注释第 1 条）。
        return QSize(0, hint.height())

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        super().resizeEvent(event)
        self._reflow(event.size().width())

    def _reflow(self, avail: int) -> None:
        mode = "single" if avail >= self.single_width() else "double"
        if mode == self._mode:
            return
        self._mode = mode
        for lay in (self._row0, self._row1):
            while lay.count():
                lay.takeAt(0)
        if mode == "single":
            for btn in (*self.lead, *self.action):
                self._row0.addWidget(btn)
            self._row0.addStretch(1)
            self._row0.addSpacing(self.DELETE_GAP)
            self._row0.addWidget(self.tail)
            self._row1_w.setVisible(False)
        else:
            for btn in self.lead:
                self._row0.addWidget(btn)
            self._row0.addStretch(1)
            for btn in self.action:
                self._row1.addWidget(btn)
            self._row1.addStretch(1)
            self._row1.addSpacing(self.DELETE_GAP)
            self._row1.addWidget(self.tail)
            self._row1_w.setVisible(True)
        self.updateGeometry()


class _AboutBox(QMessageBox):
    """「关于」对话框：正文宽度跟着窗口实际宽度走，右侧固定留一条空白。

    QMessageBox 的正文 QLabel 是固定宽度的：屏幕 / 窗口管理器把它夹得比
    排版宽度更窄时（高 DPI、窄屏、系统强制约束），label 仍按原宽度排版，
    右边一截文字就被窗口边缘裁掉（用户截图反馈）。showEvent 里先按窗口
    真实宽度把窗宽钉住（否则缩短 label 会让布局又把窗缩一圈、来回抖动），
    再让正文宽度 = 窗宽 - 左侧图标/留白 - 右侧空白。
    """

    RIGHT_GUTTER = 36

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._body_label: QLabel | None = None
        self._locked = False

    def attach_body(self, label: QLabel) -> None:
        self._body_label = label

    def _fit_body(self) -> None:
        label = self._body_label
        if label is None:
            return
        left = label.mapTo(self, QPoint(0, 0)).x()
        if left <= 0:
            layout = self.layout()
            left = layout.contentsMargins().left() if layout is not None else 0
        width = self.width() - left - self.RIGHT_GUTTER
        if width > 160 and width != label.width():
            label.setFixedWidth(width)

    def showEvent(self, event) -> None:  # noqa: ANN001 - Qt 命名
        super().showEvent(event)
        # showEvent 里布局还没把最终尺寸落下来（实测这时读到的是 609px 初始宽），
        # 必须等事件循环下一拍再锁窗宽，否则会把正常的 831px 对话框缩成一条。
        QTimer.singleShot(0, self._lock_and_fit)

    def _lock_and_fit(self) -> None:
        if not self.isVisible():
            return
        if self.width() > 0:
            self.setFixedWidth(self.width())
        self._locked = True
        self._fit_body()

    def resizeEvent(self, event) -> None:  # noqa: ANN001 - Qt 命名
        super().resizeEvent(event)
        if self._locked:
            self._fit_body()


class MainWindow(QMainWindow):
    # 「对比」开关：关掉只有正在播放的那条整曲波形（默认，界面宽松）；
    # 打开就是 1 播 + N-1 首待比较（N = `compare_rows`，默认 2、上限 5，T155）。
    # 连"正在播放"那条也换成小波形 —— 高度差一点，振幅就会被压得不一样，
    # 上下比响度就没意义了。
    COMPARE_ROWS = NextUpPanel.TOTAL_ROWS     # 5 条：1 播 + 4 比（上限，可由 compare_rows 配）
    # 下限 **2**（用户定的）：1 条时屏幕上没有"可比的第二首"，可界面仍是
    # 对比模式那套较小的行高，看着像"对比开了却没生效"。
    COMPARE_ROWS_MIN = COMPARE_ROWS_MIN
    COMPARE_ROWS_MAX = COMPARE_ROWS_MAX
    IDLE_ROWS = 0
    VIZ_HEIGHT = 88            # 常规模式：动态波形的最小高度
    # 常规模式下动态波形的最大高度（T149 / T149 续）：原来它靠 stretch=3 吃掉所有
    # 剩余高度，1200×680 时能长到 229px、1400×900 时到 361px（占左列约 37%~43%），
    # 把字号放大到 1.2× 之后的播放列表挤得只剩 1~3 行。T149 先封到 120px；用户
    # 反馈频谱 / 波纹太矮、宁可少露一行，于是把它再加上**一行曲目**的高度（44px）。
    # 注意：列表用 ☰ 收起后不封顶（`_sync_normal_viz_cap()`）—— 腾出来的高度
    # 要给动态波形，不能留成一片空白。
    VIZ_NORMAL_MAX_H = 120 + ROW_HEIGHT
    VIZ_COMPARE_H = 104        # 对比模式：动态波形放到约 2.5 倍高（挤到 40px 实在太小了）
    VIZ_COMPARE_MIN = 52       # 窗口实在不够高时可以一路压到这里（再低就成一条线了）
    VIZ_COMPARE_MAX = 180      # 行高封顶后多出来的高度先给它
    LEFT_SPACING = 10          # 常规模式左列各行之间的间距
    LEFT_SPACING_COMPACT = 6   # 对比模式：多条波形挤一屏时行距一起收紧
    PLAYLIST_COMPARE_ROWS = 2  # 对比模式下播放列表只露 2 行，其余下拉滚动看
    # 歌词面板（T113）：常规模式下固定这么高；对比模式里是**优先级最低**的一笔，
    # 波形行 / 列表 2 行 / 动态波形都拿够之后还有富余才给它，不够就整个收起。
    LYRICS_HEIGHT = LyricsPanel.HEIGHT
    LYRICS_COMPARE_H = LyricsPanel.COMPARE_H
    LYRICS_MIN_H = LyricsPanel.MIN_H
    # 解析好的歌词缓存多少首：每份就是一个行列表（几十 KB），切歌来回切不必重读文件。
    LYRICS_CACHE = 32
    PLAYLIST_MIN_H = 80        # 播放列表至少要留几行（对比模式下它是可压缩项）
    PLAYLIST_HARD_MIN = 64     # 最矮窗口下连 80 都塞不下时的硬下限（曲目靠滚动）
    VIZ_COMPARE_FLOOR = 40     # 动态波形的最后底线（再压就只剩一条线了）
    WIDGET_MAX_H = 16777215    # Qt 的 QWIDGETSIZE_MAX
    # 关闭时等后台线程收手的总预算（毫秒）。扫描循环每进一个目录 / 每 20 首就会查一次
    # 中断标记，正常情况下几十毫秒就停了；1500ms 只是给"网络盘卡在一次 scandir 里"的
    # 情况留个上限 —— 再久用户会以为程序卡死，超时由 main() 硬退出兜底（T44）。
    CLOSE_WAIT_MS = 1500
    # 主界面四周的留白（全屏欣赏图片时临时改成 0，退出来要还原成这几个数）
    CONTENT_MARGINS = (14, 12, 14, 8)
    # 全屏欣赏：底部按钮 + 路径说明行多久没动鼠标就自己收起来（只留照片）。
    # 鼠标一动 / 点一下立刻回来 —— 否则用户在全屏里既翻不了页、也找不到「退出全屏」。
    PHOTO_FULL_IDLE_MS = 2600
    # 长音频闸门的默认值（配置项 max_track_minutes / max_track_memory_mb 的兜底）：
    # 整曲解码进内存约 10.6 MB/分钟（44.1 kHz 立体声），2048 MB 约够 200 分钟，
    # 所以默认由「180 分钟」说话 —— 和以前写死的 3 小时一致，老用户体验不变。
    LONG_MINUTES = 180
    LONG_MEMORY_MB = 2048

    # 放不了的文件（太长 / 坏了）自动跳下一首，但连续跳这么多次就停手：
    # 整目录都是坏文件时，别把整个列表在几秒内刷一遍（用户会以为程序疯了）。
    SKIP_STREAK_MAX = 20

    # 目录体检（T66）：拔掉 U 盘 / 网络盘掉线时，曲库必须跟着**现在的磁盘**走 ——
    # 列表里挂着一批按不动的歌、图片墙还在演已经不存在的照片，用户看到的是
    # "歌还在、只是没声音"，其实整个目录都连不上了（用户原话：图片那边清空了，
    # 音乐这边还留着两个作品，两边处理方式不一样也不合理）。
    # 每 2 秒（10Hz 轮询 × 20）看一眼勾选的目录还在不在；**只有"连得上 / 连不上"
    # 的集合真的变了**才重扫一次，两次之间至少隔 5 秒 —— 抖动的网络盘不许把
    # 整库扫描拖成死循环。清单本身照样一条不删（T60）。
    HEALTH_CHECK_TICKS = 20
    HEALTH_RESCAN_GAP = 5.0
    # 歌词识别的汇总进度每几拍（10Hz 轮询）刷一次状态栏：2 秒够“实时”，又不会每 100ms
    # 都去重排状态行（长句折行 / 省略要算两遍宽度）。
    LYRICS_STATUS_TICKS = 20
    # 识别耗时 / 预计剩余每几拍（10Hz）刷新一次：1 秒粒度就够，不必跟着 100ms 重画。
    LYRICS_TIMING_TICKS = 10


    def __init__(self, cfg: Config) -> None:
        super().__init__()
        self.cfg = cfg
        # 用户数据统一放在 `config.json` 同目录的 `data\` 下：设置留在根目录（可手改），
        # 备注 / 收藏 / 歌词 / 标签备份这些交互数据集中收纳，互不牵连（不变量 24 / 38 / 40 / 42）。
        base_dir = os.path.dirname(os.path.abspath(cfg.path)) or "."
        data_root = data_dir(base_dir)
        # 收藏（T86）：一份**独立的路径白名单**，存在 `data\favorites.json`。
        # 为什么不是 QSettings / 中间库：见 symmix/favorites.py 文件头
        # （一句话：设置是设置、用户数据是用户数据，坏了互不牵连，还能导成 m3u）。
        self.favorites = fav_store.Favorites(
            os.path.join(data_root, fav_store.FAVORITES_FILE)
        )
        # 图片备注（T140）：和收藏同一个道理，用户数据单独一个 `notes.json`，不混进设置。
        self.notes = notes_store.Notes(
            os.path.join(data_root, notes_store.NOTES_FILE)
        )
        # 自建歌单：用户整理的资料，单独一份 `data\playlists.json`（不塞进设置，
        # 同收藏 / 备注的理由；见 symmix/user_playlists.py 文件头）。
        self.user_playlists = user_pl_store.UserPlaylists(
            os.path.join(data_root, user_pl_store.PLAYLISTS_FILE)
        )
        # 歌词（T113）：对照表 + 解析缓存。**写只写歌词目录**（默认 `<程序目录>\data\lyrics`），
        # 用户的音乐目录一个字节都不动 —— 这条是硬规矩（不变量 40）。
        self.lyrics = lyr_store.LyricsStore(self._lyrics_root())
        # path_key -> ((mtime_ns, size), Lyrics)：缓存必须带音频指纹，否则同名
        # 文件被换成另一首歌时这里会绕开 `lyrics.fresh()` 继续拿旧歌词（T131）。
        self._lyrics_cache: dict[str, tuple[tuple[int, int], "lrc.Lyrics"]] = {}
        self._lyrics_ref_cache_root: str | None = None
        self._lyrics_ref_index: dict[str, list["lrc.ReferenceEntry"]] = {}
        self._lyrics_source_announced = ""
        # 参考歌词目录里同名候选分不清时（T132）记下当前这首歌的候选数；只在
        # 真发生歧义时给界面一句说明，正常命中 / 没有候选都不出声。
        self._lyrics_ref_ambiguous_key = ""
        self._lyrics_ref_ambiguous_count = 0
        self._lyrics_ref_ambiguous_announced = ""
        self._lyrics_wanted = False          # 当前这首歌"该不该露"歌词面板
        self._lyrics_fit_h = 0               # 对比模式下发下去的高度（0 = 收起）
        # 本机识别 / 组件下载两条后台线程（T115）。T121 起识别可以并行几路
        # （配置 `lyrics_parallel`，1~5，默认 2）：切歌时**不再叫停**上一首，
        # 未完成的歌在后台继续做到 100%，新歌另开一路（超过上限就排队）。
        self._lyrics_jobs: dict[str, "LyricsJob"] = {}    # path_key -> LyricsJob
        self._lyrics_queue: list[tuple[str, bool]] = []   # 排队的 (path, force)
        # 联网歌词（v24 只查 LRCLIB、只由用户手动触发）：后台搜索线程、候选缓存。
        # 并发上限只作兜底（`lyrics_online_parallel`，1~5，默认 2），超出的按 FIFO
        # 排队；`_online_queue` 与 `_lyrics_queue` 同构（记录 path + force）。
        self._online_jobs: dict[str, "OnlineLyricsJob"] = {}
        self._online_queue: list[tuple[str, bool]] = []
        self._online_candidates: dict[str, dict] = {}
        self._online_force: set[str] = set()
        # T175：联网说「纯音乐」时先起这条本地抽样复核线程（只解码 + 算能量占比），
        # 复核没听到人声才真的记成纯音乐。`_sample_pending` 记这条结论对应的候选
        # （dict 快照）、force 与 quiet —— 线程结果回来时据此继续。
        self._sample_jobs: dict[str, "InstrumentalSampleJob"] = {}
        self._sample_pending: dict[str, tuple[dict, bool, bool]] = {}
        # 自动流程（T154）：每首歌一轮自动获取只联网查一次；没结果 / 只有纯文本就
        # 接着走本机识别，识别失败也绝不回头再联网（手动「重新生成」会清掉这个标记）。
        self._online_attempted: set[str] = set()
        # 本地候选有多份、还没选定来源的曲目（内存镜像；同一份也写进 `index.json` 的
        # `source_candidates`）。后台曲目只记不弹窗，切回来听满等待时间后再问。
        self._lyrics_pending_local: dict[str, list[dict]] = {}
        self._lyrics_progress_by_path: dict[str, int] = {}
        # 每路识别的耗时 / 剩余估算（T128）：按 path_key 分开，多路并行互不干扰。
        self._lyrics_timing: dict[str, lyrics_timing.ProgressTiming] = {}
        # 文件被删掉、已经叫停的识别任务：线程退出前还可能发来进度 / 结果信号，
        # 一律当没看见（否则删掉的歌会在歌词目录里重新长出一份 .lrc）。
        self._lyrics_cancelled: set[str] = set()
        # 用户点「重新生成」并确认来源之后，到新结果落盘之前这一首的 key（T147）：
        # 重建期间 `_load_lyrics()` 不再把旁边的 `.lrc` / 内嵌 / 参考目录旧歌词
        # 自动收回来顶掉新结果；开唱后自动识别的倒计时也要跳过它。
        # **只放内存**：放 `index.json` 会在崩溃后永久卡住（下次启动再也不自动取词）。
        self._lyrics_regenerating: set[str] = set()
        # 状态栏当前那条「正在本机识别歌词」属于哪一首（None = 当前不是进度消息）。
        # 切歌 / 任务结束时靠它把上一首残留的进度收掉，否则面板写着 0%、状态行还留着
        # 上一首的 72%（T122 续）。
        self._lyrics_status_key: str | None = None
        self._lyrics_job = None              # 当前曲目正在跑的那条（兼容旧属性名）
        self._lyrics_closing = False
        self._lyrics_download = None         # ComponentDownload | None
        # 开唱后再自动识别的等待（`lyrics_start_delay`，10~30 秒，默认 15）：
        # 只记**当前这一首**的累计播放时间；切歌 / 停止清零，暂停冻结。
        self._lyrics_wait_key = ""           # 正在倒计时的曲目（path_key）
        self._lyrics_wait_path = ""          # 原始路径（起任务时用）
        self._lyrics_wait_elapsed = 0.0      # 已经播放了多少秒
        self._lyrics_wait_clock = time.monotonic()
        self._lyrics_wait_consumed_key = ""  # 已等满、正在等组件下完再识别的那首
        # 曲库**全集**（扫出来的所有曲目）。播放列表里真正放的那一套可能是它的子集：
        # 「我的收藏」视图开着时只放收藏的那些。全集单独记一份，切视图不用重新扫盘。
        self._all_tracks: list[Track] = []
        # 全集**扫过一次没有**？必须单独记一个标记：`_all_tracks` 为空既可能是
        # "还没扫过"（拿播放列表里现有的那套当全集），也可能是"扫完了确实一首都没有"
        # （拔盘 / 目录空了）。只看 `or` 的写法会把后一种当成前一种，列表永远清不空（T66）。
        self._all_tracks_ready = False
        self._favorites_only = False   # 音乐侧「只看收藏」（配置项 favorites_only_music）
        # 当前正在看的自建歌单 id（空串 = 不在歌单视图）。和 `_favorites_only` **互斥**：
        # 音乐侧只有三种视图 —— 全部 / 收藏 / 某一张歌单。
        self._active_playlist_id = ""
        self._sub_full = ""           # 左上角副标题的完整文本（窗口变窄时按宽度重新省略）
        self.engine = AudioEngine()
        self.engine.set_volume(float(cfg.get("volume", 0.85)))
        self.playlist = Playlist(mode=cfg.get("play_mode", "shuffle"))
        self._scan_thread: LibraryScan | None = None
        self._ffmpeg_job: FfmpegInstallJob | None = None
        self._ffmpeg_force = False          # 这次是「重新下载 / 更新」而不是自动补装
        self._ffmpeg_message = ""           # 给设置窗口显示的最新进度 / 失败原因
        self._extended_audio_ready_notice = False
        # 扩展音频格式刚在设置里打开 / FFmpeg 刚装好：下一次重扫结束要报一份
        # 「这次多识别了多少扩展格式文件」的统计，并且只提醒一次“可以开启”的提示。
        # 升级前就开着开关并装好组件的用户（统计从没报告过）也补一次，之后记进配置不再弹。
        self._extended_audio_stats_pending = bool(
            self._extended_audio_enabled()
            and ffmpeg_support.ready()
            and not self.cfg.get("extended_audio_stats_seen", False)
        )
        self._extended_audio_tip_shown = False
        self._error_shown: str | None = None
        self._shown_peaks = None      # 已经画到整曲波形上的那份峰值（同源判断用）
        self._last_counts: tuple[int, int] | None = None
        self._restored = False        # 上次的曲目/进度只在本次启动恢复一次
        self._poll_ticks = 0
        self._closed = False          # closeEvent 只做一次收尾（信号退出时会再 close 一次）
        self._compare_rows = COMPARE_ROWS_DEFAULT   # 保存的默认条数（compare_rows，2~5）
        # 右键「跟当前播放音乐比对 / 对比这 N 个音乐」的**临时**固定组（T155）：
        # None = 普通自动对比；list = 固定顺序路径（第 1 条是当前播放）。
        # 这次会话绝不写 compare_rows / compare_mode；退出时按 _fixed_compare_prev_on
        # 决定恢复到普通自动对比（本来就开着）还是整块关掉（本来关着）。
        self._fixed_compare_paths: list[str] | None = None
        self._fixed_compare_prev_on = False
        # 「全屏欣赏图片」的临时状态（不写配置：重开程序就该回到普通窗口）：
        # 进去时把要还原的东西记在 `_fs_restore`，退出来照着还原。
        self._photo_fullscreen = False
        self._fs_restore: dict[str, object] = {}
        self._fs_timer: QTimer | None = None
        # 全屏时底部 chrome（备注条 / 说明行 / 按钮排）现在露没露：`_sync_slide_note()`
        # 每拍都会跑，不记这一笔就会在 chrome 收起后把备注条又 display 回来。
        self._fs_chrome = True

        self._fit_last: tuple | None = None
        self._fit_pending = False
        # 上一次真正套到**这个窗口**上的「主题 + 强调色」（见文件头 T72 那段说明）。
        # `_applied_bar` 单独记整曲波形色：6 颗视图 / 筛选按钮的高亮色跟它走，
        # 它随机换色时也必须重套一次 QSS；保持 `_applied_theme` 仍是二元组（测试按它比对）。
        self._applied_theme: tuple[str, str] | None = None
        self._applied_bar: str | None = None
        # 拖目录进来（左半 → 音乐目录，右半 → 图片目录）：窗口自己接收拖放
        self.setAcceptDrops(True)
        self._drop_hint: QLabel | None = None
        self._drop_side = ""
        self._drop_blocked = False      # 拖的是整个磁盘（E:\）→ 提示框写"不支持"（T67）
        # 拖入目录后的后台扫描（扫完才决定加不加：空目录不加，T62）
        self._drop_scan_thread = None
        self._drop_scan_side = ""
        self._drop_scan_note = ""
        # 「物化收藏」的后台拷贝线程（T99）：一次只跑一个，跑着的时候再点会回一句
        self._materialize_thread = None
        # 拷之前先扫一遍同名冲突（T104）：扫完可能弹比对框，用户选完才开始拷。
        # 两趟都占用"一次只跑一个"：冲突还没问完就又点菜单，会排出两份重叠的活儿。
        self._conflict_thread = None
        # 第一轮（T107）：收藏**自己**就同名的那些先扫出来问用户（收藏目录是扁平的，
        # 两份同名只能有一份用原名）。这一趟排在冲突扫描前面，三趟都占"一次只跑一个"。
        self._dup_thread = None
        self._source_dup_notes: list[str] = []    # 第一轮"从收藏里去掉了几份"的回执
        self._materialize_jobs: list = []        # 等用户决定时暂存的活儿（T104）
        self._materialize_notes: list[str] = []   # 有源没目标（没配收藏目录）的那些
        # 物化回执：拷完会顺手重扫一次，而重扫结束时 `_library_ready()` 会往状态行写
        # "音乐 N 首 · 图片 N 张…"。不把回执留一份，用户看到的就只是**结果闪一下**
        # 然后被扫描摘要顶掉 —— 他报的正是"好像也没提醒物化了多少个文件"（T103）。
        # 值是 `(回执, 要不要钉住)`：有文件没拷成时钉住（文件安全类回执，不变量 6）。
        self._status_after_scan: tuple[str, bool] = ("", False)

        # 长音频：当前生效的上限 / 预警线（`_apply_settings()` 里按配置重算）
        self._long_limit = engine.DEFAULT_MAX_SECONDS
        self._long_warn = engine.DEFAULT_MAX_SECONDS * engine.WARN_RATIO
        self._long_seconds = 0.0        # 当前这首有多长（0 = 不需要提醒）
        self._skip_streak = 0           # 连续自动跳过了几个放不了的文件
        # 目录体检（T66）：上一次算出的"连不上的目录"指纹 / 有没有待办的重扫
        self._health_sig: tuple | None = None
        self._health_pending = False
        self._last_health_rescan = 0.0
        self._auto_rescan = False       # 这次重扫是体检自动起的（要保住眼前这张图）
        # 体检自动重扫前记下的"刚才在听哪首、放到哪儿"：盘插回来之后接着放（T67）
        self._resume_playback: dict | None = None

        # 三处配色的「随机」（T83 + 用户定的"三颗全随机"）：配置里存的是哨兵值
        # `theme.RANDOM_PRESET`，屏幕上画的必须是一个**真色号**，所以这里记一份
        # "这一次抽到哪个预设"（wave 动态波形 / bar 整曲波形 / accent 界面强调色）。
        # 抽签结果**不落盘**：存下来的话，重开程序就还是同一个色，随机等于没生效。
        self._random_colors: dict[str, str] = {"wave": "", "bar": "", "accent": ""}
        self._random_timer = QTimer(self)
        self._random_timer.timeout.connect(self._rotate_random_colors)

        self.setWindowTitle("Symmix · 本地音乐 + 图片墙")
        window = cfg.get("window", {}) or {}
        width, height = int(window.get("width", 1200)), int(window.get("height", 680))
        screen = QApplication.primaryScreen()
        min_w, min_h = MAIN_WINDOW_MIN_W, MAIN_WINDOW_MIN_H
        if screen is not None:
            rect = screen.availableGeometry()
            min_w, min_h = effective_main_window_min(rect.width(), rect.height())
            width, height = clamp_main_window_size(
                width, height, rect.width(), rect.height()
            )
        self.resize(width, height)
        self.setMinimumSize(min_w, min_h)

        # 先套 QSS 再造控件：样式表会影响按钮的内边距 / 最小高度，而 Qt 的 sizeHint
        # 会缓存第一次算出来的值。晚一步套样式，`_fit_compare_frame()` 就会按"没样式"
        # 的旧高度去分配空间，980×600 下对比波形正好压到播放列表标题上（T23）。
        # 主题（暗 / 亮）也在这一步定下来 —— 它和强调色是同一次 `setStyleSheet()`。
        self._apply_theme()
        self._build_ui()
        self._build_menu()
        self._apply_settings()

        self._poll = QTimer(self)
        self._poll.setInterval(100)
        self._poll.timeout.connect(self._on_poll)
        self._poll.start()

        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

        QTimer.singleShot(80, self.reload_library)

    # ------------------------------------------------------------ 界面
    def _build_ui(self) -> None:
        central = QWidget()
        outer = QVBoxLayout(central)
        outer.setContentsMargins(*self.CONTENT_MARGINS)
        outer.setSpacing(8)
        # 全屏欣赏时要把它临时改成 0（照片一直铺到屏幕边缘），退出来再还原
        self._outer_layout = outer

        content = QWidget()
        root = QHBoxLayout(content)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        # -------- 左：播放器
        left = QWidget()
        self._left_widget = left
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(6)
        # QHBoxLayout 默认有 (9, 9, 9, 9) 的内容边距：标题栏因此凭空高 18px，
        # 曲名 / 路径 / 右侧按钮也整体往下坐 9px。清掉上、下留白（T149）——
        # 内容本身 35px 高，顶部对齐后左列可多让出一行的高度给播放列表。
        header.setContentsMargins(0, 0, 0, 0)
        info = QVBoxLayout()
        info.setSpacing(2)
        self.title_label = ElidedLabel("未在播放")
        self.title_label.setObjectName("title")
        self._title_full = "未在播放"
        # 曲名（往往是"艺术家-曲名(封面版)"那种很长的文件名）**不能参与撑宽**：
        # 普通 QLabel 的 `minimumSizeHint()` 就是整句宽度，一首长标题能把左半栏的
        # 最小宽度顶到 1700px，右半栏被挤成一条（T87 的真实事故：屏保放着放着
        # 忽然左右就不等宽了，切到下一首自己又好回去 —— 就是那一首的曲名特别长）。
        # `ElidedLabel` 把这条兜住：sizeHint 按全文算（有地方就完整显示）、
        # minimumSizeHint 横向报 0（挤的时候不撑宽布局）、真放不下时自己省略结尾
        # （tooltip 里留全文）。
        self.sub_label = QLabel("在「设置」里添加音乐目录后开始")
        self.sub_label.setObjectName("subtitle")
        # 副标题要显示完整路径：宽度交给布局分配，长路径自己省略中间，别把窗口撑大
        self.sub_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        info.addWidget(self.title_label)
        info.addWidget(self.sub_label)
        header.addLayout(info, 1)

        # 长音频预警：整曲解码进内存，1 小时 ≈ 640 MB。超过上限一半的曲目在这里
        # 标一句「长音频 · 62 分钟 · 约占 660 MB」——**不阻止播放**，只是让用户知道
        # 内存被谁吃掉了（用户原话："客户也不知道为什么程序越跑越慢了"）。
        # 平时是隐藏的，所以不占布局宽度；只在真放长音频时出现，换歌就消失。
        self.long_hint = QLabel("")
        self.long_hint.setObjectName("timeLabel")
        self.long_hint.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        self.long_hint.setVisible(False)
        header.addWidget(self.long_hint)

        self.btn_rescan = QToolButton()
        self.btn_rescan.setText("⟳")
        self.btn_rescan.setToolTip("重新扫描音乐 + 图片目录（连不上的目录只提示、不会从清单里删掉）（F5）")
        self.btn_rescan.clicked.connect(self.reload_library)
        self.btn_settings = QToolButton()
        self.btn_settings.setText("⚙")
        self.btn_settings.setToolTip("设置（Ctrl+,）")
        self.btn_settings.clicked.connect(self.open_settings)
        # 回收站：删歌 / 删图都是先送进系统回收站（`recycle.remove_file()`），
        # 可"能还原"这件事原来没有任何入口 —— 用户得自己开资源管理器去翻。
        # 这里给一颗只有图标的小按钮（图标是自己画的垃圾桶，不抄微软的资源），
        # 点一下 `explorer.exe shell:RecycleBinFolder` 把系统回收站弹出来。
        # 不自己写回收站界面：那要额外记一份账（谁删的、备份在哪），而系统回收站
        # 连"用户在资源管理器里删的东西"都认得，我们只要负责把它打开（T80）。
        self.btn_bin = RecycleBinButton()
        self.btn_bin.clicked.connect(self.open_recycle_bin)
        # 「对比」开关：默认关闭 —— 关着就是老样子（只有正在播放的整曲波形），
        # 打开才显示 2~5 条波形（默认 2 = 正在播放 + 1 首接下来要播），上下比对响度。
        # 用 CheckBox（带对勾）而不是裸 QCheckBox：QSS 只能画一个色块，
        # 勾没勾全靠颜色区分不直观（见 T34）。
        self.chk_compare = CheckBox("对比")
        # 提示文案由 _sync_compare_tooltip() 按当前条数 / 语言生成，这里不再写死一份
        self.chk_compare.toggled.connect(self.set_compare_mode)
        header.addWidget(self.chk_compare)
        header.addWidget(self.btn_rescan)
        header.addWidget(self.btn_settings)
        header.addWidget(self.btn_bin)
        # 界面主题（暗 / 亮）一键切换：设置窗口「播放与显示」里也有同一个选项，
        # 但那个藏得深、用户找不到（反馈"黑白模式切换没做"）。这里做成和 中/EN
        # 一样的可勾选小按钮：**文字写的是"现在哪套"**（暗 / 亮，英文 Dark / Light），
        # 勾上 = 现在就是亮色，点一下在暗 / 亮之间来回切，并立刻写进 config.json。
        # 初始文字给「暗」是因为默认主题就是暗色；真正的同步在 `_update_theme_button()`。
        self.btn_theme = QToolButton()
        self.btn_theme.setText("暗")
        self.btn_theme.setObjectName("headerToggle")   # 勾上只用中性底纹，不跟强调色走（T67）
        self.btn_theme.setCheckable(True)
        self.btn_theme.clicked.connect(self.toggle_theme)
        header.addWidget(self.btn_theme)
        # 界面语言：**一颗按钮，点一下在中文 / 英文之间来回切**（T93）。
        # 原来是「中」「EN」两颗并排、谁在用谁高亮 —— 用户的原话是"一个图标两种切换
        # 才更合理吧，就像亮和暗那种"：两颗按钮里那颗**已经亮着**的点了没反应，
        # 想切回去还得先认出"另一颗才是出口"。现在文字写**现在哪套**
        # （中文写「中」、英文写「EN」），提示写"点了会变成哪套"，和旁边
        # 「暗 / 亮」那颗一个规矩（`_update_lang_button()` 里同步）。
        self.btn_lang = QToolButton()
        self.btn_lang.setText("中")
        self.btn_lang.setObjectName("headerToggle")
        self.btn_lang.clicked.connect(self.toggle_language)
        header.addWidget(self.btn_lang)
        # 标题栏包成定高 widget：直接 addLayout 的话，布局对它的高度估计会随文字省略
        # 变化而滞后，窄窗口下会凭空多出十几像素、把下面 5 条预览顶到列表上（见 T23）。
        self.header_widget = QWidget()
        self.header_widget.setLayout(header)
        self.header_widget.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        # 左半顶部的提示条（删歌 / 移动 / 扫描等音乐侧的消息都在这里）：
        # 和右半那条各管一半，用户一眼就知道动的是哪边的东西（见 TROUBLESHOOTING T28）。
        self.notice = NoticeBar()
        self.notice_bar = self.notice            # 兼容旧名字（测试和外部脚本在用）
        self.notice_text = self.notice.text_label
        left_layout.addWidget(self.notice)
        left_layout.addWidget(self.header_widget)

        self.viz = VizWidget()
        self.viz.set_engine(self.engine)
        # 下面最多要放 5 条「接下来要播」的预览，大波形不再独占高度：
        # 给个矮一点的下限并封顶（T149 / T149 续）—— 列表露着时封顶，腾出高度给
        # 播放列表；列表用 ☰ 收起后由 `_sync_normal_viz_cap()` 放开。
        self.viz.setMinimumHeight(self.VIZ_HEIGHT)
        self.viz.setMaximumHeight(self.VIZ_NORMAL_MAX_H)
        self._left_layout = left_layout
        left_layout.addWidget(self.viz, 3)

        # 先放控制条、再放整曲波形：方向键在上、进度波形在下
        self._transport = self._build_transport_bar()
        left_layout.addWidget(self._transport)

        self.waveform = WaveformBar()
        self.waveform.set_engine(self.engine)
        self.waveform.seekRequested.connect(self.engine.seek)
        left_layout.addWidget(self.waveform, 0)

        # 歌词面板（T113）：排在整曲波形和「对比」面板之间（用户定的竖向顺序）。
        # 默认收起 —— 没有歌词的歌不该白占一块屏；`_sync_lyrics()` 判断有词 / 纯音乐
        # 标记才露出来，显隐变化走 `_schedule_fit()` 重算高度账（T23）。
        self.lyrics_panel = LyricsPanel()
        self.lyrics_panel.setVisible(False)
        self.lyrics_panel.regenRequested.connect(self.regenerate_lyrics)
        self.lyrics_panel.editRequested.connect(self.edit_lyrics)
        self.lyrics_panel.convertRequested.connect(self.convert_lyrics_script)
        self.lyrics_panel.instrumentalRequested.connect(self.mark_instrumental_manual)
        left_layout.addWidget(self.lyrics_panel, 0)

        # 接下来 N 首的预览（N 由「对比」开关决定，默认 0 行）：第 1 条是正在播放的，
        # 其余点哪条就跳播哪首；第 1 条点波形则是跳转位置（和大波形一个语义）
        self.next_panel = NextUpPanel()
        self.next_panel.set_playlist(self.playlist)
        self.next_panel.set_engine(self.engine)
        self.next_panel.jumpRequested.connect(self.play_index)
        self.next_panel.seekRequested.connect(self.engine.seek)
        left_layout.addWidget(self.next_panel, 0)

        self.playlist_panel = PlaylistPanel()
        self.playlist_panel.set_lyric_statuses(self._lyric_status_map())
        self.playlist_panel.set_playlist(self.playlist)
        self.playlist_panel.trackActivated.connect(self.play_index)
        self.playlist_panel.deleteRequested.connect(self.delete_track)
        self.playlist_panel.moveRequested.connect(self.move_track)
        self.playlist_panel.dirRequested.connect(self.open_track_dir)
        self.playlist_panel.favoriteRequested.connect(self.toggle_track_favorite)
        self.playlist_panel.favoritesToggled.connect(self.set_favorites_mode)
        self.playlist_panel.favoritesChosen.connect(lambda: self.set_favorites_mode(True))
        self.playlist_panel.playlistChosen.connect(self.play_playlist)
        self.playlist_panel.playlistsCreateRequested.connect(self._on_playlists_create_requested)
        self.playlist_panel.playlistsManageRequested.connect(self.manage_playlists)
        self.playlist_panel.sortChanged.connect(self.set_playlist_sort)
        self.playlist_panel.contextMenuRequested.connect(self.show_track_context_menu)
        # 列表是"吃掉剩余高度"的角色：垂直方向忽略 sizeHint（Ignored），布局才会先把空间
        # 分给上面几条定高的波形，剩下的全给列表；否则它自带的高度期望会顶掉最后一条预览。
        self.playlist_panel.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Ignored)
        self.playlist_panel.setMinimumHeight(80)
        left_layout.addWidget(self.playlist_panel, 2)

        # -------- 右：图片墙
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(6)
        # 右半顶部：只放图片侧的消息（删图失败、进了回收站…），和左边那条各管一半
        self.image_notice = NoticeBar()
        self.image_notice_bar = self.image_notice
        self.image_notice_text = self.image_notice.text_label
        right_layout.addWidget(self.image_notice)
        self.slideshow = SlideshowWidget()
        self.slideshow.pauseChanged.connect(self._on_slideshow_pause)
        # 图片墙撞到"文件已经不在硬盘上"（目录被改名 / 移动 / 盘拔了）：在右半提示条说一次。
        # 图片清单是扫目录那一刻的快照，运行期不会自己复查，所以这类事件只能由图片墙
        # 在真正去读文件时发现并上报（T50）。
        self.slideshow.imageMissing.connect(self._on_image_missing)
        # 当前挂着的那条"图片不在硬盘上"提示的原文：重扫成功后按原文比对撤掉，
        # 免得把用户刚做的删图 / 移动提示一起清掉。
        self._image_missing_text = ""
        right_layout.addWidget(self.slideshow, 1)
        # 图片备注展示条（T140 修订）：紧跟在图片下面的固定三行高展示区，只在这张有
        # 备注时露出来；超过三行自动滚动（轮播暂停时照样滚）。它和说明行是分开的两个
        # 控件 —— 备注可以滚很多行，说明行仍是一行且高度钉死。
        self.slide_note = SlideNoteBar()
        self._note_sig: tuple[str, str] | None = None
        right_layout.addWidget(self.slide_note)
        # 说明文字（完整路径 + 「随机 N 张」）单独占一行、排在图片**下面**：
        # 原先它画在照片底部的 78px 黑渐隐带上，等于把画面下沿盖掉一截；
        # 用户明确要求"图片显示跟文字显示分开"（见 T39）。
        self.slide_caption = SlideCaption()
        self._caption_sig: tuple[str, str] | None = None
        # 图片筛选三颗：只看备注 / 只看收藏 / 显示全部，各管各的、互斥（T140）。
        # 放在**路径行右端**，不进底部那排按钮（T35 / T86）：底部那排已经够挤，
        # 英文窄窗口里再多三颗会被静默压窄。路径行本来就有富余（长路径会省略），
        # 三颗 12px 小按钮不额外占高度，也不会把底部那排顶宽。
        # 三颗都挂 tooltip（光看四个字读不出它是个筛选开关，T87），文案在
        # `_sync_image_controls()`；`显示全部` 永远排在最右端（T91）。
        self.btn_img_only_notes = QToolButton()
        self.btn_img_only_notes.setObjectName("slideFooter")
        self.btn_img_only_notes.setProperty("accentToggle", "true")
        self.btn_img_only_notes.setText("只看备注")
        self.btn_img_only_notes.setCheckable(True)
        self.btn_img_only_notes.clicked.connect(self._on_image_notes_filter_clicked)
        self.btn_img_only_fav = QToolButton()
        self.btn_img_only_fav.setObjectName("slideFooter")
        self.btn_img_only_fav.setProperty("accentToggle", "true")
        self.btn_img_only_fav.setText("只看收藏")
        self.btn_img_only_fav.setCheckable(True)
        self.btn_img_only_fav.clicked.connect(self._on_image_favorites_filter_clicked)
        self.btn_img_show_all = QToolButton()
        self.btn_img_show_all.setObjectName("slideFooter")
        self.btn_img_show_all.setProperty("accentToggle", "true")
        self.btn_img_show_all.setText("显示全部")
        self.btn_img_show_all.setCheckable(True)
        self.btn_img_show_all.clicked.connect(self._on_image_show_all_clicked)
        self._caption_row = QWidget()
        # 这一行的高度要**钉住**：里面子控件都可能被 hide（没有图时说明文字收起、
        # 图库一张图都没有时筛选按钮也收起），只靠子控件的 sizeHint 撑的话
        # 整行会被布局压成 0 高 —— `test_dpi_layout` 的"可见控件不许被压没"当场红。
        # 高度和说明行本身一致（+1 是那颗 12px 小按钮的边框），有图时的几何一点不变。
        self._caption_row.setFixedHeight(SlideCaption.HEIGHT + 1)
        caption_layout = QHBoxLayout(self._caption_row)
        caption_layout.setContentsMargins(0, 0, 0, 0)
        caption_layout.setSpacing(6)
        caption_layout.addWidget(self.slide_caption, 1)
        caption_layout.addWidget(self.btn_img_only_notes, 0)
        caption_layout.addWidget(self.btn_img_only_fav, 0)
        caption_layout.addWidget(self.btn_img_show_all, 0)
        self._caption_layout = caption_layout
        # 说明文字收起时补一个"会伸缩的空白项"顶在最前面（见 `_sync_slide_caption`）：
        # 这一行里只剩定宽按钮时，QHBoxLayout 不会把它们推到行尾，而是把多出来的
        # 空间摊成各项之间的间距 —— 按钮就跑到中间去了（T91，用户截图里的红圈）。
        self._caption_spacer: QSpacerItem | None = None
        right_layout.addWidget(self._caption_row)
        # 图片备注（T140）：编辑备注是针对**当前这张图**的操作，和「上一张 / 下一张 /
        # 继续图片」同一层次，所以放在底部按钮排、紧挨「继续图片」前面（用户点名）。
        # 它不再是路径行里的一颗按钮；`_sync_image_controls()` 决定有没有图可写。
        self.btn_img_note = QToolButton()
        self.btn_img_note.setText("备注")
        self.btn_img_note.clicked.connect(self.edit_image_note)
        self.btn_slide = QToolButton()
        self.btn_slide.setText("暂停图片")
        # 这几颗**不挂 tooltip**（T45 续）：按钮文字就是它的全部含义
        # （「暂停图片」「◀ 上一张」「下一张 ▶」「打开目录」），
        # 鼠标扫过去再弹一遍只是晃眼睛。只在真正"看不出后果"的地方留提示 ——
        # 比如旋转（只对当前这张生效，换图恢复）和删除（进回收站可还原）。
        self.btn_slide.clicked.connect(self._toggle_slideshow)
        # 「全屏」：整块屏幕只留图片（左半的音乐界面、菜单栏、状态行全收起来），
        # 音乐照放不停；再点一下 / 按 Esc 退回普通窗口（`toggle_photo_fullscreen`）。
        # 位置按用户要求放在「暂停图片」和「删除图片」之间 —— 它算常规操作，
        # 而删除不可逆、永远单独靠右（中间隔着 SlideFooterBar.DELETE_GAP）。
        self.btn_full = QToolButton()
        self.btn_full.setText("全屏")
        self.btn_full.clicked.connect(self.toggle_photo_fullscreen)
        # 前进 / 后退：往回翻是“看过的图片栈”（slideshow.prev_image），
        # 往前翻**先沿退回来的那条路走回去**（slideshow 的 `_forward`，走完才抽新图，T53）。
        # 两者都会把自动轮播的计时清零 —— 用户刚翻过，不该马上又被定时器切走。
        # （左键点图片**不翻页**：翻页只走这两颗按钮，见 slideshow.mousePressEvent / T45。）
        self.btn_img_prev = QToolButton()
        self.btn_img_prev.setText("◀ 上一张")
        self.btn_img_prev.clicked.connect(self.prev_image)
        self.btn_img_next = QToolButton()
        self.btn_img_next.setText("下一张 ▶")
        self.btn_img_next.clicked.connect(self.next_image)
        # 「打开目录」：跳到这张图所在的文件夹。为什么要有它 —— 图片常常成批躺在
        # 很深的子目录里，一张张删太慢；跳过去用资源管理器批量清理更省事。
        # 中文必须是"打开目录"这种动词+名词，光写「目录」是个名词，
        # 和旁边的「移动」「删除」并列时读不出"点一下会发生什么"。
        self.btn_img_dir = QToolButton()
        self.btn_img_dir.setText("打开目录")
        self.btn_img_dir.clicked.connect(self.open_image_dir)
        # 「↺ 逆时针 / ↻ 顺时针」：把眼前这张图原地转 90°，**只对当前这张生效** ——
        # 换图（下一张 / 上一张 / 删图）就恢复照片本来的方向，也不写文件、不写配置。
        # 位置按用户要求挪到「下一张」后面，和翻页按钮同一行（见 T39）。
        # 这两颗**不挂 tooltip**：↺ ↻ 加"逆/顺"两个字已经把方向和动作说全了，
        # 用户原话"很直观的，可以不加"（T48）。唯一保留提示的是「删除图片」——
        # 只有它光看文字读不出"进回收站还能还原"（T45 / 不变量 21）。
        self.btn_rot_ccw = QToolButton()
        self.btn_rot_ccw.setText("↺ 逆时针")
        self.btn_rot_ccw.clicked.connect(self.rotate_image_ccw)
        self.btn_rot_cw = QToolButton()
        self.btn_rot_cw.setText("↻ 顺时针")
        self.btn_rot_cw.clicked.connect(self.rotate_image_cw)
        # 图片墙上那颗 ♥：把眼前这张加进收藏 / 再点一下取消（T86）。
        # **只画一颗心、不写字**，和播放列表行尾那颗用的是同一份画法
        # （`ui/heart.py`）：空心 = 没收藏，实心红 = 已收藏。用户原话
        # "音乐的收藏是个红心，而图片的收藏是说已收藏，这个表达是不一致的，
        # 以这个左边的红心为主吧"（T87）。
        # tooltip 必须留着：一颗心读不出点下去是"加"还是"取消"（不变量 21）。
        self.btn_img_fav = HeartButton()
        self.btn_img_fav.clicked.connect(self.toggle_image_favorite)
        # 「只看收藏」在路径行右端（见 `_caption_row`）：底部那排再挂两颗，
        # 英文窄窗口里「Favorites only」就会被压窄（T35 / T86）。
        # 「删除图片」：删的是**图片墙上正在显示的那一张**，轮播在跑 / 暂停都能用。
        # 它是**唯一**的删图入口 —— Delete 键现在什么都不删（T81：点过图片之后
        # 焦点落在墙上，随手按一下 Delete 就把照片送进了回收站，用户当场报了这个 bug）。
        self.btn_del_image = QToolButton()
        self.btn_del_image.setText("删除图片")
        self.btn_del_image.setToolTip("删除正在显示的图片（移入系统回收站，可从回收站还原）")
        self.btn_del_image.clicked.connect(self.delete_current_image)
        # 底部这排按钮统一小一号（QSS `#slideFooter`）：字太大时五颗按钮加起来
        # 比右半栏还宽，QLayout 会静默把它们压窄、文字被裁成"打开目…"（见 T35）。
        # 图标（📁 ⏸ 🗑）一律不写进按钮文字：emoji 每个再多吃 20px，而且和
        # 扁平化的暗色主题格格不入；按钮文字（打开目录 / 暂停图片 / 删除图片）
        # 已经说清了每一下干什么，所以连 tooltip 都不挂（T45 续，别再加回来）。
        # 两行按钮的历史说明（用户要求：旋转两颗跟在「下一张」后面）：
        #   第 1 行：◀ 上一张 / 下一张 ▶ / ↺ 逆时针 / ↻ 顺时针   ← 翻页 + 转方向
        #   第 2 行：打开目录 / 暂停图片 / 全屏 ... 删除图片      ← 删除单独甩右边
        # 为什么不是七颗硬挤一行：1200 宽时右半栏约 540px，而这七颗加上间距要 500px 以上
        # （英文字更长），QHBoxLayout 会静默压窄、字被裁成"Open fold…"（T35）。
        # 但**一直**两排也不对：窗口拉宽到 1500+ 时右半栏放得下，白白多占一行、
        # 看着像布局出错（用户反馈）。所以交给 SlideFooterBar 按实际宽度自动收敛（T42）。
        self._nav_buttons = (
            self.btn_img_prev,
            self.btn_img_next,
            self.btn_rot_ccw,
            self.btn_rot_cw,
        )
        self._action_buttons = (
            self.btn_img_dir,
            self.btn_img_fav,
            self.btn_img_note,
            self.btn_slide,
            self.btn_full,
            self.btn_del_image,
        )
        self._slide_footer_rows = (self._nav_buttons, self._action_buttons)
        # 兼容旧名字：所有底部按钮仍是同一套样式，测试也还在用这两个属性
        self._slide_footer_buttons = (*self._nav_buttons, *self._action_buttons)
        self._rotate_buttons = (self.btn_rot_ccw, self.btn_rot_cw)
        for btn in self._slide_footer_buttons:
            btn.setObjectName("slideFooter")
        self._footer_bar = SlideFooterBar(
            self._nav_buttons,
            (
                self.btn_img_dir,
                self.btn_img_fav,
                self.btn_img_note,
                self.btn_slide,
                self.btn_full,
            ),
            self.btn_del_image,
        )
        right_layout.addWidget(self._footer_bar)
        self._fit_slide_footer()

        root.addWidget(left, 5)
        root.addWidget(right, 5)
        outer.addWidget(content, 1)

        # 状态栏：**只承载临时消息**（扫描进度 / 删除 / 移动 / 出错…），说完就收回空
        # 并连这一行一起收起（`_show_status_row`）。不再写"正在播放 X / 已暂停 X"这类
        # 稳态描述 —— 曲名和完整路径已经常驻在左上角标题上（`title_label`）。
        # 视图切换（A/B、播放模式、主题、显隐播放列表）也**不写**这里：屏幕上已经
        # 当场变了，那行字只是噪音（用户反馈"左下角的状态栏提示意义不大"，T48）。
        # 长回执（物化那条）一行装不下：`StatusLine` 自动折成最多两行、再长就省略（T110）。
        self.status_label = StatusLine(on_height_changed=self._schedule_fit)
        self.status_label.setObjectName("timeLabel")
        outer.addWidget(self.status_label)
        self.status_label.setVisible(False)     # 一开始没有消息，整行收起
        # 状态栏当前内容是不是“自动生成的播放状态”（真才能被播放状态变化覆盖）
        self._status_auto = True
        self._status_sig = None
        self._status_timer = None
        self._status_kind = "auto"      # auto / message / lyrics：歌词汇总只在没被消息占着时显示
        self._status_pinned = False     # 当前消息是 seconds=0 钉住的（不能拿进度冲掉）
        self._status_source = None      # 当前回执的可重拼原文（`i18n.Rebuildable`，T173）
        # 删除提示 / 移动提示在状态栏里停留多久：跟设置里那一项走（0 = 一直留着）
        self._delete_status_seconds = self._status_seconds()
        self._move_status_seconds = self._status_seconds()
        self.setCentralWidget(central)

    def _build_transport_bar(self) -> QFrame:
        """把「上一首 / 播放 / 下一首 / 停止 + 播放模式 + 音量」装进一个带边框的框里。

        上下都是波形，中间这排按钮如果没有任何边界，看起来就像浮在图中间；
        加个圆角边框，一眼就能分出"这行是控件、上下两块是图"。
        """
        bar = QFrame()
        bar.setObjectName("transportBar")
        inner = QVBoxLayout(bar)
        inner.setContentsMargins(8, 3, 8, 3)
        inner.setSpacing(0)
        inner.addLayout(self._build_transport())
        # 定高：这排按钮本来就一行高，垂直方向绝不能伸缩 —— 窗口一高，QVBoxLayout
        # 会把它拉成一大片（实测 1280×1000 下这条"控制条"被撑到 382px，中间空荡荡），
        # 而且 `_fit_compare_frame()` 按它算高度账时会把空间全扣光。
        bar.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        return bar

    def _build_transport(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(4)

        def tool(text: str, slot) -> QToolButton:
            # 播放条这一排（⏮ ▶ ⏭ ⏹）**一律不挂 tooltip**：图形已经把动作说清了，
            # 鼠标一停就冒一个和图标重复的框只是晃眼睛。整排一致比"单独给播放键留
            # 一个空格提示"更重要 —— 空格这个快捷键在「播放」菜单里写着（T45 / T48）。
            btn = QToolButton()
            btn.setText(text)
            btn.clicked.connect(slot)
            return btn

        self.btn_prev = tool("⏮", self.prev_track)
        self.btn_play = QToolButton()
        self.btn_play.setObjectName("playButton")
        self.btn_play.setText("▶")
        self.btn_play.clicked.connect(self.toggle_play)
        self.btn_next = tool("⏭", self.next_track)
        self.btn_stop = tool("⏹", self.stop)

        # 播放模式：这颗**留 tooltip** —— 图标只画"现在是哪种模式"，光看符号读不出
        # 「点了会换成哪一种」，提示里写的是当前模式名（`_update_mode_button()` 维护）。
        self.btn_mode = QToolButton()
        self.btn_mode.setText(MODE_ICONS[self.playlist.mode])
        self.btn_mode.setToolTip(
            trf("播放模式：{label}", label=tr(MODE_LABELS[self.playlist.mode]))
        )
        self.btn_mode.clicked.connect(self.cycle_mode)

        # 「A/B」不再只写两个字母：按钮上直接写**现在显示的是哪种可视化**
        # （「A 波形」/「B 频谱」），点一下换另一种。它自己就把话说清了，
        # 所以和旁边几颗一样不挂 tooltip —— 文字由 `_update_viz_button()`
        # 跟着模式 / 语言重写（T48）。
        self.btn_viz = QToolButton()
        self.btn_viz.clicked.connect(self.toggle_viz)
        self._update_viz_button()

        # ☰ = 显示 / 隐藏播放列表：一按面板立刻消失或出现，结果就在眼前，不挂 tooltip
        self.btn_list = QToolButton()
        self.btn_list.setText("☰")
        self.btn_list.clicked.connect(self.toggle_playlist_panel)

        for btn in (self.btn_prev, self.btn_play, self.btn_next, self.btn_stop):
            row.addWidget(btn)
        row.addSpacing(8)
        row.addWidget(self.btn_mode)
        row.addWidget(self.btn_viz)
        row.addStretch(1)

        self.btn_vol = QToolButton()
        self.btn_vol.setText("🔈")
        self.btn_vol.setToolTip("静音 / 恢复")
        self.btn_vol.clicked.connect(self._toggle_mute)
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setFixedWidth(92)
        self.vol.setValue(int(float(self.cfg.get("volume", 0.85)) * 100))
        self.vol.valueChanged.connect(self._on_volume)
        row.addWidget(self.btn_vol)
        row.addWidget(self.vol)
        row.addWidget(self.btn_list)
        return row

    def show_notice(self, text: str, *, seconds: float = NOTICE_SECONDS, side: str = "music") -> None:
        """在对应半边的顶部红条里显示一条提示。

        side="music" 走左半（删歌 / 移动 / 扫描），side="image" 走右半（删图）。
        连续操作多个文件时不用等：新内容直接替换旧内容，并从这一刻重新计时。
        seconds<=0 表示一直留着，直到下一条提示或手动 hide_notice()。
        """
        self._notice(side).show_text(text, seconds)

    def hide_notice(self, side: str = "music") -> None:
        self._notice(side).hide_now()

    def _notice(self, side: str) -> NoticeBar:
        """按半边取提示条：除 image 之外一律当音乐侧（老调用点不用改）。"""
        return self.image_notice if side == "image" else self.notice

    def _on_image_missing(self, path: str) -> None:
        """图片墙撞到"文件已经不在硬盘上"：在右半提示条说一次（T50）。

        为什么钉住（`seconds=0`）：这不是"我刚做了一件事"的回执，而是
        "你的图片可能真的没了"（目录被改名 / 移动 / 盘拔了）。自己消失掉，
        用户就错过了；下一条图片侧提示（删图等）会自然把它顶掉。

        为什么按目录去重：轮播每几秒就撞到下一张失效的图，同一个目录会连撞十几次，
        不去重等于把提示条变成刷屏器（去重放在 `SlideshowWidget._missing_note`）。
        """
        folder = os.path.dirname(path) or path
        text = trf(
            "图片已经不在硬盘上了：{path}\n目录可能被改名、移动或删除，按 F5 重新扫描。",
            path=folder,
        )
        self._image_missing_text = text
        self.show_notice(text, side="image", seconds=0)

    def _build_menu(self) -> None:
        bar = self.menuBar()
        # 三条主菜单的中文原文另存一份：`retranslate()` 里拿它直接查表重设标题，
        # 不依赖 `localize()` 那层 `_zh_title` 缓存 —— 缓存一旦记成英文标题，
        # 切回中文就再也翻不回来，用户看到的是「界面是中文，顶上还是
        # File / Playback / Help」（T47）。
        self._menu_sources: list[tuple[QMenu, str]] = []
        file_menu = self._add_menu(bar, "文件")
        act_settings = QAction("设置…", self)
        act_settings.setShortcut(QKeySequence("Ctrl+,"))
        act_settings.triggered.connect(self.open_settings)
        file_menu.addAction(act_settings)
        act_rescan = QAction("重新扫描目录（音乐 + 图片）", self)
        act_rescan.setShortcut(QKeySequence("F5"))
        act_rescan.setStatusTip("重新扫描全部目录：文件增减会同步；连不上的目录只提示、不会从清单里删掉")
        act_rescan.triggered.connect(self.reload_library)
        file_menu.addAction(act_rescan)
        act_tagfix = QAction("修复中文乱码标签…", self)
        act_tagfix.setStatusTip(
            "扫描全部曲目，把声明成西文、实际是中文的 ID3 元数据标签真正写回文件（可预览、可回退）"
        )
        act_tagfix.triggered.connect(self.open_tagfix)
        file_menu.addAction(act_tagfix)
        # 统一导出播放列表：先选「我的收藏」或某张自建歌单，再另存为 M3U / M3U8。
        # 只导歌曲（图片没有播放清单这回事）；两种后缀在「另存为」里选（T89）：
        # `.m3u`（默认，UTF-8 带 BOM，给 Windows「媒体播放器」）/
        # `.m3u8`（UTF-8 无 BOM，给 VLC / foobar2000 / iTunes）。
        # 清单里是本机绝对路径，别在文案里承诺「手机能放」（T97）。
        act_export = QAction("导出播放列表（M3U / M3U8）…", self)
        act_export.setStatusTip(
            "把「我的收藏」或某张歌单写成一份曲目清单："
            ".m3u 给 Windows 媒体播放器，.m3u8 给 VLC / foobar2000 / iTunes"
        )
        act_export.triggered.connect(lambda: self.export_playlists_interactive())
        file_menu.addAction(act_export)
        # 「物化收藏」= 把收藏的歌 / 图**拷贝**一份到设置里指定的两个收藏目录（T99）。
        # 只拷不移：源文件一个字节都不动，多占一点空间换"删错了也不心疼"。
        act_materialize = QAction("物化收藏（拷贝到收藏目录）…", self)
        act_materialize.setStatusTip(
            "把收藏的歌曲 / 图片再拷贝一份到「设置 → 收藏目录」里指定的两个目录："
            "原文件不动，目标目录里已有同名文件不会被覆盖"
        )
        act_materialize.triggered.connect(lambda: self.materialize_favorites())
        file_menu.addAction(act_materialize)
        # 歌词相关的三条（标记纯音乐 / 撤销标记 / 重新生成）都走**歌词卡片上的按钮**：
        # 用户点名不要「文件」菜单里那三项（和卡片按钮重复，菜单显得又长又乱）。
        file_menu.addSeparator()
        act_quit = QAction("退出", self)
        act_quit.setShortcut(QKeySequence("Ctrl+Q"))
        act_quit.triggered.connect(self.request_quit)
        file_menu.addAction(act_quit)

        play_menu = self._add_menu(bar, "播放")
        act_toggle = QAction("播放 / 暂停（空格）", self)
        act_toggle.triggered.connect(self.toggle_play)
        play_menu.addAction(act_toggle)
        play_menu.addAction(self._action("上一首", "Ctrl+Left", self.prev_track))
        play_menu.addAction(self._action("下一首", "Ctrl+Right", self.next_track))
        play_menu.addAction(self._action("停止", "", self.stop))
        play_menu.addSeparator()
        play_menu.addAction(self._action("切换播放模式", "Ctrl+M", self.cycle_mode))
        play_menu.addAction(self._action("切换可视化 A/B", "Ctrl+V", self.toggle_viz))

        help_menu = self._add_menu(bar, "帮助")
        act_keys = QAction("快捷键一览（F1）", self)
        act_keys.setShortcut(QKeySequence("F1"))
        act_keys.setStatusTip("这个程序认哪些键：一张表看全（F1）")
        act_keys.triggered.connect(self.show_shortcuts)
        help_menu.addAction(act_keys)
        act_about = QAction("关于 Symmix", self)
        act_about.triggered.connect(self._about)
        help_menu.addAction(act_about)

    def _add_menu(self, bar, title: str) -> QMenu:
        """加一条主菜单，顺手记下它的中文原文（`_retranslate_menu()` 要用）。"""
        menu = bar.addMenu(title)
        self._menu_sources.append((menu, title))
        return menu

    def _retranslate_menu(self) -> None:
        """按当前语言重设三条主菜单的标题（T47）。

        菜单标题有**两份副本**：`QMenu.title()` 和菜单栏上那个 action 的文字。
        `localize()` 靠控件属性 `_zh_title` 记原文，只要有一次把英文标题当成
        “原文”记了下来，切回中文就再也翻不回去 —— 用户看到的是「界面是中文，
        顶上 File / Playback / Help 三个菜单还是英文」。这里不碰那层缓存，
        直接拿中文原文查表，两份副本一起写。
        """
        for menu, zh in self._menu_sources:
            title = tr(zh)
            if menu.title() != title:
                menu.setTitle(title)
            act = menu.menuAction()
            if act is not None and act.text() != title:
                act.setText(title)

    def _action(self, text: str, shortcut: str | None, slot) -> QAction:
        act = QAction(text, self)
        if shortcut:
            act.setShortcut(QKeySequence(shortcut))
        act.triggered.connect(lambda: slot())
        return act

    def _about_body(self) -> str:
        """「关于」的正文（单独抽出来是为了能在无头测试里断言，不用真弹模态框）。

        措辞纪律：这里说的是**音乐**（器乐、人声、录音、白噪音都算），不是"歌曲"。
        播放器不假设你听的东西有人唱，界面上和文档里都不该写成"歌"。
        """
        return "<br>".join(
            [
                "<b>Symmix</b> — " + tr("本地音乐播放器 + 动态图片墙"),
                trf("版本：v{version}", version=APP_VERSION),
                "",
                tr("作者：Scott Yang"),
                # 项目主页做成可点的链接：① 有新版本时用户点一下就能去下载；
                # ② 作者的原创出处放在明面上（比只在许可里写个名字更实在）。
                # 地址写死在 `symmix.PROJECT_URL`，仓库建好之后路径也不会再变。
                tr("项目主页（有新版本时从这里下载）：")
                + f' <a href="{PROJECT_URL}">{PROJECT_URL}</a>',
                tr("许可：MIT License（可自由下载、使用、修改和再发布）"),
                tr("已在 Windows 11 / Windows Server 2019（均为 64 位）+ Python 3.12 上实测"),
                "",
                "<b>" + tr("它能做什么") + "</b>",
                "• " + tr("把散在各个文件夹里的音乐和图片汇总到一个窗口里，一起欣赏：左边听音乐，右边看图片。"),
                "• " + tr("像个老式播放器那样播音乐：实时波形 / 频谱 + 整曲波形进度条（向 Winamp 致敬）。"),
                "• " + tr("并排对比 2~5 条整曲静态波形：从起伏和响度上大致比一比两段音乐像不像"
                         "（同一份录音的复制品会很接近；只是粗略参考，不是音频指纹）。"),
                "• " + tr("听到 / 看到不想要的就地删掉：正在播放的音乐、正在显示的图片都能单独删除"
                         "（送进系统回收站，随时可以还原），顺手清理磁盘空间。"),
                # 两个"用户不看说明就发现不了"的功能（T82）：都在设置里，默认不占屏幕。
                "• " + tr("听到想收藏的可以搬走：勾上「移动文件」后，播放列表每行多一个「移动」按钮，"
                         "一键把这一首搬到指定目录。"),
                "• " + tr("文件夹可以直接拖进窗口：拖到左半是音乐目录、右半是图片目录，"
                         "先扫一遍再加进来，扫不出音乐的目录不会加。"),
                # 收藏（T86）在这两处各有一颗 ♥，不写出来用户不会去点（T92 补的）。
                # 措辞分清两只按钮：音乐那颗在**播放列表行尾**、图片那颗在**图片墙底部**。
                "• " + tr("喜欢的音乐和图片都能点一下 ♥ 收藏：音乐的心在播放列表每一行行尾，"
                         "图片的心在图片墙底部；之后用标题行的「只听收藏」、"
                         "图片说明行右端的「只看备注 / 只看收藏 / 显示全部」就只翻这些。"),
                # 自建歌单与图片备注（T140 / 用户反馈「关于」里看不见这两块主要能力）：
                # 两句话只写入口和结果，维护窗口 / 滚动细节留在 README，不再塞进「关于」。
                "• " + tr("音乐可以自建歌单：选中曲目后右键加入已有歌单或新建歌单；"
                         "搜索框右侧的「播放歌单 ▾」用来切换、新建和维护歌单。"),
                "• " + tr("图片可以写文字备注：图片墙底部的「备注」能给当前照片写最多 500 字，"
                         "显示在图片外的固定三行里；配合「只看备注」只看有备注的图片。"),
                # 导出清单（T89 / T97）：说清"给这台电脑上的别的播放器用"就够了。
                # **不许提手机**：清单里存的是本机绝对路径，拷到手机上一条也放不出来。
                "• " + tr("收藏和自建歌单都能导出成曲目清单给这台电脑上的别的播放器用："
                         "「文件」菜单 → 「导出播放列表（M3U / M3U8）…」，"
                         "双击就能用 Windows 媒体播放器 / VLC 打开。"),
                # 物化收藏（T99~T111）：这条路藏在「文件」菜单里，不写出来用户根本不知道
                # 收藏还能变成看得见的文件。措辞只回答"它干什么"，别把三轮比对框、
                # 同名顺序那些实现细节塞进来（细节在 README 的「物化收藏」一节）。
                # 也**不许**出现「封面 / 歌词」两个字：`test_about_mentions_move_and_drag`
                # 断言这句只讲按钮干什么，附属文件是 `mover.companion_files()` 的细节。
                "• " + tr("收藏还能「物化」成普通文件：「文件」菜单 → 「物化收藏（拷贝到收藏目录）…」，"
                         "把收藏的音乐和图片拷贝到你指定的两个目录里，源文件原地不动；"
                         "同名文件不会被覆盖，内容不同就另存一份。"),
                # 歌词（不变量 40）：入口是设置里那颗总开关，不说清「不只有一种来源」
                # 用户会以为它就是本机识别、或者以为繁简转换会改掉原来的歌词文件。
                # 第一句写**自动流程的固定顺序**（T154：本地 → 联网 LRCLIB 一次 → 本机识别），
                # 第二句只回答「不满意时怎么手动换」：入口是歌词卡片的「重新生成」，不是只有联网一条路。
                "• " + tr("歌词按固定顺序自动准备：先找歌曲旁的歌词文件、内嵌标签或参考目录，"
                         "没有再自动在线检索 LRCLIB，仍没有才由本机程序识别生成；并支持中文简繁体转换。"),
                "• " + tr("对当前歌词不满意可点「重新生成」自行选择来源"
                         "（「本地歌词 / 联网（LRCLIB）/ 本地生成」），本地有多份歌词时会先列出让你挑；"
                         "联网只查 LRCLIB 公开 API，仅按歌名 / 艺术家 / 时长查找，不上传音频，并遵守"
                         "其请求频率限制；获取到的歌词仅供个人学习与本地欣赏使用，不得用于商业用途。"),
                # 图片墙缩放 / 全屏（T139 / T55）：不写出来用户不知道滚轮能放大、全屏时音乐还在放。
                "• " + tr("图片墙可用滚轮放大 1~8 倍、放大后左键拖动平移；"
                         "「全屏」只看图片时音乐继续播放。"),
                # 扩展音频格式（可选 FFmpeg）：藏在设置里且默认关闭，不写出来用户不知道。
                "• " + tr("还可按需支持更多音频格式（m4a / aac / wma / ape）："
                         "在设置 →「播放与显示」里打开并按需下载 FFmpeg，默认关闭。"),
                # 多选右键批量操作（T155 / T157）：同样藏在右键菜单里。
                "• " + tr("选中多首后右键可批量操作：加入歌单、并排对比波形、"
                         "批量移动或删除、批量标记为纯音乐。"),
                tr("解码：miniaudio / libsndfile　输出：PortAudio　界面：PySide6　图片：Qt / Pillow"),
                tr("快捷键：空格 播放/暂停，←→ 快退/快进 5 秒，Ctrl+←/→ 上/下一首"),
            ]
        )

    # 「关于」正文宽度：优先 1000px，但不能超过当前屏幕可用宽度。
    # 为什么不能写死 1100：用户在 175% / 200% 缩放的屏幕上，逻辑宽度只有 1097 / 960；
    # QMessageBox 会被屏幕夹窄，而 QLabel 最小宽度仍要 1100，于是右侧整截被裁掉。
    ABOUT_BODY_MAX_W = 1000
    ABOUT_BODY_MIN_W = 560
    ABOUT_BOX_MARGIN = 18
    ABOUT_BOX_RIGHT_MARGIN = 36      # 右边多留一点白，长句不会贴到窗边
    ABOUT_BOX_CHROME_W = 140    # 左右留白 + 图标 + 间距的预算

    def _about_available_width(self) -> int:
        """当前屏幕的可用逻辑宽度（测试里可以 monkeypatch 成 1366 / 960）。"""
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return self.ABOUT_BODY_MAX_W + self.ABOUT_BOX_CHROME_W
        return max(1, int(screen.availableGeometry().width()))

    def _about_body_width(self) -> int:
        """正文宽度：屏幕够宽就用 1000，屏幕窄就跟着收，绝不让窗口顶出屏幕。"""
        room = self._about_available_width() - self.ABOUT_BOX_CHROME_W
        return max(self.ABOUT_BODY_MIN_W, min(self.ABOUT_BODY_MAX_W, room))

    def _about_box(self) -> QMessageBox:
        """建好「关于」那个框（**不** exec：无头测试要用它检查链接与正文）。"""
        box = _AboutBox(self)
        box.setWindowTitle(tr("关于 Symmix"))
        icon = self.windowIcon()
        if not icon.isNull():
            box.setIconPixmap(icon.pixmap(64, 64))
        box.setTextFormat(Qt.RichText)
        box.setText(self._about_body())
        box.setStandardButtons(QMessageBox.Ok)
        layout = box.layout()
        if layout is not None:
            # 左侧常规留白、右侧多留 36px：长句收尾不要贴到窗口右边缘。
            layout.setContentsMargins(
                self.ABOUT_BOX_MARGIN, 16, self.ABOUT_BOX_RIGHT_MARGIN, 16
            )
        label = box.findChild(QLabel, "qt_msgbox_label")
        if label is not None:
            label.setTextFormat(Qt.RichText)
            # 正文很长：先保证折行，再把宽度固定成屏幕能装下的值（min = max）。
            # 以前只设最小宽度 1100 不加最大宽度：屏幕窄于 1143 时 QMessageBox 被夹窄，
            # QLabel 却仍按 1100 排版，右侧文字直接被裁掉（用户截图反馈）。
            label.setWordWrap(True)
            label.setStyleSheet(f"font-size: {typography.FONT_ABOUT_PX}px;")
            body_w = self._about_body_width()
            label.setFixedWidth(body_w)
            label.setTextInteractionFlags(
                label.textInteractionFlags() | Qt.LinksAccessibleByMouse
            )
            label.setOpenExternalLinks(False)     # 交给下面这一支，走 headless 判断
            label.linkActivated.connect(self._open_project_page)
            box.attach_body(label)
        return box

    def _about(self) -> None:
        """「关于」：作者、许可、项目主页（可点）、这程序到底能干什么。

        为什么不直接用 `QMessageBox.about()`：那个静态函数弹出的正文里，
        `<a href>` 只是一个**看得见、点不动**的链接（内部 QLabel 默认
        `openExternalLinks=False` 又没人接 `linkActivated`）。用户点了没反应，
        比不放链接更糟。所以自己建一个 QMessageBox（`_about_box()`），
        拿到那个正文 QLabel，把 `linkActivated` 接到 `_open_project_page()`。
        """
        box = self._about_box()
        if headless():
            return          # 不变量 8：自动化测试里 exec 模态框会一直卡着
        box.exec()

    def _open_project_page(self, url: str = "") -> bool:
        """点「关于」里那条链接：用系统默认浏览器打开项目主页。

        无头环境 / 打不开（没有默认浏览器、非 Windows）时返回 False 并在状态栏
        说一句，别让用户点了没反应就以为链接是假的。
        """
        target = (url or PROJECT_URL).strip()
        if open_url(target):
            return True
        if not headless():
            self.set_status(
                trf("没能打开浏览器：请手动访问 {url}", url=target),
                seconds=self._status_seconds(),
            )
        return False

    def shortcuts_dialog(self) -> ShortcutsDialog:
        """建一个「快捷键一览」窗口（**不** exec：无头测试要用它检查内容）。"""
        return ShortcutsDialog(self)

    def show_shortcuts(self) -> None:
        """F1 / 菜单「帮助 → 快捷键一览」：模态弹出一页，Esc 或「知道了」关掉。

        弹窗前必须过 `util.headless()`（不变量 8）：自动化测试里 exec 一个模态框
        会一直卡在那里等鼠标，用例永远不返回。
        """
        if headless():
            return
        self.shortcuts_dialog().exec()

    # ------------------------------------------------------------ 设置
    def _color_name(self, slot: str) -> str:
        """这个位置（"wave" 动态波形 / "bar" 整曲波形）**现在**该用哪个预设名。

        配置里可能是 `"random"`（哨兵值）：那就返回"这一次抽到的"那个预设。
        抽签结果只在内存里（`_random_colors`），换主题 / 重算 QSS 时还会用到它 ——
        否则每换一次主题都会退回护眼绿，用户看到的就是"随机只活了几秒"。
        """
        key = self._COLOR_KEYS[slot]
        name = str(self.cfg.get(key, self._COLOR_DEFAULTS[slot]) or "").strip().lower()
        if name != theme.RANDOM_PRESET:
            return name
        picked = str(self._random_colors.get(slot) or "")
        if picked not in theme.WAVE_PRESETS:
            picked = self._pick_random(slot)
            self._random_colors[slot] = picked
        return picked

    _COLOR_KEYS = {"wave": "viz_color_wave", "bar": "viz_color_bar", "accent": "ui_accent"}
    _COLOR_DEFAULTS = {
        "wave": theme.DEFAULT_WAVE_COLOR,
        "bar": theme.DEFAULT_BAR_COLOR,
        "accent": theme.DEFAULT_UI_ACCENT,
    }

    def _pick_random(self, slot: str, *, avoid: str = "") -> str:
        """从 18 个预设里抽一个，尽量别抽到"现在这个"和"另外两处正在用的那两个"。

        为什么要避开别的位置：三处同时变成同一个色的话，动态波形和整曲波形就只能靠
        形状分辨，按钮和波形也糊在一起；程序刚启动时那一次抽签也是这么保证的。
        """
        others = {str(self._random_colors.get(slot) or ""), avoid}
        others.update(
            v for k, v in self._random_colors.items() if k != slot and v in theme.WAVE_PRESETS
        )
        pool = [key for key in theme.WAVE_PRESET_ORDER if key not in others]
        if not pool:                     # 万一把 12 个都排除了，也得给一个
            pool = list(theme.WAVE_PRESET_ORDER)
        return random.choice(pool)

    def _paint_wave_colors(self, mode=None) -> None:  # noqa: ANN001
        """把两处波形（含「对比」面板）画成该有的颜色。

        「对比」面板里那一摞也是整曲波形，跟着 `viz_color_bar` 走 —— 一屏只出现
        一种静态波形色，否则同一时刻的波峰换个颜色，看着像"另一首更响"。
        认不出的预设名（手改 config.json 写错）由 `theme.wave_preset()` 退回护眼绿。
        """
        wave = theme.wave_preset(self._color_name("wave"), mode)
        bar = theme.wave_preset(self._color_name("bar"), mode)
        if hasattr(self, "viz"):
            self.viz.set_color(wave)
            self.viz.update()
        if hasattr(self, "waveform"):
            self.waveform.set_color(bar)
        if hasattr(self, "next_panel"):
            self.next_panel.set_color(bar)
            self.next_panel.update()

    def _apply_wave_colors(self) -> None:
        """按配置把波形配色落到控件上，并决定要不要开「随机换色」那个定时器。"""
        self._paint_wave_colors()
        self._sync_random_timer()

    # ------------------------------------------------------------ 歌词（T113）
    def _lyrics_root(self) -> str:
        """歌词汇总目录：配置为空 = `<程序目录>\\data\\lyrics`（和 favorites.json 同一层）。"""
        raw = str(self.cfg.get("lyrics_root", "") or "").strip()
        if raw:
            return os.path.abspath(os.path.expanduser(raw))
        base = os.path.dirname(os.path.abspath(self.cfg.path)) or "."
        return os.path.join(data_dir(base), lrc.LYRICS_DIRNAME)

    def _lyrics_ref_root(self) -> str:
        """「用户指定的参考歌词目录」（可选，T121 续）；留空 = 不去找参考歌词。"""
        raw = str(self.cfg.get("lyrics_ref_root", "") or "").strip()
        if raw:
            return os.path.abspath(os.path.expanduser(raw))
        return ""

    def _reference_index(self) -> dict[str, list["lrc.ReferenceEntry"]]:
        """参考歌词目录的 `名字 → [候选, …]` 索引（按目录缓存，设置改了才重扫）。"""
        root = self._lyrics_ref_root()
        if not root:
            return {}
        key = os.path.normcase(root)
        if self._lyrics_ref_cache_root != key:
            self._lyrics_ref_cache_root = key
            self._lyrics_ref_index = lrc.build_reference_index(root)
        return self._lyrics_ref_index

    def _reference_lookup(self, path: str):  # noqa: ANN201 - lyrics.ReferenceLookup
        """查参考歌词并带回歧义信息（T132）：候选分不清时 `path` 为空。"""
        root = self._lyrics_ref_root()
        if not root:
            return lrc.ReferenceLookup()
        title, artist = self._track_meta(path)
        return lrc.lookup_reference_lyrics(
            path, root, title=title, artist=artist, index=self._reference_index()
        )

    def _find_reference_lyrics(self, path: str) -> str:
        return self._reference_lookup(path).path

    def _note_reference_ambiguity(self, path: str, lookup) -> None:
        """参考目录里同名候选无法确认时说明一句（T132）；只在用户看到的这一首上说一次。"""
        key = self._lyrics_key(path)
        count = int(getattr(lookup, "ambiguous", 0) or 0)
        if getattr(lookup, "path", "") or count <= 0:
            if self._lyrics_ref_ambiguous_key == key:
                self._lyrics_ref_ambiguous_key = ""
                self._lyrics_ref_ambiguous_count = 0
                self._lyrics_ref_ambiguous_announced = ""
            return
        self._lyrics_ref_ambiguous_key = key
        self._lyrics_ref_ambiguous_count = count
        signature = f"{key}|{count}"
        if signature == self._lyrics_ref_ambiguous_announced:
            return
        self._lyrics_ref_ambiguous_announced = signature
        self.set_status(trf(
            "参考歌词目录里有 {n} 份同名候选，无法确认哪一份对应这首歌："
            "这次没有自动采用（不会随便挑一份）；可以整理参考目录，或点「重新生成」选择其他来源",
            n=count,
        ))

    def _lyrics_show(self) -> bool:
        """「开启歌词功能」总开关（T116：显示面板 + 自动识别是同一件事）。

        默认**关**（T113）：没有歌词的曲子不该白占 112px。
        """
        return bool(self.cfg.get("lyrics_enabled", False))

    def _lyrics_color(self) -> str:
        """当前句的颜色：默认跟随**界面强调色**（含"随机"抽到的那一次）。"""
        name = str(self.cfg.get("lyrics_color", "") or "").strip().lower()
        mode = theme.mode()
        if not name or name == theme.RANDOM_PRESET:
            return theme.wave_preset(self._color_name("accent"), mode)
        return theme.wave_preset(name, mode)

    def _apply_lyrics_style(self, path: str | None = None) -> None:
        """把颜色推给歌词面板与图片备注条（T140 修订：备注「当前行」跟歌词同一套色链）。

        时间轴一律按歌词原样显示（T136 起全局偏移已删）。备注条不是歌词，但用户要求
        「歌词当前句加粗 + 主窗口配色，备注也做类似的颜色设置」，所以两处必须从
        `_lyrics_color()` 取同一个值 —— 换主题 / 强调色随机轮换时才不会一边变一边不变。
        """
        color = self._lyrics_color()
        panel = getattr(self, "lyrics_panel", None)
        if panel is not None:
            panel.set_color(color)
        note = getattr(self, "slide_note", None)
        if note is not None:
            note.set_accent(color)

    def _lyrics_title_for(self, path: str | None = None) -> str:
        """进度消息里显示的歌曲名：当前曲目用标题，否则退回文件名。"""
        raw = str(path or "")
        track = self.playlist.current
        current = str(getattr(track, "path", "") or "") if track is not None else ""
        if not raw:
            raw = current
        if raw and current and self._lyrics_key(raw) == self._lyrics_key(current):
            title = str(getattr(track, "title", "") or "").strip()
            if title:
                return title
        if raw:
            title = os.path.splitext(os.path.basename(raw))[0].strip()
            if title:
                return title
        return tr("当前歌曲")

    def _lyrics_script(self) -> str:
        """本机生成歌词用的字形（T119 / T135）：`"simplified"`（默认）/ `"traditional"`。

        只管本机识别**之后**生成的新歌词（任务启动时读一次）；旁挂 / 内嵌 / 参考 /
        联网歌词按原文保存。认不出的值回默认简体（`normalize_setting`），
        绝不因为手改了 `config.json` 就抛异常或写坏歌词。
        """
        return zhconv.normalize_setting(
            self.cfg.get("lyrics_script", zhconv.SCRIPT_DEFAULT)
        )

    def _lyrics_start_delay(self) -> int:
        """开唱后再自动识别的等待秒数（10~30，默认 15；读的时候也夹一道）。"""
        return int(round(clamp_number(
            self.cfg.get("lyrics_start_delay", LYRICS_START_DELAY),
            low=LYRICS_START_DELAY_MIN,
            high=LYRICS_START_DELAY_MAX,
            fallback=LYRICS_START_DELAY,
        )))

    def _lyrics_online_sources(self) -> list[str]:
        """联网源清单：程序内置、写死的唯一公开源 LRCLIB（T152）。"""
        return list(lyrics_online.DEFAULT_SOURCES)

    def _lyrics_online_enabled(self) -> bool:
        """联网歌词是否可用：只看「开启歌词功能」总开关；触发永远是手动的。"""
        return bool(self._lyrics_show())

    def _track_duration(self, path: str) -> float:
        key = fav_store.path_key(path)
        for track in list(self.playlist.tracks) + list(self._all_tracks):
            if fav_store.path_key(track.path) == key:
                try:
                    return float(getattr(track, "duration", 0.0) or 0.0)
                except (TypeError, ValueError):
                    return 0.0
        return 0.0

    def _online_meta(self, path: str) -> tuple[str, str, float]:
        """联网查询的元数据：标题 / 艺术家 / 时长（绝不包含音频内容）。"""
        title, artist = self._track_meta(path)
        title = str(title or "").strip()
        artist = str(artist or "").strip()
        if not artist and " - " in title:
            left, right = title.split(" - ", 1)
            if left.strip() and right.strip():
                artist, title = left.strip(), right.strip()
        return title, artist, self._track_duration(path)

    def _online_extra_meta(self, path: str) -> tuple[str, str]:
        """联网查询的辅助元数据：(文件名主干, 本机专辑标签)（T163，只用于元数据修复 / 印证）。"""
        stem = os.path.splitext(os.path.basename(str(path or "")))[0]
        album = ""
        key = fav_store.path_key(path)
        for track in list(self.playlist.tracks) + list(self._all_tracks):
            if fav_store.path_key(track.path) == key:
                album = str(getattr(track, "album", "") or "").strip()
                break
        return stem, album

    def _online_hypotheses(self, path: str) -> list[tuple[str, str]]:
        """联网查询的 (歌名, 歌手) 假设列表（T163 规则在 `lyrics_online.metadata_hypotheses`）。"""
        title, artist, _duration = self._online_meta(path)
        stem, _album = self._online_extra_meta(path)
        return lyrics_online.metadata_hypotheses(title, artist, stem)

    def _online_display_title(self, path: str) -> str:
        """状态行 / 提示里显示的标题（标签缺失时用文件名修复出来的那个）。"""
        hypotheses = self._online_hypotheses(path)
        if hypotheses:
            return hypotheses[0][0]
        title, _artist, _duration = self._online_meta(path)
        if str(title or "").strip():
            return str(title).strip()
        return os.path.splitext(os.path.basename(str(path or "")))[0]

    def _set_lyrics_wanted(self, on: bool) -> None:
        """这首歌该不该露歌词面板（配置关掉时恒为假）。"""
        want = bool(on) and self._lyrics_show()
        changed = want != self._lyrics_wanted
        self._lyrics_wanted = want
        self._apply_lyrics_geometry()
        if changed:
            self._schedule_fit()

    def _apply_lyrics_geometry(self) -> None:
        """按"常规 / 对比"两种模式给歌词面板定高；不够高就整个收起。

        对比模式的高度是 `_fit_compare_frame()` 算好放在 `_lyrics_fit_h` 里的
        （优先级最低的一笔）：这里只负责照着执行，别自己再估一遍 ——
        两个地方各算一次，总有一个会把波形顶到播放列表上（T23）。
        """
        panel = getattr(self, "lyrics_panel", None)
        if panel is None:
            return
        if not self._lyrics_wanted:
            if not panel.isHidden():
                panel.setVisible(False)
            return
        compare = bool(getattr(self, "chk_compare", None) and self.chk_compare.isChecked())
        height = self._lyrics_fit_h if compare else self.LYRICS_HEIGHT
        if height < self.LYRICS_MIN_H:
            if not panel.isHidden():
                panel.setVisible(False)
            return
        panel.setMinimumHeight(int(height))
        panel.setMaximumHeight(int(height))
        # 判 `isHidden()` 而不是 `isVisible()`：主窗口还没显示时（自动化测试、启动过程）
        # 子控件的 `isVisible()` 恒为假，照着它判断就永远不会真的 show / hide。
        if panel.isHidden():
            panel.setVisible(True)

    def _track_meta(self, path: str) -> tuple[str, str]:
        """这首歌的（标题, 艺术家）：写进生成的 LRC 头部，方便用户自己核对。"""
        key = fav_store.path_key(path)
        for track in list(self.playlist.tracks) + list(self._all_tracks):
            if fav_store.path_key(track.path) == key:
                return track.title, str(getattr(track, "artist", "") or "")
        return os.path.splitext(os.path.basename(path))[0], ""

    def _lyrics_prompt(self, path: str) -> str:
        """给 whisper.cpp 的初始提示词（歌名 / 演唱者，T120）。

        实测片头没人唱的那几秒最容易编出「制作公司 : 某某」「吉他:某某」这类
        片尾字幕；把正确的标题喂给它，多少能压住一些。**不是万能药**：
        唱段本身听不清（快歌 / 方言 / 伴奏很大）时照样会错，用户仍可以用
        面板上的「编辑歌词」自己改。
        """
        title, artist = self._track_meta(path)
        title = str(title or "").strip()
        if not title:
            return ""
        artist = str(artist or "").strip()
        if self._lyrics_language(path) == asr.AUTO_LANGUAGE:
            if artist:
                return f'The following are the lyrics of the song "{title}" by {artist}.'
            return f'The following are the lyrics of the song "{title}".'
        if artist:
            return f"以下是普通话歌曲《{title}》的歌词，演唱者：{artist}。"
        return f"以下是普通话歌曲《{title}》的歌词。"

    def _lyrics_language(self, path: str) -> str:
        """识别语言（T121）：歌名 / 文件名里有汉字 → `zh`，纯拉丁 → `auto`。

        实测《Song C》在 `-l zh` 下前 2 分钟只吐「中文字幕提供」等幻觉
        （全被过滤掉，屏幕上从 2:00 才开始有词），`-l en` / `-l auto` 从 0 秒就好。
        中文歌不能用 `auto`（会被猜成拉丁语），所以只在完全没汉字时放开。
        """
        title, artist = self._track_meta(path)
        name = os.path.splitext(os.path.basename(str(path or "")))[0]
        return asr.guess_language(title, artist, name)

    def _lyrics_key(self, path: str) -> str:
        return lyr_store.path_key(path)

    def _lyrics_is_current(self, path: str) -> bool:
        track = self.playlist.current
        current = str(getattr(track, "path", "") or "") if track is not None else ""
        return bool(current) and self._lyrics_key(current) == self._lyrics_key(path)

    def _lyrics_job_for(self, path: str):
        return self._lyrics_jobs.get(self._lyrics_key(path))

    def _lyrics_job_running(self, path: str) -> bool:
        """这首歌的识别线程是不是真的在跑（已退出 / 已析构都算没有）。"""
        job = self._lyrics_job_for(path)
        if job is None:
            return False
        try:
            return bool(job.isRunning())
        except Exception:              # noqa: BLE001 - 已析构的假线程
            return False

    def _lyrics_queued(self, path: str) -> bool:
        key = self._lyrics_key(path)
        return any(self._lyrics_key(p) == key for p, _force in self._lyrics_queue)

    def _lyrics_queue_ahead(self, path: str) -> int:
        """排队的这首歌前面还有几首（正在跑 + 更早排队的，按 FIFO 顺序）。

        用户要的“合理的排队提醒”就是这个数：只说“排队中”看不出还要等多久，
        尤其并行 3 路时排在第 2 位和第 12 位体感差很多。等待队列**不插队**：
        正在跑的和更早排队的都算在前面，前面完成一首这个数就减 1。
        """
        key = self._lyrics_key(path)
        running = 0
        for job in list(self._lyrics_jobs.values()):
            try:
                if job.isRunning():
                    running += 1
            except Exception:          # noqa: BLE001 - 已析构的假线程
                pass
        for index, (queued_path, _force) in enumerate(self._lyrics_queue):
            if self._lyrics_key(queued_path) == key:
                return running + index
        return 0

    def _lyrics_work_active(self) -> bool:
        """还有没有在跑或排队的歌词识别任务（没有时状态栏不该被进度占着）。"""
        for job in list(self._lyrics_jobs.values()):
            try:
                if job.isRunning():
                    return True
            except Exception:          # noqa: BLE001
                pass
        return bool(self._lyrics_queue)

    def _lyrics_duration_text(self, seconds: float) -> str:
        """把估算秒数写成粗粒度时长（5 秒一档 / 整分钟），不给用户假精度（T128）。"""
        try:
            value = max(0.0, float(seconds))
        except (TypeError, ValueError):
            value = 0.0
        if value < 60.0:
            step = max(5, int((value + 4.999) // 5.0) * 5)
            if step >= 60:
                return trf("{minutes} 分钟", minutes=1)
            return trf("{seconds} 秒", seconds=step)
        minutes = max(1, int(round(value / 60.0)))
        return trf("{minutes} 分钟", minutes=minutes)

    def _lyrics_timing_texts(self, path: str) -> tuple[str, str]:
        """这一路识别的 `(已用 m:ss, 估算剩余时长)`；没有计时 / 估不出来时给空串。"""
        if not path:
            return "", ""
        timing = self._lyrics_timing.get(self._lyrics_key(path))
        if timing is None:
            return "", ""
        elapsed = timing.elapsed_text()
        remain = timing.remaining_seconds()
        return elapsed, (self._lyrics_duration_text(remain) if remain is not None else "")

    def _lyrics_timing_suffix(self, key: str) -> str:
        """状态行里跟在百分比后面的那一段（全量 / 估算中）。"""
        timing = self._lyrics_timing.get(key)
        if timing is None:
            return ""
        elapsed = timing.elapsed_text()
        remain = timing.remaining_seconds()
        if remain is not None:
            return " · " + trf(
                "已用 {elapsed} · 预计还需约 {remaining}",
                elapsed=elapsed, remaining=self._lyrics_duration_text(remain),
            )
        return " · " + trf("已用 {elapsed} · 估算中", elapsed=elapsed)

    def _lyrics_timing_tick(self) -> None:
        """每秒把当前曲目的「已用 / 预计还需」推到面板（百分比没变也要走字）。"""
        track = self.playlist.current
        path = str(getattr(track, "path", "") or "") if track is not None else ""
        if not path or not self._lyrics_is_current(path):
            return
        key = self._lyrics_key(path)
        job = self._lyrics_jobs.get(key)
        try:
            running = bool(job is not None and job.isRunning())
        except Exception:          # noqa: BLE001 - 已析构的假线程
            running = False
        if not running:
            return
        self._show_lyrics_progress(self._lyrics_progress_by_path.get(key, 0), path=path)

    def _lyrics_status_summary(self) -> str:
        """左下角那行“歌词识别汇总”：几首在跑、歌名、百分比 / 剩余，再加排队数/当前顺位。"""
        items: list[str] = []
        for key, job in list(self._lyrics_jobs.items()):
            try:
                if not job.isRunning():
                    continue
            except Exception:          # noqa: BLE001
                continue
            path = str(getattr(job, "path", "") or key)
            title = self._lyrics_title_for(path)
            percent = int(self._lyrics_progress_by_path.get(key, 0))
            item = trf("{title} {percent}%", title=title, percent=percent)
            timing = self._lyrics_timing.get(key)
            remain = timing.remaining_seconds() if timing is not None else None
            if remain is not None:
                item += trf(
                    " · 剩约 {remaining}",
                    remaining=self._lyrics_duration_text(remain),
                )
            items.append(item)
        running = len(items)
        queued = len(self._lyrics_queue)
        if running:
            text = trf(
                "歌词识别进行中：{count} 首（{items}）",
                count=running,
                items=i18n.join_text(" · ", items),
            )
            if queued:
                text += trf(" · 排队 {count} 首", count=queued)
            return text
        if queued:
            current = self.playlist.current
            cpath = str(getattr(current, "path", "") or "") if current is not None else ""
            ahead = self._lyrics_queue_ahead(cpath) if cpath and self._lyrics_queued(cpath) else 0
            return trf(
                "排队等待本机识别歌词…（前面还有 {ahead} 首，前面的识别完成后会自动开始，可以继续干别的）",
                ahead=ahead,
            )
        return ""

    def _status_message_blocks_lyrics(self) -> bool:
        """当前状态栏是不是正被一条“别的操作”的消息占着（临时或钉住）。

        临时消息（扫描进度 / 删除回执…）到点由 `_status_timer` 收回，届时
        `_refresh_status()` 会自动把歌词汇总接回来；`seconds=0` 的错误类消息
        一直钉着，期间绝不能拿进度把它冲掉（不变量 6）。
        """
        if getattr(self, "_status_kind", "") != "message":
            return False
        if not self.status_label.text().strip():
            return False
        timer = getattr(self, "_status_timer", None)
        if timer is not None and timer.isActive():
            return True
        return bool(getattr(self, "_status_pinned", False))

    def _show_lyrics_status_text(self, text: str, key: str | None = None) -> None:
        """写一条“歌词实时状态”（不是普通回执）：不钉住、可被别的操作临时顶掉。"""
        self.set_status(text, seconds=0)
        self._status_kind = "lyrics"
        self._status_pinned = False
        self._lyrics_status_key = key

    def _refresh_lyrics_status(self) -> None:
        """按当前任务重画歌词进度：有任务且没被别的消息占着就显示汇总，否则让位/收起。"""
        if self._lyrics_work_active():
            if not self._status_message_blocks_lyrics():
                summary = self._lyrics_status_summary()
                if summary:
                    self._show_lyrics_status_text(summary)
            return
        if getattr(self, "_status_kind", "") == "lyrics" or self._lyrics_status_key is not None:
            self._lyrics_status_key = None
            self._set_auto_status("")

    def _lyrics_status_tick(self) -> None:
        """定时刷新歌词汇总（`_on_poll` 每 `LYRICS_STATUS_TICKS` 拍调一次）。"""
        self._refresh_lyrics_status()

    def _drop_queued(self, path: str) -> None:
        key = self._lyrics_key(path)
        self._lyrics_queue = [
            item for item in self._lyrics_queue if self._lyrics_key(item[0]) != key
        ]

    def _purge_lyrics_for_deleted_track(self, path: str) -> None:
        """文件被用户删掉了：这首曲目的歌词任务、等待状态、记录和歌词文件一起清掉。

        三条边界：
        * **正在识别** → `requestInterruption()` 并摘掉引用；线程可能还会迟到地发
          进度 / `done`，记进 `_lyrics_cancelled` 后一律忽略，绝不把刚删掉的歌重新
          写回歌词目录；
        * **排队中 / 开唱后自动识别倒计时** → 一起撤掉，不能过几秒又起一个任务；
        * **对照表里分析过**（有词、手改副本、纯音乐、失败次数都算）→
          `LyricsStore.remove()` 删记录，并把 `rel` 与 `base_rel` 两份歌词文件
          （程序生成 / 收集的 + 用户 edit 的副本）一起删掉。
        """
        key = self._lyrics_key(path)
        if not key:
            return
        # 开唱后再自动识别的倒计时：删掉的正是这一首就整条作废。
        if key == self._lyrics_wait_key:
            self._lyrics_wait_key = ""
            self._lyrics_wait_path = ""
            self._lyrics_wait_elapsed = 0.0
            self._lyrics_wait_clock = time.monotonic()
        if key == self._lyrics_wait_consumed_key:
            self._lyrics_wait_consumed_key = ""
        # 正在排队等空位的：立刻摘出队列。
        self._drop_queued(path)
        # 正在跑的识别线程：叫停并从活动表里摘掉（之后迟到的信号按 key 忽略）。
        job = self._lyrics_jobs.pop(key, None)
        if job is not None:
            self._lyrics_cancelled.add(key)
            try:
                job.requestInterruption()
            except Exception:          # noqa: BLE001 - 已析构的假线程 / 测试替身
                pass
            if self._lyrics_job is job:
                self._lyrics_job = None
        self._lyrics_progress_by_path.pop(key, None)
        self._lyrics_timing.pop(key, None)
        self._lyrics_cache.pop(key, None)
        online_job = self._online_jobs.pop(key, None)
        if online_job is not None:
            try:
                online_job.requestInterruption()
            except Exception:          # noqa: BLE001
                pass
        self._drop_online_queued(path)
        self._online_candidates.pop(key, None)
        self._online_force.discard(key)
        self._online_attempted.discard(key)
        self._drop_instrumental_sample(path)
        self._lyrics_pending_local.pop(key, None)
        self._lyrics_regenerating.discard(key)
        if self._lyrics_status_key == key:
            self._lyrics_status_key = None
        # 记录（含纯音乐 / 失败次数）+ 歌词文件（含手改副本和原版）一起删掉。
        self.lyrics.remove(path)
        self._lyrics_index_save_error()
        self._lyrics_source_announced = ""

    def _check_lyrics_files_health(self) -> None:
        """轮询兜底：正在处理 / 正在等的歌，文件被用户在资源管理器里删了就清干净。

        只看"**父目录还在、文件没了**"这一种：整个盘拔掉 / 网络盘掉线时目录本身
        就不在，不能把歌词当作用户删除（和目录体检同一条边界）。
        """
        candidates: dict[str, str] = {}
        for key, job in list(getattr(self, "_lyrics_jobs", {}).items()):
            path = str(getattr(job, "path", "") or key)
            if path:
                candidates[self._lyrics_key(path)] = path
        for queued_path, _force in list(getattr(self, "_lyrics_queue", [])):
            if queued_path:
                candidates[self._lyrics_key(queued_path)] = queued_path
        if self._lyrics_wait_path:
            candidates[self._lyrics_key(self._lyrics_wait_path)] = self._lyrics_wait_path
        track = self.playlist.current
        current = str(getattr(track, "path", "") or "") if track is not None else ""
        if current:
            candidates.setdefault(self._lyrics_key(current), current)
        purged = False
        for key, path in list(candidates.items()):
            if os.path.isfile(path):
                continue
            parent = os.path.dirname(os.path.abspath(path))
            if parent and os.path.isdir(parent):
                self._purge_lyrics_for_deleted_track(path)
                purged = True
        if purged:
            self._refresh_lyric_status()
            self._refresh_lyrics_status()

    def _lyrics_device(self) -> str:
        """本机识别用哪块设备：配置写 GPU 也要真探测到 NVIDIA 显卡才用，否则退回 CPU。"""
        device = hardware.normalize_device(self.cfg.get("lyrics_device", "cpu"))
        if device == hardware.DEVICE_GPU and not hardware.gpu_available():
            return hardware.DEVICE_CPU
        return device

    def _handle_gpu_fallback(self) -> str:
        """GPU 识别启动失败（CUDA 被系统安全策略拦截 / 显卡不可用）后切回 CPU（T126）。

        用户把设置改成 GPU，可这台机器上 whisper.cpp 的 CUDA 进程根本起不来：
        任务层会自动用 CPU 再跑一遍（歌词不能因此卡死），但**界面与配置必须同时
        回到 CPU** —— 否则设置里写着 GPU、实际每次都先失败再退，用户既不知道
        为什么慢，也不知道该怎么改回去。返回给用户看的那句话（调用方可以拼进
        回执里；提示条由这里直接钉住，避免被生成歌词的普通状态回执顶掉）。
        """
        text = tr(
            "系统暂时无法使用 GPU 识别（CUDA 运行时被系统安全策略拦截或显卡不可用）："
            "已自动改用 CPU 完成这首歌，并把识别设备切换为 CPU。"
        )
        if hardware.normalize_device(self.cfg.get("lyrics_device", "cpu")) == hardware.DEVICE_GPU:
            self.cfg.set("lyrics_device", hardware.DEVICE_CPU)
            self._flush_config()
            # 设置窗口如果正开着，下拉框也当场回到 CPU（不能等用户关掉重开）。
            dialog = getattr(self, "_settings_dialog", None)
            if dialog is not None and hasattr(dialog, "sync_lyrics_device"):
                try:
                    dialog.sync_lyrics_device(hardware.DEVICE_CPU)
                except Exception:                 # noqa: BLE001 - 窗口已在关闭 / 是测试替身
                    pass
            self.show_notice(text, side="music", seconds=0)
        return text

    def _lyrics_gpu_fallback_now(self, _path: str = "") -> None:
        """后台线程一发现 GPU 不可用就调这里：立刻切配置并提醒，不等整首 CPU 跑完。"""
        self._handle_gpu_fallback()

    def _lyrics_ready(self) -> bool:
        """所选设备的识别组件是否齐全（默认走无参 CPU 检查，老测试的 monkeypatch 仍有效）。"""
        if self._lyrics_device() == hardware.DEVICE_GPU:
            return asr.ready("gpu")
        return asr.ready()

    def _lyrics_component_mb(self) -> int:
        """所选设备第一次会自动下载多少 MB（状态行 / 面板提示共用）。"""
        return downloader.component_mb(self._lyrics_device())

    def _lyrics_parallel_limit(self) -> int:
        """同时最多几路识别（1~5，默认 2）：手改 config.json 也夹回区间（同 T68）。"""
        return int(clamp_number(
            self.cfg.get("lyrics_parallel", LYRICS_PARALLEL_DEFAULT),
            low=LYRICS_PARALLEL_MIN,
            high=LYRICS_PARALLEL_MAX,
            fallback=LYRICS_PARALLEL_DEFAULT,
        ))

    def _online_parallel_limit(self) -> int:
        """同时最多几路联网搜索（T152 起 1~5，默认 2）：手改 config.json 也夹回区间。"""
        return int(clamp_number(
            self.cfg.get("lyrics_online_parallel", LYRICS_ONLINE_PARALLEL_DEFAULT),
            low=LYRICS_ONLINE_PARALLEL_MIN,
            high=LYRICS_ONLINE_PARALLEL_MAX,
            fallback=LYRICS_ONLINE_PARALLEL_DEFAULT,
        ))

    @staticmethod
    def _file_stamp(path: str) -> tuple[int, int]:
        """音频的 `(mtime_ns, size)`；读不到给 `(0, 0)`（盘拔了就当指纹变了）。"""
        try:
            info = os.stat(path)
            return (int(info.st_mtime_ns), int(info.st_size))
        except OSError:
            return (0, 0)

    def _lyrics_cache_get(self, path: str, key: str):
        """内存缓存命中：音频指纹对不上就作废（T131）。"""
        item = self._lyrics_cache.get(key)
        if item is None:
            return None
        stamp, parsed = item
        if stamp != self._file_stamp(path):
            self._lyrics_cache.pop(key, None)
            return None
        return parsed

    def _lyrics_index_save_error(self) -> bool:
        """歌词对照表写入失败就当场说明（同 `_flush_config()` 的规矩，T73 / T131）。

        `LyricsStore.save()` 返回 bool、绝不抛异常；不把 `last_error` 说出来，用户
        只会看到“歌词明明写好了、重启却认不出来”或者“纯音乐标记又没了”。
        """
        reason = str(getattr(self.lyrics, "last_error", "") or "").strip()
        if not reason:
            return False
        msg = trf(
            "歌词文件已写好，但歌词对照表 index.json 没能保存：{reason}"
            "（重启后可能认不出这份歌词；检查歌词目录的写权限 / 磁盘空间）",
            reason=reason,
        )
        self.show_notice(msg, side="music", seconds=0)
        self.set_status(msg, seconds=0)
        return True

    def _local_lyrics_sources(self, path: str) -> list["lrc.LocalLyricsSource"]:
        """只读探测这首歌的全部本地来源（内嵌 → 旁边文件 → 参考目录，T154）。"""
        title, artist = self._track_meta(path)
        lookup = self._reference_lookup(path)
        if self._lyrics_is_current(path):
            self._note_reference_ambiguity(path, lookup)
        return lrc.collect_local_lyrics_sources(
            path,
            title=title,
            artist=artist,
            reference_path=lookup.path,
        )

    def _remember_local_candidates(
        self, path: str, sources: list["lrc.LocalLyricsSource"]
    ) -> list[dict]:
        """把候选集合记进内存与 `index.json`（只记元数据，不写歌词）。"""
        candidates = [item.to_dict() for item in sources]
        key = self._lyrics_key(path)
        if len(candidates) > 1:
            self._lyrics_pending_local[key] = candidates
        else:
            self._lyrics_pending_local.pop(key, None)
        if self.lyrics.remember_local_candidates(
            path, candidates, signature=lrc.local_sources_signature(sources)
        ):
            self._lyrics_index_save_error()
        return candidates

    @staticmethod
    def _local_source_key(candidate: dict) -> str:
        key = str(candidate.get("key") or "")
        if key:
            return key
        kind = str(candidate.get("kind") or "")
        raw = os.path.normcase(os.path.abspath(str(candidate.get("path") or "")))
        return f"{kind}:{raw}" if kind and raw else ""

    def _stored_local_choice(
        self, path: str, usable: list["lrc.LocalLyricsSource"]
    ) -> "lrc.LocalLyricsSource | None":
        """用户确认过、而且这一份现在还在候选里的那一个来源。"""
        record = self.lyrics.local_choice(path)
        if not record:
            return None
        wanted = self._local_source_key(record)
        for source in usable:
            if source.key == wanted:
                return source
        return None

    def _adopt_local_source(
        self,
        path: str,
        source: "lrc.LocalLyricsSource",
        usable: list["lrc.LocalLyricsSource"] | None = None,
    ):  # noqa: ANN201 - Lyrics | None
        """把选中的那一份本地来源抄进歌词目录并记住选择。"""
        payload = source.to_dict()
        payload["state"] = source.kind
        parsed = self._collect_source_lyrics(
            path, kind=source.kind, payload=payload,
            candidates=[item.to_dict() for item in (usable or [source])],
        )
        if parsed is not None and not parsed.empty:
            self._lyrics_pending_local.pop(self._lyrics_key(path), None)
        return parsed

    def _load_lyrics(self, path: str, *, force: bool = False):  # noqa: ANN201 - Lyrics | None
        """按优先级取这首歌的歌词（T154）。

        0. 已有镜像（对照表里新鲜的记录）—— **用户手改副本 / 已确认的选择永远优先**，
           不会被新出现的本地来源顶掉；
        1. 内嵌歌词；2. 歌曲旁边的同名文件；3. 参考歌词目录；
           只有一份就直接采用，有多份且还没确认过 → 只记候选、不擅自挑一份；
        4. 以上都没有 → 交给「开唱等待 → 联网 LRCLIB → 本机识别」那条自动流程。
        读到的第一份会**抄进汇总目录**并记账，之后就走"查表"这条快路。
        """
        key = lyr_store.path_key(path)
        # 被判 / 被用户标成「纯音乐」的歌就是没有歌词：哪怕它旁边还躺着一份 .lrc、
        # 或音频里有内嵌歌词，也不许自动再收进来把纯音乐说明盖掉（T128）。
        if self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL:
            self._lyrics_cache.pop(key, None)
            return None
        # 用户确认「重新生成」之后、新结果落盘之前：不许把旁边 `.lrc` / 内嵌 /
        # 参考目录里的旧歌词自动收回来顶掉正在重建的那一份（T147）。
        if key in self._lyrics_regenerating:
            self._lyrics_cache.pop(key, None)
            return None
        if not force:
            hit = self._lyrics_cache_get(path, key)
            if hit is not None:
                return hit
        parsed = None
        # `force` 只用来跳过**内存缓存**，绝不许跳过"查对照表"这一步（T117）：
        # 原来这里写的是 `if not force and self.lyrics.fresh(path)`，于是刚由本机识别
        # 写好的那份歌词（`_write_generated_lyrics()` → `_sync_lyrics(force=True)`）
        # 永远读不到 —— 下面"记录还在、歌词却读不出来"那段清理会当场把刚写进去的
        # 对照表记录忘掉：屏幕上一直写着「这首歌还没有歌词」，而歌词目录里那份
        # `.lrc` 成了没人认领的孤儿文件（用户实测《歌曲A》就是这个样子）。
        if self.lyrics.fresh(path):
            parsed = lrc.load_file(self.lyrics.lrc_path(path), source=self.lyrics.state(path))
            # 旧版本把 USLT 里带时间轴的内嵌歌词也写成了静态 `.lrc`：镜像虽然“新鲜”，
            # 但它丢了时间信息。遇到这种静态的内嵌记录，重新读一次标签；读到带轴的
            # 就原地升级（不写音乐目录，只改我们自己的镜像与对照表，T122 续）。
            if (
                parsed is not None
                and not parsed.empty
                and not parsed.timed
                and self.lyrics.state(path) == lyr_store.STATE_EMBEDDED
            ):
                embedded = lrc.read_embedded(path)
                if embedded is not None and not embedded.empty and embedded.timed:
                    title, artist = self._track_meta(path)
                    text = lrc.to_lrc(embedded, title=title, artist=artist)
                    dest = self.lyrics.write_text(
                        path, text, state=lyr_store.STATE_EMBEDDED, force=True,
                        origin=str(path), save=False,
                    )
                    if dest:
                        self.lyrics.save()
                        self._lyrics_index_save_error()
                        parsed = lrc.load_file(dest, source=lyr_store.STATE_EMBEDDED)
        if parsed is None or parsed.empty:
            sources = self._local_lyrics_sources(path)
            usable = [item for item in sources if not item.placeholder]
            if sources:
                self._remember_local_candidates(path, sources)
            if not usable:
                if sources:
                    # 只有「此歌曲为纯音乐请欣赏」这类声明：这不是歌词，记成纯音乐。
                    engine = sources[0].kind
                    if self.lyrics.mark_instrumental(path, engine=engine, confidence=1.0):
                        self._lyrics_index_save_error()
                        self._lyrics_cache.pop(key, None)
                        self._lyrics_pending_local.pop(key, None)
                        return None
                self._lyrics_pending_local.pop(key, None)
            else:
                chosen = self._stored_local_choice(path, usable)
                if chosen is None and len(usable) == 1:
                    chosen = usable[0]
                if chosen is not None:
                    parsed = self._adopt_local_source(path, chosen, usable)
                else:
                    # 本地不止一份、还没选过：**绝不擅自挑**，只记下来等用户决定
                    # （当前曲目听满等待时间后问一次；后台曲目只记不弹窗）。
                    self._lyrics_cache.pop(key, None)
                    return None
        if parsed is not None and not parsed.empty and self._is_instrumental_placeholder(path, parsed):
            # 内嵌 / 旁挂 / 参考目录里只有「歌名 - 歌手」+「此歌曲为纯音乐请欣赏」：
            # 这不是歌词，是音乐自带的纯音乐声明。记成 `state=instrumental`
            # （镜像是那句声明，顺手删掉），面板和行尾图标才会和结论一致（T128 续）。
            state = self.lyrics.state(path) or parsed.source or lyr_store.STATE_EMBEDDED
            if self.lyrics.mark_instrumental(path, engine=state, confidence=1.0):
                self._lyrics_index_save_error()
                self._lyrics_cache.pop(key, None)
                return None
        if parsed is None or parsed.empty:
            # 记录还在、歌词却读不出来（文件被挪走 / 这首歌被换成了别的）：
            # 只清"有歌词"的那几种记录，纯音乐标记和失败次数都要留着（那是结论）。
            # 但**镜像文件明明还在硬盘上时绝不清记录**（T117）：记录一丢，那份文件就
            # 再没人认领，用户看着歌词目录里有词、屏幕上却永远是「还没有歌词」。
            # 真读不出来只让这一屏空着，下次识别 / 用户手改都会把它救回来。
            if self.lyrics.state(path) in lyr_store.WITH_LYRIC:
                mirror = self.lyrics.lrc_path(path)
                if not mirror or not os.path.isfile(mirror) or os.path.getsize(mirror) == 0:
                    self.lyrics.forget(path)
                    self._lyrics_index_save_error()
            self._lyrics_cache.pop(key, None)
            return None
        self._lyrics_pending_local.pop(key, None)
        self._lyrics_cache[key] = (self._file_stamp(path), parsed)
        while len(self._lyrics_cache) > self.LYRICS_CACHE:
            self._lyrics_cache.pop(next(iter(self._lyrics_cache)))
        return parsed

    def _is_instrumental_placeholder(self, path: str, parsed) -> bool:
        """这份歌词是不是只有纯音乐声明（纯函数在 `lyrics.is_instrumental_placeholder`）。"""
        title, artist = self._track_meta(path)
        return lrc.is_instrumental_placeholder(parsed, title=title, artist=artist)

    def _online_note_text(self, note) -> str:
        """T163：第二轮（别名 / 参照文本）采用的说明文字（来源行与状态行共用）。

        `note` 是 `lyrics_online` 存的结构化 dict：
        `{"kind": "text_match"|"alias_artist", "online_artist", "match"|"album"}`。
        文案随界面语言走，所以只存字段不存句子。
        """
        if not isinstance(note, dict) or not note:
            return ""
        kind = str(note.get("kind") or "")
        online_artist = str(note.get("online_artist") or "").strip()
        parts: list[str] = []
        if online_artist and kind in ("text_match", "alias_artist"):
            parts.append(trf("歌手名写法不同（{artist}）", artist=online_artist))
        if kind == "title_only":
            # T165：本机根本没有歌手标签，只按歌名 + 时长匹配采用，别说成「写法不同」
            if online_artist:
                parts.append(trf(
                    "本机没有歌手标签，按歌名与时长匹配采用（在线歌手：{artist}）",
                    artist=online_artist,
                ))
            else:
                parts.append(tr("本机没有歌手标签，按歌名与时长匹配采用"))
        if kind == "text_match":
            try:
                pct = int(round(float(note.get("match") or 0.0) * 100))
            except (TypeError, ValueError):
                pct = 0
            if pct > 0:
                parts.append(trf("歌词文本与本机可用的同歌手版本一致 {pct}%", pct=pct))
        elif kind == "alias_artist":
            album = str(note.get("album") or "").strip()
            if album:
                parts.append(trf("候选专辑信息相互印证（{album}）", album=album))
        if not parts:
            return ""
        # T166：原来末尾还拼一句「如不满意可点「重新生成」→「本地生成」」，用户反馈
        # 那截字看不出来是哪来的（面板一长还会被中间省略成半截），删掉；来源说明
        # 只留「这份歌词是怎么对上的」。
        return " · ".join(parts)

    def _lyrics_origin_text(self, path: str, entry: dict) -> str:
        """这份歌词原本从哪儿来（不带「来源：」前缀；手改副本也要靠它说清原版是谁）。"""
        state = str(entry.get("state") or "")
        origin = str(entry.get("origin") or "")
        if state == lyr_store.STATE_SIDECAR:
            return trf("歌曲旁边的歌词文件：{path}", path=origin or self.lyrics.lrc_path(path))
        if state == lyr_store.STATE_REFERENCE:
            return trf("参考歌词目录：{path}", path=origin or self.lyrics.lrc_path(path))
        if state == lyr_store.STATE_EMBEDDED:
            return trf("歌曲内嵌歌词：{path}", path=origin or str(path))
        if state == lyr_store.STATE_GENERATED:
            return trf("程序本机识别生成（whisper.cpp）：{name}",
                       name=os.path.basename(self.lyrics.lrc_path(path)))
        if state == lyr_store.STATE_ONLINE:
            provider = lyrics_online.source_label(str(entry.get("provider") or origin or ""))
            timing = self._online_timing_label(
                str(entry.get("timing_source") or ""),
                float(entry.get("timing_offset") or 0.0),
            )
            note_text = self._online_note_text(entry.get("note"))
            if note_text:
                return trf("联网歌词（{provider}）· {timing} · {note}",
                           provider=provider or "?", timing=timing, note=note_text)
            return trf("联网歌词（{provider}）· {timing}",
                       provider=provider or "?", timing=timing)
        if state == lyr_store.STATE_IMPORTED:
            return trf("导入的歌词：{path}", path=origin or self.lyrics.lrc_path(path))
        return ""

    def _lyrics_source_text(self, path: str) -> str:
        """面板左下角那行「来源：…」：说清现在用的是哪一份（T121 续）。

        手改副本也要把**原歌词的来源**留着显示（用户报的：联网拿到 LRCLIB 再改一遍后，
        这行只剩「你修改的副本」，看不出原本哪来的了）。
        """
        entry = self.lyrics.entry(path) or {}
        if not entry or not self.lyrics.has_lyrics(path):
            return ""
        detail = self._lyrics_origin_text(path, entry)
        # 联网歌词的免责声明跟着来源行走：只有在线歌词（含手改副本）才加这一截，
        # 旁挂 / 内嵌 / 本机识别不背这条尾巴。
        online_note = ""
        if str(entry.get("provider") or "").strip() or str(entry.get("text_source") or "") == "online":
            online_note = tr("；公开站点歌词，仅供个人学习，不得商用")
        if entry.get("edited"):
            if detail:
                return trf(
                    "来源：你修改的副本（改自 {origin}；原歌词已保留，可点「恢复原来歌词」回去）",
                    origin=detail,
                ) + online_note
            return tr("来源：你修改的副本（原歌词已保留，可点「恢复原来歌词」回去）") + online_note
        if not detail:
            return ""
        return trf("来源：{origin}", origin=detail) + online_note

    def _lyrics_reuse_notice(self, path: str, state: str) -> str:
        """自动复用现成歌词时给状态行的一句回执（告诉用户不用重新分析）。"""
        entry = self.lyrics.entry(path) or {}
        origin = str(entry.get("origin") or "")
        if state == lyr_store.STATE_SIDECAR:
            return trf(
                "已复用歌曲旁边的歌词：{name}（不需要重新分析；不满意可点「重新生成」再选）",
                name=os.path.basename(origin) or os.path.basename(self.lyrics.lrc_path(path)),
            )
        if state == lyr_store.STATE_REFERENCE:
            return trf(
                "已复用参考歌词目录里的：{name}（不需要重新分析；不满意可点「重新生成」再选）",
                name=os.path.basename(origin) or os.path.basename(self.lyrics.lrc_path(path)),
            )
        if state == lyr_store.STATE_EMBEDDED:
            return trf(
                "已复用歌曲自带的歌词（内嵌）：{name}（不需要重新分析；不满意可点「重新生成」再选）",
                name=os.path.basename(origin) or os.path.basename(str(path)),
            )
        return ""

    def _lyric_status_map(self) -> dict[str, str]:
        """整张歌词对照表 + 当前在跑 / 排队的任务 → 行尾图标映射。

        `ui/lyrics_status.py` 负责纯映射；这里只把运行期的两种“正在做什么”叠上去：
        正在识别的歌始终显示转圈（哪怕旧记录里已经有歌词），排队中的显示沙漏。
        """
        base = lyric_status.status_map(self.lyrics.sources)
        running: list[str] = []
        queued: list[str] = []
        for key, job in list(getattr(self, "_lyrics_jobs", {}).items()):
            try:
                if job.isRunning():
                    running.append(key)
            except Exception:          # noqa: BLE001 - 已析构的假线程
                pass
        for queued_path, _force in list(getattr(self, "_lyrics_queue", [])):
            key = self._lyrics_key(queued_path)
            if key:
                queued.append(key)
        return lyric_status.overlay_live(base, running=running, queued=queued)

    def _lyric_status_for(self, path: str) -> str:
        """这一行现在该画哪个图标：正在识别 > 排队 > 对照表里落盘的状态。"""
        if self._lyrics_job_running(path):
            return lyric_status.LYRIC_ANALYZING
        if self._lyrics_queued(path):
            return lyric_status.LYRIC_QUEUED
        return lyric_status.kind_for_entry(self.lyrics.entry(path))

    def _refresh_lyric_status(self, path: str | None = None) -> None:
        """把歌词状态推到播放列表行尾（单首 / 整表；**不重建列表**）。

        什么时候要单首：切歌 / 刚写完一首 / 纯音乐标记 / 手改保存 / 撤销标记；
        什么时候要整表：换歌词目录、换视图、移动后路径键变了、重扫完恢复列表。
        """
        panel = getattr(self, "playlist_panel", None)
        if panel is None:
            return
        if path:
            panel.set_row_lyric_status(path, self._lyric_status_for(path))
        else:
            panel.set_lyric_statuses(self._lyric_status_map())

    def _sync_lyrics(self, *, force: bool = False) -> None:
        """把"当前这首歌"的歌词推进面板（切歌 / 重扫 / 改设置 / 物化之后调用）。"""
        panel = getattr(self, "lyrics_panel", None)
        if panel is None:
            return
        if force:
            self._lyrics_cache.clear()
        track = self.playlist.current
        path = track.path if track is not None else ""
        if not path:
            panel.set_lyrics(None)
            self._set_lyrics_wanted(False)
            return
        parsed = self._load_lyrics(path, force=force)
        # `_load_lyrics()` 可能刚把旁边 .lrc / 参考目录 / 内嵌标签抄进对照表，或忘掉过期记录：
        # 读完再推一次图标，否则第一次发现歌词的那一行要等下次刷新才亮（T125）。
        self._refresh_lyric_status(path)
        instrumental = self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL
        panel.set_lyrics(parsed, instrumental=instrumental)
        panel.set_source(
            self._lyrics_source_text(path) if parsed is not None and not parsed.empty else ""
        )
        if parsed is not None and not parsed.empty:
            state = self.lyrics.state(path)
            if state in (
                lyr_store.STATE_SIDECAR,
                lyr_store.STATE_REFERENCE,
                lyr_store.STATE_EMBEDDED,
            ):
                entry = self.lyrics.entry(path) or {}
                sig = "|".join([
                    self._lyrics_key(path),
                    state,
                    str(entry.get("rel") or ""),
                    str(entry.get("origin") or ""),
                ])
                if sig != self._lyrics_source_announced:
                    self._lyrics_source_announced = sig
                    self.set_status(self._lyrics_reuse_notice(path, state))
            else:
                self._lyrics_source_announced = ""
        # 没有歌词时面板里那一行"怎么拿到歌词"（T114）：勾了显示却没词，用户
        # 看着一块空白只会以为坏了 —— 必须说清"旁边放 .lrc / 本机会自动识别"。
        panel.set_hint(self._lyrics_empty_hint())
        # T121：切回一首**还在后台识别**的歌时，进度条要接着显示它自己的进度；
        # 切到别的歌时不能残留上一首的进度条。
        key = self._lyrics_key(path)
        job = self._lyrics_jobs.get(key)
        if job is not None and job.isRunning():
            # 面板进度与状态栏进度必须同源同步：只刷新面板会让切歌前上一首留在
            # 状态栏里的百分比继续挂着，看起来就是“面板 0% / 状态行 72%”（T122 续）。
            self._lyrics_progress(self._lyrics_progress_by_path.get(key, 0), path)
        else:
            self._show_lyrics_progress(-1, path=path)
            if self._lyrics_status_key is not None:
                self._refresh_status()
        try:
            position = self.engine.position if self._engine_on(path) else 0.0
        except Exception:          # pragma: no cover - 假引擎 / 关流期间读位置
            position = 0.0
        panel.set_position(position)
        self._apply_lyrics_style(path)
        # 勾了「显示歌词面板」就**一直露**：没有词的时候这块面板就是"去哪儿拿歌词"
        # 的说明牌（T114）。以前只有有词 / 判过纯音乐才露，用户勾了开关却什么也看不到，
        # 以为开关坏了 —— 他报的就是这个。
        self._set_lyrics_wanted(True)
        self._arm_lyrics_wait(path, parsed, instrumental)

    def _refresh_lyrics_panel_texts(self) -> None:
        """换语言后按内存里的当前曲目重拼歌词卡片上的两句动态文字（T172）。

        面板的「来源：…」和「没有歌词时的说明」是主窗口拼好整句推进去的
        （`set_source()` / `set_hint()` 只存字符串），`i18n.localize()` 只扫控件
        自带的 text / tooltip，`LyricsPanel.retranslate()` 只改四颗按钮 —— 不重拼
        的话这两句会一直停在切换前那门语言（用户报的现象）。
        这里只读内存（对照表 / 任务状态），**不走 `_sync_lyrics()`**：后者会挂倒计时、
        刷行尾图标、写「已复用…」回执，换语言不该产生这些副作用。
        """
        panel = getattr(self, "lyrics_panel", None)
        if panel is None:
            return
        track = self.playlist.current
        path = str(getattr(track, "path", "") or "") if track is not None else ""
        if path and panel.has_lyrics():
            panel.set_source(self._lyrics_source_text(path))
        else:
            panel.set_source("")
        panel.set_hint(self._lyrics_empty_hint())

    # ------------------------------------------------------------ 自动识别等待（开唱后再识别）
    def _clear_lyrics_wait(self) -> None:
        """把倒计时整个清掉（切歌 / 停止 / 清空当前曲目时调用）。"""
        self._lyrics_wait_key = ""
        self._lyrics_wait_path = ""
        self._lyrics_wait_elapsed = 0.0
        self._lyrics_wait_consumed_key = ""
        self._lyrics_wait_clock = time.monotonic()

    def _lyrics_wait_remaining(self) -> int:
        """还要再播放几秒（向上取整，至少 1 秒）。"""
        remain = float(self._lyrics_start_delay()) - float(self._lyrics_wait_elapsed)
        return max(1, int(remain + 0.999))

    def _lyrics_wait_hint(self) -> str:
        """倒计时期间歌词卡片上那句说明（持久显示，不是一闪而过的状态行回执）。"""
        key = self._lyrics_wait_key
        pending = self._lyrics_pending_local.get(key) if key else None
        if pending and len(pending) > 1:
            return trf(
                "发现 {n} 份本地歌词：再播放 {seconds} 秒后让你选择用哪一份（不会自动挑）",
                n=len(pending),
                seconds=self._lyrics_wait_remaining(),
            )
        return trf(
            "这首歌还没有歌词：再播放 {seconds} 秒后会自动查找歌词"
            "（本地没有时先联网查 LRCLIB，再本机识别；识别完成后再显示）",
            seconds=self._lyrics_wait_remaining(),
        )

    def _refresh_lyrics_wait_hint(self) -> None:
        """把当前倒计时同步到歌词卡片（文字没变时 `set_hint` 自己会短路）。"""
        panel = getattr(self, "lyrics_panel", None)
        if panel is None or not self._lyrics_wait_key or panel.has_lyrics():
            return
        if self._lyrics_wait_path and self._lyrics_is_current(self._lyrics_wait_path):
            panel.set_hint(self._lyrics_empty_hint())

    def _arm_lyrics_wait(self, path: str, parsed, instrumental: bool) -> None:
        """没歌词的歌：先只挂倒计时提示，**不立刻**起识别（`lyrics_start_delay`）。

        已经有歌词 / 纯音乐 / 失败到上限 / 已经在识别或排队的歌都不用等；
        倒计时只累计当前这一首的**实际播放时间**（见 `_tick_lyrics_wait`）。
        """
        key = self._lyrics_key(path) if path else ""
        eligible = bool(
            self._lyrics_show()
            and path
            and parsed is None
            and not instrumental
            and not self.lyrics.exhausted(path)
            and not self._lyrics_job_running(path)
            and not self._lyrics_queued(path)
            and key not in self._lyrics_regenerating
        )
        if not eligible:
            if key and key == self._lyrics_wait_key:
                self._lyrics_wait_key = ""
                self._lyrics_wait_path = ""
                self._lyrics_wait_elapsed = 0.0
            if key and key == self._lyrics_wait_consumed_key:
                self._lyrics_wait_consumed_key = ""
            return
        # 已经等满一次（当时组件没装、启动了下载）：下载完成后直接接着识别，不再等一轮。
        if key and key == self._lyrics_wait_consumed_key:
            self._lyrics_wait_consumed_key = ""
            self._lyrics_wait_key = ""
            self._lyrics_wait_path = ""
            self._lyrics_wait_elapsed = 0.0
            self._lyrics_wait_clock = time.monotonic()
            self._maybe_auto_lyrics(path, parsed, instrumental)
            panel = getattr(self, "lyrics_panel", None)
            if panel is not None and not panel.has_lyrics():
                panel.set_hint(self._lyrics_empty_hint())
            return
        if key != self._lyrics_wait_key:
            self._lyrics_wait_key = key
            self._lyrics_wait_path = path
            self._lyrics_wait_elapsed = 0.0
            self._lyrics_wait_clock = time.monotonic()
        self._refresh_lyrics_wait_hint()

    def _fire_lyrics_wait(self) -> bool:
        """倒计时到点了：起原来的自动识别路径（补组件 / 起识别 / 满员排队）。"""
        key = self._lyrics_wait_key
        path = self._lyrics_wait_path
        self._lyrics_wait_key = ""
        self._lyrics_wait_path = ""
        self._lyrics_wait_elapsed = 0.0
        self._lyrics_wait_clock = time.monotonic()
        if not path or not self._lyrics_is_current(path):
            return False
        self._lyrics_wait_consumed_key = key
        parsed = self._load_lyrics(path)
        instrumental = self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL
        if parsed is not None or instrumental:
            self._sync_lyrics()
            return False
        self._maybe_auto_lyrics(path, parsed, instrumental)
        panel = getattr(self, "lyrics_panel", None)
        if panel is not None and not panel.has_lyrics():
            panel.set_hint(self._lyrics_empty_hint())
        return True

    def _advance_lyrics_wait(self, seconds: float) -> bool:
        """给当前倒计时加上 `seconds` 秒实际播放时间；到点就触发识别（测试直接调它）。"""
        if not self._lyrics_wait_key:
            return False
        try:
            delta = float(seconds)
        except (TypeError, ValueError):
            return False
        if delta <= 0:
            return False
        self._lyrics_wait_elapsed += delta
        if self._lyrics_wait_elapsed + 1e-9 >= float(self._lyrics_start_delay()):
            return self._fire_lyrics_wait()
        self._refresh_lyrics_wait_hint()
        return False

    def _tick_lyrics_wait(self, delta: float) -> None:
        """轮询用：只有**正在播放**时才累计（暂停冻结、停止不计时）。"""
        if not self._lyrics_wait_key:
            return
        if not bool(getattr(self.engine, "is_playing", False)):
            return
        self._advance_lyrics_wait(delta)

    def _stop_lyrics_wait(self) -> None:
        """停止播放：倒计时清零并刷新提示（再按播放就重新计满）。"""
        self._lyrics_wait_consumed_key = ""
        if not self._lyrics_wait_key:
            return
        self._lyrics_wait_elapsed = 0.0
        self._lyrics_wait_clock = time.monotonic()
        self._refresh_lyrics_wait_hint()

    def _preferred_local_key(self, path: str) -> str:
        """二级选择里默认高亮的那一份：上次确认过的；没有就看现在显示的是哪一份。"""
        record = self.lyrics.local_choice(path)
        if record:
            return self._local_source_key(record)
        entry = self.lyrics.entry(path) or {}
        state = str(entry.get("state") or "")
        origin = str(entry.get("origin") or "")
        if state in lyr_store.LOCAL_STATES and origin:
            return self._local_source_key({
                "kind": state,
                "path": path if state == lyr_store.STATE_EMBEDDED else origin,
            })
        return ""

    def _ask_local_lyrics_choice(self, path: str, candidates) -> dict | None:
        """让用户挑一份本地歌词（无头环境直接取第一份，绝不弹框，不变量 8）。"""
        items = [dict(item) for item in (candidates or [])]
        if not items:
            return None
        if headless():
            return items[0]
        if path and not self._lyrics_is_current(path):
            return None
        dialog = LocalLyricsChoiceDialog(
            items, preferred_key=self._preferred_local_key(path), parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return dialog.selected_candidate()

    def _resolve_pending_local_lyrics(self, path: str) -> str:
        """等待结束后先看本地候选：采用 / 等用户选 / 没有本地（T154）。

        返回 `"adopted"` / `"blocked"` / `"none"`。只有 `"none"` 才允许继续走
        联网与「本机识别」；**用户取消选择时返回 `blocked`，绝不悄悄换成联网或识别**。
        """
        key = self._lyrics_key(path)
        sources = self._local_lyrics_sources(path)
        usable = [item for item in sources if not item.placeholder]
        if not usable:
            self._lyrics_pending_local.pop(key, None)
            return "none"
        self._remember_local_candidates(path, sources)
        chosen = self._stored_local_choice(path, usable)
        if chosen is None and len(usable) == 1:
            chosen = usable[0]
        if chosen is None:
            # 后台曲目绝不弹窗：只记待选择，等用户切回来听满等待时间再问。
            if not self._lyrics_is_current(path):
                return "blocked"
            picked = self._ask_local_lyrics_choice(path, [item.to_dict() for item in usable])
            if not picked:
                if self._lyrics_is_current(path):
                    self.set_status(
                        tr("已取消选择本地歌词：这首歌暂时不上屏，可随时点「重新生成」再选")
                    )
                return "blocked"
            wanted = self._local_source_key(picked)
            chosen = next((item for item in usable if item.key == wanted), None)
            if chosen is None:
                return "blocked"
        parsed = self._adopt_local_source(path, chosen, usable)
        if parsed is None or parsed.empty:
            return "blocked"
        if self._lyrics_is_current(path):
            self._sync_lyrics(force=True)
        return "adopted"

    def _start_auto_asr(self, path: str, *, force: bool = False, restart: bool = False) -> bool:
        """自动流程的最后一步：本机识别（组件没装就先自动下载，不立刻起任务）。"""
        if not self._lyrics_ready():
            self._maybe_download_lyrics_components()
            return False
        if self._lyrics_queued(path):
            return True
        key = self._lyrics_key(path)
        if key and key == self._lyrics_wait_consumed_key:
            self._lyrics_wait_consumed_key = ""
        if key and key == self._lyrics_wait_key:
            self._lyrics_wait_key = ""
            self._lyrics_wait_path = ""
            self._lyrics_wait_elapsed = 0.0
        job = self._lyrics_job_for(path)
        if job is not None and job.isRunning() and not restart:
            return True
        if restart:
            self._start_lyrics_job(path, force=True, restart=True)
        elif force:
            self._start_lyrics_job(path, force=True)
        else:
            self._start_lyrics_job(path)
        return True

    def _maybe_auto_lyrics(self, path: str, parsed, instrumental: bool) -> None:
        """自动获取歌词（总开关 `lyrics_enabled`，默认关）——开唱等待到点后走这条路。

        顺序已按 T154 定死：**本地候选（多份先让用户选）→ 联网 LRCLIB → 本机识别**。
        每首歌一轮自动获取只联网查一次（`_online_attempted`）；联网没结果 /
        只有纯文本就接着本机识别，识别失败也绝不回头再联网。
        无头环境（自动化测试）**一律不联网**，直接走本机识别；本地多份取第一份。
        组件没装时顺手把组件补下来（T116），装好之后 `_lyrics_download_done()` 再走一遍。
        """
        if not self._lyrics_show():
            return
        if parsed is not None or instrumental:
            return
        if not path or self.lyrics.exhausted(path):
            return
        # 用户刚手工标成「纯音乐」：即使某个晚到的回调还捧着旧的 `instrumental=False`，
        # 也绝不再起联网 / 本机识别（T128）。
        if self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL:
            return
        if self._resolve_pending_local_lyrics(path) != "none":
            return
        key = self._lyrics_key(path)
        if not headless() and self._lyrics_online_enabled():
            if self._is_online_active(path) or self._online_queued(path):
                return
            if key not in self._online_attempted:
                display_title = self._online_display_title(path)
                if display_title and self._lyrics_online_sources():
                    self._online_attempted.add(key)
                    if self._start_online_lyrics_job(path, force=False):
                        return
                    self._online_attempted.discard(key)
        self._start_auto_asr(path)

    def set_lyrics_enabled(self, on: bool, *, save: bool = True) -> None:
        """「开启歌词功能」总开关（设置页那颗勾选框走这里，T116）。

        打开 = 露面板（有没有词都露）+ 后台自动识别没词的歌 + 组件没装就自动下。
        关掉 = 面板收起、不再识别（已经生成的歌词文件留在歌词目录里，一个都不删）。
        """
        on = bool(on)
        self.cfg.set("lyrics_enabled", on)
        self.cfg.set("lyrics_show", on)      # 旧键跟着走（老配置 / 手改过的人不会"设了没反应"）
        if save:
            self._save_config_soon()
        self._sync_lyrics()
        self._schedule_fit()
        self._maybe_download_lyrics_components()

    def _apply_lyrics_settings(self) -> None:
        """配置里的歌词项落到控件上（换歌词目录 = 换对照表，缓存作废）。"""
        root = self._lyrics_root()
        if os.path.normcase(root) != os.path.normcase(str(getattr(self.lyrics, "root", ""))):
            self.lyrics = lyr_store.LyricsStore(root)
            self._lyrics_cache.clear()
            self._lyrics_source_announced = ""
            self._lyrics_regenerating.clear()
            self._lyrics_pending_local.clear()
            self._online_attempted.clear()
        ref_root = self._lyrics_ref_root()
        ref_key = os.path.normcase(ref_root) if ref_root else ""
        old_ref = self._lyrics_ref_cache_root or ""
        if ref_key != old_ref:
            self._lyrics_ref_cache_root = None
            self._lyrics_ref_index = {}
            self._lyrics_cache.clear()
            self._lyrics_source_announced = ""
            self._lyrics_ref_ambiguous_key = ""
            self._lyrics_ref_ambiguous_count = 0
            self._lyrics_ref_ambiguous_announced = ""
        self._apply_lyrics_style()
        self._refresh_lyric_status()      # 换目录 = 整张对照表换了，所有行的图标重取
        self._sync_lyrics()
        # 等待秒数刚被改小（已经等够）或改大（提示里的数字要立刻变）：不用等下一拍轮询。
        if self._lyrics_wait_key:
            if self._lyrics_wait_elapsed + 1e-9 >= float(self._lyrics_start_delay()):
                self._fire_lyrics_wait()
            else:
                self._refresh_lyrics_wait_hint()
        # 中文简繁设置（T119 / T135）**不碰任何已有文件**：它只在之后本机识别新生成歌词时
        # 生效（`LyricsJob` 在任务启动时取一次）。旁边 .lrc / 内嵌 / 参考 / 联网歌词
        # 全部按原文保留；单首转换由歌词卡片上的「繁简体转换」手动另存手改副本。
        # 开关刚被打开、但当前没有在播的歌（或者这首歌已经有词）时，`_sync_lyrics()` 那条路
        # 不会走到"组件缺了就下"这一步。设置页保存 / 启动恢复都必须在这里补一次（T116）：
        # 用户勾开开关的意思就是"剩下的事你来办"。
        self._maybe_download_lyrics_components()

    def _lyrics_script_label(self, script: str | None = None) -> str:
        """字形的人话名字（回执 / 提示里用）；不给参数就取当前设置。"""
        value = self._lyrics_script() if script is None else zhconv.normalize_setting(script)
        if value == zhconv.SCRIPT_TRADITIONAL:
            return tr("繁体中文")
        return tr("简体中文")

    # ------------------------------------------------------------ 本机识别（T115 / T116）
    def _lyrics_empty_hint(self) -> str:
        """面板里没有歌词时那一行说明：说清"现在在做什么 / 为什么还没有"。

        勾了「开启歌词功能」却没词，用户看到的必须是一条**能看懂**的说明，
        而不是一块空白（T114）。T116 起没有"去菜单点一下"这回事了：
        要么正在等开唱后的自动识别倒计时，要么正在下组件 / 正在识别 / 已经识别过。
        """
        track = self.playlist.current
        path = str(getattr(track, "path", "") or "") if track is not None else ""
        key = self._lyrics_key(path) if path else ""
        if key and key in self._lyrics_regenerating:
            # 用户确认「重新生成」之后、新结果落盘之前（T147）：旧歌词已经清掉，
            # 这里必须说清正在做什么，别让他以为歌词丢了或程序没反应。
            active_online = self._online_jobs.get(key)
            if (active_online is not None and active_online.isRunning()) or (
                path and self._online_queued(path)
            ):
                return tr("正在联网查找歌词…（只发歌名 / 艺术家 / 时长，找到后自动显示）")
            return tr("正在重新生成这首歌的歌词：完成后会自动显示新结果（不会沿用旧歌词）")
        if (
            self._lyrics_wait_key
            and self._lyrics_wait_path
            and self._lyrics_is_current(self._lyrics_wait_path)
        ):
            return self._lyrics_wait_hint()
        pending = self._lyrics_pending_local.get(key) if key else None
        if pending and len(pending) > 1:
            return trf(
                "发现 {n} 份本地歌词，还没选定来源：点「重新生成」选择用哪一份（不会自动挑）",
                n=len(pending),
            )
        if path and (self._is_online_active(path) or self._online_queued(path)):
            return trf(
                "正在联网查找「{title}」的歌词…（只发歌名 / 艺术家 / 时长，找到后自动显示）",
                title=self._lyrics_title_for(path),
            )
        if self._lyrics_download is not None and self._lyrics_download.isRunning():
            return trf(
                "正在下载识别组件（约 {mb} MB，只下一次）：装好之后会自动识别这首歌",
                mb=self._lyrics_component_mb(),
            )
        if not self._lyrics_ready():
            return trf(
                "识别组件还没装好：开关打开时会自动下载（约 {mb} MB，只下一次）",
                mb=self._lyrics_component_mb(),
            )
        if path:
            job = self._lyrics_job_for(path)
            if job is not None and job.isRunning():
                return tr("正在本机识别这首歌的歌词…（完成到 100% 后一次性显示）")
            if self._lyrics_queued(path):
                return trf(
                    "排队等待本机识别歌词…（前面还有 {ahead} 首，前面的识别完成后会自动开始，可以继续干别的）",
                    ahead=self._lyrics_queue_ahead(path),
                )
        if (
            path
            and self._lyrics_ref_ambiguous_key == self._lyrics_key(path)
            and self._lyrics_ref_ambiguous_count > 0
        ):
            return trf(
                "参考歌词目录里有 {n} 份同名候选，无法确认哪一份对应这首歌：这次没有自动采用"
                "（不会随便挑一份）；稍后仍会自动识别这首歌，也可以点「重新生成」选择其他来源",
                n=self._lyrics_ref_ambiguous_count,
            )
        if self._lyrics_online_enabled():
            return tr(
                "这首歌还没有歌词：到点后会先联网查 LRCLIB，没有结果再本机识别"
                "（音频不会上传；识别完成后再显示）；也可以点「重新生成」手动选择来源"
            )
        return tr("这首歌还没有歌词：本机会在后台自动识别一份（离线运行，音频不会上传；识别完成后再显示）")

    def _maybe_download_lyrics_components(self) -> bool:
        """开着歌词功能、组件却不在（或残缺）：自己把组件补下来（T116）。

        这里**不弹确认框**：用户勾「开启歌词功能」就是同意了"约 1040 MB、只下一次、
        全部在本机运行"这件事（设置页那一行状态就写着）。再拦一道"要不要下载"
        等于把一个开关拆成两步 —— 用户原话就是这个意思。

        无头环境（自动化测试）**一律不下载**：任何用例都不许真的联网。
        """
        if not self._lyrics_show():
            return False
        if self._lyrics_ready():
            return False
        if self._lyrics_download is not None and self._lyrics_download.isRunning():
            return False
        if headless():
            return False
        self._start_lyrics_download()
        return True

    def _start_lyrics_download(self) -> None:
        """起一条后台线程装组件；进度 / 结果回主线程（T115）。"""
        if self._lyrics_download is not None and self._lyrics_download.isRunning():
            return
        job = ComponentDownload(self, device=self._lyrics_device())
        job.progress.connect(self._lyrics_download_progress)
        job.done.connect(self._lyrics_download_done)
        self._lyrics_download = job
        self.set_status(
            trf("正在下载识别组件（约 {mb} MB，只下一次）…", mb=self._lyrics_component_mb()),
            seconds=0,
        )
        job.start()
        # 面板正露着"组件还没装好"那句说明时，立刻换成"正在下载…"（T116）：
        # 用户勾完开关就会去看那块面板，不能让它说一句跟屏幕不符的话。
        panel = getattr(self, "lyrics_panel", None)
        if panel is not None and getattr(self, "_lyrics_wanted", False):
            panel.set_hint(self._lyrics_empty_hint())

    def _lyrics_download_progress(self, stage: str, got: int, total: int) -> None:
        """下载进度：粗粒度就够（两个文件、几十 MB），别为抖动开定时器。"""
        mb = int(round(got / (1024.0 * 1024.0)))
        total_mb = (
            int(round(total / (1024.0 * 1024.0)))
            if total > 0
            else int(self._lyrics_component_mb())
        )
        if stage == "model":
            what = tr("识别模型")
        elif stage == "gpu":
            what = tr("GPU 识别运行时")
        else:
            what = tr("识别组件")
        self.set_status(
            trf("正在下载{what}：{done} / {total} MB", what=what, done=mb, total=total_mb),
            seconds=0,
        )

    def _lyrics_download_done(self, res: dict) -> None:
        """组件装好了：撤掉回执，再走一遍当前这首歌（没词就自动开始识别）。"""
        if not isinstance(res, dict):
            return
        if not res.get("ok"):
            error = str(res.get("error") or "").strip() or tr("未知原因")
            msg = trf(
                "识别组件没下载成功：{error}"
                "（联网之后把「开启歌词功能」关掉再打开一次，就会重新下载）",
                error=error,
            )
            self.show_notice(msg, side="music", seconds=0)
            self.set_status(msg, seconds=0)
            return
        self.set_status(trf("识别组件已装好（约 {mb} MB）：以后可以离线识别，音频不会上传",
                            mb=self._lyrics_component_mb()))
        # 不用单独"给当前这首起一条任务"：`_sync_lyrics()` 末尾的
        # `_maybe_auto_lyrics()` 就是同一条路（还没词才起、有词就什么都不做）。
        self._sync_lyrics(force=True)
        # 若用户是在「重新生成 → 重新分析」等组件，装好之后这里接着把这一首跑起来（T147）。
        self._resume_pending_regeneration()

    def _resume_pending_regeneration(self) -> bool:
        """组件刚装好：把还在等组件的「重新生成 → 重新分析」接着跑完（T147）。

        只在当前曲目仍标记着重建、且没有在线查询 / 本机任务 / 排队项时起一次，
        避免联网歌词还在查就抢先跑一遍本机识别。
        """
        track = self.playlist.current
        path = str(getattr(track, "path", "") or "") if track is not None else ""
        if not path:
            return False
        key = self._lyrics_key(path)
        if key not in self._lyrics_regenerating:
            return False
        if key in self._lyrics_cancelled:
            return False
        if self._lyrics_job_running(path) or self._lyrics_queued(path):
            return False
        if self._is_online_active(path) or self._online_queued(path):
            return False
        if not self._lyrics_ready():
            return False
        self._clear_lyrics_wait()
        self._start_lyrics_job(path, force=True, restart=True)
        title = os.path.splitext(os.path.basename(path))[0]
        self._show_lyrics_status_text(
            trf("正在重新生成「{title}」的歌词：几分钟，全部在本机离线运行", title=title)
        )
        return True

    def _is_online_active(self, path: str) -> bool:
        """这首歌的联网搜索线程是否还在跑（不写状态、只看活动表）。"""
        job = self._online_jobs.get(self._lyrics_key(path))
        return bool(job is not None and job.isRunning())

    # ------------------------------------------------------------ 联网歌词（v17）
    def _online_timing_label(self, timing_source: str, offset: float = 0.0) -> str:
        source = str(timing_source or "")
        if source == "online_shifted":
            return trf("已按本机识别校准偏移 {offset} 秒", offset=f"{float(offset or 0.0):.2f}")
        if source == "asr_anchors":
            return tr("时间轴按本机识别锚点重建")
        if source == "asr_spread":
            return tr("时间轴按本机识别范围铺开")
        if source == "plain":
            return tr("纯文本（无时间轴）")
        return tr("沿用在线时间轴")

    def _online_queued(self, path: str) -> bool:
        key = self._lyrics_key(path)
        return any(self._lyrics_key(item) == key for item, _force in self._online_queue)

    def _drop_online_queued(self, path: str) -> None:
        key = self._lyrics_key(path)
        self._online_queue = [
            (item, force) for item, force in self._online_queue
            if self._lyrics_key(item) != key
        ]

    def _start_online_lyrics_job(self, path: str, *, force: bool = False) -> bool:
        """起一条在线歌词搜索线程；满员就按 FIFO 排队（T131）。

        返回 True 表示「这次请求已经接住」（正在跑 / 刚排队 / 刚起线程），
        调用方可以等结果；无源 / 没歌名 / 已标纯音乐才返回 False。
        """
        key = self._lyrics_key(path)
        if self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL:
            return False
        active = self._online_jobs.get(key)
        if active is not None and active.isRunning():
            return True
        sources = self._lyrics_online_sources()
        if not sources:
            return False
        title, _artist, _duration = self._online_meta(path)
        display_title = self._online_display_title(path)
        if not title and not display_title:
            return False
        if force:
            self._online_force.add(key)
        if self._online_queued(path):
            if force:
                self._online_queue = [
                    (item, True if self._lyrics_key(item) == key else old_force)
                    for item, old_force in self._online_queue
                ]
            return True
        if len(self._online_jobs) >= self._online_parallel_limit():
            self._online_queue.append((path, bool(force)))
            if self._lyrics_is_current(path):
                self._show_lyrics_status_text(trf(
                    "联网查找排队中「{title}」…（同时最多 {n} 首，前面的查完会自动开始）",
                    title=display_title, n=self._online_parallel_limit(),
                ))
                panel = getattr(self, "lyrics_panel", None)
                if panel is not None and not panel.has_lyrics():
                    panel.set_hint(self._lyrics_empty_hint())
            return True
        return self._launch_online_job(path, force=force)

    def _launch_online_job(self, path: str, *, force: bool = False) -> bool:
        """真的创建并启动一条 `OnlineLyricsJob`（调用方已经确认有空位）。"""
        key = self._lyrics_key(path)
        if self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL:
            return False
        sources = self._lyrics_online_sources()
        title, artist, duration = self._online_meta(path)
        stem, album = self._online_extra_meta(path)
        display_title = self._online_display_title(path)
        if not sources or not display_title:
            return False
        if force:
            self._online_force.add(key)
        job = OnlineLyricsJob(
            path, title=title, artist=artist, duration=duration, sources=sources,
            parent=self, force=force, stem=stem, album=album,
        )
        job.done.connect(self._online_job_done)
        job.finished.connect(self._online_job_finished)
        self._online_jobs[key] = job
        if self._lyrics_is_current(path):
            self._show_lyrics_status_text(
                trf("正在联网查找「{title}」的歌词（只发歌名 / 艺术家 / 时长）…", title=display_title)
            )
            panel = getattr(self, "lyrics_panel", None)
            if panel is not None and not panel.has_lyrics():
                panel.set_hint(self._lyrics_empty_hint())
        job.start()
        return True

    def _pump_online_queue(self) -> None:
        """在线搜索有空位就把排队的歌按先后顺序起起来（FIFO，不插队，T131）。"""
        if getattr(self, "_lyrics_closing", False):
            return
        if not self._lyrics_show() or not self._lyrics_online_enabled():
            self._online_queue.clear()
            return
        while self._online_queue and len(self._online_jobs) < self._online_parallel_limit():
            path, force = self._online_queue.pop(0)
            key = self._lyrics_key(path)
            if key in self._lyrics_cancelled:
                continue
            if self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL:
                continue
            if not os.path.isfile(path) or key in self._online_jobs:
                continue
            self._launch_online_job(path, force=bool(force))
        self._refresh_lyrics_status()

    def _online_job_finished(self) -> None:
        sender = self.sender()
        for key, job in list(self._online_jobs.items()):
            if job is sender:
                self._online_jobs.pop(key, None)
                if key in self._online_force and key not in self._online_candidates:
                    self._online_force.discard(key)
                break
        self._pump_online_queue()
        self._refresh_lyrics_status()

    def _online_job_done(self, res: dict) -> None:
        if not isinstance(res, dict):
            return
        path = str(res.get("path") or "")
        if not path:
            return
        key = self._lyrics_key(path)
        if key in self._lyrics_cancelled:
            return
        # 旧联网任务迟到的结果不许污染新结果（T147）：用户点「重新生成」/ 删除时
        # 会把旧任务从 `_online_jobs` 摘掉并 requestInterruption()，可要是它的 `done`
        # 在叫停之前已经排进事件循环，这里就会收到一个"查无此 job"的 sender。
        # 测试直接调本方法时 sender() 为 None，照旧放行。
        sender = self.sender()
        if sender is not None and self._online_jobs.get(key) is not sender:
            return
        if self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL:
            return          # 用户已经手工标成纯音乐：晚到的联网结果不再采用（T128）
        if not os.path.isfile(path):
            self._purge_lyrics_for_deleted_track(path)
            self._refresh_lyric_status()
            return
        current = self._lyrics_is_current(path)
        if current:
            self._show_lyrics_progress(-1, path=path)
        force = key in self._online_force
        cand = lyrics_online.candidate_from_dict(res.get("candidate"))
        if cand is None and res.get("candidates"):
            parsed = [
                lyrics_online.candidate_from_dict(item)
                for item in (res.get("candidates") or [])
            ]
            cand = lyrics_online.best_candidate([item for item in parsed if item is not None])
        if cand is not None:
            self._online_candidates[key] = cand.to_dict()
            if getattr(cand, "instrumental", False):
                # T166：联网记录内容只有一句「这是纯音乐」（`This track is instrumental`）：
                # 记成纯音乐就结束，**不再去跑本机识别**（纯钢琴曲上会编出幻觉歌词）。
                # T175：但源站的「纯音乐」声明不可全信（《示例歌名辛》239 s 命中过同名别版
                # 282 s 的 `instrumental: true`），先在本机按 50% 时长抽样复核有没有人声；
                # 复核没听到人声才真的标纯音乐，听到人声就丢掉这条联网结论继续本机识别。
                if getattr(asr, "ONLINE_INSTRUMENTAL_LOCAL_CHECK", True):
                    if self._start_instrumental_sample_check(
                        path, cand, force=force, quiet=not current,
                    ):
                        return
                    # 复核线程起不来（文件没了 / 已取消）：宁可不信这条联网结论，
                    # 也绝不凭一句源站声明就把歌永久标成纯音乐。
                    self._online_candidates.pop(key, None)
                    self._continue_after_online(path, force=force)
                    return
                if self._mark_online_instrumental(path, cand, quiet=not current):
                    return
            direct = lyrics_online.adopt_timed_candidate(cand)
            if direct.adopted and self._write_online_merge(path, direct, force=force, quiet=not current):
                return
            # T131：纯文本候选也要说一句 —— 以前只有 timed / force 才写状态行，
            # 只找到纯文本时界面一声不吭，用户以为联网搜索根本没跑。
            if current and (
                cand.timed or force
                or float(cand.score or 0.0) >= lyrics_online.MEDIUM_CONFIDENCE
            ):
                if cand.timed or force:
                    self.set_status(trf(
                        "联网找到歌词（{provider}），正在用本机识别时间轴校准…",
                        provider=lyrics_online.source_label(cand.source),
                    ))
                else:
                    self.set_status(trf(
                        "联网找到纯文本歌词（{provider}），正在用本机识别时间轴校准…",
                        provider=lyrics_online.source_label(cand.source),
                    ))
        self._continue_after_online(path, force=force)

    def _adopt_online_without_asr(self, path: str, *, force: bool = False,
                                  quiet: bool = False) -> bool:
        """没有本机时间轴时，只采用「元数据够强」的在线候选（T131）。"""
        key = self._lyrics_key(path)
        cand = self._online_candidates.get(key)
        if cand is None:
            return False
        merge = lyrics_online.merge_with_asr(
            cand, [], duration=self._track_duration(path),
        )
        if merge.adopted and self._write_online_merge(path, merge, force=force, quiet=quiet):
            return True
        return False

    def _continue_after_online(self, path: str, *, force: bool = False) -> None:
        """在线结果没直接采用：接着走**本机识别**（融合时间轴），绝不回头再联网。

        T154：自动流程（本地没有 → 联网 → 本机识别）和手动「重新生成 → 联网」共用
        这条路。这里必须走 `_start_auto_asr()` 而不是 `_maybe_auto_lyrics()`：后者会
        再判断一次“要不要联网”，联网没结果时就变成无限重查（一轮只许查一次）。
        """
        key = self._lyrics_key(path)
        if key in self._lyrics_cancelled or not os.path.isfile(path):
            return
        if self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL:
            return
        cand = self._online_candidates.get(key)
        if cand is not None and not self._lyrics_ready():
            if self._adopt_online_without_asr(path, force=force):
                return
            self._maybe_download_lyrics_components()
            return
        self._start_auto_asr(path, force=force, restart=force)

    def _write_online_merge(self, path: str, result, *, force: bool = False,
                            quiet: bool = False) -> bool:
        """把在线文本 + 校准后的时间轴写进歌词目录（只写 `lyrics\\`）。"""
        if not getattr(result, "adopted", False) or not getattr(result, "lines", None):
            return False
        self._lyrics_regenerating.discard(self._lyrics_key(path))
        title, artist = self._track_meta(path)
        parsed = lyrics_online.result_to_lyrics(result)
        text = lrc.to_lrc(parsed, title=title, artist=artist, by="Symmix")
        provider = lyrics_online.source_label(result.provider)
        dest = self.lyrics.write_text(
            path,
            text,
            state=lyr_store.STATE_ONLINE,
            engine="online",
            confidence=float(result.confidence or 0.0),
            force=force,
            origin=result.provider,
            text_source=result.text_source,
            timing_source=result.timing_source,
            provider=result.provider,
            timing_offset=float(result.timing_offset or 0.0),
            note=dict(getattr(result, "note", None) or {}),
        )
        if not dest:
            msg = tr("歌词没能写进歌词目录（检查那个目录的写权限 / 磁盘空间）")
            self.show_notice(msg, side="music", seconds=0)
            self.set_status(msg, seconds=0)
            return False
        key = self._lyrics_key(path)
        self._lyrics_pending_local.pop(key, None)
        self._online_candidates.pop(key, None)
        self._online_force.discard(key)
        self._refresh_lyric_status(path)
        if quiet or not self._lyrics_is_current(path):
            self._lyrics_index_save_error()
            return True
        self._sync_lyrics(force=True)
        timing_text = self._online_timing_label(result.timing_source, result.timing_offset)
        note_text = self._online_note_text(getattr(result, "note", None))
        if note_text:
            self.set_status(trf(
                "已采用联网歌词（{provider}，{n} 行，{timing}）：{name}；{note}",
                provider=provider,
                n=len(result.lines),
                timing=timing_text,
                name=os.path.basename(dest),
                note=note_text,
            ))
        else:
            self.set_status(trf(
                "已采用联网歌词（{provider}，{n} 行，{timing}）：{name}",
                provider=provider,
                n=len(result.lines),
                timing=timing_text,
                name=os.path.basename(dest),
            ))
        # 出错类回执要压住普通成功回执，钉住不自动消失（同 T73 / T131）。
        self._lyrics_index_save_error()
        return True

    def _start_lyrics_job(self, path: str, *, force: bool = False, restart: bool = False) -> None:
        """起一条识别线程；允许多路并行（T121），超过 `lyrics_parallel` 才排队。

        和旧版（T119）的区别：切歌**不再叫停上一首** —— 那首的分析进度会丢，
        切回来要从 0 重跑。现在旧任务继续在后台做到 100%，新歌占下一路；
        路由数满了才进队列，等任一路跑完由 `_pump_lyrics_queue()` 接着起。
        `restart=True` / 同一首歌点「重新生成」：只叫停**这一首自己**的旧任务，
        等它退出后按 `force=True` 重跑，别的歌一个都不打扰。
        """
        path = str(path)
        # 手动「重新生成」/ 自动倒计时到点：这一首的等待状态到此为止（不要重复触发）。
        key = self._lyrics_key(path)
        if key and key == self._lyrics_wait_consumed_key:
            self._lyrics_wait_consumed_key = ""
        if key and key == self._lyrics_wait_key:
            self._lyrics_wait_key = ""
            self._lyrics_wait_path = ""
            self._lyrics_wait_elapsed = 0.0
        title = os.path.splitext(os.path.basename(path))[0]
        explicit = bool(restart or force)
        active = self._lyrics_job_for(path)
        if active is not None and active.isRunning():
            if not explicit:
                self.set_status(tr("正在识别这首歌的歌词，请稍等…"))
                return
            # 同一首已经在跑：排一个 force 重跑，叫停旧的；旧的 finished 后再起。
            self._drop_queued(path)
            self._lyrics_queue.append((path, True))
            active.requestInterruption()
            self._refresh_lyric_status(path)
            self._show_lyrics_status_text(trf("正在重新开始「{title}」的歌词识别…", title=title))
            if self._lyrics_is_current(path):
                self._show_lyrics_progress(0)
            return
        if explicit:
            self._drop_queued(path)
        elif self._lyrics_queued(path):
            return
        if len(self._lyrics_jobs) >= self._lyrics_parallel_limit():
            self._lyrics_queue.append((path, bool(force)))
            self._refresh_lyric_status(path)       # 行尾立刻换成沙漏（T125）
            if self._lyrics_is_current(path):
                # 等待队列保持 FIFO（不插队）；这里只说清前面还有几首。
                self._show_lyrics_status_text(trf(
                    "排队等待本机识别歌词…（前面还有 {ahead} 首，前面的识别完成后会自动开始，可以继续干别的）",
                    ahead=self._lyrics_queue_ahead(path),
                ))
                panel = getattr(self, "lyrics_panel", None)
                if panel is not None:
                    self._show_lyrics_progress(-1, path=path)
                    panel.set_hint(self._lyrics_empty_hint())
            return
        self._launch_lyrics_job(path, force=bool(force))

    def _interrupt_lyrics_for(self, path: str) -> None:
        """叫停这一首正在跑的本机识别、并撤掉它的排队项（不动别的歌，T138）。

        给「重新生成」里用户选择了现成歌词 / 联网来源的那条路用：旧任务再跑完
        会把刚选的这一份覆盖掉。**不登记 `_lyrics_cancelled`** —— 联网任务与
        本机任务共用同一个 key，登记了会把新的联网结果也一起挡掉；而被叫停的
        `LyricsJob` 本来就不 emit `done`（见 `ui/lyrics_job.py` 模块说明）。
        """
        self._drop_queued(path)
        job = self._lyrics_job_for(path)
        if job is not None and job.isRunning():
            try:
                job.requestInterruption()
            except Exception:          # noqa: BLE001 - 假线程 / 已析构
                pass

    def _launch_lyrics_job(self, path: str, *, force: bool = False) -> None:
        """真的创建并启动一条 `LyricsJob`（调用方已经确认有空位）。"""
        title = os.path.splitext(os.path.basename(path))[0]
        parallel = max(1, self._lyrics_parallel_limit())
        # 线程数按**真正会同时跑的**路数摊薄，而不是按配置上限：
        # 默认 lyrics_parallel=2，若直接 `threads() // parallel`，单首歌在 4 核机器上
        # 只拿到 1 条线程（CPU 闲置、识别奇慢）。这里把正在跑的 + 排队的都算进去
        # （上限仍是配置的并行数），并减去已在跑的任务占用的线程额度，保证总线程
        # 不超过 asr.threads() 的预算；无论如何每条新任务至少拿到 1 条线程。
        budget = asr.threads()
        batch = min(parallel, len(self._lyrics_jobs) + len(self._lyrics_queue) + 1)
        used = sum(
            int(getattr(job, "thread_count", 0) or 0)
            for job in self._lyrics_jobs.values()
        )
        share = min(budget // max(1, batch), max(0, budget - used))
        thread_count = max(1, share)
        job = LyricsJob(path, force=force, script=self._lyrics_script(),
                        prompt=self._lyrics_prompt(path),
                        language=self._lyrics_language(path),
                        thread_count=thread_count, device=self._lyrics_device(),
                        parent=self)
        key = self._lyrics_key(path)
        self._lyrics_cancelled.discard(key)
        job.progress.connect(lambda percent, p=path: self._lyrics_progress(percent, p))
        # GPU 一失败就通知（不等 CPU 跑完）：配置立刻切回 CPU、提示条当场亮起，
        # 用户再打开设置页看到的已经是 CPU（T126 续）。
        job.fallback.connect(self._lyrics_gpu_fallback_now)
        # **不再边听边显示**（T120）：用户明确要求"完全解析到 100% 之后再把歌词打出来"。
        # 识别途中只画进度条；半份歌词会让人以为后面的内容也做好了，跳着听就全错。
        job.done.connect(self._lyrics_job_done)
        job.finished.connect(self._lyrics_job_finished)
        self._lyrics_jobs[key] = job
        self._lyrics_progress_by_path[key] = 0
        self._lyrics_timing[key] = lyrics_timing.ProgressTiming().sample(0)
        self._lyrics_job = job
        if self._lyrics_is_current(path):
            self._show_lyrics_status_text(
                trf("正在本机识别「{title}」的歌词…（可以一边听一边等）", title=title)
            )
            self._show_lyrics_progress(0, path=path)
            panel = getattr(self, "lyrics_panel", None)
            if panel is not None and not panel.has_lyrics():
                panel.set_hint(self._lyrics_empty_hint())
        job.start()
        # 线程真的起来之后才推“正在识别”（`_lyric_status_for()` 看的是 `isRunning()`）。
        self._refresh_lyric_status(path)

    def _pump_lyrics_queue(self) -> None:
        """有空位就把队列里的歌按先后顺序起起来（T121）。"""
        if getattr(self, "_lyrics_closing", False):
            return
        while self._lyrics_queue and len(self._lyrics_jobs) < self._lyrics_parallel_limit():
            path, force = self._lyrics_queue.pop(0)
            if self._lyrics_key(path) in self._lyrics_jobs:
                continue
            self._launch_lyrics_job(path, force=bool(force))
        # 队列少了一首 / 新起了一路：汇总行上的“排队 N 首”当场更新（被别的消息占着就让位）。
        self._refresh_lyrics_status()

    def _refresh_lyrics_progress_panel(self, path: str | None = None) -> None:
        """把**当前曲目**的识别进度 / 排队说明刷到面板上（不碰别的歌）。"""
        panel = getattr(self, "lyrics_panel", None)
        if panel is None:
            return
        if path is None:
            track = self.playlist.current
            path = str(getattr(track, "path", "") or "") if track is not None else ""
        if not path or not self._lyrics_is_current(path):
            return
        key = self._lyrics_key(path)
        job = self._lyrics_jobs.get(key)
        if job is not None and job.isRunning():
            self._lyrics_progress(self._lyrics_progress_by_path.get(key, 0), path)
        else:
            self._show_lyrics_progress(-1, path=path)
            if self._lyrics_status_key is not None or getattr(self, "_status_kind", "") == "lyrics":
                self._refresh_status()
        if not panel.has_lyrics():
            panel.set_hint(self._lyrics_empty_hint())

    def _lyrics_job_finished(self) -> None:
        """线程真的退出了（含被叫停的）：清掉引用，再把排队的歌接着起。

        必须挂 `finished` 而不是 `done`：被叫停的任务**不 emit `done`**（半份结果没用，
        不变量 26），只挂 `done` 的话排队的歌就永远等不到人叫它。
        """
        sender = self.sender()
        finished: str | None = None
        for key, job in list(self._lyrics_jobs.items()):
            if job is sender:
                finished = key
                self._lyrics_jobs.pop(key, None)
                break
        if finished is not None:
            self._lyrics_progress_by_path.pop(finished, None)
            self._lyrics_timing.pop(finished, None)
        else:
            # 已被删除并叫停的任务：它不一定还在 `_lyrics_jobs` 里（删除时摘掉了），
            # 靠线程自己的 `path` 把“忽略迟到信号”的标记撤掉。
            sender_path = str(getattr(sender, "path", "") or "")
            if sender_path:
                key = self._lyrics_key(sender_path)
                self._lyrics_cancelled.discard(key)
                self._lyrics_progress_by_path.pop(key, None)
                self._lyrics_timing.pop(key, None)
        if self._lyrics_job is sender:
            self._lyrics_job = None
        self._pump_lyrics_queue()
        self._refresh_lyrics_progress_panel()
        self._refresh_lyrics_status()

    def _show_lyrics_progress(self, percent: int, *, path: str | None = None) -> None:
        """把识别进度 + 耗时/估算剩余画到面板（T119 / T128）：用户正盯着那块说明牌等结果。

        面板没收起来才画；收起来时 `set_progress(-1)` 之后什么都不会变。
        """
        panel = getattr(self, "lyrics_panel", None)
        if panel is None:
            return
        panel.set_progress(percent)
        if percent < 0:
            panel.set_progress_time("", "")
            return
        if path is None:
            track = self.playlist.current
            path = str(getattr(track, "path", "") or "") if track is not None else ""
        elapsed, remaining = self._lyrics_timing_texts(path)
        panel.set_progress_time(elapsed, remaining)

    def _reset_lyrics_for_regenerate(self, path: str) -> None:
        """「重新生成」确认来源之后、按新来源重建之前：把程序侧旧歌词清干净（T147）。

        用户报的场景：点了「重新生成」并选了「重新分析」，屏幕上却还挂着旧词，
        因为 `write_text(force=True)` 是"等新结果来了再覆盖"，中间那几分钟旧词一直在；
        更糟的是旧记录里的 `edited=True` / `base_rel` 会残留，下一轮又被当成手改副本。
        所以这里一次性收齐：

        * 旧任务（本机识别 / 联网搜索 / 排队 / 开唱后等待倒计时）全部撤掉；
        * 对照表记录 + 镜像歌词文件（含 `.edited.lrc` 手改副本与原版）一起删；
        * `_lyrics_regenerating` 记上这一首 —— 重建期间 `_load_lyrics()` 不许把
          旁边的 `.lrc` / 内嵌 / 参考目录旧歌词自动收回来顶掉新结果；
        * 等新结果落盘（`_lyrics_job_done` / `_write_online_merge`）或失败时再撤掉标记。

        **只动 `<程序目录>\\data\\lyrics`**，音乐目录一个字节都不碰（不变量 40）。
        """
        key = self._lyrics_key(path)
        if not key:
            return
        self._lyrics_regenerating.add(key)
        if key == self._lyrics_wait_key:
            self._lyrics_wait_key = ""
            self._lyrics_wait_path = ""
            self._lyrics_wait_elapsed = 0.0
            self._lyrics_wait_clock = time.monotonic()
        if key == self._lyrics_wait_consumed_key:
            self._lyrics_wait_consumed_key = ""
        self._drop_queued(path)
        self._interrupt_lyrics_for(path)
        online_job = self._online_jobs.pop(key, None)
        if online_job is not None:
            try:
                online_job.requestInterruption()
            except Exception:          # noqa: BLE001 - 假线程 / 已析构的替身
                pass
        self._drop_online_queued(path)
        self._online_candidates.pop(key, None)
        self._online_force.discard(key)
        self._online_attempted.discard(key)
        self._drop_instrumental_sample(path)
        self._lyrics_pending_local.pop(key, None)
        self._lyrics_progress_by_path.pop(key, None)
        self._lyrics_timing.pop(key, None)
        self._lyrics_cache.pop(key, None)
        if self._lyrics_status_key == key:
            self._lyrics_status_key = None
        # 对照表记录（含纯音乐 / 失败次数 / 手改标记）+ 两份歌词文件一起删；
        # 再兜底按镜像路径 unlink 一次（记录早被清掉、文件却还留着的情况）。
        self.lyrics.remove(path)
        mirror_rel = lrc.mirror_rel_path(path)
        if mirror_rel:
            for rel in (mirror_rel, lrc.edited_rel_path(mirror_rel)):
                dest = self.lyrics.abs_path(rel)
                if dest and os.path.isfile(dest):
                    try:
                        os.unlink(dest)
                    except OSError:
                        pass
        self._lyrics_index_save_error()
        self._lyrics_source_announced = ""
        self._refresh_lyric_status(path)

    def _regenerate_source_ready(self, path: str, choice: str, payload: dict) -> bool:
        """只读复核用户选中的现成来源还在不在（必须在清旧歌词之前做，T147）。"""
        if choice == "reference":
            reference = str(payload.get("path") or "")
            if not reference:
                return False
            parsed = lrc.load_file(reference, source=lyr_store.STATE_REFERENCE)
            return bool(
                parsed is not None and not parsed.empty
                and not self._is_instrumental_placeholder(path, parsed)
            )
        if choice == lrc.LOCAL_KIND_EMBEDDED:
            embedded = lrc.read_embedded(path)
            return bool(
                embedded is not None and not embedded.empty
                and not self._is_instrumental_placeholder(path, embedded)
            )
        if choice == lrc.LOCAL_KIND_SIDECAR:
            sidecar = str(payload.get("path") or "")
            if not sidecar or not os.path.isfile(sidecar):
                return False
            parsed = lrc.load_file(sidecar, source=lyr_store.STATE_SIDECAR)
            return bool(
                parsed is not None and not parsed.empty
                and not self._is_instrumental_placeholder(path, parsed)
            )
        if choice == "builtin":
            if payload.get("state") == lyr_store.STATE_EMBEDDED:
                embedded = lrc.read_embedded(path)
                return bool(
                    embedded is not None and not embedded.empty
                    and not self._is_instrumental_placeholder(path, embedded)
                )
            sidecar = str(payload.get("path") or "") or lrc.find_sidecar(path)
            if sidecar and os.path.isfile(sidecar):
                parsed = lrc.load_file(sidecar, source=lyr_store.STATE_SIDECAR)
                if (
                    parsed is not None and not parsed.empty
                    and not self._is_instrumental_placeholder(path, parsed)
                ):
                    return True
            # 旁挂刚好没了但内嵌还在：`_collect_source_lyrics(kind="builtin")` 会退回内嵌。
            embedded = lrc.read_embedded(path)
            return bool(
                embedded is not None and not embedded.empty
                and not self._is_instrumental_placeholder(path, embedded)
            )
        return False

    def _available_regenerate_choices(self, path: str) -> list[tuple[str, dict]]:
        """列出「重新生成」可选的顶层来源（T154）：本地歌词 / 联网 / 本地生成。

        探测本身**不写任何文件**（只读标签 / 列目录）；本地多份时把候选一起带出去，
        用户选完才落盘。
        """
        options: list[tuple[str, dict]] = []
        sources = self._local_lyrics_sources(path)
        local = [item.to_dict() for item in sources if not item.placeholder]
        if local:
            options.append(("local", {"candidates": local}))
        if self._lyrics_online_enabled():
            options.append(("online", {}))
        options.append(("analyze", {}))
        return options

    def _ask_regenerate_choice(self, path: str, options) -> str:
        """顶层三选一：本地歌词 / 联网（LRCLIB）/ 本地生成 / 取消（非无头才走到这里）。"""
        local_payload = next((p for kind, p in options if kind == "local"), {})
        candidates = list(local_payload.get("candidates") or [])
        online_available = (
            any(kind == "online" for kind, _payload in options)
            and self._lyrics_online_enabled()
        )
        dialog = RegenerateChoiceDialog(
            candidates, online_available=online_available, parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return ""
        return str(dialog.choice or "")

    def regenerate_lyrics(self) -> bool:
        """「重新生成歌词」：先让用户选来源，**清掉程序侧旧歌词**，再按选择重建（T147）。

        确认来源之后先 `_reset_lyrics_for_regenerate()`：旧记录（含 `edited=True` /
        `base_rel`）、镜像文件（含 `.edited.lrc` 手改副本）、旧任务与排队项全部清掉，
        避免「新结果还没来，屏幕上还挂着旧词」以及旧手改标记残留。
        清空之前先做只读校验：现成来源还在不在、组件装没装、联网能不能发 —— 校验不过
        就一个字都不动（点「取消」同样不动）。无头环境不弹框，沿用"现成优先、没有才
        分析"的老路（不变量 8）。
        """
        track = self.playlist.current
        path = str(getattr(track, "path", "") or "") if track is not None else ""
        if not path:
            self.set_status(tr("没有正在播放的歌曲：先点一首，再生成歌词"))
            return False
        if not self._lyrics_show():
            self.set_status(tr("先在「设置 → 歌词」里打开「开启歌词功能」，才能生成歌词"))
            return False
        options = self._available_regenerate_choices(path)
        payload: dict = {}
        local_candidates: list[dict] = []
        if headless():
            # 无头环境绝不弹框、也绝不联网：本地优先（按固定顺序取第一份），没有才分析。
            local_opt = next(
                (item for item in options if item[0] in ("local", "builtin", "reference")),
                None,
            )
            if local_opt is None:
                choice, payload = "analyze", {}
            elif local_opt[0] == "local":
                local_candidates = list(local_opt[1].get("candidates") or [])
                picked = self._ask_local_lyrics_choice(path, local_candidates)
                if picked:
                    choice = str(picked.get("kind") or "")
                    payload = dict(picked)
                    payload["state"] = choice
                else:
                    choice, payload = "analyze", {}
            else:
                choice, payload = local_opt
        else:
            choice = self._ask_regenerate_choice(path, options)
            if not choice:
                self.set_status(tr("已取消重新生成：当前歌词没有变化"))
                return False
            payload = next((p for kind, p in options if kind == choice), {})
            if choice in ("builtin", "reference") and not payload:
                # 兼容旧调用 / 测试替身直接返回 "reference" / "builtin"：
                # 从本地候选里挑对应那份，等价于新的两级选择。
                local_payload = next((p for kind, p in options if kind == "local"), {})
                pool = list(local_payload.get("candidates") or [])
                if choice == "reference":
                    picked = next(
                        (item for item in pool if item.get("kind") == lrc.LOCAL_KIND_REFERENCE),
                        None,
                    )
                else:
                    picked = pool[0] if pool else None
                if picked:
                    payload = dict(picked)
                    payload["state"] = payload.get("kind")
            if choice == "local":
                local_candidates = list(payload.get("candidates") or [])
                if not local_candidates:
                    self.set_status(tr("这次没有可用的本地歌词：当前歌词没有变化"))
                    return False
                if len(local_candidates) == 1:
                    picked = dict(local_candidates[0])
                else:
                    # 即使上次选过也照样把清单摆出来（默认高亮上次那份），允许改选。
                    picked = self._ask_local_lyrics_choice(path, local_candidates)
                if not picked:
                    # 取消本地选择 = 这次什么都别做：绝不落到联网或本机生成。
                    self.set_status(tr("已取消重新生成：当前歌词没有变化"))
                    return False
                choice = str(picked.get("kind") or "")
                payload = dict(picked)
                payload["state"] = choice
        if not choice:
            self.set_status(tr("已取消重新生成：当前歌词没有变化"))
            return False
        # --- 清空之前先把每种选择的"能不能做"校验完：不过就一个字都不动 ---
        if choice in (
            "builtin", "reference",
            lrc.LOCAL_KIND_EMBEDDED, lrc.LOCAL_KIND_SIDECAR,
        ):
            if not self._regenerate_source_ready(path, choice, payload):
                self.set_status(tr("这次选中的现成歌词已经读不到了：当前歌词没有变化"))
                return False
        if choice == "online":
            display_title = self._online_display_title(path)
            if not display_title or not self._lyrics_online_sources():
                self.set_status(tr("联网查找歌词没有启动：请确认这首歌有歌名信息，或稍后再试"))
                return False
        if choice == "analyze" and not self._lyrics_ready():
            self._maybe_download_lyrics_components()
            self.set_status(
                trf("识别组件还没装好：正在自动下载（约 {mb} MB，只下一次），装好之后重新点一次",
                    mb=self._lyrics_component_mb()),
                seconds=0,
            )
            return False
        # --- 校验通过：清空程序侧旧歌词（重建期间 `_load_lyrics()` 被抑制）---
        key = self._lyrics_key(path)
        self._reset_lyrics_for_regenerate(path)
        if choice == "online":
            self._clear_lyrics_wait()
            self._sync_lyrics(force=True)
            if self._start_online_lyrics_job(path, force=True):
                self._refresh_lyrics_progress_panel(path)
                self._show_lyrics_status_text(
                    trf("正在联网查找「{title}」的歌词（只发歌名 / 艺术家 / 时长）…",
                        title=os.path.splitext(os.path.basename(path))[0])
                )
                return True
            self._lyrics_regenerating.discard(key)
            self.set_status(tr("联网查找歌词没有启动：请确认这首歌有歌名信息，或稍后再试"))
            return False
        if choice in (
            "builtin", "reference",
            lrc.LOCAL_KIND_EMBEDDED, lrc.LOCAL_KIND_SIDECAR,
        ):
            parsed = self._collect_source_lyrics(path, kind=choice, payload=payload)
            self._lyrics_regenerating.discard(key)
            if parsed is not None and not parsed.empty:
                self._lyrics_cache.pop(lyr_store.path_key(path), None)
                self._lyrics_source_announced = ""
                self._sync_lyrics(force=True)
                if choice == "reference":
                    self.set_status(trf(
                        "已重新收集到参考歌词目录里的歌词（{n} 行）：{name}，没有重新识别",
                        n=len(parsed.lines),
                        name=os.path.basename(str(payload.get("path") or "")),
                    ))
                elif choice in (lrc.LOCAL_KIND_EMBEDDED, lrc.LOCAL_KIND_SIDECAR):
                    self.set_status(trf(
                        "已重新收集到这首歌自带的歌词（{n} 行）：{kind} · {name}，没有重新识别",
                        n=len(parsed.lines),
                        kind=local_kind_label(choice),
                        name=os.path.basename(str(payload.get("path") or "")),
                    ))
                else:
                    self.set_status(trf(
                        "已重新收集到这首歌自带的歌词（{n} 行）：旁边 .lrc / 内嵌标签优先，没有重新识别",
                        n=len(parsed.lines),
                    ))
                return True
            self._sync_lyrics(force=True)
            msg = tr("歌词没能写进歌词目录（检查那个目录的写权限 / 磁盘空间）")
            self.show_notice(msg, side="music", seconds=0)
            self.set_status(msg, seconds=0)
            return False
        # 重新分析：先立刻清掉面板上的旧词 / 旧纯音乐结论，再叫停旧任务并重排。
        # T163：用户亲自选了「本地生成」之后，这首歌本轮自动获取不再回头联网查
        # （`_reset_lyrics_for_regenerate()` 刚把它从 `_online_attempted` 撤掉；
        # 若这里不补回，识别失败后的自动流程又会悄悄联网查一次，抢走用户的选择）。
        self._online_attempted.add(self._lyrics_key(path))
        self._clear_lyrics_wait()
        self._sync_lyrics(force=True)
        title = os.path.splitext(os.path.basename(path))[0]
        self._start_lyrics_job(path, force=True, restart=True)
        self._show_lyrics_status_text(
            trf("正在重新生成「{title}」的歌词：几分钟，全部在本机离线运行", title=title)
        )
        return True

    def _collect_source_lyrics(self, path: str, *, kind: str | None = None,
                               payload: dict | None = None,
                               candidates: list | None = None):  # noqa: ANN201 - Lyrics | None
        """把现成歌词收进歌词目录并返回它，同时记住这份本地来源（T154）。

        固定优先级：**内嵌 → 歌曲旁边同名文件 → 参考歌词目录**；`kind` 可指定
        具体一档（`embedded` / `sidecar` / `reference`），也兼容旧的 `builtin`
        （旁边文件优先、没有就内嵌）与 `None`（按新优先级逐个试）。只写
        `<程序目录>\\lyrics\\`，源文件一个字节都不动（不变量 40）。读不到返回
        `None`，绝不抛。
        """
        payload = payload or {}
        key = lyr_store.path_key(path)

        def _remember(kind_name: str, source_path: str, parsed) -> None:
            """写盘成功后把「用户确认的就是这一份」记进对照表。"""
            sources = self._local_lyrics_sources(path)
            usable = [item for item in sources if not item.placeholder]
            made = [item.to_dict() for item in usable]
            if candidates is not None:
                made = [dict(item) for item in candidates]
                for item in made:
                    if "key" not in item:
                        item["key"] = self._local_source_key(item)
            wanted = self._local_source_key({
                "kind": kind_name,
                "path": path if kind_name == lyr_store.STATE_EMBEDDED else source_path,
            })
            record = next(
                (item for item in made
                 if self._local_source_key(item) == wanted),
                None,
            )
            if record is None:
                record = {
                    "kind": kind_name,
                    "path": path if kind_name == lyr_store.STATE_EMBEDDED else source_path,
                    "name": os.path.basename(
                        path if kind_name == lyr_store.STATE_EMBEDDED else source_path
                    ),
                    "timed": bool(parsed.timed),
                    "lines": len(parsed.lines),
                    "key": wanted,
                }
                made.append(record)
            signature = lrc.local_sources_signature(usable) if usable else ""
            self.lyrics.remember_local_choice(
                path, record, signature=signature, candidates=made, save=False,
            )

        def _sidecar():
            sidecar = ""
            if payload.get("state") == lyr_store.STATE_SIDECAR:
                sidecar = str(payload.get("path") or "")
            sidecar = sidecar or lrc.find_sidecar(path)
            if not sidecar:
                return None
            candidate = lrc.load_file(sidecar, source=lyr_store.STATE_SIDECAR)
            if candidate is None or candidate.empty or self._is_instrumental_placeholder(path, candidate):
                return None
            dest = self.lyrics.copy_sidecar(path, sidecar, save=False)
            parsed = lrc.load_file(dest, source=lyr_store.STATE_SIDECAR) if dest else None
            if parsed is not None and not parsed.empty:
                _remember(lyr_store.STATE_SIDECAR, sidecar, parsed)
                self.lyrics.save()
                self._lyrics_index_save_error()
                self._lyrics_cache.pop(key, None)
                return parsed
            return None

        def _reference():
            reference = ""
            if kind == "reference":
                reference = str(payload.get("path") or "")
            reference = reference or self._find_reference_lyrics(path)
            if not reference:
                return None
            candidate = lrc.load_file(reference, source=lyr_store.STATE_REFERENCE)
            if candidate is None or candidate.empty or self._is_instrumental_placeholder(path, candidate):
                return None
            dest = self.lyrics.copy_reference(path, reference, save=False)
            parsed = lrc.load_file(dest, source=lyr_store.STATE_REFERENCE) if dest else None
            if parsed is not None and not parsed.empty:
                _remember(lyr_store.STATE_REFERENCE, reference, parsed)
                self.lyrics.save()
                self._lyrics_index_save_error()
                self._lyrics_cache.pop(key, None)
                return parsed
            return None

        def _embedded():
            embedded = lrc.read_embedded(path)
            if embedded is None or embedded.empty or self._is_instrumental_placeholder(path, embedded):
                return None
            title, artist = self._track_meta(path)
            text = lrc.to_lrc(embedded, title=title, artist=artist)
            dest = self.lyrics.write_text(
                path, text, state=lyr_store.STATE_EMBEDDED, force=True, save=False,
                origin=str(path),
            )
            if dest:
                embedded.source = lyr_store.STATE_EMBEDDED
                _remember(lyr_store.STATE_EMBEDDED, path, embedded)
                self.lyrics.save()
                self._lyrics_index_save_error()
                self._lyrics_cache.pop(key, None)
                return embedded
            return None

        if kind == "reference":
            return _reference()
        if kind == lrc.LOCAL_KIND_SIDECAR:
            return _sidecar()
        if kind == lrc.LOCAL_KIND_EMBEDDED:
            return _embedded()
        if kind == "builtin":
            if payload.get("state") == lyr_store.STATE_EMBEDDED:
                return _embedded()
            got = _sidecar()
            return got if got is not None else _embedded()
        # 未指定（或自适应）：内嵌 → 旁边文件 → 参考目录（T154）。
        for step in (_embedded, _sidecar, _reference):
            got = step()
            if got is not None:
                return got
        return None

    def edit_lyrics(self) -> bool:
        """「编辑歌词」：打开两列表格（时间点只读 / 歌词可改），保存进歌词目录（T120）。

        只写 `<程序目录>\\lyrics\\` 的镜像，**绝不改音乐目录里的任何文件**；保存后打上
        `edited=True`，自动识别 / 手动简繁转换 / 重新生成都不会覆盖它（不变量 40④）。
        无头环境直接返回 `False`（不变量 8：自动化测试不许弹模态框）。
        """
        if headless():
            return False
        track = self.playlist.current
        path = str(getattr(track, "path", "") or "") if track is not None else ""
        if not path:
            self.set_status(tr("没有正在播放的歌曲：先点一首，再编辑歌词"))
            return False
        if not self._lyrics_show():
            self.set_status(tr("先在「设置 → 歌词」里打开「开启歌词功能」，才能编辑歌词"))
            return False
        active = self._lyrics_job_for(path)
        if active is not None and active.isRunning():
            self.set_status(tr("这首歌的歌词正在识别中：等完成后再编辑"))
            return False
        if self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL:
            # 已经认定为纯音乐（本机分析判成 / 手动标记 / 联网结果），就不再允许手编
            # 歌词（T168）：有词却又标着"纯音乐"本身就是矛盾结论。想再找一遍的出口是
            # 「重新生成」（重新选来源）；这里不改任何记录，直接拒绝。
            self.set_status(
                tr("这首歌已被认定为纯音乐：不能编辑歌词（想再找一遍请点「重新生成」）")
            )
            return False
        lyrics = self._load_lyrics(path)
        if lyrics is None or lyrics.empty:
            self.set_status(tr("这首歌还没有歌词：先等识别完成，再编辑歌词"))
            return False
        title, _artist = self._track_meta(path)
        dialog = LyricsEditDialog(lyrics, title=title, parent=self)
        # FakeDialog / 旧调用可能没有这个方法：有就同步"能不能恢复"。
        if hasattr(dialog, "set_can_restore"):
            dialog.set_can_restore(self.lyrics.can_restore(path))
        if not dialog.exec():
            return False
        if callable(getattr(dialog, "restore_requested", None)) and dialog.restore_requested():
            if not self.lyrics.restore_original(path):
                if not self._lyrics_index_save_error():
                    self.set_status(tr("这首歌词没有可恢复的原版（可能原文件已经不在硬盘上了）"))
                return False
            self._lyrics_cache.clear()
            self._lyrics_source_announced = ""
            self._sync_lyrics(force=True)
            self.set_status(tr("已恢复原来的歌词（手改副本还留在歌词目录里）"))
            self._lyrics_index_save_error()
            return True
        edited = dialog.result_lyrics()
        if edited is None:
            return False
        state = self.lyrics.state(path)
        if state not in lyr_store.WITH_LYRIC:
            state = lyr_store.STATE_IMPORTED
        artist = _artist
        text = lrc.to_lrc(edited, title=title, artist=artist)
        # T121 续：手改内容写进**副本** `歌名.edited.lrc`，原版（生成 / 收集的那份）
        # 保持不动；`rel` 指向副本、`base_rel` 记原版，随时可以「恢复原来歌词」。
        dest = self.lyrics.write_edit_text(path, text, state=state)
        if not dest:
            msg = tr("歌词没能写进歌词目录（检查那个目录的写权限 / 磁盘空间）")
            self.show_notice(msg, side="music", seconds=0)
            self.set_status(msg, seconds=0)
            return False
        self._lyrics_cache.clear()
        self._lyrics_source_announced = ""
        self._sync_lyrics(force=True)
        self.set_status(
            trf("已保存你修改的歌词（{n} 行）：{name}",
                n=len(edited.lines), name=os.path.basename(dest))
        )
        self._lyrics_index_save_error()
        return True

    def convert_lyrics_script(self) -> bool:
        """「繁简体转换」：把当前这首歌的歌词按文字自身判断方向转一次（T135）。

        和设置里的 `lyrics_script` 完全分开：那个设置只管**之后本机识别新生成**的
        歌词；这一颗按钮是单首手动动作 —— 任何来源（旁挂 / 内嵌 / 参考 / 联网 /
        本机生成）都能转，但**只写 `<程序目录>\\lyrics\\歌名.edited.lrc`**：
        原版留在 `base_rel`、源目录一个字节都不动，`edited=True` 保护它不被自动流程
        覆盖；再点一次就把同一份 `.edited.lrc` 转回另一种字形；「恢复原来歌词」
        仍可随时切回原版。时间轴 / 元数据由 `lyrics.convert_lyric_text()` 原样保留。

        判断规则（`zhconv.auto_target()`）：含日文假名 / 韩文谚文跳过；没有汉字
        （纯英文 / 数字）不转；有汉字时按简体独有 / 繁体独有字符计数决定方向，
        数量相同（无法判断）就拒绝并说明，绝不瞎猜。
        """
        track = self.playlist.current
        path = str(getattr(track, "path", "") or "") if track is not None else ""
        if not path:
            self.set_status(tr("没有正在播放的歌曲：先点一首，再转换简繁"))
            return False
        if not self._lyrics_show():
            self.set_status(tr("先在「设置 → 歌词」里打开「开启歌词功能」，才能转换歌词"))
            return False
        active = self._lyrics_job_for(path)
        if active is not None and active.isRunning():
            self.set_status(tr("这首歌的歌词正在识别中：等完成后再转换简繁"))
            return False
        lyrics = self._load_lyrics(path)
        if lyrics is None or lyrics.empty:
            self.set_status(tr("这首歌还没有歌词：先等识别完成，再转换简繁"))
            return False
        plain = lyrics.plain_text()
        if zhconv.is_kana_or_hangul(plain):
            self.set_status(tr("这份歌词包含日文假名或韩文，自动繁简转换会跳过它"))
            return False
        if not zhconv.has_han(plain):
            self.set_status(tr("这份歌词里没有中文，不需要转换"))
            return False
        target = zhconv.auto_target(plain)
        if not target:
            self.set_status(
                tr("无法判断这份歌词该转简体还是繁体（简繁特征一样多），没有转换")
            )
            return False
        mirror = self.lyrics.lrc_path(path)
        raw = lrc.read_text(mirror) if mirror else ""
        if raw:
            # 只转歌词正文：时间标签、元数据、换行与增强型 LRC 标签位置全部原样保留。
            converted = lrc.convert_lyric_text(
                raw, lambda chunk: zhconv.convert(chunk, target)
            )
        else:                       # pragma: no cover - `_load_lyrics` 成功时镜像一定在
            converted_lyrics = lrc.Lyrics(
                lines=[
                    lrc.LyricLine(line.time, zhconv.convert(line.text, target))
                    for line in lyrics.lines
                ],
                timed=lyrics.timed,
                meta=dict(lyrics.meta),
            )
            converted = lrc.to_lrc(converted_lyrics, by="")
        state = self.lyrics.state(path)
        if state not in lyr_store.WITH_LYRIC:
            state = lyr_store.STATE_IMPORTED
        dest = self.lyrics.write_edit_text(path, converted, state=state)
        if not dest:
            msg = tr("歌词没能写进歌词目录（检查那个目录的写权限 / 磁盘空间）")
            self.show_notice(msg, side="music", seconds=0)
            self.set_status(msg, seconds=0)
            return False
        self._lyrics_cache.clear()
        self._lyrics_source_announced = ""
        self._sync_lyrics(force=True)
        self.set_status(trf(
            "已转换为{script}并保存为手改副本（原版保留）：{name}",
            script=self._lyrics_script_label(target),
            name=os.path.basename(dest),
        ))
        self._lyrics_index_save_error()
        return True

    def _lyrics_progress(self, percent: int, path: str | None = None) -> None:
        """识别进度（0~100）：状态行 + 面板里的进度条各写一份（T119 / T120）。

        面板里那条进度条给"眼睛停在这块说明牌上"的人看；状态行给"在看列表"的人看。
        歌词要到 100% 才显示（用户要求），所以中途只推进进度、不推半份歌词。
        T121：后台还在识别别的歌时，它的进度只记在自己那一格，不抢当前屏幕。
        """
        value = max(0, min(100, int(percent)))
        key = ""
        if path:
            key = self._lyrics_key(path)
            if key in self._lyrics_cancelled:
                return
            self._lyrics_progress_by_path[key] = value
            timing = self._lyrics_timing.get(key)
            if timing is None:
                timing = self._lyrics_timing[key] = lyrics_timing.ProgressTiming()
            timing.sample(value)
            if not self._lyrics_is_current(path):
                return
        self._show_lyrics_progress(value, path=path)
        title = self._lyrics_title_for(path)
        text = trf("正在本机识别歌词：{percent}%（{title}）", percent=value, title=title)
        if key:
            text += self._lyrics_timing_suffix(key)
        self._show_lyrics_status_text(text, key=key or None)

    def _lyrics_job_done(self, res: dict) -> None:
        """识别结果落盘（T114）：有词 → 生成 LRC；两个证据都说没人唱 → 标纯音乐。"""
        if not isinstance(res, dict):
            return
        path = str(res.get("path") or "")
        if not path:
            return
        key = self._lyrics_key(path)
        if key in self._lyrics_cancelled:
            return
        # 结果真的回来了 / 失败了：重建窗口到此结束，撤掉"不许自动取词"的抑制标记
        # （T147）。成功时下面紧接着写盘并 `_sync_lyrics()`；失败时也恢复正常空歌逻辑。
        self._lyrics_regenerating.discard(key)
        if self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL:
            return          # 已经手工标成纯音乐：迟到的识别结果不许重新写回歌词（T128）
        if not os.path.isfile(path):
            # 文件刚被用户删掉（轮询还没扫到）：结果直接作废，别往歌词目录写新文件。
            self._purge_lyrics_for_deleted_track(path)
            self._refresh_lyric_status()
            self._refresh_lyrics_status()
            return
        current = self._lyrics_is_current(path)
        if current:
            self._show_lyrics_progress(-1, path=path)
        if res.get("gpu_fallback"):
            self._handle_gpu_fallback()
        # T131：本机识别失败 / 什么都没听出来时，如果在线候选已经够强（同一个歌手、
        # 元数据高匹配），照样可以采用它的纯文本 / 在线时间轴 —— 以前这段只在
        # 「组件没装」时走，装了组件但识别为空就落进纯音乐 / 失败分支，联网结果白丢。
        if not res.get("ok") or not list(res.get("segments") or []):
            if self._adopt_online_without_asr(
                path, force=bool(res.get("force")), quiet=not current
            ):
                return
        if not res.get("ok"):
            error = str(res.get("error") or "").strip() or tr("未知原因")
            if not self._lyrics_ready():
                # 组件不完整（最典型：老版本留下的半份，缺 srt / cffi，T116）：
                # 不当成"这首歌出错"，而是把组件补下来 —— 否则用户每切一首歌都吃一条红字。
                self._maybe_download_lyrics_components()
                if current:
                    self.set_status(
                        trf("识别组件还没装好（{error}）：正在自动补下，装好之后会重新识别这首歌",
                            error=error)
                    )
                return
            # 自动识别是**后台行为**：某首歌解不开 / 读不全只该在状态行说一句，
            # 别拿红条把整个窗口钉住（红条留给"文件出事了"）。记一次失败，
            # 试到上限（LyricsStore.MAX_ATTEMPTS）就不再自动重试。
            count = self.lyrics.bump_attempts(path)
            self._lyrics_index_save_error()
            self._refresh_lyric_status(path)
            if current:
                # 先 sync 再写结果：sync 末尾会把“当前正在识别”的进度推到状态栏，
                # 顺序反了会把这条失败原因当场顶掉（T122 续）。
                self._sync_lyrics(force=True)
                self.set_status(
                    trf("这首歌的歌词没能生成：{error}（第 {n} 次尝试）", error=error, n=int(count))
                )
            return
        segments = list(res.get("segments") or [])
        ratio = float(res.get("ratio") or 0.0)
        seconds = float(res.get("seconds") or 0.0)
        # T158：纯音乐上 Whisper 也会编出段落（「Terima kasih telah menonton」/重复的
        # `Zither Harp`），所以**必须先判纯音乐再决定写不写盘**；倒过来写成
        # `if segments: 写盘 return` 的话，下面那段对非空 segments 永远执行不到。
        if asr.looks_instrumental(segments, ratio, duration=seconds):
            self._online_candidates.pop(key, None)
            self._online_force.discard(key)
            self._mark_instrumental(path, ratio, quiet=not current)
            return
        if segments:
            self._write_generated_lyrics(path, segments, force=bool(res.get("force")),
                                         quiet=not current)
            return
        # 本机没听出词、在线候选也没被采用（上面的 `_adopt_online_without_asr` 已经
        # 试过强匹配）：这份候选已经用完了，别留着影响以后的重跑（同 `_write_generated_lyrics`）。
        self._online_candidates.pop(key, None)
        self._online_force.discard(key)
        # 一个字都没听出来、但频段能量不像人声又不完全是：**不下结论**，
        # 只记一次失败（上限见 LyricsStore.MAX_ATTEMPTS），下次再试。
        count = self.lyrics.bump_attempts(path)
        self._lyrics_index_save_error()
        self._refresh_lyric_status(path)
        if current:
            msg = trf("没能从这首歌里听出歌词（第 {n} 次尝试，可以换一首词清楚的再试）",
                      n=int(count))
            self._sync_lyrics(force=True)
            self.set_status(msg)

    def _write_generated_lyrics(self, path: str, segments, *, force: bool = False,
                                quiet: bool = False) -> None:
        """把识别结果写进歌词目录（**只写歌词目录**，源文件一个字节都不动）。

        `quiet=True`：这是后台另一首歌完成了 —— 落盘就行，不许把当前屏幕的
        进度条 / 状态行 / 歌词面板换掉（T121，用户切到 B 时 A 还在后台继续）。
        """
        key = self._lyrics_key(path)
        self._lyrics_regenerating.discard(key)
        self._lyrics_pending_local.pop(key, None)
        cand = self._online_candidates.get(key)
        if cand is not None:
            merge = lyrics_online.merge_with_asr(
                cand, segments, duration=self._track_duration(path),
            )
            if merge.adopted:
                self._write_online_merge(path, merge, force=force, quiet=quiet)
                return
            self._online_candidates.pop(key, None)
            self._online_force.discard(key)
        title, artist = self._track_meta(path)
        text = lrc.to_lrc(asr.segments_to_lyrics(segments), title=title, artist=artist)
        dest = self.lyrics.write_text(
            path,
            text,
            state=lyr_store.STATE_GENERATED,
            engine="whisper.cpp",
            force=force,
            origin="",
        )
        if not dest:
            msg = tr("歌词没能写进歌词目录（检查那个目录的写权限 / 磁盘空间）")
            self.show_notice(msg, side="music", seconds=0)
            self.set_status(msg, seconds=0)
            return
        self._refresh_lyric_status(path)      # 后台完成也要让这一行亮起状态（T125）
        if quiet or not self._lyrics_is_current(path):
            self._lyrics_index_save_error()
            return
        self._sync_lyrics(force=True)
        self.set_status(
            trf("已生成 {n} 行歌词（本机识别，可能不准，可以自己改）：{name}",
                n=len(segments), name=os.path.basename(dest))
        )
        self._lyrics_index_save_error()

    def _mark_instrumental(self, path: str, ratio: float, *, quiet: bool = False) -> None:
        """两个证据都指向"没人唱"：记成纯音乐，面板露一句结论（T114）。"""
        self._lyrics_regenerating.discard(self._lyrics_key(path))
        self._lyrics_pending_local.pop(self._lyrics_key(path), None)
        self._online_attempted.discard(self._lyrics_key(path))
        if not self.lyrics.mark_instrumental(path, engine="whisper.cpp", confidence=ratio):
            self._lyrics_index_save_error()
            if not quiet and self._lyrics_is_current(path):
                msg = tr("这首歌的歌词你改过，所以没有改成「纯音乐」标记")
                self.set_status(msg)
            return
        self._refresh_lyric_status(path)      # 后台判定纯音乐也要让这一行亮起状态（T125）
        if quiet or not self._lyrics_is_current(path):
            self._lyrics_index_save_error()
            return
        self._sync_lyrics(force=True)
        self.set_status(tr("没听出人声，已标记为纯音乐：以后不再重复识别"))
        self._lyrics_index_save_error()

    def _mark_online_instrumental(self, path: str, cand, *, quiet: bool = False) -> bool:
        """T166：联网结果明确写着「纯音乐」（`This track is instrumental`）：记成纯音乐。

        为什么不能在拿到这种候选后还去跑本机识别：用户实测Composer A 的示例曲目（纯钢琴曲）——
        LRCLIB 记录只是 `This track is instrumental`，程序却退回本机识别，Whisper 在
        钢琴曲上编出整屏幻觉歌词。源站已经给了「这是纯音乐」的结论，就把它记成
        `state=instrumental`（面板显示那句固定说明、行尾换成纯音乐图标），几分钟的
        识别直接省掉。自动判定仍不覆盖用户手改过的歌词（`mark_instrumental()` 默认
        `allow_edited=False`，返回 False 时按原流程继续，绝不删用户改过的词）。
        """
        key = self._lyrics_key(path)
        provider = lyrics_online.source_label(str(getattr(cand, "source", "") or "")) or "?"
        try:
            confidence = float(getattr(cand, "score", 0.0) or 0.0)
        except (TypeError, ValueError):
            confidence = 0.0
        if not self.lyrics.mark_instrumental(path, engine="online", confidence=confidence):
            self._lyrics_index_save_error()
            return False
        self._lyrics_regenerating.discard(key)
        self._lyrics_pending_local.pop(key, None)
        self._online_attempted.discard(key)
        self._online_candidates.pop(key, None)
        self._online_force.discard(key)
        self._drop_online_queued(path)
        self._refresh_lyric_status(path)
        if quiet or not self._lyrics_is_current(path):
            self._lyrics_index_save_error()
            return True
        self._sync_lyrics(force=True)
        self.set_status(trf(
            "联网歌词（{provider}）写着这首歌是纯音乐，已标记为纯音乐：以后不再重复识别",
            provider=provider,
        ))
        self._lyrics_index_save_error()
        return True

    def _start_instrumental_sample_check(self, path: str, cand, *,
                                         force: bool = False,
                                         quiet: bool = False) -> bool:
        """T175：起一条 `InstrumentalSampleJob` 复核联网的「纯音乐」结论。

        返回 True = 复核已经开始（结果走 `_instrumental_sample_done`）；False =
        现在起不来（已取消 / 文件不在），调用方不得凭声明标纯音乐。
        只起本地线程（解码 + 算语音频段占比），不联网、不写任何文件。
        """
        key = self._lyrics_key(path)
        if not key or key in self._lyrics_cancelled:
            return False
        if not os.path.isfile(path):
            return False
        prev = self._sample_jobs.get(key)
        if prev is not None:
            try:
                prev.requestInterruption()
            except Exception:            # noqa: BLE001 - 已析构的假线程 / 测试替身
                pass
        job = InstrumentalSampleJob(path, parent=self)
        job.done.connect(self._instrumental_sample_done)
        job.finished.connect(self._instrumental_sample_finished)
        self._sample_jobs[key] = job
        self._sample_pending[key] = (cand.to_dict(), bool(force), bool(quiet))
        job.start()
        return True

    def _drop_instrumental_sample(self, path: str) -> None:
        """T175：撤掉这首歌的本地抽样复核线程与待判定候选（删除 / 标纯音乐 / 重新生成）。"""
        key = self._lyrics_key(path)
        if not key:
            return
        self._sample_pending.pop(key, None)
        job = self._sample_jobs.pop(key, None)
        if job is not None:
            try:
                job.requestInterruption()
            except Exception:            # noqa: BLE001 - 已析构的假线程 / 测试替身
                pass

    def _instrumental_sample_finished(self) -> None:
        """线程结束后把 `_sample_jobs` 里的引用摘掉（没发过 done 的取消路径也清干净）。"""
        sender = self.sender()
        for key, job in list(self._sample_jobs.items()):
            if job is sender:
                self._sample_jobs.pop(key, None)
                if key in self._sample_pending and self._sample_jobs.get(key) is None:
                    self._sample_pending.pop(key, None)
                break

    def _instrumental_sample_done(self, res: dict) -> None:
        """T175：本地抽样复核结果回来了 —— 听到人声就丢掉联网结论、继续本机识别。"""
        if not isinstance(res, dict):
            return
        path = str(res.get("path") or "")
        if not path:
            return
        key = self._lyrics_key(path)
        sender = self.sender()
        if sender is not None and self._sample_jobs.get(key) is not sender:
            return                  # 旧复核任务迟到的结果，忽略
        pending = self._sample_pending.pop(key, None)
        if pending is None:
            return
        if key in self._lyrics_cancelled:
            return
        if self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL:
            return                  # 用户已经手动标成纯音乐
        if not os.path.isfile(path):
            return
        raw_cand, force, quiet = pending
        cand = lyrics_online.candidate_from_dict(raw_cand)
        if cand is None:
            return
        if not bool(res.get("ok")):
            # 复核本身失败（解码失败等）：不能证明「没人唱」，按保守处理 ——
            # 不信这条联网结论，继续本机识别（错误 / 缺组件由那条流程照常说）。
            self._online_candidates.pop(key, None)
            self._continue_after_online(path, force=bool(force))
            return
        if bool(res.get("has_voice")):
            # 听到人声：源站的「纯音乐」声明与本机音频对不上（《示例歌名辛》就是这种
            # 同名别版记录）。丢掉候选，绝不标纯音乐，接着走本机识别。
            self._online_candidates.pop(key, None)
            if not quiet and self._lyrics_is_current(path):
                self.set_status(tr(
                    "联网说这首歌是纯音乐，但本机抽样听到了人声：继续本机识别歌词…"
                ))
            self._continue_after_online(path, force=bool(force))
            return
        # 抽样没听到人声：可以采信联网结论。手改歌词仍受保护（返回 False 时继续识别）。
        if self._mark_online_instrumental(path, cand, quiet=quiet):
            return
        self._continue_after_online(path, force=bool(force))

    def _cancel_lyrics_work_for(self, path: str) -> None:
        """把一首歌上所有进行中的歌词工作停掉（单首 / 批量「标记为纯音乐」共用）。

        停下之后迟到的结果按 `_lyrics_cancelled` 忽略：被标成纯音乐的歌不许再被写回歌词。
        只碰内存里的任务表与等待状态，不写磁盘、不动音乐目录。
        """
        key = self._lyrics_key(path)
        if not key:
            return
        if key == self._lyrics_wait_key:
            self._lyrics_wait_key = ""
            self._lyrics_wait_path = ""
            self._lyrics_wait_elapsed = 0.0
            self._lyrics_wait_clock = time.monotonic()
        if key == self._lyrics_wait_consumed_key:
            self._lyrics_wait_consumed_key = ""
        self._lyrics_pending_local.pop(key, None)
        self._online_attempted.discard(key)
        self._drop_queued(path)
        job = self._lyrics_jobs.pop(key, None)
        if job is not None:
            self._lyrics_cancelled.add(key)
            try:
                job.requestInterruption()
            except Exception:          # noqa: BLE001 - 已析构的假线程 / 测试替身
                pass
            if self._lyrics_job is job:
                self._lyrics_job = None
        online_job = self._online_jobs.pop(key, None)
        if online_job is not None:
            try:
                online_job.requestInterruption()
            except Exception:          # noqa: BLE001
                pass
        self._drop_online_queued(path)
        self._online_candidates.pop(key, None)
        self._online_force.discard(key)
        self._drop_instrumental_sample(path)
        self._lyrics_regenerating.discard(key)
        self._lyrics_progress_by_path.pop(key, None)
        self._lyrics_timing.pop(key, None)
        self._lyrics_cache.pop(key, None)
        if self._lyrics_status_key == key:
            self._lyrics_status_key = None

    def mark_instrumental_manual(self) -> bool:
        """用户点「这是纯音乐」：立刻停掉这首歌的识别，记成纯音乐（T128）。

        为什么必须让用户自己按：`asr.voice_ratio()` 只看 340~3000 Hz 的能量占比，
        古筝 / 钢琴 / 二胡 / 萨克斯照样落在这个频段里；协奏曲里只要有人念一句旁白，
        占比也会变高。自动判定只能当参考，最后该由用户说了算。

        要做齐的事（少一条用户就能看到矛盾的状态）：
        * 正在跑的本机识别 → `requestInterruption()` 并摘掉引用，迟到的进度 / 结果
          按 `_lyrics_cancelled` 忽略；排队项从队列里摘掉；
        * 正在查的联网歌词 → 叫停并清掉候选 / 已试标记；
        * 开唱后自动识别的倒计时 → 作废，不能过几秒又自己起一个任务；
        * 对照表写 `state=instrumental`（`engine="user"`），删除可能存在的镜像歌词
          （**包括手改副本**：用户主动点下这颗按钮就是明确结论，不能让它看起来没反应，
          T136 续；自动判定才继续把手改歌词当保护对象）；
        * 刷新行尾图标、面板状态与按钮可用性，并在状态行说明怎么撤销。
        只动 `<程序目录>\\lyrics`，音乐目录一个字节都不碰（不变量 40）。
        """
        track = self.playlist.current
        path = str(getattr(track, "path", "") or "") if track is not None else ""
        if not path:
            self.set_status(tr("没有正在播放的歌曲：先点一首，再标记为纯音乐"))
            return False
        active = self._lyrics_job_for(path)
        if (
            self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL
            and not (active is not None and active.isRunning())
            and not self._lyrics_queued(path)
        ):
            self.set_status(tr("这首歌已经标记为纯音乐了"))
            return False
        self._cancel_lyrics_work_for(path)
        if not self.lyrics.mark_instrumental(
            path, engine="user", confidence=0.0, allow_edited=True
        ):
            if not self._lyrics_index_save_error():
                self.set_status(tr("没有改成「纯音乐」标记"))
            return False
        self._lyrics_source_announced = ""
        self._show_lyrics_progress(-1, path=path)
        self._refresh_lyric_status(path)
        self._sync_lyrics(force=True)
        self._refresh_lyrics_status()
        self.set_status(tr("已标记为纯音乐，不再识别"))
        self._lyrics_index_save_error()
        return True

    def mark_selected_instrumental(self, indices, *, confirm: bool = True) -> bool:
        """右键把选中的几首歌一起标成纯音乐（不写音乐目录，只改歌词记录）。

        和单首 `mark_instrumental_manual()` 用同一套收尾：已经标成纯音乐且没有活动任务的
        跳过并计数；其余先叫停本机 / 联网 / 排队 / 倒计时，再一次 `mark_instrumental_many()`
        落盘（一条 `index.json` 写入），最后统一刷一次行尾图标。当前正在播的那首若在选中里，
        同时撤掉歌词面板的结论 / 进度并重推面板。确认框默认「否」；无头环境不弹模态框。
        """
        picked = self._batch_track_indices(indices)
        if not picked:
            return False
        paths: list[str] = []
        seen: set[str] = set()
        for idx in picked:
            path = self.playlist.tracks[idx].path
            key = fav_store.path_key(path)
            if key and key not in seen:
                seen.add(key)
                paths.append(path)
        already: list[str] = []
        pending: list[str] = []
        for path in paths:
            active = self._lyrics_job_for(path)
            if (
                self.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL
                and not (active is not None and active.isRunning())
                and not self._lyrics_queued(path)
            ):
                already.append(path)
            else:
                pending.append(path)
        if not pending:
            self.set_status(tr("所选的歌曲都已经标记为纯音乐了"))
            return False
        if confirm and not headless():
            body = trf(
                "确定要把所选的 {count} 首歌曲标记为纯音乐吗？\n"
                "这些歌曲已有的程序歌词文件（包括手动改过的副本）会被删除，以后也不再自动识别；"
                "音乐文件本身和音乐目录里旁边的 .lrc 不会动。如果标错了，可以逐首在歌词卡片上点"
                "「重新生成」或用「编辑歌词」改回来。",
                count=len(pending),
            )
            if already:
                body += "\n\n" + trf(
                    "其中 {skipped} 首已经标记为纯音乐，会自动跳过。",
                    skipped=len(already),
                )
            answer = QMessageBox.question(
                self,
                tr("将所选歌曲标记为纯音乐"),
                body,
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return False
        for path in pending:
            self._cancel_lyrics_work_for(path)
        marked = self.lyrics.mark_instrumental_many(
            pending, engine="user", confidence=0.0, allow_edited=True
        )
        current = self.playlist.current
        current_path = str(getattr(current, "path", "") or "") if current is not None else ""
        current_key = fav_store.path_key(current_path) if current_path else ""
        current_marked = bool(current_key) and any(
            fav_store.path_key(path) == current_key for path in pending
        )
        if current_marked:
            self._lyrics_source_announced = ""
            self._show_lyrics_progress(-1, path=current_path)
        self._refresh_lyric_status()
        if current_marked:
            self._sync_lyrics(force=True)
        self._refresh_lyrics_status()
        if self._lyrics_index_save_error():
            return True
        if already:
            message = trf(
                "已将 {count} 首歌曲标记为纯音乐（另有 {skipped} 首原来就是，已跳过）",
                count=marked,
                skipped=len(already),
            )
        else:
            message = trf("已将所选的 {count} 首歌曲标记为纯音乐", count=marked)
        self.set_status(message)
        return True

    def clear_instrumental_mark(self) -> bool:
        """撤销当前曲目的「纯音乐」标记（误判的出口，T114）。"""
        track = self.playlist.current
        path = str(getattr(track, "path", "") or "") if track is not None else ""
        if not path:
            self.set_status(tr("没有正在播放的歌曲：先点一首，再撤销标记"))
            return False
        if not self.lyrics.clear_instrumental(path):
            if not self._lyrics_index_save_error():
                self.set_status(tr("这首歌没有「纯音乐」标记"))
            return False
        self._sync_lyrics(force=True)
        self.set_status(tr("已撤销「纯音乐」标记：下次识别会重新分析这首歌"))
        self._lyrics_index_save_error()
        return True

    def _random_active(self) -> bool:
        return any(
            str(self.cfg.get(key, "") or "").strip().lower() == theme.RANDOM_PRESET
            for key in self._COLOR_KEYS.values()
        )

    def _random_seconds(self) -> float:
        """随机换色的间隔（秒）：范围外的值（手改 config.json）一律夹回 10~60。"""
        return clamp_number(
            self.cfg.get("viz_random_seconds", WAVE_RANDOM_SECONDS),
            low=WAVE_RANDOM_MIN,
            high=WAVE_RANDOM_MAX,
            fallback=WAVE_RANDOM_SECONDS,
        )

    def _sync_random_timer(self) -> None:
        """选了「随机」就按配置的间隔开定时器，没选就停掉（别让它空转）。"""
        timer = getattr(self, "_random_timer", None)
        if timer is None:
            return
        if not self._random_active():
            timer.stop()
            return
        timer.start(int(round(self._random_seconds() * 1000)))

    def _rotate_random_colors(self) -> None:
        """定时器到点：给每个选了「随机」的位置重抽一个预设，再把结果画上去。

        抽到的名字只留在内存里，**不写配置** —— 写进去就成了"固定色"，
        下次启动就不是随机的了（这也是设置窗口里那一项显示「随机」而不是色号的原因）。

        强调色（`ui_accent`）换一次要整窗重套一遍 QSS（~4 ms，见 T72），所以它一旦变了
        就走 `_apply_theme()` —— 那条路顺手会把两块波形也重画，别在这儿再刷第二遍。
        """
        if not self._random_active():
            self._random_timer.stop()
            return
        accent_changed = False
        bar_changed = False
        for slot, key in self._COLOR_KEYS.items():
            if str(self.cfg.get(key, "") or "").strip().lower() != theme.RANDOM_PRESET:
                continue
            picked = self._pick_random(slot)
            if slot == "accent" and picked != self._random_colors.get("accent"):
                accent_changed = True
            if slot == "bar" and picked != self._random_colors.get("bar"):
                bar_changed = True
            self._random_colors[slot] = picked
        # 强调色换了要重套 QSS；整曲波形换了也要 —— 主界面 6 颗视图 / 筛选按钮的
        # 高亮色跟着 `viz_color_bar` 走（不是强调色）。只有动态波形变了才只重画波形。
        if accent_changed or bar_changed:
            self._apply_theme()
        else:
            self._paint_wave_colors()


    def _apply_theme(self) -> None:
        """把「界面主题（暗 / 亮）+ 强调色」落到整套 QSS 与自绘配色上。

        为什么整窗重套一遍 QSS：播放键、音量条、勾选框、选中底纹都是 Qt 样式表画的，
        改一个色号最省事的办法就是重新生成一份 stylesheet 再 `setStyleSheet`
        （见 `theme.stylesheet(accent, mode, bar)`；`bar` 只给 6 颗 `accentToggle` 视图 /
        筛选按钮用，T141）。三件事绑在一起，别拆开调：

        1. `theme.set_mode()` 先把 `theme.BG / TEXT / MUTED / LINE / VIZ_TOP …`
           这些模块级色值改掉 —— 自绘控件（波形 / 图片墙 / 播放列表）下一次 paint
           读到的就是新主题的颜色，它们自己不用记"当前是什么主题"；
        2. QSS 重新生成并 `setStyleSheet`（主题 + 强调色一起，颜色没变就跳过，
           见文件头 T72 那段）；**套的是本窗口，不是 QApplication** ——
           `QApplication.setStyleSheet()` 全程攥着 GIL 16~18 ms，音频回调会被饿住，
           用户听到的就是"点一下「亮」音乐就吱嘎两下"；
        3. 把**缓存过像素**的控件刷掉：动态波形的背景渐变（key 里带主题，自动失效，
           但得 `update()`）、图片墙的合成图（留白色烤进 QPixmap 了，必须重做）。

        ⚠️ 必须在 `_build_ui()` **之前**调用（T32 / T23）：QSS 决定按钮内边距和
        最小高度，Qt 只算一次 sizeHint，晚一步套就会把对比模式的高度账算错。
        """
        mode = theme.set_mode(self.cfg.get("ui_theme", theme.DEFAULT_THEME))
        # 强调色也可能选了「随机」：`_color_name("accent")` 会给出这一次抽到的真色号，
        # 千万别直接拿配置里的 `random` 去查色表（那会悄悄退回护眼绿）。
        name = self._color_name("accent")
        color = theme.wave_preset(name, mode)
        bar_name = self._color_name("bar")
        bar_color = theme.wave_preset(bar_name, mode)
        key = (mode, color)
        if key != self._applied_theme or bar_color != self._applied_bar:
            self.setStyleSheet(theme.stylesheet(name, mode, bar_name))
            self._applied_theme = key
            self._applied_bar = bar_color
        if hasattr(self, "playlist_panel"):
            self.playlist_panel.set_accent(color)
        # 波形配色也按**新主题**重算一遍（亮色下预设会压暗一档，见 theme.wave_preset）。
        # 选了「随机」的走 `_random_colors` 里那一次抽到的预设，别在这里退回默认绿。
        self._paint_wave_colors(mode)
        # 歌词当前句的颜色默认跟随强调色：换主题 / 换强调色都走同一条路，
        # 不这样刷一次，浅色主题下那句可能还是压在白底上看不清的旧色（不变量 19）。
        self._apply_lyrics_style()
        if hasattr(self, "slideshow"):
            self.slideshow.refresh_theme()
        # 标题栏那颗「亮」按钮跟着换（勾上 = 现在亮色），提示语也一起重写
        if hasattr(self, "btn_theme"):
            self._update_theme_button()
        if hasattr(self, "slide_caption"):
            self.slide_caption.update()     # 说明行用的是主题的次要文字色
        # 备注条的「当前行」颜色由上面的 `_apply_lyrics_style()` 推过去（T140 修订：
        # 跟歌词同一套色链），这里不再另设一份，免得换主题后两处颜色对不上。

    def _apply_settings(self) -> None:
        self.viz.set_mode(self.cfg.get("viz_mode", "spectrum"))
        self._apply_wave_colors()
        self._apply_theme()
        self._apply_long_audio_limit()
        self.engine.set_output_device(self.cfg.get("audio_device", ""))
        self.engine.set_extended_decoding(bool(self.cfg.get("extended_audio_enabled", False)))
        self._sync_extended_audio()

        self.slideshow.set_interval(
            clamp_number(
                self.cfg.get("image_interval", 4.0),
                low=IMAGE_INTERVAL_MIN,
                high=IMAGE_INTERVAL_MAX,
                fallback=4.0,
            )
        )
        self.slideshow.set_transition(self.cfg.get("image_transition", "fade"))
        self.slideshow.set_fit(self.cfg.get("image_fit", "contain"))
        # 图片缓存张数 / 预解码档位（用户要求"前后翻都缓存、缓存多少可见可调"）
        self.slideshow.set_cache_limit(self.cfg.get("image_cache", 8))
        self.slideshow.set_prefetch(self.cfg.get("image_prefetch", 2))

        mode = self.cfg.get("play_mode", "shuffle")
        self.playlist.mode = mode if mode in MODE_ORDER else "shuffle"
        # 「对比」同屏几条波形（2~5，默认 2，T155）：范围外的值一律夹回合法区间，
        # 免得有人手改 config.json 写个 99 把左边挤爆、写个 1 又变成"对比了个寂寞"。
        try:
            rows = int(self.cfg.get("compare_rows", COMPARE_ROWS_DEFAULT))
        except (TypeError, ValueError):
            rows = COMPARE_ROWS_DEFAULT
        self._compare_rows = max(self.COMPARE_ROWS_MIN, min(self.COMPARE_ROWS_MAX, rows))
        self._update_mode_button()
        self._update_viz_button()
        self._update_volume_icon()
        if hasattr(self, "playlist_panel"):
            self.playlist_panel.setVisible(bool(self.cfg.get("show_playlist", True)))
            self.playlist_panel.set_sort_mode(self._sort_mode(), self._sort_desc())
            self._sync_move_button()
        # 歌词（T113）：显示开关 / 歌词目录 / 文字颜色都在这条路上落到控件上
        if hasattr(self, "lyrics_panel"):
            self._apply_lyrics_settings()
        # 状态栏回执停留时间可能刚在设置里改过：删除 / 移动那两条跟着换
        if hasattr(self, "_delete_status_seconds"):
            self._delete_status_seconds = self._status_seconds()
            self._move_status_seconds = self._status_seconds()
        if hasattr(self, "next_panel"):
            if self._fixed_compare_paths is None:
                self.set_compare_mode(bool(self.cfg.get("compare_mode", False)), save=False)
            else:
                # 临时固定对比会话进行中：保存设置（改配色 / 移动目录 / 甚至对比默认条数）
                # 都不许把这个会话打断，也不许把它的临时行数写回配置（T155）。
                self._sync_compare_tooltip()
        if hasattr(self, "btn_del_image"):
            self._sync_image_controls()
        # 两处「只看收藏」开关 + 收藏清单（T86）：
        # 这一步**只换视图、不重扫盘**（`_all_tracks` 里已经有全集了）。
        if hasattr(self, "btn_img_fav"):
            self._apply_favorites_views()
        # 「收藏目录」只是物化收藏的导出目的地，**不写进音乐 / 图片目录清单**：
        # 想在播放列表 / 图片墙里看到它，用户自己在设置里「添加目录…」（T151）。
        # 以前这里每次保存设置都自动补一次，用户删掉收藏目录一保存又回来。
        # 语言放最后：上面那些控件都建好了，retranslate 才能一次把整套界面换过来
        self.set_language(self.cfg.get("language", i18n.ZH), save=False)

    # ------------------------------------------------------------ 语言
    def set_language(self, code: str, *, save: bool = True) -> None:
        """切换界面语言（右上角那颗「中 / EN」按钮、启动时读配置）。

        切完立刻把**已经显示出来的**界面和提示语换掉；之后新生成的提示语
        因为都走 `tr()` / `trf()`，自然也是新语言。
        """
        i18n.set_language(code)
        if save:
            self.cfg.set("language", i18n.language())
            self._save_config_soon()
        self.retranslate()

    def toggle_language(self) -> str:
        """点右上角那颗按钮：中文 → 英文 → 中文……返回切完之后的语言码。"""
        return self.set_language(i18n.EN if i18n.language() == i18n.ZH else i18n.ZH)

    def retranslate(self) -> None:
        """按当前语言重写界面上的文字（静态 + 动态两类）。

        顺序讲究：先让 `localize()` 把所有**静态**文字换成新语言，再让各自的
        刷新函数重算**动态**文字（曲名、状态栏、按钮状态、计数…）——
        否则动态控件会被静态扫描写成一句过时的话。
        """
        i18n.localize(self)
        # 菜单标题不走上面那层缓存，按中文原文表单独重设一次（T47）
        self._retranslate_menu()
        self._update_lang_button()
        self._update_theme_button()
        self.playlist_panel.set_empty_hint(self._empty_hint_text())   # 空库引导也要换语言
        self.playlist_panel.retranslate()
        self.lyrics_panel.retranslate()      # 「重新生成 / 编辑歌词 / 繁简体转换」等按钮（T120 / T135）
        self._refresh_lyrics_panel_texts()   # 「来源：…」与空歌词说明是主窗口拼好推进去的（T172）
        self._sync_compare_tooltip()
        self._update_mode_button()
        self._update_viz_button()      # 「A 波形 / B 频谱」也得跟着换语言
        self._update_play_button()
        self._sync_image_controls()
        self._sync_slide_caption(force=True)   # 说明行里的「随机 N 张」也要跟着换语言
        self._fit_slide_footer()
        self._apply_window_title()
        # 曲名 / 完整路径是动态的（localize 只记得住“未在播放”这类初始文案），要重设回来
        track = self.playlist.current
        if track is not None:
            self._set_title(track.title)
            self._set_sub(track.path)
        else:
            self._set_title(tr("未在播放"))
            self._apply_sub()
        # 「长音频 · 62 分钟 · 约占 660 MB」是 trf 拼出来的，换语言要重拼
        self._sync_long_hint()

        # 提示条里的句子是“当时那句话”，换语言后没法优雅地逐字翻：直接收起，
        # 免得两种语言混在一行里让人以为出错了。
        self.notice.hide_now()
        self.image_notice.hide_now()
        # 状态栏里还挂着的回执要按新语言重拼（T173）；"自动生成"的空串仍然什么都别写 ——
        # 换语言 / 保存设置走到这里时原来还会 `set_status("")` 再走一遍显隐判断，那条路本身
        # 就是"动一下状态栏"，用户的原话是"理论上不用写任何 message 到左下角，就算是写空
        # 字符串也意义不大"（T51）。
        self._retranslate_status()
        self.slideshow.update()      # 画面里的「随机 N 张」是画出来的，不 update 不会变
        if hasattr(self, "lyrics_panel"):
            self.lyrics_panel.update()   # 「暂无歌词 / 纯音乐」是 paintEvent 里 tr() 画出来的

    def _update_theme_button(self) -> None:
        """主题按钮的文字写明**现在是哪套**（暗 / 亮），提示语写明点了会变成哪样。

        用户要求跟「A 波形 / B 频谱」那颗一个规矩（T70）：一个按钮身兼两态时，
        文字固定写「亮」会让人以为"点一下才变亮"，反而读不出当前是什么。
        现在：暗色主题写「暗」、亮色写「亮」，勾选状态（勾上 = 现在亮色）与文字一致；
        光看文字读不出"点了会变成什么"，所以 tooltip 补前半句 —— 两句话分工，
        别把 tooltip 写成复述当前状态。
        """
        light = theme.mode() == theme.MODE_LIGHT
        self.btn_theme.blockSignals(True)     # 回填状态别触发第二次切换
        self.btn_theme.setChecked(light)
        self.btn_theme.blockSignals(False)
        self.btn_theme.setText(tr("亮") if light else tr("暗"))
        self.btn_theme.setToolTip(
            tr("界面主题：亮色（白底黑字）。点击切换到暗色")
            if light
            else tr("界面主题：暗色。点击切换到亮色（白底黑字）")
        )

    def toggle_theme(self, checked: bool = False) -> None:
        """标题栏「亮」按钮：暗 / 亮之间一键切换，立刻生效并写进配置。

        走的是 `_apply_theme()` 那条路（整窗重套 QSS + 刷掉烤进像素的缓存），
        所以和设置窗口里改「界面主题」效果完全一样，两条路不会各画一半。
        """
        want = theme.MODE_LIGHT if checked else theme.MODE_DARK
        if theme.mode() == want:
            self._update_theme_button()
            return
        self.cfg.set("ui_theme", want)
        self._apply_theme()
        self._save_config_soon()
        # 不写状态栏（T48）：整窗配色当场就换过来了，那行字纯属多余；
        # 按钮本身是勾选的（勾上 = 现在亮色），状态一眼可见。

    def _update_lang_button(self) -> None:
        """那颗语言按钮：**文字写现在哪套、提示写点了会变成哪套**（T93）。

        和 `_update_theme_button()` 一个规矩（那颗写「暗 / 亮」）：
        光看一个「中」字读不出点一下会怎样，所以提示语必须说"点击切到英文"；
        反过来在英文界面里提示就写"点击切到中文"。两颗按钮并排那种老写法
        还留着一条"点了不响应"的死路 —— 已经亮着的那个再点没有任何效果。
        """
        en = i18n.language() == i18n.EN
        self.btn_lang.setText("EN" if en else "中")
        self.btn_lang.setToolTip(
            tr("界面语言：English（点击切到中文）") if en else tr("界面语言：中文（点击切到英文）")
        )

    def _apply_window_title(self) -> None:
        track = self.playlist.current
        title = f"{track.title} · Symmix" if track is not None else ""
        self.setWindowTitle(title or tr("Symmix · 本地音乐 + 图片墙"))

    def _display_compare_rows(self) -> int:
        """当前这一屏该露几行：临时固定对比组优先，否则用保存的默认条数。"""
        if self._fixed_compare_paths:
            return max(1, min(NextUpPanel.TOTAL_ROWS, len(self._fixed_compare_paths)))
        return self._compare_rows

    def _sync_compare_tooltip(self) -> None:
        """「对比」勾选框的提示：条数是可配的（2~5），文案跟着走。"""
        text = (
            trf("开关打开后：{rows} 条波形同屏（第 1 条正在播放，其余是接下来要播的）。",
                rows=self._display_compare_rows())
            + "\n"
            + tr("点第 1 条波形＝跳到那个位置；点其余几条＝直接播那一首。关闭则只留当前曲目的整曲波形。")
            + "\n"
            + tr("曲目不够时按实际首数显示，不会把同一首重复排进来。")
        )
        self.chk_compare.setToolTip(text)

    def _compare_short_text(self) -> str:
        """曲目比「对比条数」少时要解释的那句话；不需要解释时返回空串。

        用户报过的现象：设置里写的是 6 条，左列却只有 5 条，看着像"没生效"或者
        "还有一条没加载出来"。真正的原因通常是**当前这个视图里的曲目本身就不够**
        （「我的收藏」里只有 5 首），而面板按不变量 29 绝不把同一首排两遍。
        """
        if not (hasattr(self, "chk_compare") and self.chk_compare.isChecked()):
            return ""
        if self._fixed_compare_paths is not None:
            # 右键固定对比：屏幕上就是用户选的那一组成员，不存在"比设置少几条"
            return ""
        if self.playlist.current_index is None:
            return ""                               # 还没开始播：只有 1 行是"没内容"，不必解释
        want = self._compare_rows
        rows = self.next_panel.visible_rows
        if rows <= 0 or rows >= want:
            return ""
        total = len(self.playlist.tracks)
        active = self._active_playlist()
        if active is not None:
            return trf("歌单「{name}」里只有 {total} 首歌：同屏 {rows} 条波形（设置里是 {want} 条）",
                       name=active["name"], total=total, rows=rows, want=want)
        if self.cfg.get("favorites_only_music"):
            return trf("「我的收藏」里只有 {total} 首歌：同屏 {rows} 条波形（设置里是 {want} 条）",
                       total=total, rows=rows, want=want)
        return trf("目录里只有 {total} 首歌：同屏 {rows} 条波形（设置里是 {want} 条）",
                   total=total, rows=rows, want=want)

    def _compare_short_receipt(self) -> str:
        """曲目不够「对比条数」时，用一行回执说清为什么只露了这么几行。

        用户反馈：目录里只有 4 首歌、设置里是 6 条，打开「对比」后左列只有 4 行，
        看上去像"没生效"或者"还有 6 首没加载出来"。这里**不弹模态框**（弹窗会把播放流程
        钉在那儿，也过不了无头测试），只写一条到点自动收起的回执。
        「视图切换不写状态栏」（不变量 6 / T48）管的是"屏幕上当场就变了"的切换；这一条解释的
        恰恰是"屏幕上跟设置对不上"，属于同一条规矩的例外。

        返回写出去的那句话（没写就是空串），`_library_ready()` 拿它拼进扫描摘要。
        """
        text = self._compare_short_text()
        if text:
            self.set_status(text)
        return text

    def set_compare_mode(self, on: bool, *, save: bool = True) -> None:
        """切换「对比」模式：关 = 只留正在播放的整曲波形；开 = 2~5 条同规格波形。

        打开时是"主动要求拥挤"：上面那条整曲波形（WaveformBar）先收起来 ——
        正在播放的那首改由「对比」面板的第 1 条承担，同屏波形因此完全一样高、一样宽、
        左右对齐；动态波形放大到约 2.5 倍（VIZ_COMPARE_H），播放列表只露 2 行，
        剩下的高度全给那几条波形。关掉时全部还原，界面和从前一样宽松。
        临时固定对比会话的「自动打开 / 临时行数」由这里的 save=False 路径支撑：
        只有 save=True（用户亲手点开关）才写配置（T155）。
        """
        on = bool(on)
        if not on and self._fixed_compare_paths is not None:
            # 用户关掉「对比」/ 外部要求关掉：临时固定会话到此结束，
            # 不再按"上次本来开着"把它恢复回来。
            self._drop_fixed_compare_state()
        if hasattr(self, "chk_compare") and self.chk_compare.isChecked() != on:
            self.chk_compare.blockSignals(True)      # 回填状态别触发第二次切换
            self.chk_compare.setChecked(on)
            self.chk_compare.blockSignals(False)

        # 「正在播放」那条波形换个地方画：对比模式下由 next_panel 的第 1 条承担，
        # 大波形收起来 —— 否则同一首歌会出现两条，而且高度和另外几条对不上
        self.waveform.setVisible(not on)
        self.next_panel.set_row_count(self._display_compare_rows() if on else self.IDLE_ROWS)
        self._sync_compare_tooltip()

        if on:
            self.viz.setMinimumHeight(self.VIZ_COMPARE_H)
            self.viz.setMaximumHeight(self.VIZ_COMPARE_H)
        else:
            self.viz.setMinimumHeight(self.VIZ_HEIGHT)
            # 常规模式封顶（T149 / T149 续）：列表露着时封到"120px + 一行曲目"，
            # 不封顶时 stretch=3 会把所有剩余高度都吸走；列表收起后反过来放开。
            self.viz.setMaximumHeight(self.VIZ_NORMAL_MAX_H)

        bar_h = int(WAVE_BAR_HEIGHT)
        self.waveform.setMinimumHeight(bar_h)
        # 常规模式下允许它再长一点（最多 +34），窗口很高时条纹路更清楚
        self.waveform.setMaximumHeight(bar_h + 34)

        layout = getattr(self, "_left_layout", None)
        if layout is not None:
            # 行距也一起收紧：多条波形的账要靠每一处抠出来
            layout.setSpacing(self.LEFT_SPACING_COMPACT if on else self.LEFT_SPACING)
            idx = layout.indexOf(self.viz)
            if idx >= 0:
                layout.setStretch(idx, 0 if on else 3)

        self.playlist_panel.set_compare_compact(on, self.PLAYLIST_COMPARE_ROWS)
        # 上面几行的 min/max 是**重新钉过一遍**的（动态波形刚被改回 VIZ_COMPARE_H /
        # 列表刚被放回"跟着布局走"），之前算好的那份高度账（`_fit_last`）到此作废。
        # 不作废的话 `_fit_compare_frame()` 会认为"算出来跟上次一样"直接返回，
        # 那条临时的 104px 钉法就留在界面上 —— 表现是**保存一次设置后整列忽然往下缩一截、
        # 左下角凭空多出一条空白、说明行被顶上去一行**（对比模式 + 改移动目录必现，T51）。
        self._fit_last = None
        if on:
            self._fit_compare_frame()
        else:
            # 还原成"跟着布局走"：默认模式下列表本来就有充足空间
            self.playlist_panel.setMinimumHeight(self.PLAYLIST_MIN_H)
            self.playlist_panel.setMaximumHeight(self.WIDGET_MAX_H)
            # 对比模式里歌词高度是算出来的（可能因为富余不够被收起）：退出对比
            # 一律回到常规模式那份固定高度，否则窗口拉大之后它也不会自己长回来。
            self._lyrics_fit_h = 0
            self._apply_lyrics_geometry()
            self._sync_normal_viz_cap()

        if save:
            self.cfg.set("compare_mode", on)
            self._save_config_soon()
            if on:
                # 用户自己点开的：如果曲目不够，写一句解释（启动恢复时不写，save=False）
                self._compare_short_receipt()
        # 行数 / 高度变了要让整列的布局缓存失效，否则 Qt 会按旧的高度重排、把最后一条盖掉
        if layout is not None:
            layout.invalidate()
            self.next_panel.updateGeometry()

    # ------------------------------------------------------------ 临时固定对比（T155）
    def _clean_compare_indices(self, indices) -> list[int]:
        """把右键选中的索引清洗成「合法、去重、按列表顺序」的一份。"""
        out: list[int] = []
        seen: set[int] = set()
        total = len(self.playlist.tracks)
        for raw in indices or []:
            try:
                index = int(raw)
            except (TypeError, ValueError):
                continue
            if 0 <= index < total and index not in seen:
                seen.add(index)
                out.append(index)
        out.sort()
        return out

    def _playing_compare_index(self) -> int | None:
        """当前「正在播放 / 停在中间」那一首的列表索引（没有就 None）。"""
        cur = self.playlist.current_index
        if cur is None or not (0 <= cur < len(self.playlist.tracks)):
            return None
        return cur

    def _drop_fixed_compare_state(self) -> None:
        """只清临时固定组的状态（不恢复模式、不刷新；调用方决定后面怎么走）。"""
        if self._fixed_compare_paths is None:
            return
        self._fixed_compare_paths = None
        self._fixed_compare_prev_on = False
        if hasattr(self, "next_panel"):
            self.next_panel.clear_fixed_paths()

    def _start_fixed_compare(self, paths) -> bool:
        """开始一次固定对比会话（右键菜单用）：**不写任何配置**。

        记住「进来之前对比开着没有」：本来关着 → 只为这次会话临时打开，
        退出时整块关掉；本来开着 → 退出时回到普通自动对比（保留保存的默认条数）。
        """
        clean = [str(p) for p in (paths or []) if p]
        # 同一首只留一次（顺序必须由调用方排好：第 1 条是当前播放）
        dedup: list[str] = []
        seen: set[str] = set()
        for path in clean:
            key = fav_store.path_key(path)
            if key in seen:
                continue
            seen.add(key)
            dedup.append(path)
        if not (2 <= len(dedup) <= NextUpPanel.TOTAL_ROWS):
            return False
        if self._fixed_compare_paths is None:
            self._fixed_compare_prev_on = bool(
                getattr(self, "chk_compare", None) and self.chk_compare.isChecked()
            )
        self._fixed_compare_paths = list(dedup)
        if hasattr(self, "next_panel"):
            self.next_panel.set_fixed_paths(dedup)
        if not getattr(self, "chk_compare", None) or not self.chk_compare.isChecked():
            # save=False：临时打开，配置里的 compare_mode 保持原样（不变量 44）
            self.set_compare_mode(True, save=False)
        else:
            self.next_panel.set_row_count(self._display_compare_rows())
            self._fit_last = None
            self._refresh_preview()
            self._schedule_fit()
        return True

    def _validate_fixed_compare(self) -> bool:
        """固定对比组还成立吗？成立就顺手把当前播放排到第 1 条。

        四条退出条件（不变量 44）：播放已经离开这一组 / 列表里只剩不到 2 首 /
        当前曲目没了 / 重扫后成员消失。少掉个别成员但还剩 2 首以上时只收缩本组。
        """
        paths = self._fixed_compare_paths
        if paths is None:
            return True
        cur = self._playing_compare_index()
        if cur is None:
            return False
        cur_path = self.playlist.tracks[cur].path
        cur_key = fav_store.path_key(cur_path)
        existing: list[str] = []
        seen: set[str] = set()
        for path in paths:
            key = fav_store.path_key(path)
            if key in seen or self.playlist.index_of(path) is None:
                continue
            seen.add(key)
            existing.append(path)
        if len(existing) < 2 or cur_key not in {fav_store.path_key(p) for p in existing}:
            return False
        ordered = [cur_path] + [p for p in existing if fav_store.path_key(p) != cur_key]
        if ordered != paths:
            self._fixed_compare_paths = ordered
            self.next_panel.set_fixed_paths(ordered)
        return True

    def _leave_fixed_compare(self) -> None:
        """固定对比会话结束：恢复到进来之前的样子（不写配置）。"""
        if self._fixed_compare_paths is None:
            return
        was_on = self._fixed_compare_prev_on
        self._drop_fixed_compare_state()
        if was_on and getattr(self, "chk_compare", None) and self.chk_compare.isChecked():
            # 本来就开着对比：回到「接下来要播」的普通自动对比，行数用保存的默认值。
            self.next_panel.set_row_count(self._display_compare_rows())
            self._fit_last = None
            self._sync_compare_tooltip()
            self._refresh_preview()
            self._schedule_fit()
            return
        # 本来关着（或开关已经被用户关掉）：整块收起，配置保持原样（save=False）。
        self.set_compare_mode(False, save=False)

    def _compare_selection_state(self, indices) -> tuple[bool, bool]:
        """右键菜单两颗对比项**是否需要出现**：返回 (跟当前播放比对, 对比这 N 个)。

        只把能真正执行、而且不和另一项重复的动作放进菜单（不合法就整条不出现，不靠置灰）：
        * 「跟当前播放音乐比对」：当前在播且**不在**选中组里，选中 1~4 首（当前 + 选中 = 2~5 首）；
        * 「对比这 N 个音乐」：选中 2~5 首互相比。
        当前已在选中组里时「对比这 N 个」本来就会把当前播放排第 1，不再重复显示前者。
        """
        sel = self._clean_compare_indices(indices)
        n = len(sel)
        cur = self._playing_compare_index()
        cur_selected = cur is not None and cur in sel
        can_with = (
            cur is not None
            and not cur_selected
            and 1 <= n <= NextUpPanel.TOTAL_ROWS - 1
        )
        can_among = 2 <= n <= NextUpPanel.TOTAL_ROWS
        return can_with, can_among

    def compare_with_current(self, indices) -> bool:
        """右键「跟当前播放音乐比对」：当前播放 + 选中的几首，固定一屏。

        当前已经在选中组里：这一组就是选中项（必须 2~5 首，当前排第 1）；
        当前不在选中组里：当前 + 选中项（选中 1~4 首，总共 2~5）。
        只读播放状态、不自动切歌、不写配置。
        """
        sel = self._clean_compare_indices(indices)
        cur = self._playing_compare_index()
        if cur is None or not sel:
            return False
        if cur in sel:
            if not (2 <= len(sel) <= NextUpPanel.TOTAL_ROWS):
                return False
            ordered = [cur] + [i for i in sel if i != cur]
        else:
            if len(sel) > NextUpPanel.TOTAL_ROWS - 1:
                return False
            ordered = [cur] + sel
        paths = [self.playlist.tracks[i].path for i in ordered]
        return self._start_fixed_compare(paths)

    def compare_selected(self, indices) -> bool:
        """右键「对比这 N 个音乐」：选中 2~5 首互相比；需要时自动播放第 1 首。

        当前播放已经在选中组里 → 保持播放，当前排第 1（不重新起播）；
        否则（包括还没开始播 / 在放别的歌）→ 自动播放选中项里的第 1 首
        （固定选列表里靠前的那一首，不随机），再按这一组固定对比。
        整个会话是临时的：不写 compare_rows，也不把临时打开写进 compare_mode。
        """
        sel = self._clean_compare_indices(indices)
        if not (2 <= len(sel) <= NextUpPanel.TOTAL_ROWS):
            return False
        cur = self._playing_compare_index()
        if cur is not None and cur in sel:
            ordered = [cur] + [i for i in sel if i != cur]
        else:
            first = sel[0]
            ordered = [first] + [i for i in sel if i != first]
            # 自动播放选中组里的第一首（用户动作，manual=True 重开一轮随机顺序）
            self.play_index(first, autoplay=True, manual=True)
        paths = [self.playlist.tracks[i].path for i in ordered]
        return self._start_fixed_compare(paths)

    def _fit_compare_frame(self) -> None:
        """对比模式下自己把高度算清楚，别指望 `QVBoxLayout` 的平均分配。

        Qt 在"各项 sizeHint 之和 > 可用高度"时**不会报错**，只会让子项互相压盖
        （实测 980×600 下最后一条预览正好压在播放列表标题上，见 TROUBLESHOOTING T23）。
        所以这里按优先级硬分：对比波形先拿够（等高最重要）→ 播放列表留 2 行 →
        剩下的全给动态波形。三项各自 min=max 钉死，谁也偷不走谁的高度。
        """
        if not getattr(self, "chk_compare", None) or not self.chk_compare.isChecked():
            return
        if self._photo_fullscreen:
            return              # 全屏看图片时左列整个收起来了，没有高度账可算
        left = getattr(self, "_left_widget", None)
        if left is None or left.height() <= 40:
            return                  # 还没布局出来，等下一次 resize 再算

        gap = self._left_layout.spacing()
        # 用"目标高度"而不是当前高度：刚切过来时控件还没重排，读到的高度是旧值。
        # transport 的 sizeHint 在换 QSS（强调色）后可能偏小，所以两者取大值 ——
        # 少算 10 来个像素，最后一条波形就会压在播放列表上（T23）。
        head_h = max(self.header_widget.sizeHint().height(), self.header_widget.height())
        transport_h = max(self._transport.sizeHint().height(), self._transport.height())
        body = left.height() - head_h - transport_h - gap * 4
        # 顶部红字提示条露出来时要占地方：不扣掉它，对比波形会压到播放列表标题上
        if self.notice.isVisible():
            body -= self.notice.sizeHint().height() + gap
        body = max(body, 0)

        rows = self.next_panel.visible_rows or self._display_compare_rows()   # 按真的露出来的行数分高度
        row_gap_total = NextUpPanel.ROW_SPACING * max(0, rows - 1)
        rows_min = int(round(NextUpPanel.MIN_ROW_H * rows)) + row_gap_total
        pl_pref = self.playlist_panel.compact_height(self.PLAYLIST_COMPARE_ROWS)

        # 歌词面板是**优先级最低**的一笔（T113）：波形行拿够最小行高、播放列表留出 2 行、
        # 动态波形还有 VIZ_COMPARE_MIN 之后，剩下的富余才给它；连 LYRICS_MIN_H 都凑不齐
        # 就整个收起 —— 绝不从波形行里抢高度（那会让同屏波形不再等高，T29）。
        lyrics_h = 0
        if self._lyrics_wanted:
            spare = body - rows_min - pl_pref - self.VIZ_COMPARE_MIN
            if spare >= self.LYRICS_MIN_H:
                lyrics_h = int(min(self.LYRICS_COMPARE_H, spare))
                body = max(0, body - lyrics_h - gap)
        self._lyrics_fit_h = lyrics_h

        # 1) 动态波形：先按波形行吃满最小行高之后还剩多少来定
        viz_h = body - pl_pref - rows_min
        viz_h = max(self.VIZ_COMPARE_MIN, min(self.VIZ_COMPARE_H, viz_h))
        # 2) 播放列表优先要够 2 行；不够就先从动态波形里扣（扣到 VIZ_COMPARE_MIN 为止）
        pl_now = body - viz_h - rows_min
        if pl_now < pl_pref:
            viz_h = max(self.VIZ_COMPARE_MIN, viz_h - (pl_pref - pl_now))
        # 3) 剩下的按行高分：行高封顶后多出来的先给动态波形，再多的让列表多露几行
        rest = body - viz_h - pl_pref
        row_h = (rest - row_gap_total) / float(rows)
        # 自适应行高（T155）：2 行最大 96 / 3 行 76 / 4~5 行 52；同屏所有行仍然等高等幅。
        max_row_h = NextUpPanel.row_max_height(rows)
        row_h = max(NextUpPanel.MIN_ROW_H, min(max_row_h, row_h))
        used = int(round(row_h * rows)) + row_gap_total
        spare = body - viz_h - pl_pref - used
        if spare > 0:
            grow = min(spare, self.VIZ_COMPARE_MAX - viz_h)
            if grow > 0:
                viz_h += int(grow)
        pl_h = max(self.PLAYLIST_MIN_H, body - viz_h - used)
        # 极矮窗口（最小尺寸 980×600）配上偏大的系统字体时，连"最小配置"都塞不下：
        # 先把播放列表压到硬下限（标题 + 搜索框 + 说明行还在，曲目靠滚动），
        # 再不行才压动态波形。宁可两处都小一点，也不能让波形压到列表上（T23）。
        over = viz_h + used + pl_h - body
        if over > 0:
            pl_h = max(self.PLAYLIST_HARD_MIN, pl_h - over)
            over = viz_h + used + pl_h - body
        if over > 0:
            viz_h = max(self.VIZ_COMPARE_FLOOR, viz_h - over)

        # 算出来和上一次一样就别再动控件：`set_row_height` / `setFixedHeight` 都会让
        # 布局再跑一遍，反复重算在 `processEvents()` 密集的测试里会滚成死循环。
        sig = (rows, body, int(viz_h), int(pl_h), round(float(row_h), 2), lyrics_h)
        if self._fit_last == sig:
            return
        self._fit_last = sig

        self.next_panel.set_row_height(row_h)
        self.viz.setMinimumHeight(int(viz_h))
        self.viz.setMaximumHeight(int(viz_h))
        self.playlist_panel.setFixedHeight(int(pl_h))
        self._apply_lyrics_geometry()

    def _schedule_fit(self) -> None:
        """把高度账推迟到"布局落定之后"再算一次（见 resizeEvent 里的说明）。

        用一次性标志位挡住重复排队：测试里 `processEvents()` 一跑就是几十毫秒，
        没有这层保护，resize → 排队 → 再 resize 会滚成一条停不下来的循环。
        """
        if self._fit_pending:
            return
        self._fit_pending = True
        QTimer.singleShot(0, self._fit_later)

    def _fit_later(self) -> None:
        self._fit_pending = False
        self._fit_compare_frame()

    def _move_dir(self) -> str:
        """当前可用的「移动文件」目标目录（开关关掉 / 目录不可用时返回空串）。"""
        if not self.cfg.get("move_enabled"):
            return ""
        path = str(self.cfg.get("move_dir", "") or "")
        if dirs.check_move_target(path):
            return ""
        return dirs.clean(path)

    def _sync_move_button(self) -> None:
        """按配置决定播放列表里显不显示移动按钮（目录不可用就当作没打开）。"""
        target = self._move_dir()
        self.playlist_panel.set_move_enabled(bool(target), target)

    # ------------------------------------------------------------ 收藏（T86）
    def _playlist_tracks_in_library(self, item: dict) -> list[Track]:
        """歌单里**当前曲库能对上**的那些曲目（按用户排好的歌单顺序）。

        判据只能是已经扫进 `_all_tracks` 的曲目（只含启用中的音乐目录）：
        用户把目录移出清单 / 取消勾选之后，硬盘上的文件可能还在，但它已经不属于
        当前曲库；如果只按 `os.path.isfile()` 把原始路径塞回列表，就会出现
        「音乐目录全清空了，歌单还能播、列表里还挂着一批歌」的不一致。
        歌单记录本身仍留在 `data/playlists.json`（目录加回来、重扫到文件后自然
        重新出现，同收藏的「白名单 ∩ 当前目录」口径），这里只决定当前视图放什么。
        """
        tracks = self._all_tracks if self._all_tracks_ready else list(self.playlist.tracks)
        by_key = {fav_store.path_key(t.path): t for t in tracks}
        out: list[Track] = []
        for raw in item.get("tracks") or []:
            key = fav_store.path_key(raw)
            if not key:
                continue
            found = by_key.get(key)
            if found is not None:
                out.append(found)
        return out

    def _music_tracks(self) -> list[Track]:
        """当前该放进播放列表的那一套曲目（歌单 → 收藏 → 全部，三种视图互斥）。

        全集永远留在 `_all_tracks` 里：切视图只是换一套曲目喂给 `Playlist`，
        **绝不重扫磁盘** —— 否则点一下 ♥ 视图要等十几秒。
        歌单里的曲目按用户排好的顺序（不是曲库顺序）；暂时不在当前音乐目录里的
        条目在歌单记录里留着（拔盘 / 移出目录不改记录），但播放列表只放
        `_all_tracks` 里还能对上的那些 —— 不在当前目录里的文件不许靠
        `os.path.isfile()` 绕过曲库范围继续出现 / 播放（T156）。
        """
        tracks = self._all_tracks if self._all_tracks_ready else list(self.playlist.tracks)
        item = self._active_playlist()
        if item is not None:
            # 自建歌单是用户亲手排的顺序：主列表排序不作用于它。
            return self._playlist_tracks_in_library(item)
        if self._favorites_only:
            tracks = [t for t in tracks if self.favorites.is_track(t.path)]
        return sort_tracks(tracks, self._sort_mode(), descending=self._sort_desc())

    def _sort_mode(self) -> str:
        return normalize_sort(self.cfg.get("playlist_sort", "default"))

    def _sort_desc(self) -> bool:
        return bool(self.cfg.get("playlist_sort_desc", False))

    def set_playlist_sort(self, mode: str, descending: bool = False) -> None:
        """切换主列表排序方式和正 / 倒序（只改变显示顺序，不改文件 / 自建歌单记录）。"""
        mode = normalize_sort(mode)
        descending = bool(descending)
        if mode == self._sort_mode() and descending == self._sort_desc():
            self.playlist_panel.set_sort_mode(mode, descending)
            return
        self.cfg.set("playlist_sort", mode)
        self.cfg.set("playlist_sort_desc", descending)
        self._save_config_soon()
        self.playlist_panel.set_sort_mode(mode, descending)
        self._rebuild_music_view()

    def _rebuild_music_view(self) -> None:
        """按当前「只看收藏」开关重给播放列表一套曲目（不重扫盘、不换歌）。

        `keep_current=True`：正在播的那首还在新集合里就保住它，切视图不会打断播放。

        它**不在**新集合里时，声音必须跟着断（T94）。原来是"列表里不再有它、音频照旧
        放着、标题也不清"，可 `playlist.current` 已经是空的，`retranslate()` 那条路
        会把标题写成「未在播放」—— 用户看到的是"列表 0 首、标题说没在播、歌还在响"
        三种说法互相打架（他自己把这三样摆在一起问"这合理吗"）。
        现在补一句 `_drop_orphan_playback()`：列表里还有别的歌就接着放下一首，
        一首都不剩就停干净、标题与波形一起清掉。
        """
        playing_path = str(self.engine.path or "")
        was_playing = bool(playing_path) and self.engine.is_playing
        self.playlist.set_tracks(self._music_tracks(), keep_current=True)
        self.playlist_panel.set_empty_hint(self._empty_hint_text())
        self.playlist_panel.set_favorite_paths(self.favorites.track_paths())
        self._refresh_lyric_status()
        self.playlist_panel.refresh()
        self._refresh_preview()
        self._schedule_fit()
        # 只有"**还在曲库全集里、只是被收藏筛选挡掉了**"这一种才算孤儿：
        # 删除 / 移出监控目录那条路已经自己算好"下一首放哪"并由 `_drop_track()` 接着放，
        # 这时 `_all_tracks` 里也没有它了，别在这里抢着换一次歌（会多载入一遍）。
        if (
            playing_path
            and self.playlist.index_of(playing_path) is None
            and self._in_all_tracks(playing_path)
        ):
            self._drop_orphan_playback(playing_path, was_playing)

    def _in_all_tracks(self, path: str) -> bool:
        """这首歌还在"曲库全集"里吗（不看播放列表、也不看收藏筛选）。"""
        key = fav_store.path_key(path)
        return any(fav_store.path_key(t.path) == key for t in self._all_tracks)

    def _view_label(self) -> str:
        """当前音乐视图叫什么（拼回执 / 空列表提示用）。"""
        item = self._active_playlist()
        if item is not None:
            return trf("歌单「{name}」", name=item["name"])
        if self._favorites_only:
            return tr("「我的收藏」")
        return tr("「全部」")

    def _drop_orphan_playback(self, path: str, was_playing: bool) -> None:
        """正在放的那首已经不在当前视图里了：声音不许再留着（T94）。

        两条出路：列表里还有别的歌 → 接着放（本来停着就只换一首摆好，不凭空出声）；
        一首都不剩 → 停干净。回执走左下角状态行、按 `status_seconds` 自己收 ——
        用户点的是 ♥ / 切了歌单 / 删了歌，不是"停止播放"，不解释一句就是"声音自己没了"。
        """
        name = os.path.basename(path) or path
        label = self._view_label()
        in_playlist = self._active_playlist() is not None
        if not self.playlist.tracks:
            # 这首歌是被"取消收藏" / "切歌单"请出列表的，不是盘拔了：**不许**记进
            # "插回盘接着放"那条记录（`_clear_now_playing()` 默认会记，T67）——
            # 否则以后某次重扫会把它当成"刚才在听的歌"顶回来，而它已经不在这个视图里了。
            if in_playlist:
                hint = trf("这首歌已经不在{label}里了：点「播放全部」回到完整列表，"
                           "或者播放别的歌曲", label=label)
            else:
                hint = tr("这首歌已经不在「我的收藏」里了：点「播放全部」回到完整列表，"
                          "或者播放别的收藏")
            self._clear_now_playing(hint, stash=False)
            if in_playlist:
                self.set_status(
                    trf("已切换{label}：{name} 不在列表里了，播放已停止",
                        label=label, name=name),
                    seconds=self._status_seconds(),
                )
            else:
                self.set_status(
                    trf("已取消收藏正在播放的这首歌：{name} 不在列表里了，播放已停止", name=name),
                    seconds=self._status_seconds(),
                )
            return
        target = 0
        self.play_index(target, autoplay=was_playing, manual=False)
        if in_playlist:
            if was_playing:
                self.set_status(
                    trf("已切换{label}：接着播放 {title}",
                        label=label, title=self.playlist.tracks[target].title),
                    seconds=self._status_seconds(),
                )
            else:
                self.set_status(
                    trf("已切换{label}：{name} 已不在列表里，换成了 {title}",
                        label=label, name=name, title=self.playlist.tracks[target].title),
                    seconds=self._status_seconds(),
                )
            return
        if was_playing:
            self.set_status(
                trf("已取消收藏正在播放的这首歌：接着播放 {title}",
                    title=self.playlist.tracks[target].title),
                seconds=self._status_seconds(),
            )
        else:
            self.set_status(
                trf("已取消收藏：{name} 已不在列表里，换成了 {title}",
                    name=name, title=self.playlist.tracks[target].title),
                seconds=self._status_seconds(),
            )

    def _save_favorites(self) -> bool:
        """把收藏清单落盘。写不进去要当场说一句（和配置保存一个规矩，T32）。

        `Favorites.save()` 自己不抛异常（只回 False + `last_error`），
        这里负责把它变成用户看得见的一句话，否则用户只会看到"收藏怎么又没了"。
        """
        if self.favorites.save():
            return True
        message = trf("收藏没有保存成功（{error}）：这次点击只在本次运行里有效",
                      error=self.favorites.last_error or tr("磁盘写入失败"))
        self.show_notice(message)
        self.set_status(message, seconds=0)
        return False

    def toggle_track_favorite(self, index: int) -> bool:
        """点播放列表行尾那颗 ♥：收藏 / 取消收藏，返回点击之后的状态（True = 已收藏）。

        用户点名的交互：点一下变实心红心（收藏），再点一下变空心（取消）。
        **不加快捷键** —— 他原话是"喜欢就点一下，不喜欢还得记快捷键吗"。
        """
        if not (0 <= index < len(self.playlist.tracks)):
            return False
        path = self.playlist.tracks[index].path
        now = self.favorites.toggle_track(path)
        self._save_favorites()
        if self._favorites_only:
            # 「我的收藏」视图里取消收藏 → 这首歌当场从列表消失，不能挂着
            self._rebuild_music_view()
        else:
            self.playlist_panel.set_favorite_paths(self.favorites.track_paths())
            self.playlist_panel.set_row_favorite(index, now)
        return now

    def add_tracks_to_favorites(self, paths) -> tuple[int, int]:
        """批量收藏一批曲目（右键菜单用），返回 `(新增数, 已在收藏里而跳过的数)`。

        次序规矩（用户点名）：**已经在收藏里的保持不变**，不在收藏里的按传入顺序
        全部追加到末尾 —— 绝不重新排序、也绝不把旧收藏挤到后面。
        """
        values = [str(p) for p in (paths or []) if str(p or "").strip()]
        if not values:
            return 0, 0
        keys = {fav_store.path_key(p) for p in self.favorites.track_paths()}
        added: list[str] = []
        skipped = 0
        for path in values:
            key = fav_store.path_key(path)
            if not key or key in keys:
                skipped += 1
                continue
            if self.favorites.toggle_track(path):
                added.append(path)
                keys.add(key)
            else:
                skipped += 1
        if not added:
            self.set_status(
                tr("这些歌曲都已经在收藏里了"), seconds=self._status_seconds()
            )
            return 0, skipped
        saved = self._save_favorites()
        if not saved:
            # 写盘失败的红条 + 钉住回执已经在 `_save_favorites()` 里；别用成功句盖掉
            return len(added), skipped
        self.playlist_panel.set_favorite_paths(self.favorites.track_paths())
        if self._favorites_only:
            self._rebuild_music_view()
        else:
            self.playlist_panel.sync_favorite_flags()
        if skipped:
            text = trf("已收藏 {added} 首（{skipped} 首已经在收藏里，自动跳过）",
                       added=len(added), skipped=skipped)
        else:
            text = trf("已收藏 {added} 首", added=len(added))
        self.set_status(text, seconds=self._status_seconds())
        return len(added), skipped

    def _forget_track_favorite(self, path: str) -> None:
        """文件被**我们**删掉 / 移出曲库：收藏里那条一起撤掉（用户点名要求的）。

        区分两种"文件不见了"：这里是我们自己的动作（删除按钮 / 移动到监控外），
        所以收藏要跟着清；而"暂时连不上"（拔盘 / NAS 没开机 / 目录被改名）**绝不清**
        —— 那和目录清单一个哲学（见 `symmix/favorites.py` 文件头）。
        """
        if not path:
            return
        self._drop_from_all_tracks(path)
        rebuilt = False
        if self.favorites.remove_track(path):
            self._save_favorites()
            self.playlist_panel.set_favorite_paths(self.favorites.track_paths())
            if self._favorites_only:
                self._rebuild_music_view()
                rebuilt = True
        # 自建歌单里也记着路径：文件是我们自己删 / 移出曲库的，那条记录跟着撤掉
        # （拔盘 / 暂时连不上不走这里，歌单记录照样留着）。
        if self.user_playlists.remove_track_everywhere(path):
            self._save_user_playlists()
            self._push_playlists()
            if self._active_playlist_id and not rebuilt:
                self._rebuild_music_view()

    def _rename_track_favorite(self, old: str, new: str) -> None:
        """文件被我们移动到别处：收藏 / 歌单里的旧路径都换成新路径（T86）。

        不换的话「只看收藏」/歌单里这首歌会凭空消失（它还在硬盘上，只是换了目录），
        导出 m3u 也会带一个不存在的路径。
        """
        if self.favorites.rename_track(old, new):
            self._save_favorites()
            self.playlist_panel.set_favorite_paths(self.favorites.track_paths())
        if self.user_playlists.rename_track(old, new):
            self._save_user_playlists()
            self._push_playlists()

    def _drop_from_all_tracks(self, path: str) -> None:
        """从"曲库全集"里摘掉一条（删除 / 移出监控目录之后）。"""
        key = fav_store.path_key(path)
        self._all_tracks = [t for t in self._all_tracks if fav_store.path_key(t.path) != key]

    def _empty_hint_text(self) -> str:
        """播放列表空着时，中间那句话该说什么（按"为什么空"分几种）。

        为什么要有：一片空白的列表什么也不说 —— 第一次打开的人分不清是"没加目录"
        还是"目录里没歌"，也不知道下一步点哪里（用户只能去翻 README）。
        """
        item = self._active_playlist()
        if item is not None:
            if item.get("tracks"):
                # 歌单记录还在，只是歌都落在当前启用的音乐目录之外（目录被移出 /
                # 取消勾选，或文件已删）：不能说它是「还没加歌的空歌单」。
                return tr("这张歌单里的歌曲都不在当前音乐目录里：把原目录加回设置 →「音乐目录」，"
                          "歌单记录还在，扫到文件后会重新出现")
            # 歌单视图空着：说清是歌单本身还没加歌（不是曲库没扫到）。
            return tr("这张歌单里还没有歌曲：在列表里选中歌曲后右键「加入已有歌单」，"
                      "或点「维护歌单…」管理歌单")
        entries = self.cfg.entries("music")
        if not entries:
            return tr("还没有音乐目录：把音乐文件夹拖到窗口左半边，"
                      "或点右上角 ⚙ →「音乐目录」→「添加目录…」")
        if not any(e.get("enabled") for e in entries):
            return tr("音乐目录都被取消勾选了：点右上角 ⚙ 把要用的目录勾上")
        if self._favorites_only:
            # 有目录、也有歌，只是**一张收藏都没有**：别写"没扫到音乐"——
            # 用户会跑去重扫一遍，而真正要做的是点行尾那颗 ♥（T86）。
            return tr("还没有收藏的歌曲：点列表行尾那颗「♥」把喜欢的收进来")
        exts = " / ".join(sorted(e.lstrip(".").lower() for e in SUPPORTED_AUDIO_EXTS))
        return trf("这些音乐目录里还没扫到可播放的音乐（支持 {exts}）", exts=exts)

    def set_favorites_mode(self, on: bool, *, save: bool = True) -> None:
        """音乐侧收藏视图（列表标题那颗「只听收藏 / 播放全部」/ 配置 `favorites_only_music`）。

        按钮文字写的是"点一下会变成哪样"（图片侧那颗一个规矩，T90），所以这里只管
        把状态交给面板，文字 / tooltip / 标题由 `PlaylistPanel.set_favorites_mode()` 一起重写。

        视图切换本身**不写状态栏**（T48：屏幕上当场就变了），只有"切过去是空的"
        才解释一句 —— 否则用户会以为开关没生效（同 T69 的「对比」条数不够）。
        """
        on = bool(on)
        changed = False
        if on:
            # 收藏视图和歌单视图互斥：点「只听收藏」就退出当前歌单。
            if self._active_playlist_id:
                self._active_playlist_id = ""
                changed = True
            if not self._favorites_only:
                self._favorites_only = True
                changed = True
        else:
            # 点「播放全部」：不管是收藏视图还是歌单视图，都回到完整列表。
            if self._active_playlist_id:
                self._active_playlist_id = ""
                changed = True
            if self._favorites_only:
                self._favorites_only = False
                changed = True
        if changed:
            self._rebuild_music_view()
        self._push_playlists()
        if save:
            self.cfg.set("favorites_only_music", self._favorites_only)
            self.cfg.set("active_playlist_id", self._active_playlist_id)
            self._save_config_soon()
        if on and not self.playlist.tracks:
            self.set_status(
                tr("还没有收藏的歌曲：一首先都没收藏，「收藏」视图里当然是空的"),
                seconds=self._status_seconds(),
            )

    def toggle_image_favorite(self) -> bool:
        """点图片墙那颗 ♥：收藏 / 取消收藏眼前这张，返回点击之后的状态。

        和音乐侧一个规矩：不加快捷键，点一下就算数。
        """
        path = self.slideshow.current_path
        if not path:
            self.set_status(tr("图片墙上没有正在显示的图片，没有可收藏的"), seconds=NOTICE_SECONDS)
            return False
        now = self.favorites.toggle_image(path)
        self._save_favorites()
        self.slideshow.set_favorites(self.favorites.image_paths())
        self._sync_image_controls()
        self._sync_slide_caption(force=True)
        return now

    def set_image_filter(self, mode: str, *, save: bool = True) -> str:
        """图片侧三种**互斥**筛选：`all`（显示全部）/ `favorites`（只看收藏）/ `notes`（只看备注）。

        用户明确说过：不存在"同时满足收藏和有备注"这种场景，也不需要。所以三颗按钮
        各管各的，点一颗就把另外两种关掉。切视图只从内存全集重算，绝不重扫盘。
        """
        mode = mode if mode in ("all", "favorites", "notes") else "all"
        self.slideshow.set_favorites_only(mode == "favorites")
        self.slideshow.set_notes_only(mode == "notes")
        if save:
            self.cfg.set("favorites_only_image", mode == "favorites")
            self.cfg.set("notes_only_image", mode == "notes")
            self._save_config_soon()
        self._sync_image_controls()
        self._sync_slide_caption(force=True)
        if not self.slideshow.image_count and self.slideshow.total_images:
            if mode == "favorites":
                # 图库里有图、只是一张收藏都没有：不解释一句就像"开关失效了"
                self.set_status(
                    tr("还没有收藏的图片：点下面那颗 ♥ 把眼前这张加进来"),
                    seconds=self._status_seconds(),
                )
            elif mode == "notes":
                self.set_status(
                    tr("还没有备注的图片：点「备注」给眼前这张写一条"),
                    seconds=self._status_seconds(),
                )
        return mode

    def set_image_favorites_only(self, on: bool, *, save: bool = True) -> bool:
        """图片侧「只看收藏」，返回切换之后的状态（True = 只看收藏）。"""
        mode = self.set_image_filter("favorites" if on else "all", save=save)
        return mode == "favorites"

    def set_image_notes_only(self, on: bool, *, save: bool = True) -> bool:
        """图片侧「只看备注」，返回切换之后的状态（True = 只看有备注的）。"""
        mode = self.set_image_filter("notes" if on else "all", save=save)
        return mode == "notes"

    def _on_image_notes_filter_clicked(self) -> None:
        self.set_image_filter("notes")

    def _on_image_favorites_filter_clicked(self) -> None:
        self.set_image_filter("favorites")

    def _on_image_show_all_clicked(self) -> None:
        self.set_image_filter("all")

    def toggle_image_favorites_mode(self) -> bool:
        """兼容旧入口：在「只看收藏」与「显示全部」之间来回切。"""
        return self.set_image_favorites_only(not self.slideshow.favorites_only)

    def toggle_image_notes_mode(self) -> bool:
        """兼容旧入口：在「只看备注」与「显示全部」之间来回切。"""
        return self.set_image_notes_only(not self.slideshow.notes_only)

    # ------------------------------------------------------------ 图片备注（T140）
    def _save_notes(self) -> bool:
        """把备注表落盘。写不进去当场说一句（和收藏 / 配置保存一个规矩，不变量 32）。"""
        if self.notes.save():
            return True
        message = trf("备注没有保存成功（{error}）：这次修改只在本次运行里有效",
                      error=self.notes.last_error or tr("磁盘写入失败"))
        self.show_notice(message, side="image")
        self.set_status(message, seconds=0)
        return False

    def save_image_note(self, path: str, text: str) -> bool:
        """保存一张图片的备注（文本为空等于清除）；返回是否落盘成功。"""
        if not path:
            return False
        self.notes.set(path, text)
        ok = self._save_notes()
        # 写失败也把这份修改推进本次界面（提示里已经写明"只在本次运行里有效"，同收藏）。
        self.slideshow.set_notes(self.notes.paths())
        self._sync_image_controls()
        self._sync_slide_caption(force=True)
        self._sync_slide_note(force=True)
        if ok:
            if self.notes.get(path):
                self.set_status(tr("已保存这张图片的备注"), seconds=self._status_seconds())
            else:
                self.set_status(tr("已清除这张图片的备注"), seconds=self._status_seconds())
        return ok

    def clear_image_note(self, path: str) -> bool:
        """清除一张图片的备注（只删备注记录，图片本身一个字节都不动）。"""
        if not path:
            return False
        removed = self.notes.remove(path)
        ok = self._save_notes() if removed else True
        self.slideshow.set_notes(self.notes.paths())
        self._sync_image_controls()
        self._sync_slide_caption(force=True)
        self._sync_slide_note(force=True)
        if removed and ok:
            self.set_status(tr("已清除这张图片的备注"), seconds=self._status_seconds())
        return ok

    def edit_image_note(self) -> None:
        """点「备注」：先自动暂停图片轮播，再打开编辑框（无头环境不弹模态框）。"""
        path = self.slideshow.current_path
        if not path:
            self.set_status(tr("图片墙上没有正在显示的图片，没有可写备注的"),
                            seconds=NOTICE_SECONDS)
            return
        # 用户点名：点「备注」就自动暂停；保存 / 取消之后仍保持暂停，等「继续图片」再恢复。
        if not self.slideshow.is_paused:
            self.slideshow.set_paused(True)
        if headless():
            return
        # 全屏里正在编辑时别让 chrome 自动收走（收走了保存按钮还在模态框里，但底下的
        # 状态会变）；关掉框再重新计时。
        if self._fs_timer is not None:
            self._fs_timer.stop()
        dialog = NoteEditDialog(path, self.notes.get(path), parent=self)
        try:
            result = dialog.exec()
        finally:
            dialog.deleteLater()
        if result == QDialog.Accepted:
            if dialog.action == "clear":
                self.clear_image_note(path)
            elif dialog.action == "save":
                self.save_image_note(path, dialog.note_text())
        if self._photo_fullscreen:
            self._wake_photo_chrome()

    # ------------------------------------------------------------ 自建歌单
    def _active_playlist(self) -> dict | None:
        """当前正在看的歌单（没有 / id 已失效则返回 None）。"""
        if not self._active_playlist_id:
            return None
        return self.user_playlists.get(self._active_playlist_id)

    def _save_user_playlists(self) -> bool:
        """把歌单清单落盘；写不进去要当场说一句（同收藏 / 配置保存的规矩）。"""
        if self.user_playlists.save():
            return True
        message = trf("歌单没有保存成功（{error}）：这次改动只在本次运行里有效",
                      error=self.user_playlists.last_error or tr("磁盘写入失败"))
        self.show_notice(message, side="music")
        self.set_status(message, seconds=0)
        return False

    def _push_playlists(self) -> None:
        """把歌单清单、当前选中项与视图外观推到播放列表面板（菜单 / 标题 / 底纹）。

        菜单里的首数只数**当前曲库能播的**（`_playlist_tracks_in_library`），
        原始记录数另存 `total_count` 给面板区分「真的空歌单」和「歌都在目录外」：
        否则目录清空后菜单还写着「（10 首）」，点进去却是 0 首（T156）。
        """
        active = self._active_playlist()
        name = active["name"] if active is not None else ""
        items = []
        for item in self.user_playlists.playlists():
            visible = self._playlist_tracks_in_library(item)
            items.append({
                **item,
                "tracks": [t.path for t in visible],
                "total_count": len(item.get("tracks") or []),
            })
        self.playlist_panel.set_playlists(items, self._active_playlist_id)
        self.playlist_panel.set_sort_mode(self._sort_mode(), self._sort_desc())
        self.playlist_panel.set_favorites_mode(self._favorites_only, name)

    def play_playlist(self, pid: str) -> None:
        """切到某张自建歌单视图（「播放歌单 ▾」里选中的那张）。

        换集合只从内存全集重算，**绝不重扫磁盘**；正在播的那首还在歌单里就接着放，
        不在就按 `_drop_orphan_playback()` 接下一首 / 停干净（同切换收藏视图，T94）。
        """
        pid = str(pid or "")
        item = self.user_playlists.get(pid) if pid else None
        if item is None:
            self._push_playlists()
            return
        playing_path = str(self.engine.path or "")
        self._active_playlist_id = pid
        self._favorites_only = False
        self._push_playlists()
        self._rebuild_music_view()
        self.cfg.set("favorites_only_music", False)
        self.cfg.set("active_playlist_id", pid)
        self._save_config_soon()
        orphan = (
            bool(playing_path)
            and self.playlist.index_of(playing_path) is None
            and self._in_all_tracks(playing_path)
        )
        if not self.playlist.tracks and not orphan:
            if item.get("tracks"):
                self.set_status(
                    trf("歌单「{name}」里的 {count} 首歌曲都不在当前音乐目录里："
                        "把原目录加回设置 →「音乐目录」就会重新出现",
                        name=item["name"], count=len(item.get("tracks") or [])),
                    seconds=self._status_seconds(),
                )
            else:
                self.set_status(
                    trf("歌单「{name}」还是空的：右键点击歌曲把它加进来", name=item["name"]),
                    seconds=self._status_seconds(),
                )

    def add_tracks_to_playlist(self, pid: str, paths) -> tuple[int, int]:
        """把一批曲目加进某张歌单（去重），返回 `(新加入数, 被跳过数)`。"""
        paths = [str(p) for p in (paths or []) if p]
        item = self.user_playlists.get(pid)
        if item is None or not paths:
            return 0, 0
        added, skipped = self.user_playlists.add_tracks(pid, paths)
        name = item["name"]
        saved = True
        if added:
            saved = self._save_user_playlists()
            self._push_playlists()
            if self._active_playlist_id == pid:
                self._rebuild_music_view()
        if added and not saved:
            # 写盘失败的回执已经钉在状态栏上（`seconds=0`），别用成功回执把它盖掉
            return added, skipped
        if added and skipped:
            text = trf("已加入歌单「{name}」：{added} 首（{skipped} 首已经在歌单里，自动跳过）",
                       name=name, added=added, skipped=skipped)
        elif added:
            text = trf("已加入歌单「{name}」：{added} 首", name=name, added=added)
        else:
            text = trf("这些歌曲都已经在歌单「{name}」里了", name=name)
        self.set_status(text, seconds=self._status_seconds())
        return added, skipped

    def create_playlist(self, name: str, paths=None) -> tuple[dict | None, str]:
        """新建一张歌单并切过去；返回 `(歌单副本, 错误码)`（失败时歌单为 None）。"""
        item, code = self.user_playlists.create(name, paths or [])
        if item is None:
            return None, code
        saved = self._save_user_playlists()
        playing_path = str(self.engine.path or "")
        self._active_playlist_id = item["id"]
        self._favorites_only = False
        self._push_playlists()
        self._rebuild_music_view()
        self.cfg.set("favorites_only_music", False)
        self.cfg.set("active_playlist_id", item["id"])
        self._save_config_soon()
        orphan = (
            bool(playing_path)
            and self.playlist.index_of(playing_path) is None
            and self._in_all_tracks(playing_path)
        )
        if not saved or orphan:
            # 写盘失败（钉住）或正在播的那首被切走（「播放已停止 / 接着播放」）更该看见
            return item, code
        count = len(item.get("tracks") or [])
        if count:
            self.set_status(
                trf("已创建歌单「{name}」并加入 {count} 首歌曲", name=item["name"], count=count),
                seconds=self._status_seconds(),
            )
        else:
            self.set_status(
                trf("已创建歌单「{name}」：右键点击歌曲把它加进来", name=item["name"]),
                seconds=self._status_seconds(),
            )
        return item, code

    def create_playlist_interactive(self, paths=None) -> tuple[dict | None, str]:
        """弹「新建歌单」取名框（无头环境直接返回，不弹模态框）。"""
        if headless():
            return None, ""
        taken = self.user_playlists.names()
        dialog = PlaylistNameDialog(
            self,
            title=tr("新建歌单"),
            validate=lambda value: user_pl_store.validate_name(value, taken),
        )
        try:
            accepted = dialog.exec() == QDialog.Accepted
        finally:
            dialog.deleteLater()
        if not accepted:
            return None, ""
        return self.create_playlist(dialog.name(), paths)

    def _on_playlists_create_requested(self) -> None:
        self.create_playlist_interactive()

    def _batch_track_indices(self, indices) -> list[int]:
        """把右键 / 批量动作给的索引收成**合法、去重、按列表顺序**的一份。"""
        out: list[int] = []
        seen: set[int] = set()
        for raw in indices or []:
            try:
                idx = int(raw)
            except (TypeError, ValueError):
                continue
            if 0 <= idx < len(self.playlist.tracks) and idx not in seen:
                seen.add(idx)
                out.append(idx)
        out.sort()
        return out

    def track_context_menu(self, paths, indices=None) -> QMenu:
        """右键曲目行弹出的菜单：歌单三项 + 当前合法的「对比」动作（T155）+ 批量动作。

        对比项是**并列的同级动作**（不做子菜单）：
        * 「跟当前播放音乐比对」：当前播放 + 选中项；
        * 「对比这 N 个音乐」：选中项互相比较，需要时自动播放选中项里的第 1 首。
        由 `_compare_selection_state()` 决定**哪几条需要出现**：不合法的动作直接不加入菜单
        （不置灰——置灰仍占一行、容易被读成「有这个功能只是现在点不动」）；两条都不合法时
        连分隔线也不加。

        批量动作（删除所选 / 标记为纯音乐）只在选中 **2 首及以上** 时出现；单首仍走行尾的
        删除按钮与歌词卡片上的「这是纯音乐」，菜单不为它们多占一行。歌词功能关着时
        「标记为纯音乐」整条不出现（功能没开就不该给一个点下去只会失败的入口）。
        """
        paths = [str(p) for p in (paths or []) if p]
        if indices is None:
            # 兼容只传 paths 的旧调用方（测试 / 其它内部调用）：从路径反查列表索引。
            indices = [
                idx
                for idx in (self.playlist.index_of(p) for p in paths)
                if idx is not None
            ]
        chosen = self._clean_compare_indices(indices)
        batch_indices = self._batch_track_indices(indices)
        menu = QMenu(self)
        sub = menu.addMenu(tr("加入已有歌单"))
        # 「收藏」是缺省的隐含歌单，永远排在最上面（用户点名）：单首、多首都走这里。
        act_fav = sub.addAction(tr("收藏"))
        act_fav.triggered.connect(
            lambda _checked=False, picked=list(paths): self.add_tracks_to_favorites(picked)
        )
        sub.addSeparator()
        playlists = self.user_playlists.playlists()
        if not playlists:
            act = sub.addAction(tr("还没有歌单"))
            act.setEnabled(False)
        else:
            for item in playlists:
                act = sub.addAction(item["name"])
                pid = item["id"]
                act.triggered.connect(
                    lambda _checked=False, target=pid: self.add_tracks_to_playlist(target, paths)
                )
        menu.addSeparator()
        act_new = menu.addAction(tr("创建新歌单…"))
        act_new.triggered.connect(
            lambda _checked=False: self.create_playlist_interactive(paths)
        )
        act_manage = menu.addAction(tr("维护歌单…"))
        act_manage.triggered.connect(lambda _checked=False: self.manage_playlists())
        can_with, can_among = self._compare_selection_state(chosen)
        if can_with or can_among:
            menu.addSeparator()
        if can_with:
            act_cur = menu.addAction(tr("跟当前播放音乐比对"))
            act_cur.triggered.connect(
                lambda _checked=False, picked=list(chosen): self.compare_with_current(picked)
            )
        if can_among:
            act_set = menu.addAction(trf("对比这 {count} 个音乐", count=len(chosen)))
            act_set.triggered.connect(
                lambda _checked=False, picked=list(chosen): self.compare_selected(picked)
            )
        if len(batch_indices) >= 2:
            menu.addSeparator()
            act_batch_fav = menu.addAction(
                trf("将所选 {count} 首加入收藏", count=len(batch_indices))
            )
            act_batch_fav.triggered.connect(
                lambda _checked=False, picked=list(batch_indices):
                    self.add_tracks_to_favorites(
                        [self.playlist.tracks[i].path for i in picked
                         if 0 <= i < len(self.playlist.tracks)]
                    )
            )
            if self._lyrics_show():
                act_instrumental = menu.addAction(
                    trf("将所选 {count} 首标记为纯音乐…", count=len(batch_indices))
                )
                act_instrumental.triggered.connect(
                    lambda _checked=False, picked=list(batch_indices):
                        self.mark_selected_instrumental(picked)
                )
            if self._move_dir():
                act_move = menu.addAction(
                    trf("移动所选 {count} 首…", count=len(batch_indices))
                )
                act_move.triggered.connect(
                    lambda _checked=False, picked=list(batch_indices):
                        self.move_tracks(picked)
                )
            menu.addSeparator()
            act_delete = menu.addAction(
                trf("删除所选 {count} 首…", count=len(batch_indices))
            )
            act_delete.triggered.connect(
                lambda _checked=False, picked=list(batch_indices):
                    self.delete_tracks(picked)
            )
        return menu

    def show_track_context_menu(self, index: int, global_pos) -> None:  # noqa: ANN001
        """曲目列表右键事件：多选时一次性把选中的都带上（右键没选中就只加那一行）。"""
        if not (0 <= index < len(self.playlist.tracks)):
            return
        selected = self.playlist_panel.selected_indices()
        if not selected or index not in selected:
            selected = [index]
        paths = [
            self.playlist.tracks[i].path
            for i in selected
            if 0 <= i < len(self.playlist.tracks)
        ]
        if not paths:
            return
        menu = self.track_context_menu(paths, selected)
        if headless():
            menu.deleteLater()
            return
        menu.exec(global_pos)

    def manage_playlists(self) -> None:
        """打开「维护歌单」窗口；点「保存」才把整份清单（含歌曲收藏）交回主窗口落盘。"""
        if headless():
            return
        titles: dict[str, str] = {}
        for track in list(self._all_tracks) + list(self.playlist.tracks):
            titles.setdefault(fav_store.path_key(track.path), track.title)
        dialog_ref: list[PlaylistManagerDialog] = []
        dialog = PlaylistManagerDialog(
            self.user_playlists.playlists(), self,
            favorites=self.favorites.track_paths(),
            titles=titles,
            # 文件选择框必须挂在维护窗口下：挂在主窗口（被模态维护窗口挡住）时，
            # 另存框会出现在维护窗口后面，用户看到的就是"点了导出没反应"。
            export_callback=lambda paths, name: self.export_paths_m3u(
                paths, name, parent=dialog_ref[0] if dialog_ref else None
            ),
            export_many_callback=lambda items: self.export_paths_m3u_many(
                items, parent=dialog_ref[0] if dialog_ref else None
            ),
        )
        dialog_ref.append(dialog)
        try:
            accepted = dialog.exec() == QDialog.Accepted
        finally:
            dialog.deleteLater()
        if accepted:
            if dialog.favorites_changed():
                self.apply_favorite_tracks(dialog.favorites())
            self.apply_playlists(dialog.playlists())

    def apply_favorite_tracks(self, paths) -> None:
        """用维护窗口改好的歌曲收藏副本整体替换 `favorites.json`（图片收藏不动）。"""
        before = {fav_store.path_key(p) for p in self.favorites.track_paths()}
        self.favorites.replace_tracks(paths)
        after = {fav_store.path_key(p) for p in self.favorites.track_paths()}
        self._save_favorites()
        self.playlist_panel.set_favorite_paths(self.favorites.track_paths())
        if before != after:
            if self._favorites_only:
                self._rebuild_music_view()
            else:
                self.playlist_panel.refresh()

    def apply_playlists(self, playlists) -> None:
        """用维护窗口改好的副本整体替换歌单清单（并让当前视图跟着变）。"""
        was_active = self._active_playlist_id
        self.user_playlists.replace_all(playlists)
        self._save_user_playlists()
        if self._active_playlist_id and not self.user_playlists.exists(self._active_playlist_id):
            # 正在看的歌单被删掉了：回到完整列表，不能留着一个不存在的标题。
            self._active_playlist_id = ""
            self.cfg.set("active_playlist_id", "")
            self._save_config_soon()
        self._push_playlists()
        if self._active_playlist_id or was_active:
            self._rebuild_music_view()

    def _apply_favorites_views(self) -> None:
        """把收藏 / 备注清单 + 两处筛选开关推到界面上（只换视图、不重扫盘）。

        启动时和"保存设置"之后各调一次：配置可能被手改过，
        也可能是上一次运行留下的"收藏视图 / 只看备注 / 某张歌单"还开着。
        """
        self._active_playlist_id = str(self.cfg.get("active_playlist_id", "") or "")
        if self._active_playlist_id and not self.user_playlists.exists(self._active_playlist_id):
            # 歌单文件被删 / 手改了配置：清掉失效 id，别停在一张不存在的歌单上。
            self._active_playlist_id = ""
            self.cfg.set("active_playlist_id", "")
            self._save_config_soon()
        if self._active_playlist_id:
            self._favorites_only = False
            if self.cfg.get("favorites_only_music"):
                self.cfg.set("favorites_only_music", False)
                self._save_config_soon()
        else:
            self._favorites_only = bool(self.cfg.get("favorites_only_music", False))
        self._push_playlists()
        self.playlist_panel.set_favorite_paths(self.favorites.track_paths())
        self.slideshow.set_favorites(self.favorites.image_paths())
        self.slideshow.set_notes(self.notes.paths())
        # 三种筛选互斥（T140 修订）：手改 config.json 把两个都写成 true 时以「只看备注」为准，
        # 顺手把配置改回单值，避免下次启动又出现"交集"这种不存在的状态。
        fav_only = bool(self.cfg.get("favorites_only_image", False))
        notes_only = bool(self.cfg.get("notes_only_image", False))
        if fav_only and notes_only:
            fav_only = False
            self.cfg.set("favorites_only_image", False)
            self.cfg.set("notes_only_image", True)
            self._save_config_soon()
        self.slideshow.set_favorites_only(fav_only)
        self.slideshow.set_notes_only(notes_only)
        self._sync_image_controls()
        self._sync_slide_caption(force=True)
        self._sync_slide_note(force=True)

    EXPORT_FAVORITES = "favorites"

    def _favorite_export_entries(self) -> list:
        return [
            t for t in (self._all_tracks if self._all_tracks_ready else list(self.playlist.tracks))
            if self.favorites.is_track(t.path)
        ]

    def export_choices(self) -> list[tuple[str, str]]:
        """统一导出框里的可选项：我的收藏在最前，随后是每张自建歌单。"""
        choices = [(
            self.EXPORT_FAVORITES,
            trf("我的收藏（{count} 首）", count=len(self._favorite_export_entries())),
        )]
        for item in self.user_playlists.playlists():
            count = len(self._playlist_tracks_in_library(item))
            choices.append((
                item["id"],
                trf("{name}（{count} 首）", name=item["name"], count=count),
            ))
        return choices

    def export_playlists_interactive(self, target: str = "", *, suffix: str = "") -> str:
        """文件菜单：先选「我的收藏」或某张歌单，再导出；无头环境不弹框。"""
        if headless():
            return ""
        dialog = ExportPlaylistDialog(self.export_choices(), self)
        try:
            accepted = dialog.exec() == QDialog.Accepted
            choice = dialog.choice() if accepted else ""
        finally:
            dialog.deleteLater()
        if not accepted or not choice:
            return ""
        return self.export_playlist(choice, target, suffix=suffix)

    def export_playlist(self, choice_id: str, target: str = "", *, suffix: str = "") -> str:
        """把我的收藏或某张自建歌单导成 M3U / M3U8（只含歌曲，返回写出的路径）。"""
        choice_id = str(choice_id or "")
        if choice_id == self.EXPORT_FAVORITES:
            entries = self._favorite_export_entries()
            if not entries:
                self.set_status(
                    tr("还没有收藏的歌曲：先在播放列表行尾点 ♥ 收藏，再来导出"),
                    seconds=self._status_seconds(),
                )
                return ""
            return self._export_entries_m3u(
                entries, name="", default_name="Symmix 收藏.m3u",
                dialog_title=tr("导出收藏的歌曲"), favorite=True,
                target=target, suffix=suffix,
            )
        item = self.user_playlists.get(choice_id)
        if item is None:
            return ""
        entries = self._playlist_tracks_in_library(item)
        if not entries:
            self.set_status(
                trf("歌单「{name}」里还没有可导出的歌曲", name=item["name"]),
                seconds=self._status_seconds(),
            )
            return ""
        safe = "".join("_" if ch in '\\/:*?"<>|' else ch for ch in item["name"]).strip() or "播放列表"
        return self._export_entries_m3u(
            entries, name=item["name"], default_name=f"Symmix {safe}.m3u",
            dialog_title=tr("导出播放列表"), target=target, suffix=suffix,
        )

    @staticmethod
    def _safe_export_stem(text) -> str:
        safe = "".join("_" if ch in '\\/:*?"<>|' else ch for ch in str(text or "")).strip()
        return safe or "播放列表"

    def _path_export_entries(self, paths) -> list:
        values = [str(p) for p in (paths or []) if str(p or "").strip()]
        if not values:
            return []
        labels = {}
        for track in list(self._all_tracks) + list(self.playlist.tracks):
            labels.setdefault(fav_store.path_key(track.path), track)
        entries = []
        for path in values:
            track = labels.get(fav_store.path_key(path))
            entries.append((
                path, track.title if track is not None else "",
                float(track.duration or 0.0) if track else 0.0,
            ))
        return entries

    def export_paths_m3u(self, paths, name: str, target: str = "",
                         *, suffix: str = "", parent=None) -> str:
        """按给定路径顺序导出（歌单维护窗口的「导出」按钮用：WYSIWYG，不改记录）。"""
        entries = self._path_export_entries(paths)
        if not entries:
            self.set_status(tr("当前列表里还没有可导出的歌曲"), seconds=self._status_seconds())
            return ""
        safe = self._safe_export_stem(name)
        return self._export_entries_m3u(
            entries, name=str(name or ""), default_name=f"Symmix {safe}.m3u",
            dialog_title=tr("导出播放列表"), target=target, suffix=suffix,
            parent=parent,
        )

    def export_paths_m3u_many(self, items, target_dir: str = "", *, parent=None) -> list[str]:
        """多选导出：选一个目录，每张歌单各写一个 .m3u（空歌单跳过，不改任何记录）。

        `items` 是 `[(paths, 显示名, 默认文件名主干), ...]`（维护窗口的 `export_items()`）；
        当前显示的那张歌单顺序已经由窗口按右侧 WYSIWYG 传进来。
        """
        prepared = []
        skipped = 0
        for item in items or []:
            if len(item) == 2:
                paths, label = item
                stem = label
            else:
                paths, label, stem = item[0], item[1], item[2]
            entries = self._path_export_entries(paths)
            if not entries:
                skipped += 1
                continue
            prepared.append((entries, str(label or ""), str(stem or label or "")))
        if not prepared:
            self.set_status(tr("当前列表里还没有可导出的歌曲"), seconds=self._status_seconds())
            return []
        folder = str(target_dir or "").strip()
        if not folder:
            if headless():
                return []
            folder = QFileDialog.getExistingDirectory(parent or self, tr("选择导出目录"))
            if not folder:
                return []
        used: set[str] = set()
        written: list[str] = []
        failures: list[tuple[str, str]] = []
        songs = 0
        for entries, name, stem in prepared:
            base = self._safe_export_stem(stem or name)
            candidate = base
            n = 2
            while candidate.casefold() in used:
                candidate = f"{base} ({n})"
                n += 1
            used.add(candidate.casefold())
            path = os.path.join(folder, candidate + fav_store.M3U_SUFFIX)
            ok, error = fav_store.write_m3u(path, entries)
            if ok:
                written.append(path)
                songs += len(entries)
            else:
                failures.append((path, error or ""))
        if failures:
            message = trf(
                "导出失败：{count} 张歌单没有写成（{error}）",
                count=len(failures), error=failures[0][1],
            )
            self.show_notice(message)
            self.set_status(message, seconds=0)
            return written
        if skipped:
            text = trf(
                "已导出 {count} 张歌单（共 {songs} 首）到：{path}（跳过 {skipped} 张空歌单）",
                count=len(written), songs=songs, path=folder, skipped=skipped,
            )
        else:
            text = trf(
                "已导出 {count} 张歌单（共 {songs} 首）到：{path}",
                count=len(written), songs=songs, path=folder,
            )
        self.set_status(text, seconds=self._status_seconds())
        return written

    def _export_entries_m3u(
        self, entries, *, name: str, default_name: str, dialog_title: str,
        target: str = "", suffix: str = "", favorite: bool = False, parent=None,
    ) -> str:
        """公共写盘步骤：后缀决定编码（.m3u 带 BOM / .m3u8 无 BOM），空列表不写文件。"""
        rows = []
        for entry in entries or []:
            if isinstance(entry, str):
                rows.append((entry, "", 0.0))
            elif hasattr(entry, "path"):
                rows.append((entry.path, entry.title, float(entry.duration or 0.0)))
            else:
                rows.append(tuple(entry))
        if not rows:
            return ""
        path = str(target or "")
        if not path:
            if headless():
                return ""
            filter_m3u = tr("M3U 播放清单（Windows 媒体播放器）(*.m3u)")
            filter_m3u8 = tr("M3U8 播放清单（UTF-8 无 BOM，VLC / foobar2000 / iTunes）(*.m3u8)")
            path, chosen = QFileDialog.getSaveFileName(
                parent or self, dialog_title,
                os.path.join(os.path.expanduser("~"), default_name),
                filter_m3u + ";;" + filter_m3u8, filter_m3u,
            )
            if not path:
                return ""
            suffix = fav_store.M3U8_SUFFIX if fav_store.M3U8_SUFFIX in chosen.lower() else ""
        path = fav_store.with_playlist_suffix(path, suffix or fav_store.M3U_SUFFIX)
        if not path:
            return ""
        ok, error = fav_store.write_m3u(path, rows)
        if not ok:
            message = trf("导出失败：{error}", error=error)
            self.show_notice(message)
            self.set_status(message, seconds=0)
            return ""
        if favorite:
            text = trf("已导出 {count} 首收藏到：{path}", count=len(rows), path=path)
        elif name:
            text = trf("已导出 {count} 首（{name}）到：{path}", count=len(rows), name=name, path=path)
        else:
            text = trf("已导出 {count} 首到：{path}", count=len(rows), path=path)
        self.set_status(text, seconds=self._status_seconds())
        return path

    def export_favorites_m3u(self, target: str = "", *, suffix: str = "") -> str:
        """兼容旧调用：等价于选择「我的收藏」导出。"""
        return self.export_playlist(self.EXPORT_FAVORITES, target, suffix=suffix)

    # ------------------------------------------------------------ 物化收藏（T99）
    def _favorite_dir(self, which: str) -> str:
        """配置里那一项「收藏目录」（music / image），没配 / 手改坏了就返回空串。"""
        key = "favorites_music_dir" if which == "music" else "favorites_image_dir"
        raw = str(self.cfg.get(key, "") or "").strip()
        if not raw:
            return ""
        try:
            return dirs.clean(raw)
        except (OSError, ValueError):
            return raw

    def _target_problem_text(self, which: str, code: str) -> str:
        """「收藏目录」不可用时给用户看的那句话（状态码 → 句子，不变量 13②）。"""
        label = tr("收藏音乐目录") if which == "music" else tr("收藏图片目录")
        if code == materialize.TARGET_EMPTY:
            return trf("还没有配{label}：点右上角 ⚙ →「收藏目录」挑一个文件夹", label=label)
        if code == materialize.TARGET_RELATIVE:
            return trf("{label}不是完整路径：去设置 →「收藏目录」重新选一次", label=label)
        if code == materialize.TARGET_NOT_DIR:
            return trf("{label}被一个文件占用了：去设置 →「收藏目录」换一个", label=label)
        if code == materialize.TARGET_UNWRITABLE:
            return trf("{label}没有写入权限：去设置 →「收藏目录」换一个能写的位置", label=label)
        return trf("{label}不可用：{error}", label=label, error=code)

    def _in_scope(self, path: str, which: str) -> bool:
        """这个收藏还在不在**当前勾选的**音乐 / 图片目录里（T108）。

        为什么要有这一道闸门：`favorites.json` 是一份路径白名单，按不变量 38 **绝不
        自动清理**（拔盘 / NAS 没开机只是"暂时不在"，删了记录用户就得一首首重新点 ♥）。
        可是用户把某个目录从清单里**取消勾选 / 移除**之后，那里面的收藏就不再出现在
        「我的收藏 / 只看收藏」里了 —— 他看到的收藏只剩那几张。物化如果还照着白名单
        把几千张"已经看不见的"统统拷出来，屏幕上的收藏和拷出来的副本就对不上
        （用户原话："物化动作跟目前看到的收藏图片不一致"）。
        所以物化只拷**现在还能看到**的那些，清单本身一个字都不动：把目录加回清单，
        那些收藏立刻回来，再物化一次就是了。
        """
        return any(dirs.covers(root, path) for root in self.cfg.paths(which, enabled_only=True))

    def _scoped_favorites(
        self, music: list[str], image: list[str]
    ) -> tuple[dict[str, list[str]], list[str]]:
        """把收藏清单按"还在当前目录里吗"筛一遍，顺带拼好要告诉用户的那两句话（T108）。

        被筛掉的那些**不是错误**（白名单照旧留着，加回目录就回来），所以句子写的是
        "这次没有拷 + 怎么让它们回来"，不是"出错了"（不变量 12 / 32：红条留给文件出事）。
        """
        out: dict[str, list[str]] = {}
        notes: list[str] = []
        for which, paths in (("music", music), ("image", image)):
            kept = [p for p in paths if self._in_scope(p, which)]
            out[which] = kept
            dropped = len(paths) - len(kept)
            if not dropped:
                continue
            if which == "music":
                notes.append(
                    trf(
                        "{count} 首收藏的歌曲不在当前的音乐目录里，这次没有拷"
                        "（把那些目录加回清单再物化就行）",
                        count=dropped,
                    )
                )
            else:
                notes.append(
                    trf(
                        "{count} 张收藏的图片不在当前的图片目录里，这次没有拷"
                        "（把那些目录加回清单再物化就行）",
                        count=dropped,
                    )
                )
        return out, notes

    def materialize_favorites(self, *, music_target: str = "", image_target: str = "") -> bool:
        """「物化收藏」：把收藏的歌 / 图**拷贝**一份到设置里的两个收藏目录（T99）。

        只**拷贝**、不移动：源文件一个字节都不动，所以多占一点空间换来
        "删错了、拷坏了都不心疼" —— 用户的原始素材永远安全（`symmix/materialize.py`）。

        两个目录分开配（音乐一个、图片一个），谁配了就拷谁。**一个能用的目录都没有**时
        不再只往状态行写一句就完事（用户点了菜单、屏幕闪一下、既没说是配置问题也没说结果，
        T100）：`_ask_favorite_dirs()` 会当面说清"得先配"，并直接跳进设置的「收藏目录」页；
        用户保存回来以后**接着把这次物化做完**，不用再点一次菜单。

        `music_target` / `image_target` 是给测试直接喂路径用的，不传就读配置。
        返回是否真的起了后台活儿。

        两趟跑（T104）：① `ConflictScan` 在后台找出"收藏目录里同名、内容却不一样"的那几份；
        ② 有冲突就先问用户（`ui/conflict_dialog.py` 的左右对比 + 覆盖 / 都留着），
        选完或没有冲突才起 `MaterializeScan` 真拷。无头环境不弹框，按默认"都留着"走
        （不变量 8）—— 那条路和以前一模一样。

        现在是**三轮**（T107 在第一轮前面加了一轮）：收藏目录是扁平的一个文件夹，
        同一个文件名在收藏里出现两次时，两份会争同一个名字（谁先拷谁占原名，另一份
        变成 `名字 (2)`）。所以先 `SourceDupScan` 扫"收藏里自己就同名的"，问用户
        「只留一份」还是「都保留」，再进 T104 那两轮。
        """
        if self._materialize_busy():
            self.set_status(tr("上一次拷贝还没结束，等它跑完再点…"), seconds=self._status_seconds())
            return False
        wanted = {
            "music": self.favorites.track_paths(),
            "image": self.favorites.image_paths(),
        }
        if not wanted["music"] and not wanted["image"]:
            self.set_status(
                tr("还没有收藏的歌曲或图片：先在播放列表行尾 / 图片墙底部点 ♥ 收藏，再来物化"),
                seconds=self._status_seconds(),
            )
            return False
        # 只拷「现在还能看到」的那部分（T108）：目录被取消勾选 / 移除之后，那里面的
        # 收藏已经不在「我的收藏 / 只看收藏」里了，物化也不该再把它拷出来
        wanted, skipped_notes = self._scoped_favorites(wanted["music"], wanted["image"])
        if not wanted["music"] and not wanted["image"]:
            # 白名单里有记录，但都已不在当前目录清单里：说清"没拷什么、怎么让它们回来"
            self.set_status(i18n.join_text("；", skipped_notes), seconds=self._status_seconds())
            return False
        targets = self._favorite_targets(music_target, image_target)
        jobs, notes = self._materialize_plan(wanted, targets)
        notes = notes + skipped_notes
        if not jobs and self._ask_favorite_dirs():
            # 用户刚在设置里配好并保存：**接着拷**（他说的是"设完再继续执行"）
            targets = self._favorite_targets(music_target, image_target)
            jobs, notes = self._materialize_plan(wanted, targets)
            notes = notes + skipped_notes
        self._materialize_notes = notes
        if not jobs:
            self.set_status(i18n.join_text("；", notes), seconds=self._status_seconds())
            return False
        self._materialize_jobs = jobs
        # 第一轮（T107）：收藏里自己就同名的先自己比 —— 两份同名会争同一个目标名。
        # 上次已经定过顺序的名字不再问（T111）：`favorite_dup_order` 里有的组直接照记录排。
        thread = SourceDupScan(jobs, self, known=self._dup_order())
        thread.done.connect(self._source_dups_ready)
        self._dup_thread = thread
        self.set_status(tr("正在检查收藏里有没有同名文件…"), seconds=0)
        thread.start()
        return True

    def _source_dups_ready(self, dups, previews=None) -> None:  # noqa: ANN001 - list[SourceDup], list[dict]
        """第一轮扫完了：收藏里有同名就问用户，问完再进第二轮（T107）。

        `previews` 和 `dups` 一一对应，每组一份 `{"items": [...]}`（后台线程里算好的
        整曲波形 / 缩略图）。用户选「只留这一份」的那些会被**从收藏清单里去掉**
        （`favorites.remove_*()`，硬盘上的文件一个字节都不动），所以这里还要顺手把
        列表行尾的 ♥ 状态、图片墙那颗心一起刷新 —— 少了这一步，界面上还显示着
        "这份是收藏"，而收藏文件里已经没有了。
        """
        self._dup_thread = None
        jobs = list(self._materialize_jobs or [])
        if not jobs:
            return
        decisions: dict[str, dict] = {}
        if dups and not headless():
            # 波形色和主界面整曲波形同色（`_color_name("bar")` 会处理「随机」），
            # 这样第一轮里的波形和第二轮、主窗口里看起来是"同一个东西"
            dialog = SourceDupDialog(
                dups,
                self,
                previews=previews,
                wave_color=theme.wave_preset(self._color_name("bar")),
            )
            dialog.exec()
            if dialog.cancelled:
                # 用户关掉了框 = 这次别拷。收藏清单与收藏目录都原样不动
                self._materialize_jobs = []
                self.set_status(
                    tr("已取消这次物化：收藏和收藏目录里的文件一个都没动"),
                    seconds=self._status_seconds(),
                )
                return
            decisions = dict(dialog.decisions)
        # 无头环境 / 没有同名：`decisions` 为空，一律"都保留"（绝不替用户取消收藏）
        jobs = self._apply_source_dups(jobs, decisions)
        self._materialize_jobs = jobs
        if not jobs:
            # 全都被"只留一份"处理掉了（正常不会发生：每组总会留一份）—— 回执也别丢
            notes = list(self._source_dup_notes or [])
            self._source_dup_notes = []
            self.set_status(
                " · ".join(
                    [tr("没有要拷的文件了：同名的都按「只留一份」处理完了")] + notes
                ),
                seconds=self._status_seconds(),
            )
            return
        # 第二轮（T104）：跟收藏目录里现有的同名文件比
        thread = ConflictScan(jobs, self)
        thread.done.connect(self._conflicts_ready)
        self._conflict_thread = thread
        self.set_status(tr("正在检查收藏目录里有没有同名文件…"), seconds=0)
        thread.start()

    def _dup_order(self) -> dict[str, list[str]]:
        """上次物化时定过的「同名文件顺序」：`{小写文件名: [路径…]}`（T111）。

        来自配置 `favorite_dup_order`，坏数据由 `materialize.dup_order_map()` 丢掉。
        有记录的名字**不再重复问用户**（那一步要给每份文件解一幅预览，几十对同名就是
        几十次整曲解码），新收藏进来的同名文件接在记录末尾、自然拿到下一个编号。
        """
        return materialize.dup_order_map(self.cfg.get("favorite_dup_order", []))

    def _remember_dup_order(self, groups) -> None:  # noqa: ANN001 - dict[str, list[str]]
        """把这一批定下来的同名顺序记进配置（幂等，已有顺序一个字都不动）。"""
        if not groups:
            return
        merged = materialize.merge_dup_order(self.cfg.get("favorite_dup_order", []), groups)
        if merged == self.cfg.get("favorite_dup_order", []):
            return
        self.cfg.set("favorite_dup_order", merged)
        self._save_config_soon()

    def _apply_source_dups(self, jobs, decisions) -> list:  # noqa: ANN001
        """把第一轮的决定落到实处，返回新的 `jobs`（路径表可能变短、顺序变过）。

        「只留一份」的那几份走 `favorites.remove_track()` / `remove_image()` —— 只是
        不再收藏，**硬盘上的文件一个字节都不动**（不变量 38：收藏是一份白名单）。
        刷新界面的顺序要和手动点 ♥ 那条路一致，否则用户会看到"♥ 还亮着，但收藏文件里
        已经没有这条了"。

        顺手把这一批的同名顺序记进配置（`favorite_dup_order`，T111）：下次物化直接照
        记录的编号拷、不再重复弹框；之后再收藏进同名的新文件，追加在记录末尾即可。
        """
        out: list = []
        dropped_tracks: list[str] = []
        dropped_images: list[str] = []
        order = self._dup_order()
        remembered: dict[str, list[str]] = {}
        for kind, paths, target in jobs:
            plan = materialize.plan_sources(paths, decisions, order)
            if plan.dropped:
                bucket = dropped_tracks if kind == materialize.KIND_MUSIC else dropped_images
                bucket.extend(plan.dropped)
            for name, members in plan.order.items():
                remembered.setdefault(name, members)
            if plan.ordered:
                out.append((kind, plan.ordered, target))
        self._remember_dup_order(remembered)
        self._source_dup_notes = []
        if not dropped_tracks and not dropped_images:
            return out
        for path in dropped_tracks:
            self.favorites.remove_track(path)
        for path in dropped_images:
            self.favorites.remove_image(path)
        self._save_favorites()
        if dropped_tracks:
            self.playlist_panel.set_favorite_paths(self.favorites.track_paths())
            if self._favorites_only:
                self._rebuild_music_view()
        if dropped_images:
            self.slideshow.set_favorites(self.favorites.image_paths())
            self._sync_image_controls()
            self._sync_slide_caption(force=True)
        total = len(dropped_tracks) + len(dropped_images)
        self._source_dup_notes = [
            trf("已从收藏里去掉 {n} 个同名文件（硬盘上的文件都还在原处）", n=total)
        ]
        return out

    def _materialize_busy(self) -> bool:
        """物化正在跑（查同名 / 查冲突还是真的在拷）。"""
        for thread in (self._dup_thread, self._conflict_thread, self._materialize_thread):
            if thread is not None and thread.isRunning():
                return True
        return False

    def _conflicts_ready(self, conflicts, previews=None) -> None:  # noqa: ANN001 - list[Conflict], list[dict]
        """冲突扫完了：有冲突就问用户，问完（或没有冲突）才开始拷（T104）。

        `previews` 和 `conflicts` 一一对应（后台线程里算好的整曲波形 / 缩略图），
        两张图让用户看得出"两份差在哪儿"，而不是只比对几个数字。
        """
        self._conflict_thread = None
        jobs = list(self._materialize_jobs or [])
        self._materialize_jobs = []
        if not jobs:
            return
        decisions: dict[str, str] = {}
        if conflicts and not headless():
            # 波形用主界面整曲波形现在这个色（`_color_name("bar")` 会处理"随机"），
            # 这样框里的波形和主窗口里的看起来是"同一个东西"
            dialog = ConflictDialog(
                conflicts,
                self,
                previews=previews,
                wave_color=theme.wave_preset(self._color_name("bar")),
            )
            dialog.exec()
            if dialog.cancelled:
                # 用户关掉了框 = 这次别拷。收藏目录里的文件一个都没动，说清这一点
                self.set_status(
                    tr("已取消这次物化：收藏目录里的文件一个都没动"),
                    seconds=self._status_seconds(),
                )
                return
            decisions = dict(dialog.decisions)
        # 无头环境 / 没有冲突：`decisions` 为空，全部按默认"两个都留着"走
        self._start_materialize(jobs, decisions)

    def _start_materialize(self, jobs, decisions) -> None:  # noqa: ANN001 - list, dict
        """真拷：`jobs` 是 `[(kind, 路径表, 目标目录), ...]`，`decisions` 是用户逐个挑的结果。"""
        if not jobs:
            return
        thread = MaterializeScan(jobs, decisions, self)
        thread.done.connect(self._materialize_done)
        self._materialize_thread = thread
        # seconds=0：拷贝可能跑几十秒，这句话必须一直留在那儿（拷完换成结果）
        self.set_status(tr("正在把收藏拷贝到收藏目录…"), seconds=0)
        thread.start()

    def _favorite_targets(self, music_target: str = "", image_target: str = "") -> dict[str, str]:
        """两个收藏目录的当前值（显式传进来的优先，测试用）。"""
        return {
            "music": music_target or self._favorite_dir("music"),
            "image": image_target or self._favorite_dir("image"),
        }

    def _materialize_plan(
        self, wanted: dict[str, list[str]], targets: dict[str, str]
    ) -> tuple[list[tuple[str, list[str], str]], list[str]]:
        """排出这一批要拷的活儿；配不了（或配坏了）的那一侧拼一句说明放进 `notes`。"""
        jobs: list[tuple[str, list[str], str]] = []
        notes: list[str] = []
        for which in ("music", "image"):
            paths = wanted.get(which) or []
            if not paths:
                continue
            code = materialize.check_target(targets.get(which, ""))
            if code:
                problem = self._target_problem_text(which, code)
                if which == "music":
                    notes.append(trf("{count} 首歌曲没有拷：{problem}",
                                     count=len(paths), problem=problem))
                else:
                    notes.append(trf("{count} 张图片没有拷：{problem}",
                                     count=len(paths), problem=problem))
                continue
            jobs.append((which, paths, targets[which]))
        return jobs, notes

    def _ask_favorite_dirs(self) -> bool:
        """一个能用的收藏目录都没有：当面说清"必须先配"，并直接带去设置的那一页（T100）。

        用户报的现象：第一次点「文件 → 物化收藏」，两个目录都空着，菜单闪一下就没了 ——
        既没提醒"你得先配目录"，也看不到任何结果。所以这里不再"只在状态行嘀咕一句"：
        弹一句把话说满、按钮就是「去设置…」，点了**直接停在 设置 →「收藏目录」**，
        保存返回后调用方接着把这次物化做完。

        返回 True = 用户确实去配好并保存了（调用方应重排一次任务）。
        无头环境一律返回 False、不弹框（不变量 8）。
        """
        if headless():
            return False
        box = QMessageBox(self)
        box.setWindowTitle(tr("还没有配置收藏目录"))
        box.setIcon(QMessageBox.Information)
        box.setText(tr("「物化收藏」要先有一个自己挑的目录放副本，可现在一个都还没配。"))
        box.setInformativeText(
            tr("点「去设置」会直接打开 设置 →「收藏目录」：挑一个文件夹（可以还不存在），"
               "保存后这次物化会接着做，不用再点一次菜单。")
        )
        go = box.addButton(tr("去设置…"), QMessageBox.AcceptRole)
        box.addButton(tr("取消"), QMessageBox.RejectRole)
        box.setDefaultButton(go)
        box.exec()
        if box.clickedButton() is not go:
            return False
        self.open_settings(page="favorites")
        return self._favorite_dirs_usable()

    def _favorite_dirs_usable(self) -> bool:
        """两个收藏目录里至少有一个现在就能往里拷。"""
        for which in ("music", "image"):
            if materialize.check_target(self._favorite_dir(which)) == materialize.TARGET_OK:
                return True
        return False

    def _materialize_receipt(self, which: str, res) -> tuple[str, bool]:  # noqa: ANN001
        """一次物化的回执：`(给用户看的那句话, 有没有失败)`。

        只报**用户能对应上的数**（拷了几首 / 几张、几个已经在里面、几个源文件不在了），
        别把每个文件名都列出来 —— 收藏上百首时那就是一屏废话。
        """
        label = tr("收藏歌曲") if which == "music" else tr("收藏图片")
        if res.error:
            codes = (
                materialize.TARGET_EMPTY,
                materialize.TARGET_RELATIVE,
                materialize.TARGET_NOT_DIR,
                materialize.TARGET_UNWRITABLE,
            )
            if res.error in codes:
                return self._target_problem_text(which, res.error), True
            # 建不出目录 / 磁盘满：系统给的错误串原样说出来，别改写成"未知错误"
            return trf("{label}拷贝失败：{error}", label=label, error=res.error), True
        if not res.copied:
            if res.failed:
                return trf("{label}一个都没拷成：{target}", label=label, target=res.target), True
            if res.existed and not res.missing:
                return trf(
                    "{label}都还在收藏目录里（{n} 个，没有重复拷贝）：{target}",
                    label=label, n=res.existed, target=res.target,
                ), False
            if res.missing:
                return trf(
                    "{label}的源文件都不在硬盘上了（{n} 个）：{target}",
                    label=label, n=len(res.missing), target=res.target,
                ), False
            return "", False
        # 量词写在**句子里**而不是单独翻一个「首 / 张」：英文那边没有量词，
        # 单独一条译成空串会被 `test_catalog_values_are_non_empty_strings` 抓住。
        if which == "music":
            text = trf("已拷贝 {n} 首{label}到：{target}",
                       n=len(res.copied), label=label, target=res.target)
        else:
            text = trf("已拷贝 {n} 张{label}到：{target}",
                       n=len(res.copied), label=label, target=res.target)
        extra: list[str] = []
        if res.companions:
            extra.append(trf("含 {n} 个歌词 / 封面", n=len(res.companions)))
        if res.renamed:
            # 目标里同名但内容不同：**没有覆盖**，换了个 `名字 (2)` 存下来
            extra.append(trf("{n} 个同名文件另存了一份", n=len(res.renamed)))
        if res.overwritten:
            # 用户在比对框里亲手选了「覆盖」（T104）：收藏目录里那份被换成这次的版本
            extra.append(trf("{n} 个同名文件按你的选择覆盖了原来那份", n=len(res.overwritten)))
        if res.existed:
            extra.append(trf("{n} 个已经在收藏目录里", n=res.existed))
        if res.missing:
            extra.append(trf("{n} 个源文件不在硬盘上了", n=len(res.missing)))
        if res.failed:
            extra.append(trf("{n} 个拷不进去", n=len(res.failed)))
        if extra:
            text += i18n.join_text("", ["（", i18n.join_text("，", extra), "）"])
        return text, bool(res.failed)

    def _materialize_done(self, payload: dict) -> None:
        """后台拷贝结束：报结果，并在有文件落盘时重扫一次已有目录。

        收藏目录只是导出目的地，**不自动进音乐 / 图片目录清单**（T151）：
        只有用户自己把它加进清单后，重扫才会把新副本带进播放列表 / 图片墙。
        """
        self._materialize_thread = None
        notes = list(getattr(self, "_materialize_notes", []) or [])
        self._materialize_notes = []
        # 第一轮"从收藏里去掉了几份"（T107）：用户亲手点的决定，回执里要说一句，
        # 否则他下次打开「我的收藏」发现少了两首，不知道是谁动的
        dup_notes = list(getattr(self, "_source_dup_notes", []) or [])
        self._source_dup_notes = []
        parts: list[str] = []
        failed = False
        touched = 0
        for which in ("music", "image"):
            res = payload.get(which)
            if res is None:
                continue
            text, bad = self._materialize_receipt(which, res)
            failed = failed or bad
            touched += res.touched
            if text:
                parts.append(text)
        if payload.get("error"):
            parts.append(trf("拷贝出错：{error}", error=payload["error"]))
            failed = True
        if payload.get("cancelled"):
            # 关窗口时被打断：已经拷好的那些**留着**（它们是副本，删掉更糟）
            parts.append(tr("（这次拷贝提前停了：已经拷好的文件都留着）"))
        parts.extend(notes)
        parts.extend(dup_notes)
        text = i18n.join_text(" · ", [part for part in parts if part])
        # 拷贝完会顺手重扫一次，而重扫结束时 `_library_ready()` 要往状态行写
        # "音乐 N 首 · 图片 N 张…" —— 回执先记下来，让它留在那句话**前面**：
        # 否则用户看到的就是"结果闪一下、随即被扫描摘要顶掉"（他报的现象，T103）。
        self._status_after_scan = (text, failed) if text else ("", False)
        if touched:
            # 先起重扫再写回执：`reload_library()` 自己会往状态栏写一句"正在检查…"，
            # 反过来写就把回执当场抹掉了
            self.reload_library()
        if not text:
            return
        if failed:
            # 有文件没拷成 = 文件安全类的事，红条 + 钉住（不变量 6）
            self.show_notice(text)
            self.set_status(text, seconds=0)
        else:
            self.set_status(text, seconds=self._status_seconds())

    def open_tagfix(self) -> None:

        """打开乱码标签修复窗口。

        模态对话框：处理完（或直接关掉）才回得到主界面，避免一边改文件一边播。
        真正写过文件（或回退过）后发 changed，这里顺手重扫一遍曲库把新标签读进来。
        """
        paths = [track.path for track in self.playlist.tracks]
        if not paths:
            QMessageBox.information(self, tr("没有曲目"), tr("播放列表是空的，先添加音乐目录吧。"))
            return
        dialog = TagFixDialog(paths, self)
        dialog.changed.connect(self.reload_library)
        dialog.exec()

    def open_settings(self, *_, page: str = "") -> bool:
        """打开设置窗口（`page="favorites"` 时直接停在「收藏目录」页，T100）。

        只有**音乐 / 图片目录清单**变了才重扫曲库：改个「移动目录」、换个配色、
        调一下切换间隔跟扫描一点关系都没有，却原来每次保存都整库重扫一遍，
        左下角还会冒出一句「音乐 3624 首 · 图片 64345 张 · 已跳过 440 个…」
        —— 用户的原话是"这个跟扫描音频没关系吧"（T48）。

        `*_` 是给 `clicked` / `triggered` 传进来的那个 bool 用的（点了设置按钮 /
        菜单项都会带一个 `checked`），别让它撞上关键字参数。
        返回是否点了「保存」（物化收藏用它判断"配好没有"）。
        """
        before = self._dir_signature()
        before_rows = self._compare_rows
        before_extended = self._extended_audio_enabled()
        # `on_rescan` 让「刷新设备」真的重新枚举 PortAudio —— 只再列一次设备表是
        # 刷不出刚连上的蓝牙音箱的（T77）。
        # `favorites` 只给设置窗口**数**"这些目录里有多少条收藏"（T109）。
        dialog = SettingsDialog(
            self.cfg, self, on_rescan=self.engine.refresh_devices, page=page,
            favorites=self.favorites,
            ffmpeg_running=self._ffmpeg_job_running(),
            ffmpeg_message=self._ffmpeg_message,
            on_ffmpeg_update=lambda: self._start_ffmpeg_install(force=True),
            on_ffmpeg_cancel=self._cancel_ffmpeg_install,
        )
        self._settings_dialog = dialog
        try:
            accepted = dialog.exec() == QDialog.Accepted
        finally:
            self._settings_dialog = None
        if accepted:
            self._flush_config()
        self._apply_settings()
        if accepted and (dialog.unfavorited[0] or dialog.unfavorited[1]):
            # 用户在保存框里选「移出并取消这些收藏」：行尾的 ♥、图片墙那颗心、
            # 两个「只…收藏」视图都要**当场**跟着变，别等下一次重扫（切视图从不重扫盘，T86 / T94）。
            self._apply_favorites_views()
            if dialog.unfavorited[0]:
                # 歌曲真的少了：重建播放列表（`keep_current=True`，正在播的那首若不在
                # 新集合里由 `_drop_orphan_playback()` 接着放下一首 / 停干净，T94）。
                self._rebuild_music_view()
        if accepted and self._compare_rows != before_rows:
            # 用户刚把「对比条数」从 6 改到 10（或反过来）：屏幕上那一列的行数当场变了，
            # 但"为什么没排满"只有他自己知道 —— 曲目不够时补一句（不变量 6 的例外，T69 / T106）。
            # 只在**这个值真的变了**时写，别的保存动作一个字都不写（T51）。
            self._compare_short_receipt()
        extended_changed = self._extended_audio_enabled() != before_extended
        downloading = self._ffmpeg_job is not None and self._ffmpeg_job.isRunning()
        if accepted and extended_changed:
            # FFmpeg 已经就绪（之前开关关着）：这次重扫完直接报统计；
            # 还在下载则由 `_ffmpeg_install_done()` 装好后设 pending 再重扫。
            self._extended_audio_stats_pending = bool(
                self._extended_audio_enabled() and not downloading
            )
        if accepted and (self._dir_signature() != before or (extended_changed and not downloading)):
            # 回执要先记、再起重扫：`_library_ready()` 会把状态行整句改写成
            # 「音乐 N 首 · 图片 N 张…」，先写就被当场顶掉（T103 / T109）。
            self._favorite_scope_receipt(dialog, after_scan=True)
            self.reload_library()
        elif accepted:
            self._favorite_scope_receipt(dialog, after_scan=False)
        return accepted

    def _favorite_scope_receipt(self, dialog, *, after_scan: bool) -> None:
        """说清这次保存把收藏动了什么（T109）：去掉几条 / 几条暂时不显示 / 写不进去。

        三种回执，都是"用户看不见原因的结果"，所以必须说：

        * 真的取消了 → 「已从收藏里去掉 N 首歌、M 张图（硬盘上的文件都还在原处）」；
        * 选了"收藏留着" → 「N 个目录已移出清单：其中 … 暂时不显示（记录保留，加回目录就回来）」；
        * 写 `favorites.json` 失败 → 红条 + `seconds=0` 钉住（文件安全类回执，不变量 32）。

        `after_scan=True` 时先记进 `_status_after_scan`，由 `_library_ready()` 摆在扫描摘要
        最前面 —— 目录清单变了就一定会重扫，直接写会被摘要顶掉（T103）。
        """
        tracks, images = dialog.unfavorited
        kept_tracks, kept_images = dialog.kept_out_of_scope
        error = dialog.fav_error
        if error:
            msg = trf(
                "收藏清单写不进去：{error}（硬盘上的文件都还在，这次的收藏改动没能保存）",
                error=error,
            )
            side = "music" if tracks else "image"
            self.show_notice(msg, side=side, seconds=0)
            self.set_status(msg, seconds=0)
            return

        def _body(t: int, i: int) -> str:
            bits = []
            if t:
                bits.append(trf("{count} 首歌", count=t))
            if i:
                bits.append(trf("{count} 张图", count=i))
            return i18n.join_text("、", bits)

        text = ""
        if tracks or images:
            text = trf(
                "已从收藏里去掉 {body}（硬盘上的文件都还在原处）",
                body=_body(tracks, images),
            )
        elif kept_tracks or kept_images:
            text = trf(
                "{dirs} 个目录已移出清单：其中 {body} 收藏暂时不显示（收藏记录保留，把目录加回清单就回来）",
                dirs=dialog.dropped_dirs,
                body=_body(kept_tracks, kept_images),
            )
        if not text:
            return
        if after_scan:
            self._status_after_scan = (text, False)
        else:
            self.set_status(text)

    def open_recycle_bin(self) -> bool:
        """打开**系统**回收站（标题栏那颗垃圾桶图标，T80）。

        为什么只做"打开那个窗口"、不自己做一套回收站：删歌 / 删图本来就都是
        `recycle.remove_file()` 送进系统回收站的，还原这件事**系统已经做完了**；
        我们只需要把入口给出来。自己再记一份账（谁删的、备份放哪）只会多一份
        会跟真实磁盘状态对不上的名单。

        打不开（无头环境 / 非 Windows / Shell 拒绝）时返回 False 并在状态栏
        说一句 —— 按钮点了没反应是最容易让人以为程序坏了的表现。
        """
        if recycle.open_bin():
            return True
        if not headless():
            self.set_status(
                tr("打不开系统回收站：可以用资源管理器左侧的「回收站」"),
                seconds=self._status_seconds(),
            )
        return False

    def _dir_signature(self) -> tuple:
        """目录清单的指纹（哪一类 / 路径 / 是否勾选），用来判断保存设置后要不要重扫。"""
        return tuple(
            (which, os.path.normcase(os.path.abspath(entry["path"])), bool(entry.get("enabled", True)))
            for which in ("music", "image")
            for entry in self.cfg.entries(which)
        )

    # ------------------------------------------------------------ 拖目录进来
    def _drop_rect(self, side: str) -> QRect:
        """左半 / 右半在**窗口坐标**里的矩形（拖放高亮和命中判断都按它算）。"""
        widget = self._left_widget if side == "music" else self.slideshow
        try:
            top_left = widget.mapTo(self, QPoint(0, 0))
            return QRect(top_left, widget.size())
        except RuntimeError:        # 控件已经被销毁（关闭过程中的极端情况）
            return QRect()

    def _drop_side_at(self, pos: QPoint) -> str:
        """鼠标落在左半 → music，右半 → image。

        为什么要分左右：同一个动作（拖一个文件夹进来）有两种含义，回执里必须写清
        加到了哪一类目录，否则用户分不清"我刚拖的是音乐还是图片"（不变量 12 同理）。
        """
        music = self._drop_rect("music")
        if music.isNull():
            return "music"
        return "music" if pos.x() <= music.center().x() else "image"

    def _style_drop_hint(self) -> None:
        """拖放高亮框的样式（每次显示时现算，换主题后不会有残留的旧色）。"""
        hint = self._drop_hint
        if hint is None:
            return
        hint.setStyleSheet(
            "QLabel#dropHint {"
            f" background: {theme.BG}; border: 2px dashed {theme.LINE};"
            f" border-radius: 12px; color: {theme.TEXT};"
            f" font-size: {typography.FONT_DROP_HINT_PX}px; }}"
        )

    def _show_drop_hint(self, side: str, blocked: bool = False) -> None:
        if self._drop_hint is None:
            self._drop_hint = QLabel(self)
            self._drop_hint.setObjectName("dropHint")
            self._drop_hint.setAlignment(Qt.AlignCenter)
            self._drop_hint.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            self._drop_hint.setVisible(False)
        self._drop_side = side
        self._drop_blocked = blocked
        if blocked:
            # 拖的是整个磁盘（E:\）：先说清"这个不收"，别等松手才回一句（T67）
            text = tr("不支持整个磁盘：请拖它里面的某个文件夹")
        else:
            text = tr("松手：加为音乐目录") if side == "music" else tr("松手：加为图片目录")
        self._drop_hint.setText(text)
        self._style_drop_hint()
        rect = self._drop_rect(side)
        if not rect.isNull():
            self._drop_hint.setGeometry(rect)
        self._drop_hint.setVisible(True)
        self._drop_hint.raise_()

    def _hide_drop_hint(self) -> None:
        self._drop_side = ""
        self._drop_blocked = False
        if self._drop_hint is not None:
            self._drop_hint.setVisible(False)

    def _dropped_dir_roots(self, mime) -> bool:  # noqa: ANN001
        """拖进来的东西**全是**盘符根（`E:/`）→ 提示框直接写"不支持"（T67）。"""
        paths = self._dropped_dirs(mime)
        return bool(paths) and all(dirs.is_drive_root(p) for p in paths)

    def _dropped_dirs(self, mime) -> list[str]:  # noqa: ANN001
        """从拖放数据里挑出**目录**（文件一律忽略：播放列表只认目录，见 README 已知限制）。"""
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

    def add_dirs_from_drop(self, paths: list[str], side: str = "music") -> str:
        """把拖进来的目录加进「音乐目录 / 图片目录」，返回给用户看的一句回执。

        * 判定全部交给 `dirs.plan_add()`（纯函数；设置窗口里「添加目录…」走的是同一套）：
          已在清单里 → 跳过；落在某个已有目录内部 → 跳过并说明父目录；包含已有子目录 →
          这里**直接合并**（拖拽本身就是"我就要上面这个目录"的明确动作，再弹一个模态
          确认框会把整个拖放流程卡住）。
        * **先扫一遍再决定加不加**（`DroppedDirScan` 后台线程）：一个可播放文件都没有的
          目录不加 —— 免得 config.json 里堆一堆永远扫不出东西的目录；扫完弹一个
          「扫描结果」对话框，把每个目录有多少个说清楚（和设置窗口「添加目录…」之后
          那个弹窗一致）。原来只写一句"正在重新扫描…"就没下文，用户不知道结果。
        * 这类回执写**左下角状态栏**，不占顶部红条：红字是"删掉了什么"的语气，
          加目录 / 扫描属于消息类（用户提的）。
        * 真有目录加进去才重扫，重扫走 `set_tracks(keep_current=True)`：
          **正在播的那首不受影响**，音频流也不会重建。
        """
        side = side if side in ("music", "image") else "music"
        label = tr("音乐目录") if side == "music" else tr("图片目录")
        existing = self.cfg.paths(side)
        added: list[str] = []
        dupes: list[str] = []
        nested: list[str] = []
        roots: list[str] = []
        for path in paths or []:
            try:
                clean = dirs.clean(path)
            except (OSError, ValueError):
                continue
            if not os.path.isdir(clean):
                continue
            plan = dirs.plan_add(existing, clean, confirm_merge=True)
            if plan.action == dirs.ACTION_ADDED:
                existing = plan.dirs
                added.append(plan.added or clean)
            elif plan.action == dirs.ACTION_DUPLICATE:
                dupes.append(clean)
            elif plan.action == dirs.ACTION_DRIVE_ROOT:
                # 整个磁盘（E:\）：扫一遍既慢又没意义，明确拒绝并告诉他拖里面的子目录（T67）
                roots.append(clean)
            else:
                nested.append(plan.parent or clean)
        if not added and not dupes and not nested and not roots:
            return ""

        parts: list[str] = []
        if roots:
            parts.append(
                trf("不支持整个磁盘：{paths}（请拖它里面的某个文件夹）",
                    paths=i18n.join_text("、", roots[:2]))
            )
        if dupes:
            parts.append(trf("{n} 个已在清单里（跳过）", n=len(dupes)))
        if nested:
            parts.append(trf("{n} 个已被上级目录包含（跳过）", n=len(nested)))
        note = i18n.join_text("；", parts)
        if not added:
            # 什么都没加：只是一句"为什么没加"，写完自己收起，不占顶部红条
            self.set_status(note)
            return note
        if self._drop_scan_thread is not None and self._drop_scan_thread.isRunning():
            self.set_status(tr("上一次检查还在进行中，等它扫完再拖…"))
            return ""
        self._drop_scan_side = side
        self._drop_scan_note = note
        text = trf("正在检查 {n} 个{label}的内容…", n=len(added), label=label)
        # seconds=0：扫描期间这句话必须留在那儿（扫完由 _drop_scan_done 换成结果）
        self.set_status(text, seconds=0)
        extra = (
            ffmpeg_support.extended_audio_exts()
            if (side == "music" and self._extended_audio_enabled())
            else ()
        )
        thread = DroppedDirScan(added, side, self, extra_audio_exts=extra)
        thread.done.connect(self._drop_scan_done)
        self._drop_scan_thread = thread
        thread.start()
        return text

    def _drop_scan_done(self, results) -> None:  # noqa: ANN001
        """拖入目录扫完了：空的跳过、有内容的加入清单，再用对话框把结果说清楚。"""
        self._drop_scan_thread = None
        side = self._drop_scan_side or "music"
        note = self._drop_scan_note
        self._drop_scan_side = ""
        self._drop_scan_note = ""
        summary, keep = drop_scan_summary(results, side)
        if side == "music":
            pseudo = type("Scan", (), {
                "unsupported": [
                    path
                    for _p, result in (results or []) if result is not None
                    for path in (getattr(result, "unsupported", None) or [])
                ],
            })()
            extra_hint = self._extended_audio_hint(pseudo)
            if extra_hint:
                summary += "\n" + extra_hint
        if note:
            summary = note + "\n" + summary
        label = tr("音乐目录") if side == "music" else tr("图片目录")

        # 扫描期间清单可能又被改过（用户手快又拖了一个）：**按现在的清单重判一遍**
        existing = self.cfg.paths(side)
        applied: list[str] = []
        total = 0
        scan_counts = {
            str(path): (int(getattr(result, "count", 0) or 0) if result is not None else 0)
            for path, result in (results or [])
        }
        for path in keep:
            plan = dirs.plan_add(existing, path, confirm_merge=True)
            if plan.ok:
                existing = plan.dirs
                applied.append(plan.added or path)
                # 按**拖进来的那个目录**记数：合并成父目录时 plan.added 变了，counts 里没它
                total += scan_counts.get(str(path), 0)

        if applied:
            kind = tr("音乐") if side == "music" else tr("图片")
            self.cfg.set_paths(side, existing)
            self._save_config_soon()
            self.set_status(
                trf("已加入 {n} 个{label}（共 {count} 个{kind}），正在刷新…",
                    n=len(applied), label=label, count=total, kind=kind)
            )
            self.reload_library()
        else:
            kind = tr("音乐") if side == "music" else tr("图片")
            self.set_status(
                trf("这些目录里没有可播放的{kind}，一个都没加（清单没动）", kind=kind)
            )
        # 弹窗放在最后：它是模态的，上面那些"配置落盘 + 重扫"必须已经安排好了
        if not headless():
            QMessageBox.information(self, tr("扫描结果"), summary)

    def dragEnterEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        """只接受"拖文件夹进来"，文件 / 文本一律不接（不接时鼠标显示禁止图标）。"""
        if self._dropped_dirs(event.mimeData()):
            event.acceptProposedAction()
            self._show_drop_hint(
                self._drop_side_at(event.position().toPoint()),
                blocked=self._dropped_dir_roots(event.mimeData()),
            )
            return
        self._hide_drop_hint()
        event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if not self._dropped_dirs(event.mimeData()):
            event.ignore()
            return
        side = self._drop_side_at(event.position().toPoint())
        blocked = self._dropped_dir_roots(event.mimeData())
        if (
            side != self._drop_side
            or blocked != self._drop_blocked
            or (self._drop_hint is not None and self._drop_hint.isHidden())
        ):
            self._show_drop_hint(side, blocked=blocked)
        event.acceptProposedAction()

    def dragLeaveEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        self._hide_drop_hint()
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        """松手：按落点（左半 / 右半）决定加进音乐目录还是图片目录。"""
        paths = self._dropped_dirs(event.mimeData())
        side = self._drop_side_at(event.position().toPoint())
        self._hide_drop_hint()
        if not paths:
            event.ignore()
            return
        if self.add_dirs_from_drop(paths, side):
            event.acceptProposedAction()
        else:
            event.ignore()

    # ------------------------------------------------------------ 长音频
    def _apply_long_audio_limit(self) -> None:
        """按配置算单曲时长上限，并写进引擎（内存预算与分钟数取小）。

        为什么不是写死"3 小时"：内存占用 = 时长 × 采样率 × 4 字节，
        3 小时 44.1 kHz 立体声就是 1.86 GB —— 用户要的其实是"别把机器吃爆"，
        而不是某个整数小时。所以两个旋钮都给：分钟数（直观）与内存上限（真实约束）。
        """
        try:
            minutes = clamp_number(
                self.cfg.get("max_track_minutes", self.LONG_MINUTES),
                low=TRACK_MINUTES_MIN,
                high=TRACK_MINUTES_MAX,
                fallback=self.LONG_MINUTES,
            )
        except (TypeError, ValueError):
            minutes = float(self.LONG_MINUTES)
        try:
            budget_mb = clamp_number(
                self.cfg.get("max_track_memory_mb", self.LONG_MEMORY_MB),
                low=TRACK_MEMORY_MIN,
                high=TRACK_MEMORY_MAX,
                fallback=self.LONG_MEMORY_MB,
            )
        except (TypeError, ValueError):
            budget_mb = float(self.LONG_MEMORY_MB)
        limit = min(
            max(0.0, minutes) * 60.0,
            engine.seconds_for_bytes(budget_mb),
        )
        self._long_limit = engine.set_max_seconds(limit)
        self._long_warn = self._long_limit * engine.WARN_RATIO

    def _long_hint_text(self, seconds: float) -> str:
        """「长音频 · 62 分钟 · 约占 660 MB」——数字全部按当前采样率现算。"""
        minutes = int(round(max(0.0, seconds) / 60.0))
        mb = engine.pcm_bytes(seconds, 44100) / (1024.0 * 1024.0)
        return trf("长音频 · {n} 分钟 · 约占 {mb} MB", n=minutes, mb=f"{mb:.0f}")

    def _sync_long_hint(self) -> None:
        """超过预警线（当前上限的一半）就在标题旁标一句，换歌 / 停下即消失。

        注意这是**预警**，不是拦截：用户想听 1 小时的有声书完全可以，
        只是让他知道内存被谁占着（避免"怎么越用越卡"的困惑）。
        """
        seconds = float(getattr(self.engine, "duration", 0.0) or 0.0)
        warn = float(getattr(self, "_long_warn", 0.0) or 0.0)
        hint = getattr(self, "long_hint", None)
        if hint is None:
            return
        if seconds <= 0.0 or warn <= 0.0 or seconds < warn:
            self._long_seconds = 0.0
            if not hint.isHidden():
                hint.setText("")
                hint.setVisible(False)
            return
        self._long_seconds = seconds
        text = self._long_hint_text(seconds)
        if hint.text() != text:
            hint.setText(text)
        if hint.isHidden():
            hint.setVisible(True)

    def _on_too_long(self, data: dict) -> None:
        """某个文件超过单曲上限：红字说明 + **自动跳下一首**（不弹模态框）。

        以前这里是 `QMessageBox.warning`：一个 4 小时的文件就把播放流程卡在
        模态框上，用户不点确定程序就停在"载入中"。改成非模态回执之后，
        曲库里混进几个超长文件也不会打断听歌，而且提示会一直留着说明原因。
        """
        seconds = float(data.get("seconds") or 0.0)
        limit = float(data.get("limit") or self._long_limit)
        rate = int(data.get("rate") or 44100)
        mb = engine.pcm_bytes(seconds, rate) / (1024.0 * 1024.0)
        text = trf(
            "这首歌 {dur} 分钟，超过单曲上限 {lim} 分钟（约占内存 {mb} MB），已跳到下一首；"
            "上限可在「设置 → 播放与显示」里调大",
            dur=int(round(seconds / 60.0)),
            lim=int(round(limit / 60.0)),
            mb=f"{mb:.0f}",
        )
        # 顺序要紧：先跳下一首，再写回执。`play_index()` 末尾会 `_refresh_status()`
        # 把状态栏收回空，先写就被它抹掉了（红字必须留在那儿说明原因）。
        self._skip_unplayable()
        self.set_status(text, seconds=0)
        self.show_notice(text, side="music")


    def _skip_unplayable(self) -> None:
        """放不了的文件自动跳过；连续跳太多次就停手（整目录都坏时别刷屏）。"""
        if not len(self.playlist):
            return
        self._skip_streak = int(getattr(self, "_skip_streak", 0)) + 1
        if self._skip_streak > self.SKIP_STREAK_MAX:
            self._skip_streak = 0
            return
        index = self.playlist.next_index(auto=True)
        if index is None:
            return
        self.play_index(index, autoplay=True, manual=False)

    # ------------------------------------------------------------ 曲库
    def _status_seconds(self) -> float:
        """左下角回执停留多久（秒），来自配置 `status_seconds`。

        范围 5~`STATUS_SECONDS_MAX`（60 秒）：**不给 0** —— 用户设成"常驻"就再也
        收不回去，而这行本来就是"说完就走"的回执（要钉住的是出错类，由程序自己
        用 `set_status(..., seconds=0)` 做，不受配置影响，T68）。
        写错（负数 / 非数字 / 过大）一律夹回这个区间，免得手改 config.json
        写个 99999 让提示永远收不回去。
        """
        return clamp_number(
            self.cfg.get("status_seconds", STATUS_SECONDS),
            low=STATUS_SECONDS_MIN,
            high=STATUS_SECONDS_MAX,
            fallback=STATUS_SECONDS,
        )

    def set_status(self, text: str, seconds: float | None = None) -> None:
        """更新左下角状态栏。

        `seconds` 给定时表示这是一条**临时消息**：到点后整行收起（T48）。
        不传 = 用设置里那项「状态栏提示停留时间」（默认 10 秒，范围 6~60）；
        传 0 = **这条别自动消失**（出错类提示用，例如"删除失败 · 文件还在硬盘上"）。

        用这个方法写的状态被视为“用户/事件明确要留下的信息”（扫描进度、出错…），
        后面引擎状态变化不会去覆盖它；自动生成的播放状态走 _set_auto_status（见下）。

        传空串 = 没有消息：这一行**整个收起**（连那一行高度一起还回去），
        而不是留一行空白（T48）。长句由 `StatusLine` 折成最多两行（T110），
        两行时左列下半区会少两行高，`StatusLine` 的高度变化会经 `_schedule_fit()` 重算账。
        """
        self.status_label.setText(text)
        # T173：`tr()` / `trf()` 返回的字符串记着中文模板和参数，换语言时可以按新语言
        # 重拼（`_retranslate_status()`）；普通字符串（外部错误原文、测试直接传的字面量）
        # 没有这份记录，`_status_source` 就是 None。
        self._status_source = text if isinstance(text, i18n.Rebuildable) else None
        self._lyrics_status_key = None      # 任何新状态消息都顶掉“识别进度”标记
        self._status_auto = False
        self._status_kind = "message"
        self._status_pinned = False
        self._show_status_row(bool(text.strip()))
        timer = getattr(self, "_status_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(self._refresh_status)
            self._status_timer = timer
        timer.stop()
        if seconds is None:
            seconds = self._status_seconds()
        # 空串没有任何意义去排队：收起就是收起，别留一个到点才响的定时器
        if text.strip() and seconds and seconds > 0:
            timer.start(int(seconds * 1000))
        elif text.strip():
            # seconds=0：钉住（出错 / 文件安全类）。歌词进度绝不许把它冲掉（不变量 6）。
            self._status_pinned = True

    def _set_auto_status(self, text: str) -> None:
        """写一条"自动生成"的状态（播放状态变化 / 清空），允许被后续变化随时覆盖。"""
        self.set_status(text)
        self._status_auto = True
        self._status_kind = "auto"
        self._status_pinned = False

    def _show_status_row(self, show: bool) -> None:
        """显示 / 收起左下角那行回执。

        收起（不是留一行空白）是用户提的：那行平时什么都没有，"没人会在意"。
        没有消息时把它连同高度一起还给界面，左列底部那行操作说明就能贴到窗口底部、
        和图片墙的按钮排在一水平线上，播放列表和说明之间也不再挤（T48）。
        有消息（扫描进度 / 出错 / 删除回执）时才冒出来，说完再收回去。
        """
        if show == (not self.status_label.isHidden()):
            return
        self.status_label.setVisible(show)
        # 这一行显隐会改变左下半区的高度：对比模式的高度账要重算一次，
        # 否则对比波形会压到播放列表标题上（T23）。
        self._schedule_fit()

    def _refresh_status(self) -> None:
        """把状态栏收回到"没有消息"的空状态（临时消息到点、或换歌时调用）。

        播放状态本身**不再写进状态栏**：曲名 / 完整路径常驻左上角标题，
        播还是停在看播放键的 ▶ ⏸ 就行。这一行只留给"用户做了一件事之后收到的回执"
        （删了哪首、移到哪、扫描到第几个文件、出错了…），说完就清空。

        歌词识别还在跑时例外：临时消息到点后这里把**歌词汇总**接回来
        （用户要求“别的操作临时占用，过后歌词进度再优先显示”）；
        没有歌词任务时仍是原来的清空行为（不变量 6）。

        仍然走 `_set_auto_status`：清空本身是"自动生成的状态"，所以后续的
        扫描进度 / 删除提示照样能写进来，而它在播放状态再变一次时会被重新清一次
        （不变量 6）。
        """
        if self._lyrics_work_active():
            summary = self._lyrics_status_summary()
            if summary:
                self._show_lyrics_status_text(summary)
                return
        self._set_auto_status("")

    def _retranslate_status(self) -> None:
        """换语言后把左下角那条还挂着的回执换成新语言（T173）。

        回执是「当时拼好的字符串」。`tr()` / `trf()` 现在返回的 `Translated` 记着
        中文模板和参数，所以能按新语言重拼；拼不回来的照既有规矩处理：

        * 自动状态（`_status_auto`）：有字才 `_refresh_status()` 收回，空串什么都不写
          （T51 的老规矩）；有歌词任务时顺带把歌词汇总按新语言接回来；
        * 歌词实时汇总（`_status_kind == "lyrics"`）：按当前任务重拼，没任务就收起；
        * 普通回执：只改标签文字，**不碰 `_status_timer`**（剩余停留时间照旧），也不改
          `_status_kind` / `_status_pinned` / `_lyrics_status_key`；
        * 没有可重拼记录的临时回执：和顶部提示条一样是「当时那句话」，直接收起，免得
          中英文混挂在屏幕上；
        * `seconds=0` 钉住的错误（「文件还在硬盘上」）：**绝不能让它消失** —— 能重拼就
          重拼，拼不回来只能保留原文（唯一允许留旧语言的情况）。
        """
        if self._status_auto:
            if self.status_label.text().strip():
                self._refresh_status()
            return
        if getattr(self, "_status_kind", "") == "lyrics":
            self._refresh_lyrics_status()
            return
        text = self.status_label.text()
        if not text.strip():
            return
        source = getattr(self, "_status_source", None)
        if isinstance(source, i18n.Rebuildable):
            new = source.render()
            if new and new != text:
                self.status_label.setText(new)
            return
        if getattr(self, "_status_pinned", False):
            return
        self._refresh_status()

    def _extended_audio_enabled(self) -> bool:
        return bool(self.cfg.get("extended_audio_enabled", False))

    def _sync_extended_audio(self) -> None:
        """扩展音频格式开关：同步引擎开关；打开且 FFmpeg 不在就自动开始下载。"""
        enabled = self._extended_audio_enabled()
        self.engine.set_extended_decoding(enabled)
        job = self._ffmpeg_job
        if not enabled:
            if job is not None and job.isRunning():
                job.requestInterruption()
            return
        if ffmpeg_support.ready():
            return
        if job is not None and job.isRunning():
            return
        # 无头环境（自动化测试）绝不去联网下载；真实界面里才自动装。
        if headless():
            return
        self._start_ffmpeg_install()

    def _ffmpeg_job_running(self) -> bool:
        job = self._ffmpeg_job
        return job is not None and job.isRunning()

    def _sync_ffmpeg_dialog(self) -> None:
        """把 FFmpeg 下载进度 / 失败原因同步给正开着的设置窗口。"""
        dialog = getattr(self, "_settings_dialog", None)
        if dialog is None or not hasattr(dialog, "set_ffmpeg_running"):
            return
        try:
            dialog.set_ffmpeg_running(self._ffmpeg_job_running(), self._ffmpeg_message)
        except Exception:                   # noqa: BLE001 - 窗口已在关闭 / 是测试替身
            pass

    def _cancel_ffmpeg_install(self) -> None:
        """用户点了设置里的「取消下载」：只请求中断，收尾仍走 `_ffmpeg_install_done`。"""
        job = self._ffmpeg_job
        if job is not None and job.isRunning():
            job.requestInterruption()
            self._ffmpeg_message = tr("正在取消下载 FFmpeg…")
            self._sync_ffmpeg_dialog()

    def _start_ffmpeg_install(self, *, force: bool = False) -> None:
        if self._ffmpeg_job_running():
            return
        self._ffmpeg_force = bool(force)
        self._ffmpeg_message = (
            tr("正在重新下载并校验 FFmpeg…") if force
            else tr("正在下载 FFmpeg（扩展音频格式）…")
        )
        self._ffmpeg_job = FfmpegInstallJob(self, force=bool(force))
        self._ffmpeg_job.progress.connect(self._ffmpeg_install_progress)
        self._ffmpeg_job.done.connect(self._ffmpeg_install_done)
        self.set_status(self._ffmpeg_message, seconds=0)
        self._ffmpeg_job.start()
        # 必须 start() 之后才同步：`_ffmpeg_job_running()` 看的是 isRunning()，
        # 在 start 之前推状态会先把设置窗口的「下载中」按钮状态抹回「更新」。
        self._sync_ffmpeg_dialog()

    def _ffmpeg_install_progress(self, got: int, total: int) -> None:
        if not self._extended_audio_enabled():
            return
        if total > 0:
            pct = max(0, min(100, int(got * 100 / total)))
            text = trf("正在下载 FFmpeg（扩展音频格式）并校验：{pct}%", pct=pct)
        else:
            mb = got / (1024 * 1024)
            text = trf("正在下载 FFmpeg（扩展音频格式）并校验：{mb:.0f} MB", mb=mb)
        self._ffmpeg_message = text
        self.set_status(text, seconds=0)
        self._sync_ffmpeg_dialog()

    def _ffmpeg_install_done(self, ok: bool, error: str) -> None:
        self._ffmpeg_job = None
        force = self._ffmpeg_force
        self._ffmpeg_force = False
        if ok:
            self._ffmpeg_message = tr("FFmpeg 已就绪（SHA-256 与版本号校验通过）")
            self._sync_ffmpeg_dialog()
            if not self._extended_audio_enabled():
                return
            self._extended_audio_ready_notice = True
            self._extended_audio_stats_pending = True
            text = (
                tr("FFmpeg 已更新并通过校验：现在可以扫描并播放 m4a / aac / wma / ape 等格式，"
                   "正在重新扫描…")
                if force else
                tr("FFmpeg 已安装：现在可以扫描并播放 m4a / aac / wma / ape 等格式，正在重新扫描…")
            )
            self.set_status(text, seconds=self._status_seconds())
            self.reload_library()
            return
        if error == "cancelled":
            self._ffmpeg_message = tr("已取消下载 FFmpeg（扩展音频格式）")
            self._sync_ffmpeg_dialog()
            if not self._extended_audio_enabled():
                return
            self.set_status(self._ffmpeg_message, seconds=self._status_seconds())
            return
        message = trf(
            "FFmpeg 下载 / 校验 / 安装失败：{error} · 如果之前已装好，现有组件保持不变；"
            "可在 设置 →「播放与显示」点「重新下载 / 更新 FFmpeg…」重试（保存设置时也会再试一次）",
            error=error or tr("未知错误"),
        )
        self._ffmpeg_message = message
        self._sync_ffmpeg_dialog()
        if not self._extended_audio_enabled():
            return
        self.show_notice(message, side="music")
        self.set_status(message, seconds=0)

    def _extended_audio_hint(self, scan) -> str:  # noqa: ANN001
        """不支持的音频里如果有 m4a / aac / wma / ape 等，提示打开扩展格式。"""
        if scan is None or not getattr(scan, "unsupported", None):
            return ""
        hit = [p for p in scan.unsupported
               if os.path.splitext(p)[1].lower() in ffmpeg_support.EXTENDED_AUDIO_EXTS]
        if not hit:
            return ""
        if self._extended_audio_enabled() and ffmpeg_support.ready():
            return ""
        if self._extended_audio_enabled():
            return tr("扩展音频格式已开启，FFmpeg 还在准备 / 下载；装好后会自动重新扫描")
        return tr(
            "其中 m4a / aac / wma / ape 等可在设置 →「播放与显示」打开"
            "「启用扩展音频格式」：首次会自动下载 FFmpeg，之后就能扫描并播放"
        )

    def _extended_audio_stats_text(self, paths) -> str:
        """FFmpeg 装好 / 开关打开后重扫时给用户的统计（纯文案，不弹框）。"""
        counts = ffmpeg_support.extended_counts(paths)
        total = sum(counts.values())
        if total <= 0:
            return tr("扩展音频格式已启用：当前音乐目录里没有 m4a / aac / wma 等扩展格式的文件")
        sep = "、" if i18n.language() == i18n.ZH else ", "
        detail = sep.join(
            f"{ext.lstrip('.').upper()} {count}"
            for ext, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        )
        return trf(
            "扩展音频格式已启用：现在支持 {total} 个之前无法识别的扩展格式音频（{detail}）",
            total=total, detail=detail,
        )

    def _extended_audio_tip(self, scan) -> str:  # noqa: ANN001
        """扫到当前不支持的扩展音频文件时，友好提醒一次去设置里打开开关。

        只在非无头环境弹一次 `QMessageBox`（同一次运行里不再反复打扰）；
        返回那句提示文案，调用方仍可把它拼进扫描摘要。
        """
        hint = self._extended_audio_hint(scan)
        if not hint:
            return ""
        if not self._extended_audio_enabled() and not self._extended_audio_tip_shown:
            self._extended_audio_tip_shown = True
            if not headless():
                QMessageBox.information(self, tr("扩展音频格式"), hint)
        return hint

    def reload_library(self) -> None:
        """重新扫描全部音乐 / 图片目录。

        这个动作会做三件事（不论是启动时自动调用，还是用户点“重新扫描”/F5）：
        1. 检查配置里的目录是否还在：**连不上的只报告，不替用户删**（T60）；
        2. 重新递归扫描，文件有增有减都会反映到播放列表和图片清单；
        3. 扫描完更新计数并落盘配置。
        """
        if self._scan_thread is not None and self._scan_thread.isRunning():
            self.set_status(tr("上一次扫描还在进行中…"))
            return
        music = self.cfg.entries("music")
        images = self.cfg.entries("image")
        self.set_status(tr("正在检查目录并重新扫描…"))
        thread = LibraryScan(
            music, images, extended_audio=self._extended_audio_enabled()
        )
        thread.progress.connect(self.set_status)
        thread.done.connect(self._library_ready)
        self._scan_thread = thread
        thread.start()

    def _missing_dirs(self, missing: dict | None = None) -> dict[str, list[str]]:
        """配置里"现在连不上"的目录（音乐 / 图片分开列），**只报告、不删除**。

        两条纪律（T60）：
        ① 以前扫描完就 `remove_paths` 写回 config.json —— 拔了 U 盘 / 网络盘没连上
           （或者只是把目录改了个名），再插回来说明还得重新添加一遍，而用户
           分不清这是"我删的"还是"程序删的"。现在清单**原样保留**，
           要不要删由用户在设置里点「移除所选」。
        ② 只数**勾选的**目录：取消勾选的目录本来就不扫，磁盘上在不在没有意义。
        """
        if missing is not None:
            return {
                "music": list((missing or {}).get("music") or []),
                "image": list((missing or {}).get("image") or []),
            }
        result: dict[str, list[str]] = {"music": [], "image": []}
        for which in ("music", "image"):
            for entry in self.cfg.entries(which):
                if entry.get("enabled", True) and not os.path.isdir(entry["path"]):
                    result[which].append(entry["path"])
        return result

    # ------------------------------------------------------------ 目录体检
    @staticmethod
    def _health_signature(gone: dict[str, list[str]]) -> tuple:
        """"哪些目录连不上"的指纹：只要这个元组没变，就不必重扫（T66）。"""
        return (
            tuple(sorted(os.path.normcase(p) for p in (gone.get("music") or []))),
            tuple(sorted(os.path.normcase(p) for p in (gone.get("image") or []))),
        )

    def _check_dir_health(self) -> None:
        """每 2 秒看一眼勾选的目录还在不在；集合一变就记一笔"该重扫了"（T66）。

        为什么不能在拔盘那一刻靠别的手段发现：程序不会收到"盘拔了"的通知，
        唯一的信号就是"下一次碰这个路径时它不在了"。不主动查的结果就是
        列表里挂着一批按不动的歌、图片墙还在演已经不存在的照片（用户提的）。
        **只报告、绝不替用户删条目**（T60 的老规矩：插回来说明还得重新添加一遍）。
        """
        if not (self.cfg.entries("music") or self.cfg.entries("image")):
            return
        sig = self._health_signature(self._missing_dirs())
        prev = self._health_sig
        self._health_sig = sig
        if prev is None or sig == prev:
            return
        self._health_pending = True

    def _stash_playback(self) -> None:
        """记下"刚才在听哪首、放到第几秒"（体检自动重扫之前调用，T67）。

        只在**确实有曲目载入**的时候记：盘插回来那一次重扫发生时引擎已经空了，
        这时如果照样覆盖，就把拔出那一刻记下的曲目和位置抹掉了 ——
        用户报的正是"插回盘，图片自己回来了，音乐却停在那儿"。
        """
        path = self.engine.path
        if not path:
            return
        self._resume_playback = {
            "path": path,
            "position": float(self.engine.position or 0.0),
            "playing": bool(self.engine.is_playing),
        }

    def _resume_after_replug(self, gone: dict[str, list[str]]) -> str:
        """体检重扫完之后，把上次在听的那首接回来（T67）。

        三条界限：① 已经有歌载入 / 正在放 → 不抢（用户的当前操作优先）；
        ② 那首还没回到曲库 → 留着这条记录，等下一次重扫；
        ③ 目录都连得上、那首却不在曲库里 → 说明它真的不在这套目录里了，
        把记录丢掉，免得以后某次重扫偶然撞上同名文件就自己出声。
        """
        stash = self._resume_playback
        if not stash:
            return ""
        if self.playlist.current is not None or self.engine.path:
            return ""
        index = self.playlist.index_of(stash.get("path") or "")
        if index is None:
            if not (gone.get("music") or gone.get("image")):
                self._resume_playback = None
            return ""
        self._resume_playback = None
        position = max(0.0, float(stash.get("position") or 0.0))
        playing = bool(stash.get("playing"))
        self.play_index(index, autoplay=playing, manual=False, position=position)
        if not playing or position < 1.0:
            return ""
        track = self.playlist.tracks[index]
        return trf(
            "已接着上次的位置继续播放：{title}（{time}）",
            title=track.title,
            time=format_time(position),
        )

    def _maybe_health_rescan(self) -> None:
        """体检发现目录变了才重扫：正在扫就等它扫完，两次之间至少隔 `HEALTH_RESCAN_GAP`。"""
        if not self._health_pending:
            return
        if self._scan_thread is not None and self._scan_thread.isRunning():
            return
        now = time.monotonic()
        if now - self._last_health_rescan < self.HEALTH_RESCAN_GAP:
            return
        self._health_pending = False
        self._last_health_rescan = now
        # 拔出盘之前先把"在听什么 / 到哪儿了"记下来，插回来才能接着放（T67）
        self._stash_playback()
        self._auto_rescan = True
        self.reload_library()

    def _clear_music_error(self) -> None:
        """撤掉上一条"播放出错"的红条（歌又能放了 / 目录又连上了）。

        用户提过：拔盘时报的红字，把盘插回来按 F5、歌也回来了，
        那条红字还挂在那儿不走 —— 红字是"某一刻发生过什么"，
        事情已经过去了就得撤。
        """
        shown = self._error_shown
        self._error_shown = None
        if shown and self.notice.text == shown:
            self.notice.hide_now()

    def _nothing_to_play_hint(self, gone: dict[str, list[str]]) -> str:
        """左上角歌名下面那行：曲库空了 / 原来那首没了的时候该写什么。

        与「当前曲目已从硬盘删除」区分开：那是用户刚删了一首，这里是一整批都读不到
        （U 盘拔了 / 网络盘掉线 / 目录改名）。说清"怎么恢复"比只说"没在播放"有用。
        列表里还有别的歌时不能写"已经没有可播放的曲目"—— 那是错的，得让用户去点一首。
        """
        if self.playlist.tracks:
            return tr("刚才那首已经不在了：在播放列表里点一首继续播放")
        if gone.get("music"):
            return tr("音乐目录现在连不上：插回盘 / 连上网络盘后按 F5 重扫")
        if self.cfg.entries("music"):
            return tr("这些音乐目录里已经没有可播放的曲目了：按 F5 重扫或检查目录")
        return tr("还没有添加音乐目录：把音乐文件夹拖到窗口左半边，或点右上角 ⚙ 添加")

    def _dir_health_text(self, gone: dict[str, list[str]]) -> str:
        """"目录连不上"那句话：点名到目录（最多两个），并说清清单没被删、怎么恢复。"""
        paths = list(gone.get("music") or []) + list(gone.get("image") or [])
        if not paths:
            return ""
        names = "、".join(os.path.basename(p) or p for p in paths[:2])
        if len(paths) > 2:
            names += trf(" 等 {count} 个", count=len(paths))
        return trf("目录连不上：{names}（清单已保留，连上后按 F5 重扫）", names=names)

    def _library_ready(self, payload: dict) -> None:
        self._scan_thread = None
        # 「物化收藏」的回执（T103）：这次重扫是它顺带起的，写完扫描摘要要把回执
        # 摆在最前面 —— 用户要看到的是"拷了几首"，不是"音乐 15679 首"。
        pending, pinned = self._status_after_scan
        self._status_after_scan = ("", False)
        if payload.get("error"):
            self.set_status(trf("扫描出错：{error}", error=payload["error"]), seconds=0)
            return
        gone = self._missing_dirs(payload.get("missing"))
        # 这次扫的时候磁盘是什么状况，记下来当体检基线：否则下一轮体检会把
        # "刚扫完的这个状态"当成一次变化，白白再扫一遍（T66）。
        self._health_sig = self._health_signature(gone)
        tracks = payload.get("tracks") or []
        # 重扫发现有些曲目从磁盘上没了（文件被手工删除，而它所在目录还在）：
        # 这些曲目的歌词任务 / 记录 / 歌词文件都要清掉。整个目录连不上（拔盘 / 网络盘）
        # 不算 —— 那种时候父目录本身就不在，歌词留着等盘插回来（同 T60 / T66 的边界）。
        new_keys = {self._lyrics_key(track.path) for track in tracks}
        for old in list(self._all_tracks):
            old_path = str(getattr(old, "path", "") or "")
            if not old_path or self._lyrics_key(old_path) in new_keys:
                continue
            parent = os.path.dirname(os.path.abspath(old_path))
            if parent and os.path.isdir(parent) and not os.path.isfile(old_path):
                self._purge_lyrics_for_deleted_track(old_path)
        # 全集单独留一份：播放列表里放的可能是它的子集（「我的收藏」视图，T86），
        # 切视图要能立刻换回来，不能靠重扫一遍磁盘。
        self._all_tracks = list(tracks)
        self._all_tracks_ready = True     # "扫过一遍，就是这些"（可能就是 0 首，T66）
        self.playlist.set_tracks(self._music_tracks())
        # 菜单里的歌单首数跟着曲库走：重扫后目录移出 / 取消勾选 / 文件消失都要
        # 立刻反映到「播放歌单 ▾」，不能还挂着旧首数（T156）。
        self._push_playlists()
        if tracks:
            # 目录又连上了 / 歌又回来了：上一条"读不到文件"的红字到此为止（T66）
            self._clear_music_error()
        # 扫完之后"没有正在播放的曲目"了（整批歌都在拔掉的 U 盘上 / 目录被移走 / 曲库空了）：
        # 左上角的歌名、完整路径、整曲波形全是上一轮留下的，列表却已经 0 首 ——
        # 用户看到的是"歌还在、只是没声音"，其实文件根本读不到（T64）。
        if self.playlist.current is None and (
            self.engine.path or self._shown_peaks is not None or self._sub_full
        ):
            self._clear_now_playing(self._nothing_to_play_hint(gone))
        # 盘插回来了、上次在听的那首也扫到了：接着刚才的位置继续放（T67）。
        # 放在清空之后：拔出时的清理已经把标题 / 波形收掉了，这里才轮到"接回来"。
        resume_note = self._resume_after_replug(gone)
        self.playlist_panel.set_empty_hint(self._empty_hint_text())
        self.playlist_panel.set_favorite_paths(self.favorites.track_paths())
        self._refresh_lyric_status()
        self.playlist_panel.refresh()
        self._refresh_preview()
        # 重扫之后当前曲目的歌词可能变了（旁边新放了 .lrc / 文件刚连上盘）：重取一次
        self._sync_lyrics()
        image_files = payload.get("image_files") or []
        start_image = "" if self._restored else str(self.cfg.get("last_image", "") or "")
        # 体检自动起的重扫（拔盘 / 插回）：用户正在看的那张图还在就接着看，
        # 别因为"目录又连上了"就把眼前这张换成随机一张（T66）。
        current_image = self.slideshow.current_path
        if self._auto_rescan and current_image:
            start_image = current_image
        self._auto_rescan = False
        self.slideshow.set_images(image_files, start_path=start_image)
        # 收藏 / 备注清单推进图片墙：顺序必须是"先给全量、再套过滤"，否则「只看收藏 /
        # 只看备注」开着的时候 set_images 会把这一轮又按旧清单算一遍（T86 / T140）。
        self.slideshow.set_favorites(self.favorites.image_paths())
        self.slideshow.set_notes(self.notes.paths())
        # 重扫之后清单是新的了：那条"图片已经不在硬盘上"的提示到此为止
        # （目录要么已被移除、要么文件又回来了）。按原文比对，别顺手清掉
        # 用户刚做出来的删图 / 移动提示（T50）。
        if self._image_missing_text and self.image_notice.text == self._image_missing_text:
            self.image_notice.hide_now()
        self._image_missing_text = ""
        self._sync_image_controls()
        restore_note = ""
        if not self._restored:
            self._restored = True
            # 已经由"插回盘接着放"接上了（T67）就别再拿 config 里的 last_track 覆盖它
            if self.playlist.current is None:
                restore_note = self._restore_last_track()

        parts = [trf("音乐 {count} 首", count=len(tracks))] if tracks else [tr("没有找到可播放的音乐")]
        if image_files:
            parts.append(trf("图片 {count} 张", count=len(image_files)))
        if not self.cfg.entries("music") and not self.cfg.entries("image"):
            parts = [tr("还没有添加目录：点右上角 ⚙ 打开设置")]
        elif not any(e.get("enabled") for e in self.cfg.entries("music") + self.cfg.entries("image")):
            parts.append(tr("目录都被取消勾选了，去设置里勾上要用的目录"))
        health = self._dir_health_text(gone)
        if health:
            parts.append(health)
        if restore_note:
            parts.append(restore_note)
        if resume_note:
            parts.append(resume_note)
        counts = (len(tracks), len(image_files))
        if self._last_counts is not None and counts != self._last_counts:
            parts.append(
                trf("上次 {tracks} 首 / {images} 张",
                    tracks=self._last_counts[0], images=self._last_counts[1])
            )
        self._last_counts = counts
        scan = payload.get("music_scan")
        if scan is not None and scan.unsupported:
            parts.append(
                trf("已跳过 {count} 个不支持的音频（{summary}）",
                    count=len(scan.unsupported), summary=scan.unsupported_summary(3))
            )
            extra_hint = self._extended_audio_tip(scan)
            if extra_hint:
                parts.append(extra_hint)
        # FFmpeg 刚装好 / 开关刚打开之后的那次重扫：把「多识别了多少扩展格式文件」
        # 摆到摘要最前面，并（非无头环境）弹一次结果框 —— 用户要知道勾这个选项
        # 到底帮他认出了多少原本不能放的文件（用户点名要的统计）。
        stats_note = ""
        if self._extended_audio_stats_pending:
            if self._extended_audio_enabled() and ffmpeg_support.ready():
                self._extended_audio_stats_pending = False
                stats_note = self._extended_audio_stats_text(
                    [getattr(t, "path", "") for t in tracks]
                )
                parts.insert(0, stats_note)
                # 报告过就记下来：以后启动不再重复弹（用户主动关掉再打开仍会再报一次）。
                self.cfg.set("extended_audio_stats_seen", True)
                self._save_config_soon()
            elif not self._extended_audio_enabled():
                self._extended_audio_stats_pending = False
        image_scan = payload.get("image_scan")
        if image_scan is not None and image_scan.unsupported:
            parts.append(trf("已跳过 {count} 个不支持的图片", count=len(image_scan.unsupported)))
        # 目标目录可能被删/拔盘：按最新情况决定还显不显示移动按钮
        self._sync_move_button()
        if self.cfg.get("move_enabled") and not self._move_dir():
            parts.append(tr("「移动文件」的目标目录不可用，移动按钮已停用"))
        # 「对比」条数跟屏幕上的行数对不上时也一起说清（比如「我的收藏」里只有 5 首、
        # 设置里是 6 条）：启动时这一步没人看得见"为什么少一条"（T69 / T106）。
        compare_hint = self._compare_short_text()
        if compare_hint:
            parts.append(compare_hint)
        if pending:
            parts.insert(0, pending)
        text = i18n.join_text(" · ", parts)
        if pinned:
            self.set_status(text, seconds=0)      # 有文件没拷成：钉住，别让它自己消失
        else:
            self.set_status(text)
        if stats_note and not headless():
            QMessageBox.information(self, tr("扩展音频格式"), stats_note)

    # ------------------------------------------------------------ 删除文件
    def _forget_removed_tracks(self, paths) -> None:
        """批量删除后的收藏 / 自建歌单 / 曲库全集清理（只改记录，不重建当前列表）。"""
        paths = [str(p) for p in (paths or []) if p]
        if not paths:
            return
        keys = {fav_store.path_key(p) for p in paths}
        self._all_tracks = [
            t for t in self._all_tracks if fav_store.path_key(t.path) not in keys
        ]
        fav_changed = False
        for path in paths:
            if self.favorites.remove_track(path):
                fav_changed = True
        if fav_changed:
            self._save_favorites()
            self.playlist_panel.set_favorite_paths(self.favorites.track_paths())
        pl_changed = False
        for path in paths:
            if self.user_playlists.remove_track_everywhere(path):
                pl_changed = True
        if pl_changed:
            self._save_user_playlists()
            self._push_playlists()

    @staticmethod
    def _batch_delete_summary(trash: int, deleted: int, missing: int) -> str:
        """批量删除成功部分的回执句子（回收站 / 物理删除要分开说）。"""
        parts: list[str] = []
        if trash and not deleted:
            parts.append(trf(
                "已把所选的 {count} 首歌曲移入系统回收站（需要时可以从回收站还原）",
                count=trash,
            ))
        elif deleted and not trash:
            parts.append(trf("已从硬盘物理删除所选的 {count} 首歌曲", count=deleted))
        elif trash and deleted:
            parts.append(trf(
                "已删除所选的 {count} 首歌曲（{trash} 首移入回收站，{physical} 首从硬盘物理删除）",
                count=trash + deleted,
                trash=trash,
                physical=deleted,
            ))
        if missing:
            parts.append(trf(
                "{count} 个文件本来就不在了，已从播放列表移除",
                count=missing,
            ))
        return i18n.join_text("；", parts)

    def _show_delete_tracks_result(
        self,
        trash: int,
        deleted: int,
        missing: int,
        failures: list[tuple[str, str]],
        *,
        current_removed: bool,
        next_title: str,
        left: int,
    ) -> None:
        """把批量删除的结果写进顶部提示与状态栏（一次回执；失败钉住）。"""
        suffix = ""
        if current_removed:
            if next_title:
                suffix = trf(" · 接着播放 {title}", title=next_title)
            elif left == 0:
                suffix = tr(" · 播放列表已经空了")
            else:
                suffix = tr(" · 后面没有曲目了，播放已停止")
        summary = self._batch_delete_summary(trash, deleted, missing)
        if failures:
            detail = i18n.join_text(
                "、",
                [
                    trf("{name}（{reason}）", name=name, reason=reason)
                    for name, reason in failures
                ],
            )
            if summary:
                message = trf(
                    "批量删除：{ok}；但有 {failed} 首没删成：{detail} · 没删成的文件还在硬盘上",
                    ok=summary,
                    failed=len(failures),
                    detail=detail,
                )
            else:
                message = trf("删除失败：{detail} · 文件还在硬盘上", detail=detail)
            message += suffix
            self.show_notice(message, seconds=0)
            self.set_status(message, seconds=0)
        else:
            message = summary + suffix
            self.show_notice(message)
            self.set_status(message, seconds=self._delete_status_seconds)

    def delete_tracks(self, indices, *, confirm: bool = True) -> bool:
        """右键「删除所选 N 首」：把选中的曲目一起移入系统回收站（一次回执）。

        不逐首调用 `delete_track()`：那个方法每删一首就重建列表、重写一次配置、
        闪一条状态栏；批量时必须先收齐索引，再逐个删文件，最后统一刷新一次界面。
        顺序上非当前曲目先删、正在播放的那首最后删 —— 这样 `_next_path_after()` 看到的
        是没有被选中曲目的列表，不会把「接下来要放」算到另一首也要删的歌上面。
        失败的文件留在列表里并钉住提示；本来就不在硬盘上的文件只从列表移除并计数。
        """
        picked = self._batch_track_indices(indices)
        if not picked:
            return False
        paths = [self.playlist.tracks[i].path for i in picked]
        if confirm and not headless():
            answer = QMessageBox.question(
                self,
                tr("删除所选歌曲"),
                trf(
                    "确定要删除所选的 {count} 首歌曲吗？\n"
                    "文件会移入系统回收站（需要时可以从回收站还原）；"
                    "只有回收站不可用时会从硬盘物理删除。",
                    count=len(paths),
                ),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return False

        current = self.playlist.current
        current_path = str(getattr(current, "path", "") or "") if current is not None else ""
        current_key = fav_store.path_key(current_path) if current_path else ""
        current_selected = None
        if current_key:
            current_selected = next(
                (p for p in paths if fav_store.path_key(p) == current_key), None
            )
        if current_selected is None:
            current_selected = next((p for p in paths if self._engine_on(p)), None)
        current_selected_key = (
            fav_store.path_key(current_selected) if current_selected else ""
        )
        non_current = [
            p for p in paths if fav_store.path_key(p) != current_selected_key
        ]

        removed_paths: list[str] = []
        failures: list[tuple[str, str]] = []
        trash = deleted = missing = 0

        for path in non_current:
            idx = self.playlist.index_of(path)
            if idx is None:
                continue
            name = os.path.basename(path) or path
            if not os.path.isfile(path):
                self._purge_lyrics_for_deleted_track(path)
                self.playlist.remove(idx)
                removed_paths.append(path)
                missing += 1
                continue
            try:
                mode = remove_file(path)
            except OSError as exc:
                failures.append((name, exc.strerror or str(exc)))
                continue
            self._purge_lyrics_for_deleted_track(path)
            self.playlist.remove(idx)
            removed_paths.append(path)
            if mode == TRASH:
                trash += 1
            else:
                deleted += 1

        current_removed = False
        current_next_path: str | None = None
        current_removed_index = -1
        if current_selected:
            idx = self.playlist.index_of(current_selected)
            if idx is not None:
                current_removed_index = idx
                current_next_path = self._next_path_after(idx)
                has_next = (
                    bool(current_next_path)
                    and self.playlist.index_of(current_next_path) is not None
                )
                name = os.path.basename(current_selected) or current_selected
                if not os.path.isfile(current_selected):
                    self._purge_lyrics_for_deleted_track(current_selected)
                    if not has_next:
                        self._stop_current()
                    self.playlist.remove(idx)
                    removed_paths.append(current_selected)
                    missing += 1
                    current_removed = True
                else:
                    try:
                        mode = remove_file(current_selected)
                    except OSError as exc:
                        failures.append((name, exc.strerror or str(exc)))
                    else:
                        self._purge_lyrics_for_deleted_track(current_selected)
                        if not has_next:
                            self._stop_current()
                        self.playlist.remove(idx)
                        removed_paths.append(current_selected)
                        if mode == TRASH:
                            trash += 1
                        else:
                            deleted += 1
                        current_removed = True

        left = len(self.playlist.tracks)
        if removed_paths:
            self._forget_removed_tracks(removed_paths)
            self.playlist_panel.set_empty_hint(self._empty_hint_text())
            self.playlist_panel.refresh()
            self._refresh_lyric_status()
            self._refresh_preview()
            self._schedule_fit()
            if self._last_counts is not None:
                self._last_counts = (left, self._last_counts[1])
            self._save_config_soon()

        next_title = ""
        if current_removed:
            target = self.playlist.index_of(current_next_path) if current_next_path else None
            if target is not None:
                self.play_index(target, autoplay=True, manual=False)
                next_title = self.playlist.tracks[target].title
            elif left:
                self.playlist_panel.select_index(
                    current_removed_index if current_removed_index < left else left - 1
                )

        self._show_delete_tracks_result(
            trash,
            deleted,
            missing,
            failures,
            current_removed=current_removed,
            next_title=next_title,
            left=left,
        )
        if self.lyrics.last_error:
            self._lyrics_index_save_error()
        return bool(removed_paths)

    def delete_track(self, index: int) -> None:
        """把某首曲目从硬盘上删除（移入系统回收站），并把界面/播放列表同步刷新。

        由播放列表行尾的「删除」按钮触发（PlaylistPanel.deleteRequested）。
        （Delete 键不再删曲目，也不删任何文件：删东西必须是一次看得见后果的点按。）
        回收站不可用时才退回物理删除 —— 提示文案会如实说明文件去了哪儿。
        """
        if not (0 <= index < len(self.playlist)):
            return
        track = self.playlist.tracks[index]
        path = track.path
        name = os.path.basename(path) or path
        was_current = self.playlist.current_index == index or self._engine_on(path)
        # 删的正是当前这首：先按播放模式算好“接下来该放哪首”，删完直接接着放
        next_path = self._next_path_after(index) if was_current else None

        if not os.path.isfile(path):
            # 文件已经被删了：正在识别 / 排队 / 等待倒计时的任务全部停掉，
            # 分析过的歌词记录与歌词文件（含手改副本、原版）也一起清掉。
            self._purge_lyrics_for_deleted_track(path)
            self._drop_track(index, was_current, next_path)
            self._refresh_lyric_status()
            self.show_notice(trf("文件已经不在了，已从播放列表移除：{name}", name=name))
            self.set_status(self._delete_status(name, was_current), seconds=self._delete_status_seconds)
            return

        try:
            mode = remove_file(path)
        except OSError as exc:
            reason = exc.strerror or str(exc)
            message = trf("删除失败：{name}（{reason}）· 文件还在硬盘上", name=name, reason=reason)
            self.show_notice(message)
            self.set_status(message, seconds=0)     # 失败信息不自动消失
            return

        # 歌被删了（进回收站 / 物理删除）：这首曲目的歌词任务立刻停掉，对照表记录与
        # 歌词文件（程序生成 / 收集的 + 用户 edit 的副本）一起清干净。
        self._purge_lyrics_for_deleted_track(path)
        next_track = self._drop_track(index, was_current, next_path)
        self._refresh_lyric_status()
        extra = ""
        if was_current:
            if next_track is not None:
                extra = "\n" + trf("（已被移走，接着播放：{title}）", title=next_track.title)
            else:
                extra = "\n" + tr("（已被移走，列表里没有下一首了）")
        if mode == TRASH:
            self.show_notice(
                trf("已移入系统回收站：{name}（需要时可以从回收站还原）\n{path}", name=name, path=path)
                + extra
            )
        else:
            self.show_notice(trf("已从硬盘物理删除：{name}\n{path}", name=name, path=path) + extra)
        self.set_status(
            self._delete_status(name, was_current, mode), seconds=self._delete_status_seconds
        )

    def _delete_status(self, name: str, was_current: bool, mode: str = DELETE) -> str:
        """删除后状态栏那句话：删的是当前曲目时，写清“接着放了哪首”。

        进回收站和物理删除要分开说：前者还能还原，后者不能，措辞不能混。
        """
        left = len(self.playlist.tracks)
        verb = tr("已移入回收站") if mode == TRASH else tr("已从硬盘删除")
        if not was_current:
            return trf("{verb} {name} · 列表剩余 {left} 首", verb=verb, name=name, left=left)
        playing = self.engine.path and self.playlist.current
        if left == 0:
            return trf("{verb} {name} · 播放列表已经空了", verb=verb, name=name)
        if playing:
            return trf(
                "{verb} {name} · 接着播放 {title}",
                verb=verb,
                name=name,
                title=self.playlist.current.title,
            )
        return trf("{verb} {name} · 后面没有曲目了，播放已停止", verb=verb, name=name)

    def _next_path_after(self, index: int) -> str | None:
        """按当前播放模式算出“删掉 index 这首之后自动接哪首”的路径。

        必须在真正删除之前调用：这时索引还是旧的，模式语义（顺序/循环/随机/单曲）才准。
        """
        playlist = self.playlist
        if not (0 <= index < len(playlist.tracks)) or len(playlist.tracks) <= 1:
            return None
        playlist.current_index = index          # 让“下一首”从被删的这首算起
        nxt = playlist.next_index(auto=True)    # 相当于“这首放完了该放什么”
        if nxt is None or nxt == index:
            # 单曲循环/单曲播放/顺序播放到末尾：退化成用户按“下一首”的语义
            nxt = playlist.next_index(auto=False)
        if nxt is None or nxt == index or not (0 <= nxt < len(playlist.tracks)):
            return None
        return playlist.tracks[nxt].path

    def _drop_track(
        self, index: int, was_current: bool, next_path: str | None = None
    ) -> Track | None:
        """文件和播放列表条目都要摘掉时调用（硬盘删除 / 移出监控目录都走这里）。

        如果摘掉的是正在播放 / 暂停中的那一首，会把 next_path（按播放模式算好的
        下一首）直接接着自动播放，返回这首曲目；没有可放的曲目时返回 None。
        """
        has_next = bool(next_path) and self.playlist.index_of(next_path) is not None
        # 先记下这首歌的路径：删掉 / 移出曲库之后它**不该再留在收藏里**（T86）——
        # 用户的原话是"如果之前将其加入 Favorite，后来又在正常播放时将其删除，
        # 那么在 Favorite 里的这条记录也应该被删除"。留着的后果是「只看收藏」里
        # 挂着一首按不动的歌，导出 m3u 也会带上一个不存在的文件。
        removed_path = self.playlist.tracks[index].path if 0 <= index < len(self.playlist.tracks) else ""
        if was_current and not has_next:
            # 只有“后面确实没有歌了”才真的停掉播放器；有下一首时交给随后的
            # play_index -> engine.load() 正常切歌（整曲在内存里，删文件不影响正在播的音频流）
            self._stop_current()
        self.playlist.remove(index)
        self.playlist_panel.refresh()
        if removed_path:
            self._forget_track_favorite(removed_path)
        left = len(self.playlist.tracks)
        if self._last_counts is not None:
            self._last_counts = (left, self._last_counts[1])
        self._save_config_soon()

        target = self.playlist.index_of(next_path) if next_path else None
        if target is not None:
            self.play_index(target, autoplay=True, manual=False)
            return self.playlist.tracks[target]

        if left:
            self.playlist_panel.select_index(index if index < left else left - 1)
        return None

    def _engine_on(self, path: str) -> bool:
        """播放器当前载入的是不是这个文件（大小写/相对路径都算同一个）。"""
        current = self.engine.path
        if not current:
            return False
        return os.path.normcase(os.path.abspath(current)) == os.path.normcase(os.path.abspath(path))

    def _stop_current(self) -> None:
        """彻底停掉当前曲目：文件已删除，再读它会报错。"""
        self._clear_now_playing(tr("当前曲目已从硬盘删除"))

    def _clear_now_playing(self, hint: str = "", *, stash: bool = True) -> None:
        """把"正在播放"那一路状态整个清空（标题 / 路径 / 整曲波形 / 对比第 1 条）。

        为什么要单独一个入口（T64）：曲目被删掉、或者整个目录连不上（U 盘拔了 /
        网络盘掉线 / 目录改名），播放列表已经空了，但左上角原来还挂着上次那首歌的歌名、
        完整路径，整曲波形还画着那份峰值 —— 用户看到的是"歌都没了，屏幕上还留着旧照片"。
        图片侧早就这样做了（清单空了就显示"还没有图片"），音乐侧必须一致。

        `stash=False` 用于"这首歌是被**取消收藏**请出列表"（T94）：那种情况不该记进
        "插回盘接着放"那条记录，否则以后某次重扫会把它顶回来。
        """
        # 清空之前先记一笔"刚才在听什么、放到哪儿"：拔盘时往往是先生成一条
        # 播放出错、再走到这里，引擎里那条路径已经被抹掉了。不在这儿记，
        # 插回盘之后就只剩"列表回来了、歌却停着"（T67）。
        if stash:
            self._stash_playback()
        try:
            self.engine.stop()
            self.engine.close()
        except Exception:  # pragma: no cover - 设备关闭失败也不该影响后续清理
            pass
        self.engine.path = None
        self.engine.error = None
        self.engine.peaks = None
        self.engine.peaks_ready = False
        self._shown_peaks = None
        self._skip_streak = 0
        self.waveform.set_peaks(None)
        # 动态波形（A 示波器 / B 频谱）也得跟着空：停止播放时它原来会把最后一帧
        # 一直画在屏幕上，列表已经 0 首了屏幕正中还立着一排频谱柱（用户提的：
        # "没有歌播放的话，应该没有这个竖条吧"）。`reset_data()` 把柱子和峰值清零，
        # 之后 `paintEvent` 走"没有曲目 → 等待播放"的空状态（T66）。
        self.viz.reset_data()
        self._set_title(tr("未在播放"))
        self._set_sub(hint)
        self._sync_long_hint()          # 「长音频 · N 分钟 · 约占 X MB」也不该留着
        self._apply_window_title()
        self._update_play_button()
        self._refresh_preview()         # 对比面板第 1 条跟着收起来
        # 没有正在播放的曲目了：歌词面板也不该还挂着上一首的词（T66 的同一套规矩）
        self._clear_lyrics_wait()
        if getattr(self, "lyrics_panel", None) is not None:
            self.lyrics_panel.set_lyrics(None)
            self._set_lyrics_wanted(False)

    # ------------------------------------------------------------ 打开所在目录
    def open_track_dir(self, index: int) -> str:
        """在资源管理器里打开某首曲目所在的目录（顺便选中这个文件），返回路径。

        为什么给这个入口：一个目录里常常整批都是不想要的东西，挨首点「删除」太慢；
        跳过去用资源管理器批量清理更省事；也可以在列表里多选后右键「删除所选…」，
        直接一次移入回收站（默认会先确认）。
        """
        if not (0 <= index < len(self.playlist)):
            return ""
        path = self.playlist.tracks[index].path
        folder = os.path.dirname(path) or path
        if reveal_in_explorer(path):
            self.set_status(trf("已在资源管理器里打开：{folder}", folder=folder),
                            seconds=self._delete_status_seconds)
            return path
        message = trf("打不开目录：{folder}（文件可能已经被移走或删掉了）", folder=folder)
        self.show_notice(message)
        self.set_status(message, seconds=0)
        return path

    def open_image_dir(self) -> str:
        """在资源管理器里打开图片墙上这张图所在的目录（顺便选中它），返回路径。"""
        path = self.slideshow.current_path
        if not path:
            self.set_status(tr("图片墙上没有正在显示的图片，没有可打开的目录"), seconds=NOTICE_SECONDS)
            return ""
        folder = os.path.dirname(path) or path
        if reveal_in_explorer(path):
            self.set_status(trf("已在资源管理器里打开：{folder}", folder=folder),
                            seconds=self._delete_status_seconds)
            return path
        message = trf("打不开图片所在目录：{folder}", folder=folder)
        self.show_notice(message, side="image")
        self.set_status(message, seconds=0)
        return path

    # ------------------------------------------------------------ 移动文件
    def move_track(self, index: int) -> None:
        """把某首曲目移到「移动文件」的目标目录（点列表行尾的 → 按钮触发）。

        和删除的区别：文件不会消失，只是换了个目录。移完之后要不要继续留在播放列表，
        取决于目标目录**在不在被监控的音乐目录里**：
        * 在：文件还是我们的音乐，只是路径变了 —— 直接更新这一条的路径（正在放的继续放）；
        * 不在：那它就不是我们要播放的了 —— 和删除一样从列表里摘掉，并按播放模式接下一首。
        """
        if not (0 <= index < len(self.playlist)):
            return
        dest = self._move_dir()
        if not dest:
            message = tr("移动失败：还没设置可用的目标目录（设置 → 音乐目录 → 移动文件）")
            self.show_notice(message)
            self.set_status(message, seconds=0)
            return

        track = self.playlist.tracks[index]
        path = track.path
        name = os.path.basename(path) or path
        if self.engine.is_loading and not self.engine.is_loaded and self._engine_on(path):
            # 解码线程还占着这个文件：Windows 下这时改名/移动会失败，先等一下
            message = trf("正在载入 {name}，等它开始播放后再移动", name=name)
            self.show_notice(message)
            self.set_status(message)
            return
        was_current = self.playlist.current_index == index or self._engine_on(path)
        # 移的正是当前这首且移出监控范围：「接下来放哪首」必须按移动前的索引算
        next_path = self._next_path_after(index) if was_current else None

        result = move_file(path, dest)
        if not result.ok:
            message = trf("移动失败：{name}（{error}）· 文件还在原处", name=name, error=result.error)
            self.show_notice(message)
            self.set_status(message, seconds=0)
            return

        new_path = result.new_path
        # 歌词记录跟着歌走（T113）：镜像文件一起搬到新路径下，旧路径不留孤儿 .lrc
        self.lyrics.rename(path, new_path)
        self._lyrics_index_save_error()
        self._refresh_lyric_status()      # 路径键变了，行尾状态图标也要跟着换到新键上
        # 顺手搬过去的歌词 / 封面：一句话如实说明（没搬成的也说明，别让用户以为丢了）
        side = self._companion_text(result)
        if self._in_library(new_path):
            # 目标目录还在监控范围内：列表里照旧有这首，只把路径换掉
            track.path = new_path
            # 收藏 / 曲库全集里记的都是路径：文件搬了，那两处也得跟着换（T86），
            # 否则「只看收藏」里这首歌会凭空消失、导出 m3u 会指向不存在的文件。
            self._rename_track_favorite(path, new_path)
            old_key = fav_store.path_key(path)
            for i, item in enumerate(self._all_tracks):
                if fav_store.path_key(item.path) == old_key:
                    self._all_tracks[i] = track
                    break
            if was_current:
                if self._engine_on(path):
                    self.engine.path = new_path     # 已解码进内存，播放不会中断
                if self.playlist.current_index == index:
                    self.cfg.set("last_track", new_path)
                # 左上角那行完整路径必须立刻换成新路径（T78）：文件已经搬到新目录了，
                # 标题里还写着旧路径，用户会以为"程序没跟上"，非得切一次歌才恢复。
                self._set_title(track.title)
                self._set_sub(new_path)
                self._apply_window_title()
                # 「对比」第 1 条也带着这首的目录，跟着换（其它行不受影响）
                self._refresh_preview()
            self.playlist_panel.refresh()
            self.playlist_panel.select_index(index)
            # 路径换了 = 歌词记录换了键（`rename` 已经把镜像搬过去）：这里只刷新画面
            self._sync_lyrics()
            self._save_config_soon()
            self.show_notice(
                trf("已移动到：{path}{side}", path=new_path,
                    side=("\n" + side) if side else "")
            )
            self.set_status(
                trf("已移动 {name} · 目标目录还在音乐目录里，列表保留", name=name)
                + (f" · {side}" if side else ""),
                seconds=self._move_status_seconds,
            )
            return

        next_track = self._drop_track(index, was_current, next_path)
        extra = ""
        if was_current:
            if next_track is not None:
                extra = "\n" + trf("（已从播放列表移除，接着播放：{title}）", title=next_track.title)
            else:
                extra = "\n" + tr("（已从播放列表移除，列表里没有下一首了）")
        else:
            extra = "\n" + tr("（目标目录不在音乐目录里，已从播放列表移除）")
        head = ("\n" + side) if side else ""
        self.show_notice(
            trf("已移动：{name}\n{new_path}{side}{extra}",
                name=name, new_path=new_path, side=head, extra=extra)
        )
        self.set_status(
            self._move_status(name, was_current) + (f" · {side}" if side else ""),
            seconds=self._move_status_seconds,
        )

    def move_tracks(self, indices, *, confirm: bool = True, target: str = "") -> bool:
        """右键「移动所选 N 首…」：先预检冲突，确认（默认否）后逐首复用单首移动。

        预检只用 `mover.plan_target()`（只读）：同名 / 已在目标目录 / 源文件不在的项整条
        不动并在最终回执里点名；能移的按原列表倒序调用 `move_track()`，复用单首的全部
        语义（附属文件跟随、歌词镜像改名、收藏 / 歌单路径更新、正在播放的那首接着放）。
        中途任何一首失败都只记进失败清单，已经移好的保留，失败的原文件仍在原处。
        """
        picked = self._batch_track_indices(indices)
        if not picked:
            return False
        dest = target or self._move_dir()
        if not dest:
            message = tr("移动失败：还没设置可用的目标目录（设置 → 音乐目录 → 移动文件）")
            self.show_notice(message)
            self.set_status(message, seconds=0)
            return False
        paths = [self.playlist.tracks[i].path for i in picked]
        failures: list[tuple[str, str]] = []
        valid: list[tuple[int, str, str]] = []
        for idx, path in zip(picked, paths):
            name = os.path.basename(path) or path
            if self.engine.is_loading and not self.engine.is_loaded and self._engine_on(path):
                failures.append((name, tr("正在载入，等它开始播放后再移动")))
                continue
            new_path, error = plan_target(path, dest)
            if error:
                failures.append((name, error))
            else:
                valid.append((idx, path, new_path))
        if not valid:
            detail = "；".join(f"{name}（{err}）" for name, err in failures[:3])
            message = trf("没有可以移动的歌曲：{detail}", detail=detail)
            self.show_notice(message)
            self.set_status(message, seconds=0)
            return False
        if confirm and not headless():
            lines = trf(
                "确定要把所选的 {count} 首歌曲移动到：{dest} 吗？\n"
                "目标目录里已有同名文件或正在载入的不会移动，原文件会保留在原处。",
                count=len(valid), dest=dest,
            )
            if failures:
                lines += "\n" + trf("有 {count} 首预检未通过，这次会跳过。", count=len(failures))
            answer = QMessageBox.question(
                self, tr("移动所选歌曲"), lines,
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return False

        moved: list[str] = []
        for _idx, path, new_path in sorted(valid, key=lambda item: item[0], reverse=True):
            idx = self.playlist.index_of(path)
            name = os.path.basename(path) or path
            if idx is None:
                failures.append((name, tr("已经不在当前列表里")))
                continue
            self.move_track(idx)
            if os.path.isfile(new_path):
                moved.append(name)
            else:
                failures.append((name, tr("移动失败（详情见上一条提示）")))

        if failures:
            failed_text = i18n.join_text(
                "；", [f"{name}（{err}）" for name, err in failures[:3]]
            )
            if len(failures) > 3:
                failed_text += trf(" 等 {count} 首", count=len(failures))
            message = trf(
                "已移动 {moved} 首到 {dest}；{failed} 首没有移动（原文件仍在原处）：{detail}",
                moved=len(moved), dest=dest, failed=len(failures), detail=failed_text,
            )
            self.show_notice(message)
            self.set_status(message, seconds=0)
            return bool(moved)
        text = trf("已移动所选的 {count} 首歌曲到：{dest}", count=len(moved), dest=dest)
        self.show_notice(text)
        self.set_status(text, seconds=self._move_status_seconds)
        return True

    def _companion_text(self, result) -> str:
        """移动时顺带搬的附属文件（歌词 / 封面）怎么说给用户听（没有就返回空串）。

        为什么要说：用户分目录整理时最在意的就是"歌词有没有跟着走"。
        没搬成的那几个更要说明白 —— 不吭声等于让用户以为它们也跟着走了。
        """
        parts: list[str] = []

        def names(items: list[str]) -> str:
            text = i18n.join_text("、", [os.path.basename(p) for p in items[:3]])
            if len(items) > 3:
                text += trf(" 等 {count} 个", count=len(items))
            return text

        if result.companions:
            parts.append(trf("连同 {names} 一起搬走", names=names(result.companions)))
        if result.skipped:
            parts.append(
                trf("{names} 没搬（目标目录里已有同名文件），还留在原目录",
                    names=names(result.skipped))
            )
        return i18n.join_text("；", parts)

    def _move_status(self, name: str, was_current: bool) -> str:
        """移出监控范围后状态栏那句话（和删除的措辞区分开）。"""
        left = len(self.playlist.tracks)
        if not was_current:
            return (
                trf("已移出 {name} · 已从列表移除，剩余 {left} 首", name=name, left=left)
                if left
                else trf("已移出 {name} · 播放列表已经空了", name=name)
            )
        if left == 0:
            return trf("已移出 {name} · 播放列表已经空了", name=name)
        playing = self.engine.path and self.playlist.current
        if playing:
            return trf("已移出 {name} · 接着播放 {title}", name=name, title=self.playlist.current.title)
        return trf("已移出 {name} · 后面没有曲目了，播放已停止", name=name)

    def _in_library(self, path: str) -> bool:
        """这个文件是不是还在被监控（勾选启用）的音乐目录里。"""
        return self._in_scope(path, "music")

    # ------------------------------------------------------------ 上次状态
    def _restore_last_track(self) -> str:
        """恢复上次退出时正在播放的曲目，并**自动接着放**（不用再点一次播放）。

        用户提的（T68）：重新打开程序就该从刚才断开的地方继续听，画面已经在自动
        轮播了，音乐却停在"载入好但暂停"的状态，还得自己点一下。三条规矩：
        ① 有断点就接断点；**断点记不住（0 / 被写坏）就从这首的头部开始放**；
        ② 上次停在结尾 `RESTORE_TAIL_GUARD` 秒内 → 也从头开始，否则一打开就跳下一首，
           用户看到的是"程序自己换了一首歌"；
        ③ 那首已经不在曲库里 → 什么都不放，只回一句说明。

        返回一句状态提示（没有需要恢复的内容时返回空串）。
        """
        path = str(self.cfg.get("last_track", "") or "")
        if not path or not self.playlist.tracks:
            return ""
        index = self.playlist.index_of(path)
        if index is None:
            active = self._active_playlist()
            if active is not None and any(
                fav_store.path_key(t.path) == fav_store.path_key(path)
                for t in self._all_tracks
            ):
                return trf("上次播放的曲目不在歌单「{name}」里：点「播放全部」就能看到它",
                           name=active["name"])
            if self._favorites_only and any(
                fav_store.path_key(t.path) == fav_store.path_key(path)
                for t in self._all_tracks
            ):
                # 歌还在，只是没收藏 + 「我的收藏」视图开着：别写"已经不在了"（T86）。
                # 按钮这时写的是「播放全部」（T90），提示语就直接点名那颗按钮 ——
                # 原来写「取消勾选「只听收藏」」，可从 T90 起它既不是勾选框、字也不是那四个字。
                return tr("上次播放的曲目不在收藏里：点「播放全部」就能看到它")
            return tr("上次播放的曲目已经不在了")
        try:
            position = max(0.0, float(self.cfg.get("last_position", 0.0) or 0.0))
        except (TypeError, ValueError):
            position = 0.0
        duration = float(self.playlist.tracks[index].duration or 0.0)
        # 上次停在结尾那几秒（或者已经越过结尾）就从头开始：不然一按播放立刻跳下一首，
        # 用户看到的像是"程序自己换了一首歌"。时长未知（0）时不做这个判断。
        at_tail = duration > 0 and position > max(0.0, duration - RESTORE_TAIL_GUARD)
        if at_tail:
            position = 0.0
        self.play_index(index, autoplay=True, position=position)
        track = self.playlist.tracks[index]
        if at_tail:
            return trf("上次这首已经放到结尾，这次从头播放：{title}", title=track.title)
        if position > 0.5:
            return trf(
                "已接着上次的位置继续播放：{title}（{time}）",
                title=track.title,
                time=format_time(position),
            )
        return trf("已从上次播放的曲目开头继续播放：{title}", title=track.title)

    def _capture_state(self) -> None:
        """把“下次启动要恢复的东西”写进内存里的配置（不落盘）。"""
        track = self.playlist.current
        path = track.path if track is not None else ""
        if not path and (self._favorites_only or self._active_playlist_id) and self.engine.path:
            # 「我的收藏」/ 歌单视图开着、正在听的这首却刚被取消收藏 / 切出视图：
            # `Playlist` 里已经没有它了，可音频还在放。别把 last_track 抹成空 ——
            # 下次启动就再也接不上这首了。路径以引擎为准（T86）。
            path = self.engine.path

        self.cfg.set("last_track", path)
        if track is None:
            self.cfg.set("last_position", 0.0)
        elif self.engine.is_loaded and self.engine.path == path:
            try:
                self.cfg.set("last_position", round(float(self.engine.position), 2))
            except Exception:  # pragma: no cover
                pass
        elif self.engine.path != path:
            # 已经换到别的曲目（比如正在播的那首被删掉）：进度从头开始，别把旧秒数带过去
            self.cfg.set("last_position", 0.0)
        # 载入中就先保留原来的进度；图片同理，当前没图时不覆盖
        image = self.slideshow.current_path
        if image:
            self.cfg.set("last_image", image)

    # ------------------------------------------------------------ 播放控制
    def _elide_path(self, text: str) -> str:
        """路径太长就省略中间：盘符/前几级目录和文件名都留着，一眼能认出是哪首。

        省略中间（ElideMiddle）而不是结尾：结尾是文件名，恰恰最需要看见。
        """
        room = max(200, self.sub_label.width() - 4)
        return QFontMetrics(self.sub_label.font()).elidedText(text, Qt.ElideMiddle, room)

    def _set_title(self, text: str) -> None:
        """设置左上角那行曲名（按当前宽度省略由 `ElidedLabel` 自己负责）。"""
        self._title_full = text or ""
        self.title_label.set_full_text(self._title_full)

    def _set_sub(self, text: str) -> None:
        """设置左上角歌名下面那一行（完整文件路径），并按当前宽度省略。"""
        self._sub_full = text or ""
        self._apply_sub()

    def _apply_sub(self) -> None:
        shown = self._elide_path(self._sub_full)
        self.sub_label.setText(shown)
        # 只有真被省略了才给 tooltip：没省略还弹一次等于重复的白字
        self.sub_label.setToolTip("" if shown == self._sub_full else self._sub_full)

    def resizeEvent(self, event) -> None:  # noqa: ANN001
        """窗口宽度变了，副标题的省略位置要跟着重算；高度变了，对比模式的高度账要重算。"""
        super().resizeEvent(event)
        if self._sub_full:
            self._apply_sub()       # 曲名那一行自己会按新宽度重新省略（ElidedLabel）
        self._fit_compare_frame()
        # 再排一次"布局落定之后"的重算：resizeEvent 里读到的 `left.height()` 还是旧值，
        # 只算这一次会让高度账停在上一档（窗口拉大后播放列表仍露不出 2 行）。
        self._schedule_fit()

    def play_index(
        self, index: int, autoplay: bool = True, *, manual: bool = True, position: float = 0.0
    ) -> None:
        if not (0 <= index < len(self.playlist)):
            return
        track = self.playlist.tracks[index]
        # 切歌 / 重新点同一首：上一首的自动识别倒计时整个作废、这一首从 0 重新计。
        self._clear_lyrics_wait()
        if manual:
            # 用户自己点歌 / 跳播：那条"插回盘接着放"的记录到此为止，
            # 否则以后某次重扫会把他刚换掉的歌重新顶回来（T67）
            self._resume_playback = None
            self.playlist.set_current(index)
        else:
            self.playlist.current_index = index
        self._shown_peaks = None
        self.waveform.set_peaks(None)
        self._set_title(track.title)
        self._set_sub(track.path)
        self.engine.load(track.path, autoplay=autoplay, start=position)
        # 换歌了：上一首的「长音频」标记必须立刻消失（新的长度要等 decode 完才知道）
        self._sync_long_hint()

        self.playlist_panel.set_current(index)
        self._apply_window_title()
        # 换歌后立刻重算下方「接下来两首」的预览
        self._refresh_preview()
        # 换歌 = 换歌词：有词就显示（取镜像 → 旁边 .lrc → 内嵌标签），没有就收起面板
        self._sync_lyrics()
        # 换歌后立刻把状态栏从“上一次操作的临时提示”刷新成当前播放状态
        self._refresh_status()

    def _preview_signature(self) -> tuple:
        """预览依赖的四样东西：当前曲目、曲目总数、播放模式、固定对比组。"""
        fixed = tuple(self._fixed_compare_paths) if self._fixed_compare_paths else ()
        return (self.playlist.current_index, len(self.playlist), self.playlist.mode, fixed)

    def _refresh_preview(self) -> None:
        """重算下方预览（切歌 / 换模式 / 增删曲目 / 重扫之后调用）。"""
        if not hasattr(self, "next_panel"):
            return
        # 固定对比会话先验一遍：播放离开这一组、成员被删 / 重扫消失、
        # 只剩不到 2 首时就退出会话（本来关着对比的还要把它整块收回去）。
        if self._fixed_compare_paths is not None and not self._validate_fixed_compare():
            self._leave_fixed_compare()
            return
        self._preview_sig = self._preview_signature()
        self.next_panel.refresh()
        # 预览行算完顺手把「下一首」的 PCM 提前解进引擎缓存（T112）：图片墙在静下来
        # 的时候先解下一张，音乐这边同理 —— 真正切歌时只剩查表，不用再等整曲解码。
        # 这里必须晚于 `next_panel.refresh()`：`peek_next()` 是同一份"接下来放哪首"
        # 的答案，两处口径天然一致，不会出现"预览的是 A、预解码的是 B"。
        self._prefetch_next_audio()
        # 行数可能变了（曲目不够 9 首时只有几行）：对比模式的高度账要跟着重算，
        # 否则窗口把高度分给了已经不存在的行，动态波形会白占一大块
        self._fit_compare_frame()

    def _prefetch_next_audio(self) -> None:
        """把「下一首」交给引擎预解码（`engine.prefetch()` 只派活、立刻返回）。"""
        prefetch = getattr(self.engine, "prefetch", None)
        if prefetch is None:
            return          # 测试里的假引擎没有这个方法，静默跳过
        nxt = self.playlist.peek_next(1)
        tracks = self.playlist.tracks
        if not nxt or not (0 <= nxt[0] < len(tracks)):
            return          # 后面没有了（顺序播放到末尾）：没有可预解的
        prefetch(tracks[nxt[0]].path)

    def play_current_or_first(self) -> None:
        if not self.playlist.tracks:
            self.set_status(tr("播放列表是空的：先添加音乐目录"))
            return
        index = self.playlist.current_index
        self.play_index(index if index is not None else 0)

    def toggle_play(self) -> None:
        if self.engine.is_loaded:
            self.engine.toggle()
        elif self.engine.is_loading:
            # 事件回执：载入完由轮询把它收走（`_refresh_status` 清空）
            self._set_auto_status(tr("正在载入…"))
        else:
            self.play_current_or_first()

    def next_track(self, *_args) -> None:
        if not self.playlist.tracks:
            return
        index = self.playlist.advance(auto=False)
        self.play_index(index if index is not None else 0, manual=False)

    def prev_track(self, *_args) -> None:
        if not self.playlist.tracks:
            return
        index = self.playlist.retreat()
        self.play_index(index if index is not None else 0, manual=False)

    def stop(self, *_args) -> None:
        self.engine.stop()
        self._stop_lyrics_wait()    # 停止 = 自动识别倒计时清零（再按播放重新计满）
        self._update_play_button()
        self._sync_long_hint()      # 停下之后不该还挂着「长音频 · 约占 660 MB」


    def _on_finished(self) -> None:
        index = self.playlist.advance(auto=True)
        if index is None:
            self.set_status(tr("播放列表播放完毕"))
            self.engine.stop()
        else:
            self.play_index(index, manual=False)

    def cycle_mode(self, *_args) -> None:
        mode = self.playlist.cycle_mode()
        self.cfg.set("play_mode", mode)
        self._save_config_soon()
        self._update_mode_button()
        # 不写状态栏（T48）：模式按钮的图标当场变了，鼠标停在上面还有 tooltip
        # 写着当前模式名 —— 左下角再冒一句「播放模式：随机」纯属多占一行。

    def _update_mode_button(self) -> None:
        mode = self.playlist.mode
        self.btn_mode.setText(MODE_ICONS.get(mode, "🔀"))
        self.btn_mode.setToolTip(
            trf("播放模式：{label}（点击切换）", label=tr(MODE_LABELS.get(mode, mode)))
        )

    def toggle_viz(self, *_args) -> None:
        """A/B 两套可视化互相切换。

        换完画面当场从波形变频谱（或反过来），按钮文字也跟着改成「A 波形 /
        B 频谱」，所以**不写状态栏**（T48）—— 结果已经写在屏幕上了。
        """
        mode = self.viz.toggle_mode()
        self.cfg.set("viz_mode", mode)
        self._save_config_soon()
        self._update_viz_button()

    def _update_viz_button(self) -> None:
        """把「现在显示的是哪种可视化」直接写在 A/B 按钮上。

        按钮文字写的是**当前状态**（A 波形 / B 频谱），读不出"点一下会变成什么"，
        所以补一条 tooltip 说明会切到哪一种（用户提的；和「播放模式」那颗同理 ——
        都属于"光看当前状态读不出后果"，见不变量 21 / T54）。状态栏依旧不写（T48）。
        换语言时也要重写一遍。
        """
        if self.viz.mode == "scope":
            self.btn_viz.setText(tr("A 波形"))
            self.btn_viz.setToolTip(tr("点击切换到频谱"))
        else:
            self.btn_viz.setText(tr("B 频谱"))
            self.btn_viz.setToolTip(tr("点击切换到波形"))

    def toggle_playlist_panel(self) -> None:
        visible = not self.playlist_panel.isVisible()
        self.playlist_panel.setVisible(visible)
        self.cfg.set("show_playlist", visible)
        self._save_config_soon()
        self._sync_normal_viz_cap()

    def _sync_normal_viz_cap(self) -> None:
        """常规模式动态波形的高度上限跟着播放列表显隐走（T149 续）。

        列表露着时封顶 `VIZ_NORMAL_MAX_H`（120px + 一行曲目），把高度留给播放列表；
        用 ☰ 收起后，腾出来的那 298px 绝不能被布局摊成空白（左列中间空出一段 +
        底部多一条空带），而是放开上限让频谱 / 波形整块吃掉（1200×680 下 164 → 418px）。
        对比模式里动态波形高度是显式钉死的 104px，不参与这里的上限切换。
        """
        if getattr(self, "_closed", False):
            return
        chk = getattr(self, "chk_compare", None)
        if chk is not None and chk.isChecked():
            return
        viz = getattr(self, "viz", None)
        if viz is None:
            return
        panel = getattr(self, "playlist_panel", None)
        hidden = panel is not None and panel.isHidden()
        cap = self.WIDGET_MAX_H if hidden else self.VIZ_NORMAL_MAX_H
        if viz.maximumHeight() == cap:
            return
        viz.setMaximumHeight(cap)
        layout = getattr(self, "_left_layout", None)
        if layout is not None:
            layout.invalidate()
        self._schedule_fit()

    def _toggle_slideshow(self) -> None:
        # 按钮文字 / 提示由 pauseChanged -> _on_slideshow_pause 统一同步，
        # 暂停 / 继续只有这一个入口，不会出现“状态变了按钮还写着老话”。
        self.slideshow.set_paused(not self.slideshow.is_paused)

    def _on_slideshow_pause(self, _paused: bool) -> None:
        """图片墙的暂停状态变了：同步右下角按钮的文字和删除按钮的可用性。"""
        self._sync_image_controls()

    def next_image(self) -> None:
        """右下角「下一张 ▶」：立刻切到下一张（手动前进的唯一入口）。

        顺带清掉自动轮播的计时（slideshow 内部做），用户刚点完不会被定时器抢走；
        暂停状态下翻页也保持暂停，画面定在新的一张上。
        """
        self.slideshow.next_image()

    def prev_image(self) -> None:
        """右下角「◀ 上一张」：回到看过的那一张（没有历史时按钮是灰的）。"""
        self.slideshow.prev_image()

    def rotate_image_ccw(self, *_args) -> None:
        """「↺ 逆时针」：把眼前这张图逆时针转 90°。"""
        self.rotate_image(-self.slideshow.ROTATION_STEP)

    def rotate_image_cw(self, *_args) -> None:
        """「↻ 顺时针」：把眼前这张图顺时针转 90°。"""
        self.rotate_image(self.slideshow.ROTATION_STEP)

    def rotate_image(self, degrees: int) -> None:
        """旋转正在显示的这张图，返回实际累计角度（没有图 / 正在切换时返回 None）。

        需求就是"只对当前这张图片管用，换图之后恢复正常显示"：角度只活在
        `SlideshowWidget` 的内存里，切到下一张自动清零，磁盘上的文件不动
        （见 `SlideshowWidget.rotate_current`）。状态栏明确说一句"换图后恢复原样"，
        免得用户下次看到照片转回来以为程序抽风。
        """
        turned = self.slideshow.rotate_current(degrees)
        if turned is None:
            # 两种“没转成”的情形要给不同的话：没图 vs 正在切换（见 rotate_current）
            if self.slideshow.current_path:
                self.set_status(tr("正在切换图片，等这一张显示出来再转"), seconds=NOTICE_SECONDS)
            else:
                self.set_status(
                    tr("图片墙上没有正在显示的图片，没有可旋转的"), seconds=NOTICE_SECONDS
                )
            return
        self.set_status(
            tr("已逆时针旋转 90°：只对当前这张图片生效，换图后恢复原样")
            if degrees < 0
            else tr("已顺时针旋转 90°：只对当前这张图片生效，换图后恢复原样"),
            seconds=NOTICE_SECONDS,
        )

    # ------------------------------------------------------------ 全屏欣赏图片
    def toggle_photo_fullscreen(self, *_args) -> None:
        """「全屏」按钮：全屏看图片 / 退回普通窗口（Esc 也是退出）。"""
        if self._photo_fullscreen:
            self.exit_photo_fullscreen()
        else:
            self.enter_photo_fullscreen()

    def enter_photo_fullscreen(self) -> None:
        """把整块屏幕留给图片墙。

        收起来的东西：左半（标题 / 动态波形 / 播放条 / 整曲波形 / 对比面板 / 播放列表）、
        菜单栏、左下角状态行；底部按钮和路径说明行先露 2.6 秒，之后鼠标不动也跟着收，
        画面上就只剩照片（用户原话"只欣赏图片全屏显示"）。

        **音乐不停**：引擎 / 播放列表 / 轮询一个都不动，只是它们的界面藏起来了 ——
        全屏期间照样自动下一首、自动换图、照常出声。
        退出时按 `_fs_restore` 记下的原样还原（最大化进去的还原成最大化）。

        为什么"藏起来"就够了、不用把左半的定时器停掉：Qt 对隐藏控件**不排绘制**，
        `update()` 叫多少次都不会进 `paintEvent`（实测 20 次 update() → 0 次重绘），
        所以成本约等于 0；而数据（位置 / 峰值 / 播放头）一直由 `_poll` 和各个 `_tick`
        推进，用户按 Esc 时第一帧就是"现在"的画面，不会看到旧波形再慢慢追上。
        反过来停掉 `VizWidget._timer` 才是坑：省不到什么，还容易忘了退出时重启。
        """
        if self._photo_fullscreen:
            return
        self._photo_fullscreen = True
        self._fs_restore = {
            "maximized": self.isMaximized(),
            "geometry": self.geometry(),
            "playlist": self.playlist_panel.isVisible(),
            "menubar": self.menuBar().isVisible(),
        }
        self._left_widget.setVisible(False)
        self._outer_layout.setContentsMargins(0, 0, 0, 0)
        self.menuBar().setVisible(False)
        self._show_status_row(False)
        self._sync_image_controls()        # 按钮文字变「退出全屏」
        self.showFullScreen()
        # 先露一下底部按钮，让用户看见「退出全屏」和怎么翻页，再按空闲计时收起来
        self._wake_photo_chrome()

    def exit_photo_fullscreen(self) -> None:
        """退出全屏：左半、菜单栏、窗口大小、播放列表的显隐都还原成进去时的样子。"""
        if not self._photo_fullscreen:
            return
        self._photo_fullscreen = False
        if self._fs_timer is not None:
            self._fs_timer.stop()
        self._set_photo_chrome(True)
        restore = self._fs_restore or {}
        self._left_widget.setVisible(True)
        self._outer_layout.setContentsMargins(*self.CONTENT_MARGINS)
        self.menuBar().setVisible(bool(restore.get("menubar", True)))
        self.playlist_panel.setVisible(bool(restore.get("playlist", True)))
        self._show_status_row(bool(self.status_label.text().strip()))
        self.showNormal()
        if restore.get("maximized"):
            self.showMaximized()
        elif restore.get("geometry") is not None:
            self.setGeometry(restore["geometry"])
        self._sync_image_controls()
        self._schedule_fit()       # 左半回来了，对比模式的高度账要重算一遍（T23）
        self.slideshow.setFocus()

    def _set_photo_chrome(self, visible: bool) -> None:
        """全屏时底部按钮 + 备注条 + 路径说明行的显隐（`False` = 只剩照片）。

        说明行现在和「只看备注 / 只看收藏 / 显示全部」三颗筛选按钮合在一个容器里（`_caption_row`），
        「备注」那颗已经在底部按钮排里、跟着 footer 一起显隐；
        所以收的是**整行**：只收说明文字会把那几颗按钮一个人留在屏幕上。
        备注条（T140）是独立控件，跟着同一笔显隐走；`_fs_chrome` 记着这一笔，
        否则每 100ms 的 `_sync_slide_note()` 会在 chrome 收起后把备注条又露出来。
        说明行自己的显隐仍照 `_sync_slide_caption()` 的规矩来 —— 它同时表示
        "墙上有图没图"，所以收起时连它一起 `setVisible(False)`，露出来时重新判一次。
        """
        self._fs_chrome = bool(visible)
        footer = getattr(self, "_footer_bar", None)
        if footer is not None:
            footer.setVisible(visible)
        row = getattr(self, "_caption_row", None)
        if row is not None:
            row.setVisible(visible)
        note = getattr(self, "slide_note", None)
        if not visible:
            self.slide_caption.setVisible(False)
            if note is not None:
                note.setVisible(False)
        else:
            self._sync_slide_caption(force=True)
            self._sync_slide_note(force=True)

    def _wake_photo_chrome(self) -> None:
        """露一次底部按钮并重新计时：刚进全屏、鼠标一动、点一下都走这里。"""
        if not self._photo_fullscreen:
            return
        self._set_photo_chrome(True)
        if self._fs_timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(self._hide_photo_chrome)
            self._fs_timer = timer
        self._fs_timer.start(self.PHOTO_FULL_IDLE_MS)

    def _hide_photo_chrome(self) -> None:
        """全屏且鼠标静止够了：连底部按钮和路径行一起收起来，只剩照片。"""
        if self._photo_fullscreen:
            self._set_photo_chrome(False)

    def _fit_slide_footer(self) -> None:
        """把图片墙底部按钮的"最小总宽"钉给右侧栏，并让按钮条按宽度重排。

        为什么必须这么做：`QHBoxLayout` 在空间不够时**不会**报错，而是把每个子控件
        压到比自己的 sizeHint 还窄，文字就被裁掉（用户看到的是"打开目…"）。
        Qt 里唯一可靠的"别压我"的办法是把右侧最小宽度抬到"最宽那一行"的按钮总宽
        （每颗按钮的 sizeHint + 间距），布局再没得压。切换语言后文字长短会变，
        所以 `retranslate()` 里也要重算一次。

        最小宽度按**窄排法（两排）**里最宽的那行算，不按八颗一排算：后者要多 250px，
        会把 980px 的最小窗口顶宽（见 T35 / T38）。宽窗口里的一排由
        `SlideFooterBar` 自己按实际宽度决定（T42）。
        """
        rows = [
            row for row in getattr(self, "_slide_footer_rows", ()) if row
        ] or [getattr(self, "_slide_footer_buttons", ())]
        if not rows:
            return
        # 每行按**真实间距**算：x 颗按钮之间是 4px；末尾如果挂着「删除图片」，
        # 还要加上它前面那条 10px 隔离带。原来一刀切写 `4 * (n + 1)`，
        # 对带隔离带的第 2 行其实是少数了 2px —— 多出「全屏」之后英文那行
        # （Open folder / Pause / Full screen … Delete photo）刚好被压窄 2px，
        # 「Delete photo」的末字被裁掉一点（T56）。
        def _row_width(row) -> int:
            gap = SlideFooterBar.SPACING * max(0, len(row) - 1)
            if getattr(self, "btn_del_image", None) in row:
                gap += SlideFooterBar.DELETE_GAP
            return sum(btn.sizeHint().width() for btn in row) + gap

        need = max(_row_width(row) for row in rows) + 2      # +2 给渲染留一点余量
        # 上限 760：正常字体下最宽的那行只要 320~360px；留一个上限只是防止极端字体 /
        # 超长译文把窗口的最小宽度顶到离谱的地步。
        self.slideshow.setMinimumWidth(max(240, min(need, 760)))
        # 文字长短变了（换语言），一排 / 两排的临界点也跟着变：按当前宽度再判一次
        footer = getattr(self, "_footer_bar", None)
        if footer is not None:
            footer.refresh()

    def _sync_slide_caption(self, *, force: bool = False) -> None:
        """把「当前这张图的完整路径 + 随机显示全部 / 收藏 N 张」推进图片墙下面那一行。

        为什么由主窗口推、而不是让图片墙自己画（原来的做法）：说明文字必须画在
        图片**外面**，就得是一个独立控件；而"当前是哪张 / 暂停没暂停 / 一共几张 /
        现在筛的是哪一套"只有主窗口这边随时能问到，所以统一在 `_on_poll()` 里比对签名
        后推一次（内容没变时 `set_caption()` 自己会跳过重绘）。

        「N 张」前面必须写清**这个 N 是全部的还是收藏的**（T108，用户点名要的）：
        同一行右端那颗按钮写的是"点一下会变成哪样"（「只看收藏」/「显示全部」），
        只写「随机 11 张」的时候，用户看到 11 和整库几千张对不上，会以为数字坏了；
        现在左边写「随机显示全部 11 张」、右端写「只看收藏」，两句话各自说的是
        "现在是什么"和"点了会怎样"，不会再互相打架。
        """
        # 备注条跟着同一拍更新（T140）：说明文字没变时这里也必须跑，所以放在最前面。
        self._sync_slide_note()
        path = self.slideshow.current_path
        count = self.slideshow.image_count
        if count:
            if self.slideshow.favorites_only:
                text = trf("随机显示收藏 {count} 张", count=count)
            elif self.slideshow.notes_only:
                text = trf("随机显示有备注 {count} 张", count=count)
            else:
                text = trf("随机显示全部 {count} 张", count=count)
        else:
            text = ""
        if text:
            if self.slideshow.is_paused:
                text = tr("已暂停 · ") + text
            # 放大查看时把倍数写在最前面（T139），例如：
            # 「正在查看 125% · 已暂停 · 随机显示全部 58 张」
            if self.slideshow.is_zoomed:
                text = trf(
                    "正在查看 {percent}% · {rest}",
                    percent=self.slideshow.zoom_percent,
                    rest=text,
                )
        sig = (path, text)
        if not force and sig == self._caption_sig:
            return
        self._caption_sig = sig
        self.slide_caption.set_caption(path, text)
        # 墙上没有图时把这一行收起来：空着一条 20px 的横条只会让人以为界面少了东西
        # （用 isHidden 而不是 isVisible：窗口还没 show 时后者恒为 False，会反复触发布局）
        if self.slide_caption.isHidden() != (not path):
            self.slide_caption.setVisible(bool(path))
            self._sync_caption_spacer(not path)

    def _sync_slide_note(self, *, force: bool = False) -> None:
        """把「当前这张图有没有备注」推进图片下面那条固定高度展示条（T140）。"""
        bar = getattr(self, "slide_note", None)
        if bar is None:
            return
        path = self.slideshow.current_path
        text = self.notes.get(path) if path else ""
        sig = (path, text)
        if not force and sig == self._note_sig:
            return
        changed = sig != self._note_sig
        self._note_sig = sig
        bar.set_note(text)
        # 换图 / 改备注都要从第一行重新开始滚（两张图备注文字相同时 `set_note` 会
        # 直接 return，所以这里必须再显式复位一次）；`force=True` 只是换显隐，不复位。
        if changed:
            bar.reset_scroll()
        # 全屏 chrome 收起时不许每拍又把它显示回来；没有图 / 没有备注也不占那一行。
        want = bool(path and text) and (not self._photo_fullscreen or self._fs_chrome)
        if bar.isHidden() != (not want):
            bar.setVisible(want)

    def _sync_caption_spacer(self, needed: bool) -> None:
        """说明文字收起时，在它前面顶一个会伸缩的空白项（T91）。

        为什么必须补：那一行只有两个子项（说明文字 stretch=1、按钮固定宽度）。
        文字一 `hide()`，QHBoxLayout 会把多出来的宽度**摊成各项之间的间距**，
        唯一还看得见的那颗按钮就被摆到行中间 —— 用户看到的是"收藏里一张图都没有时，
        点「显示全部」它先跳到页面中间，收藏里有图时又乖乖待在右下角"。
        补一个 `Expanding` 的空白项在最前面之后，多出来的宽度全归它，按钮稳稳贴在行尾；
        文字露出来时把空白项摘掉，说明文字照旧从左边开始铺。

        只在**显隐真的变了**的时候调（`_sync_slide_caption` 里那道判断），
        不要每帧都 insert / remove —— 那等于每帧重排一次布局。
        """
        layout = getattr(self, "_caption_layout", None)
        if layout is None:
            return
        if needed and self._caption_spacer is None:
            self._caption_spacer = QSpacerItem(
                0, 0, QSizePolicy.Expanding, QSizePolicy.Minimum
            )
            layout.insertSpacerItem(0, self._caption_spacer)
        elif not needed and self._caption_spacer is not None:
            layout.removeItem(self._caption_spacer)
            self._caption_spacer = None

    @staticmethod
    def _set_checked(btn, checked: bool) -> None:
        """回填按钮勾选底纹但不触发 clicked（三颗筛选按钮是互斥单选，T140 修订）。"""
        blocked = btn.blockSignals(True)
        btn.setChecked(bool(checked))
        btn.blockSignals(blocked)

    def _sync_image_controls(self) -> None:
        """按图片墙的当前状态刷新右下角那排按钮。

        * 暂停 / 继续：文字跟着实际状态走，不用回来看按钮发懵；
        * 上一张：没有“看过的图片”时置灰，点了没反应最容易让人以为程序卡了；
        * 打开目录 / 删除图片：墙上没图时置灰。

        只给「删除图片」更新提示（名字 + "可还原"是它和普通删除的区别），
        其余几颗的按钮文字已经说明一切，不再挂 tooltip（T45 续）。
        """
        paused = self.slideshow.is_paused
        self.btn_slide.setText(tr("继续图片") if paused else tr("暂停图片"))
        # 全屏那颗：已经在全屏了就写「退出全屏」，一眼知道再点一下会发生什么
        self.btn_full.setText(tr("退出全屏") if self._photo_fullscreen else tr("全屏"))
        path = self.slideshow.current_path
        self.btn_img_prev.setEnabled(bool(self.slideshow.can_go_back))
        self.btn_img_next.setEnabled(bool(path))
        self.btn_img_dir.setEnabled(bool(path))
        self.btn_del_image.setEnabled(bool(path))
        # 收藏这颗：**心是实心还是空心**就是"现在收没收"（和行尾那颗同一个形状）。
        # 别改 objectName 去做变色 —— 它必须是 "slideFooter"，否则 QSS 那套 12px
        # 小字号就丢了，一排按钮立刻被压窄（T35 / 不变量 18）。
        if hasattr(self, "btn_img_fav"):
            self.btn_img_fav.setEnabled(bool(path))
            favorited = bool(path) and self.favorites.is_image(path)
            self.btn_img_fav.set_on(favorited)
            # 只有一颗心，读不出点下去是"加"还是"取消"：按状态写两句
            # （不变量 21 的例外清单 —— 光看图标的后果读不出来，T87）。
            self.btn_img_fav.setToolTip(
                tr("已收藏：点一下把它移出收藏") if favorited
                else tr("把这张图片加进收藏")
            )
        if hasattr(self, "btn_img_note"):
            # 「备注」：只有眼前有图才露出来、才可点；提示里写清字数上限（T140）。
            # 它在底部按钮排、紧挨「继续图片」前面 —— 是"对当前这张图"的操作。
            self.btn_img_note.setVisible(bool(path))
            self.btn_img_note.setEnabled(bool(path))
            self.btn_img_note.setToolTip(trf("查看或修改这张图片的备注（最多 {limit} 字）",
                                             limit=notes_store.NOTE_MAX_CHARS))
        if hasattr(self, "btn_img_only_notes"):
            noted = self.slideshow.notes_only
            only = self.slideshow.favorites_only
            any_filter = noted or only
            # 三颗固定文字、互斥单选（T140 修订）：点一颗就只留它那种筛选。
            self.btn_img_only_notes.setText(tr("只看备注"))
            self.btn_img_only_notes.setToolTip(tr("点这里只显示有文字备注的图片"))
            self._set_checked(self.btn_img_only_notes, noted)
            self.btn_img_only_fav.setText(tr("只看收藏"))
            self.btn_img_only_fav.setToolTip(tr("点这里只显示收藏的图片"))
            self._set_checked(self.btn_img_only_fav, only)
            self.btn_img_show_all.setText(tr("显示全部"))
            self.btn_img_show_all.setToolTip(tr("点这里显示全部图片"))
            self._set_checked(self.btn_img_show_all, not any_filter)
            # 图库里一张图都没有时收起（没东西可筛）；已经开着某种筛选时留着，
            # 这时「显示全部」是用户退回去的入口，另外两颗用来换一种筛选。
            visible = bool(self.slideshow.total_images) or any_filter
            for btn in (self.btn_img_only_notes, self.btn_img_only_fav, self.btn_img_show_all):
                btn.setVisible(visible)
        # 旋转：墙上没图时置灰（和「打开目录 / 删除图片」一个规矩）
        for btn in getattr(self, "_rotate_buttons", ()):
            btn.setEnabled(bool(path))
        if path:
            self.btn_del_image.setToolTip(
                trf("删除正在显示的图片：{name}（移入系统回收站，可从回收站还原）",
                    name=os.path.basename(path))
            )
        else:
            # 置灰状态下保持一个中性说明：不要留上一张图的文件名，那会指错对象
            self.btn_del_image.setToolTip(tr("删除正在显示的图片（移入系统回收站，可从回收站还原）"))

    def delete_current_image(self) -> str:
        """把图片墙上正在显示的那张图删掉（移入系统回收站），返回被删的路径。

        「删除图片」按钮随时可点，轮播跑着也能删 —— 这是**唯一**的删图入口
        （Delete 键自 T81 起什么都不删，误触一次就丢一张照片太糟）。
        提示走**右半**顶部那条红字（左半是音乐的），用户一眼知道删的是图不是歌。
        删完不空着：墙上立刻换成下一张，用户可以接着删，
        也不会对着一个不存在的文件发呆。
        """
        path = self.slideshow.current_path
        if not path:
            self.set_status(tr("图片墙上没有正在显示的图片，没有可删的"), seconds=NOTICE_SECONDS)
            return ""
        name = os.path.basename(path) or path
        existed = os.path.isfile(path)
        mode = DELETE
        if existed:
            try:
                mode = remove_file(path)
            except OSError as exc:
                reason = exc.strerror or str(exc)
                message = trf("删除失败：{name}（{reason}）· 图片还在硬盘上", name=name, reason=reason)
                self.show_notice(message, side="image")
                self.set_status(message, seconds=0)
                return ""

        self.slideshow.drop_current()       # 先从墙上摘掉（会接着显示下一张）
        # 从我们这里删掉的图，收藏里那条也一起撤掉（用户点名要求的，T86）。
        # 注意只在**我们真的删了它**时才清 —— 拔盘 / 改目录名那种"暂时不在"绝不清。
        if self.favorites.remove_image(path):
            self._save_favorites()
        self.slideshow.set_favorites(self.favorites.image_paths())
        # 备注不随删图自动清理（T140）：删进回收站还能还原，只有用户点「清除备注」才删记录。
        # 但界面要立刻换成下一张的备注 / 说明，不等下一拍轮询。
        self._sync_slide_caption(force=True)
        self._sync_slide_note(force=True)
        if str(self.cfg.get("last_image", "") or "") == path:
            # 别把“已经删掉的图”留给下次启动去恢复
            self.cfg.set("last_image", self.slideshow.current_path)
        left = self.slideshow.image_count
        if self._last_counts is not None:
            self._last_counts = (self._last_counts[0], left)
        self._sync_image_controls()
        self._save_config_soon()

        if not existed:
            self.show_notice(
                trf("图片已经不在了，已从图片墙移除：{name}", name=name), side="image"
            )
            self.set_status(
                trf("图片已不在硬盘上 {name} · 图片墙还剩 {left} 张", name=name, left=left)
                if left
                else trf("图片已不在硬盘上 {name} · 图片墙已经空了", name=name),
                seconds=self._delete_status_seconds,
            )
            return path

        if mode == TRASH:
            self.show_notice(
                trf("已移入系统回收站图片：{name}（需要时可以从回收站还原）\n{path}",
                    name=name, path=path),
                side="image",
            )
            self.set_status(
                trf("已移入回收站图片 {name} · 图片墙还剩 {left} 张", name=name, left=left)
                if left
                else trf("已移入回收站图片 {name} · 图片墙已经空了", name=name),
                seconds=self._delete_status_seconds,
            )
            return path

        self.show_notice(trf("已从硬盘物理删除图片：{name}\n{path}", name=name, path=path), side="image")
        self.set_status(
            trf("已从硬盘删除图片 {name} · 图片墙还剩 {left} 张", name=name, left=left)
            if left
            else trf("已从硬盘删除图片 {name} · 图片墙已经空了", name=name),
            seconds=self._delete_status_seconds,
        )
        return path

    def _on_volume(self, value: int) -> None:
        volume = value / 100.0
        self.engine.set_volume(volume)
        self.cfg.set("volume", volume)
        self._update_volume_icon()
        self._save_config_soon()

    def _update_volume_icon(self) -> None:
        value = self.vol.value()
        self.btn_vol.setText("🔇" if value == 0 else ("🔈" if value < 55 else "🔊"))

    def _toggle_mute(self) -> None:
        if self.vol.value() > 0:
            self._muted_from = self.vol.value()
            self.vol.setValue(0)
        else:
            self.vol.setValue(getattr(self, "_muted_from", 85))

    def _seek_by(self, seconds: float) -> None:
        if self.engine.is_loaded:
            self.engine.seek(self.engine.position + seconds)

    def _clear_focus(self) -> None:
        self.setFocus()

    # ------------------------------------------------------------ 状态轮询
    def _on_poll(self) -> None:
        engine = self.engine
        if engine.error:
            message = engine.error
            kind = getattr(engine, "error_kind", "")
            data = getattr(engine, "error_data", None) or {}
            engine.error = None
            engine.error_kind = ""
            engine.error_data = None
            if kind == "too_long":
                # 超长音频：非模态回执 + 自动跳下一首（见 `_on_too_long`）。
                # 不再弹 QMessageBox —— 模态框会把播放流程卡在这儿等人点确定。
                self._on_too_long(data)
            else:
                # 播放出错（解码失败 / 文件被移走 / 盘拔了）：左边顶部红条 + 状态栏，
                # **不弹模态框**（T64）。理由是实测的那个场景：整批歌都在拔掉的 U 盘上，
                # 自动下一首会一首接一首地失败，模态框每首弹一次，用户只能一直点确定、
                # 期间什么都干不了；而且它和右侧图片的"红字提示"是同一件事的两种长相，
                # 用户看不出为什么要区别对待（用户提的）。
                # 停多久按「状态栏提示停留时间」走（默认 15 秒，0 = 常驻）：红字是
                # "某一刻发生过什么"，不是"文件还在硬盘上"那种必须赖着不走的警告
                # （用户提的：拔盘的红字插回 U 盘、歌也回来了还挂着不走，T66）。
                seconds = self._status_seconds()
                self.set_status(message, seconds=seconds)
                # 同一条错在红条已经消失之后再犯（插拔来回折腾），要重新亮一次并重新计时。
                # 判 `isHidden()` 而不是 `isVisible()`：窗口最小化 / 被挡住时 isVisible 也是假，
                # 那会让红条每次轮询都重启计时、永远收不回去。
                if self._error_shown != message or self.notice.isHidden():
                    self._error_shown = message
                    self.show_notice(message, side="music", seconds=seconds)
        peaks = engine.peaks
        if engine.peaks_ready and peaks is not None and peaks is not getattr(self, "_shown_peaks", None):
            self._shown_peaks = peaks
            self.waveform.set_peaks(peaks)
            # 对比模式第 1 条（正在播放）用的是同一份峰值，别让它一直显示"计算中…"
            self.next_panel.set_current_peaks(peaks)
            # 这一首成功载入了：连续跳过计数归零（下一首坏文件重新开始算）
            self._skip_streak = 0
            self._sync_long_hint()

        self.next_panel.update_position()      # 第 1 条上的播放头跟着走
        # 歌词高亮行 / 平滑滚动（只改内存里的一个下标，不读文件、不写文件）。
        # 判 `isHidden()` 而不是 `isVisible()`：主窗口被最小化 / 还没显示时 isVisible
        # 也是假，那会让歌词在还原窗口后停在旧的一句上（同 `_apply_lyrics_geometry`）。
        panel = getattr(self, "lyrics_panel", None)
        if panel is not None and not panel.isHidden():
            try:
                panel.set_position(engine.position)
            except Exception:      # pragma: no cover - 流刚关掉时读位置
                pass
        # 没歌词的歌：自动识别倒计时只按**实际播放时间**累计（暂停冻结、停止清零）。
        now = time.monotonic()
        delta = max(0.0, now - self._lyrics_wait_clock)
        self._lyrics_wait_clock = now
        if self._lyrics_wait_key:
            self._tick_lyrics_wait(delta)
        if engine.consume_finished():
            self._on_finished()
        self._update_play_button()
        # 图片墙换了一张 / 暂停状态变了 -> 右下角两个按钮跟着变（删除按钮的可用性、
        # 暂停按钮的文字）。这里只在真的变了的时候动控件，轮询每秒 10 次不至于抖。
        image_sig = (
            self.slideshow.current_path,
            self.slideshow.is_paused,
            self.slideshow.can_go_back,
            self.slideshow.image_count,
        )
        if image_sig != getattr(self, "_image_sig", None):
            self._image_sig = image_sig
            self._sync_image_controls()
        # 图片墙下面那行说明（完整路径 + 随机 N 张）跟着换图 / 暂停 / 张数变
        self._sync_slide_caption()
        # 播放模式切换、删除曲目、重新扫描都会改变"接下来两首"，这里统一兜底刷新
        if self._preview_signature() != getattr(self, "_preview_sig", None):
            self._refresh_preview()
        # 播放状态一变（载入完 / 开始出声 / 暂停 / 换歌），就把状态栏从
        # “上一条临时消息”收回到空（`_refresh_status`）。只在状态栏当前是自动生成的
        # 状态时才动它，扫描进度、出错、删除提示这类明确信息不会被抢走（不变量 6）。
        sig = (engine.is_loading, engine.is_playing, engine.is_paused, engine.path)
        if sig != getattr(self, "_status_sig", None):
            self._status_sig = sig
            if getattr(self, "_status_auto", True):
                self._refresh_status()
        # 每 10 秒把“播放到哪儿”写进配置：即使程序被强行结束，下次也能接着听
        self._poll_ticks += 1
        # 歌词识别期间每 2 秒把“几首在跑 / 歌名 / 百分比 / 排队几首”汇总到左下角；
        # 被别的操作的临时消息占着就先让位，那条消息到点后 `_refresh_status` 会接回来。
        if self._poll_ticks % self.LYRICS_TIMING_TICKS == 0:
            # 每秒把「已用 / 预计还需」推到面板（百分比没变也要让秒数走起来）。
            self._lyrics_timing_tick()
        if self._poll_ticks % self.LYRICS_STATUS_TICKS == 0:
            # 正在识别 / 排队 / 等待倒计时 / 当前曲目的文件被删了：轮询兜底清干净。
            self._check_lyrics_files_health()
            self._lyrics_status_tick()
        if self._poll_ticks % self.HEALTH_CHECK_TICKS == 0:
            # 目录体检：拔盘 / 网络盘掉线 / 插回来，曲库都跟着现在的磁盘走（T66）。
            # 这两步都只看 `os.path.isdir` 与一个内存里的指纹，几个目录几乎不花钱；
            # 真的变了才走后台线程重扫，别在轮询里直接扫库。
            self._check_dir_health()
            self._maybe_health_rescan()
        if self._poll_ticks % 30 == 0:
            # 每 3 秒看一眼系统默认输出有没有换（插上蓝牙音箱 / 拔掉耳机）：
            # 已经打开的音频流不会自己搬家，这里主动把流重建到新设备上。
            try:
                self.engine.sync_output_device()
            except Exception:  # pragma: no cover - 设备切换失败不能拖垮界面
                pass
        if self._poll_ticks % 100 == 0 and engine.is_playing:
            self._capture_state()
            # 写不进去要说出来（T73）：`C:\Program Files` 里只有管理员能写，
            # 原来的 `except OSError: pass` 让用户以为"设置自己会跑掉"。
            self._flush_config()

    def _update_play_button(self) -> None:
        want = "⏸" if self.engine.is_playing else "▶"
        if self.btn_play.text() != want:
            self.btn_play.setText(want)

    def _save_config_soon(self) -> None:
        timer = getattr(self, "_save_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(900)
            timer.timeout.connect(self._flush_config)
            self._save_timer = timer
        timer.start()

    def _flush_config(self) -> bool:
        """立刻落盘一次配置，并把\"写不进去\"如实告诉用户（T73）。

        为什么必须说出来：`config.json` 和 exe 放在同一个文件夹，用户完全可能
        把它解到 `C:\\Program Files`、只读的网络盘、或者一个被企业策略锁住的目录。
        写失败时原来的代码是**静默**的（`except OSError: pass`），表现就是
        \"设置怎么改，下次打开还是老样子\" —— 用户会以为是程序坏了，
        而真正的原因（没写权限）屏幕上、日志里一个字都没有。

        三条界限（对着不变量 6、12 走）：
        ① 说一次就够：`_save_warned` 挡住后面每 3 秒一次的重复落盘，
           否则红条会被同一句话刷屏；真正修好（写成功）之后自动撤掉；
        ② 红条 + 状态栏都用 `seconds=0` 钉住：这不是\"刚做了一件事\"的回执，
           是\"你的改动不会被记住\"，自己消失掉等于没提醒；
        ③ 走左半（音乐侧）提示条：它讲的是整个程序的配置，不是图片那边的事。
        """
        ok = bool(self.cfg.save())
        if ok:
            self._clear_save_error()
            return True
        if not getattr(self, "_save_warned", False):
            self._save_warned = True
            reason = getattr(self.cfg, "last_error", "") or ""
            text = trf(
                "设置没能保存到 {path}（{reason}）· 这台窗口里的改动不会被记住",
                path=self.cfg.path,
                reason=reason,
            )
            self._save_error_text = text
            self.show_notice(text, side="music", seconds=0)
            self.set_status(text, seconds=0)
        return False

    def _clear_save_error(self) -> None:
        """写成功之后撤掉那条\"设置保存不了\"的红条（和 `_clear_music_error` 一个规矩）。"""
        if not getattr(self, "_save_warned", False):
            return
        self._save_warned = False
        shown = getattr(self, "_save_error_text", "")
        if shown and self.notice.text == shown:
            self.notice.hide_now()
        if shown and self.status_label.text() == shown:
            self._refresh_status()

    # ------------------------------------------------------------ 键盘
    @staticmethod
    def _is_typing() -> bool:
        widget = QApplication.focusWidget()
        return isinstance(widget, (QLineEdit, QAbstractSpinBox, QTextEdit))

    def _handle_key(self, key: int, modifiers) -> bool:  # noqa: ANN001
        if key == Qt.Key_Escape and self._photo_fullscreen:
            # 全屏看图片时 Esc 就是"退回正常界面"（用户点名的退出方式）。
            # 别只当成"清焦点" —— 对着满屏照片按 Esc 没反应，用户会以为卡住了。
            self.exit_photo_fullscreen()
            return True
        if key == Qt.Key_F1:
            # 「有哪些键」是最需要一处看全的东西：F1 打不开等于没有这页
            self.show_shortcuts()
            return True
        if key == Qt.Key_Space:
            self.toggle_play()
            return True
        if key == Qt.Key_Delete:
            # 不变量 15（T81 用户报的 bug 之后更彻底）：**Delete 键什么都不删**。
            # 焦点在图片墙上时原来会删图 —— 用户只是想点一下图片看仔细点、
            # 或者随手清一下焦点，手停在 Delete 上就把照片送进回收站了。
            # 现在删歌 / 删图一律只走各自的「删除」按钮（行尾那颗 / 图片下面那颗），
            # 那个动作必须是有意的：按钮上写着"删除"两个字，看得见后果。
            return False
        if key in (Qt.Key_Left, Qt.Key_Right):
            focused = QApplication.focusWidget()
            if isinstance(focused, QAbstractSlider) and not (modifiers & Qt.ControlModifier):
                return False
            step = -5.0 if key == Qt.Key_Left else 5.0
            if modifiers & Qt.ControlModifier:
                self.prev_track() if step < 0 else self.next_track()
            else:
                self._seek_by(step)
            return True
        return False

    def eventFilter(self, obj, event) -> bool:  # noqa: ANN001
        # 播放列表被直接 show/hide（不经过 toggle_playlist_panel 的代码路径，比如全屏还原）
        # 也要把动态波形的封顶同步一遍（T149 续）。
        panel = getattr(self, "playlist_panel", None)
        if panel is not None and obj is panel and event.type() in (QEvent.Show, QEvent.Hide):
            self._sync_normal_viz_cap()
        # 全屏欣赏时鼠标一动 / 点一下就把底部按钮叫回来（静止够久再由定时器收起）
        if self._photo_fullscreen and event.type() in (
            QEvent.MouseMove,
            QEvent.MouseButtonPress,
        ):
            self._wake_photo_chrome()
        if (
            event.type() == QEvent.KeyPress
            and self.isActiveWindow()
            and not self._is_typing()
        ):
            if self._handle_key(event.key(), event.modifiers()):
                return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event) -> None:  # noqa: ANN001
        if not self._is_typing() and self._handle_key(event.key(), event.modifiers()):
            return
        if event.key() == Qt.Key_Escape:
            self._clear_focus()
            return
        super().keyPressEvent(event)


    # ------------------------------------------------------------ 关闭
    def request_quit(self) -> None:
        """外部入口（Ctrl+C / 信号 / 菜单）请求退出：先走 closeEvent 保存状态，再结束事件循环。"""
        self.close()
        app = QApplication.instance()
        if app is not None and self.isVisible():
            # 有模态对话框挡着时 close() 可能被忽略，直接收掉事件循环兜底
            app.quit()

    def closeEvent(self, event) -> None:  # noqa: ANN001
        # 关窗口时不再从队列里起新识别，并把正在跑的那几路都请停（T121）。
        self._lyrics_closing = True
        self._lyrics_queue.clear()
        self._online_queue.clear()
        for job in list(getattr(self, "_lyrics_jobs", {}).values()):
            try:
                job.requestInterruption()
            except Exception:            # noqa: BLE001 - 假线程 / 已析构
                pass
        for job in list(getattr(self, "_online_jobs", {}).values()):
            try:
                job.requestInterruption()
            except Exception:            # noqa: BLE001 - 假线程 / 已析构
                pass
        for job in list(getattr(self, "_sample_jobs", {}).values()):
            try:
                job.requestInterruption()
            except Exception:            # noqa: BLE001 - 假线程 / 已析构
                pass
        if self._closed:
            super().closeEvent(event)
            return
        self._closed = True
        try:
            self.cfg.set("window", {"width": self.width(), "height": self.height()})
            self.cfg.set("show_playlist", self.playlist_panel.isVisible())
            self._capture_state()
            # 关窗口时不再弹任何提示（进程马上要没了）：写不进去只能认了，
            # 但下一句「设置没能保存」的提醒会在下一次改设置时（_flush_config）出现。
            self.cfg.save()
        except Exception:
            pass
        self._poll.stop()
        # 行尾“正在识别”的转圈定时器也停掉（子控件关闭时不一定收到自己的 closeEvent）。
        panel = getattr(self, "playlist_panel", None)
        if panel is not None:
            try:
                panel.stop_lyric_spinner()
            except Exception:          # noqa: BLE001 - 退出路径别让清理自己出问题
                pass
        # 配色「随机」那个定时器也要停：`theme.set_mode()` 是**进程级**的，一个已经
        # 关掉的窗口如果还在按 `viz_random_seconds` 抽色、重套自己的整窗 QSS，就会把
        # "当前是什么主题"改回**它自己**配置里的值 —— 测试里同时活着十几个窗口时，
        # 另一个窗口正切到亮色，会被这个死掉的窗口悄悄改回暗色（表现为"点了「暗 / 亮」
        # 什么也没发生"）。真实使用只有一个窗口，但"关掉的窗口不再干活"本来就该成立。
        random_timer = getattr(self, "_random_timer", None)
        if random_timer is not None:
            random_timer.stop()
        # 退出时把"应用级事件过滤器"摘掉：QApplication 会**强引用**任何装上去的过滤器，
        # 不摘的话这个窗口（连同全部子控件和它们的定时器）永远回收不掉。
        # 自动化测试里连着开十几个主窗口时，每次 `setStyleSheet()` 重新 polish
        # 全部控件就会慢到几十秒（实测单次 77s，整套测试从 3 分钟涨到十分钟以上）。
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        # 退出时把后台线程收干净（扫描 / 标签修复都在跑）。**必须**先请它们停再等：
        # QThread 在 run() 没返回时被析构，Qt 不是抛异常而是直接 abort —— 进程当场
        # 消失（0xC0000409），用户看到的是"刚打开就崩了"。几万首曲目的扫描要跑几十秒，
        # 这段时间里点关闭就必然踩到（T44）。等不到就交给 main() 的硬退出兜底。
        ui_threads.wait_all(self.CLOSE_WAIT_MS)
        try:
            self.engine.close()
        except Exception:
            pass
        super().closeEvent(event)



