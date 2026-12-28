"""界面字号的唯一来源（不 import Qt，也不读配置）。

以前字号散在 QSS 的 `px`、自绘控件的 `setPointSize()` 和 `pointSizeF() - 2`
三套写法里：QSS 的 12px 与自绘的 8pt（约 10.7px）看着差一整号，英文小写字母
比中文更明显。这里把语义字号统一成一份基准值，再乘 `FONT_SCALE` 得到实际
像素字号 —— QSS 与自绘控件都从这里取，别再写魔法数字。

`FONT_*` 是**缩放前的基准值**（基本等于改造前 QSS 里的 px）；`*_PX` 是用户
确认保留原尺寸的特例（播放控制条图标 / 关于正文 / 拖放提示），不参与缩放。
"""
from __future__ import annotations

FONT_SCALE = 1.2

# ---- 参与统一缩放的字号基准（最终像素 = round(基准 × FONT_SCALE)）
FONT_BODY = 12          # 全局正文 / 设置提示 / 输入框
FONT_SMALL = 11         # 标题栏副标题 / 计数 / 歌词动作按钮
FONT_TITLE = 17         # 左上角曲名
FONT_SECTION = 12       # 「播放列表」「歌词」这类小节标题
# 普通 QToolButton 保持原来的 14px（=12×1.2）：它本来已经不小，再按旧 14px
# 当基准会变成 17px，左上角标题栏 / 底部按钮一行会被顶宽（980 窗口实测撑不下）。
FONT_TOOL = 12
FONT_FOOTER = 12        # 图片墙底部按钮排
FONT_DIFF = 12          # 同名文件比对框里的数值
FONT_LIST_TITLE = 13    # 播放列表曲名（原 10pt ≈ 13.3px）
FONT_LIST_SUB = 10      # 播放列表目录行（原 8pt ≈ 10.7px）
FONT_ACTION = 10        # 行尾小按钮（原 8pt；绘制与量宽共用）
FONT_CAPTION = 12       # 图片说明行（原 9pt = 12px）
FONT_VIZ_LABEL = 12     # 波形时间 / 序号标签
FONT_VIZ_SMALL = 11     # 对比行较矮时的标签
FONT_VIZ_TINY = 10      # 对比行极矮时的标签
FONT_EMPTY_HINT = 12    # 播放列表空状态说明
FONT_SLIDE_EMPTY = 13   # 图片墙空状态说明（原 10pt ≈ 13.3px）
FONT_LYRICS_SOURCE = 10 # 歌词来源 / 图例 / 进度说明

# ---- 固定像素字号（用户确认保持原尺寸，不随 FONT_SCALE 放大）
FONT_TRANSPORT_ICON_PX = 17
FONT_PLAY_ICON_PX = 22
# 「关于」正文保持 12px：正文很长，宽 1000px 时英文在 12px 已是 ~758px 高，
# 放大到 13px 就 882px（超过 768 笔记本屏，test_i18n 的 760px 上限会红）。
# 这是唯一被高度硬约束压住的固定字号，别的正文仍走 FONT_BODY × FONT_SCALE。
FONT_ABOUT_PX = 12
FONT_DROP_HINT_PX = 15


def font_px(token: float) -> int:
    """把基准字号换算成最终像素字号（四舍五入，至少 8px）。"""
    return max(8, int(round(float(token) * FONT_SCALE)))
