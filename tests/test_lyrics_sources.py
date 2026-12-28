"""歌词来源优先级与两级选择（T154）回归测试。

在防什么：
1. 本地来源优先级固定为 **内嵌 → 旁边文件 → 参考目录**，且镜像（手改 / 已确认选择）
   永远排在它们前面；
2. 本地有多份时**绝不擅自挑一份**：只记候选；后台曲目不弹窗，当前曲目听满等待
   时间后才询问；无头环境按固定顺序取第一份；
3. 用户确认过的本地来源会被记住，新出现的来源不能把它顶掉；
4. 「重新生成」顶层只给本地歌词 / 联网（LRCLIB）/ 本地生成；本地多份再开二级
   选择，上次选过的只做默认高亮；取消二级选择不得落到联网或本机生成；
5. 自动流程：无本地 → 联网查一次 → 没结果 / 纯文本再本机识别；识别失败不回头再联网。
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import lyrics as lrc  # noqa: E402
from symmix import lyrics_online as lo  # noqa: E402
from symmix import lyrics_store as lyr_store  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.lyrics import Lyrics, LyricLine  # noqa: E402
from symmix.playlist import Track  # noqa: E402
from symmix.ui import main_window as mw_module  # noqa: E402
from symmix.ui.lyrics_source_dialog import (  # noqa: E402
    LocalLyricsChoiceDialog,
    RegenerateChoiceDialog,
    regenerate_local_label,
)
from symmix.ui.main_window import MainWindow  # noqa: E402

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


def embedded_lyrics(text: str = "内嵌一句", *, lines: int = 1) -> Lyrics:
    return Lyrics(
        lines=[LyricLine(float(i + 1), f"{text}{i + 1}" if lines > 1 else text)
               for i in range(lines)],
        timed=True,
        source="embedded",
    )


def use_track(window, track: Track) -> None:
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0


def test_collect_local_sources_orders_embedded_sidecar_reference(tmp_path, monkeypatch):
    """纯领域探测：内嵌 → 旁边文件（按扩展名）→ 参考目录，元数据齐全。"""
    _track, audio = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text("[00:01.00]旁挂一句\n[00:02.00]第二句\n", encoding="utf-8")
    (tmp_path / "song.srt").write_text(
        "1\n00:00:01,000 --> 00:00:02,000\n字幕一句\n", encoding="utf-8"
    )
    ref = tmp_path / "ref.lrc"
    ref.write_text("[00:03.00]参考一句\n", encoding="utf-8")
    monkeypatch.setattr(lrc, "read_embedded", lambda path: embedded_lyrics("内嵌"))
    sources = lrc.collect_local_lyrics_sources(audio, reference_path=str(ref))
    assert [item.kind for item in sources] == ["embedded", "sidecar", "sidecar", "reference"]
    assert sources[0].name == "song.mp3" and sources[0].timed is True
    assert sources[1].name == "song.lrc" and sources[1].lines == 2
    assert sources[2].name == "song.srt" and sources[2].timed is True
    assert sources[3].name == "ref.lrc"
    assert len({item.key for item in sources}) == 4
    assert lrc.local_sources_signature(sources) != ""


def test_load_lyrics_prefers_embedded_over_sidecar_and_reference(window, tmp_path, monkeypatch):
    """三档都在时先记待选择；等满后按固定顺序取内嵌（不先拿旁挂或参考目录）。"""
    track, audio = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text("[00:01.00]旁挂旧词\n", encoding="utf-8")
    ref_dir = tmp_path / "ref"
    ref_dir.mkdir()
    (ref_dir / "song.lrc").write_text("[00:01.00]参考词\n", encoding="utf-8")
    window.cfg.set("lyrics_ref_root", str(ref_dir))
    window._apply_lyrics_settings()
    monkeypatch.setattr(lrc, "read_embedded", lambda path: embedded_lyrics("内嵌优先"))
    use_track(window, track)
    window._sync_lyrics()

    assert window.lyrics.state(audio) == ""
    assert len(window._lyrics_pending_local[window._lyrics_key(audio)]) == 3
    assert window.lyrics_panel.has_lyrics() is False
    window._advance_lyrics_wait(15.0)
    assert window.lyrics.state(audio) == lyr_store.STATE_EMBEDDED
    assert "内嵌优先" in window.lyrics_panel.lyrics().plain_text()
    assert window.lyrics.entry(audio)["source_choice"]["kind"] == "embedded"


def test_multiple_local_sources_defer_until_wait_and_headless_picks_first(
    window, tmp_path, monkeypatch
):
    """多份本地来源不擅自挑：先记候选 + 倒计时；无头环境等满后按固定顺序取内嵌。"""
    track, audio = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text("[00:01.00]旁挂词\n", encoding="utf-8")
    monkeypatch.setattr(lrc, "read_embedded", lambda path: embedded_lyrics("内嵌词"))
    use_track(window, track)
    window._sync_lyrics()

    assert not (window.lyrics.entry(audio) or {}).get("state"), "多份本地来源不许先落盘一份"
    assert window.lyrics_panel.has_lyrics() is False
    key = window._lyrics_key(audio)
    assert len(window._lyrics_pending_local[key]) == 2
    assert len(window.lyrics.local_candidates(audio)) == 2
    hint = window.lyrics_panel.hint()
    assert "2 份" in hint and "15 秒" in hint
    assert window._lyrics_wait_key == key

    window._advance_lyrics_wait(15.0)
    assert window.lyrics.state(audio) == lyr_store.STATE_EMBEDDED
    assert "内嵌词" in window.lyrics_panel.lyrics().plain_text()
    choice = window.lyrics.entry(audio)["source_choice"]
    assert choice["kind"] == "embedded"
    assert "source_choice_sig" in window.lyrics.entry(audio)


def test_multi_source_prompt_only_for_current_track_after_wait(
    window, tmp_path, monkeypatch
):
    """后台曲目只记待选择不弹窗；当前曲目听满 15 秒后才询问一次，用户选第二份。"""
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    (tmp_path / "a.lrc").write_text("[00:01.00]旁挂 A\n", encoding="utf-8")
    (tmp_path / "b.lrc").write_text("[00:01.00]旁挂 B\n", encoding="utf-8")
    monkeypatch.setattr(
        lrc, "read_embedded",
        lambda path: embedded_lyrics(f"内嵌 {os.path.basename(path)}"),
    )
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    seen: list[tuple[str, list[dict], str]] = []

    def fake_pick(path, candidates):
        seen.append((path, list(candidates), window._preferred_local_key(path)))
        return dict(candidates[1])  # 第二份 = 旁挂

    monkeypatch.setattr(window, "_ask_local_lyrics_choice", fake_pick)
    window.playlist.set_tracks([track_b, track_a])
    window.playlist.current_index = 1
    window._sync_lyrics()
    assert seen == [], "只是发现多份，还没听满等待时间就不该弹窗"
    assert window._resolve_pending_local_lyrics(audio_b) == "blocked"
    assert seen == [], "后台曲目绝不弹窗"
    assert not (window.lyrics.entry(audio_b) or {}).get("state")

    window._advance_lyrics_wait(15.0)
    assert len(seen) == 1 and seen[0][0] == audio_a
    assert [item["kind"] for item in seen[0][1]] == ["embedded", "sidecar"]
    assert window.lyrics.state(audio_a) == lyr_store.STATE_SIDECAR
    assert "旁挂 A" in window.lyrics_panel.lyrics().plain_text()
    assert window.lyrics.entry(audio_a)["source_choice"]["kind"] == "sidecar"


def test_remembered_local_choice_beats_new_sources_and_survives_mirror_loss(
    window, tmp_path, monkeypatch
):
    """确认过的本地来源会被记住：新出现内嵌不会顶掉旁挂；镜像丢了也照选择重建。"""
    track, audio = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text("[00:01.00]旁挂选择\n", encoding="utf-8")
    add_embedded = [False]
    monkeypatch.setattr(
        lrc, "read_embedded",
        lambda path: embedded_lyrics("后出现的内嵌") if add_embedded[0] else None,
    )
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(
        window, "_ask_local_lyrics_choice",
        lambda path, candidates: dict(next(c for c in candidates if c["kind"] == "sidecar")),
    )
    use_track(window, track)
    window._sync_lyrics()
    assert window.lyrics.state(audio) == lyr_store.STATE_SIDECAR

    # 新出现内嵌（优先级更高）：镜像仍然新鲜，必须继续用旁挂。
    add_embedded[0] = True
    window._sync_lyrics(force=True)
    assert window.lyrics.state(audio) == lyr_store.STATE_SIDECAR
    assert "旁挂选择" in window.lyrics_panel.lyrics().plain_text()

    # 镜像文件被删（记录与 source_choice 还在）：照旧重建旁挂，不改选内嵌。
    os.remove(window.lyrics.lrc_path(audio))
    window._sync_lyrics(force=True)
    assert window.lyrics.state(audio) == lyr_store.STATE_SIDECAR
    assert "旁挂选择" in window.lyrics_panel.lyrics().plain_text()
    assert window.lyrics.entry(audio)["source_choice"]["kind"] == "sidecar"


def test_user_edited_copy_still_beats_new_local_sources(window, tmp_path, monkeypatch):
    """手改副本永远第一：新出现的内嵌 / 旁挂都不能把用户改过的词顶掉。"""
    track, audio = make_track(tmp_path)
    monkeypatch.setattr(lrc, "read_embedded", lambda path: None)
    use_track(window, track)
    window._write_generated_lyrics(audio, [(1.0, "原来的机器词")], quiet=True)
    window.lyrics.write_edit_text(audio, "[00:02.00]我手改的词\n", state=lyr_store.STATE_GENERATED)
    assert window.lyrics.entry(audio)["edited"] is True

    monkeypatch.setattr(lrc, "read_embedded", lambda path: embedded_lyrics("新的内嵌词"))
    (tmp_path / "song.lrc").write_text("[00:01.00]新的旁挂词\n", encoding="utf-8")
    window._sync_lyrics(force=True)
    assert "我手改的词" in window.lyrics_panel.lyrics().plain_text()
    assert "新的内嵌词" not in window.lyrics_panel.lyrics().plain_text()


def test_regenerate_top_options_and_local_button_labels(window, tmp_path, monkeypatch):
    """「重新生成」顶层：本地 / 联网 / 本地生成；本地按钮按 0 / 1 / 多份给不同文字。"""
    track, audio = make_track(tmp_path)
    monkeypatch.setattr(lrc, "read_embedded", lambda path: None)
    use_track(window, track)
    options = window._available_regenerate_choices(audio)
    assert [kind for kind, _payload in options] == ["online", "analyze"]
    assert regenerate_local_label([]) == "本地歌词（没有可用来源）"

    monkeypatch.setattr(lrc, "read_embedded", lambda path: embedded_lyrics("内嵌"))
    options = window._available_regenerate_choices(audio)
    assert options[0][0] == "local"
    assert len(options[0][1]["candidates"]) == 1
    assert regenerate_local_label(options[0][1]["candidates"]) == "本地歌词（内嵌歌词）"

    (tmp_path / "song.lrc").write_text("[00:01.00]旁挂\n", encoding="utf-8")
    options = window._available_regenerate_choices(audio)
    assert len(options[0][1]["candidates"]) == 2
    assert regenerate_local_label(options[0][1]["candidates"]) == "本地歌词（2 份可选）"

    empty = RegenerateChoiceDialog([], online_available=True)
    assert empty.btn_local.text() == "本地歌词（没有可用来源）"
    assert empty.btn_local.isEnabled() is False
    assert empty.btn_online.text() == "联网（LRCLIB）" and empty.btn_analyze.text() == "本地生成"
    empty.deleteLater()


def test_local_choice_dialog_lists_metadata_and_defaults_to_remembered(window, tmp_path):
    """二级选择列出类型 / 文件名 / 时间轴 / 行数；上次选过的那份只作默认高亮。"""
    _track, audio = make_track(tmp_path)
    sidecar = tmp_path / "song.lrc"
    sidecar.write_text("[00:01.00]一句\n", encoding="utf-8")
    candidates = [
        {"kind": "embedded", "path": audio, "name": "song.mp3", "timed": True,
         "lines": 3, "key": f"embedded:{os.path.normcase(audio)}"},
        {"kind": "sidecar", "path": str(sidecar), "name": "song.lrc", "timed": False,
         "lines": 2, "key": f"sidecar:{os.path.normcase(str(sidecar))}"},
    ]
    dialog = LocalLyricsChoiceDialog(candidates, preferred_key=candidates[1]["key"])
    try:
        assert dialog.selected_candidate()["kind"] == "sidecar", "上次选过的那份默认高亮"
        texts = [dialog.list.item(i).text() for i in range(dialog.list.count())]
        assert "内嵌歌词" in texts[0] and "song.mp3" in texts[0]
        assert "带时间轴" in texts[0] and "3 行" in texts[0]
        assert "歌曲旁边的文件" in texts[1] and "song.lrc" in texts[1]
        assert "纯文本（无时间轴）" in texts[1] and "2 行" in texts[1]
        dialog.choose(0)
        assert dialog.selected_candidate()["kind"] == "embedded", "允许改选别的本地来源"
    finally:
        dialog.deleteLater()


def test_regenerate_second_level_can_repick_and_cancel_changes_nothing(
    window, tmp_path, monkeypatch
):
    """本地二级选择可以改选（即使上次选过）；取消它不落到联网/本机，也不清旧词。"""
    track, audio = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text("[00:01.00]旁挂词\n", encoding="utf-8")
    monkeypatch.setattr(lrc, "read_embedded", lambda path: embedded_lyrics("内嵌词"))
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(window, "_lyrics_ready", lambda *a, **k: True)
    use_track(window, track)
    # 头一次自动选旁挂并记住。
    monkeypatch.setattr(
        window, "_ask_local_lyrics_choice",
        lambda path, candidates: dict(next(c for c in candidates if c["kind"] == "sidecar")),
    )
    window._sync_lyrics()
    assert window._lyrics_wait_key
    window._advance_lyrics_wait(15.0)
    assert window.lyrics.state(audio) == lyr_store.STATE_SIDECAR
    assert "旁挂词" in window.lyrics_panel.lyrics().plain_text()

    # 顶层选本地 → 二级选择给的两份都要摆出来（含上次那份），默认高亮旁挂；这次改选内嵌。
    monkeypatch.setattr(window, "_ask_regenerate_choice", lambda path, options: "local")
    seen: list[tuple[list[dict], str]] = []

    def pick_embedded(path, candidates):
        seen.append((list(candidates), window._preferred_local_key(path)))
        return dict(next(c for c in candidates if c["kind"] == "embedded"))

    monkeypatch.setattr(window, "_ask_local_lyrics_choice", pick_embedded)
    started = []
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append(1))
    online = []
    monkeypatch.setattr(
        window, "_start_online_lyrics_job",
        lambda path, force=False: online.append(path) or True,
    )
    assert window.regenerate_lyrics() is True
    assert seen and len(seen[0][0]) == 2
    assert seen[0][1] == window._local_source_key(
        {"kind": "sidecar", "path": str(tmp_path / "song.lrc")}
    )
    assert window.lyrics.state(audio) == lyr_store.STATE_EMBEDDED
    assert "内嵌词" in window.lyrics_panel.lyrics().plain_text()
    assert started == [] and online == []

    # 再点一次重新生成、顶层选本地、二级点取消：旧词不许变，也不许去联网 / 识别。
    monkeypatch.setattr(window, "_ask_local_lyrics_choice", lambda path, candidates: None)
    before = window.lyrics.lrc_path(audio)
    assert window.regenerate_lyrics() is False
    assert window.lyrics.state(audio) == lyr_store.STATE_EMBEDDED
    assert window.lyrics.lrc_path(audio) == before
    assert "内嵌词" in window.lyrics_panel.lyrics().plain_text()
    assert started == [] and online == []
    assert "已取消重新生成" in window.status_label.text()


def test_auto_flow_no_local_goes_online_once_then_asr_and_never_requeries(
    window, tmp_path, monkeypatch
):
    """自动流程：无本地 → 联网一次；纯文本 / 无结果都接着本机识别，失败不回头再联网。"""
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(window, "_lyrics_ready", lambda *a, **k: True)
    monkeypatch.setattr(window, "_maybe_download_lyrics_components", lambda: False)
    monkeypatch.setattr(lrc, "read_embedded", lambda path: None)
    monkeypatch.setattr(lrc, "find_sidecars", lambda path: [])
    online: list[str] = []
    local: list[str] = []
    monkeypatch.setattr(
        window, "_start_online_lyrics_job",
        lambda path, force=False: online.append(path) or True,
    )
    monkeypatch.setattr(
        window, "_start_lyrics_job",
        lambda path, force=False, restart=False: local.append(path),
    )
    track, audio = make_track(tmp_path, "plain.mp3")
    use_track(window, track)
    window._sync_lyrics()
    window._advance_lyrics_wait(15.0)
    assert online == [audio] and local == [], "本地没有时先联网，不抢跑识别"
    key = window._lyrics_key(audio)
    assert key in window._online_attempted

    plain = lo.OnlineCandidate(
        source="lrclib", title="plain", artist="", duration=120.0,
        text="第一句\n第二句", timed=False,
        lines=[(0.0, "第一句"), (0.0, "第二句")],
        meta_score=0.6, score=0.6, artist_match=True,
    )
    window._online_job_done({
        "path": audio, "ok": True, "candidate": plain.to_dict(), "errors": [],
    })
    assert local == [audio], "联网只有纯文本 → 用本机识别时间轴对齐"
    assert online == [audio]

    # 本机识别失败：恢复等待后再到点，只该回到本机识别，不许再联网查一遍。
    window._lyrics_job_done({
        "path": audio, "ok": False, "error": "boom", "force": False,
        "ratio": 0.0, "segments": [],
    })
    assert window._lyrics_wait_key == key, "失败后恢复正常的空歌等待"
    before_local = len(local)
    window._advance_lyrics_wait(15.0)
    assert online == [audio], "同一首歌一轮自动获取只联网一次"
    assert len(local) == before_local + 1, "重试仍然走本机识别"


def test_auto_flow_online_no_candidate_falls_back_to_asr(window, tmp_path, monkeypatch):
    """联网一条候选都没有：照样接着本机识别，不把整首歌停在“没有歌词”。"""
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(window, "_lyrics_ready", lambda *a, **k: True)
    monkeypatch.setattr(lrc, "read_embedded", lambda path: None)
    monkeypatch.setattr(lrc, "find_sidecars", lambda path: [])
    online: list[str] = []
    local: list[str] = []
    monkeypatch.setattr(
        window, "_start_online_lyrics_job",
        lambda path, force=False: online.append(path) or True,
    )
    monkeypatch.setattr(
        window, "_start_lyrics_job",
        lambda path, force=False, restart=False: local.append(path),
    )
    track, audio = make_track(tmp_path, "none.mp3")
    use_track(window, track)
    window._sync_lyrics()
    window._advance_lyrics_wait(15.0)
    assert online == [audio] and local == []
    window._online_job_done({
        "path": audio, "ok": True, "candidate": None, "candidates": [], "errors": [],
    })
    assert local == [audio]
    assert online == [audio], "联网落空后绝不自己再发一遍请求"


def test_index_local_fields_are_optional_and_survive_rename(tmp_path):
    """`source_candidates` / `source_choice` 是可选字段：老表能读，改名会一起搬走。"""
    root = tmp_path / "lyrics"
    audio = tmp_path / "old.mp3"
    audio.write_bytes(b"ID3" + b"0" * 40)
    store = lyr_store.LyricsStore(str(root))
    store.write_text(str(audio), "[00:01.00]词\n", state=lyr_store.STATE_GENERATED)
    # 模拟老版本 index.json：没有本地来源字段，直接能读（默认空）。
    assert store.local_candidates(str(audio)) == []
    assert store.local_choice(str(audio)) is None

    candidates = [
        {"kind": "embedded", "path": str(audio), "name": "old.mp3", "timed": True, "lines": 1},
        {"kind": "sidecar", "path": str(tmp_path / "old.lrc"), "name": "old.lrc",
         "timed": False, "lines": 2},
    ]
    assert store.remember_local_candidates(str(audio), candidates, signature="sig-1")
    assert not store.remember_local_candidates(str(audio), candidates, signature="sig-1"), (
        "候选和指纹都没变时不该反复落盘"
    )
    assert store.remember_local_choice(
        str(audio), candidates[1], signature="sig-1", candidates=candidates
    )
    entry = store.entry(str(audio))
    assert entry["source_choice"]["kind"] == "sidecar"
    assert entry["source_choice_sig"] == "sig-1"
    assert len(entry["source_candidates"]) == 2

    new_audio = tmp_path / "new.mp3"
    audio.rename(new_audio)
    assert store.rename(str(audio), str(new_audio))
    moved = store.entry(str(new_audio))
    assert moved["source_choice"]["kind"] == "sidecar"
    assert len(moved["source_candidates"]) == 2

    # 换成联网 / 本机生成（非本地三档）记录时旧选择要清掉，避免拿作废的选择乱挑。
    store.write_text(str(new_audio), "[00:02.00]联网词\n", state=lyr_store.STATE_ONLINE, force=True)
    assert store.local_choice(str(new_audio)) is None
    assert store.local_candidates(str(new_audio)) == []
