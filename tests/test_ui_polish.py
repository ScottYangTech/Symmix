"""三处「英文界面里漏了中文」+「禁用按钮看不出」+「底部按钮排两行」的回归测试。

用户反馈（对应 TROUBLESHOOTING 的 T42 / T43）：

1. EN 界面导入图片目录，弹窗写的是「可播放photo 5 个。」
   —— 句子是领域层 `ScanResult.message()` 拼的中文串，只把 `kind` 换成了英文；
2. EN 界面导入音乐目录，同样是「可播放music 2 个。」；
3. EN 界面「设置 → 图片」里，切换间隔仍显示「1 秒」；
4. 「修复中文乱码标签」没找到可修的文件时，除了「关闭」其它按钮看起来仍可点；
5. 图片墙底部那排按钮在宽窗口里也硬分两行。

这里钉住：句子模板跟着语言走、单位后缀跟着语言走、两套主题都有 `QPushButton:disabled`、
没有可修项时只有「关闭」能点。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import tagfix, theme  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.scanner import ScanResult  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui.i18n import tr  # noqa: E402
from symmix.ui.settings_dialog import SettingsDialog, scan_message  # noqa: E402
from symmix.ui.tagfix_dialog import TagFixDialog  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst
    i18n.set_language(i18n.ZH)


@pytest.fixture(autouse=True)
def _restore_zh_and_dark():
    """语言与主题都是进程级状态：每个用例后还原，免得污染后面模块的断言。"""
    yield
    i18n.set_language(i18n.ZH)
    theme.set_mode(theme.DEFAULT_THEME)


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 5.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def has_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


# --------------------------------------------------- 1 / 2. 扫描结果整句翻译
def _result(files, unsupported) -> ScanResult:
    return ScanResult(root="C:/x", files=list(files), unsupported=list(unsupported))


def test_scan_message_is_fully_english(app):
    """英文界面里「扫描结果」不许再出现汉字（原来会拼出「可播放photo 5 个。」）。"""
    i18n.set_language(i18n.EN)
    photo, music = tr("图片"), tr("音乐")
    cases = (
        (_result(["a.jpg"] * 5, []), photo, "Playable photo files: 5."),
        (_result(["a.mp3"] * 2, []), music, "Playable music files: 2."),
        (_result([], ["a.m4a"]), photo, "No playable photo files in this folder."),
        (_result([], []), music, "No music files found in this folder."),
    )
    for result, kind, expected in cases:
        text = scan_message(result, kind)
        assert not has_cjk(text), f"英文界面里还是中文：{text}"
        assert expected in text, f"英文文案不对：{text!r} 里找不到 {expected!r}"


def test_scan_message_keeps_mixed_counts_english(app):
    """既有可播放文件、又有不支持的文件时，两边都得是英文（含扩展名汇总）。"""
    i18n.set_language(i18n.EN)
    text = scan_message(_result(["a.jpg", "b.jpg"], ["c.m4a", "d.M4A", "e.psd"]), "photo")
    assert not has_cjk(text), f"英文界面里还是中文：{text}"
    assert "Playable photo files: 2." in text
    assert "3 unsupported file(s)" in text
    assert "m4a×2" in text and "psd×1" in text
    assert "、" not in text, "英文里不该出现中文顿号"


def test_scan_message_stays_identical_to_the_domain_wording_in_chinese(app):
    """中文界面那句话必须和领域层 `ScanResult.message()` 逐字一致（别把中文改跑偏）。"""
    i18n.set_language(i18n.ZH)
    cases = (
        (_result(["a.jpg"] * 3, []), "图片"),
        (_result([], []), "音乐"),
        (_result(["a.jpg"], ["b.psd", "c.psd"]), "图片"),
        (_result([], ["b.psd"]), "音乐"),
        # 超过 4 种扩展名：要带「等 N 种」尾巴
        (
            _result(
                [],
                [f"x{i}.{ext}" for i, ext in enumerate(("m4a", "psd", "cr2", "tif", "webp"))],
            ),
            "图片",
        ),
    )
    for result, kind in cases:
        assert scan_message(result, kind) == result.message(kind)


# --------------------------------------------------- 3. 「 秒」后缀跟着语言走
def test_interval_suffix_is_translated(app, tmp_path):
    """设置窗口「切换间隔」的单位：中文「 秒」，英文「 s」（原来英文里仍是中文）。"""
    i18n.set_language(i18n.ZH)
    dialog = SettingsDialog(Config(str(tmp_path / "config.json")))
    try:
        assert dialog.interval.suffix() == " 秒"
        i18n.set_language(i18n.EN)
        i18n.localize(dialog)
        assert dialog.interval.suffix() == " s", dialog.interval.suffix()
        assert not has_cjk(dialog.interval.suffix())
        assert dialog.interval.text().endswith("s")
    finally:
        dialog.close()


# --------------------------------------------------- 4. 禁用按钮要一眼看出来
@pytest.mark.parametrize("mode", theme.THEME_ORDER)
def test_disabled_push_buttons_are_dimmed_in_both_themes(mode):
    """两套主题的 QSS 里都要有 `QPushButton:disabled`（灰字 + 凹底，且 hover 不会染回去）。

    为什么不能只靠 Qt 默认：暗色主题下默认禁用态几乎和可用态一样，
    用户会以为「点了没反应」是程序卡住（T43）。
    """
    theme.set_mode(mode)
    qss = theme.stylesheet(mode=mode)
    assert "QPushButton:disabled {" in qss, f"[{mode}] 没有禁用态样式"
    block = qss.split("QPushButton:disabled {", 1)[1].split("}", 1)[0]
    muted = theme.PALETTES[mode]["muted"]
    assert f"color: {muted}" in block, f"[{mode}] 禁用态没变灰：{block}"
    assert "QPushButton:disabled:hover {" in qss, f"[{mode}] hover 会把禁用态染回原样"


# --------------------------------------------------- 5. 没东西可修时只剩「关闭」
def test_tagfix_buttons_are_grey_when_nothing_to_fix(app, monkeypatch):
    """没有乱码标签时，「全选 / 全不选 / 开始修复 / 回退 / 导出」全部置灰，只有「关闭」可点。"""
    monkeypatch.setattr(tagfix, "backup_stats", lambda: (0, 0))

    dialog = TagFixDialog([])
    try:
        assert wait_until(app, lambda: not dialog._busy and dialog._thread is not None)
        pump(app, 0.1)
        assert dialog.items == []
        for button in (
            dialog.btn_all, dialog.btn_none, dialog.btn_fix,
            dialog.btn_revert_bad, dialog.btn_revert_all, dialog.btn_report,
        ):
            assert not button.isEnabled(), f"「{button.text()}」在没东西可修时还能点"
        assert dialog.btn_close.isEnabled(), "「关闭」必须一直能点"
    finally:
        # 不要调 close()：这个模态窗口从未 show 过，某些平台插件上 close 会卡住
        if dialog._thread is not None:
            dialog._thread.wait(3000)
            dialog._thread = None
        dialog.hide()
        dialog.deleteLater()


def test_revert_all_is_grey_when_only_old_backups_exist(app, monkeypatch):
    """备份目录里有上一次留下的备份、但本窗口没修过任何文件时，「全部回退」必须置灰（T48）。

    症状：列表空着，按钮却亮着；点下去会把**上一次修复**留下的备份静默还原 ——
    那些文件可能早被改名或删掉，用户在这个窗口里根本看不到它们
    （用户原话"对客户不可见和不可预知"）。回退只对本窗口里刚修过的条目生效。
    """
    monkeypatch.setattr(tagfix, "backup_stats", lambda: (5, 1024 * 1024))

    dialog = TagFixDialog([])
    try:
        assert wait_until(app, lambda: not dialog._busy and dialog._thread is not None)
        pump(app, 0.1)
        assert dialog.items == []
        assert not dialog.btn_revert_all.isEnabled(), \
            "本窗口没修过任何文件，「全部回退」不该能点（历史备份不自动还原）"
    finally:
        if dialog._thread is not None:
            dialog._thread.wait(3000)
            dialog._thread = None
        dialog.hide()
        dialog.deleteLater()

