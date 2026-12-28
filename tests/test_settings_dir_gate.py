"""设置窗口的目录清单：只装"真有东西"的目录；「移除所选」按列表选中走（T64 / T137）。

用户连着报过的问题，这里一条条钉住：

1. 拖一个**空目录**进设置 → 提示说"没找到文件"，目录却已经写进 `config.json`；
2. 手工「添加目录…」选一个空目录 → 同样的毛病（清单里攒了一串扫不出东西的目录）；
3. 删多个目录时只删掉第一个；
4. 没选中任何目录时删掉了"最后碰过的那一行"；
5. 勾选（参与扫描）和高亮选中（「移除所选」的作用对象）必须是两套状态：
   按选中的删，勾选不再决定删谁；列表要支持单选、Ctrl / Shift + 单击、拖动多选。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.scanner import scan_audio  # noqa: E402
from symmix.ui import settings_dialog as settings_module  # noqa: E402
from symmix.ui.settings_dialog import SettingsDialog, drop_scan_summary  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_wav(path: str, seconds: float = 1.0) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * seconds)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)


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


def _dialog(tmp_path, dirs: list[str], which: str = "music") -> SettingsDialog:
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set_paths(which, dirs)
    return SettingsDialog(cfg)




# --------------------------------------------------------------- 空目录不许进清单
def test_dropped_empty_dir_is_not_saved(tmp_path, app):
    """拖进一个空目录：**提示之后清单不许变**（问题 1）。

    旧行为是先 `add_paths()` 写进 config.json，再弹「该目录下没有找到任何图片文件」——
    用户看到的提示和实际结果自相矛盾，还得自己再点一次「移除所选」。
    """
    empty = tmp_path / "空目录"
    empty.mkdir()
    dialog = _dialog(tmp_path, [])
    try:
        editor = dialog.image_editor
        editor._scan_add_done([(str(empty), settings_module.scan_images(str(empty)))])
        assert dialog.cfg.paths("image") == [], "空目录不许写进清单"
        assert editor._list.count() == 0
    finally:
        dialog.reject()
        pump(app, 0.05)


def test_dropped_dir_with_files_is_saved(tmp_path, app):
    """有东西的目录照旧能加（别为了拦空目录把正常流程也拦掉）。"""
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"))
    dialog = _dialog(tmp_path, [])
    try:
        editor = dialog.music_editor
        result = scan_audio(str(music))
        assert result.count == 1
        editor._scan_add_done([(str(music), result)])
        assert dialog.cfg.paths("music") == [str(music)]
    finally:
        dialog.reject()
        pump(app, 0.05)


def test_drop_into_settings_scans_in_the_background_then_adds(tmp_path, app):
    """走真正那条路（后台线程 → 信号 → 落盘）：有东西的加、空的跳过。"""
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"))
    empty = tmp_path / "空目录"
    empty.mkdir()
    dialog = _dialog(tmp_path, [])
    try:
        dialog.music_editor._drop_dirs([str(music), str(empty)])
        assert wait_until(app, lambda: dialog.cfg.paths("music") == [str(music)])
        pump(app, 0.2)
        assert str(empty) not in dialog.cfg.paths("music")
    finally:
        dialog.reject()
        pump(app, 0.05)


def test_drop_scan_summary_says_which_dir_was_skipped(tmp_path, app):
    """回执要逐个点名：哪个加了、哪个是空的（主窗口拖放与设置窗口共用这一份）。"""
    good = tmp_path / "music"
    make_wav(str(good / "a.wav"))
    empty = tmp_path / "empty"
    empty.mkdir()
    summary, keep = drop_scan_summary(
        [(str(good), scan_audio(str(good))), (str(empty), scan_audio(str(empty)))], "music"
    )
    assert keep == [str(good)]
    assert "empty" in summary and "跳过" in summary


def test_added_nothing_receipt_says_list_untouched(tmp_path, app, monkeypatch):
    """一个都没加时，回执必须明确写"清单没动"，否则用户不知道到底加没加（问题 1）。"""
    empty = tmp_path / "空目录"
    empty.mkdir()
    seen: list[str] = []
    dialog = _dialog(tmp_path, [])
    monkeypatch.setattr(settings_module, "headless", lambda: False)
    monkeypatch.setattr(
        settings_module.QMessageBox,
        "information",
        staticmethod(lambda *a, **k: seen.append(str(a[2]) if len(a) > 2 else "")),
    )
    try:
        dialog.music_editor._scan_add_done([(str(empty), scan_audio(str(empty)))])
        assert dialog.cfg.paths("music") == []
        assert seen and "清单没动" in seen[0]
    finally:
        dialog.reject()
        pump(app, 0.05)


# --------------------------------------------------------------- 移除所选
def test_remove_takes_every_selected_dir(tmp_path, app, monkeypatch):
    """选中三个里的两个 -> 两个一起删掉（问题 3：原来只删第一个）。

    这里还同时钉住 T137：选中但**取消勾选**的照样删，勾着但**没选中**的留着 ——
    「移除所选」只认列表里的高亮选中，不再认勾选。
    """
    dirs = [str(tmp_path / n) for n in ("d1", "d2", "d3")]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
    dialog = _dialog(tmp_path, dirs)
    asked: list[str] = []
    monkeypatch.setattr(
        settings_module.QMessageBox,
        "question",
        staticmethod(
            lambda *a, **k: (asked.append(str(a[2]) if len(a) > 2 else ""), QMessageBox.Yes)[1]
        ),
    )
    try:
        editor = dialog.music_editor
        # 第 1、3 行：选中但取消勾选；第 2 行：勾着但没选中
        editor._list.item(0).setCheckState(Qt.Unchecked)
        editor._list.item(2).setCheckState(Qt.Unchecked)
        editor._list.item(0).setSelected(True)
        editor._list.item(2).setSelected(True)
        editor._remove()
        assert dialog.cfg.paths("music") == [dirs[1]], "选中的两个要一起移除，勾着的第 2 行留着"
        assert asked and "2" in asked[0], "确认框要说清这次要删几个"
    finally:
        dialog.reject()
        pump(app, 0.05)


def test_remove_without_selected_dir_does_nothing(tmp_path, app, monkeypatch):
    """一个都没选中：**一条都不许删**，只回一句"先选中"（问题 4）。

    哪怕所有行都勾着（参与扫描），没高亮选中任何一行时也不许替用户猜。
    """
    dirs = [str(tmp_path / n) for n in ("d1", "d2")]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
    dialog = _dialog(tmp_path, dirs)
    informed: list[str] = []
    monkeypatch.setattr(
        settings_module.QMessageBox,
        "information",
        staticmethod(lambda *a, **k: informed.append(str(a[2]) if len(a) > 2 else "")),
    )
    monkeypatch.setattr(
        settings_module.QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes)
    )
    try:
        editor = dialog.music_editor
        editor._list.clearSelection()
        editor._remove()
        assert dialog.cfg.paths("music") == dirs, "没选中就不许删"
        assert informed and "选中" in informed[0], "提示要说清先选中，而不是先勾选"
    finally:
        dialog.reject()
        pump(app, 0.05)


def test_selected_dir_is_removed_even_without_check(tmp_path, app, monkeypatch):
    """只选中、没勾选（不参与扫描）也要能删 —— 两套状态互不干扰（T137）。"""
    dirs = [str(tmp_path / n) for n in ("d1", "d2")]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
    dialog = _dialog(tmp_path, dirs)
    monkeypatch.setattr(
        settings_module.QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes)
    )
    try:
        editor = dialog.music_editor
        editor._list.item(0).setCheckState(Qt.Unchecked)
        editor._list.item(0).setSelected(True)
        assert editor._selected_paths() == [dirs[0]]
        editor._remove()
        assert dialog.cfg.paths("music") == [dirs[1]]
    finally:
        dialog.reject()
        pump(app, 0.05)


def test_checked_paths_follow_check_state(tmp_path, app):
    """`_checked_paths()` 只认勾选状态（它表示"参与扫描"），不再决定「移除所选」删谁。"""
    dirs = [str(tmp_path / n) for n in ("d1", "d2", "d3")]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
    dialog = _dialog(tmp_path, dirs)
    try:
        assert dialog.music_editor._checked_paths() == dirs, "新建的行默认是勾上的"
        for row in (0, 1):
            dialog.music_editor._list.item(row).setCheckState(Qt.Unchecked)
        assert dialog.music_editor._checked_paths() == [dirs[2]]
    finally:
        dialog.reject()
        pump(app, 0.05)


def test_dir_list_supports_single_ctrl_shift_and_drag_multiselect(tmp_path, app):
    """列表真的能单选 / Ctrl + 单击多选 / Shift + 单击连选 / 拖动多选（T137）。

    用户在设置里要批量删目录，靠勾选一行行点太麻烦；列表必须是 `ExtendedSelection`，
    单击只留一行，Ctrl 点击追加，Shift 点击连选，按住鼠标拖过几行也能划选。
    """
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QAbstractItemView

    dirs = [str(tmp_path / f"d{i}") for i in range(5)]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
    dialog = _dialog(tmp_path, dirs)
    dialog.show()
    app.processEvents()
    try:
        editor = dialog.music_editor
        lst = editor._list
        assert lst.selectionMode() == QAbstractItemView.ExtendedSelection, "列表必须支持多选"

        def center(row: int):  # noqa: ANN202
            return lst.visualItemRect(lst.item(row)).center()

        def selected_rows() -> list[int]:
            return sorted(lst.row(item) for item in lst.selectedItems())

        QTest.mouseClick(lst.viewport(), Qt.LeftButton, Qt.NoModifier, center(0))
        app.processEvents()
        assert selected_rows() == [0], "单击只选一行"

        QTest.mouseClick(lst.viewport(), Qt.LeftButton, Qt.ControlModifier, center(2))
        app.processEvents()
        assert selected_rows() == [0, 2], "Ctrl + 单击追加多选"

        lst.clearSelection()
        QTest.mouseClick(lst.viewport(), Qt.LeftButton, Qt.NoModifier, center(0))
        QTest.mouseClick(lst.viewport(), Qt.LeftButton, Qt.ShiftModifier, center(3))
        app.processEvents()
        assert selected_rows() == [0, 1, 2, 3], "Shift + 单击连选一段"

        lst.clearSelection()
        QTest.mousePress(lst.viewport(), Qt.LeftButton, Qt.NoModifier, center(0))
        app.processEvents()
        QTest.mouseMove(lst.viewport(), center(2), 50)
        app.processEvents()
        QTest.mouseRelease(lst.viewport(), Qt.LeftButton, Qt.NoModifier, center(2))
        app.processEvents()
        rows = selected_rows()
        assert 0 in rows and 1 in rows and 2 in rows and 3 not in rows, "按住鼠标拖动也能划选"
    finally:
        dialog.reject()
        pump(app, 0.05)
