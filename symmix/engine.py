"""音频引擎：整曲解码进内存 -> PortAudio 输出。

为什么整曲解码（而不是流式解码）？
* 用 miniaudio 整曲解码（4 分钟只要 ~0.1s），顺手躲开两个坑：libsndfile 的 MP3 分块
  读取会丢帧（读出一片静音），且对尾部带垃圾的 mp3 直接报 Unspecified internal error；
* seek 变成改一个下标，精确且无爆音；
* 同一份 PCM 既能算整曲波形，也能实时喂给示波器/频谱。

存储用 int16（内存减半），回调里再转 float32。
"""
from __future__ import annotations

import os
import queue
import threading

import numpy as np

try:
    import miniaudio
except Exception:  # pragma: no cover
    miniaudio = None

import soundfile as sf

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None

from . import audio_devices

PEAK_BUCKETS = 1600
VIZ_BUF = 8192
MAX_SECONDS = 3 * 3600.0   # 超过 3 小时的文件拒绝载入，避免吃光内存
# 整文件读进内存解码的字节上限（3 小时的 320kbps 约 430MB，太大了就走别的路）
MAX_BLOB = 256 * 1024 * 1024

# ---------------------------------------------------------------- 预解码下一首
# 「图片墙早就先把下一张解好了，音乐这边也照办」—— 换歌时的等待来自整曲解码
# （4 分钟的歌约 0.1 s，冷缓存的高码率文件能到 0.3 s 以上）。播着这首的时候把
# **下一首**的 PCM 提前解进内存，真正切过去时只查表。
# 预算按 **PCM** 算而不是文件大小：320 kbps 的 mp3 解成 int16 立体声要涨 20 倍，
# 一个 192 MB 的有声书能解出 850 MB。256 MB ≈ 24 分钟，普通歌曲（3~6 分钟）都在里面，
# 有声书 / 交响乐现场这种就老老实实现解（和 T58 的长音频闸门是同一个口径）。
PREFETCH_MAX_BYTES = 256 * 1024 * 1024

# ---------------------------------------------------------------- 长音频闸门
# 整曲解码进内存是本项目的既定设计（换精确 seek 与稳定解码），代价是
#   `采样率 × 4 字节/帧`（int16 立体声）≈ 10.6 MB/分钟（44.1 kHz）。
# 所以"这首歌到底能不能放"必须由**内存**决定，而不是写死一个"3 小时"：
#   * 主窗口启动 / 保存设置时按配置算一次 `min(max_track_minutes, 内存换算出来的分钟数)`,
#     用 `set_max_seconds()` 写进模块级 `MAX_SECONDS`；
#   * `MAX_SECONDS` 保持**模块级变量**（不是常量）：测试可以直接 monkeypatch 它，
#     没必要为了改一个上限去构造几 GB 的文件。
DEFAULT_MAX_SECONDS = 3 * 3600.0     # 没有配置时的兜底上限（≈1.86 GB）
MIN_MAX_SECONDS = 5 * 60.0           # 不许配得更小：再小连一整首普通歌都放不了
MAX_MAX_SECONDS = 12 * 3600.0        # 硬顶：再长就该走流式解码（v1.1），不是加内存
MAX_SECONDS = DEFAULT_MAX_SECONDS
# 超过上限的这个比例就先在界面上提醒"长音频、会占多少内存"（不阻止播放）。
WARN_RATIO = 0.5
# 扩展音频格式（FFmpeg）开关：主窗口按配置调用 `set_extended_decoding()`；关着时即使
# 组件文件还在硬盘上也不走它（用户明确关掉的功能不能偷偷生效）。
_EXTENDED_DECODING = False


def set_extended_decoding(enabled: bool) -> bool:
    global _EXTENDED_DECODING
    _EXTENDED_DECODING = bool(enabled)
    return _EXTENDED_DECODING


def set_max_seconds(seconds) -> float:
    """设置单曲时长上限（秒），越界夹回 [MIN_MAX_SECONDS, MAX_MAX_SECONDS]。

    返回真正生效的值。主窗口按 `min(max_track_minutes, max_track_memory_mb 换算值)`
    调用它 —— 内存才是真约束，分钟数只是给用户看的说法。
    """
    global MAX_SECONDS
    try:
        value = float(seconds)
    except (TypeError, ValueError):
        value = DEFAULT_MAX_SECONDS
    MAX_SECONDS = max(MIN_MAX_SECONDS, min(MAX_MAX_SECONDS, value))
    return MAX_SECONDS


def pcm_bytes(seconds: float, rate: int = 44100) -> int:
    """这段音频解码成 int16 立体声要占多少字节（用于提示里的"约占 XXX MB"）。"""
    try:
        return int(max(0.0, float(seconds)) * max(1, int(rate)) * 4)
    except (TypeError, ValueError):
        return 0


def seconds_for_bytes(limit_mb, rate: int = 44100) -> float:
    """内存预算（MB）换算成能放多少秒（同样的 int16 立体声口径）。"""
    try:
        mb = float(limit_mb)
    except (TypeError, ValueError):
        return DEFAULT_MAX_SECONDS
    if mb <= 0:
        return MIN_MAX_SECONDS
    return mb * 1024.0 * 1024.0 / (max(1, int(rate)) * 4.0)


def prefetch_size_ok(path: str, budget: int | None = None) -> bool:
    """这首**解出来**会不会超过预解码预算（按 PCM 算，不是文件大小）。

    先问 miniaudio 文件信息（只读头部，很便宜）：`num_frames / sample_rate` 就是时长，
    再按 `采样率 × 4 字节/帧` 折算。拿不到信息（缺依赖 / 头部损坏）就退回"文件不超过
    `MAX_BLOB`"，宁可少预解一次，也不要把几百 MB 的文件整份读进来。
    """
    limit = PREFETCH_MAX_BYTES if budget is None else int(budget)
    if limit <= 0:
        return False
    try:
        if miniaudio is not None:
            info = miniaudio.get_file_info(path)
            rate = int(info.sample_rate or 44100)
            seconds = float(info.num_frames) / float(rate)
            return pcm_bytes(seconds, rate) <= limit
    except Exception:
        pass
    try:
        return os.path.getsize(path) <= MAX_BLOB
    except OSError:
        return False


# ---------------------------------------------------------------- 音频线程
class _AudioThread(threading.Thread):
    """音频流只在这一个线程上打开 / 启动 / 停止 / 关闭。

    为什么必须固定线程：Windows 的 WASAPI 走 COM，流对象属于“创建它的那个线程
    单元（apartment）”。如果在一个线程里 open、又在另一个线程里 stop/close，
    PortAudio 里就会踩到无法解释的原生崩溃（access violation，进程直接消失）。
    换歌时的解码仍然在各自的载入线程里做，这里只负责碰设备的那几行。
    """

    def __init__(self) -> None:
        super().__init__(name="symmix-audio", daemon=True)
        self._queue: "queue.Queue" = queue.Queue()
        self.start()

    def call(self, fn, *args):  # noqa: ANN001, ANN002, ANN201
        """在本线程执行 fn(*args) 并等它跑完，返回结果（异常原样抛回调用方）。"""
        if threading.current_thread() is self:
            return fn(*args)
        done = threading.Event()
        box: list = [None, None]
        self._queue.put((fn, args, done, box))
        done.wait()
        if box[1] is not None:
            raise box[1]
        return box[0]

    def run(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                return
            fn, args, done, box = item
            try:
                box[0] = fn(*args)
            except BaseException as exc:  # pragma: no cover - 交给调用线程
                box[1] = exc
            finally:
                done.set()


_AUDIO_THREAD: _AudioThread | None = None


def audio_thread() -> _AudioThread:
    """全进程共用一个音频线程：整个程序永远只有一条流、一个 COM 单元，最省事也最稳。"""
    global _AUDIO_THREAD
    if _AUDIO_THREAD is None:
        _AUDIO_THREAD = _AudioThread()
    return _AUDIO_THREAD


# ---------------------------------------------------------------- 解码
class AudioTooLong(ValueError):
    """时长超出当前上限（`MAX_SECONDS`）。

    带上 `seconds` / `limit` / `rate` 三个数字：界面层要用它们拼一句双语提示
    （"这首歌 102 分钟，超过上限 96 分钟，约占内存 1.0 GB"）。领域层只给数据与
    一句中文兜底，别把中文句子直接塞进弹窗（见 AGENTS 不变量 13）。
    """

    def __init__(self, seconds: float = 0.0, limit: float = 0.0, rate: int = 0) -> None:
        self.seconds = float(seconds or 0.0)
        self.limit = float(limit or 0.0)
        self.rate = int(rate or 0) or 44100
        super().__init__(self._text())

    def _text(self) -> str:
        return (
            f"音频时长 {_minutes_text(self.seconds)}，超过上限 {_minutes_text(self.limit)}"
            f"（约占内存 {self.memory_mb():.0f} MB）"
        )

    def memory_mb(self) -> float:
        return pcm_bytes(self.seconds, self.rate) / (1024.0 * 1024.0)


def _minutes_text(seconds: float) -> str:
    """秒 → "1 小时 42 分" / "42 分钟" / "3 秒"（提示里用，别写成 6132 秒）。"""
    value = max(0.0, float(seconds))
    if value < 60.0:
        return f"{int(round(value))} 秒"
    total = int(round(value / 60.0))
    if total < 60:
        return f"{total} 分钟"
    hours, mins = divmod(total, 60)
    return f"{hours} 小时 {mins} 分" if mins else f"{hours} 小时"



def _check_too_long(frames, rate) -> None:
    try:
        seconds = float(frames) / float(rate)
    except (TypeError, ValueError, ZeroDivisionError):
        return
    if seconds > MAX_SECONDS:
        raise AudioTooLong(seconds, MAX_SECONDS, rate)



def _pcm_from_dec(dec) -> tuple[np.ndarray, int]:
    """miniaudio 解出来的样本 -> (int16 (n,2), 采样率)。"""
    pcm = np.frombuffer(dec.samples, dtype=np.int16).reshape(-1, dec.nchannels)
    if pcm.shape[1] == 1:
        pcm = np.repeat(pcm, 2, axis=1)
    elif pcm.shape[1] > 2:
        pcm = pcm[:, :2]
    return np.ascontiguousarray(pcm), int(dec.sample_rate)


def decode_audio(path: str) -> tuple[np.ndarray, int]:
    """把整个音频文件解码成 (int16 数组 (n,2), 采样率)。

    主路径是 miniaudio（mp3 用 mpg123），4 分钟的歌约 0.1s。它对“尾部有垃圾”的
    mp3 很宽容（多余的 ID3v1、0xAA 填充、最后一帧被截断），而 libsndfile 遇到这些
    会直接抛 `Unspecified internal error.` —— 中文曲库里这种文件并不少见。
    全部解码器都失败时，把两边的错误一起报出来，别只留一句没用的英文。
    """
    errors: list[str] = []
    try:
        size = os.path.getsize(path)
    except OSError as exc:
        raise ValueError(f"读不到文件：{exc}") from exc

    if miniaudio is not None:
        sr_hint = 0
        try:
            info = miniaudio.get_file_info(path)
            sr_hint = int(info.sample_rate or 0)
            _check_too_long(info.num_frames, info.sample_rate)
        except AudioTooLong:
            raise
        except Exception as exc:
            errors.append(f"miniaudio 读文件信息：{exc}")

        cfg = dict(
            output_format=miniaudio.SampleFormat.SIGNED16,
            nchannels=2,
            sample_rate=sr_hint or 44100,
        )
        # 不直接用 decode_file(path)：miniaudio 1.73 把路径按 UTF-8 交给 Windows 的
        # ANSI 文件接口，路径里只要带中文就返回 -1（get_file_info 走的是另一条路，
        # 所以它能认出中文路径）。自己读字节走内存解码，正好把这个坑绕过去。
        if size <= MAX_BLOB:
            try:
                with open(path, "rb") as fh:
                    blob = fh.read()
                dec = miniaudio.decode(blob, **cfg)
                _check_too_long(dec.num_frames, dec.sample_rate)
                return _pcm_from_dec(dec)
            except AudioTooLong:
                raise
            except Exception as exc:
                errors.append(f"miniaudio 内存解码：{exc}")
        try:
            dec = miniaudio.decode_file(path, **cfg)
            _check_too_long(dec.num_frames, dec.sample_rate)
            return _pcm_from_dec(dec)
        except AudioTooLong:
            raise
        except Exception as exc:
            errors.append(f"miniaudio 解码：{exc}")

    sf_error = ""
    try:
        data, sr = sf.read(path, dtype="float32", always_2d=True)
    except Exception as exc:
        sf_error = str(exc)
        errors.append(f"libsndfile：{exc}")
        data = None
    if data is None:
        # 原生解码都失败时才轮到可选的 FFmpeg（m4a / aac / wma / ape 等）。
        if _EXTENDED_DECODING:
            try:
                from . import ffmpeg_support
                if ffmpeg_support.ready():
                    pcm, sr = ffmpeg_support.decode(path)
                    _check_too_long(len(pcm), sr)
                    return pcm, int(sr)
            except AudioTooLong:
                raise
            except Exception as exc:
                errors.append(f"FFmpeg：{exc}")
        raise ValueError("；".join(errors) or "没有可用的解码器") from None
    _check_too_long(len(data), sr)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    pcm = np.clip(data * 32767.0, -32768, 32767).astype(np.int16)
    return np.ascontiguousarray(pcm), int(sr)


def compute_peaks(pcm: np.ndarray, buckets: int = PEAK_BUCKETS) -> np.ndarray:
    """从整曲 PCM 计算 (buckets, 2) 的 [min, max] 峰值，用于底部波形条。"""
    out = np.zeros((buckets, 2), dtype=np.float32)
    total = len(pcm)
    if total <= 0:
        return out
    mono = pcm.mean(axis=1, dtype=np.float32) / 32768.0
    edges = np.linspace(0, total, buckets + 1).astype(np.int64)
    for i in range(buckets):
        lo, hi = edges[i], edges[i + 1]
        if hi <= lo:
            continue
        seg = mono[lo:hi]
        out[i, 0] = float(seg.min())
        out[i, 1] = float(seg.max())
    return out


# ---------------------------------------------------------------- 引擎
class AudioEngine:
    BLOCK = 1024

    def __init__(self) -> None:
        self.path: str | None = None
        self.error: str | None = None
        # 出错类型："" 普通错误 / "too_long" 时长超上限（界面据此**自动跳下一首**，
        # 而不是弹个模态框把播放卡在这儿 —— 几万首的库里混进一个 4 小时的文件很常见）。
        self.error_kind = ""
        # 对应的数据（秒数 / 上限 / 采样率），给界面层拼双语提示用。
        self.error_data: dict | None = None
        self.peaks: np.ndarray | None = None
        self.peaks_ready = False


        self._pcm: np.ndarray | None = None
        self._total = 0
        self._src_sr = 44100
        self._pos = 0
        self._seek_req: int | None = None

        self._stream = None
        self._stream_sr = 0       # 当前音频流的采样率（0 表示没有流）
        self._stream_dev: int | None = None   # 当前流实际绑定的输出设备索引
        # 这条流"本来是开在哪台设备上"的名字：索引会在重新枚举后整体前移，
        # 只比索引会把扬声器当成那台已经关机的蓝牙音箱（T79）。
        self._stream_name = ""
        # 配置里的输出设备（""=跟随系统默认）。按名字记，因为设备索引会随插拔变化。
        self._device_spec = audio_devices.FOLLOW_DEFAULT
        self._device_fallback = False   # 指定设备打不开、已经退回默认设备（别每 3 秒重试）
        # Windows 当前默认播放端点的 ID：PortAudio 的默认索引是 Pa_Initialize() 时的快照，
        # 插耳机 / 连蓝牙之后不会自己变；靠它发现“Windows 换了默认”（T138）。
        self._system_default_id = ""
        self._ctl = audio_thread()   # 所有音频设备的开关都在这个线程上做
        self._playing = False
        self._paused = False
        self._finished = False
        self._loading = False
        self._load_token = 0
        self._autoplay = True
        self._start_at = 0.0

        self._volume = 0.85
        self._gain = 0.85

        # ---- 「下一首」的预解码缓存（T112）----
        # 单个元组 `(path, pcm, peaks, sr)`，**只留一首**：一首 5 分钟的歌约 50 MB，
        # 留十首就是 500 MB，那不叫缓存叫漏内存（T19 的教训）。
        # 它不落盘、不写配置：进程退出就没了 —— 这是"提前算好"，不是"记住什么"。
        self._prefetch: tuple[str, np.ndarray, np.ndarray, int] | None = None
        self._prefetch_pending = ""     # 正在后台解的那条路径（"" = 没在解）

        self._viz_buf = np.zeros(VIZ_BUF, dtype=np.float32)
        self._viz_w = 0
        self.xruns = 0            # 音频缓冲欠载次数（诊断用）

    # ------------------------------------------------------------ 状态
    @property
    def is_playing(self) -> bool:
        return self._playing and not self._paused

    @property
    def is_paused(self) -> bool:
        return self._playing and self._paused

    @property
    def is_loading(self) -> bool:
        return self._loading

    @property
    def is_loaded(self) -> bool:
        return self._pcm is not None

    @property
    def position(self) -> float:
        if not self._src_sr:
            return 0.0
        return self._pos / float(self._src_sr)

    @property
    def duration(self) -> float:
        if not self._src_sr:
            return 0.0
        return self._total / float(self._src_sr)

    @property
    def volume(self) -> float:
        return self._volume

    def set_volume(self, value: float) -> None:
        self._volume = max(0.0, min(1.0, float(value)))

    def set_extended_decoding(self, enabled: bool) -> bool:
        """按配置开关可选的 FFmpeg 扩展解码（模块级开关，所有解码线程共用）。"""
        return set_extended_decoding(enabled)

    def consume_finished(self) -> bool:
        if self._finished:
            self._finished = False
            return True
        return False

    # ------------------------------------------------------------ 载入
    def prefetch(self, path: str | None) -> bool:
        """提前把 `path` 解码好放进内存（后台线程，立刻返回）。

        返回 True 表示"这条不在缓存里，已经派活去解了"（或者已经备好）；
        False 表示这次不需要解：路径为空 / 就是正在放的这首 / 解出来太大 / 文件不在。

        幂等：同一条路径重复调用（`_refresh_preview()` 每次切歌都会问一遍）
        不会重复解码 —— 编解码是 CPU 活，问一次解一遍就成了"每切一首都白解两遍"。
        换成另一条路径时**先丢掉旧缓存**：缓存只留一首，内存不叠加。
        """
        if not path:
            return False
        if self._prefetch is not None and self._prefetch[0] == path:
            return True
        if self._prefetch_pending == path:
            return True
        if self.path == path and (self._pcm is not None or self._loading):
            return False        # 就是正在放（或正在载入）的这首，别白解一遍
        if not prefetch_size_ok(path):
            return False        # 太长 / 文件不在：等真正切歌时由载入路径报错
        self._prefetch = None
        self._prefetch_pending = path
        threading.Thread(
            target=self._prefetch_job, args=(path,), name="symmix-prefetch", daemon=True
        ).start()
        return True

    def _prefetch_job(self, path: str) -> None:
        """在后台线程里解下一首。

        失败一律**静默**：超长、损坏、盘拔了都只是"这次没有缓存"，播放照旧；
        真正切到这首时 `_load_job` 会照常给出错误，界面该提示就提示、该跳下一首就跳。
        """
        try:
            pcm, sr = decode_audio(path)
            peaks = compute_peaks(pcm)
        except Exception:
            if self._prefetch_pending == path:
                self._prefetch_pending = ""
            return
        if self._prefetch_pending != path:
            return          # 期间又换了猜测 / 用户已经切歌：这份结果作废
        self._prefetch_pending = ""
        self._prefetch = (path, pcm, peaks, sr)

    def _take_prefetch(self, path: str):
        """取出为 `path` 准备好的那份解码结果（**取出即作废**，同一份不占两次内存）。"""
        item = self._prefetch
        if item is not None and item[0] == path:
            self._prefetch = None
            return item
        return None

    def clear_prefetch(self) -> None:
        """丢掉预解码缓存（退出程序时调用；后台正在解的那份结果也会被作废）。"""
        self._prefetch = None
        self._prefetch_pending = ""

    def load(self, path: str, *, autoplay: bool = True, start: float = 0.0) -> None:
        """异步载入：解码在后台线程完成，界面上可以显示“载入中”。

        start：载入完成后把播放位置定位到该秒数（用于恢复上次播放进度）。
        autoplay=False 时只是定位好等着，不会自动出声。

        只清空曲目数据、不关音频流：采样率一样时换歌可以直接复用同一条流，
        切歌立刻出声（反复开关音频设备既慢，也容易踩到 PortAudio 的原生坑）。

        `prefetch()` 已经把这首解好的话，这里只查表、不再解一遍（T112）。
        """
        hint = self._take_prefetch(path)
        self._reset(keep_stream=True)
        self._load_token += 1
        token = self._load_token
        self.path = path
        self.error = None
        self.error_kind = ""
        self.error_data = None
        self._loading = True

        self._autoplay = bool(autoplay)
        try:
            self._start_at = max(0.0, float(start or 0.0))
        except (TypeError, ValueError):
            self._start_at = 0.0
        threading.Thread(
            target=self._load_job, args=(path, token, hint), name="symmix-loader", daemon=True
        ).start()

    def _load_job(self, path: str, token: int, hint=None) -> None:
        try:
            if hint is not None and hint[0] == path:
                _p, pcm, peaks, sr = hint
            else:
                pcm, sr = decode_audio(path)
                peaks = compute_peaks(pcm)

        except AudioTooLong as exc:
            # 时长超上限：**带上数字**交回主线程，由它决定怎么提示、要不要自动跳下一首。
            # 这里不弹窗、不自己换歌：引擎属于基础层，不认识播放列表。
            if token == self._load_token:
                self.error = str(exc)
                self.error_kind = "too_long"
                self.error_data = {
                    "seconds": exc.seconds,
                    "limit": exc.limit,
                    "rate": exc.rate,
                }
                self._loading = False
            return
        except Exception as exc:
            if token == self._load_token:
                self.error = f"无法解码：{exc}"
                self.error_kind = "decode"
                self.error_data = None
                self._loading = False
            return

        if token != self._load_token:
            return  # 用户已经切歌了

        if self._stream is not None and self._stream_sr != sr:
            # 采样率变了：先关掉旧流，避免它用错误的速率播一小段新数据
            self._close_stream()

        self._pcm = pcm
        self._total = len(pcm)
        self._src_sr = sr
        self._pos = 0
        self._seek_req = None
        self._finished = False
        self.peaks = peaks
        self.peaks_ready = True
        self._viz_buf[:] = 0.0
        self._viz_w = 0

        # 恢复上次播放进度（离末尾太近就没必要了，直接从头开始）
        start = self._start_at
        self._start_at = 0.0
        if start > 0.0 and self.duration > 0:
            if self.duration > 6.0 and start > self.duration - 3.0:
                start = 0.0
            self._pos = int(start * self._src_sr)

        # 先把播放状态准备好，再开流：这样第一个回调就能立刻出声，不会丢开头
        self._paused = False
        self._gain = self._volume
        self._playing = bool(self._autoplay)

        if not self._open_stream(sr):
            self._playing = False
            self._loading = False
            return
        self._loading = False

    def _open_stream(self, samplerate: int) -> bool:
        return bool(self._ctl.call(self._open_stream_now, samplerate))

    # ------------------------------------------------------------ 输出设备
    @property
    def output_device(self) -> str:
        """当前配置的输出设备（""=跟随系统默认）。"""
        return self._device_spec

    def set_output_device(self, spec_text: str | None) -> None:
        """切换输出设备（配置值，""=跟随系统默认），正在播放时立刻搬过去。

        为什么必须重建流：PortAudio 的默认设备是在**建流那一刻**定下来的，
        已开的流不会因为 Windows 换了默认输出而自己搬家（见 T20）。
        """
        spec_text = str(spec_text or "")
        if spec_text == self._device_spec and not self._device_fallback:
            self.sync_output_device()   # 配置没变：至少看一眼系统默认设备有没有换
            return
        self._device_spec = spec_text
        self._device_fallback = False   # 用户重新选过（或之前退回默认过）：允许再试一次
        self._ctl.call(self._reopen_now)

    def sync_output_device(self) -> bool:
        """系统默认输出设备变了（例如蓝牙音箱刚连上）就把流搬过去。

        返回是否真的重建过流。主窗口在状态轮询里低频调用它，这样用户
        在 Windows 里切了输出后，正在放的音乐会自动跟着走。
        """
        # 注意：**流没了也照样进来**（T79）。蓝牙音箱关机 / 被拔掉时 PortAudio 会把流弄死，
        # 开流也可能失败把 `_stream` 清成 None —— 原来这里直接 `return False`，
        # 于是再也没有人重开，用户只能"切到别的输出再切回跟随默认"才听得到声音。
        return bool(self._ctl.call(self._sync_device_now))

    def refresh_devices(self) -> bool:
        """重新枚举输出设备，再按当前设置把流重开（蓝牙音箱刚连上时用，T77）。

        「刷新设备」按钮原来只是再列一次设备 —— 可 PortAudio 的设备表是
        `Pa_Initialize()` 那一刻的快照，蓝牙这类后连上的设备根本不在里面，
        于是用户看到的是"能听歌，但列表里没有它，退出重开才刷得到"。

        为什么整套动作必须交给音频线程（`_ctl`）：`Pa_Terminate()` 会连带作废
        正在用的那条流，而流只许在创建它的线程里关 / 开（不变量 1）。
        顺序：关流 -> 重新初始化（重新枚举）-> 按原设备设置重开 -> 接着播。
        没有曲目载入时只做前半段，等下一次开流自然生效。
        """
        return bool(self._ctl.call(self._refresh_devices_now))

    def _refresh_devices_now(self) -> bool:
        # 先关流：`Pa_Terminate()` 会连带作废正在用的那条流（不变量 1）
        self._close_stream_now()
        audio_devices.rescan(sd)
        # 重新枚举之后再判一次：上次"指定设备不在 → 退回默认"的结论可能已经不成立
        # （那台蓝牙音箱现在真的在表里了），要给它一次机会。
        self._device_fallback = False
        return self._reopen_now()

    def _wanted_device(self) -> tuple[int | None, str]:
        return audio_devices.resolve(self._device_spec, sd)

    def _system_default_changed(self) -> bool:
        """Windows 的默认播放端点是不是换了？（只在跟随系统默认时探，T138）

        为什么不能只靠 `wanted != _stream_dev`：PortAudio 的默认索引是
        `Pa_Initialize()` 那一刻的缓存，外放插耳机之后它可能一直返回旧索引，
        `_wanted_device()` 与 `_stream_dev` 相等，于是每 3 秒都得出“设备没变”。
        这里改问 Windows 自己（`IMMDeviceEnumerator`）拿到此刻的默认端点 ID；
        端点变了就重新初始化 PortAudio（`_refresh_devices_now`），默认索引才会更新。
        """
        if self._device_spec:
            return False   # 用户指定了输出设备：Windows 默认换成什么与他无关
        current = audio_devices.system_default_output_id()
        if not current:
            return False   # 非 Windows / COM 不可用：保持原来的纯 PortAudio 判断
        previous = self._system_default_id
        self._system_default_id = current
        return bool(previous and previous != current)

    def _sync_device_now(self) -> bool:
        if self._device_fallback:
            # 已经从指定设备退回默认了：不要每隔几秒重试一次，白白打断播放
            return False
        endpoint_changed = self._system_default_changed()
        wanted, problem = self._wanted_device()
        if problem:
            self.error = problem
        if self._stream is None:
            # 流已经不在了（蓝牙音箱关机 / 被拔掉时 PortAudio 会把流停掉并关掉）：
            # 只要还该出声就自己重开一条，别等用户去设置里手动切两下（T79）。
            if endpoint_changed and self._pcm is not None and self._playing:
                # 默认端点换了但 PortAudio 还拿着旧表：重新枚举再重开（T138）
                return self._refresh_devices_now()
            return self._recover_stream_now()
        if not self._stream_alive():
            return self._refresh_devices_now() if endpoint_changed else self._reopen_now()
        if wanted == self._stream_dev and audio_devices.name_at(wanted, sd) == self._stream_name:
            if endpoint_changed:
                # PortAudio 的默认索引没跟上 Windows：重新枚举后才会露出耳机（T138）
                return self._refresh_devices_now()
            return False
        return self._reopen_now()

    def _stream_alive(self) -> bool:
        """这条流还在跑吗？设备被拔掉 / 关机后 PortAudio 会把流停掉，但对象还在（T79）。"""
        return getattr(self._stream, "active", True) is not False

    def _recover_stream_now(self) -> bool:
        """流没了、但本来该出声：自己重开一条（T79）。

        为什么要"自己"重开：蓝牙音箱关机之后，`_open_stream_now()` 可能失败并把
        `_stream` 清成 None；再往后 Windows 把默认输出换成内置扬声器，
        原本没有任何人会发现这件事 —— 用户看到的是"静音，只有手动切两下设备才好"。
        条件写死成"有曲目 + 本来在放"，所以停止 / 播完 / 退出程序都不会凭空开流。
        """
        if self._pcm is None or not self._playing:
            return False
        return self._reopen_now()

    def _reopen_now(self) -> bool:
        """按当前设备设置重建流：关旧流 -> 开新流 -> 接着播（位置不变）。"""
        was_playing = self._playing and not self._paused
        samplerate = self._stream_sr or self._src_sr
        self._close_stream_now()
        if self._pcm is None or not samplerate:
            return True
        ok = self._open_stream_now(int(samplerate))
        if ok:
            self._playing = was_playing
        # 开不出来时**不动 `_playing`**：那只是"这台设备现在开不了"，播放意图还在 ——
        # 下一次轮询（`_recover_stream_now`）要接着试着把声音接回来（T79）。
        # 原来这里写的是 `self._playing = was_playing and ok`，一失败就把意图也丢了，
        # 于是"刷新设备失败"之后再也没有人重开。
        return ok

    def _open_stream_now(self, samplerate: int) -> bool:
        if sd is None:
            self.error = "未安装 sounddevice，无法播放。"
            return False
        device, problem = self._wanted_device()
        if problem:
            self.error = problem
        if (
            self._stream is not None
            and self._stream_sr == samplerate
            and self._stream_dev == device
        ):
            return True   # 同设备、同采样率：复用已在跑的音频流，换歌立刻出声
        self._close_stream_now()
        last_exc: Exception | None = None
        landed: int | None = None
        ok = False
        for index in self._device_chain(device):
            try:
                stream = self._make_stream(samplerate, index)
                stream.start()
            except Exception as exc:   # 蓝牙断了 / 被独占 / WASAPI 不认这个采样率
                last_exc = exc
                continue
            self._stream = stream
            self._stream_sr = samplerate
            # 记成“用户/系统要求的那个索引”：即使实际开在同名设备的另一个接口上，
            # 也算这台设备已经满足了，否则状态轮询每 3 秒都会以为设备变了又重建一次。
            self._stream_dev = device
            # 同时记下这台设备的名字：重新枚举之后索引会整体前移，只比索引会认错设备（T79）。
            self._stream_name = audio_devices.name_at(device, sd)
            landed = index
            ok = True
            break

        if not ok:
            self.error = f"无法打开音频输出设备：{last_exc}"
            self._stream = None
            self._stream_sr = 0
            self._stream_dev = None
            self._stream_name = ""
            return False
        if landed is None and device is not None:
            # 指定设备的所有接口都打不开，最后是在系统默认上出声的：告诉用户一声，
            # 并且别再每 3 秒重试（那会让声音一直被打断）。
            self._stream_dev = None
            self._device_fallback = True
            self.error = (
                f"音频输出设备「{audio_devices.spec_label(self._device_spec)}」"
                f"打不开（{last_exc}），已改用系统默认设备。"
            )
        else:
            self._device_fallback = False
        return True

    def _device_chain(self, device: int | None) -> list[int | None]:
        """依次尝试的设备：指定接口 -> 同一台设备的其它接口 -> （最后）系统默认。

        中间那一步是为了 WASAPI：它在共享模式只接受设备自己的混音采样率，44.1 kHz 的歌
        会报 `Invalid sample rate`；同一台音箱在 DirectSound / MME 下能自动重采样。
        只切接口、不切设备，用户听到的还是他选的那台音箱。
        """
        chain: list[int | None] = [device]
        for index in audio_devices.siblings(self._device_spec, sd):
            if index not in chain:
                chain.append(index)
        if None not in chain:
            chain.append(None)   # 兜底：系统默认（声音至少不断）
        return chain

    def _make_stream(self, samplerate: int, device: int | None):
        # 用 RawOutputStream 自己做 numpy 视图：sounddevice 的 OutputStream 内部
        # 每个回调都要执行 `data.shape = -1, channels`（numpy 2.5 已弃用，偶发原生崩溃），
        # 而且会额外产生大量 DeprecationWarning。Raw 版本既稳又快。
        return sd.RawOutputStream(
            samplerate=samplerate,
            channels=2,
            dtype="float32",
            blocksize=self.BLOCK,
            # 用 high 而不是 low：界面绘制（尤其是示波器）偶尔会占住 GIL 几毫秒，
            # 设备缓冲给大一些可以吸收这种抖动，避免缓冲区欠载产生"吱嘎"声。
            latency="high",
            device=device,   # None = 跟随系统默认输出设备
            callback=self._callback,
        )

    # ------------------------------------------------------------ 控制
    def play(self) -> None:
        if self._pcm is None:
            return
        if self._pos >= self._total > 0:
            self._seek_req = 0
        self._finished = False
        self._paused = False
        self._playing = True

    def pause(self) -> None:
        if self._playing:
            self._paused = True

    def toggle(self) -> None:
        if self.is_playing:
            self.pause()
        else:
            self.play()

    def stop(self) -> None:
        self._playing = False
        self._paused = False
        self._finished = False
        self.seek(0.0)

    def seek(self, seconds: float) -> None:
        if self._pcm is None:
            return
        was_finished = self._finished
        seconds = max(0.0, min(float(seconds), max(self.duration - 0.02, 0.0)))
        frame = int(seconds * self._src_sr)
        self._seek_req = frame
        self._finished = False
        if self._paused or not self._playing:
            # 暂停/停止状态下立刻生效，界面上拖动进度条能马上看到
            self._pos = frame
            self._seek_req = None
        if was_finished and not self._paused:
            self._playing = True   # 播完后拖动进度条，直接从新位置继续放


    def _reset(self, *, keep_stream: bool) -> None:
        """停止播放并丢掉当前曲目的数据（曲目文件可能已经被删掉了）。

        keep_stream=True 时保留音频流：采样率一样的话下首歌可以直接接着用。
        """
        self._playing = False
        self._paused = False
        self._loading = False
        self._finished = False
        self._load_token += 1     # 让还在跑的载入线程作废
        self._pcm = None
        self._total = 0
        self._pos = 0
        self._seek_req = None
        # 可视化用的采样环也一起清零：它是"最近几毫秒的采样"，留着的话停止播放后
        # 示波器/频谱还会把上一首的最后一帧画在屏幕上（T66）。
        self._viz_buf.fill(0.0)
        self._viz_w = 0
        if not keep_stream:
            self._close_stream()

    def _close_stream(self) -> None:
        """关掉并丢弃音频流（退出程序、换采样率时才需要）。"""
        self._ctl.call(self._close_stream_now)

    def _close_stream_now(self) -> None:
        stream, self._stream = self._stream, None
        self._stream_sr = 0
        self._stream_dev = None
        self._stream_name = ""
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass

    def close(self) -> None:
        self.clear_prefetch()
        self._reset(keep_stream=False)

    shutdown = close

    # ------------------------------------------------------------ PortAudio 回调
    def _callback(self, outdata, frames, time_info, status) -> None:  # noqa: ANN001
        try:
            # RawOutputStream 给的是 cffi 缓冲区，这里自己做 (frames, 2) 的 float32 视图
            out = np.frombuffer(outdata, dtype=np.float32).reshape(-1, 2)
        except Exception:  # pragma: no cover - 缓冲区异常时放弃这一块
            return
        try:
            if status:
                # 缓冲区欠载/溢出计数：出现"吱嘎"声时可以用它来确认原因
                self.xruns += 1
            pcm = self._pcm
            if pcm is None or not self._playing or self._paused:
                out.fill(0.0)
                return
            req = self._seek_req
            if req is not None:
                self._seek_req = None
                self._pos = max(0, min(int(req), max(self._total - 1, 0)))
            pos = self._pos
            end = pos + frames
            if end >= self._total:
                n = max(0, self._total - pos)
                if n:
                    out[:n] = pcm[pos:pos + n].astype(np.float32) * (1.0 / 32768.0)
                if n < frames:
                    out[n:] = 0.0
                self._pos = self._total
                self._finished = True
                self._playing = False
                return

            block = pcm[pos:end].astype(np.float32) * (1.0 / 32768.0)
            self._push_viz(block.mean(axis=1))

            gain = self._gain
            target = self._volume
            if abs(target - gain) > 1e-4:
                ramp = np.linspace(gain, target, frames, dtype=np.float32)
                out[:] = block * ramp[:, None]
                self._gain = target
            elif abs(gain - 1.0) > 1e-4:
                out[:] = block * gain
            else:
                out[:] = block
            self._pos = end
        except Exception:
            try:
                out.fill(0.0)
            except Exception:
                pass

    def _push_viz(self, mono: np.ndarray) -> None:
        buf = self._viz_buf
        n = len(mono)
        if n >= len(buf):
            buf[:] = mono[-len(buf):]
            self._viz_w = 0
            return
        w = self._viz_w
        end = w + n
        if end <= len(buf):
            buf[w:end] = mono
        else:
            head = len(buf) - w
            buf[w:] = mono[:head]
            buf[:n - head] = mono[head:]
        self._viz_w = end % len(buf)

    # ------------------------------------------------------------ 可视化数据
    def get_scope(self, n: int = 2048) -> np.ndarray:
        buf = self._viz_buf
        n = min(int(n), len(buf))
        if n <= 0:
            return np.zeros(0, dtype=np.float32)
        w = self._viz_w
        if w >= n:
            return buf[w - n: w].copy()
        tail = buf[len(buf) - (n - w):].copy()
        return np.concatenate((tail, buf[:w]))

    def get_spectrum(self, n: int = 4096, bands: int = 32) -> np.ndarray:
        data = self.get_scope(n)
        out = np.zeros(bands, dtype=np.float32)
        if len(data) < 64 or not np.any(data):
            return out
        window = np.hanning(len(data)).astype(np.float32)
        spec = np.abs(np.fft.rfft(data * window))
        if len(spec) < bands + 2:
            return out
        edges = np.unique(np.geomspace(1, len(spec) - 1, bands + 1).astype(int))
        for i in range(min(bands, len(edges) - 1)):
            lo = edges[i]
            hi = max(lo + 1, edges[i + 1])
            out[i] = float(spec[lo:hi].mean())
        out = np.log1p(out * 40.0)
        return np.clip(out / 2.6, 0.0, 1.0)



