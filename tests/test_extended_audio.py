"""可选扩展音频格式（FFmpeg）：默认关 / 组件安装 / 扫描与解码链路。"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import time
import zipfile

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix import engine, ffmpeg_support  # noqa: E402
from symmix.config import DEFAULTS, Config  # noqa: E402
from symmix.scanner import scan_audio  # noqa: E402


def _write_exe_zip(path: str) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr("ffmpeg-7.0/bin/ffmpeg.exe", b"MZ" + b"0" * (1024 * 1024 + 16))
        zf.writestr("ffmpeg-7.0/bin/ffprobe.exe", b"other")


def test_extended_audio_defaults_off_and_migration_normalizes(tmp_path):
    cfg = Config(str(tmp_path / "c.json"))
    assert DEFAULTS["extended_audio_enabled"] is False
    assert DEFAULTS["extended_audio_stats_seen"] is False
    assert DEFAULTS["playlist_sort"] == "default"
    assert cfg.get("extended_audio_enabled") is False

    path = tmp_path / "old.json"
    path.write_text(
        '{"version": 25, "playlist_sort": "bogus", "extended_audio_enabled": "yes"}',
        encoding="utf-8",
    )
    old = Config(str(path))
    assert old.get("playlist_sort") == "default"
    assert old.get("extended_audio_enabled") is False
    assert old.get("extended_audio_stats_seen") is False
    assert int(old.get("version")) == int(DEFAULTS["version"]) >= 28


def test_scan_audio_skips_extended_formats_until_enabled(tmp_path):
    (tmp_path / "song.m4a").write_bytes(b"fake")
    (tmp_path / "song.aac").write_bytes(b"fake")
    (tmp_path / "song.wav").write_bytes(b"fake")
    off = scan_audio(str(tmp_path))
    assert [os.path.basename(p) for p in off.files] == ["song.wav"]
    assert len(off.unsupported) == 2

    on = scan_audio(str(tmp_path), extra_exts=ffmpeg_support.EXTENDED_AUDIO_EXTS)
    assert sorted(os.path.basename(p) for p in on.files) == ["song.aac", "song.m4a", "song.wav"]
    assert on.unsupported == []


def test_install_archive_extracts_only_ffmpeg_atomically(tmp_path):
    archive = tmp_path / "pkg.zip"
    _write_exe_zip(str(archive))
    target = tmp_path / "extras" / "ffmpeg"
    target.mkdir(parents=True)
    (target / "old.txt").write_text("stale", encoding="utf-8")
    assert ffmpeg_support.install_archive(str(archive), str(target)) == ""
    assert sorted(os.listdir(target)) == ["ffmpeg.exe"]
    assert os.path.getsize(target / "ffmpeg.exe") > 1024 * 1024

    bad = tmp_path / "bad.zip"
    bad.write_text("not a zip", encoding="utf-8")
    assert ffmpeg_support.install_archive(str(bad), str(target)) != ""


def test_install_cancel_and_download_failure_leave_no_partial_component(tmp_path, monkeypatch):
    monkeypatch.setattr(ffmpeg_support, "root", lambda: str(tmp_path))
    monkeypatch.setattr(
        ffmpeg_support.downloader, "download_file",
        lambda url, dest, **kw: ("", "cancelled"),
    )
    ok, error = ffmpeg_support.install()
    assert (ok, error) == (False, "cancelled")
    assert not os.path.exists(ffmpeg_support.install_dir())

    monkeypatch.setattr(
        ffmpeg_support.downloader, "download_file",
        lambda url, dest, **kw: ("", "network down"),
    )
    ok, error = ffmpeg_support.install()
    assert ok is False and "network down" in error
    assert not os.path.exists(ffmpeg_support.install_dir())


def test_install_success_only_keeps_ffmpeg_exe(tmp_path, monkeypatch):
    monkeypatch.setattr(ffmpeg_support, "root", lambda: str(tmp_path))
    archive = tmp_path / ffmpeg_support._ARCHIVE_NAME
    _write_exe_zip(str(archive))

    def fake_download(url, dest, **kw):
        with open(archive, "rb") as src, open(dest, "wb") as dst:
            dst.write(src.read())
        if kw.get("progress"):
            size = os.path.getsize(dest)
            kw["progress"](size, size)
        return dest, ""

    monkeypatch.setattr(ffmpeg_support.downloader, "download_file", fake_download)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    metadata = {"sha256": digest, "version": ""}
    ok, error = ffmpeg_support.install(metadata=metadata)
    assert (ok, error) == (True, "")
    assert ffmpeg_support.ready() is True
    assert sorted(os.listdir(ffmpeg_support.install_dir())) == ["ffmpeg.exe"]
    assert ffmpeg_support.status()["ready"] is True
    leftover = [p for p in os.listdir(tmp_path) if p.endswith(".part")]
    assert leftover == []


def test_install_rejects_sha256_mismatch_and_keeps_existing_component(tmp_path, monkeypatch):
    """坏哈希必须拒装：现有组件原样保留，半份归档 / .part 都清干净。"""
    monkeypatch.setattr(ffmpeg_support, "root", lambda: str(tmp_path))
    target = tmp_path / "extras" / "ffmpeg"
    target.mkdir(parents=True)
    old = target / ffmpeg_support.EXE_NAME
    old_bytes = b"MZold" + b"1" * (1024 * 1024 + 8)
    old.write_bytes(old_bytes)

    archive = tmp_path / ffmpeg_support._ARCHIVE_NAME
    _write_exe_zip(str(archive))

    def fake_download(url, dest, **kw):
        with open(archive, "rb") as src, open(dest, "wb") as dst:
            dst.write(src.read())
        return dest, ""

    monkeypatch.setattr(ffmpeg_support.downloader, "download_file", fake_download)
    ok, error = ffmpeg_support.install(
        urls=("https://example.invalid/ffmpeg.zip",),
        metadata={"sha256": "0" * 64, "version": ""},
        force=True,
    )
    assert ok is False and "SHA-256 校验失败" in error
    assert old.read_bytes() == old_bytes, "校验失败不许替换现有组件"
    assert sorted(os.listdir(target)) == ["ffmpeg.exe"]
    leftovers = [p for p in os.listdir(tmp_path)
                 if p.endswith(".part") or p.startswith(".ffmpeg-")]
    assert leftovers == []
    assert not list(tmp_path.glob("symmix-ffmpeg-*"))

def test_install_falls_through_to_next_mirror_after_hash_mismatch(tmp_path, monkeypatch):
    """第一个镜像给的包哈希不对 → 继续试下一个，成功才算数。"""
    monkeypatch.setattr(ffmpeg_support, "root", lambda: str(tmp_path))
    good = tmp_path / "good.zip"
    _write_exe_zip(str(good))
    good_bytes = good.read_bytes()
    calls = []

    def fake_download(url, dest, **kw):
        calls.append(url)
        if "mirror1" in url:
            with open(dest, "wb") as fh:
                fh.write(b"tampered archive")
            return dest, ""
        with open(dest, "wb") as fh:
            fh.write(good_bytes)
        return dest, ""

    monkeypatch.setattr(ffmpeg_support.downloader, "download_file", fake_download)
    ok, error = ffmpeg_support.install(
        urls=("https://mirror1.invalid/ffmpeg.zip", "https://mirror2.invalid/ffmpeg.zip"),
        metadata={"sha256": hashlib.sha256(good_bytes).hexdigest(), "version": ""},
    )
    assert (ok, error) == (True, "")
    assert len(calls) == 2 and "mirror1" in calls[0] and "mirror2" in calls[1]
    assert ffmpeg_support.ready() is True


def test_release_metadata_uses_pinned_values_when_fetch_fails(tmp_path, monkeypatch):
    """元数据接口全挂时退回钉住的基线值，而不是把校验关掉。"""
    monkeypatch.setattr(
        ffmpeg_support, "_fetch_text",
        lambda url, timeout: (_ for _ in ()).throw(OSError("offline")),
    )
    meta = ffmpeg_support.release_metadata(timeout=0.01)
    assert meta["sha256"] == ffmpeg_support.FFMPEG_RELEASE_SHA256
    assert meta["version"] == ffmpeg_support.FFMPEG_RELEASE_VERSION
    assert meta["sha256_live"] is False and meta["version_live"] is False
    assert "offline" in meta["sha256_error"] and "offline" in meta["version_error"]


def test_install_force_reinstalls_and_verifies_version(tmp_path, monkeypatch):
    """force=True 才会重下；版本号不符也拒装（通过时替换旧文件）。"""
    monkeypatch.setattr(ffmpeg_support, "root", lambda: str(tmp_path))
    target = tmp_path / "extras" / "ffmpeg"
    target.mkdir(parents=True)
    old = target / ffmpeg_support.EXE_NAME
    old_bytes = b"MZold" + b"1" * (1024 * 1024 + 8)
    old.write_bytes(old_bytes)

    archive = tmp_path / ffmpeg_support._ARCHIVE_NAME
    _write_exe_zip(str(archive))
    archive_bytes = archive.read_bytes()
    calls = []

    def fake_download(url, dest, **kw):
        calls.append(url)
        with open(dest, "wb") as fh:
            fh.write(archive_bytes)
        return dest, ""

    monkeypatch.setattr(ffmpeg_support.downloader, "download_file", fake_download)
    metadata = {"sha256": hashlib.sha256(archive_bytes).hexdigest(), "version": "7.0"}

    monkeypatch.setattr(ffmpeg_support, "probe_exe_version", lambda exe: "6.1")
    ok, error = ffmpeg_support.install(metadata=metadata, force=True)
    assert ok is False and "版本校验失败" in error
    assert old.read_bytes() == old_bytes, "版本不匹配时旧组件仍在使用"

    monkeypatch.setattr(ffmpeg_support, "probe_exe_version", lambda exe: "7.0-full_build")
    ok, error = ffmpeg_support.install(metadata=metadata, force=True)
    assert (ok, error) == (True, "")
    assert len(calls) == 2
    assert old.read_bytes() != old_bytes
    assert sorted(os.listdir(target)) == ["ffmpeg.exe"]

    calls.clear()
    ok, error = ffmpeg_support.install(metadata=metadata)
    assert (ok, error) == (True, "") and calls == [], "已经装好且非 force 不应重下"




def test_engine_decode_uses_ffmpeg_for_m4a_and_aac_when_enabled(tmp_path, monkeypatch):
    fake = np.zeros((64, 2), dtype=np.int16)
    calls = []

    def fake_decode(path):
        calls.append(path)
        return fake, 44100

    monkeypatch.setattr(engine, "miniaudio", None)
    monkeypatch.setattr(
        engine.sf, "read",
        lambda *a, **kw: (_ for _ in ()).throw(ValueError("unsupported")),
    )
    monkeypatch.setattr(ffmpeg_support, "ready", lambda: True)
    monkeypatch.setattr(ffmpeg_support, "decode", fake_decode)
    try:
        engine.set_extended_decoding(False)
        for ext in (".m4a", ".aac"):
            p = tmp_path / f"x{ext}"
            p.write_bytes(b"fake")
            with pytest.raises(ValueError):
                engine.decode_audio(str(p))
        assert calls == []

        engine.set_extended_decoding(True)
        for ext in (".m4a", ".aac"):
            p = tmp_path / f"y{ext}"
            p.write_bytes(b"fake")
            pcm, sr = engine.decode_audio(str(p))
            assert sr == 44100 and pcm.shape == fake.shape
        assert len(calls) == 2
    finally:
        engine.set_extended_decoding(False)


def test_engine_decode_surfaces_ffmpeg_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "miniaudio", None)
    monkeypatch.setattr(
        engine.sf, "read",
        lambda *a, **kw: (_ for _ in ()).throw(ValueError("unsupported")),
    )
    monkeypatch.setattr(ffmpeg_support, "ready", lambda: True)
    monkeypatch.setattr(
        ffmpeg_support, "decode",
        lambda path: (_ for _ in ()).throw(ValueError("FFmpeg 解码失败：坏文件")),
    )
    p = tmp_path / "bad.wma"
    p.write_bytes(b"fake")
    try:
        engine.set_extended_decoding(True)
        with pytest.raises(ValueError, match="FFmpeg"):
            engine.decode_audio(str(p))
    finally:
        engine.set_extended_decoding(False)


def test_ffmpeg_decode_command_and_error_paths(tmp_path, monkeypatch):
    exe = tmp_path / "ffmpeg.exe"
    exe.write_bytes(b"MZ")
    monkeypatch.setattr(ffmpeg_support, "exe_path", lambda: str(exe))
    monkeypatch.setattr(ffmpeg_support, "ready", lambda: True)
    captured = []

    class Proc:
        def __init__(self, stdout=b"", stderr=b"", returncode=0):
            self.stdout, self.stderr, self.returncode = stdout, stderr, returncode

    def fake_run(cmd, **kw):
        captured.append(cmd)
        return Proc(stdout=np.zeros((8, 2), dtype=np.int16).tobytes())

    monkeypatch.setattr(ffmpeg_support.subprocess, "run", fake_run)
    pcm, sr = ffmpeg_support.decode(str(tmp_path / "song.m4a"))
    assert pcm.shape == (8, 2) and sr == 44100
    cmd = captured[-1]
    assert cmd[0].endswith("ffmpeg.exe") and "-nostdin" in cmd
    assert str(tmp_path / "song.m4a") in cmd
    assert "s16le" in cmd and "pcm_s16le" in cmd

    monkeypatch.setattr(
        ffmpeg_support.subprocess, "run",
        lambda cmd, **kw: Proc(stderr=b"Invalid data found\n", returncode=1),
    )
    with pytest.raises(ValueError, match="Invalid data found"):
        ffmpeg_support.decode(str(tmp_path / "bad.m4a"))


def test_settings_checkbox_defaults_off_saves_and_resets(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from symmix.ui import settings_dialog as sd

    app = QApplication.instance() or QApplication([])  # noqa: F841
    cfg = Config(str(tmp_path / "c.json"))
    dlg = sd.SettingsDialog(cfg)
    try:
        assert dlg.extended_audio.isChecked() is False
        dlg.extended_audio.setChecked(True)
        assert "FFmpeg" in dlg.extended_audio_hint.text()
        dlg._save()
        assert cfg.get("extended_audio_enabled") is True
        dlg.reset_to_defaults(confirm=False)
        assert dlg.extended_audio.isChecked() is False
    finally:
        dlg.deleteLater()


def test_extended_counts_and_stats_text(tmp_path, monkeypatch):
    """扩展格式统计：按扩展名计数，文案写清一共多了几个、分别是什么。"""
    from PySide6.QtWidgets import QApplication
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow

    counts = ffmpeg_support.extended_counts(
        ["a.m4a", "b.M4A", "c.wma", "d.wav", "e.flac"]
    )
    assert counts == {".m4a": 2, ".wma": 1}

    QApplication.instance() or QApplication([])
    cfg_path = tmp_path / "c.json"
    cfg = Config(str(cfg_path))
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(str(cfg_path)))
    try:
        monkeypatch.setattr(mw, "headless", lambda: True)
        note = win._extended_audio_stats_text(["/x/a.m4a", "/x/b.m4a", "/x/c.aac", "/x/d.wav"])
        assert "3 个" in note and "M4A 2" in note and "AAC 1" in note
        empty = win._extended_audio_stats_text(["/x/d.wav"])
        assert "没有" in empty
    finally:
        win.close()
        QApplication.processEvents()


def test_unsupported_extended_files_show_friendly_reminder_once(tmp_path, monkeypatch):
    """扫到不支持的 m4a / aac 时弹一次友好提醒（同一次运行不反复打扰）。"""
    from PySide6.QtWidgets import QApplication
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow

    QApplication.instance() or QApplication([])
    cfg_path = tmp_path / "c.json"
    cfg = Config(str(cfg_path))
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(str(cfg_path)))
    calls = []
    try:
        monkeypatch.setattr(mw, "headless", lambda: False)
        monkeypatch.setattr(
            mw.QMessageBox, "information",
            lambda *args: calls.append(args),
        )
        win.cfg.set("extended_audio_enabled", False)
        scan = type("S", (), {"unsupported": ["D:/a.m4a", "D:/b.aac"]})()
        note = win._extended_audio_tip(scan)
        assert "启用扩展音频格式" in note
        assert len(calls) == 1 and note in calls[0][2]
        assert "扩展音频格式" in calls[0][1]
        win._extended_audio_tip(scan)
        assert len(calls) == 1, "同一次运行里只提醒一次"
    finally:
        win.close()
        QApplication.processEvents()


def test_install_then_rescan_reports_how_many_files_became_supported(tmp_path, monkeypatch):
    """开关打开 / 安装完成后重扫：状态栏与弹窗都要报「多识别了几个扩展格式文件」。"""
    from PySide6.QtWidgets import QApplication
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    music = tmp_path / "music"
    music.mkdir()
    t = np.arange(8000) / 8000
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(str(music / "ok.wav"), np.stack([sig, sig], axis=1), 8000)
    (music / "one.m4a").write_bytes(b"fake-m4a")
    (music / "two.aac").write_bytes(b"fake-aac")

    cfg_path = tmp_path / "config.json"
    cfg = Config(str(cfg_path))
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.set("extended_audio_enabled", True)
    cfg.save()

    monkeypatch.setattr(ffmpeg_support, "ready", lambda: True)
    monkeypatch.setattr(mw, "headless", lambda: False)
    calls = []
    monkeypatch.setattr(
        mw.QMessageBox, "information",
        lambda *args: calls.append(args),
    )
    win = MainWindow(Config(str(cfg_path)))
    try:
        deadline = time.time() + 8
        while time.time() < deadline and (
            win._scan_thread is not None or win._last_counts is None
        ):
            app.processEvents()
            time.sleep(0.01)
        assert win._last_counts is not None

        win._extended_audio_stats_pending = True
        win.reload_library()
        deadline = time.time() + 8
        while time.time() < deadline and "扩展音频格式" not in win.status_label.text():
            app.processEvents()
            time.sleep(0.01)
        text = win.status_label.text()
        assert "扩展音频格式已启用" in text and "2 个" in text
        assert "M4A 1" in text and "AAC 1" in text
        assert calls and "2 个" in calls[-1][2], "非无头环境要弹一次统计结果"
        assert win._extended_audio_stats_pending is False
    finally:
        win.close()
        app.processEvents()


def test_settings_ffmpeg_update_button_runs_and_cancels(tmp_path, monkeypatch):
    """设置里的「重新下载 / 更新 FFmpeg…」：开关联动、点一下回调、下载中变取消。"""
    from PySide6.QtWidgets import QApplication
    from symmix.ui import settings_dialog as sd

    QApplication.instance() or QApplication([])
    monkeypatch.setattr(sd, "headless", lambda: True)
    monkeypatch.setattr(ffmpeg_support, "ready", lambda: False)
    cfg = Config(str(tmp_path / "c.json"))
    started, cancelled = [], []
    dlg = sd.SettingsDialog(
        cfg,
        on_ffmpeg_update=lambda: started.append(1),
        on_ffmpeg_cancel=lambda: cancelled.append(1),
    )
    try:
        btn = dlg.extended_audio_ffmpeg_btn
        assert dlg.extended_audio.isChecked() is False
        assert btn.isEnabled() is False
        dlg.extended_audio.setChecked(True)
        assert btn.isEnabled() is True
        assert "SHA-256" in dlg.extended_audio_hint.text()
        assert btn.text() == "重新下载 / 更新 FFmpeg…"

        btn.click()
        assert started == [1]
        assert btn.text() == "取消下载"
        assert dlg.extended_audio_ffmpeg_status.text() == "正在重新下载并校验 FFmpeg…"
        assert dlg.extended_audio_ffmpeg_status.isHidden() is False

        dlg.set_ffmpeg_running(True, "正在下载 FFmpeg（扩展音频格式）并校验：42%")
        assert "42%" in dlg.extended_audio_ffmpeg_status.text()
        btn.click()
        assert cancelled == [1]

        dlg.set_ffmpeg_running(False, "FFmpeg 下载 / 校验 / 安装失败：bad hash")
        assert btn.text() == "重新下载 / 更新 FFmpeg…"
        assert "bad hash" in dlg.extended_audio_ffmpeg_status.text()
        assert dlg.extended_audio_ffmpeg_status.isHidden() is False
    finally:
        dlg.deleteLater()


def test_main_window_force_update_pushes_state_and_failure_to_open_dialog(tmp_path, monkeypatch):
    """主窗口的强制更新：force 传给后台任务、状态推进到开着的设置窗口、失败如实回显。"""
    from PySide6.QtCore import QObject, Signal
    from PySide6.QtWidgets import QApplication
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow

    QApplication.instance() or QApplication([])
    created, cancelled = [], []

    class FakeJob(QObject):
        progress = Signal(int, int)
        done = Signal(bool, str)

        def __init__(self, parent=None, *, force=False):
            super().__init__(parent)
            created.append(force)
            self._running = False

        def start(self):
            self._running = True

        def isRunning(self):
            return self._running

        def requestInterruption(self):
            cancelled.append(1)

    class FakeDialog:
        def __init__(self):
            self.states = []

        def set_ffmpeg_running(self, running, message=""):
            self.states.append((running, message))

    monkeypatch.setattr(mw, "FfmpegInstallJob", FakeJob)
    cfg_path = tmp_path / "c.json"
    cfg = Config(str(cfg_path))
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(str(cfg_path)))
    dialog = FakeDialog()
    win._settings_dialog = dialog
    try:
        win.cfg.set("extended_audio_enabled", True)
        win._start_ffmpeg_install(force=True)
        assert created == [True]
        assert dialog.states[-1] == (True, "正在重新下载并校验 FFmpeg…")
        assert win._ffmpeg_job_running() is True

        win._start_ffmpeg_install(force=True)
        assert created == [True], "已有下载在跑时不许再起第二个"

        win._cancel_ffmpeg_install()
        assert cancelled == [1]
        assert "取消" in dialog.states[-1][1]

        win._ffmpeg_install_done(False, "SHA-256 校验失败")
        assert win._ffmpeg_job is None
        assert dialog.states[-1][0] is False
        assert "SHA-256 校验失败" in dialog.states[-1][1]
        assert "SHA-256 校验失败" in win.status_label.text()
        assert win._ffmpeg_force is False
    finally:
        win._settings_dialog = None
        win.cfg.set("extended_audio_enabled", False)
        win.close()
        QApplication.processEvents()



@pytest.mark.skipif(not ffmpeg_support.ready(), reason="本机没有安装 FFmpeg 组件（extras/ffmpeg）")
def test_real_ffmpeg_generates_m4a_aac_wma_and_our_decoder_plays_them(tmp_path):
    """真实 ffmpeg.exe 现场生成 m4a / aac / wma，再用本程序自己的解码链路读回来。

    程序正常使用不会「生成」m4a；这里是拿已安装的 FFmpeg 当测试工具编出真正的
    扩展格式文件，验证 `ffmpeg_support.decode()` 与 `engine.decode_audio()` 的
    参数、采样率、双声道 PCM 都对（用户问「没有这些文件怎么测」的答案）。
    """
    import subprocess

    exe = ffmpeg_support.exe_path()
    wav = tmp_path / "tone.wav"
    sr = 44100
    t = np.arange(int(sr * 0.6)) / sr
    sig = (np.sin(2 * np.pi * 440 * t) * 0.35).astype(np.float32)
    sf.write(str(wav), np.stack([sig, sig], axis=1), sr, subtype="PCM_16")

    specs = (
        ("tone.m4a", ["-c:a", "aac", "-b:a", "128k"]),
        ("tone.aac", ["-c:a", "aac", "-b:a", "128k"]),
        ("tone.wma", ["-c:a", "wmav2", "-b:a", "128k"]),
    )
    outputs = []
    for name, extra in specs:
        out = tmp_path / name
        proc = subprocess.run(
            [exe, "-y", "-nostdin", "-v", "error", "-i", str(wav), *extra, str(out)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120, check=False,
        )
        assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
        assert out.stat().st_size > 500
        outputs.append(out)
        pcm, got_sr = ffmpeg_support.decode(str(out))
        assert got_sr == 44100 and pcm.ndim == 2 and pcm.shape[1] == 2
        assert len(pcm) > int(44100 * 0.4), "应该解出接近原始时长的音频"

    engine.set_extended_decoding(True)
    try:
        for out in outputs:
            pcm, got_sr = engine.decode_audio(str(out))
            assert got_sr == 44100 and pcm.shape[1] == 2 and len(pcm) > 1000
    finally:
        engine.set_extended_decoding(False)


def test_main_window_auto_starts_install_and_shows_scan_hint(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow

    QApplication.instance() or QApplication([])
    cfg_path = tmp_path / "c.json"
    cfg = Config(str(cfg_path))
    cfg.set("volume", 0.0)
    cfg.save()
    win = MainWindow(Config(str(cfg_path)))
    started = []
    try:
        monkeypatch.setattr(mw, "headless", lambda: False)
        monkeypatch.setattr(ffmpeg_support, "ready", lambda: False)
        win.cfg.set("extended_audio_enabled", True)
        win._start_ffmpeg_install = lambda: started.append(1)
        win._sync_extended_audio()
        assert started == [1]

        scan = type("S", (), {"unsupported": ["D:/a.m4a", "D:/b.wav"]})()
        monkeypatch.setattr(ffmpeg_support, "ready", lambda: False)
        assert "还在准备" in win._extended_audio_hint(scan)
        win.cfg.set("extended_audio_enabled", False)
        assert "启用扩展音频格式" in win._extended_audio_hint(scan)
        win.cfg.set("extended_audio_enabled", True)
        monkeypatch.setattr(ffmpeg_support, "ready", lambda: True)
        assert win._extended_audio_hint(scan) == ""
    finally:
        win.cfg.set("extended_audio_enabled", False)
        engine.set_extended_decoding(False)
        win.close()
        QApplication.processEvents()
