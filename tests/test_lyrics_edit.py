"""「编辑歌词」窗口与主窗口动作的回归测试（T120）。

在防什么：

1. 表格两列的**权限**：时间点必须只读（改错一个数字，整首歌词的时间轴就错位），
   歌词列必须可编辑；
2. 保存只写 `<程序目录>\\lyrics\\` 的镜像，**音乐目录一个字节都不动**，并打上
   `edited=True`（以后自动识别 / 换字形都不许覆盖它）；
3. 用户手改过的那份**不许被「重新生成」覆盖**；「重新生成」优先用歌曲自带的
   旁挂 / 内嵌歌词（人工校对过的通常比识别结果准）。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import lyrics as lrc  # noqa: E402
from symmix import lyrics_store as lyr_store  # noqa: E402
from symmix import theme  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.lyrics import Lyrics, LyricLine, parse_lrc  # noqa: E402
from symmix.playlist import Track  # noqa: E402
from symmix.ui import main_window as mw_module  # noqa: E402
from symmix.ui.lyrics_edit_dialog import LyricsEditDialog, format_time, parse_time  # noqa: E402

app = QApplication.instance() or QApplication([])


@pytest.fixture()
def window(tmp_path, monkeypatch):
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    monkeypatch.setattr(mw_module.asr, "ready", lambda: False)
    win = mw_module.MainWindow(cfg)
    yield win
    win.close()
    win.deleteLater()


def make_track(tmp_path, name: str = "song.mp3") -> tuple[Track, str]:
    audio = tmp_path / name
    audio.write_bytes(b"ID3" + b"0" * 64)
    return Track(path=str(audio), title=os.path.splitext(name)[0]), str(audio)


def test_dialog_time_column_is_read_only_and_gray():
    dialog = LyricsEditDialog(parse_lrc("[00:01.00]第一句\n[00:03.00]第二句\n"))
    try:
        assert dialog.table.columnCount() == 2
        assert dialog.table.rowCount() == 2
        stamp = dialog.table.item(0, 0)
        text = dialog.table.item(0, 1)
        assert not (stamp.flags() & Qt.ItemIsEditable), "时间点必须只读"
        assert text.flags() & Qt.ItemIsEditable, "歌词列必须能改"
        assert stamp.text() == "00:01.00"
        assert stamp.foreground().color().name() == QColor(theme.MUTED).name()
    finally:
        dialog.deleteLater()


def test_dialog_collects_edits_and_reports_a_bad_time():
    dialog = LyricsEditDialog(parse_lrc("[00:01.00]第一句\n"))
    try:
        dialog.table.item(0, 1).setText("改过的第一句")
        dialog.add_row()
        dialog.table.item(1, 1).setText("第二句")
        dialog.table.item(1, 0).setText("00:05.50")
        parsed = dialog.collect()
        assert parsed is not None
        assert [line.text for line in parsed.lines] == ["改过的第一句", "第二句"]
        assert parsed.lines[1].time == pytest.approx(5.5)

        dialog.table.item(0, 0).setText("不是时间")
        assert dialog.collect() is None
        assert "第 1 行" in dialog.error.text()
    finally:
        dialog.deleteLater()


def test_time_parsing_accepts_lrc_brackets_and_rejects_garbage():
    assert parse_time("[03:25.40]") == pytest.approx(205.4)
    assert parse_time("3:25") == pytest.approx(205.0)
    assert parse_time("00:61.00") is None
    assert format_time(205.4) == "03:25.40"
    assert format_time(59.999) == "01:00.00"


def test_dialog_shifts_the_whole_song_timeline_and_can_reset():
    """整首歌词偏早 / 偏晚时，按按钮只挪这首歌的时间轴；保存的是挪过的时间，重置可回原样。"""
    dialog = LyricsEditDialog(parse_lrc("[00:01.00]第一句\n[01:00.00]第二句\n"))
    try:
        dialog.btn_shift_late_1.click()
        dialog.btn_shift_late_h.click()
        assert dialog.table.item(0, 0).text() == "00:02.50"
        assert dialog.table.item(1, 0).text() == "01:01.50"
        assert "1.50" in dialog.shift_label.text()
        parsed = dialog.collect()
        assert parsed is not None
        assert parsed.lines[0].time == pytest.approx(2.5)
        assert parsed.lines[1].time == pytest.approx(61.5)

        dialog.btn_shift_early_1.click()
        assert dialog.table.item(0, 0).text() == "00:01.50"
        assert dialog.table.item(1, 0).text() == "01:00.50"

        dialog.btn_shift_early_h.click()
        dialog.btn_shift_early_h.click()
        dialog.btn_shift_early_h.click()
        assert dialog.table.item(0, 0).text() == "00:00.00", "提前到 0 秒为止，不出现负数时间"

        dialog.btn_shift_reset.click()
        assert dialog.table.item(0, 0).text() == "00:01.00"
        assert dialog.table.item(1, 0).text() == "01:00.00"
        assert dialog.shift_label.text() == "当前偏移：+0.00 秒"
    finally:
        dialog.deleteLater()


def test_dialog_timing_controls_are_disabled_for_plain_text():
    dialog = LyricsEditDialog(Lyrics(lines=[LyricLine(0.0, "没有时间轴")], timed=False))
    try:
        assert dialog.btn_shift_late_1.isEnabled() is False
        assert dialog.btn_shift_reset.isEnabled() is False
        assert "没有时间轴" in dialog.shift_label.text()
        dialog.shift_all(1.0)
        assert dialog.collect().lines[0].time == 0.0
    finally:
        dialog.deleteLater()


# ---------------------------------------------------------------- 主窗口动作
def test_edit_lyrics_writes_only_the_mirror_and_marks_it_edited(window, tmp_path, monkeypatch):
    """用户保存的改动进 `<程序目录>\\lyrics`，源目录那份 `.lrc` 一个字节都不动。"""
    track, audio = make_track(tmp_path)
    sidecar = tmp_path / "song.lrc"
    sidecar.write_text("[00:01.00]原来的词\n", encoding="utf-8")
    source_before = sidecar.read_bytes()
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()

    class FakeDialog:
        def __init__(self, lyrics, *, title="", parent=None):
            self._result = Lyrics(lines=[LyricLine(1.0, "自己改的词")], timed=True)

        def exec(self):
            return 1

        def result_lyrics(self):
            return self._result

    monkeypatch.setattr(mw_module, "LyricsEditDialog", FakeDialog)
    monkeypatch.setattr(mw_module, "headless", lambda: False)

    assert window.edit_lyrics() is True
    assert window.lyrics.entry(audio)["edited"] is True
    mirror = window.lyrics.lrc_path(audio)
    with open(mirror, encoding="utf-8-sig") as fh:
        assert "自己改的词" in fh.read()
    assert sidecar.read_bytes() == source_before, "音乐目录里的 .lrc 不许动"
    assert window.lyrics_panel.has_lyrics() is True
    assert "已保存" in window.status_label.text()


def test_edit_lyrics_refuses_when_the_song_has_no_lyrics_yet(window, tmp_path, monkeypatch):
    """T121：还没歌词时不许打开空表格（必须等识别完成后再编辑）。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    assert window.edit_lyrics() is False
    assert window.lyrics.entry(audio) is None
    assert "还没有歌词" in window.status_label.text()


def test_edit_lyrics_does_nothing_in_a_headless_environment(window, tmp_path, monkeypatch):
    """无头环境绝不弹模态框（不变量 8）：直接返回 False，一个文件都不写。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    monkeypatch.setattr(mw_module, "headless", lambda: True)
    assert window.edit_lyrics() is False
    assert window.lyrics.entry(audio) is None


def test_regenerate_prefers_the_song_own_lyrics_over_recognition(window, tmp_path, monkeypatch):
    """「重新生成」先找歌自带的歌词（旁挂 / 内嵌），找到就不白跑几分钟识别（T120）。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    embedded = Lyrics(lines=[LyricLine(2.0, "文件自带的一句")], timed=True)
    monkeypatch.setattr(mw_module.lrc, "read_embedded", lambda path: embedded)
    started = []
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append(1))

    assert window.regenerate_lyrics() is True
    assert started == [], "自带歌词已经够用，不该再起识别线程"
    assert window.lyrics.state(audio) == lyr_store.STATE_EMBEDDED
    assert "重新收集" in window.status_label.text()
    with open(window.lyrics.lrc_path(audio), encoding="utf-8-sig") as fh:
        assert "文件自带的一句" in fh.read()


def test_regenerate_clears_hand_edited_lyrics_after_source_is_confirmed(
    window, tmp_path, monkeypatch
):
    """T147：用户确认来源后，手改副本与旧记录/旧文件一并清空（不再被旧闸门挡住）。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._write_generated_lyrics(audio, [(1.0, "机器听的")])
    base = window.lyrics.lrc_path(audio)
    window.lyrics.write_edit_text(
        audio, "[00:02.00]自己改的词\n", state=lyr_store.STATE_GENERATED
    )
    edited = window.lyrics.lrc_path(audio)
    assert edited.endswith(".edited.lrc") and os.path.isfile(edited)
    assert window.lyrics.entry(audio)["edited"] is True
    monkeypatch.setattr(window, "_lyrics_ready", lambda *a, **k: True)
    started: list[tuple] = []
    monkeypatch.setattr(
        window, "_start_lyrics_job",
        lambda path, force=False, restart=False: started.append((path, force, restart)),
    )

    assert window.regenerate_lyrics() is True
    assert started == [(audio, True, True)]
    assert window.lyrics.entry(audio) is None, "旧记录（含 edited / base_rel）必须清掉"
    assert not os.path.exists(base), "原版歌词文件要清掉"
    assert not os.path.exists(edited), "手改副本也要一起清掉"
    assert window._lyrics_key(audio) in window._lyrics_regenerating
    assert window.lyrics_panel.has_lyrics() is False
    assert "正在重新生成" in window.status_label.text()


def test_edit_lyrics_writes_an_edited_copy_and_keeps_the_original(window, tmp_path, monkeypatch):
    """T121 续：手改内容写副本，程序生成的原版一字不动；「恢复原来歌词」切回原版。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._write_generated_lyrics(audio, [(1.0, "程序生成的原词")])
    base = window.lyrics.base_path(audio)
    assert "程序生成的原词" in open(base, encoding="utf-8-sig").read()

    class FakeDialog:
        def __init__(self, lyrics, *, title="", parent=None):
            self._result = Lyrics(lines=[LyricLine(1.0, "自己改的词")], timed=True)
            self.can_restore = None

        def set_can_restore(self, flag):
            self.can_restore = bool(flag)

        def exec(self):
            return 1

        def restore_requested(self):
            return False

        def result_lyrics(self):
            return self._result

    monkeypatch.setattr(mw_module, "LyricsEditDialog", FakeDialog)
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    assert window.edit_lyrics() is True
    current = window.lyrics.lrc_path(audio)
    assert current != base and current.endswith(".edited.lrc")
    assert "自己改的词" in open(current, encoding="utf-8-sig").read()
    assert "程序生成的原词" in open(base, encoding="utf-8-sig").read()
    assert window.lyrics.can_restore(audio) is True
    assert "你修改的副本" in window.lyrics_panel.source()

    class RestoreDialog:
        def __init__(self, lyrics, *, title="", parent=None):
            self.can_restore = None

        def set_can_restore(self, flag):
            self.can_restore = bool(flag)

        def exec(self):
            return 1

        def restore_requested(self):
            return True

        def result_lyrics(self):
            return None

    monkeypatch.setattr(mw_module, "LyricsEditDialog", RestoreDialog)
    assert window.edit_lyrics() is True
    assert window.lyrics.lrc_path(audio) == base
    assert window.lyrics.entry(audio)["edited"] is False
    assert "原词" in window.lyrics_panel.lyrics().plain_text()
    assert "已恢复原来的歌词" in window.status_label.text()
    assert os.path.isfile(current), "手改副本留着，不跟着恢复动作删除"


def test_edit_dialog_restore_button_only_works_with_an_original():
    dialog = LyricsEditDialog(parse_lrc("[00:01.00]第一句\n"))
    try:
        assert dialog.btn_restore.text() == "恢复原来歌词"
        assert dialog.btn_restore.isEnabled() is False
        dialog.set_can_restore(True)
        assert dialog.btn_restore.isEnabled() is True
        dialog.btn_restore.click()
        assert dialog.restore_requested() is True
    finally:
        dialog.deleteLater()
