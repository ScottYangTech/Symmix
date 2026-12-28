"""物化收藏（T99）：把收藏的歌曲 / 图片**拷一份**到用户自己挑的两个目录。

在防什么：

* **永远是拷贝、绝不移动**：源文件一个字节都不许动（`materialize.materialize()` 只
  `shutil.copy2`）。收藏只是路径白名单，用户的原素材必须原地不动 —— 这是这个功能
  唯一的"安全底线"；
* **重复点必须幂等**：同名 + 同大小 + 同 mtime 就当"上次已经拷过"，跳过。
  否则点三次会攒出 `a (2).wav` / `a (3).wav`，收藏目录越来越乱；
* **绝不覆盖**：内容不同就改名存成 `a (2).wav`。用户可能在收藏目录里自己修过那张图；
* **附属文件只跟同名的**：`song.mp3` 的 `song.lrc` / `song.jpg` 跟着走，
  `cover.jpg` / `folder.jpg` 这种整专辑共用的封面**不拷**（否则几百首挤在一个目录里互相顶掉）；
* **收藏目录只是导出目的地，不许自动进播放 / 图片目录清单**（T151）：用户可能
  只是把收藏拷到备份盘，不希望它变成曲库的一部分；要看得见就在设置里自己添加。
* **一个收藏目录都没配时不许"菜单闪一下就没了"**（T100）：弹一句「去设置…」→
  直接跳 设置 →「收藏目录」→ 保存后**这次物化接着做完**，不用再点一次菜单。
"""
import os
import sys
import time

import numpy as np
import pytest
import soundfile as sf
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QApplication

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# 删图会真的动文件：测试里不走回收站（见 symmix/recycle.py 的 SYMMIX_TRASH）
os.environ.setdefault("SYMMIX_TRASH", "0")

from symmix import materialize  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


@pytest.fixture(autouse=True)
def _needs_qt(app):
    """`QPixmap` 没有 `QGuiApplication` 会**直接崩进程**（不是抛异常）：全模块都挂上。"""
    return app


def make_wav(path: str, freq: float = 440.0, secs: float = 0.5) -> None:
    """写一段静音级别的正弦波。`secs` 要能改：目标目录里"同名但内容不同"靠长度区分
    —— 同长度同 SR 的两个 wav 大小一模一样，`free_name()` 会认成"上次已经拷过"。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * secs)) / SR
    sig = (np.sin(2 * np.pi * freq * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)


def make_png(path: str, color: str = "#3366cc") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(60, 40)
    pm.fill(QColor(color))
    pm.save(path)


def touch(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def settled(app, win) -> bool:
    """等物化彻底跑完：查收藏内部同名（`_dup_thread`，T107）→ 查同名冲突
    （`_conflict_thread`，T104）→ 真拷（`_materialize_thread`）。

    只等 `_materialize_thread is None` 已经不够了 —— 前面两趟它本来就还是 None，
    会当场判"跑完了"，然后在文件还没拷过去时就去断言（T107 加第一轮时正是这么红的）。
    """
    return wait_until(
        app,
        lambda: (
            win._materialize_thread is None
            and win._conflict_thread is None
            and win._dup_thread is None
        ),
    )


# ---------------------------------------------------------------- 领域层（纯 IO）
def test_copy_is_idempotent_and_never_overwrites(tmp_path):
    """点两次「物化收藏」不该攒出 `a (2).wav`：第二次全是"已经在里面了"。"""
    src_dir = tmp_path / "src"
    dst = tmp_path / "fav"
    song = str(src_dir / "a.wav")
    make_wav(song)

    first = materialize.materialize([song], str(dst), materialize.KIND_MUSIC)
    assert first.ok and len(first.copied) == 1
    assert os.path.isfile(dst / "a.wav")

    second = materialize.materialize([song], str(dst), materialize.KIND_MUSIC)
    assert second.ok
    assert second.copied == [] and second.existed == 1
    assert not os.path.exists(dst / "a (2).wav"), "重复点不该攒出一堆副本"
    assert second.touched == 0


def test_same_name_but_different_content_is_saved_under_a_new_name(tmp_path):
    """目标里同名但内容不同：改名存一份，**绝不覆盖**用户已经改过的那张图。"""
    src_dir = tmp_path / "src"
    dst = tmp_path / "fav"
    song = str(src_dir / "a.wav")
    make_wav(song)
    os.makedirs(dst)
    make_wav(str(dst / "a.wav"), freq=880.0, secs=1.2)      # 同名、不同内容

    res = materialize.materialize([song], str(dst), materialize.KIND_MUSIC)

    assert res.ok
    assert os.path.isfile(dst / "a (2).wav"), "内容不同必须改名存，别覆盖"
    assert len(res.renamed) == 1


def test_conflicts_are_only_same_name_with_different_content(tmp_path):
    """`find_conflicts()` 的口径必须和 `free_name()` 一模一样（T104）。

    它只报"目标里同名、内容却不一样"的那几份：**完全一样**的（上次已经拷过）不算冲突，
    否则用户删掉收藏目录里的文件、重做一次物化时，会被一堆"要不要覆盖"吓一跳。
    """
    src_dir = tmp_path / "src"
    dst = tmp_path / "fav"
    same = str(src_dir / "same.wav")
    other = str(src_dir / "other.wav")
    brand_new = str(src_dir / "new.wav")
    make_wav(same)
    make_wav(other)
    make_wav(brand_new, freq=520.0)
    os.makedirs(dst)
    make_wav(str(dst / "same.wav"))                                  # 同一份（copy2 会保留 mtime）
    make_wav(str(dst / "other.wav"), freq=880.0, secs=1.2)           # 同名、内容不同

    found = materialize.find_conflicts([same, other, brand_new], str(dst))

    assert [c.name for c in found] == ["other.wav"]
    assert found[0].source == other
    assert found[0].existing == str(dst / "other.wav")
    assert found[0].source_size != found[0].existing_size
    assert materialize.find_conflicts([same], str(tmp_path / "nope")) == []


def test_overwrite_policy_replaces_the_existing_copy_and_records_it(tmp_path):
    """用户选「覆盖」才允许覆盖：目标里那份被换成这次的版本，并记进 `overwritten`。"""
    src_dir = tmp_path / "src"
    dst = tmp_path / "fav"
    song = str(src_dir / "a.wav")
    make_wav(song)
    os.makedirs(dst)
    make_wav(str(dst / "a.wav"), freq=880.0, secs=1.2)
    before = os.path.getsize(str(dst / "a.wav"))

    res = materialize.materialize(
        [song], str(dst), materialize.KIND_MUSIC, policy=materialize.CONFLICT_OVERWRITE
    )

    assert res.ok
    assert res.overwritten == [os.path.join(str(dst), "a.wav")]
    assert not os.path.exists(dst / "a (2).wav"), "选了覆盖就不该再存第二份"
    assert os.path.getsize(str(dst / "a.wav")) != before, "目标里那份必须换成这次的内容"


def test_rename_policy_keeps_both_copies(tmp_path):
    """默认策略仍是「复用（另存一份）」：目标里那份一个字节都不动。"""
    src_dir = tmp_path / "src"
    dst = tmp_path / "fav"
    song = str(src_dir / "a.wav")
    make_wav(song)
    os.makedirs(dst)
    make_wav(str(dst / "a.wav"), freq=880.0, secs=1.2)
    before = os.path.getsize(str(dst / "a.wav"))

    res = materialize.materialize([song], str(dst), materialize.KIND_MUSIC)

    assert res.ok and res.overwritten == []
    assert os.path.isfile(dst / "a (2).wav")
    assert os.path.getsize(str(dst / "a.wav")) == before, "默认绝不覆盖"


def test_media_facts_never_raise_on_a_broken_file(tmp_path):
    """`media_facts()` 是给对话框补充说明用的：读不出就返回空字典，绝不许把界面弄崩。"""
    broken = tmp_path / "broken.mp3"
    broken.write_bytes(b"not really an mp3")
    png = tmp_path / "p.png"
    make_png(str(png))

    assert isinstance(materialize.media_facts(str(broken), materialize.KIND_MUSIC), dict)
    assert materialize.media_facts(str(tmp_path / "gone.mp3"), materialize.KIND_MUSIC) == {}
    facts = materialize.media_facts(str(png), materialize.KIND_IMAGE)
    assert facts.get("pixels") == (60, 40)


def test_full_directory_is_reported_instead_of_looping_forever(tmp_path, monkeypatch):
    """`a (2)` … `a (99)` 全被占满时只能记一条失败，不许无限找名字 / 覆盖。"""
    monkeypatch.setattr(materialize, "MAX_RENAME", 2)
    src_dir = tmp_path / "src"
    dst = tmp_path / "fav"
    song = str(src_dir / "a.wav")
    make_wav(song)
    os.makedirs(dst)
    make_wav(str(dst / "a.wav"), freq=880.0, secs=1.2)
    make_wav(str(dst / "a (2).wav"), freq=660.0, secs=1.4)

    res = materialize.materialize([song], str(dst), materialize.KIND_MUSIC)

    assert res.copied == []
    assert len(res.failed) == 1
    assert not res.ok


def test_companion_lyrics_and_covers_follow_the_song_only_when_same_stem(tmp_path):
    """`song.lrc` / `song.jpg` 跟着走；`cover.jpg`（整专辑共用）不拷。"""
    src_dir = tmp_path / "src"
    dst = tmp_path / "fav"
    song = str(src_dir / "song.mp3")
    touch(song, "not really mp3")
    touch(str(src_dir / "song.lrc"), "[00:01]hi")
    make_png(str(src_dir / "song.jpg"))
    make_png(str(src_dir / "cover.jpg"))
    make_png(str(src_dir / "folder.jpg"))

    res = materialize.materialize([song], str(dst), materialize.KIND_MUSIC)

    assert res.ok
    assert sorted(os.listdir(dst)) == ["song.jpg", "song.lrc", "song.mp3"]
    assert len(res.companions) == 2
    assert not os.path.exists(dst / "cover.jpg"), "共用封面不该被搬走（几百首会互相顶掉）"


def test_images_get_no_companions(tmp_path):
    """图片只拷它自己：旁边那些 `.txt` / `.xmp` 不属于"图片收藏"。"""
    src_dir = tmp_path / "src"
    dst = tmp_path / "fav"
    pic = str(src_dir / "p1.png")
    make_png(pic)
    touch(str(src_dir / "p1.txt"), "note")

    res = materialize.materialize([pic], str(dst), materialize.KIND_IMAGE)

    assert res.ok and os.listdir(dst) == ["p1.png"]
    assert res.companions == []


def test_missing_source_is_reported_not_fatal(tmp_path):
    """收藏里的路径可能已经不在了（拔盘 / 手删）：记一条 `missing`，其余照拷。"""
    src_dir = tmp_path / "src"
    dst = tmp_path / "fav"
    alive = str(src_dir / "alive.wav")
    make_wav(alive)

    res = materialize.materialize(
        [str(src_dir / "gone.wav"), alive], str(dst), materialize.KIND_MUSIC
    )

    assert res.ok, "少一个文件不该把整批算成失败"
    assert len(res.copied) == 1 and len(res.missing) == 1


def test_cancel_keeps_what_was_already_copied(tmp_path):
    """关窗口时被打断：已经拷好的那些**留着**（它们是副本，删掉更糟）。"""
    src_dir = tmp_path / "src"
    dst = tmp_path / "fav"
    songs = []
    for name in ("a.wav", "b.wav", "c.wav"):
        path = str(src_dir / name)
        make_wav(path, freq=440.0 + len(songs) * 55)
        songs.append(path)

    calls = {"n": 0}

    def cancel() -> bool:
        calls["n"] += 1
        return calls["n"] > 1          # 第一个拷完就叫停

    res = materialize.materialize(songs, str(dst), materialize.KIND_MUSIC, cancel=cancel)

    assert res.cancelled is True
    assert len(res.copied) == 1
    assert os.path.isfile(res.copied[0])


def test_target_status_codes(tmp_path):
    """目标目录的四种状态码：给界面层拼句子用，不许返回中文串（不变量 13②）。"""
    assert materialize.check_target("") == materialize.TARGET_EMPTY
    assert materialize.check_target("   ") == materialize.TARGET_EMPTY
    assert materialize.check_target("Music\\收藏") == materialize.TARGET_RELATIVE

    file_path = str(tmp_path / "notes.txt")
    touch(file_path, "x")
    assert materialize.check_target(file_path) == materialize.TARGET_NOT_DIR
    # 还不存在的目录算"可以用"：第一次物化时 makedirs 建出来
    assert materialize.check_target(str(tmp_path / "还没建")) == materialize.TARGET_OK


def test_materialize_creates_the_target_folder(tmp_path):
    """用户填一个还不存在的路径就该能拷 —— 别让他先去资源管理器建文件夹。"""
    dst = tmp_path / "deep" / "fav"
    song = str(tmp_path / "src" / "a.wav")
    make_wav(song)

    res = materialize.materialize([song], str(dst), materialize.KIND_MUSIC)

    assert res.ok and os.path.isdir(dst)


# ---------------------------------------------------------------- 界面层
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
    """一个真窗口：两首歌 + 两图片，配置与 favorites.json 都放在临时目录里。"""
    i18n.set_language(i18n.ZH)
    music = tmp_path / "music"
    images = tmp_path / "img"
    make_wav(str(music / "a.wav"))
    make_wav(str(music / "b.wav"), freq=520.0)
    make_png(str(images / "p1.png"))
    make_png(str(images / "p2.png"), "#cc3366")

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    pump(app, 0.2)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    yield win, music, images
    win.close()
    pump(app, 0.1)
    i18n.set_language(i18n.ZH)


def test_configuring_favorite_dirs_does_not_add_them_to_the_library(app, window, tmp_path):
    """配了「收藏目录」只是选导出目的地，保存设置不许把两个目录塞进清单（T151）。"""
    win, _music, _images = window
    fav_m = tmp_path / "fav_music"
    fav_i = tmp_path / "fav_image"
    os.makedirs(fav_m)
    os.makedirs(fav_i)
    before_music = list(win.cfg.paths("music"))
    before_image = list(win.cfg.paths("image"))
    win.cfg.set("favorites_music_dir", str(fav_m))
    win.cfg.set("favorites_image_dir", str(fav_i))

    win._apply_settings()

    assert str(fav_m) not in win.cfg.paths("music")
    assert str(fav_i) not in win.cfg.paths("image")
    assert win.cfg.paths("music") == before_music, "别的音乐目录一个字都不许动"
    assert win.cfg.paths("image") == before_image, "别的图片目录一个字都不许动"


def test_removed_favorite_dir_stays_removed_after_settings_apply(app, window, tmp_path):
    """用户把收藏目录从清单里删掉再保存设置：它必须保持删除，不许被自动补回来。"""
    win, music, _images = window
    fav_m = tmp_path / "fav_music"
    os.makedirs(fav_m)
    win.cfg.set("favorites_music_dir", str(fav_m))

    # 用户刚在设置里把这一行移除，只剩原来的曲库目录
    win.cfg.set_paths("music", [str(music)])
    win._apply_settings()
    assert str(fav_m) not in win.cfg.paths("music")
    # 再保存一次（或重开设置页再点保存）也不许回来
    win._apply_settings()
    assert str(fav_m) not in win.cfg.paths("music")


def test_materialize_copies_both_kinds_without_touching_the_folder_lists(app, window, tmp_path):
    """点一下「物化收藏」：两边都拷过去，但两个收藏目录不许自动进清单。"""
    win, _music, images = window
    fav_m = tmp_path / "fav_music"
    fav_i = tmp_path / "fav_image"
    before_music = list(win.cfg.paths("music"))
    before_image = list(win.cfg.paths("image"))
    win.cfg.set("favorites_music_dir", str(fav_m))
    win.cfg.set("favorites_image_dir", str(fav_i))
    win._apply_settings()

    track = win.playlist.tracks[0].path
    win.favorites.toggle_track(track)
    win.favorites.toggle_image(str(images / "p1.png"))

    assert win.materialize_favorites() is True
    assert settled(app, win)

    assert os.path.isfile(os.path.join(str(fav_m), os.path.basename(track)))
    assert os.path.isfile(os.path.join(str(fav_i), "p1.png"))
    assert str(fav_m) not in win.cfg.paths("music"), "收藏目录只是导出目的地，不该自动进清单"
    assert str(fav_i) not in win.cfg.paths("image")
    assert win.cfg.paths("music") == before_music
    assert win.cfg.paths("image") == before_image
    assert os.path.isfile(track), "只许拷贝，源文件一个字节都不许动"


def test_materialize_says_where_to_configure_when_nothing_is_set(app, window):
    """两个收藏目录都没配：不许静默什么都不做，要在状态行里说清去哪儿配。"""
    win, _music, images = window
    win.favorites.toggle_image(str(images / "p1.png"))

    assert win.materialize_favorites() is False
    text = win.status_label.text()
    assert "收藏" in text and "⚙" in text, f"没说清去哪儿配：{text}"
    assert win.notice.isHidden(), "还没配目录不算文件出错，不该上顶部红条"
    assert all(t is None for t in (win._dup_thread, win._conflict_thread, win._materialize_thread))


class _FakeBox:
    """`QMessageBox` 的替身：`exec()` 不真的开模态框，`clickedButton()` 回第一个按钮。

    第一个按钮就是「去设置…」（`_ask_favorite_dirs()` 里先 add 它），
    所以默认行为等于"用户点了去设置"；想模拟「取消」就在子类里改 `clickedButton()`。
    """

    Information = 1
    AcceptRole = 0
    RejectRole = 1

    def __init__(self, parent=None) -> None:
        self._buttons = []
        self.text = ""
        self.hint = ""

    def setWindowTitle(self, *_args) -> None:
        pass

    def setIcon(self, *_args) -> None:
        pass

    def setText(self, text: str) -> None:
        self.text = text

    def setInformativeText(self, text: str) -> None:
        self.hint = text

    def addButton(self, text: str, role: int):
        token = (text, role)
        self._buttons.append(token)
        return token

    def setDefaultButton(self, *_args) -> None:
        pass

    def exec(self) -> int:
        return 0

    def clickedButton(self):
        return self._buttons[0]


def test_missing_dirs_opens_settings_on_the_favorites_page_and_then_continues(
    app, window, monkeypatch, tmp_path
):
    """一个收藏目录都没配：当面提示 → 跳到设置的「收藏目录」页 → 保存后这次物化自己接着做（T100）。

    用户报的现象：第一次点「物化收藏」，菜单只闪了一下，既没有提醒"得先配目录"，
    也看不到任何结果。所以这里钉住三件事：① 会弹提示（不是只往状态行嘀咕一句）；
    ② 点「去设置…」跳的是 `page="favorites"` 那一页；③ 配置保存返回后，
    **这一次物化自己接着做完**，不用他再点一次菜单。
    """
    win, _music, images = window
    win.favorites.toggle_image(str(images / "p1.png"))
    fav_i = tmp_path / "fav_image"

    import symmix.ui.main_window as mw

    monkeypatch.setattr(mw, "headless", lambda: False)      # 假装有界面
    monkeypatch.setattr(mw, "QMessageBox", _FakeBox)
    seen = {}

    def fake_settings(self, *args, page: str = "", **_kw) -> bool:
        seen["page"] = page
        self.cfg.set("favorites_image_dir", str(fav_i))     # 等于用户在设置里填好并保存
        return True

    monkeypatch.setattr(MainWindow, "open_settings", fake_settings)

    assert win.materialize_favorites() is True
    assert seen["page"] == "favorites", "得直接跳到 设置 →「收藏目录」"
    assert settled(app, win)
    assert os.path.isfile(fav_i / "p1.png"), "配好目录后这次物化该自己接着做完"


def test_cancelling_the_prompt_says_where_to_configure(window, monkeypatch):
    """用户点了「取消」：不许弹第二次，也不许沉默 —— 状态行说清去哪儿配（T100）。"""
    win, _music, images = window
    win.favorites.toggle_image(str(images / "p1.png"))

    import symmix.ui.main_window as mw

    class _CancelBox(_FakeBox):
        def clickedButton(self):
            return self._buttons[-1]

    monkeypatch.setattr(mw, "headless", lambda: False)
    monkeypatch.setattr(mw, "QMessageBox", _CancelBox)
    called = []
    monkeypatch.setattr(MainWindow, "open_settings",
                        lambda self, *a, **k: called.append(1) or True)

    assert win.materialize_favorites() is False
    assert called == [], "点了「取消」就不该再开设置窗口"
    text = win.status_label.text()
    assert "收藏" in text and "⚙" in text, f"没说清去哪儿配：{text}"
    assert all(t is None for t in (win._dup_thread, win._conflict_thread, win._materialize_thread))


def test_headless_never_shows_the_prompt(window, monkeypatch):
    """无头环境（离屏 / 自动化测试）绝不许 exec 模态框（不变量 8）。"""
    win, _music, _images = window
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    assert win._ask_favorite_dirs() is False


def test_settings_dialog_can_open_on_the_favorites_page(app, tmp_path):
    """`page="favorites"` 时设置窗口直接停在「收藏目录」；正常打开还是从第一页开始（T100）。"""
    from symmix.ui.settings_dialog import SettingsDialog

    cfg = Config(str(tmp_path / "config.json"))
    dialog = SettingsDialog(cfg, page="favorites")
    try:
        assert dialog.tabs.currentWidget() is dialog.fav_page
        assert dialog.tabs.tabText(dialog.tabs.currentIndex()) == "收藏目录"
    finally:
        dialog.deleteLater()

    plain = SettingsDialog(cfg)
    try:
        assert plain.tabs.currentIndex() == 0, "正常打开还是从第一页（音乐目录）开始"
    finally:
        plain.deleteLater()


def test_materialize_says_click_the_heart_when_there_are_no_favorites(app, window):
    """一首 / 一张都没收藏：回一句"先点 ♥"，不起线程。"""
    win, _music, _images = window

    assert win.materialize_favorites() is False
    assert "♥" in win.status_label.text()
    assert all(t is None for t in (win._dup_thread, win._conflict_thread, win._materialize_thread))


def test_receipt_reports_counts_instead_of_names(app, window, tmp_path):
    """回执只说数（拷了几首、几个已经在里面），不逐个报文件名 —— 上百首时那是废话。"""
    win, _music, _images = window
    target = str(tmp_path / "fav")
    res = materialize.MaterializeResult(
        kind=materialize.KIND_MUSIC,
        target=target,
        copied=["x.wav", "y.wav"],
        companions=["x.lrc"],
        existed=3,
        missing=["gone.wav"],
    )

    text, failed = win._materialize_receipt("music", res)

    assert failed is False
    assert "2" in text and "首" in text
    assert "x.wav" not in text and "gone.wav" not in text
    assert target in text, "得写清拷到哪儿去了"


def test_receipt_survives_the_rescan_it_triggers(app, window, tmp_path):
    """拷贝完会顺手重扫一次：回执必须留在扫描摘要**前面**，不能被它顶掉（T103）。

    用户报的现象：第一次物化（收藏目录里的文件他先删掉了）点完菜单，左下角什么
    都没说就结束了；第二次才冒出"都还在收藏目录里，没有重复拷贝"。
    根因：`_materialize_done()` 先写回执、紧接着 `reload_library()` 起了一次重扫，
    重扫结束时 `_library_ready()` 又把状态行改写成「音乐 N 首 · 图片 N 张…」，
    那句"已拷贝 N 首…"就这么被顶掉了。修法：回执记在 `_status_after_scan` 里，
    由 `_library_ready()` 拼在那句话**最前面**。
    """
    win, _music, images = window
    fav_m = tmp_path / "fav_music"
    fav_i = tmp_path / "fav_image"
    win.cfg.set("favorites_music_dir", str(fav_m))
    win.cfg.set("favorites_image_dir", str(fav_i))
    win.favorites.toggle_track(win.playlist.tracks[0].path)
    win.favorites.toggle_image(str(images / "p1.png"))

    assert win.materialize_favorites() is True
    assert settled(app, win)
    # 拷贝完后起的那次重扫跑完，才是用户最终看到的那句话
    assert wait_until(app, lambda: win._scan_thread is None)
    pump(app, 0.3)

    text = win.status_label.text()
    assert "已拷贝" in text, f"物化回执被扫描摘要顶掉了：{text!r}"
    assert text.index("已拷贝") < text.index("音乐"), f"回执该排在最前面：{text!r}"
    assert win.status_label.isHidden() is False


def test_favorites_outside_the_configured_dirs_are_not_materialized(app, window, tmp_path):
    """目录被取消勾选 / 移出清单之后，那里面的收藏**不该再被物化**（T108）。

    用户报的现象（音频侧同一条）：他早年在很多目录里收藏过图片，后来把那些目录
    一个个从清单里去掉了 —— 「只看收藏」里只剩最近收藏的几张。再点「物化收藏」，
    几千张早就不看的图全被拷了出来：「物化动作跟目前看到的收藏图片不一致」。

    根因：`favorites.json` 是一份**独立**的路径白名单，按不变量 38 绝不自动清理
    （拔盘 / NAS 没开机只是"暂时不在"），而物化原来就照着它整份拷。修法：物化只拷
    **还在当前勾选目录里**的那些（`MainWindow._in_scope()`）；清单一个字都不动 ——
    把目录加回清单，那些收藏立刻回来、再物化一次就行。
    """
    win, _music, images = window
    fav_i = tmp_path / "fav_image"
    fav_m = tmp_path / "fav_music"
    win.cfg.set("favorites_image_dir", str(fav_i))
    win.cfg.set("favorites_music_dir", str(fav_m))

    kept_img = str(images / "p1.png")
    gone_img = str(tmp_path / "旧图片库" / "p9.png")
    make_png(gone_img)
    kept_song = win.playlist.tracks[0].path
    gone_song = str(tmp_path / "旧音乐库" / "m.wav")
    make_wav(gone_song)
    win.favorites.toggle_image(kept_img)
    win.favorites.toggle_image(gone_img)
    win.favorites.toggle_track(kept_song)
    win.favorites.toggle_track(gone_song)

    assert win.materialize_favorites() is True
    assert settled(app, win)

    assert os.path.isfile(fav_i / "p1.png")
    assert not os.path.exists(fav_i / "p9.png"), "目录已经不在清单里了，不该再拷出来"
    assert os.path.isfile(fav_m / os.path.basename(kept_song))
    assert not os.path.exists(fav_m / "m.wav")
    assert len(win.favorites.image_paths()) == 2, "收藏清单本身一个字都不许动"
    assert len(win.favorites.track_paths()) == 2
    assert os.path.isfile(gone_img) and os.path.isfile(gone_song), "源文件更不许动"
    text = win.notice_text.text() + win.status_label.text()
    assert "不在当前" in text, f"要说清哪些没拷、怎么让它们回来：{text!r}"


def test_nothing_in_scope_says_why_and_starts_no_threads(app, window, tmp_path):
    """收藏全都在已经移走的目录里：一张都不拷、不起线程，只说清原因（T108）。

    别退回"什么都不做、也不说话"：用户点完菜单看不到任何反应，会以为功能坏了。
    这句话走左下角状态行（不是出错，红条留给文件出事），按 `status_seconds` 自己收。
    """
    win, _music, _images = window
    win.cfg.set("favorites_image_dir", str(tmp_path / "fav_image"))
    old = str(tmp_path / "旧图片库" / "p9.png")
    make_png(old)
    win.favorites.toggle_image(old)

    assert win.materialize_favorites() is False
    text = win.status_label.text()
    assert "不在当前" in text and "1" in text, f"得说清数量与原因：{text!r}"
    assert win.notice.isHidden(), "这不是文件出错，不该上顶部红条"
    assert all(t is None for t in (win._dup_thread, win._conflict_thread, win._materialize_thread))
    assert win.favorites.is_image(old), "清单不许动"
    assert os.path.isfile(old), "源文件不许动"


def test_failure_pins_a_red_notice_and_a_stuck_status(app, window, tmp_path):
    """有文件没拷成 = 文件安全类回执：红条 + 状态栏钉住（seconds=0，不许自己消失）。"""
    win, _music, _images = window
    res = materialize.MaterializeResult(
        kind=materialize.KIND_MUSIC,
        target=str(tmp_path / "fav"),
        failed=[("a.wav", "Permission denied")],
    )

    win._materialize_done({"music": res, "image": None, "error": "", "cancelled": False})
    pump(app, 0.05)

    assert win.notice_text.text(), "失败要上顶部红条"
    assert "拷" in win.status_label.text()
    assert not win._status_timer.isActive(), "文件安全类回执必须钉住（seconds=0）"
