"""歌词后台任务（T115）：本机识别、组件下载都在这里跑。

为什么不放在主线程：解码一首歌 + 识别要**几秒到十几秒**（整曲 PCM 约 50 MB），
主线程上任何一个几百毫秒的阻塞都会让音频回调饿死（不变量 1 的反面）。
所以两个活各开一条 `QThread`，规矩照 `ui_threads` 那一套：

* `ui_threads.track(self)` 登记，关窗口时 `wait_all()` 能找到它们（不变量 26）；
* `run()` 里的长循环收 `cancel` 回调（`self.isInterruptionRequested`），
  被叫停时**不 emit `done`** —— 半份结果没有任何意义，更不能拿去写对照表；
* 结果只通过 `Signal` 回主线程，线程里不碰任何控件、不写文件。
"""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from .. import asr, downloader, engine, lyrics_online, zhconv
from . import threads as ui_threads


class LyricsJob(QThread):
    """解码 → 重采样 → whisper.cpp 识别；最后 `done` 交一份 dict 给主线程写盘。"""

    progress = Signal(int)          # 0~100
    partial = Signal(list)          # [(起点, 一句)]：边听边出词（T118）
    # GPU 失败、即将改用 CPU 重跑时**立刻**发出（路径）：不等整首识别完才通知界面，
    # 否则用户会先看到系统弹窗、左下角却已经在默默用 CPU 跑，配置页也还写着 GPU。
    fallback = Signal(str)
    done = Signal(dict)

    def __init__(self, path: str, *, force: bool = False, script: str = "",
                 prompt: str = "", language: str = "", thread_count: int | None = None,
                 device: str = "cpu", parent=None) -> None:
        super().__init__(parent)
        self.path = str(path)
        self.force = bool(force)
        # 识别设备（T126）：cpu = CPU 运行时；gpu = CUDA 运行时（失败自动退回 CPU）。
        self.device = "gpu" if str(device or "").strip().lower() == "gpu" else "cpu"
        # 初始提示词（歌名 / 演唱者）：whisper.cpp 用它压一压片头字幕幻觉（T120）。
        self.prompt = str(prompt or "")
        # 识别语言（T121）：中文歌 `zh`、英文 / 拉丁歌 `auto`（见 asr.guess_language）。
        # 写死 `zh` 会让英文歌前两分钟只吐「中文字幕提供」这类幻觉，被过滤后整段没词。
        self.language = str(language or "")
        # 单条任务用几个线程：并行多条时由主窗口按并行数摊薄，别把所有核吃干。
        self.thread_count = int(thread_count) if thread_count else None
        # 字形（T119 / T135）：只给**本机识别生成**的歌词用，默认简体、只认简体 / 繁体。
        # 任务开始时就把设置值定死：识别期间用户改设置不影响这一首；写盘前转换一次即可，
        # 不需要为了换字形重跑几分钟的识别。旁挂 / 内嵌 / 参考 / 联网歌词不经过这里，
        # 一律按原文保存；单首转换走歌词卡片上的手动按钮。
        self.script = zhconv.normalize_setting(script)
        self.lines: list[tuple[float, str]] = []
        self.setObjectName("symmix-lyrics")
        ui_threads.track(self)

    def _stream(self, start: float, text: str) -> None:
        """whisper.cpp 每听出一句就回调一次：攒进 `self.lines` 再发一份给界面。

        先滤一遍幻觉 / 整行虚词（和 `asr.filter_lines()` 同一套判据）：不然屏幕上
        会先闪一行「中文字幕志愿者」，再在结束时被安静地删掉 —— 用户只会记住那一行。
        **过滤必须在转换之前**：`_is_credit()` 的职务词表 / 字幕词表同时收了常用简体与繁体
        （`作词` / `作詞`、`词曲` / `詞曲`…）；先转成繁体再过滤，没被认出的变体就会
        留进歌词（用户实测《01歌曲F》片头的「人物O 詞曲 人物A」）。
        """
        line = asr.clean_line(text)
        if not line or asr._is_credit(start, line) or asr.is_noise_text(line):
            return
        line = zhconv.convert(line, self.script)
        if not line:
            return
        self.lines.append((float(start), line))
        self.partial.emit(list(self.lines))

    def run(self) -> None:  # noqa: D401 - QThread 的约定入口
        self.lines = []
        payload = {
            "path": self.path,
            "force": self.force,
            "script": self.script,
            "ok": False,
            "error": "",
            "segments": [],
            "ratio": 0.0,
            "seconds": 0.0,
            "cancelled": False,
        }
        try:
            pcm, rate = engine.decode_audio(self.path)
        except engine.AudioTooLong as exc:
            payload["error"] = str(exc)
            self.done.emit(payload)
            return
        except Exception as exc:                     # noqa: BLE001 - 坏文件 / 盘拔了
            payload["error"] = str(exc) or exc.__class__.__name__
            self.done.emit(payload)
            return
        if self.isInterruptionRequested():
            return
        try:
            mono = asr.to_mono_16k(pcm, rate)
            del pcm
            payload["seconds"] = len(mono) / float(asr.SAMPLE_RATE)
            payload["ratio"] = asr.voice_ratio(mono)
            used = self.device
            segments, error = asr.transcribe(
                mono,
                progress=self.progress.emit,
                cancel=self.isInterruptionRequested,
                on_line=self._stream,
                prompt=self.prompt,
                language=self.language or None,
                thread_count=self.thread_count,
                device=self.device,
            )
            # GPU 路径失败（驱动 / 运行时被系统策略拦住等）时自动用 CPU 再跑一遍：
            # 用户选了 GPU 不该因为显卡侧的问题整首歌都没歌词；回执里会说明已退回 CPU。
            if (
                error
                and error != "cancelled"
                and self.device == "gpu"
                and not self.isInterruptionRequested()
            ):
                used = "cpu"
                payload["gpu_fallback"] = True
                # 先通知主线程（切配置 + 弹提示条），再开始用 CPU 重跑；这一步在
                # 后台线程里只能 emit，绝不能碰配置或控件（不变量 1 / 26）。
                self.fallback.emit(self.path)
                segments, error = asr.transcribe(
                    mono,
                    progress=self.progress.emit,
                    cancel=self.isInterruptionRequested,
                    on_line=self._stream,
                    prompt=self.prompt,
                    language=self.language or None,
                    thread_count=self.thread_count,
                    device="cpu",
                )
            payload["device"] = used
        except Exception as exc:                     # noqa: BLE001
            payload["error"] = str(exc) or exc.__class__.__name__
            self.done.emit(payload)
            return
        if error == "cancelled" or self.isInterruptionRequested():
            return
        if self.script:
            # 交给主线程写盘的那一份也要转（`_stream()` 已经转过了，这里管最后的定稿 +
            # 没能流式过来的那几句）：两处必须同一个字形，否则列表里一半繁一半简。
            segments = [(t, zhconv.convert(s, self.script)) for t, s in segments]
        payload["segments"] = segments
        payload["ok"] = not error
        payload["error"] = error
        self.done.emit(payload)


class OnlineLyricsJob(QThread):
    """后台查在线歌词源（只发标题 / 艺术家 / 时长，绝不发送音频）。

    结果通过 `done` 回主线程：`{"path", "ok", "candidate", "candidates", "errors"}`。
    下载 / 搜索失败只当「没有在线结果」，调用方继续走本机识别，不把播放流程卡住。
    """

    done = Signal(dict)

    def __init__(self, path: str, *, title: str = "", artist: str = "",
                 duration: float = 0.0, sources=None, parent=None,
                 force: bool = False, stem: str = "", album: str = "") -> None:
        super().__init__(parent)
        self.path = str(path)
        self.title = str(title or "")
        self.artist = str(artist or "")
        self.duration = float(duration or 0.0)
        # T163：文件名主干 / 本机专辑标签用于元数据修复与第二轮印证（只发元数据，不发音频）。
        self.stem = str(stem or "")
        self.album = str(album or "")
        self.sources = lyrics_online.normalize_sources(
            sources if sources is not None else list(lyrics_online.DEFAULT_SOURCES)
        )
        # 用户手动「重新生成」选了联网：绕过进程内搜索缓存，真的重新查一次（T147）。
        self.force = bool(force)
        self.setObjectName("symmix-lyrics-online")
        ui_threads.track(self)

    def run(self) -> None:
        payload = {
            "path": self.path,
            "ok": False,
            "candidate": None,
            "candidates": [],
            "errors": [],
            "cancelled": False,
        }
        try:
            candidates, errors = lyrics_online.search_candidates(
                self.title,
                self.artist,
                self.duration,
                self.sources,
                path=self.path,
                cancel=self.isInterruptionRequested,
                force=self.force,
                stem=self.stem,
                album=self.album,
            )
        except Exception as exc:                     # noqa: BLE001 - 搜索层本身不该抛，兜一层
            candidates, errors = [], [str(exc) or exc.__class__.__name__]
        if self.isInterruptionRequested():
            return
        payload["ok"] = True
        payload["candidates"] = [cand.to_dict() for cand in candidates]
        # T131：候选排序不是单纯按分数 —— 带时间轴且分数接近的候选优先，
        # 主窗口拿到的 `candidate` 必须和 `candidates[0]` 是同一条。
        best = lyrics_online.best_candidate(candidates)
        payload["candidate"] = best.to_dict() if best is not None else None
        payload["errors"] = list(errors or [])
        self.done.emit(payload)


class InstrumentalSampleJob(QThread):
    """T175：联网判定「纯音乐」之前的本机抽样复核（只解码 + 算能量占比，不识别、不写盘）。

    为什么不能在主线程做：要整曲解码（一首 4 分钟 FLAC 约 0.13 s，冷缓存更慢），
    主线程上几百毫秒就会饿死音频回调（不变量 1 的反面）。规矩照 `ui_threads`：
    登记、可叫停、线程里不碰控件 / 配置 / 文件，结果只通过 `done` 回主线程：
    `{"path", "ok", "has_voice", "ratio", "ratios", "windows", "error", "cancelled"}`。
    被叫停时**不 emit `done`**（和 `LyricsJob` 一致）。
    """

    done = Signal(dict)

    def __init__(self, path: str, *, parent=None) -> None:
        super().__init__(parent)
        self.path = str(path)
        self.setObjectName("symmix-lyrics-sample")
        ui_threads.track(self)

    def run(self) -> None:  # noqa: D401 - QThread 的约定入口
        payload = {
            "path": self.path,
            "ok": False,
            "has_voice": False,
            "ratio": 0.0,
            "ratios": [],
            "windows": [],
            "error": "",
            "cancelled": False,
        }
        if self.isInterruptionRequested():
            return
        try:
            pcm, rate = engine.decode_audio(self.path)
        except Exception as exc:                     # noqa: BLE001 - 坏文件 / 盘拔了
            payload["error"] = str(exc) or exc.__class__.__name__
            self.done.emit(payload)
            return
        if self.isInterruptionRequested():
            return
        try:
            mono = asr.to_mono_16k(pcm, rate)
            del pcm
            duration = len(mono) / float(asr.SAMPLE_RATE)
            payload.update(asr.sampled_has_voice(mono, duration=duration))
            payload["ok"] = True
        except Exception as exc:                     # noqa: BLE001
            payload["error"] = str(exc) or exc.__class__.__name__
        if self.isInterruptionRequested():
            return
        self.done.emit(payload)


class ComponentDownload(QThread):
    """下载 + 解压识别组件；`done` 交 `{"ok", "error"}`。"""

    progress = Signal(str, int, int)     # (阶段 "lib"/"model", 已下载, 总大小)
    done = Signal(dict)

    def __init__(self, parent=None, *, device: str = "cpu") -> None:
        super().__init__(parent)
        self.setObjectName("symmix-lyrics-download")
        self.device = "gpu" if str(device or "").strip().lower() == "gpu" else "cpu"
        ui_threads.track(self)

    def run(self) -> None:
        try:
            ok, error = downloader.install(
                progress=lambda stage, got, total: self.progress.emit(stage, int(got), int(total)),
                cancel=self.isInterruptionRequested,
                device=self.device,
            )
        except Exception as exc:                     # noqa: BLE001 - 下载器自己也不抛，兜一层
            ok, error = False, str(exc) or exc.__class__.__name__
        if error == "cancelled" or self.isInterruptionRequested():
            return
        if ok:
            asr.reset_model()                        # 换了新组件：别继续用老模型
        self.done.emit({"ok": bool(ok), "error": str(error or ""), "device": self.device})
