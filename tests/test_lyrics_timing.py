"""歌词识别耗时 / 剩余时间估算（`symmix/lyrics_timing.py`）的纯逻辑回归测试。

在防什么：

1. 进度还不到 5%（样本太少）时不胡编剩余时间，界面写「估算中」；
2. 稳定进度按 `(100 - p) / rate` 估算，速度用**本阶段全程平均**（不用 25 秒短窗口）；
3. 进度停顿 / 一口气跳几格时估算不会从几十分钟瞬间变成几十秒（T146）；
4. 进度回退（GPU → CPU 回退、开头重听）时只重置本阶段速度起点，`已用` 继续累计；
5. 百分比越界 / 非数字不崩，已完成返回 0。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix import lyrics_timing as lt  # noqa: E402


def test_format_clock_formats_minutes_and_hours():
    assert lt.format_clock(0) == "0:00"
    assert lt.format_clock(12.9) == "0:12"          # 向下取整，不假装多走一秒
    assert lt.format_clock(72) == "1:12"
    assert lt.format_clock(3723) == "1:02:03"
    assert lt.format_clock(None) == "0:00"          # type: ignore[arg-type]
    assert lt.format_clock("oops") == "0:00"        # type: ignore[arg-type]


def test_early_progress_has_no_estimate():
    timing = lt.ProgressTiming(now=0)
    timing.sample(3, now=10)
    assert timing.remaining_seconds(now=10) is None
    timing.sample(4, now=20)
    assert timing.remaining_seconds(now=20) is None
    # 走过 2 秒也不够：进度本身还没到 5%
    timing.sample(4.9, now=30)
    assert timing.remaining_seconds(now=30) is None


def test_steady_progress_estimates_remaining_seconds():
    timing = lt.ProgressTiming(now=0)
    timing.sample(50, now=100)
    assert timing.elapsed_seconds(now=100) == 100.0
    assert timing.elapsed_text(now=100) == "1:40"
    remain = timing.remaining_seconds(now=100)
    assert remain is not None
    assert remain == 100.0                 # (100 - 50) / (50 / 100)


def test_progress_regression_resets_rate_but_keeps_elapsed():
    timing = lt.ProgressTiming(now=0)
    timing.sample(50, now=100)
    assert timing.remaining_seconds(now=100) == 100.0

    timing.sample(10, now=110)             # GPU 失败退回 CPU / 开头重听
    assert timing.elapsed_seconds(now=110) == 110.0, "已用时间要接着累计"
    assert timing.remaining_seconds(now=110) is None

    timing.sample(20, now=130)             # 新窗口：20 秒走了 10% → 每秒 0.5%
    remain = timing.remaining_seconds(now=130)
    assert remain is not None and 158.0 <= remain <= 162.0


def test_stalled_progress_falls_back_to_overall_rate():
    timing = lt.ProgressTiming(now=0)
    timing.sample(50, now=100)
    timing.sample(50, now=101)             # 没有增长：按全程平均，不除以零
    remain = timing.remaining_seconds(now=101)
    assert remain is not None
    assert 90.0 <= remain <= 120.0


def test_chunky_progress_does_not_swing_eta_between_minutes_and_seconds():
    """T146：whisper 按 30 秒窗口汇报，停一阵再跳一格；短窗口会把 ETA 甩到十几分钟又几十秒。

    用户实测《歌曲S》57% 时写“约 16 分钟”，不到两分钟 77% 时变成“约 20 秒”，
    来回上下乱跳。全程平均下 57% 应该是几分钟量级、77% 也仍在分钟量级，不会出现
    「刚显示十几分钟、下一拍只剩几十秒」这种非单调巨跳。
    """
    timing = lt.ProgressTiming(now=0)
    timing.sample(57, now=511)
    timing.sample(58, now=536)             # 停了 25 秒才前进 1%
    first = timing.remaining_seconds(now=536)
    assert first is not None and 360.0 <= first <= 430.0, (
        f"57~58% 时按全程平均应是 6~7 分钟，不该跳到 16 分钟：{first!r}"
    )

    timing.sample(77, now=538)             # 紧接着一口气跳了 19 格
    second = timing.remaining_seconds(now=538)
    assert second is not None and 140.0 <= second <= 180.0, (
        f"77% 时按全程平均应是 2~3 分钟，不该骤降到 20 秒：{second!r}"
    )
    assert second > 60.0 and first - second < 300.0, "估算不许在几十秒与十几分钟之间来回甩"


def test_completed_progress_is_zero_and_bad_values_are_clamped():
    timing = lt.ProgressTiming(now=0)
    timing.sample("oops", now=1)           # type: ignore[arg-type]
    assert timing.percent == 0.0
    timing.sample(-50, now=2)
    assert timing.percent == 0.0
    timing.sample(250, now=3)
    assert timing.percent == 100.0
    assert timing.remaining_seconds(now=3) == 0.0
    assert lt.ProgressTiming(start_percent=42).percent == 42.0
