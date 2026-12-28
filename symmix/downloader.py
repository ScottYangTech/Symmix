"""识别组件的按需下载（T115 / T118）：whisper.cpp 运行时解到 `extras\\whisper`，模型放进 `models\\`。

为什么要自己下载、而不是把识别引擎写进 `requirements.txt`：

* 它只在用户**主动**打开「开启歌词功能」后才有用，平时一行都不跑 —— 为了一个
  可选功能让所有人多背 1 GB，和"整个程序就是一个文件夹，拷走就能用"相冲突；
* whisper.cpp 的 ggml 模型根本不走 pip，得单独下一个 1 GB 的文件；
* 打包成 exe 之后也没有 pip 可用 —— 但**解压一个 zip**、**流式下一个文件**这两件事，
  标准库就能做。

T118 起这里换成 whisper.cpp（原来的 Vosk 走 PyPI wheel，实测在唱段上不可用）：

* **运行时**：官方 release 的 `whisper-bin-x64.zip`（约 3.5 MB，只解出
  `whisper-cli.exe` + `whisper.dll` + `ggml*.dll` 五个文件，其余用不上、不落地）；
* **模型**：`ggml-large-v3-q5_0.bin`（约 1.03 GB）——实测 5 分钟的歌 CPU 约 0.3 倍
  时长，文字与时间轴都能用（对照见 `.shots/asr-spike/REPORT.md`）。

三条纪律（和 T115 时一样）：

* **不联网就不许失败得莫名其妙**：`install()` 把错误原样返回给界面层（红条 + 重试），
  不抛异常进崩溃日志 —— 用户那边只是"网断了"，不是程序坏了；
* **`cancel` 回调每读一块就问一次**：1 GB 在慢网上要几分钟，用户点了关闭 / 取消
  必须能立刻停下（不变量 26 的同一套规矩）；
* **下载目录放在程序目录旁边**（`config.app_dir()`）：便携语义 —— 拷走整个文件夹，
  运行时和模型一起走，换台没装 Python 的电脑也不用重下（不变量 24）。
"""
from __future__ import annotations

import os
import shutil
import tempfile
import urllib.parse
import urllib.request
import zipfile

from .config import APP_DIR

# whisper.cpp v1.7.6 的官方 Windows x64 构建：里面带 whisper-cli.exe / whisper.dll /
# ggml*.dll。**只认这一个版本**：参数名与 `.lrc` 的写法都是按它验过的，换版本要重测。
WHISPER_VERSION = "v1.7.6"
WHISPER_ZIP_URL = (
    "https://github.com/ggml-org/whisper.cpp/releases/download/"
    f"{WHISPER_VERSION}/whisper-bin-x64.zip"
)
# GPU（CUDA 12.4）运行时：同一个 release 的官方包，自带 cublas / cudart，不要求
# 用户另外装 CUDA Toolkit。约 443 MB，只解下面 9 个文件。
GPU_ZIP_URL = (
    "https://github.com/ggml-org/whisper.cpp/releases/download/"
    f"{WHISPER_VERSION}/whisper-cublas-12.4.0-bin-x64.zip"
)
# 国内网络直连 GitHub Release / HuggingFace 不一定通：VMware 里实测 urlopen 直接
# WinError 10061（目标计算机积极拒绝），而 LRCLIB 的公开 API 却正常。
# 官方源仍然保留，失败后按顺序尝试国内镜像（T145）：都是 https、同一个版本 / 文件名，
# 下载完照旧校验 zip 内文件列表与模型大小，镜像只是传输通道、不改包内容。
GITHUB_MIRRORS = (
    "https://ghproxy.net/",
    "https://gh-proxy.com/",
)
WHISPER_ZIP_URLS = (WHISPER_ZIP_URL,) + tuple(
    prefix + WHISPER_ZIP_URL for prefix in GITHUB_MIRRORS
)
GPU_ZIP_URLS = (GPU_ZIP_URL,) + tuple(
    prefix + GPU_ZIP_URL for prefix in GITHUB_MIRRORS
)
# 这几个文件是跑一次识别真正要用的；zip 里还有 server / bench / SDL2 之类，一个都不解。
RUNTIME_FILES = (
    "whisper-cli.exe",
    "whisper.dll",
    "ggml.dll",
    "ggml-base.dll",
    "ggml-cpu.dll",
)
# GPU 运行时 = CPU 版那五个 + CUDA 后端和 cuBLAS / cudart（ggml-cuda 会去加载它们）。
GPU_RUNTIME_FILES = (
    "whisper-cli.exe",
    "whisper.dll",
    "ggml.dll",
    "ggml-base.dll",
    "ggml-cpu.dll",
    "ggml-cuda.dll",
    "cublas64_12.dll",
    "cublasLt64_12.dll",
    "cudart64_12.dll",
)
# large-v3 的 q5_0 量化版：1.03 GB，实测内存峰值 2.25 GB、CPU 0.3 倍时长。
MODEL_NAME = "ggml-large-v3-q5_0.bin"
MODEL_URL = f"https://huggingface.co/ggerganov/whisper.cpp/resolve/main/{MODEL_NAME}"
# 模型优先走 hf-mirror（国内可直连；国外访问时它会 308 回官方地址，不会多走一条慢路），
# 镜像不可用再回官方 HuggingFace（T145）。
HF_MIRROR_MODEL_URL = (
    f"https://hf-mirror.com/ggerganov/whisper.cpp/resolve/main/{MODEL_NAME}"
)
MODEL_URLS = (HF_MIRROR_MODEL_URL, MODEL_URL)
MODEL_BYTES = 1_081_140_203          # 服务器的 Content-Length（大小文案 + 完整性下限）
# 小于这个数说明文件是残的（`os.replace` 保证不会，但用户手放的 / 老版本留下的会）。
MODEL_MIN_BYTES = 900_000_000
# 组件总大小（运行时 + 模型）：第一次下载前要跟用户说清"多大、下到哪、传不传音频"。
COMPONENT_MB = 1040
GPU_RUNTIME_MB = 423                 # GPU 运行时 zip 约 423 MiB（+ 同一个模型）
GPU_COMPONENT_MB = COMPONENT_MB + GPU_RUNTIME_MB
_USER_AGENT = "Symmix/1.x (local lyrics recognition; one-time component download)"


def root() -> str:
    """组件根目录（`extras/` 与 `models/` 都在它下面）。测试 monkeypatch 这一个。"""
    return APP_DIR


def _device_key(device) -> str:
    return "gpu" if str(device or "").strip().lower() == "gpu" else "cpu"


def runtime_dir(device: str = "cpu") -> str:
    """某个设备的运行时目录：CPU 是 `extras/whisper`，GPU 是 `extras/whisper-cuda`。"""
    name = "whisper-cuda" if _device_key(device) == "gpu" else "whisper"
    return os.path.join(root(), "extras", name)


def pkgs_dir() -> str:
    """CPU 识别运行时的目录（`whisper-cli.exe` 与它的 DLL 都在这儿）。"""
    return runtime_dir("cpu")


def gpu_pkgs_dir() -> str:
    """GPU（CUDA）识别运行时的目录。"""
    return runtime_dir("gpu")


def runtime_files(device: str = "cpu") -> tuple[str, ...]:
    return GPU_RUNTIME_FILES if _device_key(device) == "gpu" else RUNTIME_FILES


def component_mb(device: str = "cpu") -> int:
    return GPU_COMPONENT_MB if _device_key(device) == "gpu" else COMPONENT_MB


def models_dir() -> str:
    return os.path.join(root(), "models")


def model_path() -> str:
    """ggml 模型文件（不是目录：whisper.cpp 一个模型就是一个 `.bin`）。"""
    return os.path.join(models_dir(), MODEL_NAME)


def exe_path(device: str = "cpu") -> str:
    return os.path.join(runtime_dir(device), "whisper-cli.exe")


def gpu_exe_path() -> str:
    return exe_path("gpu")


def _runtime_present(device: str = "cpu") -> bool:
    """该设备的运行时文件全在才算装好（缺一个 DLL 时 exe 会直接退出，报错很难懂）。"""
    folder = runtime_dir(device)
    for name in runtime_files(device):
        if not os.path.isfile(os.path.join(folder, name)):
            return False
    return True


def _model_present() -> bool:
    """模型在不在硬盘上，以及**够不够大**（半份文件会让 whisper.cpp 抛一句英文）。"""
    try:
        return os.path.getsize(model_path()) >= MODEL_MIN_BYTES
    except OSError:
        return False


def status(device: str = "cpu") -> dict:
    """装好没有：`{"lib": bool, "model": bool, "ready": bool}`（只查磁盘，不加载）。"""
    lib = _runtime_present(device)
    model = _model_present()
    return {"lib": lib, "model": model, "ready": bool(lib and model)}


def ready(device: str = "cpu") -> bool:
    return bool(status(device)["ready"])



class _Cancelled(Exception):
    """内部哨兵：`cancel()` 说停就停，和网络错误分开处理（取消不该报红条）。"""


def _open(url: str, timeout: float):
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    return urllib.request.urlopen(request, timeout=timeout)      # noqa: S310 - 固定 https


def download_file(url: str, dest: str, *, progress=None, cancel=None, timeout: float = 30.0):
    """流式下载到 `dest`；返回 `(路径, 错误)` —— 成功时错误是空串。

    写临时文件再 `os.replace`：断网 / 取消都只会留下一个被删掉的 `.part`，
    不会出现"下次启动时把一个半份 zip / 半个模型当完整文件用"这种事。
    """
    folder = os.path.dirname(dest) or "."
    fd, tmp = -1, ""
    try:
        os.makedirs(folder, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=".dl-", suffix=".part")
        with os.fdopen(fd, "wb") as fh:
            fd = -1
            with _open(url, timeout) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                got = 0
                while True:
                    if cancel is not None and cancel():
                        raise _Cancelled()
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    fh.write(chunk)
                    got += len(chunk)
                    if progress is not None:
                        progress(got, total)
        os.replace(tmp, dest)
        return dest, ""
    except Exception as exc:                      # noqa: BLE001 - 网络错误 / 取消
        # 取消也要删掉半份 `.part`：留着它既占几百 MB，也容易让下一次"看见 .part
        # 以为下载过"（T115 —— 用户点取消之后组件目录里多出一个残骸）。
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp and os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass
        if isinstance(exc, _Cancelled):
            return "", "cancelled"
        return "", str(exc) or exc.__class__.__name__


def _url_host(url: str) -> str:
    """错误串里只写主机名，方便用户一眼看出是哪个源没连上（不暴露长路径）。"""
    try:
        return urllib.parse.urlparse(url).hostname or url
    except ValueError:
        return url


def _download_first(urls, dest: str, *, progress=None, cancel=None, timeout: float = 30.0):
    """按顺序试候选地址，返回第一个成功的 `(路径, "")`（T145）。

    单次取消立刻向上返回 `"cancelled"`（不再试下一个镜像）；全部失败时把每个源的
    主机名和错误拼起来交给界面层，用户一眼能看出是官方源还是镜像不通。
    """
    errors: list[str] = []
    for url in urls:
        if cancel is not None and cancel():
            return "", "cancelled"
        path, error = download_file(
            url, dest, progress=progress, cancel=cancel, timeout=timeout
        )
        if not error:
            return path, ""
        if error == "cancelled":
            return "", error
        errors.append(f"{_url_host(url)}: {error}")
    return "", "; ".join(errors) or "no download URL"



def install_runtime(archive: str, target: str | None = None, *,
                    files: tuple[str, ...] | None = None) -> str:
    """把 whisper.cpp 的 release zip **只解开要用的那几个文件**；返回错误串。

    zip 里的层级是 `Release/whisper-cli.exe` / `Release/whisper.dll`……，解开之后
    必须**平铺到同一层**：`whisper.dll` 与 `ggml*.dll` 是 exe 的同目录依赖，
    分开放就加载不到（Windows 只认 exe 所在目录与 PATH）。
    """
    target = target or pkgs_dir()
    wanted_files = tuple(files or RUNTIME_FILES)
    folder = os.path.dirname(target)
    tmp = ""
    try:
        os.makedirs(folder, exist_ok=True)
        tmp = tempfile.mkdtemp(dir=folder)
        with zipfile.ZipFile(archive) as zf:
            wanted = {name.lower(): name for name in wanted_files}
            found = set()
            for info in zf.infolist():
                base = os.path.basename(info.filename).lower()
                if info.is_dir() or base not in wanted:
                    continue
                with zf.open(info) as src, open(os.path.join(tmp, wanted[base]), "wb") as dst:
                    shutil.copyfileobj(src, dst)
                found.add(base)
        if len(found) < len(wanted_files):
            return "下载包里缺少 whisper.cpp 的运行时文件（这个包不是我们要的那个版本）"
        if os.path.isdir(target):
            shutil.rmtree(target, ignore_errors=True)
        shutil.move(tmp, target)
        tmp = ""
        return ""
    except (OSError, zipfile.BadZipFile) as exc:
        return str(exc) or exc.__class__.__name__
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def install(*, progress=None, cancel=None, device: str = "cpu") -> tuple[bool, str]:
    """完整装一遍（所选设备的运行时 zip + ggml 模型）；返回 `(是否成功, 错误串)`。

    `progress(阶段, 已下载字节, 总字节)` 交给界面层画进度：粗粒度就够（两个文件），
    别为零点几个百分点的抖动开定时器。阶段只有三个值：`"lib"`（CPU 运行时，3.5 MB）
    / `"gpu"`（CUDA 运行时，约 423 MB）与 `"model"`（ggml 模型，约 1 GB）。

    已经装好的那一步**直接跳过**：组件已完整时 `install()` 立刻返回，
    重开一次歌词开关不会又下一遍 1 GB。
    """
    device = _device_key(device)
    if ready(device):
        return True, ""
    tmpdir = tempfile.mkdtemp(prefix="symmix-dl-")
    try:
        if not _runtime_present(device):
            if device == "gpu":
                urls = GPU_ZIP_URLS
                archive_name = "whisper-cublas-12.4.0-bin-x64.zip"
                stage = "gpu"
                target = gpu_pkgs_dir()
                files = GPU_RUNTIME_FILES
            else:
                urls = WHISPER_ZIP_URLS
                archive_name = "whisper-bin-x64.zip"
                stage = "lib"
                target = pkgs_dir()
                files = RUNTIME_FILES
            archive = os.path.join(tmpdir, archive_name)
            _path, error = _download_first(
                urls,
                archive,
                progress=(lambda got, total: progress(stage, got, total)) if progress else None,
                cancel=cancel,
                timeout=60.0 if device == "gpu" else 30.0,
            )
            if error:
                if error == "cancelled":
                    return False, error
                return False, f"{archive_name}: {error}"
            error = install_runtime(archive, target=target, files=files)
            if error:
                return False, error
            try:
                os.unlink(archive)                 # 解开就删，别让临时目录攒大文件
            except OSError:
                pass
        if device == "gpu" and not _runtime_present("cpu"):
            # 顺手补一份 3.5 MB 的 CPU 运行时：GPU 被驱动 / 系统策略拦住时还要靠它退回 CPU。
            archive = os.path.join(tmpdir, "whisper-bin-x64.zip")
            _path, error = _download_first(
                WHISPER_ZIP_URLS,
                archive,
                progress=(lambda got, total: progress("lib", got, total)) if progress else None,
                cancel=cancel,
            )
            if error:
                if error == "cancelled":
                    return False, error
                return False, f"whisper-bin-x64.zip: {error}"
            error = install_runtime(archive, target=pkgs_dir(), files=RUNTIME_FILES)
            if error:
                return False, error
            try:
                os.unlink(archive)
            except OSError:
                pass
        if not _model_present():
            _path, error = _download_first(
                MODEL_URLS,
                model_path(),
                progress=(lambda got, total: progress("model", got, total)) if progress else None,
                cancel=cancel,
                timeout=60.0,                      # 1 GB：单次读超时给宽一点
            )
            if error:
                if error == "cancelled":
                    return False, error
                return False, f"{MODEL_NAME}: {error}"
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    ok = ready(device)
    return (True, "") if ok else (
        False,
        "组件下载完成，但校验没通过（运行时缺文件或模型不完整；"
        "关掉再打开一次「开启歌词功能」会补齐）",
    )
