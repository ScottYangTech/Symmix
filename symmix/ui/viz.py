"""可视化控件：上半部分动态波形/频谱，下半部分整曲波形进度条 + 接下来两首的预览。"""
from __future__ import annotations

import os
import threading

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import QVBoxLayout, QWidget

from .. import theme, typography
from ..engine import PEAK_BUCKETS, compute_peaks, decode_audio
from ..util import format_time
from . import text_style
from .i18n import tr

SCOPE_SAMPLES = 2048
SCOPE_MAX_COLS = 170      # 列数上限：再密肉眼也看不出来，但绘制成本是线性上涨的
SPECTRUM_BANDS = 48


def _c(color: str, alpha: int) -> QColor:
    col = QColor(color)
    col.setAlpha(alpha)
    return col


def _tint(base: QColor, alpha: int) -> QColor:
    """同一个波形色换个透明度：整条波形的亮线 / 外发光 / 网格都用它派生，别再写死绿色。"""
    col = QColor(base)
    col.setAlpha(alpha)
    return col


# ---- 「整曲波形」和下面两条「接下来两首」共用的几何 ----
# 这三条波形是给人**上下对比**用的：同一时刻的波峰必须画在同一个水平位置、
# 同一个像素高度上，才能一眼看出"下一首比这首安静还是更响"。
# 所以两条预览不再自己排一套参数，左右留白与振幅上限都由这里决定。
WAVE_PAD_X = 16.0          # 圆角胶囊的左右内边距
WAVE_LABEL_GAP = 12.0      # 时间标签与波形之间的空隙
WAVE_AMP_MAX = 16.0        # 波峰到中线的最大像素高度（同一屏里的波形都夹在这个值以内）
# 常规模式整曲波形的高度：T149 从 76 收到 68 —— 动态波形封顶之后左列要给
# 播放列表腾出 4~5 行（字号放大后每行 44px），波形只需“能看到”即可；
# (68 - 22) / 2 = 23 仍大于 WAVE_AMP_MAX(16)，波峰振幅不会被压平。
WAVE_BAR_HEIGHT = 68.0


def _wave_label_width(base: QFont) -> float:
    """左右时间栏的宽度：按最长形式 `0:00:00` 量一次，宽度不随歌曲时长跳动。"""
    font = text_style.px_font(base, typography.FONT_VIZ_LABEL)
    fm = QFontMetrics(font)
    return float(fm.horizontalAdvance("0:00:00") + 4)


def wave_span(width: float, base: QFont) -> tuple[float, float]:
    """三条波形共用的水平起止点（x0 = 起点，x1 = 终点），保证上下严格对齐。

    左栏留给"已播放时间"（预览行则是序号），右栏留给"总时长"，
    中间这段才是真正的波形轨道 —— 三条都一样宽、一样起点。
    """
    lw = _wave_label_width(base)
    return (
        WAVE_PAD_X + lw + WAVE_LABEL_GAP,
        float(width) - WAVE_PAD_X - lw - WAVE_LABEL_GAP,
    )


class VizWidget(QWidget):
    """动态可视化：示波器（A）与频谱（B）两种模式可切换。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._engine = None
        self._mode = "spectrum"     # 默认 B 频谱（向 Winamp 致敬，T71）；A 是示波器
        self._gain = 1.0
        self._bars = np.zeros(SPECTRUM_BANDS, dtype=np.float32)
        self._peaks = np.zeros(SPECTRUM_BANDS, dtype=np.float32)
        self._idle = 0.0
        self._ticks = 0
        self._wave_color = QColor(theme.wave_preset(theme.DEFAULT_WAVE_COLOR))
        self._bg: QPixmap | None = None       # 静态背景（渐变/网格/边框/角标）缓存
        self._bg_key: tuple | None = None
        self.setMinimumHeight(130)
        self.setMouseTracking(False)
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ---------------- 外部接口
    def set_engine(self, engine) -> None:
        self._engine = engine

    def set_color(self, color) -> None:
        """换波形主色（设置里的预设色板）：整个动态波形跟着换，背景缓存也要失效。"""
        col = QColor(color) if not isinstance(color, QColor) else QColor(color)
        if not col.isValid() or col == self._wave_color:
            return
        self._wave_color = col
        self._bg = None
        self._bg_key = None
        self.update()

    @property
    def mode(self) -> str:
        return self._mode

    def set_mode(self, mode: str) -> None:
        if mode not in ("scope", "spectrum"):
            mode = "spectrum"       # 认不出的值退回产品默认：B 频谱（config.DEFAULTS 同口径）
        if mode != self._mode:
            self._mode = mode
            self._bars[:] = 0.0
            self._peaks[:] = 0.0
            self.update()

    def toggle_mode(self) -> str:
        self.set_mode("spectrum" if self._mode == "scope" else "scope")
        return self._mode

    def reset_data(self) -> None:
        """清掉屏幕上那一帧数据（没有曲目在放了 → 回到"等待播放"的空状态）。

        为什么需要它（T66）：频谱是"对最近一小段采样做 FFT"算出来的，那一小段采样
        留在引擎的内存环里 —— 停止播放不会把它抹掉，于是列表已经空了、屏幕正中
        还立着上一首的柱子（用户："没有歌播放的话，应该没有这个竖条吧？"）。
        引擎那边 `_reset()` 负责清采样环，这里负责清自己的柱子和峰值（含拖尾）。
        """
        self._bars[:] = 0.0
        self._peaks[:] = 0.0
        self._gain = 1.0
        self.update()

    def is_idle(self) -> bool:
        """现在有没有"一首正在放的歌"：没有就只画背景 + 一句提示（不画数据）。

        判定用 `engine.path`：它是"现在载入的是哪个文件"，停止 / 播完之后由主窗口
        清空。没有 `path` 属性的引擎只出现在测试里（只提供 `get_scope` / `get_spectrum`），
        按"有数据"处理，别把性能基准和绘制用例一起判成空闲。
        """
        engine = self._engine
        if engine is None:
            return True
        if not hasattr(engine, "path"):
            return False
        return not engine.path

    def _tick(self) -> None:
        self._idle += 0.033
        self._ticks += 1
        engine = self._engine
        # 只有真正在放音（或还在载入）时才需要 30fps 重绘；
        # 暂停/空闲时大幅降频，把 CPU 和 GIL 让给音频回调。
        active = engine is not None and (engine.is_playing or engine.is_loading)
        if active or self._ticks % 8 == 0:
            self.update()

    # ---------------- 绘制
    def paintEvent(self, event) -> None:  # noqa: ANN001
        w = int(self.width())
        h = int(self.height())
        if w < 4 or h < 4:
            return
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._ensure_bg(w, h))

        # 动态部分只画数据；用矩形裁剪（比裁剪路径便宜得多）
        inner = self._inner_rect(float(w), float(h))
        painter.setClipRect(inner)
        painter.setRenderHint(QPainter.Antialiasing, True)
        if self.is_idle():
            # 没有曲目载入：不画任何数据，只留一句"等待播放"。
            # 别让上一首的最后一帧留在屏幕上（T66）。
            self._bars[:] = 0.0
            self._peaks[:] = 0.0
            self._paint_hint(painter, inner)
        elif self._mode == "scope":
            self._paint_scope(painter, inner)
        else:
            self._paint_spectrum(painter, inner)
        painter.end()

    def _paint_hint(self, p: QPainter, rect: QRectF) -> None:
        """正中那一句灰字（"载入中…" / "等待播放"）。"""
        font = text_style.px_font(self.font(), typography.FONT_VIZ_LABEL)
        p.setFont(font)
        p.setPen(QPen(_c(theme.MUTED, 150)))
        hint = tr("载入中…") if (self._engine is not None and self._engine.is_loading) else tr("等待播放")
        p.drawText(rect, Qt.AlignCenter, hint)

    @staticmethod
    def _inner_rect(w: float, h: float) -> QRectF:
        return QRectF(11.5, 9.5, w - 23.0, h - 19.0)

    def _ensure_bg(self, w: int, h: int) -> QPixmap:
        """静态背景只画一次，缓存成 QPixmap：渐变+网格+边框+角标每帧重画太浪费。"""
        dpr = self.devicePixelRatioF()
        # 配色也算进 key：换了波形颜色 / 换了主题（暗↔亮），缓存里的渐变与网格必须重画
        key = (w, h, self._mode, round(dpr, 2), self._wave_color.name(), theme.mode())
        if self._bg is not None and self._bg_key == key:
            return self._bg

        pm = QPixmap(int(w * dpr), int(h * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)

        outer = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor(theme.VIZ_TOP))
        bg.setColorAt(1.0, QColor(theme.VIZ_BOTTOM))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(bg))
        p.drawRoundedRect(outer, 12, 12)

        inner = self._inner_rect(float(w), float(h))
        self._paint_grid(p, inner)

        p.setPen(QPen(_c(theme.BORDER, 255), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(outer, 12, 12)
        p.end()

        self._bg = pm
        self._bg_key = key
        return pm

    def _paint_grid(self, p: QPainter, rect: QRectF) -> None:
        p.setPen(QPen(_c(theme.LINE, 12), 1))
        for i in range(1, 4):
            y = rect.top() + rect.height() * i / 4.0
            p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
        for i in range(1, 6):
            x = rect.left() + rect.width() * i / 6.0
            p.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
        p.setPen(QPen(_tint(self._wave_color, 26), 1))
        cy = rect.center().y()
        p.drawLine(QPointF(rect.left(), cy), QPointF(rect.right(), cy))

    def _paint_scope(self, p: QPainter, rect: QRectF) -> None:
        # 列数决定绘制成本：按宽度自适应并设上限。
        # 注意：Qt 光栅引擎画「带抗锯齿的剧烈锯齿折线」极慢（单条 260 点要 40ms），
        # 所以粗线一律关掉抗锯齿，平滑感交给下面逐段 drawLine 画出的抗锯齿亮线。
        cols = max(48, min(SCOPE_MAX_COLS, int(rect.width() / 6.0)))
        data = (
            self._engine.get_scope(SCOPE_SAMPLES)
            if self._engine is not None
            else np.zeros(SCOPE_SAMPLES, dtype=np.float32)
        )
        if len(data) < cols * 2:
            data = np.zeros(cols * 2, dtype=np.float32)
        per = max(1, len(data) // cols)
        seg = data[: per * cols].reshape(cols, per)
        mins = seg.min(axis=1)
        maxs = seg.max(axis=1)

        peak = float(max(np.abs(mins).max(), np.abs(maxs).max()))
        target = 1.0 if peak < 1e-3 else max(1.0, min(6.0, 0.85 / peak))
        self._gain += (target - self._gain) * 0.2
        gain = self._gain

        cy = rect.center().y()
        amp = rect.height() * 0.46
        xs = np.linspace(rect.left(), rect.right(), cols)
        top = cy - np.clip(maxs * gain, -1.0, 1.0).astype(np.float64) * amp
        bot = cy - np.clip(mins * gain, -1.0, 1.0).astype(np.float64) * amp
        xl = xs.tolist()
        tl = top.tolist()
        bl = bot.tolist()

        # 1) 波形填充主体
        pts = [QPointF(x, y) for x, y in zip(xl, tl)]
        pts.extend(QPointF(x, y) for x, y in zip(reversed(xl), reversed(bl)))
        grad = QLinearGradient(0, rect.top(), 0, rect.bottom())
        grad.setColorAt(0.0, _tint(self._wave_color.lighter(118), 95))
        grad.setColorAt(0.5, _tint(self._wave_color, 135))
        grad.setColorAt(1.0, _tint(self._wave_color.lighter(118), 95))
        # 这里也关掉抗锯齿：Qt 的 AA 填充在「剧烈锯齿」多边形上同样是慢路径，
        # 一段波形就能多吃十几毫秒。列宽 6px 左右，肉眼看不出差别。
        p.setRenderHint(QPainter.Antialiasing, False)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(grad))
        p.drawPolygon(QPolygonF(pts))

        # 2) 外发光（粗线本来就不需要清晰边缘，用抽稀 + 无抗锯齿的折线）
        p.setRenderHint(QPainter.Antialiasing, False)
        p.setBrush(Qt.NoBrush)
        step = max(1, cols // 96)
        gx, gt, gb = xl[::step], tl[::step], bl[::step]
        if gx[-1] != xl[-1]:
            gx, gt, gb = gx + [xl[-1]], gt + [tl[-1]], gb + [bl[-1]]
        glow_pen = QPen(_tint(self._wave_color, 34), 7.0)
        glow_pen.setCapStyle(Qt.FlatCap)
        glow_pen.setJoinStyle(Qt.BevelJoin)
        p.setPen(glow_pen)
        p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in zip(gx, gt)]))
        p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in zip(gx, gb)]))

        # 3) 亮线：逐段 drawLine + 抗锯齿。
        #    Qt 的 drawPolyline 遇到剧烈锯齿的数据会走 stroker 慢路径（260 点要 42ms！），
        #    拆成逐段 drawLine 只要 2.6ms，既快又保住了抗锯齿的顺滑观感。
        p.setRenderHint(QPainter.Antialiasing, True)
        line_pen = QPen(_tint(self._wave_color, 245), 1.6)
        line_pen.setCapStyle(Qt.RoundCap)
        p.setPen(line_pen)
        top_pts = [QPointF(x, y) for x, y in zip(xl, tl)]
        bot_pts = [QPointF(x, y) for x, y in zip(xl, bl)]
        for i in range(1, len(top_pts)):
            p.drawLine(top_pts[i - 1], top_pts[i])
            p.drawLine(bot_pts[i - 1], bot_pts[i])

        if peak < 1e-3:
            self._paint_hint(p, rect)

    def _paint_spectrum(self, p: QPainter, rect: QRectF) -> None:
        bands = SPECTRUM_BANDS
        data = (
            self._engine.get_spectrum(4096, bands)
            if self._engine is not None
            else np.zeros(bands, dtype=np.float32)
        )
        self._bars = np.clip(self._bars * 0.55 + data * 0.45, 0.0, 1.0)
        self._peaks = np.maximum(self._peaks * 0.93, self._bars)

        gap = 2.0
        bw = (rect.width() - gap * (bands - 1)) / bands
        if bw <= 0.6:
            return
        base = rect.bottom() - max(6.0, rect.height() * 0.15)
        max_h = rect.height() * 0.86
        radius = min(3.0, bw / 2.0)

        for i in range(bands):
            value = float(self._bars[i])
            held = float(self._peaks[i])
            x = rect.left() + i * (bw + gap)
            bh = max(2.0, value * max_h)
            grad = QLinearGradient(0, base - bh, 0, base)
            grad.setColorAt(0.0, self._wave_color.lighter(132))
            grad.setColorAt(0.55, QColor(self._wave_color))
            grad.setColorAt(1.0, _tint(self._wave_color.darker(155), 210))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(QRectF(x, base - bh, bw, bh), radius, radius)

            if held > 0.02:
                p.setBrush(_tint(self._wave_color.lighter(195), 170))
                p.drawRoundedRect(QRectF(x, base - held * max_h - 3, bw, 2), 1, 1)

            p.setBrush(_tint(self._wave_color, 30))
            p.drawRoundedRect(QRectF(x, base + 2, bw, bh * 0.2), radius, radius)

    def _paint_mode_tag(self, p: QPainter, rect: QRectF) -> None:
        """已废弃：右上角那个「A · 波形 / B · 频谱」角标。

        频谱和示波器长得完全不一样，角标纯属噪音（用户反馈"多余"），
        这里保留一个空实现只是为了让老的外部脚本调用不炸；新代码不要再用。
        """


class WaveformBar(QWidget):
    """整曲波形进度条（下半部分）：已播绿色、播放头竖线、两端时间，可点击/拖动跳转。"""

    seekRequested = Signal(float)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._engine = None
        self._peaks: np.ndarray | None = None
        self._dragging = False
        self._hint_phase = 0.0
        self._ticks = 0
        self._wave_color = QColor(theme.wave_preset(theme.DEFAULT_WAVE_COLOR))
        self.setMinimumHeight(int(WAVE_BAR_HEIGHT))
        self.setMaximumHeight(int(WAVE_BAR_HEIGHT) + 34)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tr("点击或拖动波形可跳转到对应位置"))
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_engine(self, engine) -> None:
        self._engine = engine

    def set_color(self, color) -> None:
        """换“整曲波形”的主色（已播部分、播放头、外发光一起换）。"""
        col = QColor(color) if not isinstance(color, QColor) else QColor(color)
        if not col.isValid() or col == self._wave_color:
            return
        self._wave_color = col
        self.update()

    def set_peaks(self, peaks) -> None:
        self._peaks = peaks
        self.update()

    def _tick(self) -> None:
        self._hint_phase += 0.08
        self._ticks += 1
        engine = self._engine
        # 播放中要跟着播放头 20fps 重绘；停下后降频即可
        if (engine is not None and engine.is_playing) or self._ticks % 4 == 0:
            self.update()

    # ---------------- 几何
    def _labels(self) -> tuple[QFont, int, int, float, float]:
        h = float(self.height())
        font = text_style.px_font(self.font(), typography.FONT_VIZ_LABEL)
        fm = QFontMetrics(font)
        label_w = fm.horizontalAdvance("0:00:00") + 4
        # 起止点走共享函数：下面两条预览用的是同一套，三条波形才能上下对齐
        x0, x1 = wave_span(float(self.width()), self.font())
        return font, label_w, int(h), x0, x1

    def _ratio(self, x: float) -> float:
        _, _, _, x0, x1 = self._labels()
        if x1 <= x0:
            return 0.0
        return max(0.0, min(1.0, (x - x0) / (x1 - x0)))

    # ---------------- 交互
    def mousePressEvent(self, event) -> None:  # noqa: ANN001
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._emit_seek(event.position().x())

    def mouseMoveEvent(self, event) -> None:  # noqa: ANN001
        if self._dragging:
            self._emit_seek(event.position().x())

    def mouseReleaseEvent(self, event) -> None:  # noqa: ANN001
        self._dragging = False

    def _emit_seek(self, x: float) -> None:
        engine = self._engine
        if engine is None or engine.duration <= 0:
            return
        self.seekRequested.emit(self._ratio(x) * engine.duration)

    # ---------------- 绘制
    def paintEvent(self, event) -> None:  # noqa: ANN001
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())
        if w < 40 or h < 10:
            return
        radius = h / 2.0
        outer = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        painter.setPen(Qt.NoPen)
        painter.setBrush(_c(theme.LINE, 16))
        painter.drawRoundedRect(outer, radius, radius)
        painter.setPen(QPen(_c(theme.LINE, 18), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(outer, radius, radius)

        engine = self._engine
        pos = engine.position if engine is not None else 0.0
        dur = engine.duration if engine is not None else 0.0
        progress = (pos / dur) if dur > 0 else 0.0

        font, label_w, _, x0, x1 = self._labels()
        painter.setFont(font)
        painter.setPen(QPen(_c(theme.LINE, 205)))
        painter.drawText(
            QRectF(16, 0, label_w, h), Qt.AlignLeft | Qt.AlignVCenter, format_time(pos)
        )
        painter.drawText(
            QRectF(w - 16 - label_w, 0, label_w, h),
            Qt.AlignRight | Qt.AlignVCenter,
            format_time(dur),
        )

        cy = h / 2.0
        # 振幅封顶在 WAVE_AMP_MAX：容器再高也不放大，否则和下面两条预览就没法比了
        amp = max(4.0, min(WAVE_AMP_MAX, (h - 22.0) / 2.0))
        peaks = self._peaks
        if peaks is None or len(peaks) == 0 or x1 <= x0:
            pen = QPen(_c(theme.LINE, 38), 2)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(QPointF(x0, cy), QPointF(x1, cy))
            loading = engine is not None and engine.is_loading
            label = (
                tr("载入中…") if loading
                else (tr("点击左侧列表开始播放") if engine is not None else "")
            )
            if label:
                painter.setPen(QPen(_c(theme.MUTED, 165)))
                painter.drawText(QRectF(x0, 0, x1 - x0, h), Qt.AlignCenter, label)
            return

        cols = max(1, int(x1 - x0))
        n = len(peaks)
        idx = np.linspace(0, n, cols + 1).astype(np.int64)
        idx = np.maximum.accumulate(idx)
        mins = np.minimum.reduceat(peaks[:, 0].astype(np.float64), idx[:-1])
        maxs = np.maximum.reduceat(peaks[:, 1].astype(np.float64), idx[:-1])
        xs = x0 + np.arange(cols, dtype=np.float64)
        top = cy - np.clip(maxs, -1.0, 1.0) * amp
        bot = cy - np.clip(mins, -1.0, 1.0) * amp
        play_x = x0 + progress * (x1 - x0)

        left_pen = QPen(_c(theme.LINE, 110), 1.4)
        left_pen.setCapStyle(Qt.RoundCap)
        played_pen = QPen(QColor(self._wave_color), 1.4)
        played_pen.setCapStyle(Qt.RoundCap)

        painter.setPen(left_pen)
        for i in range(cols):
            if xs[i] > play_x:
                painter.drawLine(QPointF(xs[i], top[i]), QPointF(xs[i], bot[i]))
        painter.setPen(played_pen)
        for i in range(cols):
            if xs[i] <= play_x:
                painter.drawLine(QPointF(xs[i], top[i]), QPointF(xs[i], bot[i]))

        # 播放头
        if dur > 0:
            glow = QPen(_tint(self._wave_color, 55), 6)
            painter.setPen(glow)
            painter.drawLine(QPointF(play_x, cy - amp - 2), QPointF(play_x, cy + amp + 2))
            painter.setPen(QPen(QColor(self._wave_color), 1.6))
            painter.drawLine(QPointF(play_x, cy - amp - 2), QPointF(play_x, cy + amp + 2))
        painter.end()


class MiniWaveform(QWidget):
    """一条单曲波形：正在播放的那条和下面待比较的几条，用的都是这个控件。

    和 WaveformBar 同一套画法（中心对称竖线、圆角胶囊底、共享的 `wave_span()`），
    区别是没有自己的时间轴 —— 序号/已播时间和总时长画在左右两条窄栏里，
    标题与路径画在顶上那一行，中间的轨道才是波形。

    「正在播放」那一行（`set_current_track`）多一条播放头：左边已播部分亮绿、右边灰，
    点它就按比例跳转；普通预览行点一下是跳播那一首。
    对比模式之所以连正在播放的那条也用这个控件，是因为**同屏波形必须一模一样高**：
    高度不同 -> 振幅被 `min()` 压得不一样 -> 上下错位，"哪首更响"就比不出来了。
    """

    clicked = Signal()
    seekRequested = Signal(float)      # 0~1 的播放位置比例（只有「正在播放」那一行会发）

    HEIGHT = 38.0      # 默认行高；对比模式下行高由主窗口按剩余空间算好、统一设进来
    HEAD = 12.0        # 顶部文字行的高度上限（行矮时自动收缩，见 _head_height）
    MIN_DRAW_H = 12.0  # 再矮就什么都不画

    def __init__(self, order: int = 0, parent=None) -> None:
        super().__init__(parent)
        self._order = order
        self._peaks: np.ndarray | None = None
        self._title = ""
        self._path = ""
        self._dur_text = ""
        self._busy = False
        self._failed = False
        self._hover = False
        self._current = False         # 这一行是不是「正在播放」
        self._progress = 0.0
        self._pos_text = ""
        self._wave_color = QColor(theme.wave_preset(theme.DEFAULT_WAVE_COLOR))
        # 振幅上限：常规播放行沿用 WAVE_AMP_MAX；对比面板按一屏行数统一设进来
        # （2 行 32px / 3 行 24px / 4~5 行 16px，同屏所有行必须同一个值）。
        self._amp_cap = float(WAVE_AMP_MAX)
        self.set_row_height(self.HEIGHT)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)

    # ---------------- 外部接口
    def set_color(self, color) -> None:
        """换波形主色：边框、已播部分、播放头、正在播放那行的标题一起换。

        对比面板里同屏所有行必须同色（否则"哪首更响"会被颜色差误导），所以这个接口
        只由 `NextUpPanel.set_color()` 统一往下发，别单独给某一行设色。
        """
        col = QColor(color) if not isinstance(color, QColor) else QColor(color)
        if not col.isValid() or col == self._wave_color:
            return
        self._wave_color = col
        self.update()

    def set_amp_cap(self, value: float) -> None:
        """设置这一行的振幅上限（像素）。同屏各行必须一致，由 NextUpPanel 统一发。"""
        cap = max(2.0, float(value))
        if abs(cap - self._amp_cap) < 0.01:
            return
        self._amp_cap = cap
        self.update()

    @property
    def path(self) -> str:
        return self._path

    @property
    def order(self) -> int:
        return self._order

    @property
    def is_current(self) -> bool:
        return self._current

    def set_row_height(self, height: float) -> None:
        """钉死行高：对比模式下 10 行必须完全一样高，否则波峰上下错位。"""
        h = int(max(self.MIN_DRAW_H, float(height)))
        if h == self.minimumHeight() == self.maximumHeight():
            return
        self.setMinimumHeight(h)
        self.setMaximumHeight(h)
        self.update()

    def set_track(
        self,
        title: str,
        path: str,
        dur_text: str,
        *,
        peaks: np.ndarray | None = None,
        busy: bool = False,
    ) -> None:
        self._current = False
        self._progress = 0.0
        self._pos_text = ""
        self._apply(title, path, dur_text, peaks=peaks, busy=busy)

    def set_current_track(
        self,
        title: str,
        path: str,
        dur_text: str,
        *,
        peaks: np.ndarray | None = None,
        busy: bool = False,
    ) -> None:
        """把这一行切成「正在播放」：多一条播放头，点它按比例跳转而不是跳播。"""
        self._current = True
        self._apply(title, path, dur_text, peaks=peaks, busy=busy)
        self.setToolTip(f"{path}\n" + tr("正在播放：点波形可以跳到那个位置"))

    def _apply(
        self,
        title: str,
        path: str,
        dur_text: str,
        *,
        peaks: np.ndarray | None,
        busy: bool,
    ) -> None:
        self._title = title or os.path.splitext(os.path.basename(path))[0] or path
        self._path = path
        self._dur_text = dur_text
        self._peaks = peaks
        self._busy = bool(busy) and peaks is None
        self._failed = False
        if not self._current:
            self.setToolTip(path)
        self.update()

    def set_position(self, position: float, duration: float) -> None:
        """推进播放头（只有「正在播放」那一行有意义）：位置没变就不重绘。"""
        if not self._current:
            return
        dur = float(duration or 0.0)
        ratio = max(0.0, min(1.0, float(position) / dur)) if dur > 0 else 0.0
        text = format_time(position)
        if abs(ratio - self._progress) < 0.001 and text == self._pos_text:
            return
        self._progress = ratio
        self._pos_text = text
        self.update()

    def set_peaks(self, peaks: np.ndarray | None) -> None:
        self._peaks = peaks
        # 「正在播放」那条的峰值来自引擎：还没解完不算失败，继续显示"计算中…"
        self._busy = peaks is None and self._current
        self._failed = peaks is None and not self._current
        self.update()

    # ---------------- 交互
    def enterEvent(self, event) -> None:  # noqa: ANN001
        self._hover = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: ANN001
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: ANN001
        if event.button() != Qt.LeftButton:
            return
        if not self.rect().contains(event.position().toPoint()):
            return
        if self._current:
            # 「正在播放」这条：点波形 = 跳到那个位置（跟整曲波形一个用法）
            x0, x1 = wave_span(float(self.width()), self.font())
            if x1 - x0 > 1.0:
                ratio = (event.position().x() - x0) / (x1 - x0)
                self.seekRequested.emit(max(0.0, min(1.0, float(ratio))))
            return
        self.clicked.emit()

    # ---------------- 绘制
    def _head_height(self, h: float) -> float:
        """顶部文字行的高度：行列矮就往下收，矮到放不下字就不画文字、波形占满整行。

        对比模式要在一屏里叠多条波形，行高可能只有 25~52px；这时硬留 12px 给字会把波形区
        挤到 9px（振幅被 min() 压平），不如把字收小甚至让位。
        """
        if h >= 30.0:
            return self.HEAD           # 12
        if h >= 20.0:
            return 10.0
        return 0.0

    def paintEvent(self, event) -> None:  # noqa: ANN001
        w = float(self.width())
        h = float(self.height())
        if w < 60 or h < self.MIN_DRAW_H:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)

        outer = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        radius = 8.0 if h > 30 else max(3.0, h / 2.0 - 1.0)
        p.setPen(Qt.NoPen)
        p.setBrush(_c(theme.LINE, 26 if self._hover else 12))
        p.drawRoundedRect(outer, radius, radius)
        p.setPen(QPen(_tint(self._wave_color, 120 if (self._hover or self._current) else 30), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(outer, radius, radius)

        head = self._head_height(h)
        if head > 0:
            self._paint_labels(p, w, head)
        self._paint_wave(p, w, h, head)
        p.end()

    def _paint_labels(self, p: QPainter, w: float, head: float) -> None:
        """左栏：序号（正在播放那条换成"已播时间"）；右栏：时长。

        中间的标题从 `wave_span()` 的起点开始画，和下面波形左边界完全对齐。
        """
        token = (
            typography.FONT_VIZ_SMALL if head >= 11.0 else typography.FONT_VIZ_TINY
        )
        font = text_style.px_font(self.font(), token)
        p.setFont(font)
        fm = QFontMetrics(font)

        x0 = wave_span(w, self.font())[0]
        num_w = float(fm.horizontalAdvance("0:00:00") + 2)
        left_rect = QRectF(WAVE_PAD_X, 0, num_w, head)
        if self._current:
            p.setPen(QPen(_tint(self._wave_color, 235)))
            p.drawText(left_rect, Qt.AlignRight | Qt.AlignVCenter, self._pos_text or "0:00")
        else:
            p.setPen(QPen(_c(theme.MUTED, 205)))
            p.drawText(left_rect, Qt.AlignRight | Qt.AlignVCenter, f"{self._order}.")

        right = w - WAVE_PAD_X
        if self._dur_text:
            dur_w = float(fm.horizontalAdvance("0:00") + 4)
            p.setPen(QPen(_c(theme.MUTED, 205)))
            p.drawText(
                QRectF(right - dur_w, 0, dur_w, head),
                Qt.AlignRight | Qt.AlignVCenter,
                self._dur_text,
            )
            right -= dur_w + 6.0

        if right - x0 <= 40.0:
            return
        avail = right - x0
        title = f"▶ {self._title}" if self._current else self._title
        title_w = min(float(fm.horizontalAdvance(title)), max(90.0, avail * 0.5))
        p.setPen(
            QPen(
                _tint(self._wave_color, 240) if self._current
                else _c(theme.TEXT, 235 if self._hover else 215)
            )
        )
        p.drawText(
            QRectF(x0, 0, title_w, head),
            Qt.AlignLeft | Qt.AlignVCenter,
            fm.elidedText(title, Qt.ElideRight, int(title_w)),
        )

        path_x = x0 + title_w + 8.0
        path_w = right - path_x
        if path_w > 48:
            p.setPen(QPen(_c(theme.MUTED, 200)))
            p.drawText(
                QRectF(path_x, 0, path_w, head),
                Qt.AlignLeft | Qt.AlignVCenter,
                fm.elidedText(self._path, Qt.ElideMiddle, int(path_w)),
            )

    def _paint_wave(self, p: QPainter, w: float, h: float, head: float) -> None:
        top_y = head + 1.0 if head > 0 else 2.0
        bottom_y = h - 4.0 if head > 0 else h - 2.0
        if bottom_y - top_y < 6.0:      # 行被压得很矮：文字让位，波形占满整行
            top_y = 2.0
            bottom_y = h - 2.0
        if bottom_y - top_y < 4.0:
            return
        # 水平起止点与整曲波形共用 wave_span()；振幅按这一行分到的上限再夹一次
        # （同屏所有行的 _amp_cap 相同，所以波峰仍然上下对得齐）。
        x0, x1 = wave_span(w, self.font())
        if x1 - x0 < 24.0:
            return
        rect = QRectF(x0, top_y, x1 - x0, bottom_y - top_y)
        cy = rect.center().y()
        amp = max(2.0, min(self._amp_cap, rect.height() / 2.0 - 0.5))

        peaks = self._peaks
        if peaks is None or len(peaks) == 0:
            pen = QPen(_c(theme.LINE, 36), 1.5)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(rect.left(), cy), QPointF(rect.right(), cy))
            hint = tr("读不出波形") if self._failed else (tr("计算中…") if self._busy else "")
            if hint and rect.height() >= 10.0:
                p.setPen(QPen(_c(theme.MUTED, 165)))
                p.drawText(rect, Qt.AlignCenter, hint)
            return

        cols = max(1, min(720, int(rect.width())))
        n = len(peaks)
        idx = np.linspace(0, n, cols + 1).astype(np.int64)
        idx = np.maximum.accumulate(idx)
        mins = np.minimum.reduceat(peaks[:, 0].astype(np.float64), idx[:-1])
        maxs = np.maximum.reduceat(peaks[:, 1].astype(np.float64), idx[:-1])
        xs = rect.left() + np.arange(cols, dtype=np.float64) * (rect.width() / cols)
        tops = cy - np.clip(maxs, -1.0, 1.0) * amp
        bots = cy - np.clip(mins, -1.0, 1.0) * amp

        if self._current:
            # 「正在播放」这条：已播亮绿、未播灰，中间一条播放头（和整曲波形一致）
            play_x = rect.left() + self._progress * rect.width()
            gray = QPen(_c(theme.LINE, 105), 1.2)
            gray.setCapStyle(Qt.RoundCap)
            p.setPen(gray)
            for i in range(cols):
                if xs[i] > play_x:
                    p.drawLine(QPointF(xs[i], tops[i]), QPointF(xs[i], bots[i]))
            pen = QPen(QColor(self._wave_color), 1.2)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            for i in range(cols):
                if xs[i] <= play_x:
                    p.drawLine(QPointF(xs[i], tops[i]), QPointF(xs[i], bots[i]))
            p.setPen(QPen(QColor(self._wave_color), 1.4))
            p.drawLine(QPointF(play_x, cy - amp - 1), QPointF(play_x, cy + amp + 1))
            return

        pen = QPen(_tint(self._wave_color, 215 if self._hover else 135), 1.2)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        for i in range(cols):
            p.drawLine(QPointF(xs[i], tops[i]), QPointF(xs[i], bots[i]))


class PeakPreview(QWidget):
    """一条**静态**整曲波形（T104）：同名文件比对框里左右各一条。

    和整曲波形 / 「对比」面板同一套画法（中心对称竖线、`WAVE_AMP_MAX` 封顶、圆角胶囊底），
    区别是**一个字都不画**：比对框里左右两条要让人一眼看出"哪边更长、哪边更响"，
    时间标签会把两条的轨道挤得不一样宽，反而没法比形状。
    高度由调用方 `setFixedHeight()` 钉死 —— 左右两条永远一样高，振幅才一样、才有可比性。
    """

    HEIGHT = 56

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._peaks: np.ndarray | None = None
        self._wave_color = QColor(theme.wave_preset(theme.FALLBACK_PRESET))
        self.setMinimumHeight(self.HEIGHT)
        self.setMaximumHeight(self.HEIGHT)

    def set_peaks(self, peaks: np.ndarray | None) -> None:
        self._peaks = peaks
        self.update()

    def set_color(self, color) -> None:
        """换波形色：比对框里用和整曲波形同一个色（`MainWindow._color_name("bar")`）。"""
        col = QColor(color) if not isinstance(color, QColor) else QColor(color)
        if not col.isValid() or col == self._wave_color:
            return
        self._wave_color = col
        self.update()

    def paintEvent(self, event) -> None:  # noqa: ANN001
        w = float(self.width())
        h = float(self.height())
        if w < 24 or h < 8:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        outer = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        p.setPen(Qt.NoPen)
        p.setBrush(_c(theme.LINE, 12))
        p.drawRoundedRect(outer, 8.0, 8.0)
        p.setPen(QPen(_tint(self._wave_color, 30), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(outer, 8.0, 8.0)

        rect = QRectF(WAVE_PAD_X, 6.0, w - 2 * WAVE_PAD_X, h - 12.0)
        peaks = self._peaks
        if peaks is None or len(peaks) == 0:
            # 读不出波形也要画一句话：一条空轨道会被当成"这首是静音"
            p.setPen(QPen(_c(theme.MUTED, 165)))
            p.drawText(rect, Qt.AlignCenter, tr("读不出波形"))
            p.end()
            return
        cy = rect.center().y()
        amp = max(2.0, min(WAVE_AMP_MAX, rect.height() / 2.0 - 0.5))
        cols = max(1, min(720, int(rect.width())))
        n = len(peaks)
        idx = np.linspace(0, n, cols + 1).astype(np.int64)
        idx = np.maximum.accumulate(idx)
        mins = np.minimum.reduceat(peaks[:, 0].astype(np.float64), idx[:-1])
        maxs = np.maximum.reduceat(peaks[:, 1].astype(np.float64), idx[:-1])
        xs = rect.left() + np.arange(cols, dtype=np.float64) * (rect.width() / cols)
        tops = cy - np.clip(maxs, -1.0, 1.0) * amp
        bots = cy - np.clip(mins, -1.0, 1.0) * amp
        pen = QPen(_tint(self._wave_color, 135), 1.2)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        for index in range(cols):
            p.drawLine(QPointF(xs[index], tops[index]), QPointF(xs[index], bots[index]))
        p.end()


class NextUpPanel(QWidget):
    """「对比」面板：第 1 条是**正在播放**的那首，下面再列 N 首接下来要播的。

    波形要和「整曲波形」长得一样，所以后台把整首解出来算峰值；算过的按路径缓存，
    切歌时已经算过的那首立刻就能显示，只有真正新的曲子才需要等一下。

    第 1 条也走 `MiniWaveform`（而不是复用上面那条大波形），是为了让同屏波形
    一模一样高、一样宽、左右完全对齐：高度差一点，振幅就会被 `min()` 压得不一样，
    同一时刻的波峰上下错位，"哪首更响"就比不出来了。

    行数由主界面的「对比」开关决定（`set_row_count`）：关掉时 0 行（整块收起来，
    界面回到只有整曲波形的宽松样子），打开时 2~5 行（1 播 + 1~4 比）。
    2~3 行时每行画得更大（最大 96 / 76px、振幅上限 32 / 24px）；4~5 行回到
    常规行高 52px / 振幅 16px（T155）。行高由主窗口按窗口剩余空间算好，
    用 `set_row_height()` 一次设给所有行。

    `set_fixed_paths()` 是右键「跟当前播放音乐比对 / 对比这 N 个音乐」用的：
    固定只画这一组，不再从 `peek_next()` 补行。固定组由主窗口维护顺序
    （第 1 条必须是正在播放的那首），面板只负责按给定顺序取索引。
    """

    jumpRequested = Signal(int)          # 参数是曲目在播放列表里的索引
    seekRequested = Signal(float)        # 参数是秒数：点了「正在播放」那条波形
    _peaksReady = Signal(str, object)    # 后台线程 -> 主线程：(path, peaks / None)

    MAX_CACHE = 96
    MAX_WORKERS = 4
    MAX_ROWS = 4                         # 正在播放之外还能并排比几首（T155：上限 5 行）
    TOTAL_ROWS = MAX_ROWS + 1            # 1 播 + 4 比 = 5 条波形
    ROW_SPACING = 2                      # 行间距：多行同屏时每一像素都要省着用
    MIN_ROW_H = 25.0                     # 再矮就没地方画波峰、又放不下标题行了
    # T155 自适应行高 / 振幅上限：行越少每行越大，同屏所有行始终等高等幅。
    ROW_MAX_H_2 = 96.0                   # 2 行（1 播 + 1 比）：看得清起伏
    ROW_MAX_H_3 = 76.0                   # 3 行：中间档
    ROW_MAX_H_MANY = 52.0                # 4~5 行：和常规整曲波形同一套尺度
    MAX_ROW_H = ROW_MAX_H_2              # 绝对上限（set_row_height 夹值用）
    AMP_CAP_2 = 32.0
    AMP_CAP_3 = 24.0
    AMP_CAP_MANY = float(WAVE_AMP_MAX)   # 16px，同常规播放

    @classmethod
    def row_max_height(cls, rows: int) -> float:
        """按一屏实际露出的行数给单行最大高度（行越少越大）。"""
        n = int(rows or 0)
        if n <= 2:
            return cls.ROW_MAX_H_2
        if n == 3:
            return cls.ROW_MAX_H_3
        return cls.ROW_MAX_H_MANY

    @classmethod
    def row_amp_cap(cls, rows: int) -> float:
        """按一屏实际露出的行数给振幅上限（同屏所有行必须一致）。"""
        n = int(rows or 0)
        if n <= 2:
            return cls.AMP_CAP_2
        if n == 3:
            return cls.AMP_CAP_3
        return cls.AMP_CAP_MANY

    def __init__(self, rows: int = TOTAL_ROWS, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(self.ROW_SPACING)
        self._row_h = float(MiniWaveform.HEIGHT)
        self._wave_color = QColor(theme.wave_preset(theme.DEFAULT_WAVE_COLOR))
        self._rows: list[MiniWaveform] = []
        for i in range(rows):
            row = MiniWaveform(i + 1)
            row.set_color(self._wave_color)
            row.set_row_height(self._row_h)
            row.clicked.connect(lambda _=False, pos=i: self._on_click(pos))
            row.seekRequested.connect(lambda ratio, pos=i: self._on_seek(pos, ratio))
            layout.addWidget(row)
            self._rows.append(row)
        self._count = 0                  # 当前生效的行数：默认 0，等开关来开
        self._visible_rows = 0           # 真的露出内容的行数（决定自身高度）
        self._playlist = None
        self._engine = None
        self._fixed_paths: list[str] | None = None   # 右键临时对比：固定这一组
        self._targets: list[int | None] = [None] * len(self._rows)
        self._cache: dict[str, np.ndarray] = {}
        self._pending: set[str] = set()
        self._peaksReady.connect(self._on_peaks)
        self.setVisible(False)           # 没有预览内容时不占地方

    # ---------------- 外部接口
    @property
    def row_count(self) -> int:
        """当前生效的行数（0 = 整块收起来，2~5 = 1 播 + 1~4 比）。"""
        return self._count

    @property
    def fixed_paths(self) -> list[str] | None:
        """当前固定对比组的路径列表（None = 走普通「接下来要播」预览）。"""
        return list(self._fixed_paths) if self._fixed_paths is not None else None

    def set_fixed_paths(self, paths) -> None:
        """钉住这一屏要画的曲目（按给定顺序；不补行、不读 peek_next）。

        传 None 等于清掉固定对比、回到普通预览。只存路径，不碰播放状态；
        正在播放谁、该不该退出固定会话由主窗口判断（不变量 44）。
        """
        new = [str(p) for p in paths] if paths is not None else None
        if new == self._fixed_paths:
            return
        self._fixed_paths = new
        self.refresh()

    def clear_fixed_paths(self) -> None:
        self.set_fixed_paths(None)

    @property
    def visible_rows(self) -> int:
        """真的露出来内容的行数（曲目不够时就是实际首数，主窗口按这个分高度）。"""
        return self._visible_rows

    def set_row_count(self, count: int) -> None:
        """按「对比」开关切行数：0 = 收起；2~5 = 1 播 + 1~4 比同屏。"""
        count = max(0, min(len(self._rows), int(count)))
        if count == self._count:
            return
        self._count = count
        for pos, row in enumerate(self._rows):
            if pos >= count:
                row.setVisible(False)
        self.refresh()

    def set_row_height(self, height: float) -> None:
        """所有行统一高度：主窗口按剩余空间算好后一次设进来，别让布局各给各的。

        上限按**当前真正露出的行数**分档（2 行 96 / 3 行 76 / 4~5 行 52）。
        """
        profile_rows = self._visible_rows or self._count or 2
        max_h = self.row_max_height(profile_rows)
        h = max(self.MIN_ROW_H, min(max_h, float(height)))
        if abs(h - self._row_h) < 0.5:
            return
        self._row_h = h
        for row in self._rows:
            row.set_row_height(h)
        self._relayout()

    def set_engine(self, engine) -> None:
        """第 1 条要显示正在播放那首的峰值和播放头，得能问到引擎。"""
        self._engine = engine

    def set_color(self, color) -> None:
        """整块换成一种波形色：同屏所有行必须同色，`tests/test_wave_colors.py` 会盯着。"""
        col = QColor(color) if not isinstance(color, QColor) else QColor(color)
        if not col.isValid() or col == self._wave_color:
            return
        self._wave_color = col
        for row in self._rows:
            row.set_color(col)

    def set_playlist(self, playlist) -> None:
        self._playlist = playlist
        self.refresh()

    @property
    def targets(self) -> list[int | None]:
        """当前各行分别对应播放列表里的哪一首（None = 这一行没有内容）。"""
        return list(self._targets)

    def rows(self) -> list[MiniWaveform]:
        return list(self._rows)

    def _apply_row_profile(self, visible: int) -> None:
        """同屏所有行统一振幅上限（2 行 32 / 3 行 24 / 4~5 行 16）。"""
        cap = self.row_amp_cap(visible or self._count or 2)
        for row in self._rows:
            row.set_amp_cap(cap)

    def refresh(self) -> None:
        """按播放列表的当前状态重算这一屏。

        普通模式：第 1 条正在播放，其余是接下来 N 首（去重、不补行）。
        固定对比：只按 `_fixed_paths` 给的那组画，顺序由主窗口维护。
        """
        playlist = self._playlist
        rows = self._rows
        if self._count <= 0 or playlist is None:
            for row in rows:
                row.setVisible(False)
            self._targets = [None] * len(rows)
            self._visible_rows = 0
            self._apply_row_profile(0)
            self._relayout()
            self.setVisible(False)
            return

        visible = 0
        tracks = playlist.tracks
        cur = playlist.current_index
        if cur is not None and not (0 <= cur < len(tracks)):
            cur = None

        # ---- 固定对比组：按路径取索引，不补行、不绕回
        if self._fixed_paths is not None:
            resolved: list[int] = []
            for path in self._fixed_paths:
                idx = playlist.index_of(str(path))
                if idx is None or idx in resolved:
                    continue
                resolved.append(idx)
            if cur is not None and cur in resolved:
                # 第 1 条永远是正在播放那一首（用户点了固定组里的另一首也一样）
                resolved = [cur] + [i for i in resolved if i != cur]
            first_idx = resolved[0] if resolved else None
            indexes = resolved[1:]
        else:
            first_idx = cur
            # ---- 其余：接下来要播的那几首（`peek_next` 只读，不会推进播放顺序）
            # **同一首不排第二次**（用户反馈）：`peek_next()` 为了和「下一首」真的会放到的那首
            # 对齐，在单曲循环 / 列表循环 / 随机模式下是**会绕回去**的（一轮放完接着数下一轮）。
            # 那是"接下来会放什么"的正确语义，但拿来填预览行就变成了"目录里只有 4 首，
            # 却硬凑出 5 行重复波形"——用户一眼就看出其中几行是凑数的，还会以为列表里有更多歌。
            # 所以这里按索引去重：重复出现即视为"后面没有新歌可看了"，剩下的行直接收起来，
            # 让面板按真实首数变矮（高度账见 `_relayout()` / `MainWindow._fit_compare_frame()`）。
            raw = playlist.peek_next(max(0, self._count - 1))
            seen = {cur} if cur is not None else set()
            indexes = []
            for index in raw:
                if index in seen:
                    continue
                seen.add(index)
                indexes.append(index)

        # ---- 第 1 条：正在播放的那首（峰值和播放头都来自引擎，跟上面那条大波形同源）
        first = rows[0]
        if first_idx is not None:
            track = tracks[first_idx]
            if first_idx == cur:
                peaks, busy = self._current_peaks(track.path)
                first.set_current_track(
                    track.title, track.path, self._dur_text(track), peaks=peaks, busy=busy
                )
                first.set_position(*self._current_position())
            else:
                # 只有固定组里暂时没有当前曲目（调用方还没退出会话）才会走到：
                # 仍然画出来，但不当「正在播放」那条，避免误显示播放头。
                cached = self._cache.get(track.path)
                first.set_track(
                    track.title, track.path, self._dur_text(track),
                    peaks=cached, busy=cached is None,
                )
                if cached is None:
                    self._start_load(track.path)
            first.setVisible(True)
            self._targets[0] = first_idx
            visible += 1
        else:
            first.setVisible(False)
            self._targets[0] = None

        for pos, row in enumerate(rows[1:], start=1):
            if pos >= self._count or pos - 1 >= len(indexes):
                row.setVisible(False)
                self._targets[pos] = None
                continue
            index = indexes[pos - 1]
            track = playlist.tracks[index]
            cached = self._cache.get(track.path)
            row.set_track(
                track.title, track.path, self._dur_text(track), peaks=cached, busy=cached is None
            )
            row.setVisible(True)
            self._targets[pos] = index
            visible += 1
            if cached is None:
                self._start_load(track.path)

        self._visible_rows = visible
        self._apply_row_profile(visible)
        self._relayout()
        self.setVisible(visible > 0)

    def update_position(self) -> None:
        """播放头推进：主窗口轮询时调用（只刷第 1 条，其余行不动）。"""
        if self._count <= 0 or self._visible_rows <= 0:
            return
        self._rows[0].set_position(*self._current_position())

    def set_current_peaks(self, peaks) -> None:
        """引擎把整曲峰值算好了：第 1 条跟着换，别一直显示"计算中…"。"""
        if self._count > 0:
            self._rows[0].set_peaks(peaks)

    # ---------------- 内部
    @staticmethod
    def _dur_text(track) -> str:
        return format_time(track.duration) if track.duration else "--:--"

    def _current_peaks(self, path: str):
        """正在播放那首的峰值：引擎解完就用引擎的，否则退回预览缓存（没有就等）。"""
        engine = self._engine
        if (
            engine is not None
            and engine.peaks_ready
            and engine.peaks is not None
            and engine.path == path
        ):
            return engine.peaks, False
        cached = self._cache.get(path)
        return cached, cached is None

    def _current_position(self) -> tuple[float, float]:
        engine = self._engine
        if engine is None:
            return 0.0, 0.0
        return float(engine.position or 0.0), float(engine.duration or 0.0)

    def _relayout(self) -> None:
        """把自身高度钉成"真正露出来的行数 × 行高 + 间距"，别让布局自己猜。

        空间不够时 `QVBoxLayout` 不会报错，直接从头往下裁（最后一行的波形压在标题上），
        所以要把"我就要这么高"明确告诉它，让它去压播放列表（见 TROUBLESHOOTING T23）。
        """
        n = max(0, self._visible_rows)
        height = int(round(n * self._row_h)) + self.ROW_SPACING * max(0, n - 1)
        self.setMinimumHeight(max(0, height))
        self.setMaximumHeight(max(0, height))
        self.updateGeometry()

    # ---------------- 后台算峰值
    def _start_load(self, path: str) -> None:
        if path in self._pending or len(self._pending) >= self.MAX_WORKERS:
            return
        self._pending.add(path)
        threading.Thread(target=self._load_job, args=(path,), daemon=True).start()

    def _load_pending(self) -> None:
        """把还没排上的行补进空出来的并发位。

        以前只有 5 行、并发 4，第 5 行要等下一次 `refresh()` 才补上，偶尔看着像"卡住"；
        现在一屏 10 行，如果空出来的位没人去接，后面几行会**永远**显示"计算中…"。
        """
        for pos, row in enumerate(self._rows):
            if self._targets[pos] is None or row.is_current:
                continue                  # 第 1 条的峰值等引擎给，不在这里解
            path = row.path
            if not path or path in self._cache or path in self._pending:
                continue
            if len(self._pending) >= self.MAX_WORKERS:
                return
            self._start_load(path)

    def _load_job(self, path: str) -> None:
        peaks = None
        try:
            pcm, _rate = decode_audio(path)
            peaks = compute_peaks(pcm, PEAK_BUCKETS)
        except Exception:            # noqa: BLE001 - 预览算不出来不该影响正常播放
            peaks = None
        self._peaksReady.emit(path, peaks)

    def _on_peaks(self, path: str, peaks) -> None:  # noqa: ANN001
        self._pending.discard(path)
        if peaks is not None:
            self._cache[path] = peaks
            while len(self._cache) > self.MAX_CACHE:
                self._cache.pop(next(iter(self._cache)))
        for row in self._rows:
            if row.path == path:
                row.set_peaks(peaks)
        # 空出一个并发位：把还没排上的行补进来，否则后面的行会一直"计算中…"
        self._load_pending()

    # ---------------- 点击 / 跳转
    def _on_click(self, pos: int) -> None:
        if not (0 <= pos < len(self._targets)):
            return
        index = self._targets[pos]
        if index is None or pos == 0:
            return                      # 第 1 条是正在播放的：点它只跳转位置，见 _on_seek
        self.jumpRequested.emit(index)

    def _on_seek(self, pos: int, ratio: float) -> None:
        """点了「正在播放」那条的波形：按比例换算成秒数（和大波形一个语义）。"""
        playlist = self._playlist
        if pos != 0 or playlist is None:
            return
        cur = playlist.current_index
        if cur is None or not (0 <= cur < len(playlist.tracks)):
            return
        duration = float(playlist.tracks[cur].duration or 0.0)
        if duration <= 0:
            return
        self.seekRequested.emit(max(0.0, min(1.0, float(ratio))) * duration)

