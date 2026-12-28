"""设置窗口「恢复默认」的测试：一键回到出厂值，但**不动**用户的目录清单。

覆盖的需求：
* 点一下把所有**选项**改回 `config.DEFAULTS`（主题 / 配色 / 播放模式 / 间隔 / 缓存 …）；
* 只是改控件，**不落盘**：还要点「保存」才生效（以免"想先看看默认长什么样"的人被清配置）；
* **音乐 / 图片目录清单一个都不动** —— 那是用户一首首加进来的资料，不是"设置值"；
* 恢复完要有一句话讲清"按了什么 / 还要点保存 / 什么没被碰"，否则用户只能猜；
* 确认框选「否」-> 什么都不改（别把按钮做成"一点就回不去"）；
* 恢复之后点「取消」-> 配置原样保留（和改其它项一致）。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from symmix.config import DEFAULTS, Config  # noqa: E402
from symmix.ui import settings_dialog as settings_module  # noqa: E402
from symmix.ui.settings_dialog import SettingsDialog  # noqa: E402

# 故意配一套"跟默认都不一样"的值：只要有一项没被恢复，断言就会炸
CUSTOM = {
    "move_enabled": True,
    "image_interval": 42.0,
    "image_transition": "fade",
    "image_fit": "cover",
    "image_cache": 24,
    "image_prefetch": 0,
    "play_mode": "repeat_all",
    "viz_mode": "scope",        # 默认是 B 频谱，故意配成 A 示波器，恢复默认才看得出来
    "viz_color_wave": "amber",
    "viz_color_bar": "sky",
    "ui_accent": "amber",
    "ui_theme": "light",
    "compare_rows": 3,
    "status_seconds": 45.0,     # 范围 6~60（0 = 常驻已取消，T68），必须和默认 8 不同
    "max_track_minutes": 90,    # 范围 60~600，必须和默认 180 不同（且在下限之上）
    "max_track_memory_mb": 512,
    "lyrics_script": "traditional",   # T135：默认 simplified
}


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


@pytest.fixture()
def cfg_path(app, tmp_path):
    music = tmp_path / "music"
    images = tmp_path / "img"
    move = tmp_path / "move"
    fav_music = tmp_path / "fav music"
    fav_image = tmp_path / "fav image"
    lyrics_root = tmp_path / "my lyrics"
    lyrics_ref = tmp_path / "ref lyrics"
    for folder in (music, images, move, fav_music, fav_image, lyrics_root, lyrics_ref):
        folder.mkdir()
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": False}])
    cfg.set("move_dir", str(move))
    cfg.set("favorites_music_dir", str(fav_music))
    cfg.set("favorites_image_dir", str(fav_image))
    cfg.set("lyrics_root", str(lyrics_root))
    cfg.set("lyrics_ref_root", str(lyrics_ref))
    for key, value in CUSTOM.items():
        cfg.set(key, value)
    cfg.save()
    return str(tmp_path / "config.json")


def widget_values(dialog: SettingsDialog) -> dict:
    """把对话框里各控件当前的取值抓成一份字典（和 CUSTOM 的键对齐）。"""
    return {
        "move_enabled": dialog.move_options.check.isChecked(),
        "image_interval": float(dialog.interval.value()),
        "image_transition": dialog.transition.currentData(),
        "image_fit": dialog.fit_combo.currentData(),
        "image_cache": int(dialog.cache_spin.value()),
        "image_prefetch": int(dialog.prefetch_combo.currentData()),
        "play_mode": dialog.mode_combo.currentData(),
        "viz_mode": dialog.viz_combo.currentData(),
        "viz_color_wave": dialog.color_wave.currentData(),
        "viz_color_bar": dialog.color_bar.currentData(),
        "ui_accent": dialog.color_accent.currentData(),
        "ui_theme": dialog.theme_combo.currentData(),
        "compare_rows": int(dialog.rows_spin.value()),
        "status_seconds": float(dialog.status_spin.value()),
        "max_track_minutes": int(dialog.long_spin.value()),
        "max_track_memory_mb": int(dialog.mem_spin.value()),
        "lyrics_script": dialog.lyrics_script.currentData(),
    }


# --------------------------------------------------------------- 恢复默认
def test_reset_restores_every_option(app, cfg_path):
    """所有选项（不只是看得见的那几个）都要回到 DEFAULTS。"""
    dialog = SettingsDialog(Config(cfg_path))
    try:
        assert widget_values(dialog) == CUSTOM, "前提：先确认对话框确实载入了自定义值"
        assert dialog.reset_to_defaults(confirm=False) is True
        for key, value in widget_values(dialog).items():
            expected = DEFAULTS[key]
            assert value == expected, f"{key} 没回到默认值：{value!r} != {expected!r}"
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_reset_does_not_touch_the_directory_lists(app, cfg_path):
    """目录清单不是"设置值"：恢复默认顺手清空音乐库，是没人敢再点的按钮。"""
    cfg = Config(cfg_path)
    music = cfg.paths("music")
    images = cfg.entries("image")
    assert music, "前提：目录清单本来就不是空的"
    dialog = SettingsDialog(cfg)
    try:
        dialog.reset_to_defaults(confirm=False)
        assert dialog.cfg.paths("music") == music
        assert dialog.cfg.entries("image") == images
        dialog._save()
        dialog.cfg.save()
        assert Config(cfg_path).paths("music") == music
        assert Config(cfg_path).entries("image") == images
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_reset_keeps_every_directory_path(app, cfg_path):
    """恢复默认只改选项：移动目录、收藏目录、歌词目录 / 参考歌词目录一个都不许清空。

    用户实测：点一次「恢复默认」，收藏音乐目录 / 收藏图片目录就变空了 ——
    目录路径是用户选过的资料，和数字 / 颜色 / 开关不是一类东西。
    """
    cfg = Config(cfg_path)
    before = {
        "move_dir": cfg.get("move_dir"),
        "favorites_music_dir": cfg.get("favorites_music_dir"),
        "favorites_image_dir": cfg.get("favorites_image_dir"),
        "lyrics_root": cfg.get("lyrics_root"),
        "lyrics_ref_root": cfg.get("lyrics_ref_root"),
    }
    assert all(before.values()), "前提：这些目录本来都配过"
    dialog = SettingsDialog(cfg)
    try:
        dialog.reset_to_defaults(confirm=False)
        assert dialog.move_options.target() == before["move_dir"]
        assert dialog.fav_options.music_edit.text() == before["favorites_music_dir"]
        assert dialog.fav_options.image_edit.text() == before["favorites_image_dir"]
        assert dialog.lyrics_root.text() == before["lyrics_root"]
        assert dialog.lyrics_ref_root.text() == before["lyrics_ref_root"]
        dialog._save()
        dialog.cfg.save()
        saved = Config(cfg_path)
        for key, value in before.items():
            assert saved.get(key) == value, f"{key} 被恢复默认清掉了"
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_reset_only_changes_widgets_until_saved(app, cfg_path):
    """恢复默认不落盘：点「保存」之前 config.json 里还是用户原来的值。

    注意 `_save()` 只把值写进内存里的 cfg 并 accept，真正落盘由 `open_settings()` 做
    （`dialog.exec()` 返回 Accepted 之后才 `cfg.save()`），所以这里跟着走一遍。
    """
    dialog = SettingsDialog(Config(cfg_path))
    try:
        dialog.reset_to_defaults(confirm=False)
        assert Config(cfg_path).get("ui_theme") == "light", "还没保存就写盘 = 太凶了"
        assert dialog.cfg.get("ui_theme") == "light"
        dialog._save()
        dialog.cfg.save()
        assert Config(cfg_path).get("ui_theme") == DEFAULTS["ui_theme"]
        assert Config(cfg_path).get("compare_rows") == DEFAULTS["compare_rows"]
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_reset_hint_says_what_happened(app, cfg_path):
    """三个信息缺一不可：已经恢复了 / 还要点保存 / 目录路径没动。"""
    dialog = SettingsDialog(Config(cfg_path))
    try:
        assert dialog.reset_hint.isHidden(), "没点之前不该显示这句话"
        dialog.reset_to_defaults(confirm=False)
        assert not dialog.reset_hint.isHidden()
        text = dialog.reset_hint.text()
        assert "默认" in text and "保存" in text and "目录" in text, text
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_reset_can_be_cancelled_at_the_confirmation(app, cfg_path, monkeypatch):
    """确认框选「否」-> 一个控件都不改（`confirm=False` 是给测试用的短路）。"""
    dialog = SettingsDialog(Config(cfg_path))
    try:
        monkeypatch.setattr(settings_module, "headless", lambda: False)
        monkeypatch.setattr(
            settings_module.QMessageBox, "question",
            staticmethod(lambda *a, **k: QMessageBox.No),
        )
        assert dialog.reset_to_defaults() is False
        assert widget_values(dialog) == CUSTOM, "选「否」却偷偷改了值"
        assert dialog.reset_hint.isHidden()
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_cancel_after_reset_keeps_the_old_config(app, cfg_path):
    """恢复默认后点「取消」-> 配置原样保留（和改其它项的行为一致）。"""
    dialog = SettingsDialog(Config(cfg_path))
    try:
        dialog.reset_to_defaults(confirm=False)
        dialog.reject()
        assert Config(cfg_path).get("ui_theme") == "light"
        assert Config(cfg_path).get("image_interval") == 42.0
    finally:
        dialog.deleteLater()
        app.processEvents()
