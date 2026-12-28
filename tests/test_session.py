"""主窗口会话行为测试：目录体检 / 重新扫描 / 上次状态恢复。

覆盖的需求：
* 启动时（以及点「重新扫描目录」时）自动检查配置里的目录是否还在；
* 目录被删除 -> 从配置里移除，文件增删 -> 播放列表和图片清单同步更新；
* 退出前的曲目位置、显示中的图片写进 config.json，下次启动恢复。
"""
from __future__ import annotations

import os
import shutil
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pytest
import soundfile as sf
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QDialog

from symmix.config import Config
from symmix.ui import main_window as main_window_module
from symmix.ui.main_window import MainWindow
from symmix.ui.settings_dialog import SettingsDialog

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_wav(path: str, seconds: float = 4.0) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * seconds)) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)


def make_png(path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pm = QPixmap(320, 200)
    pm.fill(QColor("#3366cc"))
    p = QPainter(pm)
    p.end()
    pm.save(path)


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


def open_window(app, cfg_path: str) -> MainWindow:
    win = MainWindow(Config(cfg_path))
    win.resize(1000, 620)
    win.show()
    pump(app, 0.3)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    return win


# --------------------------------------------------------------- 目录体检 / 重扫
def test_rescan_picks_up_new_files_and_reports_missing_dirs(app, tmp_path):
    """重扫要跟上文件增减，但**不许**替用户把连不上的目录从清单里删掉（T60）。

    症状：音乐放在移动硬盘 / 网络盘上，或者只是在资源管理器里给目录改了个名，
    一次重扫目录就从设置里消失了（旧代码扫描完直接 `remove_paths` 写回 config.json）。
    盘再接回来时用户得重新添加一遍，而且分不清"是我删的还是程序删的"。
    现在清单原样保留，只在状态栏说一句「目录连不上：…（清单已保留，连上后按 F5 重扫）」，
    要不要删由用户自己在设置里点「移除所选」。
    """
    music = tmp_path / "music"
    images = tmp_path / "img"
    make_wav(str(music / "a.wav"))
    make_png(str(images / "1.png"))

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.save()

    win = open_window(app, cfg_path)
    assert len(win.playlist.tracks) == 1
    assert win.slideshow.image_count == 1

    # 运行中往目录里拷歌 / 拷图 -> 点「重新扫描目录」应该看到
    make_wav(str(music / "b.wav"))
    make_png(str(images / "2.png"))
    win.reload_library()
    assert wait_until(app, lambda: win._scan_thread is None
                      and len(win.playlist.tracks) == 2 and win.slideshow.image_count == 2)

    # 运行中图片目录被整个删掉 -> 图片清单清空，但目录条目留在配置里，只报告不删除
    shutil.rmtree(images)
    win.reload_library()
    assert wait_until(app, lambda: win._scan_thread is None and win.slideshow.image_count == 0)
    assert win.cfg.paths("image") == [str(images)], "连不上的目录必须留在清单里，交给用户决定"
    assert win.cfg.paths("music") == [str(music)]
    saved = Config(cfg_path)
    assert saved.paths("image") == [str(images)], "config.json 里也不许被悄悄删掉"
    status = win.status_label.text()
    assert "清单已保留" in status, f"没告诉用户目录还在清单里：{status!r}"
    assert os.path.basename(str(images)) in status, "要点名是哪个目录连不上"
    win.close()


def test_missing_dir_notice_ignores_unchecked_dirs(app, tmp_path):
    """没勾选的目录在不在都不提醒：用户主动关掉的目录，凭什么天天报"连不上"。

    旧代码把**所有**配置目录都交给扫描线程检查，取消勾选的目录一样会被列进
    "不存在"的清单里（T60）。现在只数勾选的目录。
    """
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"))
    gone = str(tmp_path / "gone")

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True},
                           {"path": gone, "enabled": False}])
    cfg.save()

    win = open_window(app, cfg_path)
    try:
        assert win._missing_dirs() == {"music": [], "image": []}
        assert win._dir_health_text(win._missing_dirs()) == ""
        assert "清单已保留" not in win.status_label.text()
    finally:
        win.close()


def test_unplugged_music_dir_keeps_its_tracks_until_rescan(app, tmp_path):
    """「目录连不上」是**报告**，不是灾难：已经载入的曲目不该被顺手清空。

    症状回归（T60 的改法里必须守住的一条）：扫描时目录读不到 → 扫出 0 首，
    如果这时把目录也删了，用户看到的是"我的歌一夜之间全没了"。
    目录留着，重新插上再按 F5 就全回来了。
    """
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.save()

    win = open_window(app, cfg_path)
    try:
        assert len(win.playlist.tracks) == 1
        moved = tmp_path / "unplugged"
        os.rename(music, moved)             # 模拟"盘被拔掉"
        win.reload_library()
        assert wait_until(app, lambda: win._scan_thread is None)
        assert win.cfg.paths("music") == [str(music)]
        # 目录还在清单里，所以把它挪回来再扫一次，歌就该回来了
        os.rename(moved, music)
        win.reload_library()
        assert wait_until(app, lambda: win._scan_thread is None and len(win.playlist.tracks) == 1)
    finally:
        win.close()


# --------------------------------------------------------------- 设置界面
def test_saving_settings_rescans_only_when_directories_change(app, tmp_path, monkeypatch):
    """保存设置只在**音乐 / 图片目录清单变了**时重扫曲库。

    症状：只改了「移动目录」，一点保存左下角立刻冒出一条
    「音乐 3624 首 · 图片 64345 张 · 已跳过 440 个不支持的音频…」——
    那是"重扫曲库"的结果，跟移动目录、配色、切换间隔毫无关系（用户：这不合理）。
    现在 `open_settings()` 先记目录指纹（`_dir_signature()`），只有真的变了才重扫。
    """
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"))
    target = tmp_path / "media"
    target.mkdir()
    extra = tmp_path / "extra"
    make_wav(str(extra / "b.wav"))

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.save()

    win = open_window(app, cfg_path)
    try:
        calls: list[int] = []
        win.reload_library = lambda: calls.append(1)     # 只关心有没有被叫到
        monkeypatch.setattr(main_window_module, "SettingsDialog", _FakeSettings)

        # ① 只改「移动目录」-> 不重扫
        _FakeSettings.apply = staticmethod(
            lambda cfg: (cfg.set("move_enabled", True), cfg.set("move_dir", str(target)))
        )
        win.open_settings()
        pump(app, 0.2)
        assert calls == [], "只改移动目录不该重扫曲库（原来每次都整库重扫一遍）"
        assert win.cfg.get("move_dir") == str(target), "设置本身仍然要存下来"

        # ② 加了音乐目录 -> 必须重扫
        _FakeSettings.apply = staticmethod(
            lambda cfg: cfg.set("music_dirs", cfg.entries("music") + [{"path": str(extra), "enabled": True}])
        )
        win.open_settings()
        assert calls == [1], "目录清单变了必须重扫，否则新目录里的歌永远进不来"

        # ③ 只是取消勾选一个目录 -> 也算清单变了
        _FakeSettings.apply = staticmethod(
            lambda cfg: [cfg.set_enabled("music", str(extra), False)]
        )
        win.open_settings()
        assert calls == [1, 1], "勾选状态变了也要重扫（被取消的目录里的曲目要下线）"
    finally:
        win.close()


def test_saving_settings_writes_nothing_to_the_status_bar(app, tmp_path, monkeypatch):
    """保存设置不往左下角那行回执里写东西 —— 连一个空串也不写。

    用户的原话：保存移动路径本身就是一个正常的修改，理论上不用写任何 message 到
    左下角 status 状态栏下，就算是写空字符串也意义不大。
    原来 `_apply_settings()` 里换语言那一步会无条件走 `_refresh_status()`（写一次空串），
    状态栏那一行就被"动"了一下：显隐判断、`_schedule_fit()` 的对比模式重算都跟着跑（T51）。
    """
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"))
    target = tmp_path / "media"
    target.mkdir()
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.save()

    win = open_window(app, cfg_path)
    try:
        win._refresh_status()          # 先回到"没有消息"的状态
        pump(app, 0.2)
        assert win.status_label.isHidden(), "没有消息时这一行必须是收起的"

        calls: list[str] = []
        win.set_status = lambda text, seconds=None: calls.append(text)   # 只关心有没有被写
        _FakeSettings.apply = staticmethod(
            lambda cfg: (cfg.set("move_enabled", True), cfg.set("move_dir", str(target)))
        )
        monkeypatch.setattr(main_window_module, "SettingsDialog", _FakeSettings)
        win.open_settings()
        pump(app, 0.2)
        assert calls == [], "只保存设置不该往状态栏写任何东西（含空串）"
        assert win.status_label.isHidden()
    finally:
        win.close()



class _FakeSettings:
    """替身设置窗口：`exec()` 里按 `apply` 回调改配置，然后当作"用户点了保存"。"""

    apply = staticmethod(lambda cfg: None)

    def __init__(self, cfg, parent=None, *, on_rescan=None, page: str = "",
                 favorites=None, **kwargs) -> None:
        self.cfg = cfg
        self.on_rescan = on_rescan      # 真的 SettingsDialog 多了这个参数（T77），替身要跟上
        self.page = page                # 同上：多了 `page`（从物化收藏跳「收藏目录」，T100）
        self.favorites = favorites      # 同上：`favorites` 只给窗口数收藏条数（T109）
        # 这次保存没动任何收藏 —— 回执据这三项决定说不说话
        self.unfavorited = (0, 0)
        self.kept_out_of_scope = (0, 0)
        self.dropped_dirs = 0
        self.fav_error = ""

    def exec(self):        # noqa: A003 - 跟 QDialog.exec 对齐
        type(self).apply(self.cfg)
        return QDialog.Accepted


def test_settings_initial_y_is_two_and_a_half_lines_higher():
    """设置窗口首次打开上移量：比 Qt 默认位置高两行半字（T143 用户要求再上半行）。"""
    from symmix.ui.settings_dialog import settings_initial_y

    assert settings_initial_y(300, 20) == 250          # 300 - 2.5*20
    assert settings_initial_y(300, 15) == 263          # 5*15//2 = 37
    assert settings_initial_y(5, 20) == -45
    assert settings_initial_y(5, 20, 0) == 0           # 顶边夹在屏幕可用区域内
    assert settings_initial_y(100, 20, 30) == 50


def test_settings_dialog_options(app, tmp_path):
    """「切换动画」第一项必须是新的「随机」，图片显示默认「适应」。"""
    cfg = Config(str(tmp_path / "config.json"))
    dialog = SettingsDialog(cfg)
    try:
        items = [dialog.transition.itemData(i) for i in range(dialog.transition.count())]
        assert items[0] == "random"
        assert dialog.transition.currentData() == cfg.get("image_transition") == "random"
        assert dialog.fit_combo.currentData() == "contain"
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_settings_labels_mark_the_default_option(app, tmp_path):
    """设置里默认值标在**选项**上，标签只说"这是什么"（T94）。

    用户原话："两个「默认」文字去掉 —— 播放模式：随机播放改为随机播放（默认）；
    可视化：B… 这项后面加（默认）后缀；另外「切换动画」改叫「切换模式」、
    「随机（每次不同）」改叫「随机切换（默认）」"。
    所以：标签上不许再有「默认播放模式 / 默认可视化」，默认那一项自己带「（默认）」。
    """
    from PySide6.QtWidgets import QLabel

    dialog = SettingsDialog(Config(str(tmp_path / "config.json")))
    try:
        modes = [dialog.mode_combo.itemText(i) for i in range(dialog.mode_combo.count())]
        assert "随机播放（默认）" in modes, f"默认播放模式没标出来：{modes}"
        assert sum(t.endswith("（默认）") for t in modes) == 1, "只许默认那一项带后缀"

        viz = [dialog.viz_combo.itemText(i) for i in range(dialog.viz_combo.count())]
        assert viz[1] == "B · 频谱柱（Winamp，默认）"
        assert "（默认）" not in viz[0]

        labels = [w.text() for w in dialog.findChildren(QLabel)]
        assert "播放模式" in labels and "可视化" in labels
        assert "默认播放模式" not in labels and "默认可视化" not in labels
        assert "切换模式" in labels and "切换动画" not in labels
        assert dialog.transition.itemText(0) == "随机切换（默认）"
    finally:
        dialog.deleteLater()
        app.processEvents()



    """设置窗口里"目录不存在"只是标个 ⚠，**不许**替用户把条目删掉（T60）。

    旧行为：一打开设置就把连不上的目录从 config.json 里抹掉（`prune_missing()`），
    用户取消了对话框也回不来 —— 拔了移动硬盘的人下次得重新添加整棵目录树。
    现在清单原样留着（`DirListEditor.reload()` 给不存在的那行标 ⚠ 并在下面说明），
    删除只能由用户选中后点「移除所选」。
    """
    exists = tmp_path / "music"
    exists.mkdir()
    gone = str(tmp_path / "deleted")
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(exists), "enabled": True},
                           {"path": gone, "enabled": True}])
    cfg.save()

    dialog = SettingsDialog(Config(cfg_path))
    try:
        assert dialog.cfg.paths("music") == [str(exists), gone], "清单必须原样保留"
        assert "目录不存在" in dialog.music_editor._list.item(1).text()
        assert "清单先保留" in dialog.music_editor._hint.text(), \
            "得在设置里说清楚'清单还在，不要了就手动移除'"
        dialog.reject()
        assert Config(cfg_path).paths("music") == [str(exists), gone], \
            "取消对话框更不能把目录弄丢"
    finally:
        dialog.deleteLater()
        app.processEvents()


# --------------------------------------------------------------- 上次状态
def test_restores_last_track_position_and_image(app, tmp_path):
    music = tmp_path / "music"
    images = tmp_path / "img"
    make_wav(str(music / "a.wav"), 12.0)
    make_wav(str(music / "b.wav"), 12.0)
    make_png(str(images / "1.png"))
    make_png(str(images / "2.png"))

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.set("last_track", str(music / "b.wav"))
    cfg.set("last_position", 5.0)
    cfg.set("last_image", str(images / "2.png"))
    cfg.set("volume", 0.0)
    cfg.save()

    win = open_window(app, cfg_path)
    try:
        assert win.playlist.current is not None
        assert win.playlist.current.path == str(music / "b.wav")
        assert win.title_label.text() == "b"
        assert wait_until(app, lambda: win.engine.is_loaded)
        assert win.engine.position == pytest.approx(5.0, abs=0.3)
        # T68：重开程序就接着放，不用再点一次播放（用户点名要的）
        assert wait_until(app, lambda: win.engine.is_playing), \
            "启动恢复后应该自动从断点处继续播放"
        assert "接着上次的位置继续播放" in win.status_label.text(), \
            "得告诉用户是从断点接着放的"
        assert win.slideshow.current_path == str(images / "2.png")
    finally:
        win.close()


def test_restore_without_a_saved_position_plays_from_the_head(app, tmp_path):
    """断点记不住（`last_position` 是 0 / 写坏）就从这首的**头部**自动播放。

    用户提的（T68）：只要上次在听某一首，重开程序就该听到声音 ——
    不记得放到第几秒没关系，从头开始也比"静悄悄地停在暂停状态"好。
    """
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"), 12.0)
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("last_track", str(music / "a.wav"))
    cfg.set("last_position", 0.0)
    cfg.set("volume", 0.0)
    cfg.save()

    win = open_window(app, cfg_path)
    try:
        assert wait_until(app, lambda: win.engine.is_loaded)
        assert wait_until(app, lambda: win.engine.is_playing), "从头也该自动播"
        assert win.engine.position == pytest.approx(0.0, abs=0.5)
    finally:
        win.close()


def test_restore_from_near_the_end_starts_over(app, tmp_path):
    """上次退出时停在末尾几秒 -> 这次从 0 开始，而不是"一打开就自动下一首"。

    症状：关窗口时正好听到最后一两秒，位置写进 last_position；下次启动恢复到这个位置，
    解码完立刻播完 —— 用户看到的是"刚打开程序，它就自己跳歌了"，还以为程序在乱跳。
    现在离结尾不到 `RESTORE_TAIL_GUARD` 秒就从头开始，并在状态栏说一句是重开了一遍。
    """
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"), 8.0)
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("last_track", str(music / "a.wav"))
    cfg.set("last_position", 7.5)          # 离 8 秒的结尾只剩 0.5 秒
    cfg.set("volume", 0.0)
    cfg.save()

    win = open_window(app, cfg_path)
    try:
        assert wait_until(app, lambda: win.engine.is_loaded)
        assert win.engine.position == pytest.approx(0.0, abs=0.2), \
            "停在结尾附近恢复时要从头开始"
        assert "从头" in win.status_label.text(), "得告诉用户为什么不是接着放"
    finally:
        win.close()


def test_restore_keeps_position_when_far_from_the_end(app, tmp_path):
    """离结尾还远就照常接着放（别把"从头开始"做成无条件的）。"""
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"), 20.0)
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("last_track", str(music / "a.wav"))
    cfg.set("last_position", 6.0)
    cfg.set("volume", 0.0)
    cfg.save()

    win = open_window(app, cfg_path)
    try:
        assert wait_until(app, lambda: win.engine.is_loaded)
        assert win.engine.position == pytest.approx(6.0, abs=0.3)
        assert "从头" not in win.status_label.text()
    finally:
        win.close()


def test_state_saved_on_close_and_restored_next_launch(app, tmp_path):
    music = tmp_path / "music"
    images = tmp_path / "img"
    make_wav(str(music / "a.wav"), 6.0)
    make_wav(str(music / "b.wav"), 6.0)
    make_png(str(images / "1.png"))

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()

    win = open_window(app, cfg_path)
    index = win.playlist.index_of(str(music / "b.wav"))
    win.play_index(index)
    assert wait_until(app, lambda: win.engine.is_playing)
    pump(app, 1.2)
    win.close()

    saved = Config(cfg_path)
    assert saved.get("last_track") == str(music / "b.wav")
    assert float(saved.get("last_position")) > 0.3
    assert saved.get("last_image") == str(images / "1.png")

    again = open_window(app, cfg_path)
    try:
        assert again.playlist.current.path == str(music / "b.wav")
        assert wait_until(app, lambda: again.engine.is_loaded)
        assert again.engine.position == pytest.approx(
            float(saved.get("last_position")), abs=0.3
        )
    finally:
        again.close()


def test_missing_last_track_falls_back_gracefully(app, tmp_path):
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"))
    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("last_track", str(music / "gone.wav"))
    cfg.set("last_position", 30.0)
    cfg.save()

    win = open_window(app, cfg_path)
    try:
        assert len(win.playlist.tracks) == 1
        assert win.playlist.current is None
        assert "上次播放的曲目已经不在了" in win.status_label.text()
    finally:
        win.close()
