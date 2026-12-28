"""「这是纯音乐」按钮 + 识别耗时 / 剩余时间的整窗链路测试（T128）。

在防什么：

1. 用户点「这是纯音乐」时，这首歌正在跑的本机识别、排队项、联网查询、开唱后倒计时
   必须一起停掉；迟到的进度 / 结果不许把纯音乐标记又覆盖回歌词；
2. 标记落进对照表（`engine=user`）之后，重启程序也不会再自动分析这首歌；
3. 标错了能用「撤销「纯音乐」标记」回来，回来之后等待 / 自动识别照旧；
4. 用户手动点「这是纯音乐」永远立即生效：即使当前是手改副本，也要清掉歌词并标成纯音乐
   （自动判定仍然不删手改歌词）；
5. 面板上的进度条旁显示「已用 / 预计还需」，状态行汇总也带剩余时间。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import lyrics as lrc  # noqa: E402
from symmix import lyrics_store as lyr_store  # noqa: E402
from symmix import lyrics_timing as lt  # noqa: E402
from symmix.lyrics import LyricLine  # noqa: E402
from symmix.ui import lyrics_status as lyric_status  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.playlist import Track  # noqa: E402
from symmix.ui import main_window as mw_module  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

app = QApplication.instance() or QApplication([])


@pytest.fixture()
def window(tmp_path, monkeypatch):
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    monkeypatch.setattr(mw_module.asr, "ready", lambda: False)
    monkeypatch.setattr(mw_module, "headless", lambda: True)
    win = MainWindow(cfg)
    yield win
    win.close()
    win.deleteLater()


def make_track(tmp_path, name: str = "song.mp3") -> tuple[Track, str]:
    audio = tmp_path / name
    audio.write_bytes(b"ID3" + b"0" * 64)
    return Track(path=str(audio), title=os.path.splitext(name)[0]), str(audio)


class FakeJob:
    def __init__(self, path: str) -> None:
        self.path = path
        self.interrupted = False

    def isRunning(self) -> bool:              # noqa: N802 - 模拟 QThread
        return True

    def requestInterruption(self) -> None:    # noqa: N802
        self.interrupted = True


def test_file_menu_no_longer_has_lyrics_actions(window):
    """用户点名删掉「文件」菜单里那三条歌词动作（卡片上已有按钮）。"""
    texts = [act.text() for act in window.findChildren(mw_module.QAction)]
    for gone in (
        "标记为纯音乐（当前歌曲）",
        "撤销「纯音乐」标记（当前歌曲）",
        "重新生成歌词（当前歌曲）",
    ):
        assert gone not in texts
    # 底层动作仍在（歌词卡片按钮 / 状态行补救路径还要用）
    assert hasattr(window, "mark_instrumental_manual")
    assert hasattr(window, "clear_instrumental_mark")
    assert hasattr(window, "regenerate_lyrics")


def test_mark_instrumental_cancels_all_work_and_ignores_late_results(window, tmp_path, monkeypatch):
    """点「这是纯音乐」：本机任务 / 排队 / 联网 / 倒计时一起停；迟到结果一律忽略。"""
    track, audio = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text("[00:01.00]旁边歌词\n", encoding="utf-8")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    key = window._lyrics_key(audio)
    mirror = window.lyrics.write_text(
        audio, "[00:01.00]误判的词\n", state=lyr_store.STATE_GENERATED
    )
    assert mirror and os.path.isfile(mirror)

    job = FakeJob(audio)
    online = FakeJob(audio)
    window._lyrics_jobs[key] = job
    window._lyrics_job = job
    window._online_jobs[key] = online
    window._online_candidates[key] = {"title": "x"}
    window._lyrics_queue = [(audio, False)]
    window._lyrics_progress_by_path[key] = 55
    window._lyrics_timing[key] = lt.ProgressTiming(now=0)
    window._lyrics_wait_key = key
    window._lyrics_wait_path = audio
    window.lyrics_panel.set_progress(55)

    assert window.mark_instrumental_manual() is True
    assert job.interrupted is True and online.interrupted is True
    assert key not in window._lyrics_jobs and key not in window._online_jobs
    assert window._lyrics_queue == []
    assert key not in window._lyrics_progress_by_path
    assert key not in window._lyrics_timing
    assert window._lyrics_wait_key == ""
    assert key not in window._online_candidates
    assert key in window._lyrics_cancelled, "迟到信号必须按 key 忽略"
    assert window.lyrics.state(audio) == lyr_store.STATE_INSTRUMENTAL
    assert window.lyrics.entry(audio)["engine"] == "user"
    assert not os.path.exists(mirror), "判成纯音乐后镜像歌词要删掉"
    assert os.path.isfile(tmp_path / "song.lrc"), "用户音乐目录里的 .lrc 一个字节都不动"
    assert window.lyrics_panel.state() == "instrumental"
    assert window.lyrics_panel.progress() == -1
    assert window.lyrics_panel.btn_instrumental.isEnabled() is False
    assert "已标记为纯音乐" in window.status_label.text()

    # 迟到的本机进度 / 结果 / 联网结果：都不许把纯音乐标记改回歌词
    window._lyrics_progress(88, audio)
    window._lyrics_job_done({
        "path": audio, "ok": True, "force": False, "ratio": 0.8,
        "segments": [(1.0, "迟到的歌词")],
    })
    window._online_job_done({"path": audio, "ok": True})
    assert window.lyrics.state(audio) == lyr_store.STATE_INSTRUMENTAL
    assert window.lyrics.lrc_path(audio) == ""
    assert key not in window._lyrics_progress_by_path
    # `_load_lyrics` 也不许把旁边的 .lrc 重新收进来
    assert window._load_lyrics(audio, force=True) is None
    assert window.lyrics.state(audio) == lyr_store.STATE_INSTRUMENTAL

    started = []
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append("local"))
    monkeypatch.setattr(window, "_start_online_lyrics_job", lambda *a, **k: started.append("online"))
    window._maybe_auto_lyrics(audio, None, False)
    assert started == [], "标成纯音乐之后不许再自动起任何识别"


def test_mark_instrumental_blocks_reanalysis_after_restart(tmp_path, monkeypatch):
    """标记写进对照表：重开程序（同一份 config.json）也不会再自动分析这首歌。"""
    monkeypatch.setattr(mw_module.asr, "ready", lambda: False)
    monkeypatch.setattr(mw_module, "headless", lambda: True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    track, audio = make_track(tmp_path)

    first = MainWindow(cfg)
    try:
        first.playlist.set_tracks([track])
        first.playlist.current_index = 0
        assert first.mark_instrumental_manual() is True
    finally:
        first.close()
        first.deleteLater()

    again = MainWindow(Config(str(tmp_path / "config.json")))
    try:
        again.playlist.set_tracks([track])
        again.playlist.current_index = 0
        again._sync_lyrics()
        assert again.lyrics.state(audio) == lyr_store.STATE_INSTRUMENTAL
        assert again.lyrics_panel.state() == "instrumental"
        assert again.lyrics_panel.btn_instrumental.isEnabled() is False
        assert again._lyrics_wait_key == ""
        started = []
        monkeypatch.setattr(again, "_start_lyrics_job", lambda *a, **k: started.append("local"))
        monkeypatch.setattr(again, "_start_online_lyrics_job", lambda *a, **k: started.append("online"))
        again._maybe_auto_lyrics(audio, None, False)
        assert started == []
    finally:
        again.close()
        again.deleteLater()


def test_undo_instrumental_mark_restores_waiting_and_analysis(window, tmp_path, monkeypatch):
    """标错了能撤销：记录清掉、面板回到没词、自动识别等待重新挂上。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    key = window._lyrics_key(audio)
    assert window._lyrics_wait_key == key
    assert window.mark_instrumental_manual() is True
    assert window.lyrics_panel.btn_instrumental.isEnabled() is False

    assert window.clear_instrumental_mark() is True
    assert window.lyrics.entry(audio) is None
    assert window.lyrics_panel.state() == "empty"
    assert window.lyrics_panel.btn_instrumental.isEnabled() is True
    assert window._lyrics_wait_key == key, "撤销之后没词的歌要重新进入开唱后等待"
    assert "已撤销" in window.status_label.text()

    started = []
    monkeypatch.setattr(mw_module.asr, "ready", lambda: True)
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append(a[0]))
    window._maybe_auto_lyrics(audio, None, False)
    assert started == [audio]


def test_mark_instrumental_manual_overrides_hand_edited_lyrics(window, tmp_path):
    """用户手动点「这是纯音乐」必须永远立即生效（T136 续）。

    现场：先在线拿词、再「繁简体转换」/手改副本，然后点「这是纯音乐」完全没反应；
    恢复原来歌词之后按钮才生效。用户主动点下这颗按钮就是明确结论，不能因为当前
    生效的是 `.edited.lrc` 就拒绝 —— 手改副本和原版一起清掉，记录写成纯音乐。
    """
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    original = window.lyrics.write_text(
        audio, "[00:01.00]原词\n", state=lyr_store.STATE_GENERATED
    )
    edited = window.lyrics.write_edit_text(
        audio, "[00:01.00]用户改过的词\n", state=lyr_store.STATE_GENERATED
    )
    assert original and os.path.isfile(original)
    assert edited and os.path.isfile(edited)
    assert window.mark_instrumental_manual() is True
    assert window.lyrics.state(audio) == lyr_store.STATE_INSTRUMENTAL
    assert window.lyrics.entry(audio)["engine"] == "user"
    assert not os.path.exists(edited), "手改副本也要跟着清掉"
    assert not os.path.exists(original), "原版歌词也不能留在歌词目录里"
    assert window.lyrics_panel.state() == "instrumental"
    assert window.lyrics_panel.has_lyrics() is False
    assert "已标记为纯音乐" in window.status_label.text()


def test_panel_button_click_marks_current_song(window, tmp_path):
    """面板底部那颗「这是纯音乐」真的接到主窗口（不是只发个空信号）。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window.lyrics_panel.isHidden() is False
    window.lyrics_panel.btn_instrumental.click()
    assert window.lyrics.state(audio) == lyr_store.STATE_INSTRUMENTAL
    assert window.lyrics_panel.state() == "instrumental"


def test_progress_shows_elapsed_and_remaining_in_panel_and_status(
    window, tmp_path, monkeypatch
):
    """进度条旁和状态行都要有「已用 + 预计还需」；每秒刷新时秒数继续走。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    key = window._lyrics_key(audio)
    clock = {"now": 100.0}
    monkeypatch.setattr(lt.time, "monotonic", lambda: clock["now"])
    timing = lt.ProgressTiming(now=0.0).sample(50, now=100.0)
    window._lyrics_timing[key] = timing
    window._lyrics_jobs[key] = FakeJob(audio)
    window._lyrics_progress_by_path[key] = 50

    window._lyrics_progress(50, audio)
    assert window.lyrics_panel.progress_elapsed() == "1:40"
    assert window.lyrics_panel.progress_remaining() == "2 分钟"
    full, _short, _narrow = window.lyrics_panel._progress_texts()
    assert "已用 1:40" in full and "预计还需约 2 分钟" in full
    assert "预计还需约 2 分钟" in window.status_label.text()
    assert "剩约 2 分钟" in window._lyrics_status_summary()

    # 百分比没变、过了一秒：定时刷新也要让「已用」走起来
    clock["now"] = 105.0
    window._lyrics_timing_tick()
    assert window.lyrics_panel.progress_elapsed() == "1:45"


def test_embedded_instrumental_notice_marks_instrumental_and_pure_music_icon(
    window, tmp_path, monkeypatch
):
    """内嵌歌词只有「歌名 - 歌手」+「此歌曲为纯音乐请欣赏」→ 纯音乐，不是歌词（T128 续）。

    用户实测《示例歌曲N（吉他曲）》：1~3 秒内就"分析"完了，其实根本没跑
    识别 —— 是内嵌的两行被当成歌词显示，面板写着声明、行尾还亮着歌词图标。现在要记成
    `state=instrumental`、镜像删掉，行尾换成纯音乐图标。
    """
    track, audio = make_track(tmp_path, "示例歌曲N（吉他曲）.mp3")
    embedded = lrc.Lyrics(
        lines=[
            LyricLine(0.56, "示例歌曲N（吉他曲） - 人物M"),
            LyricLine(0.70, "此歌曲为纯音乐请欣赏"),
        ],
        timed=True,
        source="embedded",
    )
    monkeypatch.setattr(mw_module.lrc, "read_embedded", lambda path: embedded)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics(force=True)

    assert window.lyrics.state(audio) == lyr_store.STATE_INSTRUMENTAL
    assert window.lyrics.entry(audio)["engine"] == lyr_store.STATE_EMBEDDED
    assert window.lyrics.lrc_path(audio) == ""
    assert window.lyrics_panel.state() == "instrumental"
    assert window.lyrics_panel.has_lyrics() is False
    assert window._lyric_status_for(audio) == lyric_status.LYRIC_INSTRUMENTAL
    assert window._load_lyrics(audio, force=True) is None
    # 之后再点「重新生成」时，那句声明也不该被当成「歌曲自带的歌词」选项
    choices = [kind for kind, _payload in window._available_regenerate_choices(audio)]
    assert "builtin" not in choices


def test_instrumental_allows_regenerate_but_blocks_manual_edit(window, tmp_path, monkeypatch):
    """纯音乐只允许「重新生成」，不许「编辑歌词」（T128 续 / T168）。

    用户实测《歌曲O》：联网拿到词后误点「这是纯音乐」，两颗按钮全灰、回不去 →
    所以「重新生成」必须保持可点；但反过来，已经认定是纯音乐（本机分析 / 手动标记 /
    联网结果）再用「编辑歌词」手填一份词就是自相矛盾 —— 用户实测一首钢琴曲标成
    纯音乐后「编辑歌词」还亮着。现在它置灰，强行调用 `edit_lyrics()` 也直接拒绝、
    不弹框、不改记录。
    """
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    assert window.mark_instrumental_manual() is True
    assert window.lyrics_panel.state() == "instrumental"
    assert window.lyrics_panel.btn_instrumental.isEnabled() is False
    assert window.lyrics_panel.btn_regen.isEnabled() is True
    assert window.lyrics_panel.btn_edit.isEnabled() is False, "纯音乐不许编辑歌词（T168）"

    # 点「编辑歌词」：无论面板还是底层入口都拒绝，不弹框、不改记录、不写文件
    opened = []
    monkeypatch.setattr(
        mw_module, "LyricsEditDialog",
        type("FakeDialog", (), {"__init__": lambda self, *a, **k: opened.append(1)}),
    )
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    assert window.edit_lyrics() is False
    assert opened == [], "纯音乐不许打开编辑歌词的对话框（T168）"
    assert window.lyrics.state(audio) == lyr_store.STATE_INSTRUMENTAL
    assert window.lyrics_panel.has_lyrics() is False
    assert "纯音乐" in window.status_label.text()
    assert "不能编辑歌词" in window.status_label.text()

    # 联网查到的纯音乐结果（engine=online）同样锁死「编辑歌词」
    window.lyrics.mark_instrumental(audio, engine="online")
    window._sync_lyrics(force=True)
    assert window.lyrics_panel.state() == "instrumental"
    assert window.lyrics_panel.btn_edit.isEnabled() is False, "网上查到的纯音乐也不许编辑歌词"
    assert window.edit_lyrics() is False

    # 点「重新生成」：先撤掉纯音乐标记，再按正常路径起识别（恢复无头环境，不许弹来源选择框）
    monkeypatch.setattr(mw_module, "headless", lambda: True)
    started = []
    monkeypatch.setattr(mw_module.asr, "ready", lambda: True)
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append(a[0]))
    assert window.regenerate_lyrics() is True
    assert started == [audio]
    assert window.lyrics.state(audio) != lyr_store.STATE_INSTRUMENTAL
    assert window.lyrics_panel.state() == "empty", "点了重新生成后纯音乐那句结论要当场撤掉（T138）"


# --------------------------------------------------------------- 右键批量标记
def test_context_menu_offers_batch_instrumental_only_when_lyrics_enabled(window, tmp_path):
    """右键的「将所选 N 首标记为纯音乐…」只在多选且歌词功能开着时出现。"""
    a, pa = make_track(tmp_path, "a.mp3")
    b, pb = make_track(tmp_path, "b.mp3")
    window.playlist.set_tracks([a, b])

    window.cfg.set("lyrics_enabled", False)
    menu = window.track_context_menu([pa, pb], [0, 1])
    labels = [act.text() for act in menu.actions() if act.text()]
    assert "将所选 2 首标记为纯音乐…" not in labels

    window.cfg.set("lyrics_enabled", True)
    menu = window.track_context_menu([pa, pb], [0, 1])
    labels = [act.text() for act in menu.actions() if act.text()]
    assert "将所选 2 首标记为纯音乐…" in labels
    assert "删除所选 2 首…" in labels


def test_batch_mark_instrumental_skips_marked_and_cleans_manual_lyrics(
    window, tmp_path, monkeypatch
):
    """批量标记：已标记的跳过计数；其余清掉镜像 + 手改副本，但不碰音频和旁边的 .lrc。"""
    a, pa = make_track(tmp_path, "a.mp3")
    b, pb = make_track(tmp_path, "b.mp3")
    c, pc = make_track(tmp_path, "c.mp3")
    window.playlist.set_tracks([a, b, c])
    sidecar = tmp_path / "a.lrc"
    sidecar.write_text("[00:01.00]旁边的歌词\n", encoding="utf-8")
    original = window.lyrics.write_text(
        pa, "[00:01.00]原版镜像\n", state=lyr_store.STATE_GENERATED
    )
    edited = window.lyrics.write_edit_text(
        pa, "[00:01.00]手改副本\n", state=lyr_store.STATE_GENERATED
    )
    mirror_b = window.lyrics.write_text(
        pb, "[00:01.00]b 的镜像\n", state=lyr_store.STATE_GENERATED
    )
    assert original and edited and mirror_b
    assert window.lyrics.mark_instrumental(pb, engine="user") is True
    assert not os.path.exists(mirror_b), "前提：b 已经是纯音乐、镜像已删"

    key_c = window._lyrics_key(pc)
    job = FakeJob(pc)
    window._lyrics_jobs[key_c] = job
    window._lyrics_queue = [(pc, False)]
    saves = []
    original_save = window.lyrics.save

    def counting_save():
        saves.append(1)
        return original_save()

    monkeypatch.setattr(window.lyrics, "save", counting_save)

    assert window.mark_selected_instrumental([0, 1, 2], confirm=False) is True

    for path in (pa, pb, pc):
        assert window.lyrics.state(path) == lyr_store.STATE_INSTRUMENTAL
        assert window.lyrics.entry(path)["engine"] == "user"
    assert not os.path.exists(original), "原版镜像歌词要删掉"
    assert not os.path.exists(edited), "手改副本也要一起删掉"
    assert os.path.isfile(sidecar), "音乐目录里旁边的 .lrc 一个字节都不动"
    assert os.path.isfile(pa) and os.path.isfile(pb) and os.path.isfile(pc)
    assert job.interrupted is True
    assert key_c not in window._lyrics_jobs
    assert window._lyrics_queue == []
    assert window._lyric_status_for(pa) == lyric_status.LYRIC_INSTRUMENTAL
    assert window._lyric_status_for(pc) == lyric_status.LYRIC_INSTRUMENTAL
    text = window.status_label.text()
    assert "已将 2 首歌曲标记为纯音乐" in text
    assert "另有 1 首原来就是" in text and "已跳过" in text
    reloaded = lyr_store.LyricsStore(window.lyrics.root)
    assert reloaded.state(pa) == lyr_store.STATE_INSTRUMENTAL, "批量标记必须落盘"
    assert len(saves) == 1, "批量标记只该写一次 index.json，不能每首都写一遍"


def test_batch_mark_instrumental_dialog_defaults_no_and_headless_never_prompts(
    window, tmp_path, monkeypatch
):
    """确认框默认「否」并写明手改副本会被删；无头环境不弹框、直接按确认执行。"""
    from PySide6.QtWidgets import QMessageBox

    a, pa = make_track(tmp_path, "a.mp3")
    b, pb = make_track(tmp_path, "b.mp3")
    window.playlist.set_tracks([a, b])
    seen = {}

    def fake_question(parent, title, text, buttons, default):
        seen.update(title=title, text=text, buttons=buttons, default=default)
        return QMessageBox.No

    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(mw_module.QMessageBox, "question", fake_question)
    assert window.mark_selected_instrumental([0, 1]) is False
    assert seen["default"] == QMessageBox.No
    assert "手动改过的副本" in seen["text"] and "会被删除" in seen["text"]
    assert window.lyrics.state(pa) != lyr_store.STATE_INSTRUMENTAL
    assert window.lyrics.state(pb) != lyr_store.STATE_INSTRUMENTAL

    monkeypatch.setattr(mw_module, "headless", lambda: True)

    def boom(*args, **kwargs):
        raise AssertionError("无头环境不该弹模态确认框")

    monkeypatch.setattr(mw_module.QMessageBox, "question", boom)
    assert window.mark_selected_instrumental([0, 1], confirm=True) is True
    assert window.lyrics.state(pa) == lyr_store.STATE_INSTRUMENTAL
    assert window.lyrics.state(pb) == lyr_store.STATE_INSTRUMENTAL

