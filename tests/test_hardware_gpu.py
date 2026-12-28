"""CPU / GPU 探测 + 歌词识别设备选择（T126）的回归测试。

在防什么：

1. **有 NVIDIA 显卡却只显示 CPU**：探测要走 `nvidia-smi`，把型号 / 显存 / 驱动读出来，
   并把 CPU 型号、核心数、内存一起写给用户看；
2. **只有 CPU 的机器别冒出 GPU 选项**：下拉框里没有 GPU，保存也只能写 CPU；
3. **选了 GPU 就真的走 CUDA 运行时**：`asr.transcribe(device="gpu")` 必须拿
   `extras\\whisper-cuda\\whisper-cli.exe`，组件也下到独立目录；
4. **GPU 路径出问题不能把歌词卡死**：`LyricsJob` 自动用 CPU 再跑一遍，并标明退回；
5. 配置 `lyrics_device` 默认 CPU、老配置迁移认不出的一律回 CPU（手改越界也兜住）。
"""
from __future__ import annotations

import json
import os
import sys
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import asr, downloader, hardware, lyrics_store  # noqa: E402
from symmix.config import DEFAULTS, Config  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui.lyrics_job import LyricsJob  # noqa: E402
from symmix.ui.settings_dialog import SettingsDialog  # noqa: E402

app = QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _reset_hardware_cache():
    hardware.reset_cache()
    yield
    hardware.reset_cache()
    i18n.set_language("zh")


def _fake_hardware(*, gpu: bool = True) -> dict:
    return {
        "cpu": {
            "name": "Intel(R) Core(TM) Ultra 9 275HX",
            "physical": 24,
            "logical": 24,
            "mhz": 3072,
            "memory_mb": 65536,
        },
        "gpus": ([{
            "name": "NVIDIA GeForce RTX 5070 Laptop GPU",
            "memory_mb": 8192,
            "driver": "616.56",
            "cuda": True,
        }] if gpu else []),
        "adapters": ["Intel(R) Graphics"] + (
            ["NVIDIA GeForce RTX 5070 Laptop GPU"] if gpu else []
        ),
        "gpu_available": bool(gpu),
    }


def _make_cfg(tmp_path) -> Config:
    music = tmp_path / "music"
    images = tmp_path / "img"
    music.mkdir(exist_ok=True)
    images.mkdir(exist_ok=True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.save()
    return Config(str(tmp_path / "config.json"))


# ---------------------------------------------------------------- 硬件探测
def test_parse_nvidia_smi_reads_name_memory_and_driver():
    text = "NVIDIA GeForce RTX 5070 Laptop GPU, 8151, 616.56\n\n"
    gpus = hardware.parse_nvidia_smi(text)
    assert gpus == [{
        "name": "NVIDIA GeForce RTX 5070 Laptop GPU",
        "memory_mb": 8151,
        "driver": "616.56",
        "cuda": True,
    }]
    assert hardware.parse_nvidia_smi("") == []


def test_detect_lists_cpu_and_gpu(monkeypatch):
    monkeypatch.setattr(hardware, "_registry_cpu", lambda: ("Test CPU 9000", 3600))
    monkeypatch.setattr(hardware, "_physical_cores", lambda: 12)
    monkeypatch.setattr(hardware, "_total_memory_mb", lambda: 32768)
    monkeypatch.setattr(hardware, "_display_adapters", lambda: ["Intel Graphics", "NVIDIA RTX"])
    monkeypatch.setattr(
        hardware, "_run_nvidia_smi",
        lambda: "NVIDIA RTX, 16384, 555.10\n",
    )
    monkeypatch.setattr(hardware, "_cuda_driver_present", lambda: True)
    info = hardware.detect(refresh=True)
    assert info["gpu_available"] is True
    assert info["cpu"]["name"] == "Test CPU 9000"
    assert info["cpu"]["physical"] == 12
    assert info["cpu"]["logical"] == os.cpu_count()
    assert info["gpus"][0]["memory_mb"] == 16384
    assert info["adapters"] == ["Intel Graphics", "NVIDIA RTX"]


def test_detect_without_nvidia_gpu_only_offers_cpu(monkeypatch):
    monkeypatch.setattr(hardware, "_registry_cpu", lambda: ("Test CPU", 2400))
    monkeypatch.setattr(hardware, "_physical_cores", lambda: 4)
    monkeypatch.setattr(hardware, "_total_memory_mb", lambda: 8192)
    monkeypatch.setattr(hardware, "_display_adapters", lambda: ["Intel Graphics"])
    monkeypatch.setattr(hardware, "_run_nvidia_smi", lambda: "")
    monkeypatch.setattr(hardware, "_cuda_driver_present", lambda: False)
    info = hardware.detect(refresh=True)
    assert info["gpu_available"] is False
    assert info["gpus"] == []


def test_normalize_device_only_accepts_cpu_and_gpu():
    assert hardware.normalize_device("GPU") == "gpu"
    assert hardware.normalize_device("gpu") == "gpu"
    assert hardware.normalize_device("") == "cpu"
    assert hardware.normalize_device("cuda") == "cpu"
    assert hardware.normalize_device(None) == "cpu"


# ---------------------------------------------------------------- 配置迁移
def test_config_device_defaults_to_cpu_and_bad_old_value_falls_back(tmp_path):
    path = tmp_path / "config.json"
    cfg = Config(str(path))
    assert cfg.get("lyrics_device") == "cpu"
    assert cfg.get("version") == DEFAULTS["version"]

    path.write_text(json.dumps({"version": 15, "lyrics_device": "gpu"}), encoding="utf-8")
    cfg = Config(str(path))
    assert cfg.get("lyrics_device") == "gpu"
    assert cfg.get("version") == DEFAULTS["version"]

    for bad in ("cuda", "", 1, None):
        path.write_text(json.dumps({"version": 15, "lyrics_device": bad}), encoding="utf-8")
        assert Config(str(path)).get("lyrics_device") == "cpu"


# ---------------------------------------------------------------- 下载器：GPU 运行时
def _mark_runtime(root, device: str) -> None:
    folder = os.path.join(str(root), "extras", "whisper-cuda" if device == "gpu" else "whisper")
    os.makedirs(folder, exist_ok=True)
    for name in downloader.runtime_files(device):
        open(os.path.join(folder, name), "wb").close()


def _mark_model(root) -> None:
    models = os.path.join(str(root), "models")
    os.makedirs(models, exist_ok=True)
    with open(os.path.join(models, downloader.MODEL_NAME), "wb") as fh:
        fh.truncate(downloader.MODEL_MIN_BYTES + 1)


def test_gpu_runtime_has_its_own_folder_and_files(tmp_path, monkeypatch):
    monkeypatch.setattr(downloader, "root", lambda: str(tmp_path))
    assert downloader.runtime_dir("gpu") == os.path.join(str(tmp_path), "extras", "whisper-cuda")
    assert downloader.runtime_dir("cpu") == os.path.join(str(tmp_path), "extras", "whisper")
    assert "ggml-cuda.dll" in downloader.GPU_RUNTIME_FILES
    assert "cublas64_12.dll" in downloader.GPU_RUNTIME_FILES
    assert "ggml-cuda.dll" not in downloader.RUNTIME_FILES
    assert downloader.component_mb("gpu") > downloader.component_mb("cpu")
    assert downloader.GPU_ZIP_URL.startswith("https://")
    assert downloader.GPU_ZIP_URL.endswith(".zip")


def test_gpu_status_requires_all_gpu_files(tmp_path, monkeypatch):
    monkeypatch.setattr(downloader, "root", lambda: str(tmp_path))
    _mark_runtime(tmp_path, "gpu")
    _mark_model(tmp_path)
    assert downloader.status("gpu") == {"lib": True, "model": True, "ready": True}
    assert downloader.ready("gpu") is True
    assert downloader.ready() is False          # CPU 运行时是另一份，不应被算作已装

    os.unlink(os.path.join(downloader.gpu_pkgs_dir(), "ggml-cuda.dll"))
    assert downloader.status("gpu")["lib"] is False
    assert downloader.ready("gpu") is False


def test_install_gpu_downloads_gpu_and_cpu_runtimes_plus_model(tmp_path, monkeypatch):
    monkeypatch.setattr(downloader, "root", lambda: str(tmp_path))
    downloaded = []

    def fake_download(url, dest, **_kwargs):
        name = os.path.basename(dest)
        downloaded.append(name)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if name.startswith("whisper-cublas"):
            files = downloader.GPU_RUNTIME_FILES
            with zipfile.ZipFile(dest, "w") as zf:
                for item in files:
                    zf.writestr(f"Release/{item}", b"#")
                zf.writestr("Release/whisper-server.exe", b"#")
        elif name.endswith(".zip"):
            with zipfile.ZipFile(dest, "w") as zf:
                for item in downloader.RUNTIME_FILES:
                    zf.writestr(f"Release/{item}", b"#")
        else:
            with open(dest, "wb") as fh:
                fh.truncate(downloader.MODEL_MIN_BYTES + 1)
        return dest, ""

    monkeypatch.setattr(downloader, "download_file", fake_download)
    ok, error = downloader.install(device="gpu")
    assert (ok, error) == (True, "")
    assert downloaded[0].startswith("whisper-cublas")
    assert downloaded[-1] == downloader.MODEL_NAME
    assert "whisper-bin-x64.zip" in downloaded
    assert downloader.ready("gpu") is True
    assert downloader.ready() is True
    gpu_exe = downloader.exe_path("gpu")
    assert os.path.isfile(gpu_exe)
    assert os.path.isfile(os.path.join(downloader.gpu_pkgs_dir(), "ggml-cuda.dll"))
    assert not os.path.exists(os.path.join(downloader.gpu_pkgs_dir(), "whisper-server.exe"))


# ---------------------------------------------------------------- asr：GPU 路径
def test_asr_ready_gpu_checks_gpu_runtime(monkeypatch):
    seen = []
    monkeypatch.setattr(downloader, "ready", lambda device="cpu": seen.append(device) or True)
    assert asr.ready("gpu") is True
    assert seen == ["gpu"]
    assert asr.ready() is True
    assert seen == ["gpu", "cpu"]


class _FakeProc:
    def __init__(self, lines=None, code: int = 0):
        self.stdout = list(lines or [])
        self.returncode = code

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode

    def terminate(self):
        pass

    def kill(self):
        pass


def test_transcribe_with_gpu_uses_the_cuda_exe(tmp_path, monkeypatch):
    cpu_exe = tmp_path / "cpu.exe"
    gpu_exe = tmp_path / "gpu.exe"
    model = tmp_path / "model.bin"
    for path in (cpu_exe, gpu_exe, model):
        path.write_bytes(b"#")
    seen = []
    monkeypatch.setattr(downloader, "ready", lambda device="cpu": True)
    monkeypatch.setattr(
        downloader, "exe_path",
        lambda device="cpu": str(gpu_exe if device == "gpu" else cpu_exe),
    )
    monkeypatch.setattr(downloader, "model_path", lambda: str(model))

    def factory(args, **kwargs):
        seen.append(args)
        return _FakeProc()

    monkeypatch.setattr(asr.subprocess, "Popen", factory)
    lines, error = asr.transcribe(np.zeros(1600, dtype=np.int16), device="gpu")
    assert (lines, error) == ([], "")
    assert seen[0][0] == str(gpu_exe)

    lines, error = asr.transcribe(np.zeros(1600, dtype=np.int16))
    assert (lines, error) == ([], "")
    assert seen[1][0] == str(cpu_exe)


def test_transcribe_reports_missing_gpu_runtime_without_starting_process(monkeypatch):
    monkeypatch.setattr(asr, "ready", lambda device="cpu": False)
    monkeypatch.setattr(asr.subprocess, "Popen", lambda *a, **k: pytest.fail("不该起进程"))
    lines, error = asr.transcribe(np.zeros(1600, dtype=np.int16), device="gpu")
    assert lines == []
    assert "GPU" in error


# ---------------------------------------------------------------- 后台任务：GPU 失败退回 CPU
def test_lyrics_job_falls_back_to_cpu_when_gpu_fails(tmp_path, monkeypatch):
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"ID3" + b"0" * 32)
    calls = []
    order = []

    monkeypatch.setattr(
        "symmix.ui.lyrics_job.engine.decode_audio",
        lambda path: (np.zeros((1600, 2), dtype=np.int16), 44100),
    )
    monkeypatch.setattr(asr, "to_mono_16k", lambda pcm, rate: np.zeros(1600, dtype=np.int16))
    monkeypatch.setattr(asr, "voice_ratio", lambda mono, **k: 0.8)

    def fake_transcribe(mono, **kwargs):
        calls.append(kwargs.get("device"))
        if kwargs.get("device") == "gpu":
            return [], "CUDA runtime blocked by system policy"
        order.append("cpu-start")
        return [(1.0, "第一句")], ""

    monkeypatch.setattr(asr, "transcribe", fake_transcribe)
    job = LyricsJob(str(audio), device="gpu")
    got = []
    fallback = []
    job.fallback.connect(lambda path: (order.append("fallback"), fallback.append(path)))
    job.done.connect(got.append)
    job.run()
    assert calls == ["gpu", "cpu"]
    # 退回信号必须**在 CPU 重跑开始之前**发出（不能等整首跑完才提醒 / 切配置）。
    assert order == ["fallback", "cpu-start"]
    assert fallback == [str(audio)]
    assert len(got) == 1
    assert got[0]["ok"] is True
    assert got[0]["device"] == "cpu"
    assert got[0]["gpu_fallback"] is True
    assert got[0]["segments"] == [(1.0, "第一句")]


# ---------------------------------------------------------------- 设置窗口
def test_settings_shows_gpu_name_and_fallback_hint(tmp_path, monkeypatch):
    """有 NVIDIA 显卡时：下拉框那项带显卡型号，下面一行说明要提"安全策略拦截会自动退回 CPU"。

    在防什么：只写「GPU」用户不知道是哪块卡、也不知道万一系统拦住 CUDA 会不会整首歌失败；
    重型的 CPU / 显存 / 驱动 / 其他显示适配器清单已经删掉（用户嫌占高度）。
    """
    monkeypatch.setattr(hardware, "detect", lambda *a, **k: _fake_hardware(gpu=True))
    dialog = SettingsDialog(_make_cfg(tmp_path))
    try:
        assert dialog.lyrics_device.count() == 2
        assert dialog.lyrics_device.currentData() == "cpu"
        gpu_text = dialog.lyrics_device.itemText(dialog.lyrics_device.findData("gpu"))
        assert gpu_text.startswith("GPU（")
        assert "NVIDIA GeForce RTX 5070 Laptop GPU" in gpu_text
        assert not hasattr(dialog, "lyrics_hardware")
        assert "10 倍" in dialog.lyrics_device_hint.text()
        assert "GPU" in dialog.lyrics_device_hint.text()
        assert "安全策略" in dialog.lyrics_device_hint.text()
        assert "自动切换为 CPU" in dialog.lyrics_device_hint.text()
        assert dialog.lyrics_device_hint.isHidden() is False

        dialog.lyrics_device.setCurrentIndex(dialog.lyrics_device.findData("gpu"))
        assert "当前使用 GPU" in dialog.lyrics_device_hint.text()
        assert "安全策略" in dialog.lyrics_device_hint.text()
        assert "GPU" in dialog.lyrics_component.text()
        assert "1463" in dialog.lyrics_component.text()
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_component_status_shows_relative_paths_not_absolute(tmp_path, monkeypatch):
    """设置页那条识别组件状态行不许再出现绝对路径（旧版把用户名写进了界面截图）。

    组件本来就装在程序目录下面，写成 `extras\\whisper\\whisper-cli.exe` 与 `models`
    既看得懂、又不泄露本机信息；CPU / GPU 两套目录都要走同一条规则。
    """
    monkeypatch.setattr(hardware, "detect", lambda *a, **k: _fake_hardware(gpu=True))
    monkeypatch.setattr(downloader, "root", lambda: str(tmp_path))
    dialog = SettingsDialog(_make_cfg(tmp_path))
    try:
        for index in (dialog.lyrics_device.findData("cpu"), dialog.lyrics_device.findData("gpu")):
            dialog.lyrics_device.setCurrentIndex(index)
            text = dialog.lyrics_component.text()
            assert text, "组件状态行没有文字"
            assert str(tmp_path) not in text, f"组件状态行仍然写着绝对路径：{text}"
            assert "extras\\whisper" in text, f"没有写出组件的相对路径：{text}"
            assert "models" in text, f"没有写出模型的相对路径：{text}"
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_settings_without_gpu_only_offers_cpu(tmp_path, monkeypatch):
    """没有可用显卡时：只有 CPU 一项、下面不摆说明文字（省高度）。"""
    monkeypatch.setattr(hardware, "detect", lambda *a, **k: _fake_hardware(gpu=False))
    dialog = SettingsDialog(_make_cfg(tmp_path))
    try:
        assert dialog.lyrics_device.count() == 1
        assert dialog.lyrics_device.currentData() == "cpu"
        assert not hasattr(dialog, "lyrics_hardware")
        assert dialog.lyrics_device_hint.text() == ""
        assert dialog.lyrics_device_hint.isHidden() is True
        assert "NVIDIA" not in dialog.lyrics_device.currentText()
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_settings_lyrics_stats_and_script_hint_follow_the_script_setting(tmp_path, monkeypatch):
    """已收录统计用括号接在「歌词」标题后面；中文简繁说明单独在下拉框下面（T137）。"""
    monkeypatch.setattr(hardware, "detect", lambda *a, **k: _fake_hardware(gpu=True))
    audio = tmp_path / "a.mp3"
    quiet = tmp_path / "b.mp3"
    audio.write_bytes(b"ID3" + b"0" * 32)
    quiet.write_bytes(b"ID3" + b"0" * 32)
    store = lyrics_store.LyricsStore(str(tmp_path / "data" / "lyrics"))
    store.write_text(str(audio), "[00:01.00]第一句\n", state=lyrics_store.STATE_GENERATED)
    store.mark_instrumental(str(quiet))
    dialog = SettingsDialog(_make_cfg(tmp_path))
    try:
        # 标题是「歌词」，统计紧跟其后、用括号括起来
        assert dialog.lyrics_title.text() == "歌词"
        stats = dialog.lyrics_stats.text()
        assert stats.startswith("（") and stats.endswith("）")
        assert "已收录 1 首歌词" in stats and "1 首判定为纯音乐" in stats
        # 统计和中文简繁说明已经分开：说明里不再带统计
        text = dialog.lyrics_script_hint.text()
        assert "已收录" not in text and "判定为纯音乐" not in text
        assert "中文简繁设置" in text and "字形设置" not in text
        assert "繁简体转换" in text and "手改副本" in text
        # 统计在标题行（不在选项容器里）；说明就在中文简繁下拉框下面（选项容器里）
        assert dialog.lyrics_page.isAncestorOf(dialog.lyrics_stats) is True
        assert not dialog.lyrics_options.isAncestorOf(dialog.lyrics_stats)
        assert dialog.lyrics_options.isAncestorOf(dialog.lyrics_script_hint) is True
        from PySide6.QtWidgets import QLabel

        labels = [label.text() for label in dialog.lyrics_page.findChildren(QLabel)]
        assert sum("中文简繁设置只影响" in t for t in labels) == 1
        assert sum(t.startswith("（已收录") for t in labels) == 1
        assert not any("字形设置" in t for t in labels)
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_saving_settings_persists_gpu_choice(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "detect", lambda *a, **k: _fake_hardware(gpu=True))
    cfg = _make_cfg(tmp_path)
    dialog = SettingsDialog(cfg)
    try:
        dialog.lyrics_device.setCurrentIndex(dialog.lyrics_device.findData("gpu"))
        dialog._save()
        assert cfg.get("lyrics_device") == "gpu"
        assert dialog.cfg.get("lyrics_device") == "gpu"
    finally:
        dialog.deleteLater()
        app.processEvents()


# ---------------------------------------------------------------- 主窗口设备判定
def test_main_window_falls_back_to_cpu_when_gpu_disappears(tmp_path, monkeypatch):
    from symmix.ui.main_window import MainWindow

    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_device", "gpu")
    win = MainWindow(cfg)
    try:
        monkeypatch.setattr(hardware, "gpu_available", lambda: False)
        assert win._lyrics_device() == "cpu"

        seen = []
        monkeypatch.setattr(hardware, "gpu_available", lambda: True)
        monkeypatch.setattr(asr, "ready", lambda device="cpu": seen.append(device) or True)
        assert win._lyrics_device() == "gpu"
        assert win._lyrics_ready() is True
        assert seen == ["gpu"]
    finally:
        win.close()
        win.deleteLater()
        app.processEvents()


def test_main_window_switches_config_to_cpu_and_notifies_when_gpu_falls_back(tmp_path, monkeypatch):
    """GPU 进程起不来（安全策略拦截）时：配置与界面都得回到 CPU，并当场告诉用户。

    在防什么：自动退回 CPU 只发生在后台线程里，如果主窗口什么都不做，
    设置里还写着「GPU」、实际却每次先失败再退，用户既看不出为什么慢，
    也不知道配置已经和实际行为不一致。
    """
    from symmix.ui.main_window import MainWindow

    monkeypatch.setattr(hardware, "detect", lambda *a, **k: _fake_hardware(gpu=True))
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_device", "gpu")
    cfg.set("lyrics_enabled", True)
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    win = MainWindow(cfg)
    try:
        win._lyrics_job_done({
            "path": str(audio), "ok": True, "force": False, "ratio": 0.8,
            "segments": [(1.0, "第一句")], "device": "cpu", "gpu_fallback": True,
        })
        assert win.cfg.get("lyrics_device") == "cpu"
        assert Config(str(tmp_path / "config.json")).get("lyrics_device") == "cpu"
        assert win._lyrics_device() == "cpu"
        assert win.notice.isHidden() is False
        assert "GPU" in win.notice.text and "CPU" in win.notice.text

        # 立刻触发（不等整首跑完）时，配置与正开着的设置窗口下拉框都要当场回到 CPU。
        win.cfg.set("lyrics_device", "gpu")
        dialog = SettingsDialog(win.cfg)
        try:
            dialog.lyrics_device.setCurrentIndex(dialog.lyrics_device.findData("gpu"))
            assert dialog.lyrics_device.currentData() == "gpu"
            win._settings_dialog = dialog
            win._lyrics_gpu_fallback_now(str(audio))
            assert win.cfg.get("lyrics_device") == "cpu"
            assert Config(str(tmp_path / "config.json")).get("lyrics_device") == "cpu"
            assert dialog.lyrics_device.currentData() == "cpu"
        finally:
            win._settings_dialog = None
            dialog.deleteLater()
            app.processEvents()
    finally:
        win.close()
        win.deleteLater()
        app.processEvents()
