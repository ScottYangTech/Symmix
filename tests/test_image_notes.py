"""图片文字备注（T140 / T140 修订）：`notes.json` 持久化 + 三行视口 + 自动滚动 + 「只看备注」。

在防什么：

* 备注是**用户数据**（不是设置）：单独存 `notes.json`、原子写、坏文件 / 写不下去都不许
  把程序带崩，写失败要在界面当场说一句（不变量 32 的同一条规矩）；
* **绝不自动清理**：删图进回收站还能还原，备注记录要等用户点「清除备注」或清空保存才删；
* **点「备注」自动暂停轮播**，保存 / 取消之后仍保持暂停（等「继续图片」）；
* **「只看备注」不重扫磁盘**：从内存里的全集重算，和「只看收藏」「显示全部」互斥单选；
* 500 字上限在编辑框里就截住；展示条是三行高（按正文 `lineSpacing` 算，不写死像素），
  保留用户换行；不超过三行静态显示，超过三行开头停 1.5 秒后每 4 秒滚一行（行间不停），
  到底停 1.5 秒后跳回开头；所有可见行统一加粗并用与歌词相同的配色；轮播暂停时备注照样滚；
* 备注条固定在图片外面（同 T39），全屏收起 chrome 时跟着一起收、不会每拍自己被显示回来。
"""
from __future__ import annotations

import json
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import QEvent, QPoint  # noqa: E402
from PySide6.QtGui import QColor, QFontMetrics, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.config import DEFAULTS, Config  # noqa: E402
from symmix.notes import NOTE_MAX_CHARS, Notes  # noqa: E402
from symmix.ui import main_window as main_window_module  # noqa: E402
from symmix.ui import text_style  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.note_bar import NoteEditDialog, SlideNoteBar  # noqa: E402
from symmix.ui.slideshow import SlideshowWidget  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_png(path: str, color: str = "#3366cc") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(120, 80)
    pm.fill(QColor(color))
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
    images = tmp_path / "相册"
    for name, color in (("p1.png", "#3366cc"), ("p2.png", "#cc3366"), ("p3.png", "#33cc66")):
        make_png(str(images / name), color)
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.set("image_interval", 60.0)
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    pump(app, 0.3)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    assert win.slideshow.image_count == 3
    yield win, images
    win.close()
    pump(app, 0.1)


# ------------------------------------------------------------ notes.json 持久化
def test_notes_round_trip_is_case_insensitive_and_limits_text(tmp_path):
    """备注大小写不敏感、统一换行、500 字截断，并能重新读回。"""
    notes_path = tmp_path / "notes.json"
    store = Notes(str(notes_path))
    image = str(tmp_path / "Photo.JPG")
    assert store.set(image, "  第一行\r\n第二行  ") is True
    assert store.get(str(tmp_path / "photo.jpg")) == "第一行\n第二行"
    assert store.get(image.upper()) == "第一行\n第二行"
    assert store.is_note(image)
    assert store.paths() == [image]
    assert store.set(image, "字" * 600) is True
    assert len(store.get(image)) == NOTE_MAX_CHARS == 500
    assert store.save() is True

    reloaded = Notes(str(notes_path))
    assert reloaded.get(image) == "字" * NOTE_MAX_CHARS
    assert reloaded.save() is True
    saved = json.loads(notes_path.read_text(encoding="utf-8"))
    assert saved["version"] == 1
    assert saved["images"][0]["path"] == image
    assert saved["images"][0]["text"] == "字" * NOTE_MAX_CHARS

    # 清空文本等于清除这条；空白文本不许留下空壳
    assert store.set(image, "   ") is False
    assert store.get(image) == ""
    assert store.paths() == []
    assert store.set(image, "a") is True
    assert store.rename(image, str(tmp_path / "new.jpg")) is True
    assert store.get(image) == ""
    assert store.get(str(tmp_path / "new.jpg")) == "a"


def test_notes_corrupt_file_and_save_failure_never_raise(tmp_path):
    """坏文件只丢备注、不崩；写不进去返回 False + last_error（界面据此提示）。"""
    bad = tmp_path / "notes.json"
    bad.write_text("{ 坏掉的 json", encoding="utf-8")
    store = Notes(str(bad))
    assert store.paths() == []
    assert store.last_error, "坏文件要把原因记下来"

    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    broken = Notes(str(blocker / "notes.json"))
    broken.set("D:/a.jpg", "hello")
    assert broken.save() is False
    assert broken.last_error
    assert broken.get("D:/a.jpg") == "hello", "内存里的修改保留，提示说清只在本次运行有效"


def test_config_has_notes_only_default(tmp_path):
    assert DEFAULTS["notes_only_image"] is False
    cfg = Config(str(tmp_path / "config.json"))
    assert cfg.get("notes_only_image") is False


def test_slideshow_notes_filter_is_exclusive_with_favorites(app, tmp_path):
    """只看备注 / 只看收藏互斥：打开一个就把另一个关掉，不存在交集。"""
    paths = [str(tmp_path / f"p{i}.png") for i in range(1, 4)]
    for i, path in enumerate(paths):
        make_png(path, ("#3366cc", "#cc3366", "#33cc66")[i])
    wall = SlideshowWidget()
    wall.resize(320, 220)
    wall.set_images(paths, randomize=False)
    wall.set_notes([paths[1], paths[2]])
    assert wall.set_notes_only(True) is True
    assert wall.notes_only is True
    assert wall.image_count == 2
    assert wall.current_path in (paths[1], paths[2])

    wall.set_favorites([paths[0], paths[1]])
    wall.set_favorites_only(True)
    assert wall.favorites_only is True, "打开收藏筛选后它生效"
    assert wall.notes_only is False, "备注筛选必须被关掉（三种筛选互斥）"
    assert wall.image_count == 2, "只看收藏 = 2 张收藏，不是和备注取交集"
    assert wall.current_path in (paths[0], paths[1])

    wall.set_notes([paths[2]])
    wall.set_notes_only(True)
    assert wall.notes_only is True
    assert wall.favorites_only is False
    assert wall.image_count == 1
    assert wall.current_path == paths[2]

    wall.set_notes([])
    assert wall.image_count == 0
    assert wall.current_path == ""
    assert wall.total_images == 3, "筛空不许动全集"

    wall.set_notes_only(False)
    assert wall.image_count == 3
    wall.deleteLater()


# ------------------------------------------------------------ 界面：展示 / 保存 / 清除
def test_save_note_shows_fixed_bar_outside_the_photo(app, window, tmp_path):
    """保存后备注出现在图片**外面**的固定高度条里，并真的落盘到 notes.json。"""
    win, _images = window
    path = win.slideshow.current_path
    assert win.slide_note.isHidden(), "没有备注时不该白占那一行"
    assert win.save_image_note(path, "海边拍的\n第二行") is True
    pump(app, 0.2)

    assert win.notes.get(path) == "海边拍的\n第二行"
    assert not win.slide_note.isHidden()
    bar = win.slide_note
    assert bar.height() == bar.expected_height(), "备注条必须是三行视口的高度（按行高算，不写死像素）"
    assert bar.height() == bar.PAD_TOP + bar.LINES * bar.line_height() + bar.PAD_BOTTOM
    assert bar.LINES == 3
    assert bar.note_text() == "海边拍的\n第二行"
    assert bar.wrapped_lines() == ["海边拍的", "第二行"], "用户自己敲的换行要保留"
    assert bar.needs_scroll() is False
    assert bar.timer_active() is False, "不超过三行的短备注不许开定时器空转"
    assert win.btn_img_note.isVisible(), "有图时「备注」按钮要在"
    assert win.btn_img_only_notes.isVisible(), "有图时「只看备注」按钮要在"
    assert win.btn_img_only_notes.text() == "只看备注"
    # 备注是针对当前图片的操作：在底部按钮排里、紧挨「继续图片」前面，
    # 不在路径行的筛选按钮里（T140 修订）。
    assert win.btn_img_note in win._action_buttons
    area = win._action_buttons
    assert area.index(win.btn_img_note) == area.index(win.btn_slide) - 1
    assert win._footer_bar.isAncestorOf(win.btn_img_note)
    assert win.btn_img_note not in (win.btn_img_only_notes, win.btn_img_only_fav, win.btn_img_show_all)

    photo = win.slideshow.mapTo(win, QPoint(0, 0))
    note = win.slide_note.mapTo(win, QPoint(0, 0))
    caption = win._caption_row.mapTo(win, QPoint(0, 0))
    assert note.y() >= photo.y() + win.slideshow.height(), "备注条盖到照片上了"
    assert caption.y() >= note.y() + win.slide_note.height(), "备注条和说明行重叠了"

    saved_path = win.notes.path
    assert os.path.isfile(saved_path), "备注要落在配置同目录 data/notes.json"
    assert os.path.dirname(saved_path) == str(tmp_path / "data")
    saved = json.loads(open(saved_path, encoding="utf-8").read())
    assert saved["images"][0]["text"] == "海边拍的\n第二行"


def test_clear_note_removes_the_record_and_hides_the_bar(app, window):
    """清空保存 / 清除备注：记录删掉、展示条收起，图片文件不动。"""
    win, _images = window
    path = win.slideshow.current_path
    before = (os.path.getsize(path), os.path.getmtime(path))
    win.save_image_note(path, "要清掉的备注")
    assert not win.slide_note.isHidden()
    assert win.clear_image_note(path) is True
    pump(app, 0.2)
    assert win.slide_note.isHidden()
    assert win.notes.get(path) == ""
    assert (os.path.getsize(path), os.path.getmtime(path)) == before
    saved = json.loads(open(win.notes.path, encoding="utf-8").read())
    assert saved["images"] == []

    win.save_image_note(path, "再来一条")
    win.save_image_note(path, "   ")      # 清空文本保存 = 清除
    assert win.notes.get(path) == ""
    assert win.slide_note.isHidden()


def test_clicking_note_auto_pauses_and_stays_paused_after_dialog(app, window, monkeypatch):
    """点「备注」自动暂停；保存 / 取消之后保持暂停，等用户点「继续图片」才恢复。"""
    win, _images = window
    path = win.slideshow.current_path
    seen = {}

    class FakeDialog:
        action = "save"

        def __init__(self, dpath, text, parent=None):
            seen["path"] = dpath
            seen["text"] = text
            seen["paused"] = win.slideshow.is_paused

        def exec(self):
            return QDialog.Accepted

        def note_text(self):
            return "对话框里写的备注"

        def deleteLater(self):
            pass

    monkeypatch.setattr(main_window_module, "headless", lambda: False)
    monkeypatch.setattr(main_window_module, "NoteEditDialog", FakeDialog)
    win.slideshow.set_paused(False)
    win.edit_image_note()
    pump(app, 0.1)

    assert seen["path"] == path
    assert seen["paused"] is True, "对话框打开之前轮播就该先暂停"
    assert win.notes.get(path) == "对话框里写的备注"
    assert win.slideshow.is_paused is True, "保存完仍保持暂停"
    assert win.btn_slide.text() == "继续图片"
    assert not win.slide_note.isHidden()

    # 取消也一样：保持暂停、不改备注
    win.save_image_note(path, "原来的")

    class CancelDialog(FakeDialog):
        action = "cancel"

        def exec(self):
            return QDialog.Rejected

    monkeypatch.setattr(main_window_module, "NoteEditDialog", CancelDialog)
    win.slideshow.set_paused(False)
    win.edit_image_note()
    assert win.slideshow.is_paused is True
    assert win.notes.get(path) == "原来的"


def test_note_edit_dialog_counter_and_buttons(app):
    """编辑框：0 / 500 计数器、超过 500 当场截断、保存 / 清除各自给出动作。"""
    dialog = NoteEditDialog("D:/photos/a.jpg", "abc")
    dialog.show()
    app.processEvents()
    assert dialog.counter.text() == "3 / 500"
    dialog.edit.setPlainText("字" * 550)
    app.processEvents()
    assert len(dialog.note_text()) == NOTE_MAX_CHARS == 500
    assert dialog.counter.text() == "500 / 500"

    dialog.btn_clear.click()
    assert dialog.action == "clear"
    assert dialog.result() == QDialog.Accepted

    other = NoteEditDialog("D:/photos/b.jpg", "写点东西")
    other.show()
    app.processEvents()
    other.btn_save.click()
    assert other.action == "save"
    assert other.note_text() == "写点东西"
    other.deleteLater()
    dialog.deleteLater()


def test_note_save_failure_is_shown_in_the_image_notice(app, window, tmp_path):
    """写不进 notes.json 时必须当场说明（右半红条 + 状态栏钉住），不许悄悄丢。"""
    win, _images = window
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    win.notes.path = str(blocker / "notes.json")
    path = win.slideshow.current_path
    assert win.save_image_note(path, "写不进去的备注") is False
    pump(app, 0.1)
    assert win.image_notice.isVisible()
    assert "备注没有保存成功" in win.image_notice.text
    assert "备注没有保存成功" in win.status_label.text()



# ------------------------------------------------------------ 「只看备注」筛选
def test_notes_only_view_does_not_rescan_and_restores(app, window, monkeypatch):
    """「只看备注」只从内存全集重算、不重扫磁盘；再点一下回到全部 3 张。"""
    win, _images = window
    calls = {"n": 0}
    monkeypatch.setattr(win, "reload_library", lambda *a, **k: calls.update(n=calls["n"] + 1))
    path = win.slideshow.current_path
    win.save_image_note(path, "有备注的一张")

    assert win.set_image_notes_only(True) is True
    pump(app, 0.2)
    assert win.slideshow.notes_only is True
    assert win.slideshow.image_count == 1
    assert win.slideshow.current_path == path
    assert win.cfg.get("notes_only_image") is True
    assert win.cfg.get("favorites_only_image") is False
    assert win.slide_caption.count_text() == "随机显示有备注 1 张"
    assert win.btn_img_only_notes.text() == "只看备注"
    assert win.btn_img_only_notes.isChecked(), "当前生效的筛选要亮底纹"
    assert not win.btn_img_show_all.isChecked()
    assert win.btn_img_only_notes.toolTip() != ""
    assert calls["n"] == 0, "切视图不许重新扫盘"

    win.btn_img_show_all.click()
    pump(app, 0.2)
    assert win.slideshow.notes_only is False
    assert win.slideshow.image_count == 3
    assert win.cfg.get("notes_only_image") is False
    assert win.btn_img_only_notes.text() == "只看备注"
    assert not win.btn_img_only_notes.isChecked()
    assert win.btn_img_show_all.isChecked()
    assert calls["n"] == 0


def test_notes_only_empty_state_explains_and_keeps_an_exit(app, window):
    """一条备注都没有时切「只看备注」：说明为什么空，且「显示全部」还在（能退回来）。"""
    win, _images = window
    assert win.set_image_notes_only(True) is True
    pump(app, 0.2)
    assert win.slideshow.image_count == 0
    assert win.slideshow.total_images == 3
    assert win.slideshow.current_path == ""
    assert "还没有备注的图片" in win.status_label.text()
    assert win.btn_img_only_notes.isVisible(), "筛选按钮要留着"
    assert win.btn_img_only_notes.text() == "只看备注"
    assert win.btn_img_show_all.isVisible(), "空墙时「显示全部」是退路，不能藏"
    assert win.btn_img_show_all.text() == "显示全部"
    assert win.btn_img_only_notes.isChecked()
    assert not win.btn_img_show_all.isChecked()
    assert not win.btn_img_note.isVisible(), "没有图可写备注，按钮先收起来"
    assert win.slide_note.isHidden()


def test_image_filters_are_three_exclusive_buttons(app, window):
    """只看备注 / 只看收藏 / 显示全部：三颗固定按钮互斥，没有交集、没有取消备注筛选。"""
    win, images = window
    p1, p2 = str(images / "p1.png"), str(images / "p2.png")
    win.save_image_note(p1, "p1 的备注")
    win.favorites.toggle_image(p2)
    win._save_favorites()
    win.slideshow.set_favorites(win.favorites.image_paths())

    # 路径行顺序固定：只看备注 → 只看收藏 → 显示全部
    layout = win._caption_layout
    captioned = [layout.itemAt(i).widget() for i in range(1, layout.count())]
    assert captioned == [win.btn_img_only_notes, win.btn_img_only_fav, win.btn_img_show_all]

    win.btn_img_only_fav.click()
    pump(app, 0.2)
    assert win.slideshow.favorites_only is True
    assert win.slideshow.notes_only is False
    assert win.slideshow.image_count == 1 and win.slideshow.current_path == p2
    assert win.btn_img_only_fav.isChecked()
    assert not win.btn_img_only_notes.isChecked()
    assert not win.btn_img_show_all.isChecked()

    # 点只看备注：收藏筛选被关掉，只看 p1（不是"收藏且有备注"的交集）
    win.btn_img_only_notes.click()
    pump(app, 0.2)
    assert win.slideshow.notes_only is True
    assert win.slideshow.favorites_only is False
    assert win.slideshow.image_count == 1 and win.slideshow.current_path == p1
    assert win.cfg.get("favorites_only_image") is False
    assert win.cfg.get("notes_only_image") is True
    assert win.btn_img_only_notes.isChecked()
    assert not win.btn_img_only_fav.isChecked()
    assert not win.btn_img_show_all.isChecked()
    assert "同时满足" not in win.status_label.text()

    # 显示全部：两种筛选都关掉
    win.btn_img_show_all.click()
    pump(app, 0.2)
    assert win.slideshow.notes_only is False
    assert win.slideshow.favorites_only is False
    assert win.slideshow.image_count == 3
    assert win.cfg.get("favorites_only_image") is False
    assert win.cfg.get("notes_only_image") is False
    assert win.btn_img_show_all.isChecked()
    assert not win.btn_img_only_notes.isChecked()
    assert not win.btn_img_only_fav.isChecked()


def test_deleting_a_photo_keeps_its_note_record(app, window):
    """删图进回收站还能还原：备注记录绝不自动清理，只有「清除备注」才删。"""
    win, _images = window
    path = win.slideshow.current_path
    win.save_image_note(path, "删了也要留着")
    win.delete_current_image()
    pump(app, 0.2)
    assert not os.path.isfile(path)
    assert win.notes.get(path) == "删了也要留着"
    saved = json.loads(open(win.notes.path, encoding="utf-8").read())
    assert any(item["path"] == path for item in saved["images"])
    assert win.slideshow.current_path and win.slideshow.current_path != path
    assert win.slide_note.isHidden(), "换到没备注的下一张，备注条要收起来"


# ------------------------------------------------------------ 布局 / 全屏 / 绘制
def test_note_bar_follows_fullscreen_chrome(app, window):
    """全屏收起 chrome 时备注条一起收，且每拍同步不会把它偷偷显示回来。"""
    win, _images = window
    win.save_image_note(win.slideshow.current_path, "全屏里也要跟着收")
    assert not win.slide_note.isHidden()
    win.enter_photo_fullscreen()
    pump(app, 0.2)
    win._set_photo_chrome(False)
    assert win.slide_note.isHidden()
    win._sync_slide_note()
    assert win.slide_note.isHidden(), "chrome 收着的时候备注条不许自己冒出来"
    win._set_photo_chrome(True)
    assert not win.slide_note.isHidden()
    win.exit_photo_fullscreen()
    pump(app, 0.2)


def test_narrow_window_with_a_full_note_keeps_every_control_readable(app, window):
    """980 宽窗口 + 500 字备注：窗口不被顶宽、备注条定在三行高、路径行的按钮不被压窄。"""
    win, _images = window
    win.resize(980, 680)
    win.save_image_note(win.slideshow.current_path, "长备注内容 " * 100)
    pump(app, 0.3)
    assert win.width() == 980, "备注把最小窗口顶宽了"
    assert win.slide_note.height() == win.slide_note.expected_height()
    assert win.slide_note.needs_scroll() is True, "500 字备注肯定超过三行，要进入滚动"
    assert win.slide_note.width() > 0
    assert win.slideshow.height() > 100
    for btn in (win.btn_img_only_notes, win.btn_img_only_fav, win.btn_img_show_all):
        assert btn.isVisible()
        assert btn.width() >= btn.sizeHint().width(), "路径行筛选按钮被压窄了"
    for btn in (win.btn_img_note, win.btn_slide):
        assert btn.isVisible()
        assert btn.width() >= btn.sizeHint().width(), "底部按钮被压窄了"


def test_note_bar_paints_long_text_without_error(app):
    """超长 / 多行备注画三行视口（其余滚动看），不许崩；完整原文与折行都读得到。"""
    bar = SlideNoteBar()
    bar.resize(360, 0)
    bar.set_accent("#ff8800")
    long_text = "这是一条很长的图片备注，用来验证三行展示和自动滚动不会出问题。\n" * 8
    bar.set_note(long_text)
    bar.show()
    app.processEvents()
    pm = bar.grab()
    assert not pm.isNull()
    assert bar.note_text() == long_text.strip()
    assert bar.height() == bar.expected_height()
    assert bar.line_count() > SlideNoteBar.LINES
    assert bar.needs_scroll() is True
    assert bar.timer_active() is True, "超过三行就要走表自动滚动"
    assert bar.sizeHint().width() == 0, "横向 sizeHint 必须是 0：长文本不许把窗口顶宽"
    bar.hide()
    assert bar.timer_active() is False, "收起（或全屏 chrome 收起）后不许再空转"
    bar.deleteLater()



# ------------------------------------------------------------ 三行视口 / 滚动 / 分行 / 配色（T140 修订）
def test_note_bar_height_comes_from_body_font_line_spacing(app):
    """三行视口的高度 = 上下留白 + 3 × 正文行高，不是写死的像素。"""
    bar = SlideNoteBar()
    bar.resize(420, 0)
    bar.set_note("第一行\n第二行\n第三行")
    bar.show()
    app.processEvents()
    bold = text_style.body_font(bar.font(), bold=True)
    expected_line_h = QFontMetrics(bold).lineSpacing()
    assert bar.line_height() == expected_line_h
    assert bar.height() == SlideNoteBar.PAD_TOP + 3 * expected_line_h + SlideNoteBar.PAD_BOTTOM
    assert bar.height() == bar.expected_height()
    # 正文字号与歌词卡片共用同一个倍数（1.2），不另写一套
    assert SlideNoteBar.LINES == 3
    assert text_style.BODY_FONT_SCALE == 1.2
    bar.deleteLater()


def test_note_bar_wraps_long_paragraphs_but_keeps_user_newlines(app):
    """空行 / 手动换行必须保留；长段落才按宽度折行（不是把换行并成空格）。"""
    bar = SlideNoteBar()
    bar.resize(240, 0)
    first = "第一行"
    long_para = "这是一段很长的备注内容，必须在固定宽度里折成好几行才能完整显示出来。" * 3
    bar.set_note(f"{first}\n\n第三行\n{long_para}")
    bar.show()
    app.processEvents()
    lines = bar.wrapped_lines()
    assert lines[0] == first, "用户敲的第一行要原样保留"
    assert lines[1] == "", "空行也是用户排版的一部分"
    assert lines[2] == "第三行"
    assert len(lines) > 5, "长段落要折成多行，从而触发滚动"
    assert all(line for line in lines[3:]), "折出来的行不该是空的"
    assert bar.needs_scroll() is True
    bar.deleteLater()


def test_note_bar_scroll_cycle_uses_four_second_steps_and_jumps_back(app):
    """超过三行：开头停 1.5 秒 → 每行 4 秒连续滚 → 到底停 1.5 秒 → 跳回第一行（方案 A）。"""
    assert SlideNoteBar.LINE_SCROLL_MS == 4000.0
    assert SlideNoteBar.TOP_HOLD_MS == 1500.0
    assert SlideNoteBar.END_HOLD_MS == 1500.0
    bar = SlideNoteBar()
    bar.resize(320, 0)
    bar.set_note("\n".join(f"line {i}" for i in range(1, 7)))   # 6 行 → 最多滚到第 4 行
    bar.show()
    app.processEvents()
    assert bar.needs_scroll() is True
    assert bar.current_line() == 0
    assert bar.scroll_offset() == 0.0

    # 先在开头停 1.5 秒，再开始滚
    bar.advance(bar.TOP_HOLD_MS - 1)
    assert bar.current_line() == 0 and bar.scroll_offset() == 0.0
    bar.advance(1)
    assert bar.current_line() == 0
    # 滚到下一行用 4 秒：一半时正好卡在中间
    bar.advance(bar.LINE_SCROLL_MS / 2)
    assert bar.current_line() == 0
    assert bar.scroll_offset() == pytest.approx(0.5, abs=1e-6)
    bar.advance(bar.LINE_SCROLL_MS / 2)
    assert bar.current_line() == 1
    assert bar.scroll_offset() == 0.0

    # 行与行之间不另停：每一行都正好再花 4 秒
    bar.advance(bar.LINE_SCROLL_MS / 2)
    assert bar.current_line() == 1 and bar.scroll_offset() == pytest.approx(0.5, abs=1e-6)
    bar.advance(bar.LINE_SCROLL_MS / 2)
    assert bar.current_line() == 2
    bar.advance(bar.LINE_SCROLL_MS)
    assert bar.current_line() == bar._max_index() == 3
    assert bar.scroll_offset() == 0.0

    # 到底停 1.5 秒之后不是反向滚，而是直接跳回开头
    bar.advance(bar.END_HOLD_MS - 1)
    assert bar.current_line() == 3
    bar.advance(1)
    assert bar.current_line() == 0
    assert bar.scroll_offset() == 0.0
    bar.deleteLater()


def test_note_bar_highlights_all_visible_lines_and_follows_accent_changes(app):
    """三行可见备注都统一用备注色画（不再只亮当前行），换色后必须真的重画。"""
    bar = SlideNoteBar()
    bar.resize(360, 0)
    bar.set_note("AAAA\nBBBB\nCCCC")
    bar.set_accent("#ff3366")
    bar.show()
    app.processEvents()

    def count(image, cond, y0: int = 0, y1: int | None = None) -> int:
        hits = 0
        for y in range(y0, image.height() if y1 is None else y1):
            for x in range(image.width()):
                if cond(QColor(image.pixel(x, y))):
                    hits += 1
        return hits

    red = lambda c: c.red() > 180 and c.green() < 130 and c.blue() < 170
    pm = bar.grab().toImage()
    line_h = bar._line_h
    for i in range(3):
        y0 = bar.PAD_TOP + i * line_h
        assert count(pm, red, y0, y0 + line_h) > 10, \
            f"第 {i + 1} 行没有用备注主色画出来（所有可见行都该高亮）"
    assert bar.accent_color() == QColor("#ff3366")
    bar.set_accent("#33cc66")
    app.processEvents()
    pm2 = bar.grab().toImage()
    assert count(pm2, lambda c: c.green() > 150 and c.red() < 130 and c.blue() < 170) > 60, \
        "换主色后备注条没有重画"
    assert bar.needs_scroll() is False and bar.timer_active() is False
    bar.deleteLater()


def test_note_bar_resize_and_font_change_keep_the_scroll_position(app):
    """改宽度 / 重套字体只许重算折行，不许把滚动进度打回第一行（否则永远看不到第 4 行之后）。"""
    bar = SlideNoteBar()
    bar.resize(320, 0)
    bar.set_note("\n".join(f"line {i}" for i in range(1, 9)))
    bar.show()
    app.processEvents()
    assert bar.needs_scroll() is True
    bar.advance(bar.TOP_HOLD_MS)
    bar.advance(bar.LINE_SCROLL_MS)
    assert bar.current_line() == 1 and bar.scroll_offset() == 0.0

    # 行间正在滚动时来一次宽度变化：位置要保住（旧实现会直接 reset 到第 0 行）
    bar.advance(bar.LINE_SCROLL_MS / 2)
    assert bar.scroll_offset() == pytest.approx(0.5, abs=1e-6)
    bar.resize(360, 0)
    app.processEvents()
    assert bar.current_line() == 1
    assert bar.scroll_offset() == pytest.approx(0.5, abs=1e-6)

    # FontChange（主题 / QSS 重套）同样不能清零
    QApplication.sendEvent(bar, QEvent(QEvent.Type.FontChange))
    app.processEvents()
    assert bar.current_line() == 1
    assert bar.scroll_offset() == pytest.approx(0.5, abs=1e-6)
    bar.deleteLater()



def test_note_bar_accent_uses_the_same_color_chain_as_lyrics(app, window):
    """备注配色与歌词取同一个色值（歌词配置 / 主题 / 随机强调色同一条路）。"""
    win, _images = window
    win.cfg.set("lyrics_color", "rose")
    win._apply_lyrics_style()
    expected = QColor(theme.wave_preset("rose", theme.mode()))
    assert win.slide_note.accent_color() == expected
    assert win.lyrics_panel._color == expected
    # 歌词颜色留空 = 跟随界面强调色（含随机抽到的那一次）
    win.cfg.set("lyrics_color", "")
    win._apply_lyrics_style()
    assert win.slide_note.accent_color() == QColor(win._lyrics_color())
    assert win.lyrics_panel._color == QColor(win._lyrics_color())


def test_note_keeps_scrolling_while_slideshow_is_paused(app, window):
    """轮播暂停只是图片不换：长备注要继续滚（用户明确要求，别把定时器绑到暂停状态）。"""
    win, _images = window
    path = win.slideshow.current_path
    win.save_image_note(path, "\n".join(f"第 {i} 行" for i in range(1, 8)))
    pump(app, 0.2)
    bar = win.slide_note
    assert bar.needs_scroll() is True
    assert bar.timer_active() is True, "长备注显示出来就该走表"
    win.slideshow.set_paused(True)
    pump(app, 0.2)
    assert win.slideshow.is_paused is True
    assert bar.timer_active() is True, "轮播暂停后备注定时器不许被停掉"
    bar.reset_scroll()
    bar.advance(bar.TOP_HOLD_MS)
    bar.advance(bar.LINE_SCROLL_MS)
    assert bar.current_line() == 1, "暂停状态下备注仍然能滚到下一行"
    win.slideshow.set_paused(False)
    pump(app, 0.1)


def test_polling_never_resets_the_note_scroll(app, window):
    """主窗口定时轮询（`_sync_slide_note`）不该把长备注的滚动打回第一行。"""
    win, _images = window
    path = win.slideshow.current_path
    win.save_image_note(path, "\n".join(f"第 {i} 行" for i in range(1, 9)))
    pump(app, 0.2)
    bar = win.slide_note
    bar.advance(bar.TOP_HOLD_MS)
    bar.advance(bar.LINE_SCROLL_MS * 2)
    assert bar.current_line() == 2
    pump(app, 0.3)          # 期间 _on_poll 至少走几拍
    assert bar.current_line() == 2, "轮询把长备注的滚动位置重置回第一行了"

