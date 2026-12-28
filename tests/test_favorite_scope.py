"""把目录移出清单时，里面的收藏怎么办（T109）。

在防什么（用户报的现象是「我的收藏里凭空少了一大批」）：

* `favorites.json` 是路径白名单、**绝不自动清理**（不变量 38），可屏幕上的收藏是
  "白名单 ∩ 目录清单"。用户在设置里把一个盘 / 一个大目录移出清单（或者只是取消勾选），
  收藏视图里就凭空少了一大批 —— 他既不知道原因，也没有任何地方可以决定。
* 所以保存设置时**先问一句**：「移出目录，收藏留着」（默认）还是「移出并取消这 N 条收藏」。
  三条底线：
  ① **默认是无害的那个**（回车 / Esc / 无头环境都走"留着"）；
  ② 只有用户亲手点「取消这些收藏」才动 `favorites.json`，而且必须等这次保存**真的成立**
     （所有校验都过、`accept()` 之前）才执行 —— 点「取消这次保存」一个字节都不动；
  ③ 回执要说清"去掉了多少 / 有多少只是暂时不显示 / 写不进去"（写不进去要红条钉住）。
"""
from __future__ import annotations

import os
import sys
import time
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from symmix import favorites as fav  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui import settings_dialog as settings_module  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.settings_dialog import DirListEditor, SettingsDialog  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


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


class FakeMessageBox:
    """替掉 `QMessageBox`：记录弹了什么、按测试指定的那颗按钮返回。

    为什么要自建一个：`_ask_scope_choice()` 用的是**实例**方法（`addButton()` /
    `setDefaultButton()` / `clickedButton()`），三个按钮区分得很细，只 monkeypatch
    `QMessageBox.question` 那种静态写法根本走不到这条分支。
    """

    Question = "question"
    AcceptRole = "accept"
    DestructiveRole = "destructive"
    RejectRole = "reject"

    last = None
    created = 0
    pick_role = AcceptRole       # 测试改这一项 = 用户点了哪颗按钮

    def __init__(self, parent=None) -> None:
        FakeMessageBox.created += 1
        FakeMessageBox.last = self
        self.buttons: list[dict] = []
        self.text = ""
        self.title = ""
        self.default: dict | None = None

    def setIcon(self, *_a, **_k) -> None:           # noqa: N802
        pass

    def setWindowTitle(self, title: str) -> None:   # noqa: N802
        self.title = title

    def setText(self, text: str) -> None:           # noqa: N802
        self.text = text

    def addButton(self, text, role):                # noqa: N802
        button = {"text": text, "role": role}
        self.buttons.append(button)
        return button

    def setDefaultButton(self, button) -> None:     # noqa: N802
        self.default = button

    def exec(self) -> int:                          # noqa: N802
        return 0

    def clickedButton(self):                        # noqa: N802
        for button in self.buttons:
            if button["role"] == FakeMessageBox.pick_role:
                return button
        return None


@pytest.fixture()
def setup(app, tmp_path):
    """两个音乐目录（各有 1 首收藏）+ 一个图片目录（1 张收藏）。"""
    music = tmp_path / "music"
    extra = tmp_path / "extra"
    images = tmp_path / "img"
    for folder in (music, extra, images):
        folder.mkdir()

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [
        {"path": str(music), "enabled": True},
        {"path": str(extra), "enabled": True},
    ])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.save()

    store = fav.Favorites(str(tmp_path / "favorites.json"))
    store.toggle_track(str(music / "a.wav"))
    store.toggle_track(str(extra / "b.wav"))
    store.toggle_image(str(images / "p1.png"))
    assert store.save()

    yield {"cfg": cfg_path, "fav": str(tmp_path / "favorites.json"), "root": tmp_path}


def open_dialog(ctx, **kwargs) -> SettingsDialog:
    store = fav.Favorites(ctx["fav"])
    return SettingsDialog(Config(ctx["cfg"]), favorites=store, **kwargs)


def uncheck(editor: DirListEditor, path: str) -> None:
    for row in range(editor._list.count()):
        item = editor._list.item(row)
        if item.data(Qt.UserRole) == path:
            item.setCheckState(Qt.Unchecked)
            return
    raise AssertionError(f"清单里没有这个目录：{path}")


# ------------------------------------------------------------------ 纯函数
def test_paths_under_uses_the_folder_boundary():
    """判据必须和 `_in_scope()` 同源（`dirs.covers`），不是字符串前缀。

    `D:\\Music` 与 `D:\\Music2` 前缀一样：用 `startswith` 会把隔壁目录的收藏也数进去，
    于是"移出 D:\\Music"会连带取消 D:\\Music2 里的收藏 —— 那是真的删用户数据。
    """
    items = [r"D:\Music\a.wav", r"D:\Music2\b.wav", r"D:\Music\sub\c.wav"]
    assert fav.paths_under(items, [r"D:\Music"]) == [items[0], items[2]]
    assert fav.paths_under(items, [r"D:\Music2"]) == [items[1]]
    assert fav.paths_under(items, []) == [], "没有目录就不该说任何一条落在里面"
    # 两个互相嵌套的 root 同时给：同一条收藏只能出现一次
    assert fav.paths_under(items, [r"D:\Music", r"D:\Music\sub"]) == [items[0], items[2]]


def test_remove_tracks_and_images_report_how_many_they_dropped(tmp_path):
    """批量取消返回"真的去掉了多少条"，没收藏的不算（回执里的数字就靠它）。"""
    store = fav.Favorites(str(tmp_path / "favorites.json"))
    store.toggle_track(r"D:\a.wav")
    store.toggle_track(r"D:\b.wav")
    store.toggle_image(r"D:\p.png")
    assert store.remove_tracks([r"D:\a.wav", r"D:\没有这首.wav"]) == 1
    assert store.remove_tracks([]) == 0
    assert store.remove_images([r"D:\p.png", r"D:\A.PNG"]) == 1, "大小写不同也是同一张"
    assert store.track_paths() == [r"D:\b.wav"]
    assert store.image_paths() == []


# ------------------------------------------------------------------ 设置窗口
def test_folder_list_editor_says_how_many_are_favorited(app, setup):
    """「移除所选」的确认框要提前说清"里头的收藏会暂时不显示"（用户有权在上钩前就知道）。"""
    editor = DirListEditor(Config(setup["cfg"]), "music", favorites=fav.Favorites(setup["fav"]))
    try:
        note = editor.favorited_note([str(setup["root"] / "music")])
        assert "1 首已经收藏" in note
        assert "收藏记录保留" in note, "要说明收藏本身不会被这里删掉"
        assert editor.favorited_note([str(setup["root"] / "img")]) == "", "图片目录不算音乐收藏"
    finally:
        editor.deleteLater()
        app.processEvents()


def test_saving_without_asking_when_nothing_is_favorited(app, setup, monkeypatch):
    """被移出的目录里没有收藏 -> 一个字都不问（不是每次改目录都弹框）。"""
    FakeMessageBox.created = 0
    FakeMessageBox.last = None
    FakeMessageBox.pick_role = FakeMessageBox.AcceptRole
    monkeypatch.setattr(settings_module, "QMessageBox", FakeMessageBox)
    monkeypatch.setattr(settings_module, "headless", lambda: False)
    dialog = open_dialog(setup)
    try:
        dialog.favorites.remove_tracks(dialog.favorites.track_paths())
        dialog.favorites.remove_images(dialog.favorites.image_paths())
        uncheck(dialog.music_editor, str(setup["root"] / "music"))
        dialog._save()

        assert FakeMessageBox.created == 0, "没有收藏也要弹框 = 纯粹的打扰"
        assert dialog.result() == QDialog.Accepted
        assert dialog.dropped_dirs == 1
    finally:
        dialog.deleteLater()


def test_headless_save_keeps_favorites_and_reports_hidden_ones(app, setup, monkeypatch):
    """无头环境（自动化测试 / 后台）一律按默认走：**收藏一条都不删**，只记下"暂时不显示"。"""
    monkeypatch.setattr(settings_module, "headless", lambda: True)
    dialog = open_dialog(setup)
    try:
        uncheck(dialog.music_editor, str(setup["root"] / "music"))
        dialog._save()

        assert dialog.result() == QDialog.Accepted
        assert dialog.dropped_dirs == 1
        assert dialog.unfavorited == (0, 0), "无头环境绝不许删收藏"
        assert dialog.kept_out_of_scope == (1, 0), "要记下有几条因此暂时看不见"
        stored = fav.Favorites(setup["fav"])
        assert str(setup["root"] / "music" / "a.wav") in stored.track_paths()
        assert dialog.cfg.entries("music")[0].get("enabled") is False, "目录本身照样被取消勾选"
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_choosing_drop_removes_only_that_folder(app, setup, monkeypatch):
    """用户亲手点「移出并取消这些收藏」：只去掉那个目录里的，别的目录一条不动。"""
    FakeMessageBox.created = 0
    FakeMessageBox.pick_role = FakeMessageBox.DestructiveRole
    monkeypatch.setattr(settings_module, "QMessageBox", FakeMessageBox)
    monkeypatch.setattr(settings_module, "headless", lambda: False)
    dialog = open_dialog(setup)
    try:
        uncheck(dialog.music_editor, str(setup["root"] / "music"))
        dialog._save()

        assert FakeMessageBox.created == 1
        assert dialog.result() == QDialog.Accepted
        assert dialog.unfavorited == (1, 0)
        stored = fav.Favorites(setup["fav"])      # 真的落盘了，不只是内存
        assert stored.track_paths() == [str(setup["root"] / "extra" / "b.wav")]
        assert stored.image_paths() == [str(setup["root"] / "img" / "p1.png")], "别的地儿不许动"
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_cancel_at_the_prompt_saves_nothing(app, setup, monkeypatch):
    """点「取消这次保存」= 这次保存没发生：目录还在、收藏还在、对话框不关。"""
    FakeMessageBox.pick_role = FakeMessageBox.RejectRole
    monkeypatch.setattr(settings_module, "QMessageBox", FakeMessageBox)
    monkeypatch.setattr(settings_module, "headless", lambda: False)
    before = fav.Favorites(setup["fav"]).track_paths()
    dialog = open_dialog(setup)
    try:
        uncheck(dialog.music_editor, str(setup["root"] / "music"))
        dialog._save()

        assert dialog.result() != QDialog.Accepted, "选了取消，窗口不许关掉"
        assert dialog.cfg.paths("music"), "取消勾选也没写进配置"
        assert fav.Favorites(setup["fav"]).track_paths() == before
    finally:
        dialog.deleteLater()
        app.processEvents()



def test_default_button_is_the_harmless_one(app, setup, monkeypatch):
    """回车 / 误按默认按钮必须落在「收藏留着」上，而且正文里要写清两边的后果。"""
    FakeMessageBox.pick_role = FakeMessageBox.AcceptRole
    monkeypatch.setattr(settings_module, "QMessageBox", FakeMessageBox)
    monkeypatch.setattr(settings_module, "headless", lambda: False)
    dialog = open_dialog(setup)
    try:
        uncheck(dialog.music_editor, str(setup["root"] / "music"))
        uncheck(dialog.image_editor, str(setup["root"] / "img"))
        dialog._save()

        box = FakeMessageBox.last
        assert box.default is not None and box.default["text"] == "移出目录，收藏留着"
        texts = [b["text"] for b in box.buttons]
        assert "移出目录，收藏留着" in texts
        assert "移出并取消这 2 条收藏" in texts, texts
        assert "取消这次保存" in texts
        assert "1 首歌" in box.text and "1 张图" in box.text, "总数要写在正文里"
        assert dialog.unfavorited == (0, 0), "默认那颗按钮不该删收藏"
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_validation_failure_never_touches_favorites(app, setup, monkeypatch):
    """别的校验没过（这次保存不成立）-> 收藏一个字节都不许动。

    顺序上的死规矩：「移出并取消」要等**所有**校验都过、`accept()` 之前才执行。
    先删再校验的话，用户填错一个路径、点确定、发现对话框没关 —— 收藏已经没了。
    """
    monkeypatch.setattr(settings_module, "headless", lambda: True)
    dialog = open_dialog(setup)
    try:
        monkeypatch.setattr(SettingsDialog, "_ask_scope_choice", lambda self, roots: "drop")
        uncheck(dialog.music_editor, str(setup["root"] / "music"))
        # 打开「移动文件」但不给目录：`_save()` 会在这里 return（对话框不关）
        dialog.move_options.check.setChecked(True)
        dialog.move_options.path_edit.setText("")
        dialog._save()

        assert dialog.result() != QDialog.Accepted
        assert fav.Favorites(setup["fav"]).track_paths() != [], "校验没过就把收藏删了 = 数据没了"
        assert dialog.unfavorited == (0, 0)
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_write_failure_is_reported_on_the_dialog(app, setup, monkeypatch):
    """`favorites.json` 写不进去 -> 记在 `fav_error` 上（主窗口据此红条钉住，不变量 32）。"""
    monkeypatch.setattr(settings_module, "headless", lambda: True)
    dialog = open_dialog(setup)
    try:
        monkeypatch.setattr(SettingsDialog, "_ask_scope_choice", lambda self, roots: "drop")
        monkeypatch.setattr(dialog.favorites, "save", lambda: False)
        dialog.favorites.last_error = "磁盘已满"
        uncheck(dialog.music_editor, str(setup["root"] / "music"))
        dialog._save()

        assert dialog.unfavorited == (1, 0)
        assert dialog.fav_error == "磁盘已满"
    finally:
        dialog.deleteLater()
        app.processEvents()



# ------------------------------------------------------------------ 主窗口回执
@pytest.fixture()
def window(app, tmp_path):
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(960, 620)
    win.show()
    pump(app, 0.2)
    assert wait_until(app, lambda: win._scan_thread is None)
    yield win
    win.close()
    pump(app, 0.1)


def test_receipt_reports_what_left_the_favorites(window):
    """真的取消了 -> 「已从收藏里去掉 N 首歌、M 张图（硬盘上的文件都还在原处）」。"""
    dialog = types.SimpleNamespace(
        unfavorited=(2, 3), kept_out_of_scope=(0, 0), dropped_dirs=1, fav_error=""
    )
    window._favorite_scope_receipt(dialog, after_scan=False)
    text = window.status_label.text()
    assert "已从收藏里去掉" in text
    assert "2 首歌" in text and "3 张图" in text
    assert "原处" in text, "要说清文件没被删（只取消了收藏）"


def test_receipt_explains_favorites_are_only_hidden(window):
    """选了"收藏留着" -> 说清"只是暂时不显示、加回目录就回来"，别让用户以为收藏丢了。"""
    dialog = types.SimpleNamespace(
        unfavorited=(0, 0), kept_out_of_scope=(5, 0), dropped_dirs=2, fav_error=""
    )
    window._favorite_scope_receipt(dialog, after_scan=False)
    text = window.status_label.text()
    assert "2 个目录已移出清单" in text
    assert "5 首歌" in text
    assert "收藏记录保留" in text and "加回" in text


def test_receipt_survives_the_rescan_it_triggers(window):
    """目录清单变了就一定会重扫：回执先记进 `_status_after_scan`，别被扫描摘要顶掉（T103）。"""
    dialog = types.SimpleNamespace(
        unfavorited=(1, 0), kept_out_of_scope=(0, 0), dropped_dirs=1, fav_error=""
    )
    window._favorite_scope_receipt(dialog, after_scan=True)
    pending, pinned = window._status_after_scan
    assert "已从收藏里去掉" in pending
    assert pinned is False, "这不是文件事故，不用钉住"


def test_write_error_pins_notice_and_status(window):
    """写不进去是"文件安全"类回执：红条 + `seconds=0` 钉住，不许自己消失（不变量 6 / 32）。"""
    dialog = types.SimpleNamespace(
        unfavorited=(1, 0), kept_out_of_scope=(0, 0), dropped_dirs=1, fav_error="磁盘已满"
    )
    window._favorite_scope_receipt(dialog, after_scan=False)
    assert "磁盘已满" in window.notice.text_label.text() or "磁盘已满" in window.image_notice.text_label.text()
    assert "磁盘已满" in window.status_label.text()
    assert window._status_timer is not None and not window._status_timer.isActive(), "钉住就别排队收"


def test_dropping_favorites_refreshes_both_views_on_the_spot(window, monkeypatch, tmp_path):
    """保存后收藏真的少了 -> 两处界面**当场**跟着变（播放列表的 ♥ 和图片墙那颗心）。

    用户点的是设置里的「保存」，看到的却是「只听收藏 / 只看收藏」里还挂着已经取消的条目
    （或者反过来：取消勾选之后图还在墙上）—— 那就得等下一次重扫才对齐，等于说瞎话（T109）。
    `_apply_favorites_views()` 是唯一出口：它把收藏清单同时推给播放列表与图片墙，且**不重扫盘**。
    """
    from symmix import favorites as fav_lib
    from symmix.ui import main_window as main_window_module

    photo = str(tmp_path / "p1.png")
    window.favorites.toggle_image(photo)
    window._apply_favorites_views()
    assert fav_lib.path_key(photo) in window.slideshow._fav_keys

    # 用户在弹框里选了「移出并取消这些收藏」：设置窗口那边已经把记录删了
    window.favorites.toggle_image(photo)

    class FakeDialog:
        """只回放"保存成功 + 取消了 1 张图片收藏"这一段结果（不建真的控件树）。"""

        def __init__(self, *_a, **_k) -> None:
            self.unfavorited = (0, 1)
            self.kept_out_of_scope = (0, 0)
            self.dropped_dirs = 1
            self.fav_error = ""

        def exec(self) -> int:                 # noqa: N802
            return QDialog.Accepted

    monkeypatch.setattr(main_window_module, "SettingsDialog", FakeDialog)
    assert window.open_settings() is True

    assert fav_lib.path_key(photo) not in window.slideshow._fav_keys, (
        "图片墙那颗心 / 「只看收藏」要当场丢掉这条，别等下一次重扫"
    )
    assert "已从收藏里去掉" in window.status_label.text()

