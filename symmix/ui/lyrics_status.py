"""播放列表行尾的歌词状态图标（在 ♥ 左边）：一眼看出这首歌的歌词是哪一种。

落盘状态来自 `lyrics_store` 的对照表记录（纯映射，不在委托里读文件）：

* `external`     —— 外部现成歌词（旁边 .lrc / 参考目录 / 内嵌标签 / 导入）；
* `generated`    —— 程序本机识别生成的；
* `edited`       —— 用户手改过的副本（优先于上面两种，因为那是最有价值的一份）；
* `instrumental` —— 已分析、判定为纯音乐（没有歌词）；
* `failed`       —— 试过但没结果 / 识别失败（记录里 `state=failed`）。

另外两种是运行期叠加的“正在做什么”（不写进对照表，由主窗口按当前任务叠上去）：

* `analyzing` —— 这首歌正在本机识别（转圈）；
* `queued`    —— 并行识别满员，正在排队等下一个空位（沙漏）。

图标全部用 QPainter 画，颜色取主题的 `TEXT` / `MUTED` / 强调色，亮暗主题自动跟随；
除「失败」保留警示红（语义色）外，其余正常状态一律跟着界面强调色走 ——
强调色在亮色主题下已经由主窗口压暗到与白底 ≥3:1，换主题 / 换配色时图标一起变。
**不接鼠标事件**（它不是按钮，点不到，只负责“说明状态”）。形状是刻意区分开的：
文档 = 外部歌词、竖条波形 = 程序生成、文档+铅笔 = 手改、音符加斜杠 = 纯音乐、
圆圈感叹号 = 失败、开口圆环转圈 = 正在识别、沙漏 = 排队等待。
空心/实心不靠颜色单独表达，色弱也能分辨。
"""
from __future__ import annotations

import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

from .. import theme
from .. import lyrics_store as lyr_store

LYRIC_NONE = ""
LYRIC_EXTERNAL = "external"
LYRIC_GENERATED = "generated"
LYRIC_EDITED = "edited"
LYRIC_INSTRUMENTAL = "instrumental"
LYRIC_FAILED = "failed"
LYRIC_ANALYZING = "analyzing"
LYRIC_QUEUED = "queued"

# 转圈周期（秒）：播放列表在“正在识别”期间按 100ms 刷一次视口，这个数只决定快慢。
SPIN_PERIOD = 1.2

# 语义色：只有「失败」保留警示红，其余正常状态一律跟界面强调色（亮暗主题自动适配）。
# 和 `heart.HEART_COLOR` / `DELETE_COLOR` 同一种做法：固定语义色不在 QSS 里。
_FAILED_COLOR = "#e0665c"

_EXTERNAL_STATES = (
    lyr_store.STATE_SIDECAR,
    lyr_store.STATE_REFERENCE,
    lyr_store.STATE_EMBEDDED,
    lyr_store.STATE_IMPORTED,
    lyr_store.STATE_ONLINE,
)


def kind_for_entry(entry) -> str:  # noqa: ANN001
    """对照表里的一条记录 → 行尾图标状态（纯函数，认不出返回空串）。"""
    if not isinstance(entry, dict):
        return LYRIC_NONE
    # 手改副本优先：它是用户亲手对齐过的版本，来源已经不重要了（同面板来源行）。
    if entry.get("edited"):
        return LYRIC_EDITED
    state = str(entry.get("state") or "")
    if state == lyr_store.STATE_GENERATED:
        return LYRIC_GENERATED
    if state in _EXTERNAL_STATES:
        return LYRIC_EXTERNAL
    if state == lyr_store.STATE_INSTRUMENTAL:
        return LYRIC_INSTRUMENTAL
    if state == lyr_store.STATE_FAILED:
        return LYRIC_FAILED
    return LYRIC_NONE


def status_map(sources: dict) -> dict[str, str]:
    """整张对照表 → `{path_key: kind}`（空状态不放进表，省得每行多一次判断）。"""
    out: dict[str, str] = {}
    for key, item in (sources or {}).items():
        kind = kind_for_entry(item)
        if kind:
            out[str(key)] = kind
    return out


def overlay_live(
    statuses: dict,
    *,
    running=(),
    queued=(),
) -> dict[str, str]:
    """把运行期的“正在识别 / 排队等待”叠到落盘状态上（纯函数）。

    优先级：**正在识别 > 排队等待 > 对照表里已有的状态**。重跑一首本来有歌词的歌时
    屏幕上必须显示“正在重新分析”，而不是继续挂着旧的外部 / 生成图标；同理，
    并行满员排队时也要让用户看见“它在等”，而不是以为又回到了“还没分析”。
    """
    out = {str(key): str(kind) for key, kind in (statuses or {}).items() if str(kind or "")}
    running_keys = {str(key) for key in running if str(key or "")}
    for key in running_keys:
        out[key] = LYRIC_ANALYZING
    for key in (str(key) for key in queued if str(key or "")):
        if key not in running_keys:
            out[key] = LYRIC_QUEUED
    return out


def _pt(inner: QRectF, u: float, v: float) -> QPointF:
    return QPointF(inner.left() + u * inner.width(), inner.top() + v * inner.height())


def _pen(color: QColor, width: float = 1.2) -> QPen:
    pen = QPen(color, width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _draw_document(painter: QPainter, inner: QRectF, color: QColor,
                   *, lines: bool = True) -> None:
    """一页纸：右上角折出来，带两条横线（外部歌词的图标）。"""
    painter.setPen(_pen(color, 1.2))
    painter.setBrush(Qt.NoBrush)
    page = QPainterPath()
    page.moveTo(_pt(inner, 0.22, 0.08))
    page.lineTo(_pt(inner, 0.62, 0.08))
    page.lineTo(_pt(inner, 0.82, 0.28))
    page.lineTo(_pt(inner, 0.82, 0.92))
    page.lineTo(_pt(inner, 0.22, 0.92))
    page.closeSubpath()
    painter.drawPath(page)
    fold = QPainterPath()
    fold.moveTo(_pt(inner, 0.62, 0.08))
    fold.lineTo(_pt(inner, 0.62, 0.28))
    fold.lineTo(_pt(inner, 0.82, 0.28))
    painter.drawPath(fold)
    if lines:
        painter.drawLine(_pt(inner, 0.36, 0.50), _pt(inner, 0.68, 0.50))
        painter.drawLine(_pt(inner, 0.36, 0.68), _pt(inner, 0.60, 0.68))


def _draw_external(painter: QPainter, inner: QRectF, accent: QColor) -> None:
    _draw_document(painter, inner, accent)


def _draw_generated(painter: QPainter, inner: QRectF, accent: QColor) -> None:
    """四根高矮不一的竖条：程序从音频里听出来的歌词（和整曲波形同一个语汇）。"""
    heights = (0.15, 0.62, 0.45, 0.78)
    xs = (0.14, 0.37, 0.60, 0.83)
    painter.setPen(Qt.NoPen)
    painter.setBrush(accent)
    bw = inner.width() * 0.13
    for x, h in zip(xs, heights):
        top = 0.90 - h
        cx = inner.left() + x * inner.width()
        box = QRectF(cx, inner.top() + top * inner.height(), bw,
                     h * inner.height())
        painter.drawRoundedRect(box, bw / 2.0, bw / 2.0)


def _draw_edited(painter: QPainter, inner: QRectF, accent: QColor) -> None:
    """一页纸 + 斜着压上去的铅笔：用户自己改过的副本。"""
    _draw_document(painter, inner, accent, lines=False)
    painter.setPen(_pen(accent, 1.0))
    painter.setBrush(Qt.NoBrush)
    painter.drawLine(_pt(inner, 0.38, 0.86), _pt(inner, 0.84, 0.40))
    tip = QPainterPath()
    tip.moveTo(_pt(inner, 0.32, 0.92))
    tip.lineTo(_pt(inner, 0.40, 0.88))
    tip.lineTo(_pt(inner, 0.36, 0.82))
    tip.closeSubpath()
    painter.setBrush(accent)
    painter.setPen(Qt.NoPen)
    painter.drawPath(tip)


def _draw_instrumental(painter: QPainter, inner: QRectF, accent: QColor) -> None:
    """音符 + 斜杠：已经分析过，结论是“纯音乐、没有歌词”。"""
    color = accent
    painter.setPen(_pen(color, 1.3))
    painter.setBrush(color)
    head = QRectF(_pt(inner, 0.18, 0.62), _pt(inner, 0.53, 0.90))
    painter.drawEllipse(head)
    painter.setBrush(Qt.NoBrush)
    painter.drawLine(_pt(inner, 0.50, 0.72), _pt(inner, 0.50, 0.16))
    flag = QPainterPath()
    flag.moveTo(_pt(inner, 0.50, 0.18))
    flag.cubicTo(_pt(inner, 0.74, 0.24), _pt(inner, 0.78, 0.36),
                 _pt(inner, 0.68, 0.48))
    painter.drawPath(flag)
    painter.setPen(_pen(QColor(theme.TEXT), 1.5))
    painter.drawLine(_pt(inner, 0.16, 0.88), _pt(inner, 0.86, 0.14))


def _draw_failed(painter: QPainter, inner: QRectF) -> None:
    """圆圈感叹号：试过了，但没得到歌词（记录里 `state=failed`）。"""
    color = QColor(theme.ensure_contrast(_FAILED_COLOR, theme.BG, 3.0))
    painter.setPen(_pen(color, 1.3))
    painter.setBrush(Qt.NoBrush)
    painter.drawEllipse(inner.adjusted(0.8, 0.8, -0.8, -0.8))
    painter.setPen(_pen(color, 1.8))
    painter.drawLine(_pt(inner, 0.50, 0.28), _pt(inner, 0.50, 0.60))
    painter.setPen(Qt.NoPen)
    painter.setBrush(color)
    painter.drawEllipse(_pt(inner, 0.50, 0.76), 1.1, 1.1)


def _draw_analyzing(painter: QPainter, inner: QRectF, accent: QColor, phase: float) -> None:
    """开口圆环转圈：这首歌正在本机识别（运行期状态，不写对照表）。"""
    ring = inner.adjusted(1.0, 1.0, -1.0, -1.0)
    painter.setBrush(Qt.NoBrush)
    faint = QColor(theme.MUTED)
    faint.setAlpha(70)
    painter.setPen(_pen(faint, 1.2))
    painter.drawEllipse(ring)
    # Qt 的角度单位是 1/16 度、3 点钟方向为 0、逆时针为正；
    # 减去 phase*360 就是顺时针转（和“进度在往前走”的直觉一致）。
    start = 90.0 - (float(phase) % 1.0) * 360.0
    painter.setPen(_pen(accent, 1.6))
    painter.drawArc(ring, int(start * 16), int(260 * 16))


def _draw_queued(painter: QPainter, inner: QRectF, accent: QColor) -> None:
    """沙漏：并行识别满员、这首歌正在排队等空位（运行期状态）。"""
    color = accent
    painter.setPen(_pen(color, 1.2))
    painter.setBrush(Qt.NoBrush)
    # 上下两条横梁
    painter.drawLine(_pt(inner, 0.24, 0.14), _pt(inner, 0.76, 0.14))
    painter.drawLine(_pt(inner, 0.24, 0.86), _pt(inner, 0.76, 0.86))
    # 左右两条轮廓（上宽 → 中间收口 → 下宽）
    left = QPainterPath()
    left.moveTo(_pt(inner, 0.30, 0.14))
    left.lineTo(_pt(inner, 0.50, 0.50))
    left.lineTo(_pt(inner, 0.30, 0.86))
    painter.drawPath(left)
    right = QPainterPath()
    right.moveTo(_pt(inner, 0.70, 0.14))
    right.lineTo(_pt(inner, 0.50, 0.50))
    right.lineTo(_pt(inner, 0.70, 0.86))
    painter.drawPath(right)
    # 下半部的沙子（小三角），一眼看出是“在等”而不是“出错了”
    sand = QPainterPath()
    sand.moveTo(_pt(inner, 0.40, 0.72))
    sand.lineTo(_pt(inner, 0.60, 0.72))
    sand.lineTo(_pt(inner, 0.50, 0.84))
    sand.closeSubpath()
    painter.setPen(Qt.NoPen)
    painter.setBrush(color)
    painter.drawPath(sand)


def paint_status(
    painter: QPainter,
    box: QRectF,
    kind: str,
    accent: QColor,
    *,
    phase: float | None = None,
) -> None:
    """在 `box` 里画状态图标；空状态 / 认不出的状态什么都不画。

    `phase` 只给测试用（0~1）；正常绘制不传，按当前时间算转圈角度。
    """
    if not kind or kind == LYRIC_NONE or box.width() <= 0 or box.height() <= 0:
        return
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    side = max(6.0, min(box.width(), box.height()) - 6.0)
    inner = QRectF(
        box.center().x() - side / 2.0,
        box.center().y() - side / 2.0,
        side,
        side,
    )
    if kind == LYRIC_EXTERNAL:
        _draw_external(painter, inner, accent)
    elif kind == LYRIC_GENERATED:
        _draw_generated(painter, inner, accent)
    elif kind == LYRIC_EDITED:
        _draw_edited(painter, inner, accent)
    elif kind == LYRIC_INSTRUMENTAL:
        _draw_instrumental(painter, inner, accent)
    elif kind == LYRIC_FAILED:
        _draw_failed(painter, inner)
    elif kind == LYRIC_ANALYZING:
        angle = (time.monotonic() % SPIN_PERIOD) / SPIN_PERIOD if phase is None else phase
        _draw_analyzing(painter, inner, accent, angle)
    elif kind == LYRIC_QUEUED:
        _draw_queued(painter, inner, accent)
    painter.restore()
