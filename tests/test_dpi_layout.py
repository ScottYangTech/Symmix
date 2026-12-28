"""高 DPI / 缩放下的布局一致性（"界面在 150% 笔记本屏上会不会错位"的自动化兜底）。

做法：`QT_SCALE_FACTOR` 只能在 `QApplication` 创建前定下来，所以开两个子进程
（`tests/dpi_probe.py`）各导出一次控件树的**逻辑几何**，再逐项比对。

钉住什么：Qt 的逻辑坐标与缩放无关 —— 100% 和 175% 下，同一个窗口里每个控件的
(x, y, 宽, 高) 都必须**一模一样**。任何一处拿物理像素硬编码、或者用
`devicePixelRatio()` 手算尺寸，缩放一变就会错位、文字被裁；这种毛病在 100% 的开发机
上看不出来，用户换成 150% 的笔记本屏立刻"界面是坏的"。

另外顺手断言没有控件被压成 0 宽 / 0 高（那通常意味着布局已经被挤爆）。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE = os.path.join(ROOT, "tests", "dpi_probe.py")


CASES = (
    ("idle", 1200, 680, []),
    ("compare", 1200, 680, ["compare"]),
    ("narrow", 980, 680, []),
)
SCALES = (1.0, 1.75)


def _run_probe(tmp_path, scale: float, width: int, height: int, extra) -> dict:
    out = tmp_path / ("dpi_%s_%s_%d.json" % (scale, width, height))
    env = dict(os.environ)
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["SYMMIX_HEADLESS"] = "1"
    env.pop("QT_SCALE_FACTOR", None)
    proc = subprocess.run(
        [sys.executable, PROBE, str(out), str(scale), str(width), str(height), *extra],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, "dpi 探针跑不起来：\n%s\n%s" % (proc.stdout, proc.stderr)
    return json.loads(out.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def layouts(tmp_path_factory):
    """三种界面状态（常规 / 对比模式 / 980 窄窗口）× 两档缩放的几何快照。"""
    base = tmp_path_factory.mktemp("dpi")
    snap = {}
    for name, width, height, extra in CASES:
        for scale in SCALES:
            snap[(name, scale)] = _run_probe(base, scale, width, height, extra)
    return snap


def test_scale_factor_actually_applied(layouts):
    """先确认探针真的换到了高 DPI，否则下面那条"几何一致"就只是在比对两份 100%。"""
    for name, width, height, _extra in CASES:
        one, hi = layouts[(name, 1.0)], layouts[(name, 1.75)]
        assert one["window"] == hi["window"] == [width, height], "逻辑窗口尺寸不该随缩放变"
        assert hi["ratio"] > one["ratio"] + 0.5, "175% 下 devicePixelRatio 应该明显更大"


def test_widget_geometry_is_identical_under_scaling(layouts):
    """整棵控件树的逻辑几何必须逐项相同（缩放不该让任何东西挪位 / 变形 / 裁字）。

    三种状态都要过：平时、对比模式（上限 5 条波形，高度账最复杂）、980 窄窗口
    （底部按钮从一排变两排的那条临界线）。
    """
    for name, _w, _h, _extra in CASES:
        a, b = layouts[(name, 1.0)]["tree"], layouts[(name, 1.75)]["tree"]
        assert len(a) == len(b), "%s：控件树结构变了（%d vs %d 个可见控件）" % (name, len(a), len(b))
        diffs = [
            "%s %s: %s → %s" % (row_a[1], row_a[0], row_a[2:], row_b[2:])
            for row_a, row_b in zip(a, b)
            if row_a[1:] != row_b[1:]
        ]
        assert not diffs, "%s：高 DPI 下这些控件的几何变了（%d 处）:\n%s" % (
            name,
            len(diffs),
            "\n".join(diffs[:10]),
        )


def test_no_widget_is_squeezed_to_zero(layouts):
    """任何**可见**控件都不该被压成 0 宽 / 0 高 —— 那说明布局已经挤爆，用户看不到它。"""
    for key, snap in layouts.items():
        broken = [row for row in snap["tree"] if row[4] <= 0 or row[5] <= 0]
        assert not broken, "%s 下这些控件被压没了: %s" % (key, broken[:5])
