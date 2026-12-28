"""可选的扩展音频格式解码（FFmpeg 组件，默认关）。

为什么单独一个组件而不是加依赖：
* m4a / aac / wma / ape 这类格式在 Windows 曲库里很常见，但 miniaudio / libsndfile
  解不了；为了它们让整个程序背一个 100 MB 的二进制，平时又用不上，不划算；
* 用户打开「扩展音频格式」后再下载 FFmpeg（只取 `ffmpeg.exe` 一个文件）到
  `<程序目录>\\extras\\ffmpeg`，便携语义与识别组件一致；
* 这一层是纯逻辑（不 import Qt、不读配置）：下载 / 解压 / 状态检查 / 调 ffmpeg 解码。
  下载走 `.dl-*.part` + 原子替换，取消 / 断网不留半份（同 `downloader.py` 的规矩）。
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import time
import zipfile

import numpy as np

from . import downloader
from .config import APP_DIR

EXE_NAME = "ffmpeg.exe"
OUTPUT_RATE = 44100
# 打开开关后由 FFmpeg 接手的扩展名。只列音频格式：midi 这类 FFmpeg 也放不好的不承诺；
# 视频容器（mkv / avi…）仍按「不支持」处理，避免把整部电影当音乐扫进来。
EXTENDED_AUDIO_EXTS = frozenset({
    ".m4a", ".m4b", ".aac", ".wma", ".ape", ".wv", ".tta", ".tak",
    ".dsf", ".dff", ".ac3", ".dts", ".spx", ".amr", ".mka",
})
FFMPEG_ZIP_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
FFMPEG_MIRRORS = (
    "https://ghproxy.net/",
    "https://gh-proxy.com/",
)
# 镜像把完整原始 URL 接在自己主机后面；`.sha256` / `.ver` 也走同一条路径。
FFMPEG_ZIP_URLS = (FFMPEG_ZIP_URL,) + tuple(p + FFMPEG_ZIP_URL for p in FFMPEG_MIRRORS)
FFMPEG_COMPONENT_MB = 110
_ARCHIVE_NAME = "ffmpeg-release-essentials.zip"
# 上游发布元数据（比 zip 小得多）：官方源 + 镜像都试，全部拿不到才退回这两份
# 测过的基线值。校验失败时绝不覆盖现有组件，所以钉住的值只用于“离线时也 fail closed”。
FFMPEG_VERSION_SUFFIX = ".ver"
FFMPEG_SHA256_SUFFIX = ".sha256"
FFMPEG_RELEASE_VERSION = "9.1"
FFMPEG_RELEASE_SHA256 = "b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd"
_METADATA_TIMEOUT = 15.0
_SHA256_RE = re.compile(r"\b([0-9a-fA-F]{64})\b")
_VERSION_RE = re.compile(r"[vVn]?(\d+(?:\.\d+)+)")
_VERSION_LINE_RE = re.compile(r"ffmpeg\s+version\s+([^\s]+)", re.IGNORECASE)


def root() -> str:
    """组件根目录（测试 monkeypatch 这一个，和 downloader.root() 同一套便携语义）。"""
    return APP_DIR


def install_dir() -> str:
    return os.path.join(root(), "extras", "ffmpeg")


def exe_path() -> str:
    return os.path.join(install_dir(), EXE_NAME)


def ready() -> bool:
    try:
        return os.path.isfile(exe_path()) and os.path.getsize(exe_path()) > 1024 * 1024
    except OSError:
        return False


def status() -> dict:
    ok = ready()
    return {"lib": ok, "ready": ok, "path": exe_path() if ok else "", "mb": FFMPEG_COMPONENT_MB}


def extended_audio_exts() -> frozenset[str]:
    """当前真正能扫描 / 解码的扩展名（组件没装好时为空）。"""
    return EXTENDED_AUDIO_EXTS if ready() else frozenset()


def extended_counts(paths) -> dict[str, int]:
    """按扩展名统计一批路径里有多少是扩展音频格式（纯函数，给安装后的统计用）。

    返回 `{".m4a": 2, ".wma": 1}`；只数 `EXTENDED_AUDIO_EXTS` 里的，其余忽略。
    """
    counts: dict[str, int] = {}
    for raw in paths or ():
        ext = os.path.splitext(str(raw or ""))[1].lower()
        if ext in EXTENDED_AUDIO_EXTS:
            counts[ext] = counts.get(ext, 0) + 1
    return counts


def _cache_busted(url: str) -> str:
    """给元数据 URL 加一个时间戳参数，避免代理缓存一直返回旧版本号。"""
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}t={int(time.time())}"


def parse_sha256(text: str) -> str:
    """从 `.sha256` 文件正文里取出 64 位十六进制摘要（兼容 `hash  filename` 格式）。"""
    match = _SHA256_RE.search(str(text or ""))
    return match.group(1).lower() if match else ""


def parse_version(text: str) -> str:
    """从 `.ver` 正文里取出版本号（`9.1` / `v9.1` / `n9.1` 都归一成 `9.1`）。"""
    match = _VERSION_RE.search(str(text or "").strip())
    return match.group(1) if match else ""


def _fetch_text(url: str, timeout: float) -> str:
    """读取一个小的纯文本发布元数据文件；测试里 monkeypatch 这一个入口。"""
    with downloader._open(url, timeout=timeout) as resp:
        raw = resp.read(64 * 1024)
    return raw.decode("utf-8", "replace")


def _read_metadata_value(suffix: str, parser, timeout: float) -> tuple[str, str]:
    """依次从官方源 / 镜像取一份元数据；返回 `(值, 错误串)`。"""
    errors: list[str] = []
    for base in FFMPEG_ZIP_URLS:
        url = _cache_busted(base + suffix)
        try:
            value = parser(_fetch_text(url, timeout))
        except Exception as exc:  # noqa: BLE001 - 网络错误一律回错误串，不抛
            errors.append(f"{downloader._url_host(url)}: {exc}")
            continue
        if value:
            return value, ""
        errors.append(f"{downloader._url_host(url)}: 元数据格式无法识别")
    return "", "; ".join(errors) or "no metadata URL"


def release_metadata(*, timeout: float = _METADATA_TIMEOUT) -> dict:
    """拿本次要校验的 SHA-256 与版本号：优先上游 `.sha256` / `.ver`，失败才用基线值。"""
    sha, sha_error = _read_metadata_value(
        FFMPEG_SHA256_SUFFIX, parse_sha256, timeout
    )
    version, version_error = _read_metadata_value(
        FFMPEG_VERSION_SUFFIX, parse_version, timeout
    )
    return {
        "sha256": sha or FFMPEG_RELEASE_SHA256,
        "version": version or FFMPEG_RELEASE_VERSION,
        "sha256_live": bool(sha),
        "version_live": bool(version),
        "sha256_error": sha_error,
        "version_error": version_error,
    }


def sha256_file(path: str) -> str:
    """流式算一个文件的 SHA-256（小写十六进制）。"""
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def probe_exe_version(exe: str, timeout: float = 15.0) -> str:
    """运行 `ffmpeg.exe -version` 取版本 token；失败返回空串（不改任何状态）。"""
    kwargs: dict = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(
            [str(exe), "-version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
            **kwargs,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if proc.returncode != 0:
        return ""
    out = (proc.stdout or b"").decode("utf-8", "replace")
    if not out:
        out = (proc.stderr or b"").decode("utf-8", "replace")
    match = _VERSION_LINE_RE.search(out)
    if match:
        return match.group(1)
    match = _VERSION_RE.search(out)
    return match.group(0) if match else ""


def version_matches(actual: str, expected: str) -> bool:
    """实际版本是否与期望版本一致（允许 `9.1-full_build-www.gyan.dev` 这种后缀）。"""
    want = str(expected or "").strip().lower().lstrip("nv")
    got = str(actual or "").strip().lower()
    if not want:
        return True
    if not got:
        return False
    got = got.lstrip("nv")
    if got == want:
        return True
    return got.startswith(want) and len(got) > len(want) and got[len(want)] in "-_+."


def _verify_exe_version(found: str, expected: str) -> str:
    if not expected:
        return ""
    actual = probe_exe_version(found)
    if version_matches(actual, expected):
        return ""
    return (
        f"FFmpeg 可执行文件版本校验失败：期望 {expected}，"
        f"实际 {actual or '未知'}"
    )


def install_archive(
    archive: str, target: str | None = None, *, expected_version: str = ""
) -> str:
    """从已下载的 zip 里只取 `ffmpeg.exe`，原子替换目标目录；返回错误串。

    `expected_version` 非空时先跑一遍 `ffmpeg.exe -version` 核对，**通过后**才替换
    现有目标；替换用旧目录临时备份 + 失败回滚，校验 / 替换任一步失败旧组件都还在。
    """
    target = target or install_dir()
    parent = os.path.dirname(target) or "."
    tmp = ""
    backup = ""
    try:
        os.makedirs(parent, exist_ok=True)
        tmp = tempfile.mkdtemp(dir=parent, prefix=".ffmpeg-")
        found = ""
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                if os.path.basename(info.filename).lower() != EXE_NAME:
                    continue
                found = os.path.join(tmp, EXE_NAME)
                with zf.open(info) as src, open(found, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                break
        if not found or os.path.getsize(found) <= 1024 * 1024:
            return "下载包里没有可用的 ffmpeg.exe（这个包不是我们要的那个版本）"
        version_error = _verify_exe_version(found, expected_version)
        if version_error:
            return version_error
        if os.path.isdir(target):
            candidate = tempfile.mkdtemp(dir=parent, prefix=".ffmpeg-old-")
            os.rmdir(candidate)
            os.replace(target, candidate)
            backup = candidate
        try:
            os.replace(tmp, target)
            tmp = ""
        except OSError:
            if backup and not os.path.isdir(target):
                try:
                    os.replace(backup, target)
                    backup = ""
                except OSError:
                    pass
            raise
        if backup:
            shutil.rmtree(backup, ignore_errors=True)
            backup = ""
        return ""
    except (OSError, zipfile.BadZipFile) as exc:
        return str(exc) or exc.__class__.__name__
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
        if backup and os.path.isdir(backup):
            if not os.path.isdir(target):
                try:
                    os.replace(backup, target)
                except OSError:
                    shutil.rmtree(backup, ignore_errors=True)
            else:
                shutil.rmtree(backup, ignore_errors=True)


def install(
    *, progress=None, cancel=None, urls=None, metadata=None, force: bool = False
) -> tuple[bool, str]:
    """下载并安装 FFmpeg（只保留 ffmpeg.exe）；返回 `(成功, 错误串)`。

    `progress(已下载字节, 总字节)` 给界面画进度；`cancel()` 返回 True 时立刻停下并
    把半份 `.part` 删掉（`downloader.download_file` 已负责）。已经装好且 `force=False`
    直接返回成功；`force=True` 用于设置里的「重新下载 / 更新」。
    下载完成后先核对 `.sha256`，解压后再核对 `.ver`，任一项不通过都不替换现有组件，
    校验失败的镜像会继续尝试下一个。
    """
    if ready() and not force:
        return True, ""
    tmpdir = tempfile.mkdtemp(prefix="symmix-ffmpeg-")
    try:
        archive = os.path.join(tmpdir, _ARCHIVE_NAME)
        candidates = tuple(urls) if urls else FFMPEG_ZIP_URLS
        errors: list[str] = []
        release = metadata
        for url in candidates:
            if cancel is not None and cancel():
                return False, "cancelled"
            _path, error = downloader.download_file(
                url, archive, progress=progress, cancel=cancel, timeout=60.0
            )
            if error:
                if error == "cancelled":
                    return False, error
                errors.append(f"{downloader._url_host(url)}: {error}")
                continue
            if cancel is not None and cancel():
                return False, "cancelled"
            if release is None:
                release = release_metadata()
            expected_sha = str(release.get("sha256", "") or "").lower()
            expected_version = str(release.get("version", "") or "")
            try:
                actual_sha = sha256_file(archive)
            except OSError as exc:
                errors.append(f"{downloader._url_host(url)}: {exc}")
                continue
            if expected_sha and actual_sha != expected_sha:
                errors.append(
                    f"{downloader._url_host(url)}: SHA-256 校验失败"
                    f"（期望 {expected_sha[:12]}…，实际 {actual_sha[:12]}…）"
                )
                continue
            error = install_archive(archive, expected_version=expected_version)
            if error:
                return False, error
            return True, ""
        return False, "; ".join(errors) or "no download URL"
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def decode(path: str) -> tuple[np.ndarray, int]:
    """用 ffmpeg.exe 把扩展格式解成 int16 立体声 PCM（固定 44.1 kHz）。"""
    exe = exe_path()
    if not ready():
        raise ValueError("FFmpeg 扩展解码组件还没安装")
    cmd = [
        exe, "-nostdin", "-v", "error", "-i", str(path),
        "-f", "s16le", "-acodec", "pcm_s16le", "-ac", "2",
        "-ar", str(OUTPUT_RATE), "-",
    ]
    kwargs: dict = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=600, check=False, **kwargs,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"FFmpeg 解码失败：{exc}") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        message = detail[-1] if detail else f"退出码 {proc.returncode}"
        raise ValueError(f"FFmpeg 解码失败：{message}")
    raw = proc.stdout or b""
    if len(raw) < 4:
        raise ValueError("FFmpeg 解码没有返回音频数据")
    if len(raw) % 4:
        raw = raw[: len(raw) - (len(raw) % 4)]
    pcm = np.frombuffer(raw, dtype=np.int16).reshape(-1, 2)
    return np.ascontiguousarray(pcm), OUTPUT_RATE
