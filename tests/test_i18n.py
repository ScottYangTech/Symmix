"""中英文界面切换的回归测试。

要点三条：
1. 词表（i18n_catalog.CATALOG）是唯一的翻译来源，缺条目不会崩（原样显示中文），
   但 `test_catalog_has_no_empty_values` 会把空译文抓出来；
2. `localize()` 必须**可来回切**：中文 → 英文 → 中文，第二次回来还得是中文原文
   （控件自己记着原话，不能靠“英译中”猜回去）；
3. 主窗口切语言后，菜单 / 勾选框 / 列表标题 / 窗口标题 / 状态栏要当场变，
   并且语言写进 config.json —— 下次启动还是这个语言。
"""
from __future__ import annotations

import os
import re
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtGui import QAction  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QCheckBox,
    QComboBox,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from symmix import PROJECT_URL  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui.i18n_catalog import CATALOG  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst
    i18n.set_language(i18n.ZH)


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 10.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def make_wav(path) -> None:
    t = np.arange(SR) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(str(path), np.stack([sig, sig], axis=1), SR)


@pytest.fixture()
def window(app, tmp_path):
    music = tmp_path / "music"
    music.mkdir(parents=True)
    make_wav(music / "a.wav")
    make_wav(music / "b.wav")

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1100, 660)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    yield win, Config(cfg_path)
    win.close()
    i18n.set_language(i18n.ZH)



# ---------------------------------------------------------------- 词表与 tr
def test_catalog_has_no_empty_values():
    """词表是手写的：空译文 / 空 key 会让英文界面里冒出空白，这里直接抓出来。"""
    bad = [k for k, v in CATALOG.items() if not k.strip() or not str(v).strip()]
    assert not bad, f"这些条目没有英文译文：{bad[:5]}"


def test_tr_switches_and_falls_back():
    i18n.set_language(i18n.ZH)
    assert i18n.tr("播放列表") == "播放列表"
    i18n.set_language(i18n.EN)
    assert i18n.tr("播放列表") == "Playlist"
    assert i18n.tr("这句词表里没有") == "这句词表里没有", "查不到就原样返回，不许崩"
    assert i18n.trf("音乐 {count} 首", count=3) == "3 tracks"
    i18n.set_language(i18n.ZH)
    assert i18n.trf("音乐 {count} 首", count=3) == "音乐 3 首"


def test_normalize_accepts_common_values():
    assert i18n.normalize("en") == i18n.EN
    assert i18n.normalize("en-US") == i18n.EN
    assert i18n.normalize("English") == i18n.EN
    assert i18n.normalize("zh") == i18n.ZH
    assert i18n.normalize("") == i18n.ZH
    assert i18n.normalize(None) == i18n.ZH


# ---------------------------------------------------------------- 控件树
@pytest.fixture()
def sample(app):
    root = QWidget()
    box = QVBoxLayout(root)
    label = QLabel("播放列表")
    button = QPushButton("取消")
    check = QCheckBox("对比")
    edit = QLineEdit()
    edit.setPlaceholderText("搜索标题 / 艺术家 / 唱片集 / 流派 / 年份 / 路径…")
    combo = QComboBox()
    combo.addItem("音乐目录")
    tabs = QTabWidget()
    tabs.addTab(QWidget(), "播放与显示")
    for w in (label, button, check, edit, combo, tabs):
        box.addWidget(w)
    i18n.set_language(i18n.ZH)
    i18n.localize(root)
    yield root, (label, button, check, edit, combo, tabs)
    root.deleteLater()
    i18n.set_language(i18n.ZH)


def test_localize_translates_and_round_trips(app, sample):
    root, (label, button, check, edit, combo, tabs) = sample
    assert label.text() == "播放列表"

    i18n.set_language(i18n.EN)
    i18n.localize(root)
    assert label.text() == "Playlist"
    assert button.text() == "Cancel"
    assert check.text() == "Compare"
    assert edit.placeholderText() == "Search title / artist / album / genre / year / path…"
    assert combo.itemText(0) == "Music folders"
    assert tabs.tabText(0) == "Playback and display"

    # 切回中文：必须靠控件记着的原话还原，不能拿英文反查
    i18n.set_language(i18n.ZH)
    i18n.localize(root)
    assert label.text() == "播放列表"
    assert button.text() == "取消"
    assert check.text() == "对比"
    assert edit.placeholderText() == "搜索标题 / 艺术家 / 唱片集 / 流派 / 年份 / 路径…"
    assert combo.itemText(0) == "音乐目录"
    assert tabs.tabText(0) == "播放与显示"


# ---------------------------------------------------------------- 主窗口
def test_window_switches_language_live(app, window):
    win, _cfg = window
    assert win.chk_compare.text() == "对比"

    win.set_language("en")
    pump(app, 0.1)

    assert win.chk_compare.text() == "Compare"
    assert win.menuBar().actions()[0].text() == "File"
    assert win.playlist_panel._title.text() == "Playlist (All)"
    assert win.windowTitle().startswith("Symmix · Local Music")
    assert win.btn_del_image.text() == "Delete"
    assert win.btn_img_prev.text() == "◀ Prev"
    # 状态栏只放"当时那件事"的回执（这里还留着启动扫描的结果），
    # 不再有"正在播放 X"这类稳态描述；左上角标题才是"现在在播什么"（T46）
    assert "正在播放" not in win.status_label.text()
    assert win.title_label.full_text() == "Nothing playing", "标题换语言要连全文一起换（显示时按宽度省略）"
    assert win.btn_lang.text() == "EN", "语言按钮只写现在哪套（T93）"
    assert win.cfg.get("language") == "en"

    win.set_language("zh")
    pump(app, 0.1)

    assert win.chk_compare.text() == "对比"
    assert win.menuBar().actions()[0].text() == "文件"
    assert win.playlist_panel._title.text() == "播放列表（全部）"
    assert win.cfg.get("language") == "zh"


def test_language_is_one_button_that_switches_both_ways(app, window):
    """中 / EN 合成**一颗**按钮，点一下就在两种语言之间来回切（T93）。

    症状：原来是「中」「EN」两颗并排、谁在用谁高亮 —— 正在用的那颗点了**没有任何
    反应**，想切回去得先认出"另一颗才是出口"。用户的原话："就像亮和暗那种，
    中文和英文应该也是一个图标：点一下切到英文、再点一下切回中文。"
    现在这颗文字写**现在哪套**、提示写"点了会变成哪套"，和「暗 / 亮」那颗一个规矩。
    """
    win, _cfg = window
    btn = win.btn_lang
    assert not btn.isCheckable(), "一颗动作按钮，不该再挂对勾（老写法是两颗互斥勾选）"
    assert btn.text() == "中", "文字写的是\"现在哪套\""
    assert "英文" in btn.toolTip(), "中文界面里提示要写「点击切到英文」"

    btn.click()
    pump(app, 0.1)
    assert win.cfg.get("language") == "en"
    assert btn.text() == "EN"
    assert "中文" in btn.toolTip(), "英文界面里提示要写「点击切到中文」"

    btn.click()          # 同一颗按钮再点一下：切回中文（老写法里这颗点了不响应）
    pump(app, 0.1)
    assert win.cfg.get("language") == "zh"
    assert btn.text() == "中"
    assert win.chk_compare.text() == "对比"


def test_menu_bar_titles_always_come_from_the_chinese_originals(app, window):
    """三条主菜单必须能来回切，而且**不靠 `localize()` 的缓存**（T47）。

    现场症状：界面已经切回中文，顶上还是 File / Playback / Help。
    菜单标题有两份副本（`QMenu.title()` 与菜单栏上那个 action 的文字），
    而 `localize()` 靠控件属性 `_zh_title` 记原文 —— 只要某一次把英文标题
    当成“原文”记了进去，之后无论切多少次中文都翻不回来。
    修法是把中文原文另存一份（`MainWindow._menu_sources`），每次换语言直接查表重设；
    这条用例连“缓存被写脏”的情形一起钉住。
    """
    win, _cfg = window
    bar = win.menuBar()

    def titles() -> list:
        return [a.text() for a in bar.actions()]

    assert titles() == ["文件", "播放", "帮助"]

    win.set_language("en")
    pump(app, 0.1)
    assert titles() == ["File", "Playback", "Help"]

    # 把缓存写脏：模拟历史上那次“把英文标题记成原文”
    for menu in win.findChildren(QMenu):
        if menu.property("_zh_title"):
            menu.setProperty("_zh_title", "File")

    win.set_language("zh")
    pump(app, 0.1)
    assert titles() == ["文件", "播放", "帮助"], "缓存脏了也要按中文原文表翻回来"


def test_language_is_persisted_and_restored(app, window):
    """语言写进配置：另起一个窗口（同一个 config.json）启动就是英文界面。"""
    win, saved = window
    win.set_language("en")
    pump(app, 0.1)
    win.cfg.save()

    other = MainWindow(Config(saved.path))
    other.resize(1000, 640)
    try:
        assert other.chk_compare.text() == "Compare", "启动时没有按配置恢复语言"
        assert other.cfg.get("language") == "en"
    finally:
        other.close()
        i18n.set_language(i18n.ZH)



def test_delete_notice_is_translated(app, window, monkeypatch):
    """英文界面下删歌提示也必须是英文（含“回收站 / 可还原”的意思），不许中英混排。"""
    from symmix import recycle

    win, _cfg = window
    win.set_language("en")
    pump(app, 0.1)

    monkeypatch.setenv("SYMMIX_TRASH", "1")
    monkeypatch.setattr(recycle, "_shell_trash", lambda path: (os.remove(path), True)[1])

    win.delete_track(0)
    pump(app, 0.1)

    notice = win.notice_text.text()
    assert "Recycle Bin" in notice, f"英文提示里没有写清去了回收站：{notice}"
    assert not any("\u4e00" <= ch <= "\u9fff" for ch in notice), f"英文界面里混进了中文：{notice}"
    assert "Recycle Bin" in win.status_label.text()


def test_about_body_lists_both_kinds_of_deletion(app, window):
    """「关于」是产品定位的公告栏：必须说清“音乐 + 图片汇总一起欣赏、并能定点删除”，
    不能只写删歌（用户提的补充需求就是“不喜欢的图片也可以删除”）。"""
    win, _cfg = window
    body = win._about_body()
    for must in ("Scott Yang", "MIT", "音乐", "图片", "回收站", "不得用于商业用途"):
        assert must in body, f"「关于」里缺少 {must}：{body}"

    win.set_language("en")
    pump(app, 0.1)
    body_en = win._about_body()
    assert "Scott Yang" in body_en and "Recycle Bin" in body_en, f"英文「关于」少了关键信息：{body_en}"
    assert "not be used commercially" in body_en, f"英文「关于」缺少联网歌词免责声明：{body_en}"
    assert not any("\u4e00" <= ch <= "\u9fff" for ch in body_en), f"英文「关于」里混进了中文：{body_en}"


def test_about_body_mentions_user_playlists_and_photo_notes(app, window):
    """「关于 → 它能做什么」不能漏掉自建歌单与图片备注（用户截图指出这两块缺失）。

    两句话都必须给出「入口在哪」和「结果是什么」，英文同步、不混中文。
    """
    win, _cfg = window
    body = win._about_body()
    for must in ("歌单", "播放歌单", "右键", "备注", "500 字", "只看备注"):
        assert must in body, f"「关于」里缺少 {must}：{body}"

    win.set_language("en")
    pump(app, 0.1)
    body_en = win._about_body()
    for must in ("playlist", "Playlists", "right-click", "Note", "500 characters", "Notes only"):
        assert must in body_en, f"英文「关于」里缺少 {must}：{body_en}"
    assert not any("\u4e00" <= ch <= "\u9fff" for ch in body_en), f"英文「关于」里混进了中文：{body_en}"


def test_about_body_mentions_photo_zoom_extended_audio_and_batch_actions(app, window):
    """「关于」要补上三件藏在手势 / 设置 / 右键菜单里的能力（v1.2.0）：
    图片墙滚轮缩放 + 放大后拖动平移 + 全屏时音乐继续播放、可选的扩展音频格式
    （FFmpeg 按需安装、默认关闭），以及多选后的右键批量操作。不写出来用户发现不了；
    英文同步、不混中文。"""
    win, _cfg = window
    body = win._about_body()
    for must in ("滚轮", "放大", "全屏", "音乐继续播放"):
        assert must in body, f"「关于」里缺少 {must}：{body}"
    for must in ("m4a", "aac", "wma", "ape", "FFmpeg", "默认关闭"):
        assert must in body, f"「关于」里缺少 {must}：{body}"
    for must in ("右键", "批量", "歌单", "对比波形", "纯音乐"):
        assert must in body, f"「关于」里缺少 {must}：{body}"

    win.set_language("en")
    pump(app, 0.1)
    body_en = win._about_body()
    for must in ("wheel", "zoom", "fullscreen", "music keeps playing"):
        assert must in body_en, f"英文「关于」里缺少 {must}：{body_en}"
    for must in ("m4a", "aac", "wma", "ape", "FFmpeg", "off by default"):
        assert must in body_en, f"英文「关于」里缺少 {must}：{body_en}"
    for must in ("Right-click", "batch", "playlists", "waveforms", "instrumental"):
        assert must in body_en, f"英文「关于」里缺少 {must}：{body_en}"
    assert not any("\u4e00" <= ch <= "\u9fff" for ch in body_en), f"英文「关于」里混进了中文：{body_en}"
    win.set_language("zh")
    pump(app, 0.1)


def test_about_body_links_to_the_project_page(app, window):
    """「关于」里要有项目主页链接，而且**真的能点**（不是一段死字）。

    用户的原话：\"在 Scott Yang 下面的某个地方，存放该项目的 GitHub 的链接是否合适？
    点击链接可跳转到 GitHub，若有新版本可直接下载。这也是变相地加了自己的原创版权位置。\"
    所以两件事一起钉：① 正文里有可点的 `<a href>`；② `_about()` 弹出的那个 QMessageBox
    把正文 QLabel 的 `linkActivated` 接到了 `_open_project_page`（`QMessageBox.about()`
    那种静态写法点了没反应）。
    """
    win, _cfg = window
    body = win._about_body()
    assert f'<a href="{PROJECT_URL}">{PROJECT_URL}</a>' in body, f"「关于」里没有可点的项目主页：{body}"
    assert body.index("Scott Yang") < body.index(PROJECT_URL), "链接应该排在作者下面一行"

    # 无头环境里"点一下"不真开浏览器：只验它走的是我们那条路、不会把模态框卡住
    assert win._open_project_page(PROJECT_URL) is False
    assert win._open_project_page() is False        # 不给参数就用 PROJECT_URL


def test_about_dialog_wires_the_link_and_does_not_block_headless(app, window, monkeypatch):
    """`_about_box()` 里的正文 QLabel 必须真的把链接接到处理函数上，而 `_about()` 在
    无头环境里立刻返回（不 exec 模态框，否则自动化测试卡死不返回）。

    为什么单独验一次"接上了"：`QMessageBox.about()` 那种静态写法的正文 QLabel
    既不开 `openExternalLinks`、也没人接 `linkActivated`，链接就成了死字。
    """
    win, _cfg = window
    seen: list[str] = []
    monkeypatch.setattr(win, "_open_project_page", lambda url="": seen.append(url) or True)

    box = win._about_box()
    try:
        assert PROJECT_URL in box.text()
        label = box.findChild(QLabel, "qt_msgbox_label")
        assert label is not None, "没拿到正文 QLabel（Qt 的 objectName 变了？）"
        assert not label.openExternalLinks(), "自己开浏览器会绕过 headless 判断"
        label.linkActivated.emit(PROJECT_URL)
        assert seen == [PROJECT_URL], "「关于」里的链接没有接到 _open_project_page"
    finally:
        box.deleteLater()

    before = win.status_label.text()
    win._about()                 # 无头环境：必须立刻返回，且不写状态栏
    assert win.status_label.text() == before


def test_about_box_does_not_grow_taller_than_a_laptop_screen(app, window, monkeypatch):
    """「关于」的正文很长，QMessageBox 默认只按 ~400px 折行 —— 英文下会竖着排到
    一千多像素高，在 768 高的笔记本屏上连「确定」都够不着。

    在 1366 宽的屏幕下，正文宽度用上限 1000px（T143：原来写死 1100 会让 175% / 200%
    缩放的高分屏把右侧裁掉），中英两种语言都要落在 760px 以内。
    """
    from symmix.ui import i18n

    win, _cfg = window
    monkeypatch.setattr(win, "_about_available_width", lambda: 1366)
    for lang in (i18n.ZH, i18n.EN):
        i18n.set_language(lang)
        try:
            box = win._about_box()
            try:
                label = box.findChild(QLabel, "qt_msgbox_label")
                assert label is not None
                assert label.minimumWidth() == 1000
                assert label.maximumWidth() == 1000, "只设下限不设上限，窄屏上会被裁掉"
                label.adjustSize()
                assert box.sizeHint().height() <= 760, (
                    f"{lang} 界面下「关于」高到 {box.sizeHint().height()}px，超出常见笔记本屏"
                )
            finally:
                box.deleteLater()
        finally:
            i18n.set_language(i18n.ZH)


def test_about_box_fits_a_narrow_high_dpi_screen_without_clipping(app, window, monkeypatch):
    """高分屏（175% / 200%）下逻辑宽度只有 ~1097 / 960px，正文不再写死 1100。

    现场症状：用户截图的「关于」窗口右侧整截文字没显示出来，因为 QLabel 最小宽度 1100
    大于屏幕可用宽度，QMessageBox 被屏幕夹窄后 QLabel 仍按 1100 排版。现在正文宽度按
    屏幕可用宽度收窄（并给左右留 18px），同时显式折行。
    """
    from symmix.ui import i18n

    win, _cfg = window
    monkeypatch.setattr(win, "_about_available_width", lambda: 960)
    for lang in (i18n.ZH, i18n.EN):
        i18n.set_language(lang)
        try:
            box = win._about_box()
            try:
                label = box.findChild(QLabel, "qt_msgbox_label")
                assert label is not None
                assert label.wordWrap(), "正文必须折行，否则长句会撑出窗口"
                assert label.minimumWidth() == label.maximumWidth() == 820
                assert box.sizeHint().width() <= 960, (
                    f"{lang} 界面「关于」要求 {box.sizeHint().width()}px，比 960px 的屏幕宽"
                )
                margins = box.layout().contentsMargins()
                assert margins.left() >= 18 and margins.right() >= 36, "左右要留白（右边更宽）"
                # 真显示时窗口可能被屏幕夹窄；正文必须跟着收、右侧留下固定空白，
                # 不能伸出窗口被裁掉（用户截图反馈右侧文字被截断）。
                box.show()
                app.processEvents()
                right = label.mapTo(box, label.rect().topRight()).x()
                assert box.width() - right >= 30, (
                    f"{lang} 界面正文贴到窗口右边：box={box.width()}，正文右边={right}"
                )
            finally:
                box.close()
                box.deleteLater()
        finally:
            i18n.set_language(i18n.ZH)


def test_settings_dialog_english_buttons_suffix_and_tab(app, tmp_path):
    """英文设置页里两个歌词目录「选择…」、数字框「分钟」后缀、标签页标题都要翻。

    现场症状（用户截图）：歌词页两个按钮还是中文「选择…」；「播放与显示」标签页显示
    成 `Playback display`（`&` 被 Qt 当成助记符吞了，还会给下一个字母加下划线）；
    单曲时长上限输入框里还是「180 分钟」。
    """
    from symmix.ui.settings_dialog import SettingsDialog

    cfg = Config(str(tmp_path / "config.json"))
    i18n.set_language(i18n.EN)
    try:
        dlg = SettingsDialog(cfg)
        try:
            assert dlg.btn_lyrics_root.text() == "Choose…"
            assert dlg.btn_lyrics_ref_root.text() == "Choose…"
            assert dlg.long_spin.suffix() == " min"
            assert dlg.tabs.tabText(dlg.tabs.count() - 1) == "Playback and display"
            assert "&" not in dlg.tabs.tabText(dlg.tabs.count() - 1)
        finally:
            dlg.deleteLater()
            app.processEvents()
    finally:
        i18n.set_language(i18n.ZH)


def test_settings_dialog_fits_a_1280_screen_in_english(app, tmp_path):
    """英文界面下设置窗口不许被长句顶宽。

    现场症状：切到英文后设置窗口最窄要 1903px 宽 —— 1366 的笔记本屏整块装不下，
    右边一片内容直接跑到屏幕外面。根因是几条**不许折行**的提示文字和下拉框 / 数字框
    挤在同一排：QLabel 不折行时它的 `minimumSizeHint()` 就是整句宽度，那一排被顶到
    1300px 上下，整页跟着变宽。

    两轮修法：先把这些提示改成折行（1903 → 1186）；三颗配色都加上「随机（默认）」
    之后，`ColorCombo` 因为第一项变长、各自要 222px，那两颗下拉框 + 两个标签 + 色号提示
    同排时又顶到 1234px —— 于是把那串色号提示**挪到单独一行**（1058px）。
    T144 把每页包进 `QScrollArea` 之后，整对话框的 `minimumSizeHint()` 只剩滚动区
    自己的几百像素，量它已经量不出页面内容宽度 —— 所以这里先让对话框按新文案
    重算一次 `_measure_content()`，再比真正拿去定窗口的 `_content_width`。

    所以这条钉两件事：① 英文下内容宽度落在 1200px 以内（留出 1280 逻辑屏的余量）；
    ② 中文不许跟着变宽 —— 中文是基线（≤1000px）。
    """
    from symmix.ui.settings_dialog import SettingsDialog

    cfg = Config(str(tmp_path / "config.json"))
    widths: dict[str, int] = {}
    for lang in (i18n.ZH, i18n.EN):
        i18n.set_language(lang)
        try:
            dlg = SettingsDialog(cfg)
            try:
                dlg._measure_content()
                widths[lang] = dlg._content_width
            finally:
                dlg.deleteLater()
        finally:
            i18n.set_language(i18n.ZH)

    assert widths[i18n.ZH] <= 1000, f"中文下设置窗口内容要 {widths[i18n.ZH]}px 宽"
    assert widths[i18n.EN] <= 1200, (
        f"英文下设置窗口内容要 {widths[i18n.EN]}px 宽，1280 的笔记本屏放不下"
        f"（中文是 {widths[i18n.ZH]}px）"
    )


def test_every_menu_action_is_translated(app, window):
    """英文界面下菜单项**一条都不许**留中文。

    现场症状（用户截图报的）：「Playback 菜单里那条播放 / 暂停（空格）还是中文」。
    根因是菜单项走的是 `localize()` 查表（`QAction` 单独扫一遍），而词表里只收了
    「播放 / 暂停」（快捷键表用的那条），没收带「（空格）」后缀的这一条 ——
    查不到就原样显示中文，不崩、不报错，只能靠眼睛发现。
    这里把整棵窗口的 QAction 全扫一遍，任何一条中文都算红。
    """
    win, _cfg = window
    win.set_language("en")
    pump(app, 0.1)

    cjk = re.compile(r"[\u4e00-\u9fff]")
    actions = [act.text() for act in win.findChildren(QAction)]
    bad = [text for text in actions if cjk.search(text)]
    assert bad == [], f"英文界面里这些菜单项还是中文（往 i18n_catalog.CATALOG 里补）：{bad}"
    assert "Play / pause (Space)" in actions, f"播放 / 暂停那条没翻译：{actions}"
