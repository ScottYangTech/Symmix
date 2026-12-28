"""拔盘 / 插回之后的两侧一致性：自动重扫、空曲目不再画频谱、红字会自己走（T66）。

用户在真机上拔掉 U 盘后报了四条：

1. **图片**清空了、**音乐**还留着那两首 —— 程序从来不会自己发现"目录连不上了"
   （图片侧是靠 `isfile()` 一张张撞出来的，音乐侧只在重扫时才看目录）。
   → 每 2 秒体检一次勾选的目录，"连得上 / 连不上"的集合一变就自动重扫一次。
2. 列表已经 0 首、标题写着「未在播放」，屏幕正中却还立着上一首的频谱柱子 ——
   "没有歌播放的话，应该没有这个竖条吧？"
   → 没有曲目载入时动态波形只画背景 + 「等待播放」，柱子与采样环一起清零。
3. 拔盘时那条红字（"无法解码：读不到文件…"）插回盘、按 F5、歌都回来了还挂着不走。
   → 红字按「状态栏提示停留时间」自己收；重扫又扫到歌了立刻撤。
4. 设置窗口「添加目录…」一次只能选一个目录，而拖拽可以拖一批 —— 两条路的体验不一致。
   → 走 Windows 原生文件夹框（`IFileOpenDialog` + 多选，T102），拿不到原生框才退回
   自绘框；不管哪条路，选中的几个目录一起"先扫再加"，空目录不进清单。
"""
from __future__ import annotations

import os
import shutil
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui import settings_dialog as settings_module  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.settings_dialog import DirListEditor, SettingsDialog  # noqa: E402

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


def wait_until(app, cond, timeout: float = 20.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def open_window(app, tmp_path, *, status_seconds: float | None = None) -> MainWindow:
    media = tmp_path / "music"
    make_wav(str(media / "a.wav"))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(media), "enabled": True}])
    cfg.set("volume", 0.0)
    if status_seconds is not None:
        cfg.set("status_seconds", status_seconds)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    pump(app, 0.2)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    return win


# --------------------------------------------------------------- 自动重扫
def test_unplugging_then_replugging_rescans_by_itself(app, tmp_path):
    """拔盘 → 列表自己清空；插回 → 列表自己回填（问题 1，不用等用户按 F5）。

    用户的原话：图片那边拔了盘就清空了，音乐这边还留着两首按不动的，
    "既然 U 盘拔了，就没有可配置目录了，左边的音乐也应该清空"。
    清单本身照样一条不删（T60：插回来不该丢配置）。
    """
    media = tmp_path / "music"
    win = open_window(app, tmp_path)
    # 体检那两条节奏压短一点，省得这条用例真的等上几秒
    win.HEALTH_RESCAN_GAP = 0.0
    away = tmp_path / "拔掉的盘"
    try:
        assert len(win.playlist.tracks) == 1
        os.rename(str(media), str(away))            # 等效于拔掉 U 盘
        assert wait_until(app, lambda: not win.playlist.tracks), "目录没了，列表得自己清空"
        assert win.cfg.paths("music") == [str(media)], "清单仍然只报告、不替用户删（T60）"

        os.rename(str(away), str(media))            # 插回来
        assert wait_until(app, lambda: len(win.playlist.tracks) == 1), "盘插回来，列表得自己回填"
        assert win.title_label.text() == "未在播放", "没在放的时候不许凭空写着旧歌名"
    finally:
        win.close()
        pump(app, 0.1)


def test_health_rescan_is_throttled(app, tmp_path):
    """两次"目录变了"触发的重扫至少隔 `HEALTH_RESCAN_GAP`（抖动的网络盘不许拖成死循环）。"""
    win = open_window(app, tmp_path)
    win.HEALTH_RESCAN_GAP = 5.0
    try:
        win._health_pending = True
        win._last_health_rescan = time.monotonic()
        win._maybe_health_rescan()
        assert win._scan_thread is None, "刚扫过就不要再扫一次"
        assert win._health_pending, "待办的事情要留着，等间隔到了再扫"

        win._last_health_rescan = 0.0
        win._maybe_health_rescan()
        assert win._scan_thread is not None or win._auto_rescan, "间隔到了就该扫"
        assert wait_until(app, lambda: win._scan_thread is None)
    finally:
        win.close()
        pump(app, 0.1)


def test_health_check_only_cares_about_enabled_dirs(app, tmp_path):
    """取消勾选的目录不参与体检（本来就不扫，磁盘上在不在没有意义）。"""
    media = tmp_path / "music"
    win = open_window(app, tmp_path)
    try:
        win._check_dir_health()
        win._health_sig = win._health_signature(win._missing_dirs())
        assert not win._health_pending
        win.cfg.set("music_dirs", [{"path": str(media), "enabled": False}])
        shutil.rmtree(str(media))
        win._check_dir_health()
        assert not win._health_pending, "没勾的目录连不上，不该触发重扫"
        assert win._missing_dirs() == {"music": [], "image": []}
    finally:
        win.close()
        pump(app, 0.1)


# --------------------------------------------------------------- 空曲目不留柱子
def test_no_track_means_no_spectrum_bars(app, tmp_path):
    """没有曲目在放时动态波形是空状态：柱子、峰值、引擎里的采样环一起清零（问题 2）。"""
    win = open_window(app, tmp_path)
    try:
        win.viz.set_mode("spectrum")
        win.viz._bars[:] = 0.8
        win.viz._peaks[:] = 0.9
        win.engine._viz_buf[:] = 0.5
        win.playlist.set_current(0)
        win.engine.path = win.playlist.tracks[0].path
        assert not win.viz.is_idle()

        win._clear_now_playing("没有歌了")
        assert win.viz.is_idle(), "没有曲目载入就该是空状态"
        assert not win.viz._bars.any(), "柱子必须清零"
        assert not win.viz._peaks.any(), "拖尾峰值也要清零"
        assert not np.any(win.engine._viz_buf), "引擎里那一小段采样环也要清掉"

        win.viz.resize(360, 200)
        pixmap = win.viz.grab()        # 画一帧：不许崩，也不许把上一帧画回去
        assert not pixmap.isNull()
        assert not win.viz._bars.any(), "空状态下画图不该把柱子又算回来"
    finally:
        win.close()
        pump(app, 0.1)


# --------------------------------------------------------------- 红字会自己走
def test_playback_error_notice_expires_and_clears_once_tracks_are_back(app, tmp_path):
    """播放出错的红字按「状态栏提示停留时间」自动收；歌回来之后立刻撤（问题 3）。

    配置下限已经是 5 秒（T68），没必要真等 5 秒：这里把停留时间换成 0.4 秒，
    验的是"红字挂着计时器、到点会自己收"这条链路。
    """
    win = open_window(app, tmp_path)
    win._status_seconds = lambda: 0.4
    message = "无法解码：读不到文件：[WinError 3] 系统找不到指定的路径。：'E:\\gone\\a.mp3'"
    try:
        win.engine.error = message
        win._on_poll()
        assert not win.notice.isHidden(), "出错时要亮出来"
        assert win.notice.text == message
        assert wait_until(app, lambda: win.notice.isHidden(), timeout=5.0), \
            "红字到点该自己收（不是永远挂着）"

        # 同一条错在红条消失之后再犯：要重新亮一次，不能因为"显示过"就再也不响
        win.engine.error = message
        win._on_poll()
        assert not win.notice.isHidden(), "同一条错再犯也得重新亮出来"

        # 盘插回来 + 重扫又扫到歌：上一条红字到此为止
        win._library_ready(
            {"tracks": list(win.playlist.tracks), "image_files": [],
             "missing": {"music": [], "image": []}}
        )
        assert win.notice.isHidden(), "歌都回来了，那条\"读不到文件\"就不该再挂着"
    finally:
        win.close()
        pump(app, 0.1)


# --------------------------------------------------------------- 一次选多个目录
def _editor(tmp_path, dirs: list[str]) -> DirListEditor:
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set_paths("music", dirs)
    return DirListEditor(cfg, "music")


def test_add_folder_uses_the_windows_native_picker_first(tmp_path, app, monkeypatch):
    """「添加目录…」先走 **Windows 原生** 文件夹框（和「收藏目录」一个长相，T102）。

    用户的原话：设置里"添加音乐和图片时用的目录结构怪怪的，好像是自己编写的"，
    而「收藏目录」那两个框是系统框 —— 同一个软件两种选目录方式不合理。
    所以 `_pick_dirs()` 必须先问原生的那条路（`IFileOpenDialog` + 多选），
    能拿到结果就不要再弹 Qt 自绘框。
    """
    from symmix.ui import folder_picker

    a_dir = tmp_path / "U盘曲1"
    a_dir.mkdir()
    calls = {"native": 0}

    def fake_native(parent, title, start):
        calls["native"] += 1
        return [str(a_dir)]

    monkeypatch.setattr(folder_picker, "headless", lambda: False)
    monkeypatch.setattr(folder_picker, "_native_multi", fake_native)

    def boom(*_a, **_k):                 # 走到自绘框就是错
        raise AssertionError("原生的框能用时不该再弹 Qt 自绘框")

    monkeypatch.setattr(folder_picker, "_qt_multi", boom)

    editor = _editor(tmp_path, [])
    try:
        assert editor._pick_dirs("选择目录") == [str(a_dir)]
        assert calls["native"] == 1
    finally:
        editor.deleteLater()
        pump(app, 0.05)


def test_pick_dirs_falls_back_to_a_multi_select_qt_dialog(tmp_path, app, monkeypatch):
    """原生那条路走不通（非 Windows / COM 失败）才退回自绘框，并且**仍然要多选**（T66）。

    兜底这一步不能少：拿不到原生框就让用户"一个一个加"或者干脆加不了，
    比长相不一致更糟。
    """
    from PySide6.QtWidgets import QDialog, QFileDialog, QTreeView

    from symmix.ui import folder_picker

    a_dir, a_file = tmp_path / "U盘曲1", tmp_path / "列表.txt"
    a_dir.mkdir()
    a_file.write_text("x", encoding="utf-8")

    class FakeDialog(QTreeView):        # 同时充当"对话框"和它内部那个列表
        Directory = QFileDialog.Directory
        DontUseNativeDialog = QFileDialog.DontUseNativeDialog
        ShowDirsOnly = QFileDialog.ShowDirsOnly
        ReadOnly = QFileDialog.ReadOnly
        last = None                     # `_pick_dirs` 自己 new 出来的那一个

        def __init__(self, parent=None, title=""):
            super().__init__(parent)
            FakeDialog.last = self
            self.options: list = []
            self.file_mode = None
            self.start_dir = ""

        def setFileMode(self, mode):        # noqa: N802 - 跟着 Qt 的命名
            self.file_mode = mode

        def setOption(self, opt, on=True):  # noqa: N802
            self.options.append(opt)

        def setDirectory(self, path):       # noqa: N802
            self.start_dir = path

        def findChildren(self, cls):        # noqa: N802
            return [self]

        def exec(self):                     # noqa: N802
            return QDialog.Accepted

        def selectedFiles(self):            # noqa: N802
            return [str(a_dir), str(a_file)]   # 选进来的若是文件，要被过滤掉

    dialog = FakeDialog()
    monkeypatch.setattr(folder_picker, "headless", lambda: False)
    monkeypatch.setattr(folder_picker, "_native_multi", lambda *a, **k: None)
    monkeypatch.setattr(folder_picker, "QFileDialog", FakeDialog)
    editor = _editor(tmp_path, [str(a_dir)])
    try:
        picked = editor._pick_dirs("选择目录")
        dialog = FakeDialog.last
        assert picked == [str(a_dir)], "只留目录（文件不是目录清单该收的东西）"
        assert dialog.file_mode == QFileDialog.Directory
        assert QFileDialog.DontUseNativeDialog in dialog.options, "自绘框才能改内部的列表"
        assert dialog.selectionMode() == dialog.selectionMode().ExtendedSelection, \
            "目录列表必须是多选，否则一次只能加一个"
        assert dialog.start_dir == str(a_dir), "从清单里第一个还在的目录开始找"
        assert "item:selected" in dialog.styleSheet(), \
            "选中项要有明显的框 / 底纹（暗色下系统默认的选中色看不见，T67）"
    finally:
        dialog.deleteLater()
        editor.deleteLater()
        pump(app, 0.05)


def test_picker_is_not_a_file_manager(tmp_path, app, monkeypatch):
    """兜底的自绘「选择目录」框只用来挑目录：不许拖放搬运、不许新建空目录（T75）。

    症状（用户报的两条）：① 在这个框里能把「AA」这一行拖进「BB」里 ——
    磁盘上的文件夹真的被搬走了；② 右上角那颗「新建文件夹」能在真实磁盘上建空目录。
    这个界面的用途只是"选中业务目录"，任何写盘动作都是多余的，而且不可逆。

    注意这条只管**兜底**那条路：原生框（T102 起默认走它）是系统画的，
    本来就不接受拖放搬家，也不归我们管。
    """
    from PySide6.QtWidgets import (
        QAbstractItemView,
        QFileDialog,
        QListView,
        QToolButton,
        QTreeView,
    )

    from symmix.ui import folder_picker

    captured = {}

    class SpyDialog(QFileDialog):
        def __init__(self, parent=None, title="", *args, **kwargs):
            super().__init__(parent, title, *args, **kwargs)
            captured["dialog"] = self

        def exec(self):                     # noqa: N802 - 别真的进模态循环
            return 0

    monkeypatch.setattr(folder_picker, "headless", lambda: False)
    monkeypatch.setattr(folder_picker, "_native_multi", lambda *a, **k: None)
    monkeypatch.setattr(folder_picker, "QFileDialog", SpyDialog)
    editor = _editor(tmp_path, [str(tmp_path)])
    try:
        assert editor._pick_dirs("选择目录") == []
        dialog = captured["dialog"]
        assert dialog.testOption(QFileDialog.ReadOnly), "模型层面也要只读"
        views = [
            v for v in dialog.findChildren(QAbstractItemView)
            if isinstance(v, (QListView, QTreeView))
        ]
        assert views, "非原生对话框里应该能找到文件夹列表 / 树"
        for view in views:
            assert view.dragDropMode() == QAbstractItemView.NoDragDrop, \
                "拖一行到另一个目录上会真的移动磁盘上的文件夹（T75）"
            assert not view.dragEnabled()
            assert not view.acceptDrops()
            assert view.selectionMode() == QAbstractItemView.ExtendedSelection
        new_folder = dialog.findChild(QToolButton, "newFolderButton")
        assert new_folder is not None, "Qt 换了按钮名就该同步改这里"
        assert new_folder.isHidden() and not new_folder.isEnabled(), \
            "选目录的框不该顺手在磁盘上创建空目录"
    finally:
        editor.deleteLater()
        pump(app, 0.05)


def test_add_button_accepts_several_folders(tmp_path, app, monkeypatch):
    """「添加目录…」选中的几个目录一起走"先扫再加"：有歌的加、空的跳过（问题 4）。"""
    m1, m2 = tmp_path / "U盘曲1", tmp_path / "U盘曲2"
    make_wav(str(m1 / "a.wav"))
    make_wav(str(m2 / "b.wav"))
    empty = tmp_path / "U盘空目录"
    empty.mkdir()
    editor = _editor(tmp_path, [])
    monkeypatch.setattr(DirListEditor, "_pick_dirs",
                        lambda self, title: [str(m1), str(m2), str(empty)])
    monkeypatch.setattr(settings_module.QMessageBox, "information",
                        staticmethod(lambda *a, **k: None))
    try:
        editor._add()
        assert wait_until(app, lambda: editor._scan_thread is None
                          and len(editor.cfg.paths("music")) == 2)
        assert sorted(editor.cfg.paths("music")) == sorted([str(m1), str(m2)])
        assert str(empty) not in editor.cfg.paths("music"), "空目录照样不进清单（T64）"
    finally:
        editor.deleteLater()
        pump(app, 0.05)


def test_add_button_says_nothing_to_add_when_all_picked_folders_are_known(tmp_path, app, monkeypatch):
    """选的目录全在清单里：一条都不加，并明确说"没有可以添加的"。"""
    known = tmp_path / "music"
    make_wav(str(known / "a.wav"))
    editor = _editor(tmp_path, [str(known)])
    informed: list[str] = []
    monkeypatch.setattr(DirListEditor, "_pick_dirs", lambda self, title: [str(known)])
    monkeypatch.setattr(settings_module, "headless", lambda: False)
    monkeypatch.setattr(
        settings_module.QMessageBox,
        "information",
        staticmethod(lambda *a, **k: informed.append(str(a[2]) if len(a) > 2 else "")),
    )
    try:
        editor._add()
        assert informed and "没有可以添加" in informed[0]
        assert editor.cfg.paths("music") == [str(known)], "清单不许被扫一遍重写"
    finally:
        editor.deleteLater()
        pump(app, 0.05)




# --------------------------------------------------------------- 插回盘接着放（T67）
def _pretend_playing(win, index: int = 0, seconds: float = 42.0) -> str:
    """把"正在放第 index 首、放到第 seconds 秒"摆进引擎（offscreen 下不开声卡）。"""
    path = win.playlist.tracks[index].path
    win.playlist.set_current(index)
    win.engine.path = path
    win.engine._src_sr = SR                 # position 靠采样率换算
    win.engine._pos = int(SR * seconds)
    win.engine._playing = True
    win.engine._paused = False
    return path


def test_replugging_resumes_the_track_that_was_playing(app, tmp_path):
    """盘插回来之后，刚才那首要接着放 —— 图片自己回来了、音乐却停着是异常（T67）。

    用户的原话："再次把 U 盘插上时，图片瞬间自动播放了，这很友好；但是音乐却停在那儿了。"
    拔出时 `_stash_playback()` 记下"哪首 / 第几秒 / 当时在不在放"，插回的重扫扫到这首之后
    再用 `play_index(position=…)` 接回去。
    """
    win = open_window(app, tmp_path)
    try:
        tracks = list(win.playlist.tracks)
        path = _pretend_playing(win, 0, 42.0)
        assert win.engine.position == pytest.approx(42.0)

        win._stash_playback()               # 拔出那一刻：记下来
        win._clear_now_playing("刚才那首已经不在了")
        win.playlist.set_tracks([])         # 拔盘重扫之后列表是空的（体检自动重扫的结果）
        assert win.playlist.current is None and not win.engine.path

        # 插回来：体检自动重扫扫到同一首
        win._library_ready({"tracks": tracks, "image_files": [],
                            "missing": {"music": [], "image": []}})

        assert win.playlist.current is not None, "插回盘之后要自己接上刚才那首"
        assert win.playlist.tracks[win.playlist.current_index].path == path
        assert win.engine.path == path, "引擎里要重新载入这首（不是只改标题）"
        assert win._resume_playback is None, "接回来之后这条记录就该用掉"
        assert "已接着上次的位置继续播放" in win.status_label.text()
    finally:
        win.close()
        pump(app, 0.1)


def test_replug_does_not_steal_the_track_the_user_picked(app, tmp_path):
    """插回盘时用户已经自己点了一首：不许把上次那首顶回来（T67）。"""
    win = open_window(app, tmp_path)
    try:
        tracks = list(win.playlist.tracks)
        _pretend_playing(win, 0, 42.0)
        win._stash_playback()

        win.play_index(0, autoplay=False, manual=True)   # 用户自己点歌 = 那条记录作废
        assert win._resume_playback is None
        win._library_ready({"tracks": tracks, "image_files": [],
                            "missing": {"music": [], "image": []}})
        assert "已接着上次的位置" not in win.status_label.text()
    finally:
        win.close()
        pump(app, 0.1)



# --------------------------------------------------------------- 整个磁盘不收（T67）
def test_settings_refuses_a_whole_drive(tmp_path, app, monkeypatch):
    """"添加目录…"选到整个磁盘时：不扫、不加，只说清"选里面的文件夹"（T67）。

    用户提的风险："如果挂的是 C 盘和 D 盘，检索量可能会比较大" —— 扫一整块盘
    既慢又没意义（音乐总是放在某个文件夹里），所以连扫描线程都不启动。
    """
    root = os.path.splitdrive(str(tmp_path))[0] + os.sep
    assert os.path.isdir(root)
    editor = _editor(tmp_path, [])
    informed: list[str] = []
    monkeypatch.setattr(DirListEditor, "_pick_dirs", lambda self, title: [root])
    monkeypatch.setattr(settings_module, "headless", lambda: False)
    monkeypatch.setattr(
        settings_module.QMessageBox,
        "information",
        staticmethod(lambda *a, **k: informed.append(str(a[2]) if len(a) > 2 else "")),
    )
    try:
        editor._add()
        assert editor._scan_thread is None, "整个磁盘不许进扫描线程"
        assert editor.cfg.paths("music") == [], "清单一个字都不许动"
        assert informed and "整个磁盘" in informed[0]
        assert "文件夹" in informed[0], "要说清下一步该选什么"
    finally:
        editor.deleteLater()
        pump(app, 0.05)


def test_dropping_a_whole_drive_is_refused(app, tmp_path):
    """拖一整个磁盘进来：只回一句"不支持"，不写清单、不重扫（T67）。"""
    win = open_window(app, tmp_path)
    root = os.path.splitdrive(str(tmp_path))[0] + os.sep
    try:
        before = win.cfg.paths("music")
        note = win.add_dirs_from_drop([root], "music")
        assert "整个磁盘" in note
        assert win.cfg.paths("music") == before, "清单不许被改"
        assert win._drop_scan_thread is None, "不许为整个磁盘起扫描线程"
    finally:
        win.close()
        pump(app, 0.1)



# --------------------------------------------------------------- 强调色 / 选中感 / 措辞
def test_header_toggles_do_not_take_the_accent_colour(app, tmp_path):
    """右上的「亮 / 中 / EN」勾上时只用中性底纹（T67）。

    原来 QSS 里是一条全局的 `QToolButton:checked { color: accent }`：
    用户把界面强调色换成藕紫之后，这三个字跟着变紫，看着像"按钮坏了"。
    强调色只留给真正代表"当前值"的播放键 / 主按钮 / 勾选框 / 选中行。
    """
    qss = theme.stylesheet("plum", theme.MODE_DARK)
    assert "QToolButton:checked {" not in qss, "全局那条把勾选按钮染成强调色的规则必须去掉"
    assert "QToolButton#headerToggle:checked" in qss
    block = qss.split("QToolButton#headerToggle:checked")[1].split("}")[0]
    assert theme.wave_preset("plum", theme.MODE_DARK) not in block, "勾选态不许用强调色"

    win = open_window(app, tmp_path)
    try:
        for btn in (win.btn_theme, win.btn_lang):
            assert btn.objectName() == "headerToggle", "这三颗开关要共用同一个 objectName"
    finally:
        win.close()
        pump(app, 0.1)


def test_picker_marks_the_selection_in_both_themes():
    """兜底的自绘"选目录"框里，选中的文件夹要有明显底纹 + 描边（暗色下系统默认看不见，T67）。

    用户的原话："白色背景下是可以显示灰色标亮的，但在黑色背景下，灰色标亮是看不见的"，
    建议"用白色框框起来"。这里描边取 `theme.TEXT`（暗色 = 白、亮色 = 近黑），
    所以两种主题都看得见，也没有写死白 / 黑色号。
    """
    from symmix.ui import folder_picker

    dark = folder_picker._picker_qss()
    assert "item:selected" in dark
    assert f"border: 1px solid {theme.PALETTES[theme.MODE_DARK]['text']}" in dark
    assert f"color: {theme.PALETTES[theme.MODE_DARK]['text']}" in dark
    # 换到亮色后描边要跟着变深，不许还是那块白
    theme.set_mode(theme.MODE_LIGHT)
    try:
        light = folder_picker._picker_qss()
        assert f"border: 1px solid {theme.PALETTES[theme.MODE_LIGHT]['text']}" in light
        assert light != dark
    finally:
        theme.set_mode(theme.MODE_DARK)


def test_limit_hint_separates_warning_from_refusal(tmp_path, app):
    """「超过一半」有歧义（上限再多一半？还是上限的一半？）：两条界限必须分开写（T67）。

    程序实际做的是：① 达到上限一半以上 → 只在标题旁提示占用、照常播放；
    ② 超过上限 → 不播放、自动跳下一首。说明文字就按这两句写。
    """
    cfg = Config(str(tmp_path / "config.json"))
    cfg.save()
    dialog = SettingsDialog(cfg)
    try:
        text = dialog.long_hint.text()
        assert "达到上限的一半以上" in text
        assert "只提示" in text and "超过上限则不播放" in text
        assert "超过一半" not in text, "有歧义的旧说法不许留着"
    finally:
        dialog.deleteLater()
        pump(app, 0.05)

