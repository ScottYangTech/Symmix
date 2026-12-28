"""「重新生成歌词」先清空再重建的回归测试（T147）。

在防什么：

1. **确认来源后先清空程序侧旧歌词**：旧对照表记录（含 `edited=True` / `base_rel`）
   与镜像文件（原版 + `.edited.lrc` 手改副本）都要当场清掉，不能等新结果来了再覆盖；
2. **重建期间不许自动取词把旧旁挂顶回来**：`_load_lyrics()` 在 `_lyrics_regenerating`
   存在时返回空，开唱后自动识别倒计时也不挂；
3. **校验先于清空**：取消 / 现成来源已消失 / 组件没装好，旧歌词一个字都不动；
4. **旧联网任务迟到的结果不许污染新结果**；手动选联网绕过进程内搜索缓存；
5. **失败后释放抑制标记并恢复正常空歌逻辑**，同时本次运行内不再自动回落到联网。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import lyrics_online as lo  # noqa: E402
from symmix import lyrics_store as lyr_store  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.playlist import Track  # noqa: E402
from symmix.ui import main_window as mw_module  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.lyrics_job import OnlineLyricsJob  # noqa: E402

app = QApplication.instance() or QApplication([])


@pytest.fixture()
def window(tmp_path, monkeypatch):
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    monkeypatch.setattr(mw_module.asr, "ready", lambda: False)
    win = MainWindow(cfg)
    yield win
    win.close()
    win.deleteLater()


def make_track(tmp_path, name: str = "song.mp3") -> tuple[Track, str]:
    audio = tmp_path / name
    audio.write_bytes(b"ID3" + b"0" * 64)
    return Track(path=str(audio), title=os.path.splitext(name)[0]), str(audio)


def put_generated(window, audio: str, text: str = "程序生成的原词") -> str:
    window._write_generated_lyrics(audio, [(1.0, text)], quiet=True)
    window._sync_lyrics(force=True)
    return window.lyrics.lrc_path(audio)


def pick_analyze(window, monkeypatch):
    """让无头环境走「重新分析」分支（有现成来源时无头默认会选现成）。"""
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(window, "_ask_regenerate_choice", lambda path, options: "analyze")
    monkeypatch.setattr(window, "_lyrics_ready", lambda *a, **k: True)


def test_manual_analyze_blocks_automatic_online_lookup(window, tmp_path, monkeypatch):
    """T163：用户亲自选了「重新生成 → 本地生成」之后，自动流程不许再悄悄联网查一次。

    `_reset_lyrics_for_regenerate()` 会把 key 从 `_online_attempted` 撤掉；
    若「重新分析」分支不补回，识别失败后自动获取又去联网，抢走用户的选择。
    """
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    pick_analyze(window, monkeypatch)
    monkeypatch.setattr(window, "_available_regenerate_choices", lambda path: [("analyze", {})])
    started: list[str] = []
    monkeypatch.setattr(
        window, "_start_lyrics_job",
        lambda path, force=False, restart=False: started.append(path),
    )
    assert window.regenerate_lyrics() is True
    key = window._lyrics_key(audio)
    assert started == [audio]
    assert key in window._online_attempted, "手动选本地生成后，本轮自动获取不再自动联网"

    online: list[str] = []
    monkeypatch.setattr(window, "_lyrics_online_enabled", lambda: True)
    monkeypatch.setattr(window, "_lyrics_online_sources", lambda: ["lrclib"])
    monkeypatch.setattr(window, "_resolve_pending_local_lyrics", lambda path: "none")
    monkeypatch.setattr(window, "_start_online_lyrics_job",
                        lambda path, force=False: online.append(path) or True)
    monkeypatch.setattr(window, "_start_auto_asr", lambda path, force=False, restart=False: None)
    window._maybe_auto_lyrics(audio, None, False)
    assert online == [], "已被用户手动选择挡住：不许自动联网"
    assert key in window._online_attempted


def test_regenerate_analyze_clears_old_lyrics_and_suppresses_sidecar(
    window, tmp_path, monkeypatch
):
    """确认「重新分析」后旧词当场消失；旧的旁挂 .lrc 不许在重建期间被自动收回来。"""
    track, audio = make_track(tmp_path)
    sidecar = tmp_path / "song.lrc"
    sidecar.write_text("[00:01.00]旁边旧词\n", encoding="utf-8")
    sidecar_before = sidecar.read_bytes()
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    mirror = put_generated(window, audio, "旧的程序歌词")
    assert os.path.isfile(mirror)

    pick_analyze(window, monkeypatch)
    started: list[tuple] = []
    monkeypatch.setattr(
        window, "_start_lyrics_job",
        lambda path, force=False, restart=False: started.append((path, force, restart)),
    )

    assert window.regenerate_lyrics() is True
    assert started == [(audio, True, True)]
    assert window.lyrics.entry(audio) is None, "旧对照表记录必须当场清掉"
    assert not os.path.exists(mirror), "旧镜像歌词文件必须当场清掉"
    assert sidecar.read_bytes() == sidecar_before, "音乐目录里的 .lrc 只读，一个字节都不动"
    key = window._lyrics_key(audio)
    assert key in window._lyrics_regenerating
    assert window.lyrics_panel.has_lyrics() is False
    assert window._load_lyrics(audio, force=True) is None, "重建期间不许把旁挂旧词收回来"
    assert window.lyrics.entry(audio) is None
    window._sync_lyrics(force=True)
    assert window._lyrics_wait_key == "", "重新生成期间不挂开唱后的自动识别倒计时"
    hint = window.lyrics_panel.hint()
    assert "正在重新生成" in hint and "不会沿用旧歌词" in hint


def test_regenerate_cancel_keeps_lyrics_and_leaves_no_marker(window, tmp_path, monkeypatch):
    """选择框点取消：旧记录、文件、面板一个都不动，也不留下抑制标记。"""
    track, audio = make_track(tmp_path)
    sidecar = tmp_path / "song.lrc"
    sidecar.write_text("[00:01.00]旁边旧词\n", encoding="utf-8")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    mirror = put_generated(window, audio, "别动我")
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(window, "_ask_regenerate_choice", lambda path, options: "")
    started = []
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append(1))

    assert window.regenerate_lyrics() is False
    assert started == []
    assert window.lyrics.entry(audio) is not None
    assert os.path.isfile(mirror)
    assert "别动我" in window.lyrics_panel.lyrics().plain_text()
    assert window._lyrics_key(audio) not in window._lyrics_regenerating
    assert "已取消重新生成" in window.status_label.text()


def test_regenerate_aborts_before_clearing_when_chosen_source_is_gone(
    window, tmp_path, monkeypatch
):
    """选中的现成来源读不到了：在清空之前就中止，旧歌词一个字都不动。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    mirror = put_generated(window, audio, "旧歌词还在")
    missing = str(tmp_path / "gone.lrc")
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(
        window, "_available_regenerate_choices",
        lambda path: [("reference", {"state": lyr_store.STATE_REFERENCE, "path": missing}),
                      ("analyze", {})],
    )
    monkeypatch.setattr(window, "_ask_regenerate_choice", lambda path, options: "reference")
    started = []
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append(1))

    assert window.regenerate_lyrics() is False
    assert started == []
    assert window.lyrics.entry(audio) is not None, "校验不过就不许清旧记录"
    assert os.path.isfile(mirror), "校验不过就不许删旧歌词文件"
    assert window._lyrics_key(audio) not in window._lyrics_regenerating
    assert "已经读不到了" in window.status_label.text()
    assert "当前歌词没有变化" in window.status_label.text()


def test_regenerate_analyze_without_components_keeps_old_lyrics(window, tmp_path, monkeypatch):
    """组件没装好：提示补下，但旧歌词不许先被清掉。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    mirror = put_generated(window, audio, "组件没装也得留着")
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(window, "_ask_regenerate_choice", lambda path, options: "analyze")
    monkeypatch.setattr(window, "_maybe_download_lyrics_components", lambda: False)

    assert window.regenerate_lyrics() is False
    assert window.lyrics.entry(audio) is not None
    assert os.path.isfile(mirror)
    assert "组件还没装好" in window.status_label.text()
    assert window._lyrics_key(audio) not in window._lyrics_regenerating


def test_regenerate_analyze_failure_releases_marker_and_restores_waiting(
    window, tmp_path, monkeypatch
):
    """重新分析失败：撤掉抑制标记恢复正常空歌逻辑（T152 起没有自动联网回落这回事）。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    pick_analyze(window, monkeypatch)
    started: list[tuple] = []
    monkeypatch.setattr(
        window, "_start_lyrics_job",
        lambda path, force=False, restart=False: started.append((path, force, restart)),
    )
    assert window.regenerate_lyrics() is True
    key = window._lyrics_key(audio)
    assert key in window._lyrics_regenerating

    window._lyrics_job_done({
        "path": audio, "ok": False, "error": "boom", "force": True, "ratio": 0.0, "segments": [],
    })
    assert key not in window._lyrics_regenerating, "失败后必须释放抑制标记"

    # 恢复正常的自动空歌逻辑：组件可用时倒计时又要挂上了（不再是"正在重新生成"）
    assert window._lyrics_wait_key == key
    assert "正在重新生成" not in window.lyrics_panel.hint()


def test_regenerate_analyze_success_clears_marker_and_shows_new_lyrics(window, tmp_path, monkeypatch):
    """新结果落盘：抑制标记撤掉，面板显示新歌词，旧记录都不残留。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    pick_analyze(window, monkeypatch)
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: None)
    assert window.regenerate_lyrics() is True
    key = window._lyrics_key(audio)
    assert key in window._lyrics_regenerating

    window._lyrics_job_done({
        "path": audio, "ok": True, "force": True, "ratio": 0.8,
        "segments": [(1.0, "新识别的一句")],
    })
    assert key not in window._lyrics_regenerating
    assert window.lyrics.state(audio) == lyr_store.STATE_GENERATED
    assert "新识别的一句" in window.lyrics_panel.lyrics().plain_text()
    assert window.lyrics_panel.state() == "timed"


def test_regenerate_builtin_drops_stale_edited_state(window, tmp_path, monkeypatch):
    """旧的 edited=True / base_rel 不许残留到新收集的歌词记录里（T147）。"""
    track, audio = make_track(tmp_path)
    sidecar = tmp_path / "song.lrc"
    sidecar.write_text("[00:01.00]旁挂的新词\n", encoding="utf-8")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    put_generated(window, audio, "旧的程序词")
    window.lyrics.write_edit_text(
        audio, "[00:02.00]旧手改\n", state=lyr_store.STATE_GENERATED
    )
    edited = window.lyrics.lrc_path(audio)
    assert window.lyrics.entry(audio)["edited"] is True
    assert edited.endswith(".edited.lrc") and os.path.isfile(edited)

    assert window.regenerate_lyrics() is True
    entry = window.lyrics.entry(audio)
    assert entry["state"] == lyr_store.STATE_SIDECAR
    assert not entry.get("edited"), "旧的 edited 标记不许残留"
    assert not entry.get("base_rel"), "旧的 base_rel 不许残留"
    assert not os.path.exists(edited), "旧手改副本必须一起清掉"
    assert "旁挂的新词" in window.lyrics_panel.lyrics().plain_text()
    assert "重新收集" in window.status_label.text()


def test_regenerate_online_clears_old_state_and_uses_forced_search(window, tmp_path, monkeypatch):
    """选联网：先清空旧词与旧候选 / 队列，再以 force=True 发起一次新鲜搜索。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    mirror = put_generated(window, audio, "联网前的旧词")
    key = window._lyrics_key(audio)
    window._online_candidates[key] = {"source": "lrclib", "title": "old"}
    window._online_force.add(key)
    window._online_queue = [(audio, False)]

    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(
        window, "_available_regenerate_choices",
        lambda path: [("online", {}), ("analyze", {})],
    )
    monkeypatch.setattr(window, "_ask_regenerate_choice", lambda path, options: "online")
    monkeypatch.setattr(window, "_lyrics_online_sources", lambda: ["lrclib"])
    monkeypatch.setattr(window, "_online_meta", lambda path: ("Song", "Artist", 120.0))
    launched: list[tuple] = []

    class FakeOnlineJob:
        path = audio

        def isRunning(self) -> bool:  # noqa: N802
            return True

        def requestInterruption(self) -> None:  # noqa: N802
            pass

    def fake_start(path, *, force=False):
        launched.append((path, force))
        window._online_jobs[key] = FakeOnlineJob()
        return True

    monkeypatch.setattr(window, "_start_online_lyrics_job", fake_start)
    monkeypatch.setattr(window, "_lyrics_ready", lambda *a, **k: True)

    assert window.regenerate_lyrics() is True
    assert launched == [(audio, True)]
    assert window.lyrics.entry(audio) is None
    assert not os.path.exists(mirror)
    assert window._online_queue == [], "旧的联网排队项要一起撤掉"
    assert key in window._lyrics_regenerating
    assert window.lyrics_panel.has_lyrics() is False
    hint = window.lyrics_panel.hint()
    assert "正在联网查找歌词" in hint


def test_regenerate_ignores_late_done_from_old_online_job(window, tmp_path, monkeypatch):
    """已被清掉的旧联网任务迟到发 done：不许把旧结果写进刚重建的歌。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    key = window._lyrics_key(audio)

    class OldJob:
        path = audio
        interrupted = False

        def isRunning(self) -> bool:  # noqa: N802
            return True

        def requestInterruption(self) -> None:  # noqa: N802
            self.interrupted = True

    old = OldJob()
    window._online_jobs[key] = old
    pick_analyze(window, monkeypatch)
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: None)
    assert window.regenerate_lyrics() is True
    assert old.interrupted is True
    assert key not in window._online_jobs

    cand = lo.OnlineCandidate(
        source="lrclib", title="Song", artist="Artist", duration=120.0,
        text="[00:01.00]迟到的旧结果", timed=True,
        lines=[(1.0, "迟到的旧结果")],
    )
    monkeypatch.setattr(mw_module.MainWindow, "sender", lambda self: old)
    window._online_job_done({
        "path": audio, "ok": True, "candidate": cand.to_dict(), "errors": [],
    })
    assert window.lyrics.entry(audio) is None, "旧任务的迟到结果不许落盘"
    assert key not in window._online_candidates
    assert window.lyrics_panel.has_lyrics() is False
    assert key in window._lyrics_regenerating, "新任务还没结果，抑制标记不能被旧结果撤掉"


def test_regenerate_download_done_resumes_pending_analysis(window, tmp_path, monkeypatch):
    """重新分析等组件装好：下载完成后自动接着把这一首跑起来（不用再点一次）。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    pick_analyze(window, monkeypatch)
    started: list[tuple] = []
    monkeypatch.setattr(
        window, "_start_lyrics_job",
        lambda path, force=False, restart=False: started.append((path, force, restart)),
    )
    assert window.regenerate_lyrics() is True
    started.clear()
    monkeypatch.setattr(window, "_lyrics_job_running", lambda *a, **k: False)
    monkeypatch.setattr(window, "_lyrics_queued", lambda *a, **k: False)
    monkeypatch.setattr(window, "_is_online_active", lambda *a, **k: False)
    monkeypatch.setattr(window, "_online_queued", lambda *a, **k: False)
    monkeypatch.setattr(window, "_lyrics_ready", lambda *a, **k: True)

    window._lyrics_download_done({"ok": True, "error": "", "device": "cpu"})
    assert started == [(audio, True, True)]
    assert "正在重新生成" in window.status_label.text()


def test_online_search_force_bypasses_process_cache_and_job_carries_it(monkeypatch):
    """手动选联网必须真的重查：force=True 绕过进程内缓存；后台任务也记住这个开关。"""
    lo.clear_cache()
    calls: list[str] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append(artist)
        return [lo.OnlineCandidate(
            source="lrclib", title="Song", artist="Artist", duration=120.0,
            text="[00:01.00]一句", timed=True, lines=[(1.0, "一句")],
        )]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    try:
        first, _err = lo.search_candidates("Song", "Artist", 120, ["lrclib"], path="D:/x.mp3")
        second, _err2 = lo.search_candidates("Song", "Artist", 120, ["lrclib"], path="D:/x.mp3")
        assert first and second
        assert len(calls) == 1, "普通查询走缓存，不该重复请求"
        forced, _err3 = lo.search_candidates(
            "Song", "Artist", 120, ["lrclib"], path="D:/x.mp3", force=True,
        )
        assert forced
        assert len(calls) == 2, "force=True 必须绕过缓存真的重查"
    finally:
        lo.clear_cache()
    assert OnlineLyricsJob("x.mp3", force=True).force is True
    assert OnlineLyricsJob("x.mp3").force is False
