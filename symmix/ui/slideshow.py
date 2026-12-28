"""右侧图片墙：完全随机播放 + 多种切换动画。"""
from __future__ import annotations

import math
import os
import random

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QImageReader,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from .. import theme, typography
from ..favorites import path_key
from . import text_style
from .i18n import tr

TRANSITIONS = [
    # 「随机」是默认值，所以后缀写「（默认）」（T94）：设置里那一项原来叫「随机（每次不同）」，
    # 和旁边配色下拉框的「随机（默认）」写法不一致 —— 用户点名要对齐成「随机切换（默认）」。
    ("random", "随机切换（默认）"),
    ("fade", "淡入淡出"),
    ("slide", "左右滑动"),
    ("slide_up", "上下滑动"),
    ("push", "推入推移"),
    ("zoom", "缩放推近"),
    ("crosszoom", "缩放交叉"),
    ("circle", "圆形扩散"),
    ("rotate", "旋转切入"),
    ("blinds", "横向百叶"),
    ("vblinds", "竖向百叶"),
    ("checker", "棋盘格"),
    ("wipe", "对角擦除"),
    ("curtain", "幕布"),
    ("flash", "闪白"),
    ("flip", "翻页"),
    ("flipv", "上下翻页"),
    ("box", "矩形展开"),
    ("diamond", "菱形展开"),
]
TRANSITION_LABELS = dict(TRANSITIONS)

# 「随机」模式下每张图抽一个具体动画。
# 现在一共有 18 种真实切换（T143 删掉了不算一次性切换的 Ken Burns，补了
# 「矩形展开 / 菱形展开」）：每一条都走「位移 / 剪裁 / 透明度」这三样，
# 单帧开销和原来那 6 种同一个量级，没有一条需要额外降采样或生成噪点图 ——
# 换图是主线程同步解码，40 ms 预算不能被吃穿（见 slideshow._paint_transition）。
RANDOM_POOL = (
    "fade",
    "slide",
    "slide_up",
    "push",
    "zoom",
    "crosszoom",
    "circle",
    "rotate",
    "blinds",
    "vblinds",
    "checker",
    "wipe",
    "curtain",
    "flash",
    "flip",
    "flipv",
    "box",
    "diamond",
)


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


class SlideCaption(QWidget):
    """图片墙**下面**的一行说明：左边完整路径，右边「随机 N 张」。

    为什么从图片里挪出来（用户反馈：那条黑带盖住了照片）——原来这两行字压在
    照片底部的黑色渐隐条（78px）上，竖图、亮照片的下沿等于白白少看一截；
    用户要的是"图片显示跟文字显示分开"。所以现在：图片区只放图片，
    说明文字单独占一行，颜色也改用主题色（不再需要白字压黑带）。
    """

    HEIGHT = 24        # 一整行的固定高度（图片墙底下不许再抢空间）
    PAD = 18           # 左右留白：和图片墙里画面到边框的距离对齐，字不贴边

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._path = ""
        self._count = ""
        self.setFixedHeight(self.HEIGHT)
        # 和左上角副标题一个规矩：宽度交给布局，长路径自己省略中间，
        # 绝不用自己的 sizeHint 把窗口撑大（否则 980 宽也塞不下）。
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

    # ---------------- 外部接口
    def set_caption(self, path: str, count: str = "") -> None:
        """更新这一行（内容没变就不重绘：主窗口每 100ms 会来问一次）。"""
        if (path, count) == (self._path, self._count):
            return
        self._path, self._count = path, count
        # 这里**故意不挂 tooltip**（T45）：路径已经整行画在这一行里了，
        # 鼠标扫过去再弹一个内容一模一样的悬浮框，只是挡住照片、还得多按一次 Esc。
        # （以前挂 `setToolTip(path)` 的理由是"中间省略之后全文还能读到"，但实测
        #  右半栏的宽度足够整条路径；真有超长路径，省略号和文件名也够用户认出来。）
        self.update()

    def caption_text(self) -> str:
        """完整路径（画出来的字读不回来，测试要能断言）。"""
        return self._path

    def count_text(self) -> str:
        """右边那句「随机 N 张 / 已暂停 · 随机 N 张」。"""
        return self._count

    # ---------------- 绘制
    def paintEvent(self, event) -> None:  # noqa: ANN001
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        font = text_style.px_font(self.font(), typography.FONT_CAPTION)
        p.setFont(font)
        metrics = p.fontMetrics()
        w = self.width()
        # 先量右边那句，剩下的宽度全给路径（路径太长就从中间省略，
        # 盘符和文件名两头都留着 —— 同名照片靠目录才分得清）
        count_w = metrics.horizontalAdvance(self._count) if self._count else 0
        avail = max(40, w - self.PAD * 2 - count_w - 12)
        # 现在是画在主题背景上（不是压在照片上），所以用主题的次要文字色，
        # 亮色主题下自动变深灰，不用像以前那样死写白字。
        p.setPen(QPen(QColor(theme.MUTED)))
        p.drawText(
            QRectF(self.PAD, 0, avail, self.HEIGHT),
            Qt.AlignLeft | Qt.AlignVCenter,
            metrics.elidedText(self._path, Qt.ElideMiddle, avail),
        )
        if self._count:
            p.drawText(
                QRectF(w - self.PAD - count_w, 0, count_w, self.HEIGHT),
                Qt.AlignRight | Qt.AlignVCenter,
                self._count,
            )
        p.end()


class SlideshowWidget(QWidget):
    # 暂停状态变了（右下角按钮 / 主窗口调用 set_paused）：主窗口据此同步按钮文字和提示。
    pauseChanged = Signal(bool)
    # 某张图已经不在硬盘上（目录被改名 / 移动 / 删除 / 移动硬盘拔掉）。
    # 每张图只报一次、每个目录只报一次（见 `_drop_gone` / `_missing_note`），
    # 主窗口收到后在右半提示条说一句、让用户知道该按 F5 了（T50）。
    imageMissing = Signal(str)

    HISTORY_MAX = 60        # 「◀ 上一张」最多能往回翻多少张（够用，又不会一直涨内存）
    ROTATION_STEP = 90      # 「↺ 逆时针 / ↻ 顺时针」每次转多少度
    # 滚轮缩放（T139）：1× 是原来的「适应 / 填充」显示；往上放大最多 8×。
    # 这些常量集中在一处，觉得 8× 太糊 / 太占内存只改这里。
    ZOOM_MAX = 8.0
    ZOOM_STEP = 1.25        # 滚轮一格放大的倍数（8 格左右到顶）
    ZOOM_EPS = 1e-4         # 浮点比较：差别小于这个数就当「没变」（不暂停、不重绘）
    # 放大时单独解码一张高分辨率细节图（只留当前这一张，不进轮播缓存）。
    # 4096 是边长上限：1200 万像素手机照的原图约 4000×3000，刚好够 8× 看细节；
    # 再大就压到 4096 以内，避免一张图吃掉几百 MB。
    DETAIL_MAX_SIDE = 4096
    # 这一张显示出来之后，**静一会儿**再去预解码下一张（见 `_prefetch_next` / T57）。
    # 不能是 0：切换动画正在跑的时候去解码，会把这 0.8 秒的动画卡成幻灯片；
    # 也不能太长：用户看完一张随手按「下一张」，那时候还没预热好就等于没做。
    PREFETCH_DELAY_MS = 120

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(260)
        self.setMinimumHeight(220)
        # 光标**故意不做成小手**：左键点图片没有任何动作（翻页只用下面「◀ 上一张 / 下一张 ▶」），
        # 画个小手等于骗用户“这里能点”（T45）。
        # 点图片仍要能拿到键盘焦点（这样 Esc / 空格之类的键不会继续落在搜索框里）；
        # 只是 **Delete 已经不删图了**（T81：误触一次照片就进回收站了）。
        self.setFocusPolicy(Qt.ClickFocus)
        # 光标钉成普通箭头：图片墙不是按钮，鼠标停在照片上不该出现小手
        # （小手＝"这里能点"，而点下去什么都不会发生，T45）。
        # 显式写死而不靠"默认就是箭头"：万一以后外面套了带 cursor 的容器、
        # 或者 QSS/父控件继承了别的手型，这一行能兜住，测试也能直接断言。
        self.setCursor(Qt.ArrowCursor)
        # 整块图片墙**不挂 tooltip**（T45 续）：下面那排按钮的名字已经写清了每一下干什么，
        # 鼠标在照片上停两秒就弹一大段操作说明，只会挡住画面、还得按 Esc 才消失 ——
        # 用户原话"时不时弹出来晃眼睛"。真有不懂的，按钮文字本身就是说明书。

        self._images: list[str] = []
        # 全集（扫目录那一刻的快照，顺序在 `set_images` 里已经打乱过一次）。
        # 「只看收藏」= 它的一个子集；来回切视图**不重新洗牌** —— 用户切回「全部」
        # 看到的还是原来那套顺序，不会觉得"又换了一批图"（T86）。
        self._all_images: list[str] = []
        # 收藏清单（规范化后的路径键）与「只看收藏」开关：由主窗口推进来，
        # 图片墙自己不读文件、不写配置（收藏是 `favorites.json`，见 symmix/favorites.py）。
        self._fav_keys: set[str] = set()
        self._fav_only = False
        # 备注清单（同样是路径键）与「只看备注」开关（T140）：和收藏筛选互斥，
        # 同一时刻只有一种筛选生效；备注本身存 `notes.json`（见 symmix/notes.py）。
        self._note_keys: set[str] = set()
        self._notes_only = False
        self._pool: list[str] = []
        self._cache: dict[tuple[str, int, int], QPixmap | None] = {}
        # 「解码 + 缩放」的结果和「铺到画布上」的结果**分两本账**（T70）：
        # 前者只跟尺寸 / fit / 旋转有关，与主题无关，所以换暗 / 亮主题时可以继续用；
        # 后者把留白底色 `theme.IMAGE_BG` 烤进像素了，换主题必须重做。
        # 合并成一本账的后果：点一下「亮 / 暗」就要把眼前这张（+ 下一张）**重新解一遍
        # JPEG**（一张 1200 万像素手机照 40 ms，两张就是 ~100 ms），这段时间主线程
        # 一直攥着 GIL，音频回调抢不到时间片 → 用户听到的是"一点按钮音乐就卡一下"。
        self._src: dict[tuple[str, int, int], QPixmap | None] = {}
        # 缓存上限与预解码档位（配置 image_cache / image_prefetch）：
        # 每张缩放好的位图 ≈ 窗口面积 × 4 字节（900×620 ≈ 2.2 MB），所以上限做成可调的
        # 4~24；预解码 0/1/2 = 关闭 / 只下一张 / 下一张 + 上一张。
        self._cache_limit = 8
        self._prefetch = 2

        # 看过的图片栈：右下角「◀ 上一张」就靠它往回翻（上限 HISTORY_MAX，别无限涨）
        self._history: list[str] = []
        # **退回去的那条路**：「◀ 上一张」把眼前这张压进这里，「下一张 ▶」先把它取回来。
        # 需求原话：音乐那边 A→B→C 退回到 B 之后，再前进**一定**回到 C；
        # 图片墙原来退回去再前进是**重新掷一次骰子**（池子里随机抽一张，可能跳到 E），
        # 同一个界面两套规矩让人不敢按（T53）。现在两边一致：
        # 退回来的路先走完，走完了才去池子里抽新的（新抽的一张会把这条路作废 —— 浏览器语义）。
        self._forward: list[str] = []

        self._cur: QPixmap | None = None
        self._cur_path = ""
        self._next: QPixmap | None = None
        self._next_path = ""
        self._transition: str | None = None
        self._transition_name = "fade"
        self._fit = "contain"          # contain=完整显示整张图 / cover=铺满裁切
        self._t = 0.0
        self._elapsed = 0.0
        self._interval = 4.0
        self._anim_duration = 0.8
        self._paused = False
        self._bad: set[str] = set()
        self._ticks = 0
        # 已经提示过「这个目录不在硬盘上了」的目录（规范化后的绝对路径）。
        # 轮播每 8 秒就会撞到下一张失效的图，同一个目录一屏能撞十几次 ——
        # 不去重就等于把提示条变成刷屏器（T50）。
        self._noticed_dirs: set[str] = set()
        # 墙上现在没图，且原因是"文件已经不在硬盘上"（不是"还没添加目录"）：
        # 画一句能对得上原因的话，别让用户看到一个空墙去想"我是不是把目录弄丢了"。
        self._gone_hint = False
        # 当前这张图额外转了多少度（0 / 90 / 180 / 270）。
        # 「只对当前这张生效」是需求本身：用户转的是"我想这样看这一张"，
        # 换图（前进 / 后退 / 删图 / 换目录）必须回到照片本来的方向，所以**不持久化**，
        # 换图时由 `_reset_rotation()` 清零。`_rotation_path` 记住这份角度属于哪张图，
        # 万一有哪条换图路径漏了清零，也不会把角度错安到别人头上（见 T38）。
        self._rotation = 0
        self._rotation_path = ""

        # 滚轮缩放 / 放大后拖动（T139）：也只对当前这张生效，全部只在内存里。
        # `_zoom` = 1.0 时完全走原来的 `_pixmap / _compose` 路径（动画 / 预解码不变）；
        # `_zoom > 1` 时改画单独解码的 `_zoom_detail`（高分辨率，只留这一张）。
        # `_zoom_pan` 是屏幕像素平移量，含义见 `_paint_zoomed` / `_clamp_pan`。
        self._zoom = 1.0
        self._zoom_pan = QPointF(0.0, 0.0)
        self._zoom_detail: QPixmap | None = None
        self._zoom_detail_path = ""
        self._zoom_detail_rotation = 0
        self._dragging = False
        self._drag_origin = QPointF()
        self._drag_start_pan = QPointF()

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

        # 「下一张」的预解码（T57）：换图是**主线程同步**解码（一张 1200 万像素的手机照
        # 要 40 ms 左右，2400 万像素的相机照更久），点下去先卡一下、动画才开始 ——
        # 用户看到的是"按钮反应慢半拍"。所以每张显示好、静下来之后就先把下一张算进缓存，
        # 真按的时候只剩一次查表（实测 0.01 ms）。
        # 用 singleShot 定时器而不是当场解码：不能让这 40 ms 落在切换动画中间。
        self._prefetch_timer = QTimer(self)
        self._prefetch_timer.setSingleShot(True)
        self._prefetch_timer.setInterval(self.PREFETCH_DELAY_MS)
        self._prefetch_timer.timeout.connect(self._prefetch_next)

    # ---------------- 外部接口
    def set_images(self, paths: list[str], *, randomize: bool = True, start_path: str = "") -> None:
        """设置图片集合（默认打乱，完全随机播放）。

        start_path：如果这张图还在集合里，就作为第一张显示（恢复上次看到的图）。
        """
        # 上一轮读不出来的路径要重新给机会：目录改名又改回来、移动硬盘重新插上之后，
        # 那些图其实又在了 —— `_bad` 不清就会把它们永远挡在墙外（只有重启才恢复，
        # 用户看到的是"我明明有 64000 张图，墙上只有 3 张"，T50）。
        # 只放回"现在确实存在"的那些：真损坏的文件继续留在 `_bad` 里跳过。
        self._bad = {p for p in self._bad if not os.path.isfile(p)}
        images = [p for p in paths if p not in self._bad]
        if randomize:
            random.shuffle(images)
        # 先记下全集，再按「只看收藏 / 只看备注」算出真正可见的那一部分：
        # 顺序只在这里打乱一次，之后切视图都是"从同一个顺序里挑子集"。
        self._all_images = images
        self._images = self._visible_images
        self._pool = list(self._images)
        self._history = []          # 换了一套图，之前的“看过的图片”就不再适用了
        self._forward = []          # 「能前进的那条路」同理：图都换了，回去也没意义
        self._cache.clear()
        self._src.clear()           # 换了一整套图：解码缓存也不必留着
        self._cur = None
        self._next = None
        self._transition = None
        self._t = 0.0
        self._elapsed = 0.0
        self._cur_path = ""
        self._next_path = ""
        self._gone_hint = False     # 换了一整套图：上一轮的"文件不见了"提示到此为止
        self._reset_rotation()      # 换了一整套图：连"这张转过多少度"也一起忘掉
        self._reset_zoom()          # 缩放 / 拖动也只属于上一轮那张图
        if self._images:
            restored = False
            if start_path and start_path in self._pool:
                self._pool.remove(start_path)
                pm = self._pixmap(start_path)
                if pm is not None:
                    self._cur = pm
                    self._cur_path = start_path
                    restored = True
            if not restored:
                self._show_first()
        self._schedule_prefetch()   # 墙上刚有了图：静一下就把下一张先算好（T57）
        self.update()

    @property
    def _visible_images(self) -> list[str]:
        """按「只看收藏 / 只看备注」从全集里挑出可见的那一部分（顺序照抄全集）。

        三种筛选**互斥**：全部 / 只看收藏 / 只看备注，只有一个生效。
        """
        out = list(self._all_images)
        if self._fav_only:
            out = [p for p in out if path_key(p) in self._fav_keys]
        elif self._notes_only:
            out = [p for p in out if path_key(p) in self._note_keys]
        return out

    @property
    def favorites_only(self) -> bool:
        return bool(self._fav_only)

    @property
    def notes_only(self) -> bool:
        return bool(self._notes_only)

    @property
    def total_images(self) -> int:
        """全集有多少张（筛选筛空时用来分清「没有符合条件的」还是「压根没图」）。"""
        return len(self._all_images)

    def set_favorites(self, paths) -> None:  # noqa: ANN001
        """告诉图片墙「哪些图被收藏了」（由主窗口在点 ♥ / 重扫之后推进来）。

        控件只存路径键、不碰 favorites.json：脏活都在 `symmix/favorites.py` 里，
        无头测试也能单独喂一份清单进来。
        """
        self._fav_keys = {path_key(p) for p in (paths or [])}
        self._apply_favorites()

    def set_favorites_only(self, on: bool) -> bool:
        """切「只看收藏」，返回切换之后的状态（True = 只看收藏）。

        三种筛选互斥：打开收藏筛选时自动关掉备注筛选（用户明确说不需要交集）。
        """
        on = bool(on)
        changed = False
        if on and self._notes_only:
            self._notes_only = False
            changed = True
        if on != self._fav_only:
            self._fav_only = on
            changed = True
        if changed:
            self._apply_favorites()
        return on

    def set_notes(self, paths) -> None:  # noqa: ANN001
        """告诉图片墙「哪些图有文字备注」（T140；由主窗口在保存 / 清除备注之后推进来）。"""
        self._note_keys = {path_key(p) for p in (paths or [])}
        self._apply_favorites()

    def set_notes_only(self, on: bool) -> bool:
        """切「只看备注」，返回切换之后的状态（True = 只看有备注的）。

        三种筛选互斥：打开备注筛选时自动关掉收藏筛选。
        """
        on = bool(on)
        changed = False
        if on and self._fav_only:
            self._fav_only = False
            changed = True
        if on != self._notes_only:
            self._notes_only = on
            changed = True
        if changed:
            self._apply_favorites()
        return on

    def _apply_favorites(self) -> None:
        """按新的筛选重算可见集合；正在显示的那张不在里面就立刻换一张。

        四件事必须一起做，少一件用户就会看到怪画面：
        ① 可见清单 / 取图池 / 前进后退栈**跟着一起变**（留着已取消收藏的路径，
           用户点「下一张」还能翻回那张已经说好不看了的图；反过来切回「显示全部」时
           池子必须立刻补进剩下的图，否则先放完收藏才轮到别人，T88）；
        ② 眼前这张失效 → 清空并马上补一张（否则它一直停在屏幕上）；
        ③ 正在过渡的那张失效 → 直接取消过渡（别把一张不该出现的图淡进来）；
        ④ 自动轮播重新计时 + 重排预热（池子变了，预热候选也跟着变，T57）。
        """
        old_visible = self._images
        self._images = self._visible_images
        keep = {path_key(p) for p in self._images}
        # 池子要跟着"可见集合变大"一起补货（T88）。原来这里只做减法
        # （`[p for p in pool if key in keep]`），收窄是对的，但**放宽**时池子里
        # 只有原来那几个收藏的剩余部分 —— 用户点「显示全部」之后按「下一张」，
        # 剩下的 4 张收藏会一张一张先放完，才轮到别的图（他报的就是这个）。
        # 音乐侧没有这个毛病：那边按列表下标走，视图一换，`next_index()` 立刻回到全集。
        # 补进去的必须是"这个视图下还没看过的图"，补完重洗一次：
        # 池子本来就是一副洗好的牌（`set_images` / `_take_path` 补牌时都洗），
        # 不重洗就会把"新露出来的图"整段排在收藏后面，看起来还是先放收藏。
        widened = len(self._images) > len(old_visible)
        self._pool = [p for p in self._pool if path_key(p) in keep]
        if widened:
            seen = {path_key(p) for p in self._pool}
            seen |= {path_key(p) for p in self._history}
            seen |= {path_key(p) for p in self._forward}
            if self._cur_path:
                seen.add(path_key(self._cur_path))
            if self._next_path:
                seen.add(path_key(self._next_path))
            self._pool.extend(p for p in self._images if path_key(p) not in seen)
            random.shuffle(self._pool)
        self._history = [p for p in self._history if path_key(p) in keep]
        self._forward = [p for p in self._forward if path_key(p) in keep]
        if self._next_path and path_key(self._next_path) not in keep:
            self._next = None
            self._next_path = ""
            self._transition = None
            self._t = 0.0
        self._elapsed = 0.0
        if self._cur_path and path_key(self._cur_path) not in keep:
            self._cur = None
            self._cur_path = ""
            self._next = None
            self._next_path = ""
            self._transition = None
            self._t = 0.0
            self._reset_rotation()
            self._reset_zoom()
            self._gone_hint = False
            if self._images:
                self._show_first()
            else:
                self.update()
            return
        if not self._cur_path and self._images:
            # 之前墙上被筛空了（收藏的那一张刚被取消收藏）→ 现在又有图了，立刻补一张。
            # 漏了这一步：切回「显示全部」只重算了一遍清单，屏幕上还是黑的（T86）。
            self._show_first()
        self._schedule_prefetch()
        self.update()

    @property
    def image_count(self) -> int:
        return len(self._images)

    @property
    def current_path(self) -> str:
        """当前显示的图片路径（没有图片时为空串）。"""
        return self._cur_path

    def set_interval(self, seconds: float) -> None:
        self._interval = max(1.0, float(seconds))

    def set_cache_limit(self, count) -> int:
        """设置图片缓存上限（配置 image_cache，4~24 张），返回真正生效的值。

        每张缩放好的位图 ≈ 窗口面积 × 4 字节，所以这个数字既是"翻页顺不顺"，
        也是"占多少内存"；两条都让用户看得见（设置窗口里有这个数字）。
        """
        try:
            value = int(count)
        except (TypeError, ValueError):
            value = 8
        self._cache_limit = max(4, min(24, value))
        # 调小了要立刻瘦身（否则要等下一次 `_pixmap` 才淘汰，用户看到的内存数字对不上）
        while len(self._cache) > self._cache_limit:
            self._cache.pop(next(iter(self._cache)))
        while len(self._src) > max(4, self._cache_limit):
            self._src.pop(next(iter(self._src)))
        return self._cache_limit

    @property
    def cache_limit(self) -> int:
        return int(self._cache_limit)

    def set_prefetch(self, level) -> int:
        """设置预解码档位：0 关闭 / 1 只下一张 / 2 下一张 + 上一张（配置 image_prefetch）。

        关掉时要顺手取消已排好的那一次，否则"关掉了还会偷偷解码"。
        """
        try:
            value = int(level)
        except (TypeError, ValueError):
            value = 2
        self._prefetch = max(0, min(2, value))
        if self._prefetch <= 0:
            self._prefetch_timer.stop()
        else:
            self._schedule_prefetch()
        return self._prefetch

    @property
    def prefetch_level(self) -> int:
        return int(self._prefetch)


    def set_transition(self, name: str) -> None:
        self._transition_name = name if name in TRANSITION_LABELS else "fade"

    @property
    def transition(self) -> str:
        return self._transition_name

    @property
    def fit(self) -> str:
        return self._fit

    def set_fit(self, fit: str) -> None:
        """contain：按窗口比例完整显示整张图（不裁切）；cover：铺满窗口、超出部分裁切。"""
        fit = fit if fit in ("contain", "cover") else "contain"
        if fit == self._fit:
            return
        self._fit = fit
        self._cache.clear()
        self._src.clear()          # 缩放方式变了：解码出来的那张也不能用了
        self._reset_zoom()         # 适应 / 填充的画面几何变了，旧的缩放与平移不再适用
        self._apply_current_rotation()
        if self._next_path and self._next is not None:
            self._next = self._pixmap(self._next_path)
        self._schedule_prefetch()   # 缓存刚被清空：按新尺寸重新预热下一张（T57）
        self.update()

    def refresh_theme(self) -> None:
        """主题（暗 / 亮）换了：把缓存里那些"按旧底色合成好"的图全部丢掉重做。

        图片本身没变，但 `_compose()` 已经把留白底色烤进 QPixmap 了 —— 不重合成，
        亮色主题下照片四周会留着一圈深色边框（看得见，也很难看）。

        **只清合成缓存 `_cache`，绝不清解码缓存 `_src`**（T70）：清掉它等于每次点
        「亮 / 暗」都把眼前这张（+ 下一张）重新解一遍 JPEG，主线程连着卡上百毫秒，
        音频回调抢不到 GIL → 用户听到"切个主题音乐就卡一下"。这里只重铺两块画布。
        """
        self._cache.clear()
        self._apply_current_rotation()
        if self._next_path and self._next is not None:
            self._next = self._pixmap(self._next_path)
        self._schedule_prefetch()   # 缓存刚被清空：按新主题重新预热下一张（T57）
        self.update()

    def set_paused(self, paused: bool) -> None:
        """暂停 / 继续轮播。暂停时画面定住（正在跑的切换动画会走完，之后不再换图）。

        状态真的变了才发 pauseChanged：右下角按钮和主窗口内部（比如设置变了要停住）
        都走这一个入口，按钮文字与提示因此不用自己维护“现在该写什么”。
        """
        paused = bool(paused)
        if paused == self._paused:
            return
        self._paused = paused
        self.update()
        self.pauseChanged.emit(paused)

    @property
    def is_paused(self) -> bool:
        return self._paused

    # ---------------- 滚轮缩放 / 放大后拖动（T139）
    @property
    def zoom(self) -> float:
        """当前这张图的缩放倍数（1.0 = 原来的适应 / 填充显示）。"""
        return float(self._zoom)

    @property
    def zoom_percent(self) -> int:
        """给界面显示用的整数百分比（125 = 1.25×）。"""
        return int(round(self._zoom * 100))

    @property
    def is_zoomed(self) -> bool:
        return self._zoom > 1.0 + self.ZOOM_EPS

    @property
    def pan(self) -> QPointF:
        """放大后的屏幕像素平移量（只读副本，测试 / 调试用）。"""
        return QPointF(self._zoom_pan)

    def next_image(self) -> None:
        """立刻切到下一张（右下角「下一张 ▶」，也是唯一的手动前进入口）。

        **有退回来的路就先原路走回去**（`_forward`）：A→B→C 退回到 B 之后再点「下一张」，
        回到的必须是 C —— 和音乐那边「后退再前进回到同一首」完全一致（T53）。
        那条路走完了才去池子里抽新的。

        正在切换途中调用不叠加：等这一轮切换走完再算下一张，
        否则连点十下会把十次切换挤在一起、画面直接跳到最后一张。

        手动翻页要把自动轮播的计时**清零**：用户刚点完就该拿到完整的一个间隔，
        不至于下一秒又被定时器切走（暂停时不累计时间，效果就是“定在这张上”）。
        """
        if self._images and self._transition is None:
            self._elapsed = 0.0
            self._begin_transition()

    def prev_image(self) -> bool:
        """回到上一张看过的图，成功返回 True。

        栈空（刚开始看 / 刚换过图片目录）时什么都不做并返回 False ——
        按钮此时是置灰的，这里只是兜底，不让调用方以为“翻回去了”。
        退回去的时候把眼前这张压进 `_forward`：「下一张 ▶」要能原路回到它，
        而不是从池子里重新抽一张（T53）。
        同样清零计时：往回翻一下也算“用户刚刚操作过”。
        """
        if self._transition is not None or not self._history:
            return False
        # 一路往回找：路径可能已经被删 / 目录被改名（`_pixmap` 会顺手把它摘掉），
        # 用循环而不是递归 —— 历史栈最长 60，但递归版本在这种"整目录都没了"的
        # 场景里每退一张就深一层，没必要冒这个险（T50）。
        found = False
        while self._history:
            path = self._history.pop()
            if path == self._cur_path:
                continue
            pm = self._pixmap(path)
            if pm is None:
                continue
            self._elapsed = 0.0
            # 顺序要紧：先记下“从哪张退回来的”，再 `_begin_show` 改掉 `_cur_path`
            self._push_forward(self._cur_path)
            self._begin_show(path, pm, remember=False)
            found = True
            break
        return found

    @property
    def can_go_back(self) -> bool:
        """还有没有“上一张”可回（右下角按钮据此置灰）。"""
        return bool(self._history)

    # ---------------- 旋转（只对当前这张）
    @property
    def rotation(self) -> int:
        """当前这张图被额外转了多少度（0 / 90 / 180 / 270）；没有图时是 0。"""
        if not self._cur_path or self._rotation_path != self._cur_path:
            return 0
        return self._rotation

    def rotate_current(self, degrees: int = ROTATION_STEP) -> int | None:
        """把**正在显示的这张**图原地转 `degrees` 度（正数=顺时针），返回累计角度。

        需求是"只对当前图片管用，换图之后恢复正常显示"，所以：

        * 角度只记在内存里（`_rotation`），既不写配置也不写文件 —— 关掉程序再开，
          照片还是原来的方向，硬盘上的图一个字节都不会动（`QImage.transformed()`
          在解码后的内存图上做）；
        * 换图一律清零（`_reset_rotation()`，在 `_show_first` / `drop_current` /
          `_begin_show` / `_on_tick` 这些真正改 `_cur_path` 的地方调用），
          连"从「◀ 上一张」退回同一张"也重新算作新的一张。
        切换动画进行中不接受旋转：那时 `_cur` 正在被换掉，转了也留不住，
        返回 None 让调用方知道"这次没转成"。没有图时同样返回 None。
        """
        path = self._cur_path
        if not path or self._transition is not None:
            return None
        if self._rotation_path != path:
            # 防御：正常路径上换图已经清零了，这里兜住"角度还没跟上新图"的瞬间
            self._rotation = 0
            self._rotation_path = path
        step = int(degrees)
        if step % self.ROTATION_STEP:
            step = self.ROTATION_STEP if step > 0 else -self.ROTATION_STEP
        self._rotation = (self._rotation + step) % 360
        # 旋转意味着用户正在仔细看这张图：先回到 1×（旧的缩放 / 平移 / 细节图作废），
        # 再按新角度重新合成；随后自动暂停轮播（T139，用户确认的口径）。
        self._reset_zoom()
        self._cur = self._pixmap(path, self._rotation)
        # 手动操作：自动轮播重新计时，别刚转完就被定时器切走
        self._elapsed = 0.0
        if not self._paused:
            self.set_paused(True)
        self._schedule_prefetch()
        self.update()
        return self._rotation

    def drop_current(self) -> str:
        """把正在显示的这张图从清单里摘掉（文件已经被删了），并立刻接着显示下一张。

        返回被摘掉的路径（当前没有图片时返回空串）。暂停状态保持原样：
        暂停中删图，新的一张会定在那儿 —— 不因为删了一张就把轮播偷偷开起来。
        """
        path = self._cur_path
        if not path:
            return ""
        self._images = [p for p in self._images if p != path]
        self._all_images = [p for p in self._all_images if p != path]
        self._pool = [p for p in self._pool if p != path]
        self._history = [p for p in self._history if p != path]
        self._forward = [p for p in self._forward if p != path]
        self._cache = {k: v for k, v in self._cache.items() if k[0] != path}
        self._src = {k: v for k, v in self._src.items() if k[0] != path}
        self._bad.discard(path)
        self._cur = None
        self._cur_path = ""
        self._next = None
        self._next_path = ""
        self._transition = None
        self._t = 0.0
        self._elapsed = 0.0
        self._reset_rotation()      # 被删的那张转没转过都无所谓了：下一张从头来
        self._reset_zoom()
        self._gone_hint = False     # 用户自己删的，不是"文件不见了"，别改提示文案
        self._show_first()          # 墙上不能空着：直接换成下一张
        self.update()
        return path

    # ---------------- 内部
    def _reset_rotation(self) -> None:
        """换了一张图：旋转只属于"眼前这张"，切走就恢复原样（需求原话）。"""
        self._rotation = 0
        self._rotation_path = ""

    def _reset_zoom(self) -> None:
        """回到 1× 并释放细节图（换图 / 旋转 / 删图 / 切换图片集合时调用，T139）。"""
        self._zoom = 1.0
        self._zoom_pan = QPointF(0.0, 0.0)
        self._zoom_detail = None
        self._zoom_detail_path = ""
        self._zoom_detail_rotation = 0
        self._dragging = False
        self._update_cursor()

    def _update_cursor(self) -> None:
        """光标跟着查看状态走：1× 箭头；放大后张开手；拖动时握紧手（T139）。

        1× **仍然是普通箭头**（T45）：点一下图片本来就什么都不做，小手等于骗用户
        "这里能点"。只有真的放大到可以拖动之后，手型才如实表示"现在能拖"。
        """
        if self._dragging:
            self.setCursor(Qt.ClosedHandCursor)
        elif self.is_zoomed:
            self.setCursor(Qt.OpenHandCursor)
        else:
            self.setCursor(Qt.ArrowCursor)

    def _zoom_base_size(self) -> tuple[float, float]:
        """当前这张图在 1× 下占的宽高（与 `_cur` 的几何一致，供缩放 / 夹紧用）。"""
        detail = self._zoom_detail
        if detail is None or detail.isNull():
            return (0.0, 0.0)
        iw, ih = float(detail.width()), float(detail.height())
        if iw <= 0 or ih <= 0:
            return (0.0, 0.0)
        w = float(max(1, self.width()))
        h = float(max(1, self.height()))
        if self._fit == "cover":
            scale = max(w / iw, h / ih)
        else:
            # 和 `_load_scaled` 的 contain 保持一致：小图最多放大 2 倍
            scale = min(w / iw, h / ih, 2.0)
        return (iw * scale, ih * scale)

    def _clamp_pan(self) -> None:
        """把平移量夹在「不把图片拖出画面」的范围内（T139）。

        某一轴放大后仍比窗口小（含 1.25× 的适应模式）就居中，不许在这条轴上拖；
        放大到超过窗口时，最多拖到图片边缘正好贴住窗口边缘，不露出看不到图的空白。
        """
        if self._zoom <= 1.0 + self.ZOOM_EPS:
            self._zoom_pan = QPointF(0.0, 0.0)
            return
        bw, bh = self._zoom_base_size()
        w = float(max(1, self.width()))
        h = float(max(1, self.height()))
        max_x = max(0.0, (bw * self._zoom - w) / 2.0)
        max_y = max(0.0, (bh * self._zoom - h) / 2.0)
        x = max(-max_x, min(max_x, self._zoom_pan.x()))
        y = max(-max_y, min(max_y, self._zoom_pan.y()))
        self._zoom_pan = QPointF(x, y)

    def _load_zoom_detail(self, path: str, rotation: int) -> QPixmap | None:
        """按需解码一张高分辨率细节图（只给放大查看用，不进 `_cache / _src`）。"""
        try:
            reader = QImageReader(path)
            reader.setAutoTransform(True)
            size = reader.size()
            if (
                size.isValid()
                and size.width() > 0
                and size.height() > 0
                and max(size.width(), size.height()) > self.DETAIL_MAX_SIDE
            ):
                reader.setScaledSize(
                    size.scaled(
                        self.DETAIL_MAX_SIDE,
                        self.DETAIL_MAX_SIDE,
                        Qt.KeepAspectRatio,
                    )
                )
            image = reader.read()
            if image.isNull():
                return None
            image = self._rotate_image(image, rotation)
            return QPixmap.fromImage(image)
        except Exception:
            return None

    def _ensure_zoom_detail(self) -> bool:
        """确保放大用的细节图已经就位（路径 / 角度变了就重解一次）。"""
        path = self._cur_path
        if not path:
            return False
        rotation = self.rotation
        if (
            self._zoom_detail is not None
            and self._zoom_detail_path == path
            and self._zoom_detail_rotation == rotation
        ):
            return True
        detail = self._load_zoom_detail(path, rotation)
        if detail is None:
            if not os.path.isfile(path):
                self._drop_gone(path)
            return False
        self._zoom_detail = detail
        self._zoom_detail_path = path
        self._zoom_detail_rotation = rotation
        return True

    def wheelEvent(self, event) -> None:  # noqa: ANN001
        """滚轮缩放：以鼠标位置为锚点，1× → `ZOOM_MAX`；真的变了才自动暂停（T139）。"""
        if not self._cur_path or self._transition is not None:
            event.ignore()
            return
        delta = event.angleDelta().y()
        if not delta:
            delta = event.pixelDelta().y()
        if not delta:
            event.accept()
            return
        old = self._zoom
        new = old * (self.ZOOM_STEP ** (delta / 120.0))
        new = max(1.0, min(self.ZOOM_MAX, new))
        if abs(new - old) <= self.ZOOM_EPS:
            # 已经 1× 还往下滚（不能再缩小）：不改变状态、不暂停（用户确认的口径）
            event.accept()
            return
        if new > 1.0 + self.ZOOM_EPS and not self._ensure_zoom_detail():
            event.accept()
            return
        w = float(max(1, self.width()))
        h = float(max(1, self.height()))
        pos = event.position()
        cursor = QPointF(
            max(0.0, min(w, float(pos.x()))),
            max(0.0, min(h, float(pos.y()))),
        )
        center = QPointF(w / 2.0, h / 2.0)
        v = cursor - center
        # 鼠标下面那个「基准图坐标」在缩放前后必须还在鼠标下面（以鼠标为锚点）。
        world = (v - self._zoom_pan) / old
        self._zoom = new
        self._zoom_pan = v - world * new
        # 放大查看期间不预解码下一张（那 40ms 会卡住拖动 / 缩放）
        self._prefetch_timer.stop()
        if new <= 1.0 + self.ZOOM_EPS:
            self._reset_zoom()
            self._schedule_prefetch()   # 回到 1×：续上「静一下预热下一张」
        else:
            self._clamp_pan()
            self._update_cursor()
        # 用户正在仔细看这张：自动暂停；下一张 / 上一张不在这里动 timer。
        if not self._paused:
            self.set_paused(True)
        self.update()
        event.accept()

    def _paint_zoomed(self, p: QPainter, w: int, h: int) -> bool:
        """画放大后的当前图（用细节图 + 平移缩放矩阵）；没有细节图时返回 False。"""
        detail = self._zoom_detail
        if detail is None or detail.isNull():
            return False
        bw, bh = self._zoom_base_size()
        if bw <= 0 or bh <= 0:
            return False
        x = (w - bw) / 2.0
        y = (h - bh) / 2.0
        p.save()
        p.translate(w / 2.0 + self._zoom_pan.x(), h / 2.0 + self._zoom_pan.y())
        p.scale(self._zoom, self._zoom)
        p.translate(-w / 2.0, -h / 2.0)
        p.drawPixmap(
            QRectF(x, y, bw, bh),
            detail,
            QRectF(0.0, 0.0, float(detail.width()), float(detail.height())),
        )
        p.restore()
        return True

    def _take_forward_path(self) -> str | None:
        """「下一张」要先走完的那条**退回来的路**（T53）。

        和音乐完全一致：A→B→C 退回到 B 之后再前进，回到的必须是 C，
        不能"重新掷一次骰子"从池子里抽一张（抽到 E 的话用户再也找不回 C）。
        失效的条目顺手跳过：文件被删 / 目录被改名（`_drop_gone`）、
        解码失败（`_bad`）—— 这条路是"记忆"，记忆里的图没了就该继续往前走。
        用循环而不是递归，理由同 `_take_path`（整目录失效时深度 = 张数）。
        """
        while self._forward:
            path = self._forward.pop()
            if path == self._cur_path:
                continue
            if path in self._bad:
                continue
            if self._drop_gone(path):
                continue
            return path
        return None

    def _push_forward(self, path: str) -> None:
        """「◀ 上一张」退走时把眼前这张记进来，供「下一张 ▶」原路回去。"""
        if not path:
            return
        if self._forward and self._forward[-1] == path:
            return
        self._forward.append(path)
        if len(self._forward) > self.HISTORY_MAX:
            del self._forward[: len(self._forward) - self.HISTORY_MAX]

    def _show_first(self) -> None:
        path = self._take_path()
        if path:
            self._cur = self._pixmap(path)
            self._cur_path = path
            self._elapsed = 0.0
            if self._cur is not None:
                self._gone_hint = False
            self._reset_rotation()
            self._reset_zoom()
            self._schedule_prefetch()   # 立刻就有了一张：静一下预热下一张（T57）

    def _take_path(self) -> str | None:
        for _ in range(len(self._images) + 1):
            if not self._pool:
                self._pool = list(self._images)
                random.shuffle(self._pool)
            if not self._pool:
                return None
            path = self._pool.pop()
            if path in self._bad:
                continue
            # 文件已经不在硬盘上（目录被改名 / 移动 / 移动硬盘拔掉）：摘掉并说一次，
            # 别把一张"其实已经不存在"的图交给调用方去显示（T50）。
            if self._drop_gone(path):
                continue
            return path
        return None

    def _pixmap(self, path: str, rotation: int = 0) -> QPixmap | None:
        """按窗口尺寸（+ 可选旋转角度）取一张合成好的图，带缓存。

        `rotation` 只由"当前这张图"传进来（`rotate_current` / `_apply_current_rotation`）；
        下一张图永远是 0 度 —— 新的一张按它本来的方向显示。

        两步分开（T70）：`_scaled()` 负责解码 + 旋转 + 缩放（主题无关、跨主题可复用），
        `_compose()` 才把留白底色铺上去。换主题时只需要重跑第二步。
        """
        rotation = int(rotation) % 360
        if rotation % 90:            # 只支持 90 的整数倍，奇怪的角度当没转
            rotation = 0
        key = (path, self.width(), self.height(), self._fit, rotation)
        if key in self._cache:
            return self._cache[key]
        src = self._scaled(path, rotation)
        if src is None:
            # 读不出来有两种原因，处理方式不同：
            # * 文件还在但内容坏 / 被占用 —— 记进 `_bad`，本次运行里跳过它；
            # * 文件已经不在硬盘上 —— 顺手从清单 / 缓存 / 说明行里摘掉并通知主窗口
            #   （`_drop_gone`）；否则画面会定在这张的旧像素上，而底下那行说明
            #   还在写一条已经不存在的路径（T50）。
            self._bad.add(path)
            self._drop_gone(path)
            return None
        # cover 是"铺满并裁切"：解码时已经按窗口比例裁好，不需要画布留白
        pm = src if self._fit == "cover" else self._compose(src, self.width(), self.height())
        # 超上限时**只淘汰最老的那一张**，别整表清空：以前是 `clear()`，结果"缓存 8 张"
        # 实际等于"一超过 8 就全没了"，来回翻两张图时每张都要重解码一遍。
        while len(self._cache) >= max(1, int(self._cache_limit)):
            self._cache.pop(next(iter(self._cache)))
        self._cache[key] = pm
        return pm

    def _scaled(self, path: str, rotation: int = 0) -> QPixmap | None:
        """取「解码 + 旋转 + 缩放」之后的图（**不含留白底色**），带缓存。

        这本缓存是换主题不卡音的关键（T70）：它只跟路径 / 窗口尺寸 / fit / 旋转角
        有关，主题变了照样有效，所以 `refresh_theme()` 只清合成缓存、不清这本。
        """
        rotation = int(rotation) % 360
        key = (path, self.width(), self.height(), self._fit, rotation)
        if key in self._src:
            return self._src[key]
        pm = self._load_scaled(path, rotation)
        if pm is None:
            return None
        # 上限跟着 `image_cache` 走，但至少留 4 张：眼前这张、下一张、上一张、
        # 再加上刚看过的那张 —— 少了就等于"翻两下又要重解码"。
        limit = max(4, int(self._cache_limit))
        while len(self._src) >= limit:
            self._src.pop(next(iter(self._src)))
        self._src[key] = pm
        return pm

    # ---------------- 「下一张」预解码（T57）
    def _schedule_prefetch(self) -> None:
        """安排一次"静下来之后预解码下一张"。重复调用只会保留最早那一次。

        触发点都是"眼前这张图 / 图片清单刚变过"的地方（`set_images` / `_show_first` /
        切换动画结束 / `resizeEvent` / `set_fit` / `refresh_theme`）——
        缓存刚被清空时也要重来一次，否则按新尺寸看的第一张还是裸的。
        """
        if self._prefetch_timer.isActive():
            return
        if self.is_zoomed:
            return      # 放大查看期间不预热下一张（T139），回到 1× 时再续上
        self._prefetch_timer.start()

    def _prefetch_candidate(self) -> str:
        """**猜**下一张会是哪张（只读：不 pop 池子、不动历史栈）。

        顺序必须和 `_begin_transition()` 一致，否则预热的是另一张、等于白解码：
        ① 「退回来的路」非空 → 它才是下一张（T53 的回路栈优先）；
        ② 否则池子从**末尾** pop（`_take_path` 就是这么取的），所以预热末尾那张。
        """
        if not self._images:
            return ""
        if self._forward:
            return self._forward[-1]
        for path in reversed(self._pool[-3:]):
            if path != self._cur_path and path not in self._bad:
                return path
        return ""

    def _prefetch_next(self) -> None:
        """把"很可能要显示的那一张"提前解码进缓存。

        为什么要预解码：换图是主线程同步解码（1200 万像素的照片约 40 ms，
        2400 万像素的相机照更久），点「下一张」先卡这一下、动画才开始，手感是
        "按钮慢半拍"；轮播每 8 秒也来一次这个卡顿。预热之后真按下去只剩一次查表。

        几条自我约束：
        * **切换动画正在跑就不做**：这 40 ms 塞进 0.8 秒的动画里会卡成幻灯片，
          `_on_tick` 会在动画结束时重新安排一次；
        * 先 `os.path.isfile()` 再解码：文件已经被删 / 目录被改名时**不**在这里
          解码（那是 T50 的事，等真该显示它的时候由 `_pixmap` → `_drop_gone` 处理），
          否则预热会先替下一张报一条"文件不见了"，用户会以为是自己弄丢的；
        * 缓存里已经有就不重复解码（同一尺寸 / 同一 fit 才算命中）。
        """
        if self._transition is not None or not self._images:
            return
        if self.is_zoomed:
            return
        if self._prefetch <= 0:
            return
        path = self._prefetch_candidate()
        if path:
            if os.path.isfile(path):
                key = (path, self.width(), self.height(), self._fit, 0)
                if key not in self._cache:
                    self._pixmap(path)   # 只往 `_cache` 里填一个 QPixmap，不动任何状态
        # 「下一张 + 上一张」档位：退回方向也先解码好（回退是 `_history` 栈顶那张）。
        # 顺序是有意的：先备"下一张"（轮播和手动翻页都走它），再备"上一张"。
        if self._prefetch >= 2:
            self._prefetch_prev()

    def _prefetch_prev(self) -> None:
        """把「◀ 上一张」会显示的那张先解码好（`_history` 栈顶）。

        和 `_prefetch_next` 一样只读：不 pop 历史栈、不动池子。文件不在硬盘上时
        不在这里处理（那是 `_pixmap` → `_drop_gone` 在真该显示它时的活，T50）。
        """
        if self._transition is not None or self._prefetch < 2 or self.is_zoomed:
            return
        if not self._history:
            return
        path = self._history[-1]
        if not path or path == self._cur_path or path in self._bad:
            return
        if not os.path.isfile(path):
            return
        key = (path, self.width(), self.height(), self._fit, 0)
        if key in self._cache:
            return
        self._pixmap(path)


    def _drop_gone(self, path: str) -> bool:
        """文件已经不在硬盘上了：从各清单 / 缓存里摘掉，清掉说明行，并通知主窗口一次。

        为什么要专门有这个函数：图片清单是**扫目录那一刻的快照**，运行期从不复查
        文件在不在；不摘的话，眼前这张的旧像素会一直挂在墙上（看着"正常播放"），
        说明行还写着 `D:/Symmix/Photos/图片2/IMG_0001.JPG` 这种已经不存在的路径。
        返回 True 表示确实已经不在硬盘上（调用方可跳过这张）。
        """
        if not path or os.path.isfile(path):
            return False
        self._images = [p for p in self._images if p != path]
        self._all_images = [p for p in self._all_images if p != path]
        self._pool = [p for p in self._pool if p != path]
        self._history = [p for p in self._history if p != path]
        self._forward = [p for p in self._forward if p != path]
        self._cache = {k: v for k, v in self._cache.items() if k[0] != path}
        self._src = {k: v for k, v in self._src.items() if k[0] != path}
        self._bad.discard(path)
        if path == self._cur_path:
            # 墙上不能继续演这一张：清空后由主窗口把说明行收起来、把按钮置灰
            self._cur = None
            self._cur_path = ""
            self._elapsed = 0.0
            self._reset_rotation()
            self._reset_zoom()
        if path == self._next_path:
            self._next = None
            self._next_path = ""
        self._gone_hint = True
        self._missing_note(path)
        self.update()
        return True

    def _missing_note(self, path: str) -> None:
        """按**目录**去重地发一次 `imageMissing`：同一屏里十几个失效文件只打扰一次。"""
        folder = os.path.dirname(path) or path
        try:
            key = os.path.normcase(os.path.abspath(folder))
        except (OSError, ValueError):     # 极端路径：宁可多报一次也不许炸
            key = folder
        if key in self._noticed_dirs:
            return
        self._noticed_dirs.add(key)
        self.imageMissing.emit(path)

    def _load_scaled(self, path: str, rotation: int = 0) -> QPixmap | None:
        """解码并缩放一张图；`rotation` 是 90 的整数倍（顺时针）。

        返回的是**图片本身**（没铺留白底色）：底色由 `_compose()` 在 `_pixmap()` 里补，
        这样换主题只要重铺一次画布，不必把 JPEG 重新解一遍（T70）。

        旋转必须发生在**缩放之前**：先按原方向缩到"刚好装下"，转过来就会超出窗口，
        `_compose()` 会把多出来的部分裁掉（竖图变成一条）。所以下面先算"转完之后的
        有效尺寸" `eff`，再按它算缩放比，最后把请求尺寸换回原方向交给 `QImageReader`。
        """
        try:
            reader = QImageReader(path)
            reader.setAutoTransform(True)
            w = max(1, self.width())
            h = max(1, self.height())
            size = reader.size()
            valid = size.isValid() and size.width() > 0 and size.height() > 0
            eff = self._rotated_size(size, rotation) if valid else QSize(0, 0)

            if self._fit == "cover" or not valid:
                if valid:
                    scale = max(w / eff.width(), h / eff.height())
                    fw = max(w, min(int(eff.width() * scale + 0.5), w * 2))
                    fh = max(h, min(int(eff.height() * scale + 0.5), h * 2))
                    reader.setScaledSize(self._rotated_size(QSize(fw, fh), rotation))
                image = reader.read()
                if image.isNull():
                    return None
                image = self._rotate_image(image, rotation)
                return QPixmap.fromImage(image).scaled(
                    w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
                )

            # contain：只解码到「装得下」的尺寸（高分辨率大图也不会爆内存），再合成。
            # 小图最多放大 2 倍，避免糊成一片。
            scale = min(w / eff.width(), h / eff.height(), 2.0)
            fw = max(1, int(eff.width() * scale + 0.5))
            fh = max(1, int(eff.height() * scale + 0.5))
            reader.setScaledSize(self._rotated_size(QSize(fw, fh), rotation))
            image = reader.read()
            if image.isNull():
                return None
            image = self._rotate_image(image, rotation)
            return QPixmap.fromImage(image)
        except Exception:
            return None

    @staticmethod
    def _rotated_size(size: QSize, rotation: int) -> QSize:
        """转 90 / 270 度后宽高互换（这个换算是自反的：换过去、再换回来）。"""
        if int(rotation) % 180 == 90:
            return QSize(size.height(), size.width())
        return QSize(size.width(), size.height())

    @staticmethod
    def _rotate_image(image, rotation: int):  # noqa: ANN001, ANN205
        """把解码出来的 QImage 按 90 的整数倍顺时针转（0 度原样返回）。"""
        rotation = int(rotation) % 360
        if not rotation:
            return image
        return image.transformed(QTransform().rotate(rotation))

    def _apply_current_rotation(self) -> None:
        """按新窗口尺寸 / 新主题重新合成当前这张图，**带上它自己的旋转角**。

        `resizeEvent` / `set_fit` / `refresh_theme` 都走这里：漏掉角度的话，
        用户一改窗口大小，转过 90° 的图会"弹"回原来的方向。
        """
        if self._cur_path:
            self._cur = self._pixmap(self._cur_path, self.rotation)

    def _compose(self, pm: QPixmap, w: int, h: int) -> QPixmap:
        """把「完整显示」的图片居中放到窗口大小的画布上。

        只有图片本身 + 留白：不做同图放大压暗的叠底，也不加边框，
        保证画面里只有一个清晰、完整、不变形的图像。
        留白色走 `theme.IMAGE_BG`：亮色主题下是浅灰（`#e7eaef`，不是纯白 ——
        纯白留白和图片里的白边糊成一片，看不出图到哪儿结束）。
        """
        canvas = QPixmap(w, h)
        canvas.fill(QColor(theme.IMAGE_BG))
        p = QPainter(canvas)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        fw = min(pm.width(), w)
        fh = min(pm.height(), h)
        p.drawPixmap((w - fw) // 2, (h - fh) // 2, fw, fh, pm, 0, 0, fw, fh)
        p.end()
        return canvas

    def _pick_transition(self) -> str:
        """「随机」模式下每次抽一个具体动画。"""
        if self._transition_name == "random":
            return random.choice(RANDOM_POOL)
        return self._transition_name

    def _begin_transition(self) -> None:
        # 循环而不是递归：目录被改名之后，池子里每一张都读不出来，
        # 递归版本会按"图片张数"的深度往下钻（几万张时直接 RecursionError）。
        # 每轮 `_take_path` / `_pixmap` 都会把失效的那张摘掉，所以循环一定会结束。
        while True:
            # 先把"退回来的路"走完（T53）：用户在 B 上按「下一张」，要回到 C。
            # 只有这条路空了才去池子里抽新的 —— 新抽的一张等于"换了一条新路"，
            # 那一刻 `_forward` 本来就是空的，所以浏览器语义自然成立。
            path = self._take_forward_path()
            if path is None:
                path = self._take_path()
            if path is None or path == self._cur_path:
                return
            pm = self._pixmap(path)
            if pm is not None:
                self._begin_show(path, pm)
                return

    def _begin_show(self, path: str, pm: QPixmap, *, remember: bool = True) -> None:
        """从当前这张切到 path（已经在栈里的图也一样，比如「◀ 上一张」）。

        remember=False 用于“往回翻”：退回去的时候不能再把当前这张压回栈里，
        否则「上一张」会在两张图之间来回弹（退到底之后按钮也永远不会置灰）。
        """
        if remember and self._cur_path:
            self._push_history(self._cur_path)
        self._gone_hint = False        # 又有能显示的了：那句"不在硬盘上"该撤掉
        # 换图（手动 / 自动 / 回退）都从 1× 开始：缩放和拖动只属于上一张（T139）。
        self._reset_zoom()
        if self._cur is None:
            self._cur = pm
            self._cur_path = path
            self._elapsed = 0.0
            self._reset_rotation()
            self._schedule_prefetch()   # 立刻显示（没有动画）：静一下预热下一张（T57）
            return
        self._next = pm
        self._next_path = path
        self._transition = self._pick_transition()
        self._t = 0.0
        self._elapsed = 0.0

    def _push_history(self, path: str) -> None:
        """记下“刚看过的那张”，供「◀ 上一张」回退（连续同一个不重复记）。"""
        if not path:
            return
        if self._history and self._history[-1] == path:
            return
        self._history.append(path)
        if len(self._history) > self.HISTORY_MAX:
            del self._history[: len(self._history) - self.HISTORY_MAX]

    def _on_tick(self) -> None:
        step = 0.033
        redraw = False
        if self._transition is not None:
            # 暂停了也让正在跑的这一步切换走完（≤0.8 秒）：把两张图各画一半的样子
            # 定在那儿比“切换完再停”难看得多。走完之后 _elapsed 不再累加，画面就定住了。
            self._t += step / max(0.15, self._anim_duration)
            if self._t >= 1.0:
                self._cur = self._next
                self._cur_path = self._next_path
                self._next = None
                self._transition = None
                self._t = 0.0
                self._reset_rotation()   # 新的一张按它本来的方向显示（转过的只属于上一张）
                self._schedule_prefetch()   # 动画走完了：现在才去预热下一张，不卡这一帧（T57）
            redraw = True
        else:
            self._elapsed += step
            if not self._paused and self._images and self._elapsed >= self._interval:
                self._begin_transition()
                redraw = True
        # 静止画面没必要 30fps 重绘：每 6 帧（约 200ms）刷一次就够了，
        # 省下来的 CPU/GIL 时间留给音频回调。
        self._ticks += 1
        if redraw or self._ticks % 6 == 0:
            self.update()

    def resizeEvent(self, event) -> None:  # noqa: ANN001
        self._cache.clear()
        self._src.clear()           # 缩放尺寸变了：解码缓存（它是按旧尺寸解的）也作废
        self._apply_current_rotation()
        if self.is_zoomed:
            self._clamp_pan()       # 放大查看中改窗口大小：平移范围跟着重算，不丢查看位置
        if self._next_path and self._next is not None:
            self._next = self._pixmap(self._next_path)
        self._schedule_prefetch()   # 缓存刚被清空：按新尺寸重新预热下一张（T57）
        super().resizeEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: ANN001
        # 左键点图片本身**不翻页也不暂停**（T45）：翻页已经有下面两颗按钮了。
        # 唯一保留的副作用是"拿键盘焦点"（免得键还落在别的控件上）；
        # **这不是"准备删图"** —— Delete 键自 T81 起什么都不删。
        # 放大之后（T139）左键改为拖动画面看细节（拖动时换成握紧的小手）。
        if event.button() == Qt.LeftButton:
            self.setFocus(Qt.MouseFocusReason)
            if self.is_zoomed:
                self._dragging = True
                self._drag_origin = QPointF(event.position())
                self._drag_start_pan = QPointF(self._zoom_pan)
                self._update_cursor()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: ANN001
        if self._dragging and self.is_zoomed:
            pos = QPointF(event.position())
            delta = pos - self._drag_origin
            self._zoom_pan = self._drag_start_pan + delta
            self._clamp_pan()
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: ANN001
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self._update_cursor()
            if self.is_zoomed and not self._paused:
                # 兜底：放大查看中松开拖动也算"用户在仔细看"，确保 timer 停着
                self.set_paused(True)
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    # ---------------- 绘制
    def paintEvent(self, event) -> None:  # noqa: ANN001
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        w, h = self.width(), self.height()
        painter.fillRect(0, 0, w, h, QColor(theme.IMAGE_BG))
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 14, 14)
        painter.setClipPath(clip)
        if self._cur is None:
            font = text_style.px_font(self.font(), typography.FONT_SLIDE_EMPTY)
            painter.setFont(font)
            painter.setPen(QPen(QColor(theme.MUTED)))
            if self._gone_hint:
                # 墙上空着的原因不是"没设置目录"，而是"文件已经不在硬盘上"
                # （目录被改名 / 移动 / 移动硬盘拔掉）。照实说，并给出下一步（T50）。
                text = tr("图片已不在硬盘上\n\n目录可能被改名、移动或删除，按 F5 重新扫描")
            elif self._fav_only and self._all_images:
                # 图库里有图，只是**一张收藏都没有**：别写「还没有图片」——
                # 用户会跑去设置里翻目录，而真正要做的是点下面那颗 ♥（T86）。
                text = tr("还没有收藏的图片\n\n点下面那颗 ♥ 把眼前这张加进来")
            elif self._notes_only and self._all_images:
                # 同上：有图、只是一条备注都没有（T140）。
                text = tr("还没有备注的图片\n\n点「备注」给眼前这张写一条")
            elif not self._images:
                text = tr("还没有图片\n\n在「设置 → 图片目录」里添加文件夹")
            else:
                text = tr("图片加载失败")
            painter.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, text)
            painter.end()
            return

        if self.is_zoomed and self._paint_zoomed(painter, w, h):
            painter.end()
            return
        self._paint_current(painter, w, h)
        if self._next is not None and self._transition:
            self._paint_transition(painter, w, h)
        # 说明文字（完整路径 + 随机 N 张）已经搬到图片墙**下面**那一行去了
        # （见 SlideCaption / T39）：画在这里会盖住照片的下沿，用户明确要求分开。
        painter.end()

    def _paint_current(self, p: QPainter, w: int, h: int) -> None:
        p.drawPixmap(0, 0, self._cur)

    def _paint_transition(self, p: QPainter, w: int, h: int) -> None:
        """画一帧切换画面（`t` = 0 是旧图、1 是新图）。

        三种手段只许用 **位移 / 剪裁 / 透明度**（再加一个平移缩放 / 旋转矩阵）：
        换图是主线程同步解码 + 逐帧重绘，40 ms 预算里塞不下"降采样再升采样"（像素化）
        或"每帧生成噪点 / 径向蒙版"（溶解 / 涟漪）那种活 —— 1200 万像素的照片每帧多花
        10 ms 就能看出来卡。所以现在是 18 种真实切换，全是纯 QPainter 变换。
        """
        t = _ease(self._t)
        name = self._transition or "fade"
        cur, nxt = self._cur, self._next
        if cur is None or nxt is None:
            return

        if name == "slide":
            # 两张一起平移：旧图往左走、新图紧跟在后（"一整条胶片在走"）
            p.drawPixmap(int(-w * t), 0, cur)
            p.drawPixmap(int(w * (1.0 - t)), 0, nxt)
        elif name == "slide_up":
            # 竖着的版本：旧图往上走、新图从下面顶上来
            p.drawPixmap(0, int(-h * t), cur)
            p.drawPixmap(0, int(h * (1.0 - t)), nxt)
        elif name == "push":
            # 旧图**钉住不动**，新图从右边推进来盖住它 —— 和 slide（两张一起动）
            # 一眼就能分开：幻灯片的"推片"感就是这个
            p.drawPixmap(0, 0, cur)
            p.drawPixmap(int(w * (1.0 - t)), 0, nxt)
        elif name == "zoom":
            p.drawPixmap(0, 0, cur)
            p.save()
            p.setOpacity(min(1.0, t * 1.25))
            z = 0.90 + 0.10 * t
            p.translate(w / 2.0, h / 2.0)
            p.scale(z, z)
            p.translate(-w / 2.0, -h / 2.0)
            p.drawPixmap(0, 0, nxt)
            p.restore()
        elif name == "crosszoom":
            # 旧图轻轻放大淡出 + 新图从略小放大淡入：像镜头换焦
            p.save()
            p.setOpacity(max(0.0, 1.0 - t))
            z = 1.0 + 0.12 * t
            p.translate(w / 2.0, h / 2.0)
            p.scale(z, z)
            p.translate(-w / 2.0, -h / 2.0)
            p.drawPixmap(0, 0, cur)
            p.restore()
            p.save()
            p.setOpacity(t)
            z2 = 0.94 + 0.06 * t
            p.translate(w / 2.0, h / 2.0)
            p.scale(z2, z2)
            p.translate(-w / 2.0, -h / 2.0)
            p.drawPixmap(0, 0, nxt)
            p.restore()
        elif name == "circle":
            p.drawPixmap(0, 0, cur)
            radius = t * math.hypot(w, h) * 0.55
            clip = QPainterPath()
            clip.addEllipse(QPointF(w / 2.0, h / 2.0), radius, radius)
            p.save()
            p.setClipPath(clip)
            p.drawPixmap(0, 0, nxt)
            p.restore()
        elif name == "rotate":
            # 新图带着 90°→0 的旋转淡入（旧图垫在下面，转出来的空角不会露底）
            p.drawPixmap(0, 0, cur)
            p.save()
            p.setClipRect(QRectF(0, 0, w, h))
            p.setOpacity(min(1.0, t * 1.15))
            p.translate(w / 2.0, h / 2.0)
            p.rotate(90.0 * (1.0 - t))
            z = 1.0 + 0.06 * (1.0 - t)
            p.scale(z, z)
            p.translate(-w / 2.0, -h / 2.0)
            p.drawPixmap(0, 0, nxt)
            p.restore()
        elif name == "blinds":
            # 横向百叶：12 条从左到右依次"落下来"
            p.drawPixmap(0, 0, cur)
            strips = 12
            strip_w = w / strips
            for i in range(strips):
                local = max(0.0, min(1.0, (t - i * 0.03) / 0.62))
                if local <= 0.0:
                    continue
                p.save()
                p.setClipRect(QRectF(i * strip_w, 0, strip_w + 1, h * local))
                p.drawPixmap(0, 0, nxt)
                p.restore()
        elif name == "vblinds":
            # 竖向百叶：同上，条改成竖的、从左往右推开
            p.drawPixmap(0, 0, cur)
            strips = 12
            strip_h = h / strips
            for i in range(strips):
                local = max(0.0, min(1.0, (t - i * 0.03) / 0.62))
                if local <= 0.0:
                    continue
                p.save()
                p.setClipRect(QRectF(0, i * strip_h, w * local, strip_h + 1))
                p.drawPixmap(0, 0, nxt)
                p.restore()
        elif name == "checker":
            # 棋盘格：8×6 个小格按"从左上到右下"的斜线次序逐个长满
            p.drawPixmap(0, 0, cur)
            cols, rows = 8, 6
            cell_w = w / cols
            cell_h = h / rows
            stagger = 0.45            # 第一格和最后一格的启动时间差（占整段的比例）
            for r in range(rows):
                for c in range(cols):
                    delay = stagger * ((c / (cols - 1)) + (r / (rows - 1))) / 2.0
                    local = max(0.0, min(1.0, (t - delay) / (1.0 - stagger)))
                    if local <= 0.0:
                        continue
                    cw = cell_w * local
                    ch = cell_h * local
                    p.save()
                    p.setClipRect(
                        QRectF(
                            c * cell_w + (cell_w - cw) / 2.0,
                            r * cell_h + (cell_h - ch) / 2.0,
                            cw + 1,
                            ch + 1,
                        )
                    )
                    p.drawPixmap(0, 0, nxt)
                    p.restore()
        elif name == "wipe":
            # 对角擦除：新图从左上角的三角形开始铺开，边缘是一条 45° 的斜线
            p.drawPixmap(0, 0, cur)
            span = float(w + h)
            clip = QPainterPath()
            clip.moveTo(0.0, 0.0)
            clip.lineTo(span * t, 0.0)
            clip.lineTo(0.0, span * t)
            clip.closeSubpath()
            p.save()
            p.setClipPath(clip)
            p.drawPixmap(0, 0, nxt)
            p.restore()
        elif name == "curtain":
            # 幕布：中间一条竖缝向两侧拉开（反过来的"舞台闭幕"）
            p.drawPixmap(0, 0, cur)
            p.save()
            p.setClipRect(QRectF(w / 2.0 * (1.0 - t), 0, w * t, h))
            p.drawPixmap(0, 0, nxt)
            p.restore()
        elif name == "flash":
            # 闪白：先把旧图冲到白场、再从白场里显出新的图（像相机快门 / 曝光）
            if t < 0.5:
                p.drawPixmap(0, 0, cur)
                p.fillRect(QRectF(0, 0, w, h), QColor(255, 255, 255, int(255 * (t * 2.0))))
            else:
                p.drawPixmap(0, 0, nxt)
                p.fillRect(QRectF(0, 0, w, h), QColor(255, 255, 255, int(255 * (1.0 - t) * 2.0)))
        elif name == "flip":
            squeeze = abs(math.cos(t * math.pi))
            p.save()
            p.translate(w / 2.0, 0)
            p.scale(max(0.02, squeeze), 1.0)
            p.translate(-w / 2.0, 0)
            p.drawPixmap(0, 0, cur if t < 0.5 else nxt)
            p.restore()
        elif name == "flipv":
            # 上下翻页：和左右翻页同一套余弦压扁，但绕水平轴转（上沿翻到下沿）
            squeeze = abs(math.cos(t * math.pi))
            p.save()
            p.translate(0, h / 2.0)
            p.scale(1.0, max(0.02, squeeze))
            p.translate(0, -h / 2.0)
            p.drawPixmap(0, 0, cur if t < 0.5 else nxt)
            p.restore()
        elif name == "box":
            # 矩形展开：新图从画面正中按矩形向四周长开（旧图垫在下面）
            p.drawPixmap(0, 0, cur)
            cw = max(0.0, w * t)
            ch = max(0.0, h * t)
            p.save()
            p.setClipRect(QRectF((w - cw) / 2.0, (h - ch) / 2.0, cw, ch))
            p.drawPixmap(0, 0, nxt)
            p.restore()
        elif name == "diamond":
            # 菱形展开：新图从中心按菱形铺开；t=1 时四个顶点已越过画框四角，盖满全屏
            p.drawPixmap(0, 0, cur)
            clip = QPainterPath()
            clip.moveTo(w / 2.0, h / 2.0 - h * t)
            clip.lineTo(w / 2.0 + w * t, h / 2.0)
            clip.lineTo(w / 2.0, h / 2.0 + h * t)
            clip.lineTo(w / 2.0 - w * t, h / 2.0)
            clip.closeSubpath()
            p.save()
            p.setClipPath(clip)
            p.drawPixmap(0, 0, nxt)
            p.restore()
        else:
            p.drawPixmap(0, 0, cur)
            p.setOpacity(t)
            p.drawPixmap(0, 0, nxt)
            p.setOpacity(1.0)

    def caption_text(self) -> str:
        """当前这张图的完整路径（不是文件名）。

        文字已经由图片墙下面那行 `SlideCaption` 负责显示，这里保留这个只读入口：
        无头测试要靠它断言"显示的是完整路径、不是文件名"，画出来的字读不回来。
        """
        return self._cur_path



