"""「打开所在目录」按钮 + 行尾三个操作按钮布局的回归测试。

用户为什么提这个需求：音乐 / 图片常常成批躺在很深的子目录里，界面上看到的
是一批"都不想要"的文件 —— 挨个点删除太慢，跳到那个目录里用资源管理器批量
清理更省事。所以：

1. 曲目行尾有「目录 / 移动 / 删除」三个带文字的按钮，删除离前两个明显更远；
2. 点「打开目录」= 在资源管理器里打开该曲目所在目录并选中它；
3. 图片墙「下一张 ▶」后面有「打开目录」，跳到当前这张图所在目录；
4. 目录不在了 / 无头环境（自动化测试）时**不弹窗口**、如实报错。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFontMetrics, QPixmap  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import util  # noqa: E402,F401  (无头环境断言用)
from symmix.config import Config  # noqa: E402
from symmix.ui import main_window as mw  # noqa: E402
from symmix.ui.i18n import tr  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.playlist_panel import (  # noqa: E402
    ACTION_BUTTON_W,
    ACTION_DELETE_GAP,
    ACTION_FAV_GAP,
    ACTION_FAV_W,
    ACTION_TEXT_PAD,
    ACTION_TEXTS,
    ROLE_INDEX,
    action_button_rects,
    action_button_widths,
    action_font,
)

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_wav(path) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * 2)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)


def make_png(path) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(120, 80)
    pm.fill(QColor("#3366cc"))
    pm.save(path)


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 8.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture()
def window(app, tmp_path):
    music = tmp_path / "music"
    images = tmp_path / "img"
    make_wav(str(music / "a.wav"))
    make_wav(str(music / "b.wav"))
    make_png(str(images / "p1.png"))

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1100, 660)
    win.show()
    pump(app, 0.3)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    yield win, music, images
    win.close()


# ---------------------------------------------------------------- 按钮几何
def test_three_row_buttons_are_ordered_and_delete_stands_apart():
    """行尾三个按钮从左到右是 打开目录 → 移动 → 删除，且删除与它们拉开距离。

    删除是不可逆操作：和"打开目录 / 移动"贴在一起，鼠标连点两下就会误删。
    宽度不是写死的常量，而是按当前语言的文字量出来的（T36），所以这里
    跟 `action_button_widths()` 对账，而不是跟某个数字对账。
    """
    row = QRectF(0, 0, 600, 40)
    widths = action_button_widths()
    rects = action_button_rects(row, move_enabled=True, widths=widths)
    assert rects["dir"].right() <= rects["move"].left()
    gap = rects["del"].left() - rects["move"].right()
    assert gap >= ACTION_DELETE_GAP, f"删除按钮离移动按钮只有 {gap}px，太近了"
    for name, box in rects.items():
        assert box.width() == widths[name]
        if name == "fav":
            # ♥ 不是一个字、也没有底框：它按 `ACTION_FAV_W`（一颗心 + 一点点内边距）
            # 占位，硬套两字按钮的 38px 会让整行右边空出一大块（T86）。
            assert box.width() >= ACTION_FAV_W
            continue
        # 最窄也得容得下自己的文字：写死两字的宽度会把「打开目录」裁掉半截
        assert box.width() >= ACTION_BUTTON_W

    # ♥ 在「打开目录」左边，间隔比文字按钮之间松一点（它没有底框，贴太近像丢了）
    gap_fav = rects["dir"].left() - rects["fav"].right()
    assert gap_fav >= ACTION_FAV_GAP - 0.5, f"♥ 和「打开目录」只隔了 {gap_fav}px"

    # 「移动文件」关掉时那一个按钮不出现，另外两个位置不变
    off = action_button_rects(row, move_enabled=False, widths=widths)
    assert set(off) == {"dir", "del", "fav"}
    assert off["del"] == rects["del"]


def test_row_dir_button_says_open_folder_in_both_languages(app, window):
    """行尾第一个按钮必须写「打开目录」（英文 "Open folder"），并且宽度量得下。

    症状（用户反馈）："图1：'目录' 这个问题还是未解决，包括按钮显示和文字描述
    都没有改对" —— 行尾那颗按钮当时只写「目录」（名词，读不出动作），
    左下角说明行也跟着写「目录」。
    现在：按钮写「打开目录」，宽度按字体量；左下角常驻说明行已整行移除
    （用户反馈"老显示比较碍眼"），不再有第二处文案需要跟按钮对齐。
    """
    win, _music, _images = window
    panel = win.playlist_panel
    for lang in ("zh", "en"):
        win.set_language(lang)
        pump(app, 0.1)
        widths = action_button_widths()
        metrics = QFontMetrics(action_font())
        # 1) 中文是动宾结构，英文是 "Open folder"：两种语言都不能只剩名词
        assert ACTION_TEXTS["dir"] == "打开目录"
        assert tr("打开目录") == ("打开目录" if lang == "zh" else "Open folder"), (
            f"[{lang}] 行尾按钮文字不对：{tr('打开目录')}"
        )
        # 2) 按钮宽度要容得下自己的文字（+ 内边距），否则又会被裁
        for name, text in ACTION_TEXTS.items():
            need = metrics.horizontalAdvance(tr(text)) + ACTION_TEXT_PAD
            assert widths[name] >= need - 0.5, (
                f"[{lang}] 「{tr(text)}」需要 {need:.0f}px，只给了 {widths[name]:.0f}px"
            )
        # 3) 四字按钮必须比两字按钮宽（写死宽度就会相等 → 文字被裁）
        assert widths["dir"] > widths["del"]

    # 4) 左下角不再挂常驻说明行（用户明确要求去掉），列表本身也不挂 tooltip
    win.set_language("zh")
    pump(app, 0.1)
    assert not hasattr(panel, "_hint"), "左下角常驻说明行应该已经移除"
    assert panel._list.toolTip() == ""


# ---------------------------------------------------------------- 曲目
def test_track_dir_button_reveals_the_file(app, window, monkeypatch):
    """点行尾「打开目录」：在资源管理器里打开这条曲目所在目录并选中它。"""
    win, music, _images = window
    calls = []
    monkeypatch.setattr(mw, "reveal_in_explorer", lambda path, **kw: calls.append(path) or True)

    target = str(music / "a.wav")
    index = win.playlist.index_of(target)
    assert index is not None
    win.playlist_panel.select_index(index)
    pump(app, 0.1)

    # 像用户那样点在行尾「打开目录」按钮上（走真实的命中测试，不是直接 emit）
    lst = win.playlist_panel._list
    row = next(r for r in range(lst.count()) if lst.item(r).data(ROLE_INDEX) == index)
    rect = lst.visualRect(lst.model().index(row, 0))
    # 宽度必须和列表实际用的字体一致（T36：绘制 / 命中测试共用一份宽度）
    box = action_button_rects(
        rect, move_enabled=lst.move_enabled, widths=action_button_widths(lst.font())
    )["dir"]
    QTest.mouseClick(lst.viewport(), Qt.LeftButton, Qt.NoModifier, box.center().toPoint())
    pump(app, 0.2)

    assert calls == [target], f"没有按这条曲目的路径去打开目录：{calls}"
    assert "已在资源管理器里打开" in win.status_label.text()


def test_track_dir_button_reports_failure_without_a_window(app, window, monkeypatch):
    """无头环境 / 目录不在了：不弹资源管理器，只在提示条里说清楚。"""
    win, music, _images = window
    win.open_track_dir(win.playlist.index_of(str(music / "a.wav")))
    # 离屏测试里 headless() 为真：必须走"打不开"这条路，而不是真的开窗口
    assert win.notice_bar.isVisible()
    assert "打不开目录" in win.notice_text.text()


def test_open_image_dir_button_reveals_current_photo(app, window, monkeypatch):
    """图片墙「打开目录」：跳到当前这张图所在目录。"""
    win, _music, images = window
    calls = []
    monkeypatch.setattr(mw, "reveal_in_explorer", lambda path, **kw: calls.append(path) or True)

    current = win.slideshow.current_path
    assert current
    assert str(images) in current

    win.btn_img_dir.click()
    pump(app, 0.1)

    assert calls == [current], f"没有按当前这张图的路径去打开目录：{calls}"
    assert "已在资源管理器里打开" in win.status_label.text()


# ---------------------------------------------------------------- explorer 命令行（T33）
def test_explorer_command_keeps_select_switch_outside_the_quotes():
    """`/select,` 必须留在引号外面，否则资源管理器会打开「文档」而不是目标目录。

    症状：点「目录」之后资源管理器跳到了别处（用户原话"跳转后的路径不对"）。
    根因：`Popen(["explorer", "/select,D:\\a b\\x.mp3"])` 会把整个参数当成一个
    含空格的 token 加引号，变成 `"/select,D:\\a b\\x.mp3"` —— explorer 认不出
    被引号包住的开关，只好打开一个默认目录。修法：拼成一条命令字符串，
    引号只包路径。
    """
    cmd = util.explorer_select_command(r"D:\a b\c.mp3")
    assert cmd == 'explorer /select,"D:\\a b\\c.mp3"'
    assert not cmd.startswith('"explorer'), "第一个 token 不能被引号包住"


def test_reveal_in_explorer_selects_through_the_shell_api(tmp_path, monkeypatch):
    """优先走 Shell 的 `SHOpenFolderAndSelectItems`：它一定把目标那一行选中（T105）。

    用户报的现象：点「打开目录」以后文件夹开了，可那个文件**没有高亮**，
    一千多首里还得自己找。`explorer /select` 交给的是已经在跑的那个 explorer 进程，
    它忙 / 那个文件夹本来就开着时经常只把窗口拉到前面、不选中。
    """
    monkeypatch.setattr(util, "headless", lambda: False)
    target = tmp_path / "有 空格 的目录" / "a.mp3"
    target.parent.mkdir()
    target.write_bytes(b"x")

    seen = []
    monkeypatch.setattr(util, "_shell_open_and_select", lambda path: seen.append(path) or True)
    monkeypatch.setattr(
        util.subprocess, "Popen", lambda *a, **kw: pytest.fail("Shell API 能用就别绕命令行")
    )

    assert util.reveal_in_explorer(str(target)) is True
    assert seen == [os.path.normpath(str(target))], "该由 Shell API 打开并选中这个文件"


def test_reveal_in_explorer_falls_back_to_one_command_string(tmp_path, monkeypatch):
    """Shell API 不可用（非 Windows / COM 起不来）时退回 `explorer /select` 那条命令。

    交出去的必须是**一个字符串**（list 形式会被二次加引号，explorer 认不出开关，
    见 T33）；这条兜底路一直在，只是不再当主力。
    """
    monkeypatch.setattr(util, "headless", lambda: False)
    monkeypatch.setattr(util, "_shell_open_and_select", lambda path: False)
    target = tmp_path / "有 空格 的目录" / "a.mp3"
    target.parent.mkdir()
    target.write_bytes(b"x")

    seen = []
    monkeypatch.setattr(util.subprocess, "Popen", lambda cmd, *a, **kw: seen.append(cmd))

    assert util.reveal_in_explorer(str(target)) is True
    assert seen, "没有调用 explorer"
    assert isinstance(seen[0], str), f"应该传字符串给 explorer：{seen!r}"
    assert seen[0] == util.explorer_select_command(os.path.normpath(str(target)))


def test_reveal_in_explorer_refuses_a_missing_file(tmp_path, monkeypatch):
    """文件已经不在了：不打开任何窗口、返回 False（别把用户丢到「文档」）。"""
    monkeypatch.setattr(util, "headless", lambda: False)
    monkeypatch.setattr(
        util.os, "startfile", lambda *a, **kw: pytest.fail("文件不存在时不该打开窗口")
    )
    assert util.reveal_in_explorer(str(tmp_path / "not-here.mp3")) is False


# ---------------------------------------------------------------- 底部按钮不被压窄（T35）
def test_slide_footer_buttons_keep_their_full_text(app, window):
    """图片墙底部那排按钮得按自己的 sizeHint 显示，不能被布局静默压窄。

    症状（用户反馈）："Open Folder 和 打开目录 未显示全"。
    根因：`QHBoxLayout` 空间不够时不会报错，而是默默把每个子控件压到 sizeHint 以下，
    文字被裁成"打开目…"。修法（T35）：右侧栏的最小宽度按"最窄排法里最宽那一行"的
    按钮总宽钉死（`MainWindow._fit_slide_footer`），再配上 12px 的字号、去掉 emoji。
    （宽窗口会自动收成一排，见 T42，但最小宽度仍按两排算，别把 980 的窗口顶宽。）

    这里查两件事：
    1. 两种语言下 `_fit_slide_footer()` 都把图片墙的最小宽度抬到了"最宽那一行"的总宽；
    2. 窗口真有那么宽时，每颗按钮实际宽度都 ≥ 自己的 sizeHint（文字不裁）。
    """
    win, _music, _images = window
    for lang in ("zh", "en"):
        win.set_language(lang)
        pump(app, 0.1)
        rows = win._slide_footer_rows
        assert len(rows) == 2, (
            "窄排法是两行（翻页 + 旋转 / 打开目录 + 暂停 + 全屏 + 删除）"
        )

        def row_need(row) -> int:
            """这一行真正要占的宽度：按钮 sizeHint 之和 + 真实间距。

            间距是 4px；挂着「删除图片」的那一行还多一条 10px 隔离带。
            原来这里写的是 `4 * (len(row) + 1)`（把隔离带也按 4px 算成两段），
            **比真实需要更大**，所以以前能过；加了「全屏」之后英文那行反而
            比这个近似值更宽，2px 的缺口才露出来（T56）。
            """
            gap = 4 * (len(row) - 1)
            if win.btn_del_image in row:
                gap += win._footer_bar.DELETE_GAP
            return sum(btn.sizeHint().width() for btn in row) + gap

        need = max(row_need(row) for row in rows)
        assert win.slideshow.minimumWidth() >= min(need, 760), (
            f"[{lang}] 图片墙最小宽度没跟着按钮总宽走："
            f"{win.slideshow.minimumWidth()} < {need}"
        )

        # 把窗口放宽到"右侧栏一定放得下"，此时谁再被压窄就是布局没用上最小宽度
        win.resize(need * 2 + 120, win.height())
        pump(app, 0.1)
        for btn in win._slide_footer_buttons:
            width, hint = btn.width(), btn.sizeHint().width()
            assert width >= hint, f"[{lang}] 按钮「{btn.text()}」被压窄了：{width} < {hint}"

