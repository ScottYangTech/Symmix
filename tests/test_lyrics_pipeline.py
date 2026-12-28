"""歌词整条链路（主窗口 + 汇总目录 + 面板）的回归测试。

在防什么：

1. **只读用户的音乐目录**：旁边有 `.lrc` 时我们只抄一份进 `<程序目录>\\lyrics`，
   源目录里一个字节都不许变（写进去就是破坏用户自己整理的目录，不变量 40）；
2. **一颗总开关（T116）**：歌词功能只有一颗「开启歌词功能」（`lyrics_enabled`），默认关
   （T113：没歌词别白占 112px）；打开之后面板**一直露** —— 没词的时候它是
   "正在做什么"的说明牌（T114），关掉之后连有词的歌也不许露；打开时组件没装就
   **自动开始下载**（不再有菜单项、也不再有一颗"下载组件"的按钮）；
3. **纯音乐标记要看得见**：那是自动识别的结果，屏幕上什么都不变等于白跑。
"""
from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import lyrics_store as lyr_store  # noqa: E402
from symmix.config import DEFAULTS, Config  # noqa: E402
from symmix.playlist import Track  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui import main_window as mw_module  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

app = QApplication.instance() or QApplication([])


@pytest.fixture()
def window(tmp_path, monkeypatch):
    cfg = Config(str(tmp_path / "config.json"))
    # 这一批用例测的是"打开「开启歌词功能」之后"的链路；默认值是关（T113），
    # 单独由 `test_lyrics_panel_defaults_to_off` 钉着。
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    # 真机上组件可能已经装好（`extras\whisper` 与 `models\` 里各有一份）—— 那种情况下打开开关会真的
    # 起一条识别线程去解那个假 mp3。这批用例只验界面链路，所以统一按"组件没装"走：
    # 这样面板写的是说明牌，任何 TestWorker 都不会真的跑起来。
    import symmix.ui.main_window as mw

    monkeypatch.setattr(mw.asr, "ready", lambda: False)
    win = MainWindow(cfg)
    yield win
    win.close()
    win.deleteLater()


def make_track(tmp_path, name: str = "song.mp3") -> tuple[Track, str]:
    audio = tmp_path / name
    audio.write_bytes(b"ID3" + b"0" * 64)
    return Track(path=str(audio), title=os.path.splitext(name)[0]), str(audio)


def test_sidecar_is_copied_into_lyrics_dir_and_shown(window, tmp_path):
    track, audio = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text(
        "[00:01.00]第一句\n[00:03.00]第二句\n", encoding="utf-8"
    )
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()

    assert window.lyrics_panel.isHidden() is False
    assert window.lyrics_panel.state() == "timed"
    assert window.lyrics_panel.has_lyrics() is True
    assert window.lyrics.entry(audio)["state"] == lyr_store.STATE_SIDECAR

    mirror = window.lyrics.lrc_path(audio)
    assert mirror.startswith(str(tmp_path / "data" / "lyrics"))
    assert os.path.isfile(mirror)
    # 用户的音乐目录里只有他自己那份 .lrc，我们没有往里多写任何东西
    names = sorted(p.name for p in tmp_path.iterdir() if p.is_file())
    assert names == ["config.json", "song.lrc", "song.mp3"]


def test_second_sync_is_idempotent(window, tmp_path):
    track, audio = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text("[00:01.00]词\n", encoding="utf-8")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    mirror = window.lyrics.lrc_path(audio)
    first = os.path.getmtime(mirror)
    window._sync_lyrics()
    assert window.lyrics.lrc_path(audio) == mirror
    assert os.path.getmtime(mirror) == first


def test_single_lyrics_job_gets_the_whole_thread_budget(window, tmp_path, monkeypatch):
    """T146：单首歌识别不能被默认 `lyrics_parallel=2` 砍半线程（VM 上 CPU 闲置的根因）。"""
    track, audio = make_track(tmp_path)
    monkeypatch.setattr(mw_module.asr, "threads", lambda: 8)

    launched: list[object] = []

    class _Sig:
        def connect(self, *args, **kwargs):
            pass

    class FakeJob:
        def __init__(self, path, **kwargs):
            self.path = path
            self.thread_count = int(kwargs.get("thread_count") or 0)
            self.progress = _Sig()
            self.fallback = _Sig()
            self.done = _Sig()
            self.finished = _Sig()
            launched.append(self)

        def start(self):
            pass

        def isRunning(self) -> bool:            # noqa: N802 - 模拟 QThread
            return False

        def requestInterruption(self) -> None:  # noqa: N802
            pass

    monkeypatch.setattr(mw_module, "LyricsJob", FakeJob)
    window.cfg.set("lyrics_parallel", 2)        # 默认并行上限 2，可只有这一首歌
    window._launch_lyrics_job(audio)

    assert len(launched) == 1
    assert launched[0].thread_count == 8, "单路要用满线程预算，不能按配置并行数除成 4"


def test_additional_lyrics_job_only_takes_the_remaining_thread_budget(
    window, tmp_path, monkeypatch
):
    """T146：已经有一路占满预算时，第二路至少拿到 1 条线程，但总线程不超过预算 + 1。"""
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    monkeypatch.setattr(mw_module.asr, "threads", lambda: 8)

    class RunningJob:
        path = "already-running"
        thread_count = 7

        def isRunning(self) -> bool:            # noqa: N802
            return True

        def requestInterruption(self) -> None:  # noqa: N802
            pass

    window._lyrics_jobs = {window._lyrics_key("already-running"): RunningJob()}
    launched: list[int] = []

    class _Sig:
        def connect(self, *args, **kwargs):
            pass

    class FakeJob:
        def __init__(self, path, **kwargs):
            self.path = path
            self.thread_count = int(kwargs.get("thread_count") or 0)
            launched.append(self.thread_count)
            self.progress = _Sig()
            self.fallback = _Sig()
            self.done = _Sig()
            self.finished = _Sig()

        def start(self):
            pass

        def isRunning(self) -> bool:            # noqa: N802
            return False

        def requestInterruption(self) -> None:  # noqa: N802
            pass

    monkeypatch.setattr(mw_module, "LyricsJob", FakeJob)
    window._launch_lyrics_job(audio_b)

    assert launched == [1], "预算只剩 1 条，第二路不能凭空再抢 4 条把 CPU 吃超"


def test_lyrics_panel_defaults_to_off(tmp_path):
    """默认配置下面板是收起的：没有歌词的歌不该白占那 112px（用户点名要的，T113）。"""
    cfg = Config(str(tmp_path / "config.json"))
    assert cfg.get("lyrics_enabled") is False
    assert cfg.get("lyrics_show") is False       # 旧键跟着同一个默认（T116）
    win = MainWindow(cfg)
    try:
        assert win._lyrics_show() is False
        assert win.lyrics_panel.isHidden() is True
        assert win._lyrics_wanted is False
    finally:
        win.close()
        win.deleteLater()


def test_no_lyrics_shows_the_hint_instead_of_a_blank_panel(window, tmp_path):
    """开着歌词功能却没有歌词：写清"现在在做什么"，别只给一块空白（T114）。"""
    track, _ = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window.lyrics_panel.isHidden() is False
    assert window.lyrics_panel.state() == "empty"
    hint = window.lyrics_panel.hint()
    assert "识别" in hint
    assert "自动" in hint
    assert window._lyrics_wanted is True


def test_enabling_the_switch_autostarts_the_component_download(monkeypatch, tmp_path):
    """打开「开启歌词功能」、组件却没装：**直接**开始下载，不弹框、不用再点第二颗按钮（T116）。

    用户原话："下载相关组件的按钮都不需要。打开「开启歌词功能」后，直接就开始下载相关组件了。"
    """
    import symmix.ui.main_window as mw

    cfg = Config(str(tmp_path / "config.json"))
    win = MainWindow(cfg)
    monkeypatch.setattr(mw, "headless", lambda: False)
    monkeypatch.setattr(mw.asr, "ready", lambda: False)
    started = []
    monkeypatch.setattr(win, "_start_lyrics_download", lambda: started.append(1))
    try:
        win.set_lyrics_enabled(True, save=False)
        assert started == [1]
        assert win.cfg.get("lyrics_enabled") is True
        assert win.cfg.get("lyrics_show") is True     # 旧键跟着走
    finally:
        win.close()
        win.deleteLater()


def test_saving_settings_with_the_switch_on_also_starts_the_download(monkeypatch, tmp_path):
    """没有在播的歌（列表是空的）时保存设置：组件缺了也要自动下 —— 开关就是那个意思（T116）。"""
    import symmix.ui.main_window as mw

    cfg = Config(str(tmp_path / "config.json"))
    win = MainWindow(cfg)
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    monkeypatch.setattr(mw, "headless", lambda: False)
    monkeypatch.setattr(mw.asr, "ready", lambda: False)
    started = []
    monkeypatch.setattr(win, "_start_lyrics_download", lambda: started.append(1))
    try:
        win._apply_lyrics_settings()
        assert started == [1]
    finally:
        win.close()
        win.deleteLater()


def test_headless_never_starts_a_download(monkeypatch, tmp_path):
    """无头 / 自动化环境里一个字节都不许联网：组件缺着就只是缺着。"""
    import symmix.ui.main_window as mw

    cfg = Config(str(tmp_path / "config.json"))
    win = MainWindow(cfg)
    monkeypatch.setattr(mw, "headless", lambda: True)
    monkeypatch.setattr(mw.asr, "ready", lambda: False)
    started = []
    monkeypatch.setattr(win, "_start_lyrics_download", lambda: started.append(1))
    try:
        win.set_lyrics_enabled(True, save=False)
        assert started == []
        assert win._lyrics_job is None
    finally:
        win.close()
        win.deleteLater()


def test_enabling_the_switch_starts_recognition_for_a_song_without_lyrics(monkeypatch, tmp_path):
    """组件已装 + 这首歌没词：打开开关后先按播放时间倒计时，满 15 秒才自动起识别。

    用户要求（本版新增）：没歌词的歌不要切过去就立刻跑本机识别（只听过几秒的歌不值得
    白跑几分钟 CPU），先显示「再播放 N 秒后会自动开始」的持久提示。
    """
    import symmix.ui.main_window as mw

    cfg = Config(str(tmp_path / "config.json"))
    win = MainWindow(cfg)
    monkeypatch.setattr(mw, "headless", lambda: True)
    monkeypatch.setattr(mw.asr, "ready", lambda: True)
    started = []
    monkeypatch.setattr(win, "_start_lyrics_job", lambda path, force=False: started.append(path))
    try:
        track, audio = make_track(tmp_path)
        win.playlist.set_tracks([track])
        win.playlist.current_index = 0
        win.set_lyrics_enabled(True, save=False)
        assert started == [], "打开开关不能立刻起识别：先等播放时间累计满"
        assert "15 秒" in win.lyrics_panel.hint()
        win._advance_lyrics_wait(14.0)
        assert started == []
        assert "1 秒" in win.lyrics_panel.hint()
        win._advance_lyrics_wait(1.0)
        assert started == [audio]
    finally:
        win.close()
        win.deleteLater()


def test_lyrics_switch_controls_visibility(window, tmp_path):
    """关掉「开启歌词功能」之后，连有词的歌也不许露面板（高度还给波形 / 列表）。"""
    track, _ = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text("[00:01.00]词\n", encoding="utf-8")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window.lyrics_panel.isHidden() is False

    window.set_lyrics_enabled(False, save=False)
    assert window.lyrics_panel.isHidden() is True
    assert window.cfg.get("lyrics_enabled") is False
    assert window.cfg.get("lyrics_show") is False

    window.set_lyrics_enabled(True, save=False)
    assert window.lyrics_panel.isHidden() is False


def test_old_two_switch_config_is_merged_into_one(tmp_path):
    """v10 的旧配置（两颗开关）：任一颗开着，升级后总开关就是开（T116）。"""
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({
            "version": 10,
            "lyrics_show": True,
            "lyrics_enabled": False,
        }),
        encoding="utf-8",
    )
    cfg = Config(str(path))
    assert cfg.get("lyrics_enabled") is True
    assert cfg.get("lyrics_show") is True
    assert cfg.get("version") == DEFAULTS["version"]


def test_instrumental_marker_is_visible_even_without_lyrics(window, tmp_path):
    """纯音乐标记要露出来（那是"分析过"的结论），并且和"没词"的长相区分开。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window.lyrics_panel.state() == "empty"

    window.lyrics.mark_instrumental(audio, engine="energy", confidence=0.88)
    window._sync_lyrics()
    assert window.lyrics_panel.isHidden() is False
    assert window.lyrics_panel.state() == "instrumental"
    assert window.lyrics_panel.has_lyrics() is False


def test_hallucinated_piano_segments_are_marked_instrumental_not_written(window, tmp_path):
    """T158：纯钢琴曲上 Whisper 编出的 `Terima kasih telah menonton` 不许写成 `.lrc`。"""
    track, audio = make_track(tmp_path, "Sample_Piano_02_B.mp3")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    segments = [
        (0.02, "I am so happy to be able to share my life with you all"),
        (5.02, "I am so happy to be able to share my life with you all"),
        (25.9, "Terima kasih telah menonton"),
        (55.9, "Terima kasih telah menonton"),
        (205.02, "Sampai jumpa di video selanjutnya"),
    ]

    window._lyrics_job_done({
        "path": audio, "ok": True, "force": False, "ratio": 0.001,
        "seconds": 256.0, "segments": segments,
    })

    assert window.lyrics.state(audio) == lyr_store.STATE_INSTRUMENTAL
    assert not os.path.exists(window.lyrics.lrc_path(audio))
    assert window.lyrics_panel.state() == "instrumental"
    assert window.lyrics_panel.has_lyrics() is False


def test_low_voice_ratio_real_lyrics_are_still_written(window, tmp_path):
    """T158：`voice_ratio` 低（真人声伴奏 / 录音）但歌词是正常句子时，照常写歌词。"""
    track, audio = make_track(tmp_path, "Sample_Song_01_CH.mp3")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    segments = [
        (5.0, "风轻吻过窗台"), (7.0, "阳光漫过旧裙摆"), (9.0, "猫咪蜷在臂弯"),
        (11.0, "杯里的茶还冒着暖"), (13.0, "街角的花慢慢开"), (15.0, "路人脚步放的慢"),
    ]

    window._lyrics_job_done({
        "path": audio, "ok": True, "force": False, "ratio": 0.04,
        "seconds": 60.0, "segments": segments,
    })

    assert window.lyrics.state(audio) == lyr_store.STATE_GENERATED
    assert os.path.isfile(window.lyrics.lrc_path(audio))
    assert window.lyrics_panel.has_lyrics() is True


def test_switching_track_switches_lyrics(window, tmp_path):
    one, _ = make_track(tmp_path, "one.mp3")
    two, _ = make_track(tmp_path, "two.mp3")
    (tmp_path / "one.lrc").write_text("[00:01.00]第一首\n", encoding="utf-8")
    window.playlist.set_tracks([one, two])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window.lyrics_panel.isHidden() is False
    assert window.lyrics_panel.state() == "timed"

    window.playlist.current_index = 1
    window._sync_lyrics()
    # 第二首没词：面板留着当"去哪儿拿歌词"的说明牌，但里面那份歌词必须换掉
    assert window.lyrics_panel.state() == "empty"
    assert window.lyrics_panel.has_lyrics() is False
    assert window.lyrics_panel.hint() != ""


def test_poll_pushes_playback_position_into_the_panel(window, tmp_path):
    """`_on_poll()` 必须真的把播放进度推给面板（否则歌词永远停在第一句）。

    这条防的是一个**被 `except Exception` 吞掉的 TypeError**：`engine.position` 是
    property，写成 `engine.position()` 会抛异常，界面上看起来只是"歌词不跟着走"。
    """
    track, audio = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text("[00:01.00]第一句\n[00:05.00]第二句\n", encoding="utf-8")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window.lyrics_panel.current_line() == -1

    window.engine.path = audio
    window.engine._src_sr = 1000          # 1 帧 = 1 毫秒（假采样率，只用来算位置）
    window.engine._pos = 2500
    window._on_poll()
    assert window.lyrics_panel.current_line() == 0

    window.engine._pos = 6000
    window._on_poll()
    assert window.lyrics_panel.current_line() == 1


def test_custom_lyrics_root_is_used(window, tmp_path):
    """设置里把歌词目录改到别的盘：新建的记录就写在那边（老目录不动）。"""
    track, audio = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text("[00:01.00]词\n", encoding="utf-8")
    other = tmp_path / "elsewhere"
    window.cfg.set("lyrics_root", str(other))
    window._apply_lyrics_settings()

    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window.lyrics.root == os.path.abspath(str(other))
    assert window.lyrics.lrc_path(audio).startswith(str(other))
    assert os.path.isfile(window.lyrics.lrc_path(audio))


def test_generated_lyrics_show_immediately_and_stay_in_the_index(window, tmp_path):
    """T117：本机识别刚写好的歌词必须**当场**显示，而且记录不许被清掉。

    用户实测《歌曲A》：歌词目录里那份 `.lrc` 已经写好了，屏幕上却一直写着
    「这首歌还没有歌词」。根因是 `_load_lyrics(force=True)` 跳过了"查对照表"，
    于是刚写进去的那份读不到，接着"记录还在、歌词却读不出来"那段清理把它忘掉
    —— 文件还在、记录没了，那份 `.lrc` 成了没人认领的孤儿。
    """
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window.lyrics_panel.state() == "empty"

    window._write_generated_lyrics(audio, [(1.0, "第一句"), (3.0, "第二句")])
    assert window.lyrics_panel.state() == "timed"
    assert window.lyrics_panel.has_lyrics() is True
    assert window.lyrics.state(audio) == lyr_store.STATE_GENERATED
    mirror = window.lyrics.lrc_path(audio)
    assert mirror and os.path.isfile(mirror)

    # 切歌 / 重扫 / 改设置都会带 `force=True` 再进一次：记录和面板都不许退回"没词"
    window._sync_lyrics(force=True)
    assert window.lyrics.state(audio) == lyr_store.STATE_GENERATED
    assert window.lyrics_panel.state() == "timed"
    assert os.path.isfile(mirror)


def test_a_broken_mirror_file_does_not_orphan_the_index_entry(window, tmp_path):
    """镜像文件还在硬盘上、只是暂时读不出歌词：记录必须留着（T117）。

    记录一丢，那份文件就再没人认领（用户看着歌词目录里有词、屏幕上却永远是
    「还没有歌词」）。文件真的不在 / 是空的时候才清记录。
    """
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()

    # 只有空白、没有一句歌词的那种文件：解析出来是空的，但文件实实在在存在
    mirror = window.lyrics.write_text(
        audio, "   \n\t\n", state=lyr_store.STATE_GENERATED
    )
    assert mirror and os.path.isfile(mirror)
    window._sync_lyrics(force=True)
    assert window.lyrics.state(audio) == lyr_store.STATE_GENERATED
    assert window.lyrics_panel.state() == "empty"

    # 文件真的没了：这时才该清掉记录，下次重新收录 / 重新识别
    os.unlink(mirror)
    window._sync_lyrics(force=True)
    assert window.lyrics.state(audio) == ""


# ---------------------------------------------------------------- 字形 / 偏移（T119）
def _mirror_text(window, audio: str) -> str:
    path = window.lyrics.lrc_path(audio)
    assert path and os.path.isfile(path)
    with open(path, "r", encoding="utf-8-sig") as fh:
        return fh.read()


def test_switching_the_script_setting_never_rewrites_existing_lyrics(window, tmp_path):
    """设置里的字形只管之后新生成的本机歌词，绝不再批量重写已有文件（T135）。

    要守住的范围：
    * 本机生成、手改副本、旁挂 `.lrc`、联网歌词都一个字都不改（设置保存不是转换按钮）；
    * 全局时间偏移已删除（T136），任何来源都按自己的原时间轴显示；
    * 只有**歌词卡片上的「繁简体转换」**才会手动另存手改副本（下一条用例）。
    """
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    track_c, audio_c = make_track(tmp_path, "c.mp3")
    track_d, audio_d = make_track(tmp_path, "d.mp3")
    (tmp_path / "c.lrc").write_text("[00:01.00]这里的头发很干净\n", encoding="utf-8")
    window.playlist.set_tracks([track_a, track_b, track_c, track_d])

    # a：本机生成；b：本机生成 + 用户手改过；d：联网歌词
    window.playlist.current_index = 0
    window._write_generated_lyrics(audio_a, [(1.0, "这里的头发")])
    window._write_generated_lyrics(audio_b, [(1.0, "这里的头发")])
    assert window.lyrics.set_edited(audio_b) is True
    window.lyrics.write_text(
        audio_d, "[00:01.00]这里的头发\n", state=lyr_store.STATE_ONLINE
    )

    # c：旁边 .lrc 抄进来的
    window.playlist.current_index = 2
    window._sync_lyrics()
    assert window.lyrics.state(audio_c) == lyr_store.STATE_SIDECAR

    before = {
        audio_a: open(window.lyrics.lrc_path(audio_a), "rb").read(),
        audio_b: open(window.lyrics.lrc_path(audio_b), "rb").read(),
        audio_c: open(window.lyrics.lrc_path(audio_c), "rb").read(),
        audio_d: open(window.lyrics.lrc_path(audio_d), "rb").read(),
    }
    window.cfg.set("lyrics_script", "traditional")
    window._apply_lyrics_settings()

    for audio, raw in before.items():
        assert open(window.lyrics.lrc_path(audio), "rb").read() == raw
    assert "这里的头发" in _mirror_text(window, audio_a)
    assert "已把" not in window.status_label.text(), "改字形设置不该出现“转换了 N 份”的回执"
    assert not hasattr(window, "_lyrics_offset_for")
    assert "lyrics_delay" not in window.cfg.data


def test_manual_script_toggle_saves_edited_copy_and_toggles_back(window, tmp_path):
    """歌词卡片「繁简体转换」：按文字自身方向转当前这首，另存手改副本，再点转回去（T135）。

    三条底线：
    1. 源目录的 `.lrc` 与程序镜像的原版一个字节都不动，只写 `歌名.edited.lrc`；
    2. 时间轴 / 元数据 `[ti:]` / `[offset:]` 与 LRC 结构原样保留；
    3. 再点一次在**同一份** `.edited.lrc` 上转回另一种字形，原版仍在、可恢复。
    """
    track, audio = make_track(tmp_path, "song.mp3")
    sidecar = tmp_path / "song.lrc"
    source_text = (
        "[ti:测试歌]\n[offset:+250]\n"
        "[00:01.00]这里的头发很干净\n[00:05.00]我们今天去台北\n"
    )
    sidecar.write_text(source_text, encoding="utf-8")
    source_raw = sidecar.read_bytes()
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window.lyrics.state(audio) == lyr_store.STATE_SIDECAR
    base_text = _mirror_text(window, audio)

    assert window.convert_lyrics_script() is True
    edited_path = window.lyrics.lrc_path(audio)
    assert edited_path.endswith("song.edited.lrc")
    assert window.lyrics.base_path(audio).endswith("song.lrc")
    assert window.lyrics.entry(audio)["edited"] is True
    assert window.lyrics.entry(audio)["base_rel"]
    assert window.lyrics.state(audio) == lyr_store.STATE_SIDECAR
    assert open(window.lyrics.base_path(audio), encoding="utf-8-sig").read() == base_text, (
        "原版镜像不能动"
    )
    assert sidecar.read_bytes() == source_raw, "用户音乐目录里的 .lrc 一个字节都不能动"

    converted = open(edited_path, encoding="utf-8-sig").read()
    assert "[ti:测试歌]" in converted and "[offset:+250]" in converted
    assert "[00:01.00]" in converted and "[00:05.00]" in converted
    assert "這裏的頭髮很乾淨" in converted
    assert "我們今天去臺北" in converted
    assert "这里的头发" not in converted
    assert "繁体中文" in window.status_label.text()
    assert "手改副本" in window.status_label.text()
    assert "這裏的頭髮" in window.lyrics_panel.lyrics().plain_text()

    # 再点一次：同一份 .edited.lrc 转回简体（不是又生一份新文件）
    assert window.convert_lyrics_script() is True
    assert window.lyrics.lrc_path(audio) == edited_path
    again = open(edited_path, encoding="utf-8-sig").read()
    assert "这里的头发很干净" in again
    assert "我们今天去台北" in again
    assert "[ti:测试歌]" in again and "[offset:+250]" in again
    assert "简体中文" in window.status_label.text()
    assert "这里的头发" in window.lyrics_panel.lyrics().plain_text()
    assert open(window.lyrics.base_path(audio), encoding="utf-8-sig").read() == base_text

    # 原版随时可恢复：指回原版、记录不再 edited，原版内容仍是原文
    assert window.lyrics.restore_original(audio) is True
    assert window.lyrics.lrc_path(audio) == window.lyrics.base_path(audio)
    assert window.lyrics.entry(audio)["edited"] is False
    assert "这里的头发" in _mirror_text(window, audio)


def test_manual_script_convert_refuses_english_kana_and_ambiguous(window, tmp_path):
    """自动方向判断守门：纯英文 / 日文假名 / 简繁打平都不动歌词、不写手改副本（T135）。"""
    cases = (
        ("en.mp3", "en.lrc", "[00:01.00]Baby don't go 2026 (ok)\n", "没有中文"),
        ("jp.mp3", "jp.lrc", "[00:01.00]こんにちは 世界\n", "日文假名"),
        ("ko.mp3", "ko.lrc", "[00:01.00]안녕하세요 世界\n", "韩文"),
        ("tie.mp3", "tie.lrc", "[00:01.00]发 發\n", "无法判断"),
    )
    for audio_name, lrc_name, text, expected in cases:
        folder = tmp_path / audio_name.replace(".mp3", "")
        folder.mkdir()
        track, audio = make_track(folder, audio_name)
        (folder / lrc_name).write_text(text, encoding="utf-8")
        window.playlist.set_tracks([track])
        window.playlist.current_index = 0
        window._sync_lyrics()
        assert window.convert_lyrics_script() is False
        assert expected in window.status_label.text()
        assert window.lyrics.entry(audio).get("edited") is not True
        assert not window.lyrics.lrc_path(audio).endswith(".edited.lrc")


def test_lyrics_job_reads_script_setting_at_task_start_and_defaults_to_simplified(tmp_path):
    """T135：本机识别任务默认写简体、任务开始时定死字形；改设置不影响已起的任务。"""
    from symmix.ui.lyrics_job import LyricsJob

    _track, audio = make_track(tmp_path, "job.mp3")
    default_job = LyricsJob(audio)
    assert default_job.script == "simplified"
    traditional_job = LyricsJob(audio, script="traditional")
    assert traditional_job.script == "traditional"
    assert LyricsJob(audio, script="bogus").script == "simplified"

    # 逐句流式过滤后再转换：同一份识别文本按任务自己的字形写出
    accepted: list[tuple[float, str]] = []
    traditional_job.partial.connect(lambda rows: accepted.append(rows[-1]))
    traditional_job._stream(1.0, "这里的头发很干净")
    assert traditional_job.lines == [(1.0, "這裏的頭髮很乾淨")]


def test_convert_lyric_text_preserves_lrc_structure_and_metadata():
    """T135：手动转换只动歌词正文，时间标签 / 元数据 / 换行 / 词级标签位置原样保留。"""
    from symmix import lyrics as lrc
    from symmix import zhconv

    raw = (
        "[ti:测试歌]\n"
        "[ar:歌手]\n"
        "[offset:+250]\n"
        "[00:01.00]这里的头发很干净\n"
        "[00:02.00][00:10.00]重复副歌\n"
        "  无时间轴的散行\n"
        "\n"
    )
    out = lrc.convert_lyric_text(raw, zhconv.to_traditional)
    assert out == (
        "[ti:测试歌]\n"
        "[ar:歌手]\n"
        "[offset:+250]\n"
        "[00:01.00]這裏的頭髮很乾淨\n"
        "[00:02.00][00:10.00]重複副歌\n"
        "  無時間軸的散行\n"
        "\n"
    )


def test_global_offset_removed_so_every_source_follows_its_own_timeline(
    window, tmp_path
):
    """T136：全局时间偏移删掉后，本机生成 / 内嵌 / 旁挂 / 手改副本都按原时间轴走。"""
    gen, audio_gen = make_track(tmp_path, "gen.mp3")
    embedded, audio_emb = make_track(tmp_path, "embedded.mp3")
    sidecar, audio_side = make_track(tmp_path, "side.mp3")
    edited, audio_edit = make_track(tmp_path, "edited.mp3")
    window.playlist.set_tracks([gen, embedded, sidecar, edited])

    def exact_line_after_sync(index: int, at: float) -> int:
        window.playlist.current_index = index
        window._sync_lyrics(force=True)
        window.lyrics_panel.set_position(at)
        return window.lyrics_panel.current_line()

    # 本机生成：第 10 秒那一句不再被全局后推
    window._write_generated_lyrics(audio_gen, [(10.0, "生成的一句")])
    assert exact_line_after_sync(0, 10.0) == 0

    # 内嵌歌词：原时间轴
    window.lyrics.write_text(
        audio_emb, "[00:10.00]内嵌一句\n", state=lyr_store.STATE_EMBEDDED,
        origin=audio_emb, force=True,
    )
    assert exact_line_after_sync(1, 10.0) == 0

    # 旁挂 .lrc：原时间轴
    (tmp_path / "side.lrc").write_text("[00:10.00]旁挂一句\n", encoding="utf-8")
    assert exact_line_after_sync(2, 10.0) == 0

    # 本机生成 + 手改副本：原时间轴
    window.playlist.current_index = 3
    window._write_generated_lyrics(audio_edit, [(10.0, "原词")])
    window.lyrics.write_edit_text(
        audio_edit, "[00:10.00]手改的一句\n", state=lyr_store.STATE_GENERATED
    )
    assert exact_line_after_sync(3, 10.0) == 0
    assert not hasattr(window.lyrics_panel, "set_offset")


def test_old_static_embedded_mirror_is_upgraded_to_timed(window, tmp_path, monkeypatch):
    """旧版本把带时间轴的 USLT 写成了静态镜像：再读到它时要自动升级成带时间轴（T122 续）。"""
    from symmix.lyrics import Lyrics, LyricLine

    track, audio = make_track(tmp_path, "歌曲V.mp3")
    window.lyrics.write_text(
        audio,
        "[ti:歌曲V]\n[00:02.00]歌曲V\n[00:10.24]示例歌词第一句\n",
        state=lyr_store.STATE_EMBEDDED, origin=audio, force=True,
    )
    upgraded = Lyrics(
        lines=[LyricLine(2.0, "歌曲V"), LyricLine(10.24, "示例歌词第一句")],
        timed=True, source="embedded",
    )
    monkeypatch.setattr(mw_module.lrc, "read_embedded", lambda path: upgraded)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0

    window._sync_lyrics(force=True)
    assert window.lyrics_panel.state() == "timed"
    assert window.lyrics_panel.lyrics().lines[1].time == pytest.approx(10.24)
    assert window.lyrics.state(audio) == lyr_store.STATE_EMBEDDED


def test_switching_track_keeps_the_running_recognition_and_starts_the_new_one(
    window, tmp_path, monkeypatch
):
    """T121：切歌**不叫停**上一首（它在后台继续到 100%），新歌另开一路。

    旧行为（T119）是 `requestInterruption()` 杀旧任务：用户切到 B 再切回 A，
    A 的分析进度全丢、只能从 0 重跑（用户实测的痛点）。
    """
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")

    class FakeJob:
        path = audio_a

        def __init__(self) -> None:
            self.interrupted = False

        def isRunning(self) -> bool:            # noqa: N802 - 模拟 QThread
            return True

        def requestInterruption(self) -> None:  # noqa: N802 - 模拟 QThread
            self.interrupted = True

    fake = FakeJob()
    window._lyrics_jobs = {window._lyrics_key(audio_a): fake}
    monkeypatch.setattr(mw_module.asr, "ready", lambda: True)
    launched: list[tuple] = []
    monkeypatch.setattr(
        window, "_launch_lyrics_job",
        lambda path, force=False: launched.append((path, force)),
    )

    window._maybe_auto_lyrics(audio_b, None, False)

    assert fake.interrupted is False, "切歌不许叫停上一首"
    assert launched == [(audio_b, False)], "默认并行 2 路：新歌应该立刻开一路"
    assert window._lyrics_jobs[window._lyrics_key(audio_a)] is fake


def test_parallel_limit_queues_extra_songs_and_pumps_them_when_a_slot_frees(
    window, tmp_path, monkeypatch
):
    """T121：并行数满员就排队；任一路 finished 之后按先后顺序接着起。"""
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    window.cfg.set("lyrics_parallel", 1)
    window.playlist.set_tracks([track_a, track_b])
    window.playlist.current_index = 1

    class FakeJob:
        path = audio_a

        def isRunning(self) -> bool:            # noqa: N802
            return True

        def requestInterruption(self) -> None:  # noqa: N802
            pass

    fake = FakeJob()
    window._lyrics_jobs = {window._lyrics_key(audio_a): fake}
    monkeypatch.setattr(mw_module.asr, "ready", lambda: True)
    launched: list[tuple] = []
    monkeypatch.setattr(
        window, "_launch_lyrics_job",
        lambda path, force=False: launched.append((path, force)),
    )

    window._maybe_auto_lyrics(audio_b, None, False)
    assert launched == []
    assert window._lyrics_queued(audio_b) is True
    assert window._lyrics_job_for(audio_b) is None    # 不能同时跑第二路
    assert "排队等待" in window.lyrics_panel.hint()

    # 旧任务退出（被叫停的也会走 finished）→ 队列里的 B 立刻起
    monkeypatch.setattr(mw_module.MainWindow, "sender", lambda self: fake)
    window._lyrics_job_finished()
    assert launched == [(audio_b, False)]
    assert window._lyrics_queued(audio_b) is False
    assert window._lyrics_jobs == {}


def test_current_song_stays_in_queue_and_counts_songs_ahead_dynamically(
    window, tmp_path, monkeypatch
):
    """T124：等待队列不插队，前面还有几首 = 正在跑 + 更早排队，完成一首就减 1。

    用户实测 3 路并行 + 3 首排队时，当前曲目排第 6 位却显示“前面还有 3 首”；
    这里钉住 FIFO 顺位（3 在跑 + 2 更早排队 → 5 首），以及前面完成一首后
    面板提示和左下角“排队 N 首”都动态减 1，不打断任何正在跑的任务。
    """
    tracks = []
    audios = []
    for name in ("a1.mp3", "a2.mp3", "a3.mp3", "b1.mp3", "b2.mp3", "c.mp3"):
        track, audio = make_track(tmp_path, name)
        tracks.append(track)
        audios.append(audio)
    audio_a1, audio_a2, audio_a3, audio_b1, audio_b2, audio_c = audios
    window.cfg.set("lyrics_parallel", 3)
    window.playlist.set_tracks(tracks)
    window.playlist.current_index = len(tracks) - 1       # 当前播放 C（第 6 位）

    class FakeJob:
        def __init__(self, path: str) -> None:
            self.path = path

        def isRunning(self) -> bool:            # noqa: N802
            return True

        def requestInterruption(self) -> None:  # noqa: N802
            pass

    jobs = {window._lyrics_key(p): FakeJob(p) for p in (audio_a1, audio_a2, audio_a3)}
    window._lyrics_jobs = dict(jobs)
    window._lyrics_queue = [(audio_b1, False), (audio_b2, False), (audio_c, False)]
    monkeypatch.setattr(mw_module.asr, "ready", lambda: True)

    window._sync_lyrics()

    assert window._lyrics_queue == [
        (audio_b1, False), (audio_b2, False), (audio_c, False)
    ], "当前曲目排在第 6 位就保持第 6 位，不许插到队首"
    assert all(window._lyrics_jobs[k] is job for k, job in jobs.items())
    hint = window.lyrics_panel.hint()
    assert "排队等待" in hint and "前面还有 5 首" in hint, (
        f"3 路在跑 + 2 首更早排队，前面应有 5 首：{hint!r}"
    )

    # 左下角汇总只报“排队 N 首”，不再重复容易算错的“当前曲目前面还有 M 首”
    window._lyrics_status_tick()
    text = window.status_label.text()
    assert "歌词识别进行中：3 首" in text
    assert "排队 3 首" in text
    assert "当前曲目前面" not in text

    # 前面完成一首：b1 接着起（3 路仍满员），当前曲目前面变成 4 首、排队变成 2 首
    launched: list[tuple] = []

    def fake_launch(path: str, force: bool = False) -> None:
        launched.append((path, force))
        window._lyrics_jobs[window._lyrics_key(path)] = FakeJob(path)

    monkeypatch.setattr(window, "_launch_lyrics_job", fake_launch)
    monkeypatch.setattr(mw_module.MainWindow, "sender", lambda self: jobs[
        window._lyrics_key(audio_a1)
    ])
    window._lyrics_job_finished()

    assert launched == [(audio_b1, False)]
    assert window._lyrics_queue == [(audio_b2, False), (audio_c, False)]
    assert window._lyrics_jobs[window._lyrics_key(audio_a2)] is jobs[
        window._lyrics_key(audio_a2)
    ], "正在跑的任务不许被叫停"
    hint = window.lyrics_panel.hint()
    assert "前面还有 4 首" in hint, f"完成一首后 N 要减 1：{hint!r}"
    text = window.status_label.text()
    assert "排队 2 首" in text
    assert "当前曲目前面" not in text


def test_lyrics_status_summary_yields_to_temp_message_then_resumes_and_clears(
    window, tmp_path
):
    """左下角歌词汇总要“定时汇总 / 临时让位 / 过后接回 / 没任务就收起”。"""
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    track_c, audio_c = make_track(tmp_path, "c.mp3")
    window.playlist.set_tracks([track_a, track_b, track_c])
    window.playlist.current_index = 2

    class FakeJob:
        def __init__(self, path: str) -> None:
            self.path = path

        def isRunning(self) -> bool:            # noqa: N802
            return True

        def requestInterruption(self) -> None:  # noqa: N802
            pass

    key_a = window._lyrics_key(audio_a)
    key_b = window._lyrics_key(audio_b)
    window._lyrics_jobs = {key_a: FakeJob(audio_a), key_b: FakeJob(audio_b)}
    window._lyrics_progress_by_path = {key_a: 41, key_b: 18}
    window._lyrics_queue = [(audio_c, False)]

    window._lyrics_status_tick()
    text = window.status_label.text()
    assert "歌词识别进行中：2 首" in text
    assert "a 41%" in text and "b 18%" in text
    assert "排队 1 首" in text
    assert "当前曲目前面" not in text

    # 别的操作临时占用：期间定时刷新不许把它冲掉
    window.set_status("正在检查目录并重新扫描…", seconds=0.15)
    window._lyrics_status_tick()
    assert window.status_label.text() == "正在检查目录并重新扫描…"

    # 占用时间过了：定时器到点调用的就是 `_refresh_status`，歌词汇总自己接回来
    window._refresh_status()
    assert "歌词识别进行中" in window.status_label.text(), "临时消息到点要把歌词进度接回来"
    assert "a 41%" in window.status_label.text()

    # seconds=0 钉住的错误消息不能被进度冲掉（不变量 6）
    window.set_status("删除失败：文件还在硬盘上", seconds=0)
    window._lyrics_status_tick()
    assert window.status_label.text() == "删除失败：文件还在硬盘上"

    # 没有歌词进程了：不再占用状态栏，整行收起
    window._lyrics_jobs.clear()
    window._lyrics_queue.clear()
    window.set_status("", seconds=0.01)         # 模拟那条钉住的消息被撤掉
    window._lyrics_status_tick()
    assert window.status_label.text() == ""
    assert window.status_label.isHidden()


def test_background_finish_writes_its_lyrics_without_stealing_the_current_screen(
    window, tmp_path
):
    """T121：A 在后台跑完时 B 正在听 —— A 的歌词落盘，但 B 的屏幕 / 状态不被顶掉。"""
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    window.playlist.set_tracks([track_a, track_b])
    window.playlist.current_index = 1
    window._sync_lyrics()
    assert window.lyrics_panel.state() == "empty"

    window._lyrics_job_done({
        "path": audio_a, "ok": True, "force": False, "ratio": 0.8,
        "segments": [(1.0, "A 后台听着的一句"), (3.0, "第二句")],
    })

    mirror = window.lyrics.lrc_path(audio_a)
    assert mirror and os.path.isfile(mirror)
    with open(mirror, encoding="utf-8-sig") as fh:
        assert "A 后台听着的一句" in fh.read()
    assert window.lyrics.state(audio_a) == lyr_store.STATE_GENERATED
    # 当前是 B：面板不能被 A 的歌词换掉
    assert window.lyrics_panel.state() == "empty"
    assert window.lyrics_panel.has_lyrics() is False

    # 切回 A：刚在后台生成的歌词立刻就能看见
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window.lyrics_panel.state() == "timed"
    assert "A 后台听着的一句" in window.lyrics_panel.lyrics().plain_text()


def test_background_progress_does_not_overwrite_the_current_song_progress(window, tmp_path):
    """T121：后台那几路的进度只记在自己那一格，不能抢当前歌曲的进度条 / 状态行。"""
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    window.playlist.set_tracks([track_a, track_b])
    window.playlist.current_index = 1

    window._lyrics_progress(64, audio_a)
    assert window.lyrics_panel.progress() == -1
    assert "64" not in window.status_label.text()

    window._lyrics_progress(23, audio_b)
    assert window.lyrics_panel.progress() == 23
    assert "23" in window.status_label.text()
    assert "b" in window.status_label.text()        # 带歌名，方便对上当前曲目
    assert window._lyrics_progress_by_path[window._lyrics_key(audio_a)] == 64


def test_english_titles_use_auto_language_and_english_prompt(window, tmp_path):
    """T121：英文歌用 `-l auto` 与英文提示词；中文歌仍 `zh`（`auto` 在中文歌会猜成 la）。"""
    _track_en, audio_en = make_track(tmp_path, "222.Song A-Artist A.mp3")
    _track_zh, audio_zh = make_track(tmp_path, "歌曲H-人物N.mp3")

    assert window._lyrics_language(audio_en) == mw_module.asr.AUTO_LANGUAGE
    assert window._lyrics_language(audio_zh) == mw_module.asr.LANGUAGE
    prompt_en = window._lyrics_prompt(audio_en)
    assert "普通话" not in prompt_en
    assert "Song A" in prompt_en
    assert "普通话歌曲" in window._lyrics_prompt(audio_zh)


def test_lyrics_parallel_setting_defaults_to_two_and_clamps_old_config(tmp_path):
    """T121：`lyrics_parallel` 默认 2（1~5）；老配置里手改越界也夹回来。"""
    path = tmp_path / "config.json"
    cfg = Config(str(path))
    assert cfg.get("lyrics_parallel") == 2

    path.write_text(json.dumps({"version": 12, "lyrics_parallel": 99}), encoding="utf-8")
    cfg = Config(str(path))
    assert cfg.get("lyrics_parallel") == 5
    assert cfg.get("version") == DEFAULTS["version"]

    path.write_text(json.dumps({"version": 12, "lyrics_parallel": 0}), encoding="utf-8")
    assert Config(str(path)).get("lyrics_parallel") == 1


def test_progress_shows_up_on_the_panel_and_in_the_status_line(window, tmp_path):
    """识别进度两处都要写，而且状态行要带歌名（T122 续）。

    只写百分比时，后台同时跑别的歌、或切歌残留上一首进度，用户根本分不清
    这个 72% 是哪一首的；面板和状态行也会看起来“一个 0%、一个 72%”。
    """
    track, audio = make_track(tmp_path, "Song A.mp3")
    track.title = "Song A"
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0

    window._lyrics_progress(37, audio)
    assert window.lyrics_panel.progress() == 37
    text = window.status_label.text()
    assert "37" in text
    assert "Song A" in text


def test_switching_tracks_drops_the_previous_progress_status(window, tmp_path):
    """切到另一首歌时，上一首留在状态栏里的进度必须收掉，面板也要清空（T122 续）。"""
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    window.playlist.set_tracks([track_a, track_b])
    window.playlist.current_index = 0

    window._lyrics_progress(72, audio_a)
    assert "72" in window.status_label.text()
    assert "a" in window.status_label.text()

    window.playlist.current_index = 1
    window._sync_lyrics()
    assert window.lyrics_panel.progress() == -1
    assert "72" not in window.status_label.text()
    assert window.status_label.text() == ""


def test_sync_while_current_song_is_recognizing_keeps_panel_and_status_in_step(
    window, tmp_path
):
    """切到一首正在识别的歌：面板和状态行必须显示同一个百分比、同一首歌名（T122 续）。"""
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    track_b.title = "B 歌"
    window.playlist.set_tracks([track_a, track_b])

    class FakeJob:
        path = audio_b

        def isRunning(self) -> bool:            # noqa: N802 - 模拟 QThread
            return True

    key_b = window._lyrics_key(audio_b)
    window._lyrics_jobs[key_b] = FakeJob()
    window._lyrics_progress_by_path[key_b] = 42
    window.playlist.current_index = 1
    window._sync_lyrics()

    assert window.lyrics_panel.progress() == 42
    text = window.status_label.text()
    assert "42" in text and "B 歌" in text


def test_regenerate_says_why_instead_of_doing_nothing(window, tmp_path):
    """「重新生成歌词」的三条闸门都要把原因说清，一条模态框都不许弹（T119）。"""
    # 1) 没有正在播放的歌
    assert window.regenerate_lyrics() is False
    assert "没有正在播放的歌曲" in window.status_label.text()

    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0

    # 2) 歌词功能没开
    window.cfg.set("lyrics_enabled", False)
    window.cfg.set("lyrics_show", False)
    assert window.regenerate_lyrics() is False
    assert "开启歌词功能" in window.status_label.text()

    # 3) 组件没装好：自动开始补下，并说清"装好之后重新点一次"
    window.cfg.set("lyrics_enabled", True)
    window.cfg.set("lyrics_show", True)
    assert window.regenerate_lyrics() is False
    assert "识别组件还没装好" in window.status_label.text()
    assert "1040" in window.status_label.text()


def test_reference_folder_lyrics_are_reused_and_source_is_reported(window, tmp_path):
    """T121 续：配置参考歌词目录后按歌名找到现成 `.lrc`，面板写明来源、状态说不用分析。"""
    track, audio = make_track(tmp_path, "Song A.mp3")
    ref_dir = tmp_path / "reference"
    (ref_dir / "nested").mkdir(parents=True)
    ref_file = ref_dir / "nested" / "Song A.lrc"
    ref_text = "[00:02.00]参考目录里的一句\n"
    ref_file.write_text(ref_text, encoding="utf-8")
    window.cfg.set("lyrics_ref_root", str(ref_dir))
    window._apply_lyrics_settings()
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()

    assert window.lyrics.state(audio) == lyr_store.STATE_REFERENCE
    assert window.lyrics.entry(audio)["origin"] == str(ref_file)
    assert window.lyrics_panel.state() == "timed"
    assert "参考歌词目录" in window.lyrics_panel.source()
    assert "Song A.lrc" in window.lyrics_panel.source()
    assert "已复用参考歌词目录" in window.status_label.text()
    assert "不需要重新分析" in window.status_label.text()
    assert ref_file.read_text(encoding="utf-8") == ref_text
    assert window.lyrics.lrc_path(audio).startswith(str(tmp_path / "data" / "lyrics"))


def test_ambiguous_reference_candidates_are_skipped_with_a_notice(window, tmp_path, monkeypatch):
    """T132：参考目录同名候选分不清时不随便挑一份，状态行与面板都要说明原因。"""
    track, audio = make_track(tmp_path, "track.mp3")
    track.title = "同名"
    ref_dir = tmp_path / "reference"
    for folder in ("a", "b"):
        path = ref_dir / folder / "同名.lrc"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("[00:02.00]候选歌词\n", encoding="utf-8")
    window.cfg.set("lyrics_ref_root", str(ref_dir))
    window._apply_lyrics_settings()
    # 这一条只验参考目录的歧义提示，别让无头环境真去起识别 / 下载组件。
    monkeypatch.setattr(window, "_maybe_download_lyrics_components", lambda: False)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()

    assert window.lyrics.state(audio) != lyr_store.STATE_REFERENCE
    assert window.lyrics_panel.has_lyrics() is False
    assert window._lyrics_ref_ambiguous_count == 2
    text = window.status_label.text()
    assert "同名候选" in text and "2" in text
    assert "没有自动采用" in text

    window._clear_lyrics_wait()
    monkeypatch.setattr(window, "_lyrics_ready", lambda *a, **k: True)
    hint = window._lyrics_empty_hint()
    assert "同名候选" in hint and "2" in hint


def test_embedded_lyrics_are_reused_with_a_notice(window, tmp_path, monkeypatch):
    """歌曲自带内嵌歌词：自动复用并提醒"不用重新分析"，不起识别线程。"""
    from symmix.lyrics import Lyrics, LyricLine

    track, audio = make_track(tmp_path, "song.mp3")
    embedded = Lyrics(lines=[LyricLine(1.0, "文件自带的一句")], timed=True)
    monkeypatch.setattr(mw_module.lrc, "read_embedded", lambda path: embedded)
    started = []
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append(1))
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()

    assert window.lyrics.state(audio) == lyr_store.STATE_EMBEDDED
    assert "内嵌" in window.lyrics_panel.source()
    assert "不需要重新分析" in window.status_label.text()
    assert started == []


def test_regenerate_asks_and_can_choose_program_analysis(window, tmp_path, monkeypatch):
    """点「重新生成」时，有自带歌词也弹选择；用户选分析就真的重新分析。"""
    from symmix.lyrics import Lyrics, LyricLine

    track, audio = make_track(tmp_path, "song.mp3")
    embedded = Lyrics(lines=[LyricLine(1.0, "文件自带的一句")], timed=True)
    monkeypatch.setattr(mw_module.lrc, "read_embedded", lambda path: embedded)
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(mw_module.asr, "ready", lambda: True)
    seen: list[list[str]] = []

    def fake_ask(path, options):
        seen.append([kind for kind, _payload in options])
        return "analyze"

    monkeypatch.setattr(window, "_ask_regenerate_choice", fake_ask)
    started: list[tuple] = []
    monkeypatch.setattr(
        window, "_start_lyrics_job",
        lambda path, force=False, restart=False: started.append((path, force, restart)),
    )
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0

    assert window.regenerate_lyrics() is True
    assert seen and seen[0][0] == "local"
    assert "online" in seen[0] and "analyze" in seen[0]
    assert started == [(audio, True, True)]
    assert "正在重新生成" in window.status_label.text()


def test_regenerate_choice_can_pick_reference_without_analysis(window, tmp_path, monkeypatch):
    """选择「参考歌词目录里的」时直接复制现成歌词，不启动识别。"""
    track, audio = make_track(tmp_path, "Song A.mp3")
    ref_dir = tmp_path / "reference"
    ref_dir.mkdir()
    ref_file = ref_dir / "Song A.lrc"
    ref_file.write_text("[00:02.00]参考目录里的一句\n", encoding="utf-8")
    window.cfg.set("lyrics_ref_root", str(ref_dir))
    window._apply_lyrics_settings()
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(window, "_ask_regenerate_choice", lambda path, options: "reference")
    started = []
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append(1))
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0

    assert window.regenerate_lyrics() is True
    assert started == []
    assert window.lyrics.state(audio) == lyr_store.STATE_REFERENCE
    assert "参考歌词目录" in window.lyrics_panel.source()
    assert "没有重新识别" in window.status_label.text()


def test_regenerate_cancel_keeps_current_lyrics(window, tmp_path, monkeypatch):
    """选择框点「取消」：当前歌词一个字都不变，也不起识别线程。"""
    track, audio = make_track(tmp_path, "Song A.mp3")
    ref_dir = tmp_path / "reference"
    ref_dir.mkdir()
    (ref_dir / "Song A.lrc").write_text("[00:02.00]参考\n", encoding="utf-8")
    window.cfg.set("lyrics_ref_root", str(ref_dir))
    window._apply_lyrics_settings()
    window._write_generated_lyrics(audio, [(1.0, "程序生成的原词")])
    monkeypatch.setattr(mw_module, "headless", lambda: False)
    monkeypatch.setattr(window, "_ask_regenerate_choice", lambda path, options: "")
    started = []
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append(1))
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics(force=True)

    assert window.regenerate_lyrics() is False
    assert started == []
    assert window.lyrics.state(audio) == lyr_store.STATE_GENERATED
    assert "原词" in window.lyrics_panel.lyrics().plain_text()
    assert "已取消重新生成" in window.status_label.text()


def test_config_v13_migration_adds_reference_root(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"version": 13, "lyrics_ref_root": 42}), encoding="utf-8")
    cfg = Config(str(path))
    assert cfg.get("version") == DEFAULTS["version"]
    assert cfg.get("lyrics_ref_root") == ""


# -------------------------------------------- 开唱后再自动识别（lyrics_start_delay）
def test_lyrics_start_delay_defaults_to_15_and_old_config_is_clamped(tmp_path):
    """等待秒数默认 15、范围 10~30；老配置（没有这个键或手改越界）迁移时夹回来。"""
    cfg = Config(str(tmp_path / "default.json"))
    assert cfg.get("lyrics_start_delay") == 15
    for old, want in ((None, 15), (5, 10), (99, 30), ("oops", 15)):
        data = {"version": 14}
        if old is not None:
            data["lyrics_start_delay"] = old
        path = tmp_path / f"old_{old}.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        cfg = Config(str(path))
        assert cfg.get("version") == DEFAULTS["version"]
        assert cfg.get("lyrics_start_delay") == want


def test_no_lyrics_track_waits_for_playback_time_before_auto_recognition(
    window, tmp_path, monkeypatch
):
    """没歌词的歌切过去不立刻识别：先显示带秒数的持久提示，累计满才起任务。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    monkeypatch.setattr(mw_module.asr, "ready", lambda: True)
    started = []
    monkeypatch.setattr(window, "_start_lyrics_job", lambda path, force=False: started.append(path))

    window._sync_lyrics()
    assert started == []
    hint = window.lyrics_panel.hint()
    assert "15 秒" in hint and "自动" in hint
    assert window._lyrics_wait_key == window._lyrics_key(audio)
    assert window._lyrics_wait_elapsed == 0.0

    window._advance_lyrics_wait(7.0)
    assert started == []
    assert "8 秒" in window.lyrics_panel.hint()
    window._advance_lyrics_wait(7.9)
    assert started == []
    window._advance_lyrics_wait(0.1)
    assert started == [audio]


def test_lyrics_wait_freezes_while_paused_and_resets_on_stop(window, tmp_path, monkeypatch):
    """倒计时只累计**实际播放时间**：暂停冻结、停止清零（停止后再播要重新计满）。"""
    track, _audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    playing = [False]
    monkeypatch.setattr(
        type(window.engine), "is_playing", property(lambda self: playing[0]), raising=False
    )

    window._tick_lyrics_wait(10.0)
    assert window._lyrics_wait_elapsed == 0.0, "没在播放时一秒都不该累计"
    playing[0] = True
    window._tick_lyrics_wait(10.0)
    assert window._lyrics_wait_elapsed == pytest.approx(10.0)
    playing[0] = False
    window._tick_lyrics_wait(10.0)
    assert window._lyrics_wait_elapsed == pytest.approx(10.0), "暂停时倒计时必须冻结"

    window.stop()
    assert window._lyrics_wait_elapsed == 0.0, "停止后倒计时归零"
    assert "15 秒" in window.lyrics_panel.hint()


def test_switching_track_restarts_the_lyrics_wait_from_zero(window, tmp_path, monkeypatch):
    """切到另一首 / 重新点同一首：上一首的等待作废，新歌从头计 15 秒。"""
    track_a, _audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    window.playlist.set_tracks([track_a, track_b])
    window.playlist.current_index = 0
    window._sync_lyrics()
    window._advance_lyrics_wait(10.0)
    assert window._lyrics_wait_elapsed == pytest.approx(10.0)

    window.play_index(1, autoplay=False)
    assert window._lyrics_wait_key == window._lyrics_key(audio_b)
    assert window._lyrics_wait_elapsed == 0.0
    assert "15 秒" in window.lyrics_panel.hint()


def test_lyrics_wait_is_skipped_for_existing_lyrics_instrumental_and_exhausted(
    window, tmp_path
):
    """已经有歌词 / 已判纯音乐 / 失败到上限的曲目不用等（也不该挂倒计时）。"""
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    (tmp_path / "a.lrc").write_text("[00:01.00]已有词\n", encoding="utf-8")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    window.lyrics.mark_instrumental(audio_b, engine="whisper.cpp", confidence=0.0)
    track_c, audio_c = make_track(tmp_path, "c.mp3")
    for _ in range(3):
        window.lyrics.bump_attempts(audio_c)

    window.playlist.set_tracks([track_a, track_b, track_c])
    for index in (0, 1, 2):
        window.playlist.current_index = index
        window._sync_lyrics()
        assert window._lyrics_wait_key == "", f"第 {index} 首不该进入等待"


def test_changing_start_delay_takes_effect_immediately_for_a_pending_track(
    window, tmp_path, monkeypatch
):
    """设置里把等待时间改小，正在倒计时的那一首当场按新值判断（不用等下一拍轮询）。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    window._advance_lyrics_wait(12.0)
    started = []
    monkeypatch.setattr(mw_module.asr, "ready", lambda: True)
    monkeypatch.setattr(window, "_start_lyrics_job", lambda path, force=False: started.append(path))

    window.cfg.set("lyrics_start_delay", 10)
    window._apply_lyrics_settings()
    assert started == [audio]
    assert window._lyrics_wait_key == ""


def test_manual_regenerate_runs_immediately_without_waiting(window, tmp_path, monkeypatch):
    """手动点「重新生成」永远立刻开始，不理会自动识别的等待秒数。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window._lyrics_wait_key == window._lyrics_key(audio)
    started = []
    monkeypatch.setattr(mw_module.asr, "ready", lambda: True)
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append(a[0]))

    assert window.regenerate_lyrics() is True
    assert started == [audio]
    assert window._lyrics_wait_key == ""


def test_regenerate_while_recognizing_restarts_instead_of_refusing(window, tmp_path, monkeypatch):
    """T138：识别中（19%）点「重新生成」必须叫停旧任务并重排一次，不是回一句“等完成”。"""

    class FakeJob:
        def __init__(self, path: str) -> None:
            self.path = path
            self.interrupted = False

        def isRunning(self) -> bool:            # noqa: N802 - 模拟 QThread
            return True

        def requestInterruption(self) -> None:  # noqa: N802
            self.interrupted = True

    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    key = window._lyrics_key(audio)
    job = FakeJob(audio)
    window._lyrics_jobs[key] = job
    window._lyrics_job = job
    window._lyrics_progress_by_path[key] = 19
    window.lyrics_panel.set_progress(19)
    monkeypatch.setattr(window, "_lyrics_ready", lambda *a, **k: True)

    assert window.regenerate_lyrics() is True
    assert job.interrupted is True, "旧任务必须被叫停（不是让它继续跑完）"
    assert (audio, True) in window._lyrics_queue, "旧任务退出后要按 force=True 重跑这一首"
    assert window.lyrics_panel.progress() == 0
    assert "等完成后再重新生成" not in window.status_label.text()


# -------------------------------------------- 删除曲目时清理歌词任务与歌词文件
def test_deleting_analyzing_track_cancels_job_and_ignores_late_results(
    window, tmp_path, monkeypatch
):
    """正在识别歌词的曲目被删掉：任务要叫停，迟到的 done / 进度不许再写回歌词。"""
    monkeypatch.setenv("SYMMIX_TRASH", "0")
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, _audio_b = make_track(tmp_path, "b.mp3")
    window.playlist.set_tracks([track_a, track_b])
    window.playlist.current_index = 1          # 删的不是当前曲目，不触发自动接播

    class FakeJob:
        def __init__(self, path: str) -> None:
            self.path = path
            self.interrupted = False

        def isRunning(self) -> bool:            # noqa: N802 - 模拟 QThread
            return True

        def requestInterruption(self) -> None:  # noqa: N802
            self.interrupted = True

    job = FakeJob(audio_a)
    key = window._lyrics_key(audio_a)
    window._lyrics_jobs[key] = job
    window._lyrics_job = job
    window._lyrics_progress_by_path[key] = 55

    window.delete_track(0)

    assert not os.path.exists(audio_a)
    assert job.interrupted is True, "正在跑的识别线程必须被叫停"
    assert key not in window._lyrics_jobs
    assert key not in window._lyrics_progress_by_path
    assert window._lyrics_job is None
    assert key in window._lyrics_cancelled

    # 线程退出前迟到的结果 / 进度：一律忽略，不能在歌词目录里长出新文件
    window._lyrics_progress(88, audio_a)
    window._lyrics_job_done({
        "path": audio_a, "ok": True, "force": False, "ratio": 0.8,
        "segments": [(1.0, "删掉的歌不该留下这句")],
    })
    assert window.lyrics.entry(audio_a) is None
    assert window.lyrics.lrc_path(audio_a) == ""
    assert key not in window._lyrics_progress_by_path


def test_deleting_queued_or_waiting_track_clears_pending_lyrics_work(
    window, tmp_path, monkeypatch
):
    """排队中 / 开唱后等待倒计时的曲目被删掉：队列项与倒计时都要一起撤掉。"""
    monkeypatch.setenv("SYMMIX_TRASH", "0")
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    window.playlist.set_tracks([track_a, track_b])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window._lyrics_wait_key == window._lyrics_key(audio_a)
    window._lyrics_queue = [(audio_a, False), (audio_b, False)]

    started = []
    monkeypatch.setattr(mw_module.asr, "ready", lambda: True)
    monkeypatch.setattr(window, "_start_lyrics_job", lambda *a, **k: started.append(a[0]))

    # 删掉排队中的 B：队列里只剩 A
    window.delete_track(window.playlist.index_of(audio_b))
    assert [p for p, _force in window._lyrics_queue] == [audio_a]

    # 再删掉正在倒计时的 A（当前曲目）：队列、倒计时都清空，之后也不会起任务
    window.delete_track(window.playlist.index_of(audio_a))
    assert window._lyrics_queue == []
    assert window._lyrics_wait_key == ""
    assert window._lyrics_wait_path == ""
    assert window._advance_lyrics_wait(999.0) is False
    assert started == []


def test_deleting_analyzed_track_purges_records_and_all_lyric_files(
    window, tmp_path, monkeypatch
):
    """分析过的曲目被删掉：记录（有词 / 手改 / 纯音乐 / 失败）和歌词文件全部清空。"""
    monkeypatch.setenv("SYMMIX_TRASH", "0")
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    track_b, audio_b = make_track(tmp_path, "b.mp3")
    track_c, audio_c = make_track(tmp_path, "c.mp3")
    track_d, audio_d = make_track(tmp_path, "d.mp3")
    track_e, audio_e = make_track(tmp_path, "e.mp3")
    window.playlist.set_tracks([track_a, track_b, track_c, track_d, track_e])
    window.playlist.current_index = 0

    mirror_a = window.lyrics.write_text(
        audio_a, "[00:01.00]机器生成的歌词\n", state=lyr_store.STATE_GENERATED
    )
    window.lyrics.write_text(
        audio_b, "[00:01.00]原词\n", state=lyr_store.STATE_GENERATED
    )
    mirror_b_edit = window.lyrics.write_edit_text(
        audio_b, "[00:01.00]用户改过的词\n", state=lyr_store.STATE_GENERATED
    )
    assert mirror_a and mirror_b_edit
    base_b = window.lyrics.base_path(audio_b)
    assert os.path.isfile(base_b) and os.path.isfile(mirror_b_edit)
    assert window.lyrics.mark_instrumental(audio_c, engine="whisper.cpp", confidence=0.0)
    for _ in range(lyr_store.MAX_ATTEMPTS):
        window.lyrics.bump_attempts(audio_d)
    assert window.lyrics.state(audio_d) == lyr_store.STATE_FAILED
    # E：手改后切回原版，手改副本已不在 rel 里，但删歌时仍要一起清掉
    window.lyrics.write_text(
        audio_e, "[00:01.00]原词\n", state=lyr_store.STATE_GENERATED
    )
    mirror_e_edit = window.lyrics.write_edit_text(
        audio_e, "[00:01.00]改过的词\n", state=lyr_store.STATE_GENERATED
    )
    assert window.lyrics.restore_original(audio_e) is True
    assert os.path.isfile(mirror_e_edit)

    # 从后往前删，避免删当前曲目时触发自动接播
    for path in (audio_e, audio_d, audio_c, audio_b, audio_a):
        index = window.playlist.index_of(path)
        assert index is not None
        window.delete_track(index)

    assert window.lyrics.sources == {}, "歌词清单元数据里不许留下已删曲目的记录"
    assert json.loads(open(window.lyrics.path, encoding="utf-8").read())["sources"] == {}
    assert not os.path.exists(mirror_a), "程序生成的歌词文件要删掉"
    assert not os.path.exists(mirror_b_edit), "用户 edit 后的歌词副本要删掉"
    assert not os.path.exists(base_b), "手改前的原版歌词也要一起删掉"
    assert not os.path.exists(mirror_e_edit), "恢复原版后留下的手改副本也要删掉"
    for path in (audio_a, audio_b, audio_c, audio_d, audio_e):
        assert window.lyrics.entry(path) is None


def test_external_file_deletion_is_caught_by_poll_health_check(
    window, tmp_path
):
    """用户在资源管理器里删掉文件（父目录还在）：轮询兜底叫停任务并清掉歌词。"""
    track_a, audio_a = make_track(tmp_path, "a.mp3")
    window.playlist.set_tracks([track_a])
    window.playlist.current_index = 0
    mirror = window.lyrics.write_text(
        audio_a, "[00:01.00]程序生成的词\n", state=lyr_store.STATE_GENERATED
    )
    assert mirror and os.path.isfile(mirror)

    class FakeJob:
        path = audio_a

        def __init__(self) -> None:
            self.interrupted = False

        def isRunning(self) -> bool:            # noqa: N802
            return True

        def requestInterruption(self) -> None:  # noqa: N802
            self.interrupted = True

    job = FakeJob()
    key = window._lyrics_key(audio_a)
    window._lyrics_jobs[key] = job

    os.remove(audio_a)
    window._check_lyrics_files_health()

    assert job.interrupted is True
    assert key not in window._lyrics_jobs
    assert window.lyrics.entry(audio_a) is None
    assert not os.path.exists(mirror)


def test_unplugged_directory_does_not_purge_lyrics(window, tmp_path):
    """整个目录连不上（拔盘 / 网络盘掉线）不算手工删歌：歌词记录与文件都要留着。"""
    folder = tmp_path / "removable"
    folder.mkdir()
    track, audio = make_track(folder, "a.mp3")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    mirror = window.lyrics.write_text(
        audio, "[00:01.00]盘回来还要用\n", state=lyr_store.STATE_GENERATED
    )
    assert mirror and os.path.isfile(mirror)

    os.remove(audio)
    os.rmdir(folder)                           # 整个目录都没了 = 盘不在
    window._check_lyrics_files_health()

    assert window.lyrics.entry(audio) is not None, "拔盘不该清掉歌词记录"
    assert os.path.isfile(mirror), "拔盘不该删掉歌词目录里的文件"
def test_lyrics_memory_cache_is_invalidated_when_the_audio_file_changes(window, tmp_path):
    """T131：同名音频被换成另一首歌时，内存缓存不能绕过 fresh() 继续拿旧歌词。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window.lyrics.write_text(audio, "[00:01.00]旧歌词\n", state=lyr_store.STATE_GENERATED)
    first = window._load_lyrics(audio)
    assert first is not None and "旧歌词" in first.plain_text()

    # 同名文件被替换：mtime / size 变了，缓存必须作废，旧记录也不再算 fresh。
    audio_path = tmp_path / "song.mp3"
    audio_path.write_bytes(b"ID3" + b"1" * 128)
    assert window._load_lyrics(audio) is None

    # 新歌词写进来（同样对不上旧缓存）：立刻能读到新的那一份。
    window.lyrics.write_text(
        audio, "[00:01.00]新歌词\n", state=lyr_store.STATE_GENERATED, force=True
    )
    again = window._load_lyrics(audio)
    assert again is not None and "新歌词" in again.plain_text()


def test_lyrics_index_save_failure_is_shown_to_the_user(window, tmp_path):
    """T131：歌词写好了但 index.json 存不下时，红条 + 状态栏要钉住说明原因。"""
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0

    def fail() -> bool:
        window.lyrics.last_error = "拒绝访问"
        return False

    window.lyrics.save = fail          # type: ignore[assignment]
    window._write_generated_lyrics(audio, [(1.0, "第一句")])

    assert "歌词对照表" in window.notice.text
    assert "拒绝访问" in window.notice.text
    assert "歌词对照表" in window.status_label.text()
    assert not window._status_timer.isActive(), "这是出错类回执，必须钉住（seconds=0）"
    assert window.lyrics.state(audio) == lyr_store.STATE_GENERATED


# ---------------------------------------------------------------- T172：歌词卡片文字随语言换
def test_t172_sidecar_source_line_follows_language_switch(window, tmp_path):
    """T172：切界面语言后歌词卡片左下角「来源：…」必须按新语言重拼。

    用户报的现象：把界面语言从中文切到英文后，面板上的四颗按钮都变英文了，
    唯独「来源：歌曲旁边的歌词文件：…」还是中文。根因是这一行由主窗口拼好整句
    推进面板（`set_source()` 只存字符串），`i18n.localize()` 扫不到面板属性，
    `LyricsPanel.retranslate()` 也只改按钮 —— 不重拼就永远停在切换前那门语言。
    """
    track, audio = make_track(tmp_path)
    (tmp_path / "song.lrc").write_text("[00:01.00]一句\n", encoding="utf-8")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    zh = window.lyrics_panel.source()
    assert "来源：" in zh and "歌曲旁边的歌词文件" in zh
    try:
        window.set_language(i18n.EN, save=False)
        en = window.lyrics_panel.source()
        assert en.startswith("Source:")
        assert "lyrics file next to the song" in en
        assert "来源" not in en and "歌曲旁边" not in en
        window.set_language(i18n.ZH, save=False)
        assert window.lyrics_panel.source() == zh
    finally:
        window.set_language(i18n.ZH, save=False)


def test_t172_generated_and_edited_source_lines_retranslate(window, tmp_path):
    """T172：本机识别生成 / 手改副本这两种来源说明也要跟着换语言（中 → 英 → 中）。"""
    track, audio = make_track(tmp_path)
    window.lyrics.write_text(
        audio, "[00:01.00]hello\n", state=lyr_store.STATE_GENERATED, engine="whisper"
    )
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    zh = window.lyrics_panel.source()
    assert "本机识别生成（whisper.cpp）" in zh
    try:
        window.set_language(i18n.EN, save=False)
        en = window.lyrics_panel.source()
        assert "recognized on this PC (whisper.cpp)" in en
        window.set_language(i18n.ZH, save=False)
        assert window.lyrics_panel.source() == zh

        # 手改副本：来源行写着「改自 <原来源>」，内外两层都要换语言
        window.lyrics.write_edit_text(
            audio, "[00:01.00]edited\n", state=lyr_store.STATE_GENERATED
        )
        window._sync_lyrics(force=True)
        zh_edit = window.lyrics_panel.source()
        assert "你修改的副本" in zh_edit and "本机识别生成" in zh_edit
        window.set_language(i18n.EN, save=False)
        en_edit = window.lyrics_panel.source()
        assert "your edited copy" in en_edit and "recognized on this PC" in en_edit
        window.set_language(i18n.ZH, save=False)
        assert window.lyrics_panel.source() == zh_edit
    finally:
        window.set_language(i18n.ZH, save=False)


def test_t172_empty_hint_retranslates_without_touching_status_or_wait(window, tmp_path):
    """T172：没有歌词时那句说明也要换语言，而且换语言不许写状态栏 / 重挂倒计时。

    那句说明同样是主窗口拼好推进面板的（`_lyrics_empty_hint()`）。修法只重拼两句
    文字、**不走 `_sync_lyrics()`**：后者会挂开唱后等待、刷行尾图标、写回执 ——
    单纯点一下语言按钮不该产生这些副作用。
    """
    track, audio = make_track(tmp_path)
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    window._sync_lyrics()
    assert window.lyrics_panel.has_lyrics() is False
    zh = window.lyrics_panel.hint()
    assert "再播放" in zh and "歌词" in zh
    wait_key = window._lyrics_wait_key
    wait_elapsed = window._lyrics_wait_elapsed
    jobs_before = dict(window._lyrics_jobs)
    window._refresh_status()
    status_before = window.status_label.text()
    hidden_before = window.status_label.isHidden()
    try:
        window.set_language(i18n.EN, save=False)
        en = window.lyrics_panel.hint()
        assert en != zh
        assert "No lyrics for this song yet" in en
        assert "再播放" not in en and "歌词" not in en
        assert window.status_label.text() == status_before, "换语言不许往状态栏写东西"
        assert window.status_label.isHidden() == hidden_before
        assert window._lyrics_wait_key == wait_key, "换语言不能重挂等待倒计时"
        assert window._lyrics_wait_elapsed == wait_elapsed
        assert dict(window._lyrics_jobs) == jobs_before, "换语言不该起识别任务"
        window.set_language(i18n.ZH, save=False)
        assert window.lyrics_panel.hint() == zh
    finally:
        window.set_language(i18n.ZH, save=False)


# ------------------------------------------------------------------ T175 联网纯音乐结论的本地抽样复核
def _verified_instrumental_dict() -> dict:
    """一条已经通过 T166 门槛（歌名吻合 + 5 秒时长容差）的联网纯音乐结论。"""
    from symmix import lyrics_online as lo

    c = lo.OnlineCandidate(
        source="lrclib", title="Sample Piece in A-flat major, No. 1",
        artist="Performer A", album="Complete Sample Pieces", duration=131.0,
        text="", timed=False, lines=[],
        artist_match=False, score=0.78, meta_score=0.78,
        instrumental_declared=True, instrumental=True,
        note={"kind": "instrumental", "online_artist": "Performer A"},
    )
    return c.to_dict()


def _stub_sample_start(window, monkeypatch, *, has_voice: bool, ok: bool = True,
                       calls: list | None = None) -> None:
    """把本地抽样复核线程换成同步替身：`start` 后立刻按给定结果回调。"""
    def fake_start(path, c, *, force=False, quiet=False):
        if calls is not None:
            calls.append((str(path), bool(force), bool(quiet)))
        key = window._lyrics_key(path)
        window._sample_pending[key] = (c.to_dict(), bool(force), bool(quiet))
        window._instrumental_sample_done({
            "path": str(path), "ok": bool(ok), "has_voice": bool(has_voice),
            "ratio": 0.2 if has_voice else 0.0, "ratios": [], "windows": [],
        })
        return True

    monkeypatch.setattr(window, "_start_instrumental_sample_check", fake_start)


def test_t175_online_instrumental_voice_found_continues_recognition(window, tmp_path, monkeypatch):
    """T175 用户实测《示例歌名辛》：联网记录过了 T166 门槛说「纯音乐」，但本机 50% 抽样听到了
    人声 —— 必须丢掉这条联网结论、绝不标纯音乐，改为继续本机识别。"""
    track, audio = make_track(tmp_path, "示例歌名辛.flac")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    continued: list[str] = []
    monkeypatch.setattr(
        window, "_continue_after_online",
        lambda path, **kw: continued.append(str(path)),
    )
    sample_calls: list = []
    _stub_sample_start(window, monkeypatch, has_voice=True, calls=sample_calls)
    try:
        window._online_job_done({
            "path": audio, "ok": True,
            "candidate": _verified_instrumental_dict(), "errors": [],
        })
        assert window.lyrics.state(audio) != lyr_store.STATE_INSTRUMENTAL
        assert window.lyrics.has_lyrics(audio) is False
        assert sample_calls and sample_calls[0][0] == audio
        assert continued == [audio], "听到人声就继续本机识别"
        status = window.status_label.text()
        assert "本机抽样" in status and "人声" in status
        assert window._online_candidates.get(window._lyrics_key(audio)) is None
    finally:
        window._sample_jobs.clear()
        window._sample_pending.clear()


def test_t175_online_instrumental_sample_failure_is_conservative(window, tmp_path, monkeypatch):
    """T175：本地复核本身失败（解码失败等）不能证明「没人唱」—— 保守处理，不标纯音乐。"""
    track, audio = make_track(tmp_path, "piano.flac")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    continued: list[str] = []
    monkeypatch.setattr(
        window, "_continue_after_online",
        lambda path, **kw: continued.append(str(path)),
    )
    _stub_sample_start(window, monkeypatch, has_voice=False, ok=False)
    try:
        window._online_job_done({
            "path": audio, "ok": True,
            "candidate": _verified_instrumental_dict(), "errors": [],
        })
        assert window.lyrics.state(audio) != lyr_store.STATE_INSTRUMENTAL
        assert continued == [audio]
    finally:
        window._sample_jobs.clear()
        window._sample_pending.clear()


def test_t175_online_instrumental_check_can_be_disabled(window, tmp_path, monkeypatch):
    """T175：关闭内部复核开关（`asr.ONLINE_INSTRUMENTAL_LOCAL_CHECK=False`）时才回退到
    T166 的直接采信路径。"""
    track, audio = make_track(tmp_path, "piano.flac")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    monkeypatch.setattr(mw_module.asr, "ONLINE_INSTRUMENTAL_LOCAL_CHECK", False)
    monkeypatch.setattr(
        window, "_start_instrumental_sample_check",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("关闭复核后不该起线程")),
    )
    monkeypatch.setattr(window, "_start_auto_asr", lambda path, **kw: None)
    try:
        window._online_job_done({
            "path": audio, "ok": True,
            "candidate": _verified_instrumental_dict(), "errors": [],
        })
        assert window.lyrics.state(audio) == lyr_store.STATE_INSTRUMENTAL
        assert window.lyrics.entry(audio)["engine"] == "online"
    finally:
        window._sample_jobs.clear()
        window._sample_pending.clear()


def test_t175_background_track_voice_found_stays_silent(window, tmp_path, monkeypatch):
    """T175：后台曲目（不是当前播放的这首）复核听到人声时静默继续识别，不抢状态栏。"""
    cur, cur_audio = make_track(tmp_path, "cur.mp3")
    bg, bg_audio = make_track(tmp_path, "bg.mp3")
    window.playlist.set_tracks([cur, bg])
    window.playlist.current_index = 0
    continued: list[str] = []
    monkeypatch.setattr(
        window, "_continue_after_online",
        lambda path, **kw: continued.append(str(path)),
    )
    _stub_sample_start(window, monkeypatch, has_voice=True)
    before = window.status_label.text()
    try:
        window._online_job_done({
            "path": bg_audio, "ok": True,
            "candidate": _verified_instrumental_dict(), "errors": [],
        })
        assert window.lyrics.state(bg_audio) != lyr_store.STATE_INSTRUMENTAL
        assert continued == [bg_audio]
        assert window.status_label.text() == before, "后台曲目不许写状态栏"
    finally:
        window._sample_jobs.clear()
        window._sample_pending.clear()


def test_t175_cancelled_or_manual_instrumental_ignores_late_sample_result(window, tmp_path):
    """T175：删除 / 手动标纯音乐之后迟到的复核结果一律忽略（绝不把结论写回去）。"""
    track, audio = make_track(tmp_path, "piano.flac")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    key = window._lyrics_key(audio)
    cand_dict = _verified_instrumental_dict()

    # ① 已被取消（删除 / 重新生成）：结果忽略，pending 清掉
    window._lyrics_cancelled.add(key)
    window._sample_pending[key] = (cand_dict, False, False)
    window._instrumental_sample_done({
        "path": audio, "ok": True, "has_voice": False, "ratio": 0.0,
    })
    assert key not in window._sample_pending
    assert window.lyrics.state(audio) != lyr_store.STATE_INSTRUMENTAL
    window._lyrics_cancelled.discard(key)

    # ② 用户已经手动标成纯音乐（engine=user）：迟到的 online 结论不许改写它
    assert window.lyrics.mark_instrumental(audio, engine="user")
    window._sample_pending[key] = (cand_dict, False, False)
    window._instrumental_sample_done({
        "path": audio, "ok": True, "has_voice": False, "ratio": 0.0,
    })
    assert window.lyrics.entry(audio)["engine"] == "user"
    assert key not in window._sample_pending


def test_t175_drop_instrumental_sample_interrupts_thread_and_clears_pending(window, tmp_path):
    """T175：撤销（删除 / 手动标纯音乐 / 重新生成）时调用的 `_drop_instrumental_sample`
    要叫停线程并清掉待判定候选。"""
    track, audio = make_track(tmp_path, "piano.flac")
    window.playlist.set_tracks([track])
    window.playlist.current_index = 0
    key = window._lyrics_key(audio)

    class FakeSampleJob:
        def __init__(self):
            self.interrupted = False

        def requestInterruption(self):        # noqa: N802 - 模拟 QThread
            self.interrupted = True

    fake = FakeSampleJob()
    window._sample_jobs[key] = fake
    window._sample_pending[key] = (_verified_instrumental_dict(), False, False)
    window._cancel_lyrics_work_for(audio)
    assert fake.interrupted is True
    assert key not in window._sample_jobs
    assert key not in window._sample_pending


def test_t175_instrumental_sample_job_runs_on_a_pure_tone_wav(tmp_path):
    """T175：`InstrumentalSampleJob` 真解一段纯正弦 WAV（纯钢琴 / 长笛类）→ 没人声。"""
    import wave

    import numpy as np

    from symmix import asr
    from symmix.ui.lyrics_job import InstrumentalSampleJob

    wav = tmp_path / "tone.wav"
    count = asr.SAMPLE_RATE * 2
    t = np.arange(count) / float(asr.SAMPLE_RATE)
    tone = (np.sin(2 * np.pi * 440.0 * t) * 16000.0).astype(np.int16)
    with wave.open(str(wav), "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(asr.SAMPLE_RATE)
        fh.writeframes(tone.tobytes())

    got: list[dict] = []
    job = InstrumentalSampleJob(str(wav))
    job.done.connect(got.append)
    job.run()

    assert len(got) == 1
    payload = got[0]
    assert payload["ok"] is True
    assert payload["has_voice"] is False
    assert payload["windows"], "要报告实际抽样区间"
    assert payload["error"] == ""

