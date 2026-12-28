"""目录扫描：受支持的音频/图片文件收集 + 不支持文件的统计提示。"""
from __future__ import annotations

import os
from collections import Counter
from dataclasses import dataclass, field

# ---------------------------------------------------------------- 音频格式
# 以 libsndfile（soundfile 内置）实际支持的格式为准来推导扩展名，
# 这样不会对用户“承诺”本机其实解不了的格式。
_SF_FORMAT_EXTS = {
    "MP3": [".mp3", ".mp2", ".mpga"],
    "FLAC": [".flac"],
    "WAV": [".wav", ".wave"],
    "WAVEX": [".wav"],
    "RF64": [".rf64"],
    "W64": [".w64"],
    "OGG": [".ogg", ".oga", ".opus"],
    "AIFF": [".aiff", ".aif", ".aifc"],
    "AU": [".au", ".snd"],
    "CAF": [".caf"],
}

# 常见但本机不支持的媒体格式（用于“发现 N 个不支持的文件”的提示）
KNOWN_UNSUPPORTED_AUDIO = {
    ".m4a", ".m4b", ".mp4", ".aac", ".wma", ".ape", ".wv", ".tta", ".tak",
    ".dsf", ".dff", ".mid", ".midi", ".amr", ".ac3", ".dts", ".spx",
    ".mkv", ".avi", ".mov", ".flv", ".wmv", ".webm", ".ts", ".rm", ".rmvb",
}

# ---------------------------------------------------------------- 图片格式
# 只认常见图片格式（Pillow 的 registered_extensions 里还有 pdf/hdf5 等奇怪项）
_COMMON_IMAGE_EXTS = {
    ".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".bmp", ".dib", ".gif",
    ".webp", ".tif", ".tiff", ".ico", ".avif", ".j2k", ".jp2", ".jpx",
    ".jpc", ".tga", ".qoi", ".icns", ".ppm", ".pgm", ".pbm", ".dds",
    ".pcx", ".sgi", ".apng", ".mpo",
}
KNOWN_UNSUPPORTED_IMAGE = {
    ".heic", ".heif", ".raw", ".cr2", ".cr3", ".nef", ".arw", ".dng",
    ".orf", ".rw2", ".svg", ".svgz", ".psd", ".xcf", ".eps", ".ai",
    ".hdr", ".exr", ".jxl",
}

_SKIP_DIR_NAMES = {
    "$recycle.bin", "system volume information", "recycler", "node_modules",
    ".git", ".svn", "__pycache__",
}


def _probe_audio_exts() -> dict[str, str]:
    """返回 {扩展名: 格式名}，只保留本机 libsndfile 真正支持的格式。"""
    exts: dict[str, str] = {}
    try:
        import soundfile as sf

        available = set(sf.available_formats().keys())
    except Exception:  # pragma: no cover
        available = {"MP3", "FLAC", "WAV", "OGG", "AIFF"}
    for fmt, candidates in _SF_FORMAT_EXTS.items():
        if fmt in available:
            for ext in candidates:
                exts[ext] = fmt
    return exts


AUDIO_EXTS: dict[str, str] = _probe_audio_exts()
SUPPORTED_AUDIO_EXTS = set(AUDIO_EXTS.keys())


def _probe_image_exts() -> set[str]:
    try:
        from PIL import Image

        registered = set(Image.registered_extensions().keys())
    except Exception:  # pragma: no cover
        registered = _COMMON_IMAGE_EXTS
    return _COMMON_IMAGE_EXTS & registered


SUPPORTED_IMAGE_EXTS = _probe_image_exts()


def is_audio(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in SUPPORTED_AUDIO_EXTS


def is_image(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in SUPPORTED_IMAGE_EXTS


@dataclass
class ScanResult:
    root: str
    files: list[str] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)
    errors: int = 0
    # 被 cancel 回调中途叫停（用户在扫描时关了窗口，见 T44）。
    # 这个标记存在的意义：调用方必须能区分"这个目录里真没有文件"和"还没扫完"，
    # 否则扫描结果会被当成完整结果拿去重建播放列表 / 清缓存。
    cancelled: bool = False

    @property
    def count(self) -> int:
        return len(self.files)

    def unsupported_summary(self, limit: int = 4) -> str:
        if not self.unsupported:
            return ""
        counter = Counter(os.path.splitext(p)[1].lower() for p in self.unsupported)
        parts = [f"{ext or '(无扩展名)'}×{n}" for ext, n in counter.most_common(limit)]
        more = "" if len(counter) <= limit else f" 等 {len(counter)} 种"
        return "、".join(parts) + more

    def message(self, kind: str = "音乐") -> str:
        if self.count and self.unsupported:
            return (
                f"可播放{kind} {self.count} 个；\n"
                f"发现 {len(self.unsupported)} 个不支持的文件（{self.unsupported_summary()}），已自动排除。"
            )
        if self.count:
            return f"可播放{kind} {self.count} 个。"
        if self.unsupported:
            return (
                f"该目录下没有可播放的{kind}。\n"
                f"发现 {len(self.unsupported)} 个不支持的文件（{self.unsupported_summary()}）。"
            )
        return f"该目录下没有找到任何{kind}文件。"


def _walk_files(
    root: str,
    result: ScanResult,
    supported_exts: set[str],
    known_exts: set[str],
    cancel=None,
) -> None:
    try:
        walker = os.walk(root, onerror=lambda e: None)
        for dirpath, dirnames, filenames in walker:
            # 每进一个目录问一次"还要不要继续"。用户关窗口时扫描线程必须能立刻收手，
            # 否则 QThread 会在运行中被析构、进程直接 abort（T44）。按**目录**判而不是
            # 按文件判：一次 os.walk 的系统调用代价远大于一次函数调用，按文件判纯属浪费。
            if cancel is not None and cancel():
                result.cancelled = True
                return
            dirnames[:] = [
                d for d in dirnames
                if d.lower() not in _SKIP_DIR_NAMES and not d.startswith(".")
            ]
            for name in filenames:
                ext = os.path.splitext(name)[1].lower()
                if ext in supported_exts:
                    result.files.append(os.path.join(dirpath, name))
                elif ext in known_exts:
                    result.unsupported.append(os.path.join(dirpath, name))
    except OSError:
        result.errors += 1


def scan_audio(root: str, cancel=None, extra_exts=None) -> ScanResult:
    result = ScanResult(root=root)
    supported = set(SUPPORTED_AUDIO_EXTS) | {str(e).lower() for e in (extra_exts or ())}
    _walk_files(
        root,
        result,
        supported,
        supported | KNOWN_UNSUPPORTED_AUDIO,
        cancel=cancel,
    )
    result.files.sort(key=lambda p: p.lower())
    return result


def scan_images(root: str, cancel=None) -> ScanResult:
    result = ScanResult(root=root)
    _walk_files(
        root,
        result,
        SUPPORTED_IMAGE_EXTS,
        SUPPORTED_IMAGE_EXTS | KNOWN_UNSUPPORTED_IMAGE,
        cancel=cancel,
    )
    result.files.sort(key=lambda p: p.lower())
    return result


def scan_many(roots: list[str], kind: str = "music", progress=None, cancel=None,
              extra_audio_exts=None) -> ScanResult:
    """扫描多个根目录并合并结果（按路径去重）。progress(done, total) 为可选回调。

    `cancel`（无参回调，返回 True 表示"别扫了"）用于**退出路径**：用户在扫描途中
    关窗口时，后台线程要能在几十毫秒内收手。被叫停时返回的结果 `cancelled=True`，
    内容只是"扫到这里"，调用方不能当完整结果用（见 T44）。
    """
    merged = ScanResult(root="; ".join(roots))
    seen: set[str] = set()
    total = len(roots) or 1
    for i, root in enumerate(roots):
        if cancel is not None and cancel():
            merged.cancelled = True
            return merged
        if os.path.isdir(root):
            part = (
                scan_audio(root, cancel=cancel, extra_exts=extra_audio_exts)
                if kind == "music"
                else scan_images(root, cancel=cancel)
            )
            for path in part.files:
                k = os.path.normcase(os.path.abspath(path))
                if k not in seen:
                    seen.add(k)
                    merged.files.append(path)
            merged.unsupported.extend(part.unsupported)
            if part.cancelled:
                merged.cancelled = True
                return merged
        if progress:
            progress(i + 1, total)
    merged.files.sort(key=lambda p: p.lower())
    return merged

