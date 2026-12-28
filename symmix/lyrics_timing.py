"""歌词识别的耗时 / 剩余时间估算（纯逻辑，不依赖 Qt、不读配置）。

本机识别一首歌往往要几分钟。进度条只写一个百分比时，用户看不出"还要等多久"，
而 whisper.cpp 的进度回调**只给百分比、不给 ETA**，所以只能自己按到达速度估：

* 记下这次识别开始的时间与每一次 `(时刻, 百分比)` 采样；
* 剩余秒数 = `(100 - 当前百分比) / 本阶段全程平均速度`；
* 进度回退（GPU 失败退回 CPU、开头重听）时**只重置本阶段速度起点**，`已用` 继续累计；
* 进度太早（< `MIN_REPORT_PERCENT`）或样本不足时返回 `None`，界面写「估算中」，
  不拿一个胡编的数字骗用户。

为什么不用「最近 25 秒」的短窗口：whisper.cpp 的进度是按 30 秒音频窗口汇报的，
遇长间奏 / 密集唱段会先停一阵再跳一格。短窗口把「一格 / 25 秒」放大成几十分钟，
下一格又变成几十秒（用户实测 57% 时写 16 分钟、两分钟后 77% 写 20 秒）。
全程平均对单次停顿 / 跳变不敏感：稳定时线性收敛，停顿时只会缓慢变大。

这一层只返回秒数与 `m:ss` 时钟文本，**不拼中文句子**（文案在界面层用 `trf()`）。
"""
from __future__ import annotations

import time

MIN_REPORT_PERCENT = 5.0     # 进度不到 5% 时样本太少，不估剩余时间
MIN_ELAPSED_SECONDS = 2.0    # 至少走过 2 秒才看速度
MIN_RATE = 1e-4              # 百分比 / 秒；再慢就当作"没在前进"


def _now(now: float | None) -> float:
    return time.monotonic() if now is None else float(now)


def format_clock(seconds: float | None) -> str:
    """把秒数写成 `m:ss` / `h:mm:ss`（耗时永远向下取整，不假装已经过了一秒）。"""
    try:
        total = int(max(0.0, float(seconds or 0.0)))
    except (TypeError, ValueError):
        total = 0
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return "%d:%02d:%02d" % (hours, minutes, secs)
    return "%d:%02d" % (minutes, secs)


class ProgressTiming:
    """一次识别任务的进度计时器：调用 `sample()` 推百分比，随时问耗时 / 剩余。"""

    def __init__(self, *, now: float | None = None, start_percent: float = 0.0) -> None:
        stamp = _now(now)
        percent = max(0.0, min(100.0, float(start_percent or 0.0)))
        self.started_at = stamp
        # 「本阶段」的速度起点：进度回退时重置它，但 started_at 不动（已用时间照算）。
        self._phase_started = stamp
        self._phase_percent = percent
        self._last_percent = percent

    def sample(self, percent: float, *, now: float | None = None) -> "ProgressTiming":
        """记一次进度采样；返回自身，方便链式调用。"""
        stamp = _now(now)
        try:
            value = float(percent)
        except (TypeError, ValueError):
            value = self._last_percent
        value = max(0.0, min(100.0, value))
        if value + 1e-9 < self._last_percent:
            # 进度回退（GPU → CPU 回退 / 开头重听）：本阶段速度从头算。
            self._phase_started = stamp
            self._phase_percent = value
        self._last_percent = value
        return self

    @property
    def percent(self) -> float:
        return self._last_percent

    def elapsed_seconds(self, *, now: float | None = None) -> float:
        return max(0.0, _now(now) - self.started_at)

    def elapsed_text(self, *, now: float | None = None) -> str:
        return format_clock(self.elapsed_seconds(now=now))

    def _rate(self, stamp: float) -> float:
        """本阶段全程平均速度（百分比 / 秒）；单调、对进度跳变不敏感。"""
        gain = self._last_percent - self._phase_percent
        span = stamp - self._phase_started
        if gain > 0 and span > 0:
            return gain / span
        return 0.0

    def remaining_seconds(self, *, now: float | None = None) -> float | None:
        """估算还要多少秒；样本不足 / 进度不动 / 没有意义时返回 `None`。"""
        stamp = _now(now)
        current = self._last_percent
        if current >= 100.0:
            return 0.0
        if current < MIN_REPORT_PERCENT:
            return None
        if self.elapsed_seconds(now=stamp) < MIN_ELAPSED_SECONDS:
            return None
        rate = self._rate(stamp)
        if rate <= MIN_RATE:
            return None
        remain = (100.0 - current) / rate
        if remain <= 0:
            return None
        return max(1.0, remain)
