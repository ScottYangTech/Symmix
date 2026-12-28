"""主题：暗色（默认）/ 亮色两套色表 + 整套 QSS + 波形预设色板。

为什么只做两套、不做自由配色 —— 背景色和波形色是**耦合**的，不能各自随便选：
波形是屏幕上最大的一块颜色，`WAVE_PRESETS` 里的每个色都按**深色底**验过亮度
（HSL 0.45~0.75）。真让用户自己挑背景色，就必然出现"浅黄波形画在白底上"这种
组合，对比度掉到 1.1:1，波形等于消失。所以这里只给两套主题：

* 暗色（默认，原来的样子）；
* 亮色（白底黑字）：**过浅的波形预设会按同一色相自动压暗一档**，直到和底色的
  对比度 ≥ 3:1 —— 十八个预设无论换到哪个主题都不会"看不见"
  （`tests/test_theme_mode.py` 把这条钉住）。

改了模式以后，`theme.BG / TEXT / MUTED / LINE / VIZ_TOP …` 这些模块级色值会被
就地改写成新主题的值，自绘控件（viz / slideshow / playlist_panel）都直接读它们，
不用各自记一份"当前主题"。
"""
from __future__ import annotations

from . import typography

ACCENT = "#2ecc71"
ACCENT_DARK = "#1f8f52"
CYAN = "#35d6d0"

# ---------------------------------------------------------------- 两套色表
# 键名对应的 QSS 占位符见下面的 `_QSS`；`_sync_globals()` 会把常用的几个
# 同步成模块级常量（大写），供自绘控件直接取用。
MODE_DARK = "dark"
MODE_LIGHT = "light"
DEFAULT_THEME = MODE_DARK
THEME_ORDER = (MODE_DARK, MODE_LIGHT)
THEME_LABELS = {
    MODE_DARK: "暗色（默认）",
    MODE_LIGHT: "亮色",
}

PALETTES: dict[str, dict[str, str]] = {
    MODE_DARK: {
        "bg": "#0d0f12",
        "panel": "#14171c",
        "panel_hi": "#1b1f26",
        "border": "#232830",
        "text": "#e9edf3",
        "muted": "#8790a0",
        # 叠加层的"本色"：深色底上用白、亮色底上用近黑，后面只调 alpha
        "line": "#ffffff",
        # 播放控制条 / 列表的凹陷底：比背景亮一点点 = 凹进去
        "soft1": "rgba(255, 255, 255, 0.028)",
        "soft2": "rgba(255, 255, 255, 0.09)",
        "soft3": "rgba(255, 255, 255, 0.16)",
        "sunken": "rgba(255, 255, 255, 0.035)",
        "hover": "rgba(255, 255, 255, 0.05)",
        "groove": "#262c36",
        "handle": "#ffffff",
        "scroll": "#2c333f",
        "scroll_hover": "#3a4351",
        "check_border": "#38404d",
        "btn_hover": "#252b34",
        "btn_hover_border": "#313947",
        "btn_pressed": "#1a1f26",
        # 强调色上的字（播放键图标 / 主按钮文字）：两种主题都是深墨色
        "ink": "#07130c",
        "sel_text": "#ffffff",
        "viz_top": "#11151b",
        "viz_bottom": "#080a0d",
        "image_bg": "#070809",
    },
    MODE_LIGHT: {
        "bg": "#f4f6f8",
        "panel": "#ffffff",
        "panel_hi": "#f1f3f6",
        "border": "#d7dce4",
        "text": "#1b1f26",
        "muted": "#5d6779",
        "line": "#11151b",
        "soft1": "rgba(0, 0, 0, 0.030)",
        "soft2": "rgba(0, 0, 0, 0.070)",
        "soft3": "rgba(0, 0, 0, 0.130)",
        "sunken": "rgba(0, 0, 0, 0.045)",
        "hover": "rgba(0, 0, 0, 0.045)",
        "groove": "#dde1e8",
        # 滑杆圆点：亮色下不能用白（白点压在浅灰槽 / 白面板上等于消失），改用深石板灰
        "handle": "#3a4351",
        "scroll": "#c6ccd6",
        "scroll_hover": "#aeb6c2",
        "check_border": "#c3cad6",
        "btn_hover": "#e8ebf0",
        "btn_hover_border": "#ccd3dd",
        "btn_pressed": "#dde2e9",
        "ink": "#07130c",
        # 选中项底纹是强调色的 16% 叠加，在白底上很淡 → 字必须用深色
        "sel_text": "#11151b",
        "viz_top": "#ffffff",
        "viz_bottom": "#eef1f5",
        "image_bg": "#e7eaef",
    },
}

# 亮色模式下波形要和什么比对比度：取最亮的那个底（波形画在中间，靠上更亮）
WAVE_BG_LIGHT = "#ffffff"
# 波形与底色的最低对比度（WCAG 大号图形 / 图形元素的门槛就是 3:1）
WAVE_MIN_CONTRAST = 3.0

_MODE = DEFAULT_THEME

BG = ""
PANEL = ""
PANEL_HI = ""
BORDER = ""
TEXT = ""
MUTED = ""
LINE = ""
INK = ""
SEL_TEXT = ""
VIZ_TOP = ""
VIZ_BOTTOM = ""
IMAGE_BG = ""

_GLOBAL_MAP = {
    "BG": "bg",
    "PANEL": "panel",
    "PANEL_HI": "panel_hi",
    "BORDER": "border",
    "TEXT": "text",
    "MUTED": "muted",
    "LINE": "line",
    "INK": "ink",
    "SEL_TEXT": "sel_text",
    "VIZ_TOP": "viz_top",
    "VIZ_BOTTOM": "viz_bottom",
    "IMAGE_BG": "image_bg",
}


def _sync_globals(pal: dict[str, str]) -> None:
    """把色表里的常用色同步成模块级常量（自绘控件直接读 `theme.TEXT` 之类）。"""
    g = globals()
    for upper, key in _GLOBAL_MAP.items():
        g[upper] = pal[key]


def normalize_mode(value) -> str:
    """把配置里的主题值规整成 "dark" / "light"；认不出的一律退回暗色。"""
    text = str(value or "").strip().lower()
    return MODE_LIGHT if text in ("light", "day", "亮色", "亮") else MODE_DARK


def palette(mode=None) -> dict[str, str]:
    return PALETTES[normalize_mode(_MODE if mode is None else mode)]


def mode() -> str:
    return _MODE


def set_mode(value) -> str:
    """切换当前主题，返回规整后的模式名（不落盘，落盘由主窗口负责）。

    切换后会立刻改写 `BG / TEXT / MUTED / LINE / VIZ_TOP …` 这些模块级色值，
    所以下一次 `paintEvent` 画出来就是新主题的颜色；QSS 不在这一步重生成，
    主窗口会调 `stylesheet(accent, mode)` 整窗重套一次。
    """
    global _MODE
    _MODE = normalize_mode(value)
    _sync_globals(PALETTES[_MODE])
    return _MODE


def mode_label(value=None) -> str:
    return THEME_LABELS[normalize_mode(_MODE if value is None else value)]

# ---------------------------------------------------------------- 配色预设（波形 + 界面强调色）
# 为什么只给预设、不给自由取色：波形是**长时间盯着看**的东西，自由取色的结果
# 往往是纯红 / 纯蓝这种高饱和色，在深色底上晃眼、看久了累。这里的每个预设
# 都在深色底（#0b0d10 ~ #14171c）上验过：HSL 亮度 0.45~0.75、饱和度 ≤ 0.80，
# 既要看得清，也不刺眼（`tests/test_wave_colors.py` 会把这条钉住）。
# 黄 / 橙 / 粉 / 紫这几个暖色一律取"浅一档"的柔和版本，不用原色：
# 饱和度略低、亮度偏高，在深色底上像水彩而不是霓虹灯。
# 一共 18 个（T95）：色相按色环排满，几乎没有大空档。前 12 个是 v1.0 那一批，
# 后 6 个（薄荷绿 / 湖蓝 / 品红 / 玫瑰红 / 橄榄绿 / 鼠尾草绿）是用户点名补的，
# 各自填一段空档：「橄榄绿」补浅黄 49° → 护眼绿 145° 之间那 96°、「鼠尾草绿」给一份
# 低饱和灰调绿、「薄荷绿」补绿→青、「湖蓝」补青蓝 182° → 雾蓝 212°、「品红」补
# 藕紫 283° → 藕粉 335° 之间 52°、「玫瑰红」补藕粉 335° → 陶土 11°。
# 陶土是**低饱和砖红**（S 0.51 / L 0.61），和右上角报错红 `#ff4d4f`（S 1.00 的鲜红）
# 并排一眼能分开，别为了"别撞红"把它改成纯红，也别因为"有红就够了"把它删掉。
WAVE_PRESETS: dict[str, str] = {
    "green": ACCENT,          # 护眼绿（原来的强调色，也是认不出名字时的兜底色）
    "mint": "#69d3b5",        # 薄荷绿（补绿 145° → 青 182° 那段清凉色）
    "cyan": "#35d0d6",        # 青蓝
    "aqua": "#71b5d0",        # 湖蓝（补青蓝 182° → 雾蓝 212°）
    "sky": "#6f9fd8",         # 雾蓝
    "indigo": "#8a9ce8",      # 靛蓝（补 228° 那个空档：雾蓝 212 → 雾紫 260 之间原本没有选项）
    "violet": "#9b7bd8",      # 雾紫
    "plum": "#c491d8",        # 藕紫（浅紫）
    "magenta": "#d47dcc",     # 品红（补藕紫 283° → 藕粉 335° 之间那 52°）
    "pink": "#e08fb0",        # 藕粉（浅粉）
    "rose": "#dd8899",        # 玫瑰红（补藕粉 335° → 陶土 11°，胭脂色这一系原来整个缺席）
    "clay": "#cf7d6a",        # 陶土（补 11° 那个空档：0~20° 的暖红原来整个缺席）
    "orange": "#e08b52",      # 杏橙（浅橙）
    "amber": "#d9a441",       # 琥珀
    "yellow": "#d8c56a",      # 浅黄
    "olive": "#b0ca72",       # 橄榄绿（补浅黄 49° → 护眼绿 145° 之间那 96° 大空档）
    "sage": "#9dc8a3",        # 鼠尾草绿（低饱和灰调绿：原来除了素白都是中高饱和）
    "gray": "#a8b2be",        # 素白
}
# 排序 = 下拉框里的顺序，**按色环走一圈**（用户点名要的，T95）：
# 绿 → 薄荷 → 青 → 湖蓝 → 雾蓝 → 靛 → 雾紫 → 藕紫 → 品红 → 藕粉 → 玫瑰红 →
# 陶土 → 杏橙 → 琥珀 → 浅黄 → 橄榄绿 → 鼠尾草绿 → 素白（最后一个是中性灰）。
# 三颗配色下拉框（动态波形 / 整曲波形 / 界面强调色）都按这一个元组填，
# 所以三处的次序永远一致 —— 别在别处自己排一份（`test_wave_colors.py` 钉着）。
# 18 个预设的色相间隔至少 10°（最挤的是琥珀 39° / 浅黄 49°），选单里一眼能挑出区别。
WAVE_PRESET_ORDER = (
    "green",
    "mint",
    "cyan",
    "aqua",
    "sky",
    "indigo",
    "violet",
    "plum",
    "magenta",
    "pink",
    "rose",
    "clay",
    "orange",
    "amber",
    "yellow",
    "olive",
    "sage",
    "gray",
)
WAVE_PRESET_LABELS = {
    # 这里**不写"（默认）"**：默认值是下面那个「随机」（`RANDOM_LABEL` 已经带「（默认）」），
    # 18 个固定色都不是默认值了（T83 / T70）。
    "green": "护眼绿",
    "mint": "薄荷绿",
    "cyan": "青蓝",
    "aqua": "湖蓝",
    "sky": "雾蓝",
    "indigo": "靛蓝",
    "violet": "雾紫",
    "plum": "藕紫",
    "magenta": "品红",
    "pink": "藕粉",
    "rose": "玫瑰红",
    "clay": "陶土",
    "orange": "杏橙",
    "amber": "琥珀",
    "yellow": "浅黄",
    "olive": "橄榄绿",
    "sage": "鼠尾草绿",
    "gray": "素白",
}
# 「随机」是一个**哨兵值**，不是第 19 种颜色（T83，用户点名要的"看腻了就自己换一个"）：
# 配置里 `viz_color_wave` / `viz_color_bar` / `ui_accent` 都可以写 `random`，主窗口按
# `viz_random_seconds`（1~60 秒、默认 8）从上面 18 个预设里重抽一个。三颗**全是**随机
# 也可以（现在的默认就是）：每处抽到的都互相避开，不会出现两条波形同色。
# **绝不把它塞进 `WAVE_PRESETS`**：那张表的每一条都必须是合法色值（亮度 / 饱和度 /
# 色相间距被 `tests/test_wave_colors.py` 逐条验过），多一条 "random" 会让
# `wave_preset("random")` 悄悄退回护眼绿 —— 配置写了"随机"、屏幕上却一直是同一个绿。
RANDOM_PRESET = "random"
# 下拉框里那一项的文字：**带「（默认）」**（用户点名要的）。三颗配色下拉框现在都默认
# 选它，所以它必须排在第一位（`ColorCombo.add_random()` 用 `insertItem(0, …)`）——
# 一个"默认值"排在第 13 位、要拉开列表往下滚才找得到，等于没提供这个默认。
# 英文见 i18n_catalog.CATALOG。
RANDOM_LABEL = "随机（默认）"

# **"默认值"和"兜底色"是两件事，别合并**：三颗配色的默认值现在都是「随机」（用户点名的：
# "缺省的话三个颜色都是随机变化的，这样效果会好一些"）。
DEFAULT_WAVE_COLOR = RANDOM_PRESET
DEFAULT_BAR_COLOR = RANDOM_PRESET
DEFAULT_UI_ACCENT = RANDOM_PRESET
# 而 `wave_preset()` 在认不出预设名时（手改 config.json 写错、或调用方漏了解析那一层
# 就把 `random` 直接喂进来）必须还能给一个**真实色号** —— 那份兜底单独留一个常量。
# 曾经把 DEFAULT_WAVE_COLOR 当兜底用过，它现在等于 `"random"`，拿它去查
# `WAVE_PRESETS[...]` 会直接 KeyError。
FALLBACK_PRESET = "green"


def wave_preset(key, mode=None) -> str:
    """把配置里的预设名换成色值；认不出来的（手改 config.json 写错）一律退回默认绿。

    亮色主题下返回的是**压暗一档**的同色相色值（见 `ensure_contrast()`）：
    预设色是按深色底调的，直接画在白底上「浅黄 / 素白 / 藕粉」会淡到看不见。
    暗色主题原样返回 —— 老用户的配色一个像素都不变。
    """
    base = WAVE_PRESETS.get(str(key or "").strip().lower(), WAVE_PRESETS[FALLBACK_PRESET])
    if normalize_mode(_MODE if mode is None else mode) == MODE_LIGHT:
        return ensure_contrast(base, WAVE_BG_LIGHT, WAVE_MIN_CONTRAST)
    return base


def _relative_luminance(color: str) -> float:
    """WCAG 相对亮度（sRGB 先线性化再按 0.2126/0.7152/0.0722 加权）。"""
    chans = []
    for c in _rgb(color):
        s = c / 255.0
        chans.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    r, g, b = chans
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: str, bg: str) -> float:
    """两个色值的 WCAG 对比度（1.0 = 完全一样，21.0 = 纯黑 vs 纯白）。"""
    a = _relative_luminance(fg)
    b = _relative_luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def ensure_contrast(color: str, background: str, target: float = 3.0) -> str:
    """把颜色朝"远离背景"的方向一点点挪，直到对比度够 `target`。

    为什么要它：亮色模式下不能让用户自己挑背景再挑波形色 —— 组合一定会有
    "白底 + 浅黄波形"这种看不见的。这里按**同一色相**压暗（背景亮）或提亮
    （背景暗），既不换色系，也保证画得出来。纯函数，`tests/test_theme_mode.py`
    会把十八个预设逐个验一遍。
    """
    step = 0.04
    darker = _relative_luminance(background) > 0.5
    col = color
    for _ in range(24):
        if contrast_ratio(col, background) >= target:
            return col
        col = shade(col, -step if darker else step)
    return col


def _rgb(color: str) -> tuple[int, int, int]:
    """#rrggbb -> (r, g, b)。只认我们自己的预设色值，不做花哨容错。"""
    text = str(color).strip().lstrip("#")
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def shade(color: str, amount: float) -> str:
    """把色值往白（amount>0）或黑（amount<0）方向混一点，返回 #rrggbb。

    为什么要它：QSS 里的悬停色 / 按下色 / 深一档的选中色原本都是写死的绿，
    换成别的强调色以后不跟着变就会出现"蓝按钮悬停时变绿"这种怪事。
    """
    r, g, b = _rgb(color)
    if amount >= 0:
        mix = lambda c: int(round(c + (255 - c) * amount))          # noqa: E731
    else:
        mix = lambda c: int(round(c * (1.0 + amount)))              # noqa: E731
    return "#{:02x}{:02x}{:02x}".format(mix(r), mix(g), mix(b))


def rgba(color: str, alpha: float) -> str:
    """#rrggbb + 透明度 -> "rgba(r, g, b, a)"（QSS 用）。"""
    r, g, b = _rgb(color)
    return f"rgba({r}, {g}, {b}, {alpha})"


def mix(base: str, top: str, alpha: float) -> str:
    """把 `top` 按 alpha 兑进 `base`，返回最终色值 #rrggbb（QSS 用）。

    为什么要自己算：QSS 里没有可靠的"半透明色叠在某个底上"的表达
    （`selection-background-color` 给 rgba 时由样式自己决定要不要合成，
    子控件身上三种样式的行为还不一样），要保证"字一定读得清"就必须先算出最终色值。
    """
    br, bg_, bb = _rgb(base)
    tr, tg, tb = _rgb(top)
    return "#{:02x}{:02x}{:02x}".format(
        int(round(br + (tr - br) * alpha)),
        int(round(bg_ + (tg - bg_) * alpha)),
        int(round(bb + (tb - bb) * alpha)),
    )


# 下拉弹层里"当前项"底纹的最低对比度：WCAG 正文门槛 4.5:1
# （底线 3:1 是给大号图形留的，22px 高的列表行是按正文算）
POPUP_SELECT_MIN_CONTRAST = 4.5


def popup_select_color(accent_color=None, mode=None) -> str:  # noqa: ANN001
    """下拉弹层里"当前项"的底纹色：强调色**淡淡兑进面板色**，并校过对比度。

    **为什么不再直接用 accent_dark**（T96）：那个色是"强调色压暗一档"，
    落在紫 / 琥珀这类中等明度的色上时，正好卡在"白字和黑字一样读得清"的分界线上
    （相对亮度 0.18 左右）。原来的做法是拿 `theme.BG` 和 `theme.TEXT` 分别算对比度、
    挑大的那个 —— 结果就是：暗色主题下当前项变成"深灰字压在紫条上"（用户看到的
    "字体是黑色的"），亮色主题下又变成"浅色字压在浅黄条上"（用户看到的"跟背景一致、
    不可见了"）。同一颗下拉框换一次主题，同一个位置的字色就换了一种错法。

    现在改成**底纹可控**：把强调色按 alpha 兑进面板色（两种主题下都只是"淡淡一层"），
    文字一律用主题文字色 `TEXT`，并保证两者对比度 ≥ 4.5:1 —— 挑一个满足门槛的
    最大 alpha（色相最明显又不糊字），都不满足就退回纯面板色。
    """
    pal = palette(mode)
    col = str(accent_color or ACCENT)
    for alpha in (0.34, 0.28, 0.22, 0.16, 0.10):
        candidate = mix(pal["panel_hi"], col, alpha)
        if contrast_ratio(pal["text"], candidate) >= POPUP_SELECT_MIN_CONTRAST:
            return candidate
    return pal["panel_hi"]


def stylesheet(accent=None, mode=None, bar=None) -> str:

    """按选中的强调色 + 主题生成整套 QSS（播放键 / 音量条 / 勾选框 / 选中项都跟着走）。

    `accent` 是预设名（见 `WAVE_PRESETS`）；空值或认不出的名字退回护眼绿 ——
    和波形配色用同一套规矩，用户手改 config.json 写错也不会得到一张透明界面。
    `mode` 是 "dark" / "light"：不传就用当前主题（`theme.set_mode()` 设的那个）。
    `bar` 是「整曲波形颜色」预设名（可空）：主界面那 6 颗视图 / 筛选按钮的当前态
    跟着它走（用户要求：跟打圈的整曲波形同色，不跟歌词用的强调色混在一起）；
    不传时退回 `accent`，保持旧调用方的行为。
    所有色值都走色表，QSS 里**不再留写死的色号** —— 否则亮色主题下会冒出
    "白底上的深色按钮悬停变黑"这种断层。
    """
    pal = palette(mode)
    theme_mode = normalize_mode(_MODE if mode is None else mode)
    col = wave_preset(accent, theme_mode) if accent else ACCENT
    toggle_col = wave_preset(bar, theme_mode) if bar else col
    return _QSS.format(
        BG=pal["bg"],
        PANEL=pal["panel"],
        PANEL_HI=pal["panel_hi"],
        BORDER=pal["border"],
        TEXT=pal["text"],
        MUTED=pal["muted"],
        soft1=pal["soft1"],
        soft2=pal["soft2"],
        soft3=pal["soft3"],
        sunken=pal["sunken"],
        hover=pal["hover"],
        groove=pal["groove"],
        handle=pal["handle"],
        scroll=pal["scroll"],
        scroll_hover=pal["scroll_hover"],
        check_border=pal["check_border"],
        btn_hover=pal["btn_hover"],
        btn_hover_border=pal["btn_hover_border"],
        btn_pressed=pal["btn_pressed"],
        ink=pal["ink"],
        sel_text=pal["sel_text"],
        accent=col,
        accent_dark=shade(col, -0.28),
        accent_hover=shade(col, 0.14),
        accent_pressed=shade(col, -0.16),
        accent_soft=rgba(col, 0.16),
        # 视图 / 筛选按钮的当前态：跟整曲波形同色（见上面的 `bar`），悬停亮一档
        toggle=toggle_col,
        toggle_hover=shade(toggle_col, 0.14),
        # 下拉弹层当前项的底纹：淡淡一层强调色，配主题文字色（T96，见 popup_select_color）
        popup_select=popup_select_color(col, theme_mode),
        # 字号统一走 typography（唯一来源，别在 QSS 里写死数字）
        FONT_BODY=typography.font_px(typography.FONT_BODY),
        FONT_SMALL=typography.font_px(typography.FONT_SMALL),
        FONT_TITLE=typography.font_px(typography.FONT_TITLE),
        FONT_SECTION=typography.font_px(typography.FONT_SECTION),
        FONT_TOOL=typography.font_px(typography.FONT_TOOL),
        FONT_FOOTER=typography.font_px(typography.FONT_FOOTER),
        FONT_DIFF=typography.font_px(typography.FONT_DIFF),
        FONT_LYRICS_ACTION=typography.font_px(typography.FONT_SMALL),
        FONT_TRANSPORT_ICON=typography.FONT_TRANSPORT_ICON_PX,
        FONT_PLAY_ICON=typography.FONT_PLAY_ICON_PX,
    )

_QSS = """
* {{
    font-family: "Microsoft YaHei UI", "Segoe UI", "PingFang SC", sans-serif;
}}
QWidget {{
    background: {BG};
    color: {TEXT};
    font-size: {FONT_BODY}px;
}}
QMainWindow, QDialog {{
    background: {BG};
}}
QFrame#panel, QWidget#panel {{
    background: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}
QLabel#title {{
    font-size: {FONT_TITLE}px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel#subtitle {{
    font-size: {FONT_SMALL}px;
    color: {MUTED};
}}
QLabel#sectionTitle {{
    font-size: {FONT_SECTION}px;
    font-weight: 600;
    color: {MUTED};
    letter-spacing: 1px;
}}
QLabel#timeLabel {{
    font-size: {FONT_SMALL}px;
    color: {MUTED};
}}
/* 同名文件比对框（T104）：左边 / 右边两列的值，以及中间那个「≠」记号。
   分隔线用 1px 的背景色画，别用 QFrame 的 HLine —— 那条线的颜色由调色板决定，
   两种主题下都会是系统灰，和这套色表对不上。 */
QLabel#diffValue {{
    font-size: {FONT_DIFF}px;
    color: {TEXT};
}}
QLabel#diffMark {{
    font-weight: 600;
    color: {TEXT};
}}
QFrame#conflictLine {{
    background: {BORDER};
    border: none;
    min-height: 1px;
    max-height: 1px;
}}
/* 播放控制条：给「上一首/播放/下一首/停止 + 音量」这一行一个明确的边界，
   免得它和上下两条波形糊在一起分不清哪行是控件、哪块是图 */
QFrame#transportBar {{
    background: {soft1};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QToolButton {{
    background: transparent;
    border: none;
    border-radius: 15px;
    padding: 5px;
    color: {TEXT};
    font-size: {FONT_TOOL}px;
}}
QToolButton:hover {{
    background: {soft2};
}}
/* 没图可删时按钮要一眼看出“点不动”，否则点了没反应会被当成程序卡了 */
QToolButton:disabled {{
    color: {MUTED};
}}
QToolButton:disabled:hover {{
    background: transparent;
}}
QToolButton:pressed {{
    background: {soft3};
}}
/* 图片墙底部那两排按钮：字比上面的播放控制小一号、内边距也小一号，
   这样「上一张 / 下一张 / 逆时针 / 顺时针」四颗才塞得进右半栏的宽度（见 T35）；
   第二排「打开目录 / 暂停 / 删除」共用同一套样式（同一字号才不显得突兀） */
QToolButton#slideFooter {{
    font-size: {FONT_FOOTER}px;
    /* 字号 +20% 后左右各收到 3px：宽窗口才收得回一排、980 右半栏那一排不压窄 */
    padding: 3px 3px;
    border-radius: 9px;
}}
/* 图片筛选三颗（只看备注 / 只看收藏 / 显示全部）是互斥单选：当前那颗亮中性底纹，
   不画对勾（和 headerToggle:checked 同一个长相，T140 修订）。 */
QToolButton#slideFooter:checked {{
    background: {soft2};
    font-weight: 600;
}}
QToolButton#slideFooter:checked:hover {{
    background: {soft3};
}}
/* 图片筛选三颗的当前生效态：跟着「整曲波形颜色」`viz_color_bar`（随机 / 预设）动态变化，
   实心波形色 + 深墨字，一眼看出现在筛的是哪一种。不要把这里改回 `{accent}`：
   强调色同时给歌词当前句 / 播放键用，用户要求这 6 颗视图按钮和打圈的振幅波形同色。
   只在带 `accentToggle` 标记的按钮上生效，别的 slideFooter 按钮不受影响。 */
QToolButton#slideFooter[accentToggle="true"]:checked {{
    background: {toggle};
    color: {ink};
    font-weight: 600;
}}
QToolButton#slideFooter[accentToggle="true"]:checked:hover {{
    background: {toggle_hover};
}}
/* 歌词卡片右下角那两颗（重新生成 / 编辑歌词，T120）：比正文小一号、颜色压暗一档。
   它们不算"主操作"，别用强调色和播放键抢视线；hover 时回到正常文字色。 */
QToolButton#lyricsAction {{
    font-size: {FONT_LYRICS_ACTION}px;
    padding: 1px 6px;
    border-radius: 9px;
    color: {MUTED};
}}
QToolButton#lyricsAction:hover {{
    color: {TEXT};
    background: {soft2};
}}
/* 识别中 / 还没有歌词：两颗按钮置灰（T121，用户要求必须等有词之后才能点） */
QToolButton#lyricsAction:disabled {{
    color: {BORDER};
    background: transparent;
}}
/* 右上角那三颗开关（亮 / 中 / EN）勾上只表示"现在用的是它"：
   用一块中性底纹 + 加粗就够了。原来这里把字色设成强调色，
   用户把界面强调色换成藕紫以后，这三个字跟着变紫，看着像"按钮坏了"（T67）。
   强调色只留给真正代表"当前值"的东西：播放键、主按钮（#accent）、
   勾选框的打勾底、列表选中行、滑杆已播部分。 */
QToolButton#headerToggle {{
    padding: 4px 9px;
    border-radius: 10px;
}}
QToolButton#headerToggle:checked {{
    background: {soft2};
    font-weight: 600;
}}
QToolButton#headerToggle:checked:hover {{
    background: {soft3};
}}
/* 播放列表三种视图按钮（只听收藏 / 播放全部 / 播放歌单）的当前生效态：
   用实心「整曲波形颜色」+ 深墨字，整曲波形随机换色时它们一起动；不跟歌词 / 强调色走。
   只用 `accentToggle` 标记这三类视图按钮；右上角「暗 / 亮」仍走上面的中性底纹（T67）。 */
QToolButton#headerToggle[accentToggle="true"]:checked {{
    background: {toggle};
    color: {ink};
    font-weight: 600;
}}
QToolButton#headerToggle[accentToggle="true"]:checked:hover {{
    background: {toggle_hover};
}}
QToolButton#headerToggle[accentToggle="true"][active="true"] {{
    background: {toggle};
    color: {ink};
    font-weight: 600;
}}
QToolButton#headerToggle[accentToggle="true"][active="true"]:hover {{
    background: {toggle_hover};
}}
QToolButton#playButton {{
    background: {accent};
    color: {ink};
    border-radius: 22px;
    font-size: {FONT_PLAY_ICON}px;
    min-width: 44px;
    max-width: 44px;
    min-height: 44px;
    max-height: 44px;
}}
QToolButton#playButton:hover {{
    background: {accent_hover};
}}
QToolButton#playButton:pressed {{
    background: {accent_pressed};
}}
/* 播放条上的图标（⏮ ▶ ⏭ ⏹ / 播放模式 / 音量 / ☰）比全局 QToolButton 大一号：
   14px → 17px（约 +21%），主播放键 18px → 22px（约 +22%）——用户要求"缩放大概 20%"。
   只限定在 transportBar 里，别把标题栏和设置窗口的按钮一起放大。 */
QFrame#transportBar QToolButton {{
    font-size: {FONT_TRANSPORT_ICON}px;
    /* 图标放大后按钮也变宽；水平内边距收到 2px 把宽度还回去，
       否则左栏最小宽度会被顶大 40+px，1400 宽窗口下两栏不再等宽（test_ui_labels 会抓）。 */
    padding: 5px 2px;
}}
QFrame#transportBar QToolButton#playButton {{
    font-size: {FONT_PLAY_ICON}px;
}}
QPushButton {{
    background: {PANEL_HI};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px 14px;
    color: {TEXT};
}}
QPushButton:hover {{
    background: {btn_hover};
    border-color: {btn_hover_border};
}}
QPushButton:pressed {{
    background: {btn_pressed};
}}
/* 禁用的按钮必须一眼看出“点不动”：没找到可修的文件时，「开始修复 / 全选 / 回退 / 导出」
   全是灰的，只剩「关闭」能点（见 T43）。光靠 Qt 默认的置灰不够显眼 —— 暗色主题下
   默认画法几乎和可用态一样，用户会以为点了没反应 */
QPushButton:disabled {{
    background: {soft1};
    border-color: {BORDER};
    color: {MUTED};
}}
QPushButton:disabled:hover {{
    background: {soft1};
    border-color: {BORDER};
}}
QPushButton#accent:disabled {{
    background: {soft2};
    color: {MUTED};
}}
QPushButton#accent {{
    background: {accent};
    border: none;
    color: {ink};
    font-weight: 600;
}}
QPushButton#accent:hover {{
    background: {accent_hover};
}}
QLineEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {PANEL_HI};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 5px 9px;
    color: {TEXT};
    selection-background-color: {accent_dark};
}}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus {{
    border-color: {accent_dark};
}}
/* 总开关关掉后下面整块选项置灰（T130）：QSS 接管外观后 Qt 默认的 disabled
   几乎看不出变化，必须自己把字 / 底 / 边框一起压暗，用户才知道"现在改不了"。 */
QLineEdit:disabled, QTextEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
    color: {MUTED};
    background: {soft1};
    border-color: {BORDER};
}}
QCheckBox:disabled {{
    color: {MUTED};
}}
QLabel#timeLabel:disabled {{
    color: {BORDER};
}}
/* 数字框的上下箭头 / 下拉框的下拉三角：Qt 被 QSS 接管外观后就不再画默认箭头
   （`::up-arrow` 只认 `image: url(...)`，border 拼不出三角形），右侧只剩空方块，
   下拉框看着和普通输入框一样（用户原话"那个小箭头看不清楚"）。QSS 只管填色，
   三角形由 `ui/arrow_widgets.py` 在 `paintEvent` 里补画（和 checkbox 的对勾同一个
   套路，T34）。两边的宽度必须一致：`ARROW_BUTTON_W == 18`。 */
QSpinBox, QDoubleSpinBox {{
    padding-right: 22px;
}}
QComboBox {{
    padding-right: 26px;
}}
/* 配色下拉框右端要放一块颜色（`ui/color_combo.py`，T71）：把文字区收窄 20px，
   否则长一点的预设名（英文 `Apricot orange`）会压在色块上。色块本身由
   `ColorCombo.paintEvent` 补画 —— QSS 画不出"每项一个颜色"的方块。 */
QComboBox#colorChip {{
    padding-right: 46px;
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 24px;
    border: none;
    background: transparent;
}}
QComboBox::down-arrow {{
    image: none;
    width: 0;
    height: 0;
}}
QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border;
    width: 18px;
    background: {soft2};
    border-left: 1px solid {BORDER};
}}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-position: top right;
    border-top-right-radius: 7px;
}}
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-position: bottom right;
    border-bottom-right-radius: 7px;
}}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
    background: {accent_soft};
}}
/* 下拉弹层（`QComboBox` 的列表）：底纹**不再用 accent_dark**，改成"强调色淡淡
   兑进面板色"的 `popup_select`，并把 `selection-color` 显式钉成主题文字色（T96）。
   原来只设了 `selection-background-color: accent_dark`、没设 `selection-color`：
   当前项那一行的字色由调色板决定，遇到紫 / 琥珀这种中等明度的强调色时，
   暗色主题下会挑到深色字（"黑色的字"），亮色主题下会挑到浅色字（"和底一样看不见"）。
   底纹色由 `theme.popup_select_color()` 算好，保证与文字色对比度 ≥4.5:1，
   所以这里两种主题都用同一个文字色，不用再猜。 */
QComboBox QAbstractItemView {{
    background: {PANEL_HI};
    border: 1px solid {BORDER};
    selection-background-color: {popup_select};
    selection-color: {TEXT};
    outline: none;
}}
QListWidget {{
    background: transparent;
    border: none;
    outline: none;
}}
QListWidget#dirList {{
    background: {sunken};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 4px;
}}
QListWidget::item {{
    padding: 5px 8px;
    border-radius: 7px;
    color: {TEXT};
}}
QListWidget::item:hover {{
    background: {hover};
}}
QListWidget::item:selected {{
    background: {accent_soft};
    color: {sel_text};
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: {groove};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {accent};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 11px;
    height: 11px;
    margin: -4px 0;
    border-radius: 5px;
    background: {handle};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {scroll};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {scroll_hover};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    height: 0px;
    background: none;
}}
QTabWidget::pane {{
    border: 1px solid {BORDER};
    border-radius: 10px;
    top: -1px;
}}
QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 7px 16px;
    border-radius: 8px;
    margin-right: 4px;
}}
QTabBar::tab:selected {{
    color: {TEXT};
    background: {PANEL_HI};
}}
QCheckBox {{
    spacing: 8px;
    color: {TEXT};
}}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid {check_border};
    background: {PANEL_HI};
}}
QCheckBox::indicator:checked {{
    background: {accent};
    border-color: {accent};
}}
QCheckBox::indicator:disabled {{
    background: {soft1};
    border-color: {BORDER};
}}
QMenuBar {{
    background: {BG};
    color: {MUTED};
}}
QMenuBar::item {{
    padding: 5px 10px;
    background: transparent;
}}
QMenuBar::item:selected {{
    color: {TEXT};
    background: {PANEL_HI};
    border-radius: 6px;
}}
QMenu {{
    background: {PANEL_HI};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 5px;
}}
QMenu::item {{
    padding: 6px 22px 6px 14px;
    border-radius: 6px;
    color: {TEXT};
}}
QMenu::item:selected {{
    background: {accent_dark};
    color: {sel_text};
}}
/* 禁用的菜单项（例如当前没有可播曲目的歌单）必须一眼看出"看得到但点不动"：
   用主题 MUTED 灰色，鼠标划过也不亮强调色底纹（T156 续，用户点名要的）。
   规则放在 :selected 后面，同优先级下后写的覆盖前写的。 */
QMenu::item:disabled {{
    color: {MUTED};
    background: transparent;
}}
QMenu::item:disabled:selected {{
    color: {MUTED};
    background: transparent;
}}
QToolTip {{
    background: {PANEL_HI};
    color: {TEXT};
    border: 1px solid {BORDER};
    padding: 4px 7px;
    border-radius: 6px;
}}
"""

# 默认（暗色 + 护眼绿）那一套：主程序启动时先套上，之后主窗口会按 config 里的
# `ui_accent` / `ui_theme` 重新生成一份（`stylesheet(name, mode)`）再整窗套一次。
# `set_mode()` 必须先跑一遍：它把色表同步进 `BG / TEXT / MUTED / LINE …` 这些
# 模块级常量（自绘控件第一次 paint 就会读到它们，空串会画出一片透明）。
set_mode(DEFAULT_THEME)
QSS = stylesheet()
