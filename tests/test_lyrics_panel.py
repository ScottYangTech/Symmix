"""歌词面板（`ui/lyrics_panel.py`）的回归测试：状态、高亮行、绘制不炸。

在防什么：

1. **没词 / 纯音乐 / 有词**三种状态必须分得开：把"纯音乐"画成"暂无歌词"，
   用户会以为这首还没分析过，又点一次"分析"白跑几小时；
2. **当前行**由播放进度算出来（不是"每句都亮"）：`line_at` 与面板上的高亮必须一致，
   否则歌词滚到下一句、字还亮在上面那句；
3. **绘制路径**不许抛异常（空歌词、超长句、几万行的文件都要能画）——
   `paintEvent` 里抛异常在 PySide6 里只打 stderr，用户看到的是"歌词区域一片空白"。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtGui import QColor, QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.lyrics import parse_lrc, parse_plain  # noqa: E402
from symmix.ui import lyrics_status as lyric_status  # noqa: E402
from symmix.ui.lyrics_panel import LyricsPanel  # noqa: E402

# Qt 控件必须在 QApplication 之后才能创建（模块级创建，和其余界面测试同一套写法）
app = QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _restore_theme():
    """`theme.set_mode()` 是进程级的：碰过必须还原成暗色（不变量 19）。"""
    yield
    theme.set_mode(theme.MODE_DARK)


def panel() -> LyricsPanel:
    widget = LyricsPanel()
    widget.resize(420, LyricsPanel.HEIGHT)
    return widget


def test_states_of_empty_plain_timed():
    widget = panel()
    assert widget.state() == "empty"
    assert widget.has_lyrics() is False
    assert widget.grab().isNull() is False        # 空状态也要能画

    widget.set_lyrics(parse_plain("甲\n乙\n"))
    assert widget.state() == "plain"
    assert widget.has_lyrics() is True
    assert widget.current_line() == -1            # 无时间轴没有"当前行"

    widget.set_lyrics(parse_lrc("[00:01.00]甲\n[00:05.00]乙\n"))
    assert widget.state() == "timed"
    assert widget.current_line() == -1            # 刚切歌、还没唱到第一句
    widget.set_position(1.0)
    assert widget.current_line() == 0


def test_lyrics_body_font_is_twenty_percent_larger():
    """歌词正文比控件字号放大 20%（用户反馈原来字偏小），且正文不用粗体。"""
    widget = panel()
    base = QFont(widget.font())
    body = widget._body_font()
    assert body.bold() is False
    if base.pixelSize() > 0:
        assert body.pixelSize() == round(base.pixelSize() * LyricsPanel.BODY_FONT_SCALE)
    else:
        assert body.pointSizeF() == pytest.approx(
            base.pointSizeF() * LyricsPanel.BODY_FONT_SCALE
        )
    widget.set_lyrics(parse_lrc("[00:01.00]甲方言很美\\n"))
    assert widget.grab().isNull() is False


def test_instrumental_is_not_reported_as_missing_lyrics():
    widget = panel()
    widget.set_lyrics(None, instrumental=True)
    assert widget.state() == "instrumental"
    assert widget.has_lyrics() is False
    assert widget.grab().isNull() is False


def test_instrumental_shows_the_fixed_sentence_in_highlight_style():
    """纯音乐不再画灰色小字：居中一句固定的话，粗体 + 跟当前歌词色一起变（T138）。

    用户拿别的播放器对照：对方显示「此歌曲为没有填词的纯音乐，请您欣赏」是醒目的一行，
    我们原来那句「纯音乐（没有歌词）」又灰又细、换主题也不变，像是缺数据。
    这里同时钉住：字不再随播放进度变化，颜色真的跟着 `set_color()` 走。
    """
    widget = panel()
    widget.set_lyrics(None, instrumental=True)
    assert widget.instrumental_text() == "此歌曲为没有填词的纯音乐，请您欣赏。"
    assert widget._bold_body_font().bold() is True
    assert widget.has_lyrics() is False

    def count_pixels(match) -> int:
        image = widget.grab().toImage()
        body = widget._body_rect(float(widget.width()), float(widget.height()))
        hits = 0
        for y in range(int(body.top()), int(body.bottom()) + 1):
            for x in range(int(body.left()), int(body.right()) + 1):
                if match(QColor(image.pixel(x, y))):
                    hits += 1
        assert hits > 20, "纯音乐那句固定说明没有用当前歌词色画出来"
        return hits

    widget.set_color("#ff3366")
    widget.set_position(123.0)                    # 固定一句话，不跟时间轴变化
    count_pixels(lambda c: c.red() > 180 and c.green() < 120 and c.blue() < 160)
    widget.set_color("#33cc66")
    count_pixels(lambda c: c.green() > 150 and c.red() < 130)


def test_current_line_follows_position():
    widget = panel()
    widget.set_lyrics(parse_lrc("[00:10.00]a\n[00:20.00]b\n[00:30.00]c\n"))
    widget.set_position(0)
    assert widget.current_line() == -1            # 前奏
    widget.set_position(10.0)
    assert widget.current_line() == 0
    widget.set_position(25.0)
    assert widget.current_line() == 1
    widget.set_position(9999)
    assert widget.current_line() == 2


def test_position_never_raises_on_bad_input():
    widget = panel()
    widget.set_lyrics(parse_lrc("[00:01.00]a\n"))
    widget.set_position(None)                     # type: ignore[arg-type]
    widget.set_position("oops")                   # type: ignore[arg-type]
    widget.set_position(-5)
    assert widget.current_line() == -1


def test_render_long_lines_and_many_lines():
    widget = panel()
    lines = "\n".join(f"[00:{i // 60:02d}:{i % 60:02d}.00]" + "很长的歌词" * 40 for i in range(600))
    widget.set_lyrics(parse_lrc(lines))
    widget.set_position(300)
    pix = widget.grab()
    assert pix.isNull() is False
    # 只画看得见的那几行：不允许整份 600 行每帧全排一遍（这里只验证不抛异常 + 有像素）
    assert pix.width() == widget.width()


def test_set_color_accepts_names_and_ignores_garbage():
    widget = panel()
    widget.set_color("#ff8800")
    assert widget._color == QColor("#ff8800")
    widget.set_color("")
    assert widget._color.isValid()
    widget.set_color("not-a-color")
    assert widget._color.isValid()


def test_light_theme_also_paints():
    widget = panel()
    widget.set_lyrics(parse_lrc("[00:01.00]a\n[00:03.00]b\n"))
    widget.set_position(2)
    theme.set_mode(theme.MODE_LIGHT)
    assert widget.grab().isNull() is False
    theme.set_mode(theme.MODE_DARK)
    assert widget.grab().isNull() is False


def test_panel_reports_zero_width_hint():
    """长歌词不许把左列顶宽：sizeHint 横向必须是 0（§5-A 的规矩）。"""
    widget = panel()
    widget.set_lyrics(parse_lrc("[00:01.00]" + "很长的歌词" * 200 + "\n"))
    assert widget.sizeHint().width() == 0
    assert widget.minimumSizeHint().width() == 0


# ---------------------------------------------------------------- 时间轴（T136）
def test_global_offset_api_is_gone_and_positions_follow_the_file():
    """T136：设置里的全局时间偏移已删除；面板按歌词原时间轴显示，非法位置当 0。"""
    widget = panel()
    widget.set_lyrics(parse_lrc("[00:10.00]a\n[00:20.00]b\n"))
    assert not hasattr(widget, "set_offset")
    assert not hasattr(widget, "offset")
    widget.set_position(10.0)
    assert widget.current_line() == 0
    widget.set_position("oops")                 # type: ignore[arg-type]
    assert widget.current_line() == -1
    widget.set_position(20.0)
    assert widget.current_line() == 1


# ---------------------------------------------------------------- 识别进度（T119）
def test_progress_badge_is_clamped_and_reset():
    """进度画在卡片右上角：0~100 之外的值夹回来，-1 = 收掉（没有在识别）。"""
    widget = panel()
    assert widget.progress() == -1
    widget.set_progress(42)
    assert widget.progress() == 42
    widget.set_progress(999)
    assert widget.progress() == 100
    widget.set_progress(-7)
    assert widget.progress() == -1
    widget.set_progress("oops")                 # type: ignore[arg-type]
    assert widget.progress() == -1
    assert widget.grab().isNull() is False      # 带角标也要能画


def test_progress_badge_does_not_change_the_highlight():
    """角标只是叠在卡片上的一行小字：推进进度不许动高亮行 / 滚动位置。"""
    widget = panel()
    widget.set_lyrics(parse_lrc("[00:10.00]a\n[00:20.00]b\n"))
    widget.set_position(15.0)
    line, anchor = widget.current_line(), widget._anchor
    widget.set_progress(80)
    assert (widget.current_line(), widget._anchor) == (line, anchor)


# ---------------------------------------------------------------- 迟到的同步（T119）
def test_resetting_lyrics_keeps_the_highlight_instead_of_flashing_back():
    """识别途中每听出一句都会把整份歌词重推一次：高亮不许闪回第一句。

    原来的 `set_lyrics()` 顺手把 `_pos` / `_anchor` 清零，而主窗口下一次
    `set_position()` 要等 100 ms 后的轮询 —— 这一小段时间里当前句变回"前奏"，
    用户看到的是歌词一行行往下长、高亮却在第一句和当前句之间来回跳。
    """
    widget = panel()
    widget.set_lyrics(parse_lrc("[00:10.00]a\n[00:20.00]b\n"))
    widget.set_position(25.0)
    assert widget.current_line() == 1

    widget.set_lyrics(parse_lrc("[00:10.00]a\n[00:20.00]b\n[00:30.00]c\n"))
    assert widget.current_line() == 1          # 没有补 set_position() 也停在第 2 句
    assert widget._anchor > 0


def test_switching_to_an_empty_song_resets_the_position():
    """换到"还没有歌词"的那首必须清掉位置：否则下一份歌词一推进来就停在旧位置。"""
    widget = panel()
    widget.set_lyrics(parse_lrc("[00:10.00]a\n"))
    widget.set_position(60.0)
    widget.set_lyrics(None)
    assert widget.current_line() == -1
    widget.set_lyrics(parse_lrc("[00:10.00]a\n"))
    assert widget.current_line() == -1          # 回到"还没唱到第一句"


# ---------------------------------------------------------------- 动作按钮 / 进度条（T120）
def test_action_buttons_emit_signals():
    """右下角四颗按钮要真的把动作交回主窗口（不是画着好看的假按钮）。"""
    widget = panel()
    widget.set_lyrics(parse_lrc("[00:01.00]一句\n"))
    regen, edit, convert = [], [], []
    widget.regenRequested.connect(lambda: regen.append(1))
    widget.editRequested.connect(lambda: edit.append(1))
    widget.convertRequested.connect(lambda: convert.append(1))
    widget.btn_regen.click()
    widget.btn_edit.click()
    widget.btn_convert.click()
    assert regen == [1] and edit == [1] and convert == [1]


def test_action_buttons_keep_regenerate_and_instrumental_live_while_recognizing():
    """T121 / T135 / T138 / T152：识别中「重新生成」「这是纯音乐」不许置灰。

    截图里 19% 时两颗全灰：用户既不能重来一遍、也不能立刻叫停并标成纯音乐；
    「编辑歌词 / 简繁转换」仍等识别结束（识别中既没有新词可编辑，转换也会和
    随后写回的结果打架）。T152 起「重新生成」是手动触发在线查找的唯一入口，
    所以空曲目、没词时也必须可点（不再置灰）。
    """
    widget = panel()
    assert widget.btn_regen.isEnabled() is True
    assert widget.btn_edit.isEnabled() is False
    assert widget.btn_convert.isEnabled() is False
    assert widget.btn_instrumental.isEnabled() is True

    widget.set_progress(17)
    assert widget.btn_regen.isEnabled() is True, "识别中要能点「重新生成」叫停重来"
    assert widget.btn_instrumental.isEnabled() is True, "识别中要能点「这是纯音乐」叫停任务"
    assert widget.btn_edit.isEnabled() is False
    assert widget.btn_convert.isEnabled() is False

    # 已有歌词且识别结束之后：重新生成 / 编辑 / 转换都亮
    widget.set_progress(-1)
    widget.set_lyrics(parse_lrc("[00:01.00]第一句\n"))
    assert widget.btn_regen.isEnabled() is True
    assert widget.btn_edit.isEnabled() is True
    assert widget.btn_convert.isEnabled() is True

    # 对已有歌词的歌重新生成时：重新生成保持可点，编辑 / 转换置灰
    widget.set_progress(0)
    assert widget.btn_regen.isEnabled() is True
    assert widget.btn_edit.isEnabled() is False
    assert widget.btn_convert.isEnabled() is False
    widget.set_progress(-1)
    assert widget.btn_regen.isEnabled() is True
    assert widget.btn_convert.isEnabled() is True

    # 切回没词的歌：重新生成仍然可点（手动在线查找入口）；编辑 / 转换置灰
    widget.set_lyrics(None)
    assert widget.btn_regen.isEnabled() is True
    assert widget.btn_edit.isEnabled() is False
    assert widget.btn_convert.isEnabled() is False
    widget.set_lyrics(None, instrumental=True)
    assert widget.btn_convert.isEnabled() is False
    assert widget.btn_regen.isEnabled() is True
    assert widget.btn_edit.isEnabled() is False, "纯音乐不许编辑歌词，只能重新生成（T168）"

    # 就算面板还残留「纯音乐」那句结论，只要进度在走，两颗都要可点（T138）
    widget.set_progress(19)
    assert widget.btn_regen.isEnabled() is True
    assert widget.btn_instrumental.isEnabled() is True
    assert widget.btn_edit.isEnabled() is False
    assert widget.btn_convert.isEnabled() is False


def test_action_buttons_hide_when_the_panel_is_too_small():
    """对比模式把面板压到 56px / 窄窗口时整栏收起，正文恢复满宽（不压扁文字）。"""
    widget = panel()
    widget.resize(240, LyricsPanel.MIN_H)
    widget._place_actions()
    assert widget.btn_regen.isHidden() is True
    assert widget.btn_edit.isHidden() is True
    assert widget.btn_convert.isHidden() is True
    assert not hasattr(widget, "btn_sources"), "联网源写死在程序里，卡片上不再有这颗按钮（T130）"
    assert widget._actions_w == 0

    # 对比模式（88px）里整栏也收起：用户说这样正好，对比时基本不关心重新处理歌词。
    widget.resize(420, LyricsPanel.COMPARE_H)
    widget._place_actions()
    assert widget.btn_regen.isHidden() is True
    assert widget.btn_edit.isHidden() is True
    assert widget.btn_convert.isHidden() is True
    assert widget.btn_instrumental.isHidden() is True
    assert widget._actions_w == 0

    widget.resize(420, LyricsPanel.HEIGHT)
    widget._place_actions()
    assert widget.btn_regen.isHidden() is False
    assert widget.btn_convert.isHidden() is False
    assert widget._actions_w > 0

    # 四颗按钮都在面板内、彼此不重叠，也不压到顶部图例（T135 的关键几何账）
    buttons = (
        widget.btn_regen, widget.btn_edit, widget.btn_convert, widget.btn_instrumental,
    )
    rects = [button.geometry() for button in buttons]
    assert all(rect.top() >= 0 and rect.bottom() <= widget.height() for rect in rects)
    for i, first in enumerate(rects):
        for second in rects[i + 1:]:
            assert not first.intersects(second), (first, second)
    legend_bottom = widget._legend_rect(
        float(widget.width()), float(widget.height())
    ).bottom()
    assert min(rect.top() for rect in rects) >= legend_bottom


def test_instrumental_button_emits_and_disables_when_already_marked():
    """「这是纯音乐」在没词 / 识别中 / 排队时都可点；标过之后置灰（T128）。"""
    widget = panel()
    hits = []
    widget.instrumentalRequested.connect(lambda: hits.append(1))
    assert widget.btn_instrumental.isEnabled() is True
    widget.set_progress(17)                    # 正在识别：仍要能叫停并标成纯音乐
    assert widget.btn_instrumental.isEnabled() is True
    widget.btn_instrumental.click()
    assert hits == [1]

    widget.set_progress(-1)
    widget.set_lyrics(None, instrumental=True)
    assert widget.btn_instrumental.isEnabled() is False
    widget.set_lyrics(None)
    assert widget.btn_instrumental.isEnabled() is True


def test_progress_time_texts_degrade_by_width():
    """耗时 / 剩余文案按宽度降级：全量 → 只剩剩余 → 只剩百分比（T128）。"""
    widget = panel()
    widget.set_progress(45)
    widget.set_progress_time("1:12", "2 分钟")
    full, short, narrow = widget._progress_texts()
    assert "45%" in full and "1:12" in full and "2 分钟" in full
    assert short == "45% · 还剩约 2 分钟"
    assert narrow == "45%"
    assert widget.progress_elapsed() == "1:12"
    assert widget.progress_remaining() == "2 分钟"

    class FakeMetrics:
        @staticmethod
        def horizontalAdvance(text: str) -> int:  # noqa: N802 - QFontMetrics 命名
            return 10 * len(text)

    fm = FakeMetrics()
    wide = 10 * len(full) + 8 + 24 + 5
    medium = 10 * len(short) + 8 + 24 + 5
    assert widget._fit_progress_label(fm, wide)[0] == full
    assert widget._fit_progress_label(fm, medium)[0] == short
    assert widget._fit_progress_label(fm, 20)[0] == narrow

    # 只算出「已用」、还没算出剩余：写「估算中」而不是一个假数字
    widget.set_progress_time("1:12", "")
    full, short, narrow = widget._progress_texts()
    assert "已用 1:12" in full and "估算中" in full
    assert short == "45% · 已用 1:12"
    assert narrow == "45%"
    widget.set_progress(60)
    assert widget.grab().isNull() is False
    # 收起进度（-1）必须把耗时文案一起清掉，否则下一首会带上一首的 1:12
    widget.set_progress(-1)
    assert widget.progress_elapsed() == ""
    assert widget.progress_remaining() == ""


def test_legend_lists_all_seven_icons_and_collapses_in_compare_height():
    """卡片顶部图例：七种状态一个都不能漏；对比模式压到 88px 时整行收起。"""
    kinds = [kind for kind, _label in LyricsPanel.LEGEND_ITEMS]
    assert set(kinds) == {
        lyric_status.LYRIC_EXTERNAL,
        lyric_status.LYRIC_GENERATED,
        lyric_status.LYRIC_EDITED,
        lyric_status.LYRIC_INSTRUMENTAL,
        lyric_status.LYRIC_FAILED,
        lyric_status.LYRIC_ANALYZING,
        lyric_status.LYRIC_QUEUED,
    }
    widget = panel()
    assert widget.legend_visible() is True
    assert widget.grab().isNull() is False
    body_with_legend = widget._body_rect(float(widget.width()), float(widget.height()))
    widget.resize(420, LyricsPanel.COMPARE_H)
    assert widget.legend_visible() is False
    assert widget.grab().isNull() is False
    body_compare = widget._body_rect(float(widget.width()), float(widget.height()))
    assert body_compare.top() < body_with_legend.top(), "收起图例后正文要回到顶部"
    assert widget.sizeHint().width() == 0, "图例文字不许把左列顶宽"


def test_legend_renders_in_empty_and_timed_states_and_after_retranslate():
    """空状态 / 有歌词两种状态下都能画图例；切语言重写短词后也不许抛异常。"""
    widget = panel()
    assert widget.grab().isNull() is False
    widget.set_lyrics(parse_lrc("[00:01.00]a\n"))
    assert widget.grab().isNull() is False
    widget.retranslate()
    assert widget.grab().isNull() is False


def test_progress_bar_paints_in_both_lyrics_and_empty_states():
    """进度条画在说明牌下方 / 卡片底部：两种状态都必须能画（离屏 grab 不炸）。"""
    widget = panel()
    widget.set_progress(64)
    assert widget.grab().isNull() is False
    widget.set_lyrics(parse_lrc("[00:01.00]a\n[00:03.00]b\n"))
    widget.set_position(2)
    assert widget.grab().isNull() is False


def test_source_line_is_shown_with_lyrics_and_cleared_without_them():
    """T121 续：面板左下角写清当前歌词来源；没词 / 换歌清空。"""
    widget = panel()
    widget.set_source("来源：参考歌词目录：D:/ref/Song A.lrc")
    widget.set_lyrics(parse_lrc("[00:01.00]a\n[00:03.00]b\n"))
    assert widget.source().endswith("Song A.lrc")
    assert widget.grab().isNull() is False
    widget.set_lyrics(None)
    assert widget.source() == ""


def test_scrolling_lyrics_do_not_overlap_source_or_progress():
    """T122 续：滚动歌词必须严格裁在来源行 / 进度条上方，不许压住左下角文字。

    用户实测：内嵌歌词来源较长，且当前句靠近底部时，最下一行歌词直接画进了
    「来源：…」那一行，两段文字糊在一起。所以正文区域按底部预留量收缩、绘制时
    再 `setClipRect()`；来源行有进度条时也要各自占一行，不能互相覆盖。
    """
    widget = panel()
    widget.set_source("来源：歌曲内嵌歌词：D:/Music/歌曲W.mp3")
    widget.set_lyrics(parse_lrc(
        "[00:01.00]第一句\n[00:02.00]第二句\n[00:03.00]第三句\n"
        "[00:04.00]第四句\n[00:05.00]第五句\n[00:06.00]第六句\n"
    ))
    widget.set_position(3.5)
    w, h = float(widget.width()), float(widget.height())
    body = widget._lyrics_rect(w, h)
    source = widget._source_rect(w, h)
    assert body.bottom() <= source.top() + 1e-6

    widget.set_progress(42)
    body = widget._lyrics_rect(w, h)
    progress = widget._progress_rect(w, h)
    assert body.bottom() <= progress.top() + 1e-6
    assert progress.bottom() <= source.top() + 1e-6
    assert widget.grab().isNull() is False

def test_plain_lyrics_can_scroll_with_the_wheel_and_reset_on_new_lyrics():
    """T131：无时间轴歌词整段可滚（原来只能看第一屏，后面几行永远读不到）。"""
    widget = panel()
    text = "\n".join(f"第 {i} 句" for i in range(80))
    widget.set_lyrics(parse_plain(text))
    assert widget.plain_max_scroll() > 0
    assert widget.plain_scroll() == 0

    before = widget.grab()
    assert widget.scroll_plain_lines(5) is True
    assert widget.plain_scroll() > 0
    after = widget.grab()
    assert after.isNull() is False
    assert before.toImage() != after.toImage(), "滚动后画面应该真的变了"

    # 滚动到边界夹住，不越界。
    widget.scroll_plain_lines(9999)
    assert widget.plain_scroll() == pytest.approx(widget.plain_max_scroll())
    assert widget.scroll_plain_lines(1) is False
    widget.scroll_plain_lines(-9999)
    assert widget.plain_scroll() == 0

    # 换一份歌词：滚动位置回到顶部。
    widget.scroll_plain_lines(3)
    widget.set_lyrics(parse_plain("新的一份\n第二行"))
    assert widget.plain_scroll() == 0

