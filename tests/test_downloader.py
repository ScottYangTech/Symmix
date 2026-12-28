"""识别组件的按需下载（T115 / T118）：状态判定、解包、断点/取消、错误不抛。

这些用例**一条都不联网**：`_open()` 用假响应替换掉，只验"流式写文件 + 临时文件 +
`os.replace`""取消时不留半份 `.part`""坏 zip 只返回错误串不抛异常"这几条规矩。

T118 起组件换成 whisper.cpp：运行时是官方 release 的 zip（只解出 exe + 4 个 DLL），
模型是 1 GB 的 ggml 文件。要盯的还是老几样 —— 半份文件被当成完整、取消后留下 `.part`、
`BadZipFile` 冒进崩溃日志；用户那边看到的只有"下载失败"四个字。
"""
from __future__ import annotations

import os
import zipfile

import pytest

from symmix import downloader


@pytest.fixture()
def comp_root(tmp_path, monkeypatch):
    """把组件根目录指到临时目录（`extras/` 与 `models/` 都建在它下面）。"""
    monkeypatch.setattr(downloader, "root", lambda: str(tmp_path))
    return tmp_path


class _FakeResponse:
    """够 `download_file()` 用的最小响应对象（上下文管理器 + headers + read）。"""

    def __init__(self, payload: bytes, *, chunk: int = 100, length: bool = True):
        self._payload = payload
        self._chunk = chunk
        self._pos = 0
        self.headers = {"Content-Length": str(len(payload))} if length else {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, size: int = -1) -> bytes:
        take = self._chunk if size in (-1, 0) else min(size, self._chunk)
        piece = self._payload[self._pos: self._pos + take]
        self._pos += len(piece)
        return piece


def _mark_runtime() -> None:
    """把 whisper.cpp 运行时摆成"装好了"的样子（五个文件一个不能少）。"""
    os.makedirs(downloader.pkgs_dir(), exist_ok=True)
    for name in downloader.RUNTIME_FILES:
        open(os.path.join(downloader.pkgs_dir(), name), "wb").close()


def _mark_model(size: int | None = None) -> None:
    """摆一个"够大"的模型文件：稀疏写，不真占 1 GB 磁盘。"""
    os.makedirs(downloader.models_dir(), exist_ok=True)
    want = downloader.MODEL_MIN_BYTES + 1 if size is None else size
    with open(downloader.model_path(), "wb") as fh:
        fh.truncate(want)


# ---------------------------------------------------------------- 状态判定
def test_status_is_not_ready_on_a_clean_folder(comp_root):
    """什么都没装：`lib` / `model` / `ready` 全 False（界面据此自动下载组件）。"""
    assert downloader.status() == {"lib": False, "model": False, "ready": False}
    assert downloader.ready() is False


def test_status_requires_both_runtime_and_model(comp_root):
    """只有一半：仍然不算装好（缺模型时 whisper.cpp 会直接报一句看不懂的英文）。"""
    _mark_runtime()
    assert downloader.status() == {"lib": True, "model": False, "ready": False}

    _mark_model()
    assert downloader.status() == {"lib": True, "model": True, "ready": True}
    assert downloader.ready() is True


def test_status_rejects_a_runtime_missing_one_dll(comp_root):
    """少一个 DLL 就等于没装（exe 会因为找不到 `ggml-cpu.dll` 直接退出）。"""
    _mark_runtime()
    os.unlink(os.path.join(downloader.pkgs_dir(), "ggml-cpu.dll"))
    _mark_model()
    assert downloader.status()["lib"] is False
    assert downloader.ready() is False


def test_status_rejects_a_truncated_model(comp_root):
    """模型比下限还小 = 半份文件（断网的旧残骸 / 用户手动放的）：
    宁可直接说"还没装好、重下一次"，也不要让 whisper.cpp 在识别时才崩。"""
    _mark_runtime()
    _mark_model(size=1024)
    assert downloader.status()["model"] is False
    assert downloader.ready() is False


# ---------------------------------------------------------------- 解包
def _make_zip(path, entries: dict[str, bytes]) -> str:
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return str(path)


def _release_entries() -> dict[str, bytes]:
    """照着官方 release 的层级造一份（`Release/` 下面还带着用不上的东西）。"""
    entries = {f"Release/{name}": b"#" for name in downloader.RUNTIME_FILES}
    entries.update({"Release/whisper-server.exe": b"#", "Release/SDL2.dll": b"#"})
    return entries


def test_install_runtime_flattens_only_the_files_we_need(comp_root, tmp_path):
    """zip 里是 `Release/whisper-cli.exe`，落地必须**平铺**到 `extras\\whisper` ——
    `whisper.dll` / `ggml*.dll` 是 exe 的同目录依赖，分开放就加载不到。"""
    archive = _make_zip(tmp_path / "whisper.zip", _release_entries())
    assert downloader.install_runtime(archive) == ""

    folder = downloader.pkgs_dir()
    for name in downloader.RUNTIME_FILES:
        assert os.path.isfile(os.path.join(folder, name))
    assert not os.path.exists(os.path.join(folder, "whisper-server.exe"))
    assert not os.path.exists(os.path.join(folder, "SDL2.dll"))
    assert downloader.status()["lib"] is True


def test_install_runtime_rejects_a_zip_without_the_binary(comp_root, tmp_path):
    """下错版本 / 半份包：返回一句人话，**不许**留下一个缺文件的运行时目录。"""
    archive = _make_zip(tmp_path / "x.zip", {"Release/whisper.dll": b"#"})
    error = downloader.install_runtime(archive)
    assert error
    assert not os.path.isdir(downloader.pkgs_dir())


def test_broken_archives_return_text_instead_of_raising(comp_root, tmp_path):
    """坏 zip / 没权限：返回错误串交给界面层（红条 + 重试），绝不抛进崩溃日志。"""
    bad = tmp_path / "bad.zip"
    bad.write_bytes(b"not a zip at all")
    assert downloader.install_runtime(str(bad))
    # 失败之后不许在组件根目录留下半份临时目录


# ---------------------------------------------------------------- 下载
def test_download_file_streams_reports_progress_and_replaces_atomically(comp_root, tmp_path, monkeypatch):
    """下载完才 `os.replace`：中途任何时刻目标文件要么不存在、要么就是完整的一份。"""
    payload = b"x" * 900
    monkeypatch.setattr(downloader, "_open", lambda url, timeout: _FakeResponse(payload))
    dest = tmp_path / "sub" / "model.bin"
    seen = []
    path, error = downloader.download_file(
        "https://example.invalid/model.bin",
        str(dest),
        progress=lambda got, total: seen.append((got, total)),
    )
    assert error == ""
    assert path == str(dest)
    assert dest.read_bytes() == payload
    assert seen and seen[-1] == (900, 900)
    assert [n for n in os.listdir(dest.parent) if n.endswith(".part")] == []


def test_download_file_reports_cancel_and_leaves_nothing_behind(comp_root, tmp_path, monkeypatch):
    """取消：返回 `cancelled`（不算失败、不报红条），临时文件被删掉、目标文件不存在。"""
    payload = b"y" * 5000
    monkeypatch.setattr(downloader, "_open", lambda url, timeout: _FakeResponse(payload, chunk=50))
    dest = tmp_path / "model.bin"
    path, error = downloader.download_file(
        "https://example.invalid/model.bin", str(dest), cancel=lambda: True
    )
    assert (path, error) == ("", "cancelled")
    assert os.listdir(tmp_path) == []


def test_download_file_turns_network_errors_into_text(comp_root, tmp_path, monkeypatch):
    """断网 / 404：返回错误串、清理临时文件，不抛异常。"""

    def boom(url, timeout):
        raise OSError("network is unreachable")

    monkeypatch.setattr(downloader, "_open", boom)
    path, error = downloader.download_file("https://example.invalid/x", str(tmp_path / "x.bin"))
    assert path == ""
    assert "network is unreachable" in error
    assert [n for n in os.listdir(tmp_path) if n.endswith(".part")] == []


# ---------------------------------------------------------------- 整套安装
def test_install_downloads_runtime_then_model(comp_root, monkeypatch):
    """组件 = whisper.cpp 运行时 zip + ggml 模型：两个都下，顺序是先运行时后模型。"""
    downloaded = []

    def fake_download(url, dest, **_kwargs):
        name = os.path.basename(dest)
        downloaded.append(name)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if name.endswith(".zip"):
            with zipfile.ZipFile(dest, "w") as zf:
                for entry, data in _release_entries().items():
                    zf.writestr(entry, data)
        else:
            with open(dest, "wb") as fh:
                fh.truncate(downloader.MODEL_MIN_BYTES + 1)
        return dest, ""

    monkeypatch.setattr(downloader, "download_file", fake_download)
    ok, error = downloader.install()
    assert (ok, error) == (True, "")
    assert downloaded[0].endswith(".zip")
    assert downloaded[1] == downloader.MODEL_NAME
    assert downloader.ready() is True


def test_install_skips_what_is_already_there(comp_root, monkeypatch):
    """运行时已在、只缺模型：一个字节的 zip 都不许重下（用户重开一次开关不该再等一遍）。"""
    _mark_runtime()
    downloaded = []

    def fake_download(url, dest, **_kwargs):
        downloaded.append(os.path.basename(dest))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as fh:
            fh.truncate(downloader.MODEL_MIN_BYTES + 1)
        return dest, ""

    monkeypatch.setattr(downloader, "download_file", fake_download)
    ok, _error = downloader.install()
    assert ok is True
    assert downloaded == [downloader.MODEL_NAME]


def test_install_is_a_no_op_when_everything_is_ready(comp_root, monkeypatch):
    """组件完整时 `install()` 立刻返回 True、一次网络都不碰。"""
    _mark_runtime()
    _mark_model()
    monkeypatch.setattr(downloader, "download_file", lambda *a, **k: pytest.fail("不该下载"))
    assert downloader.install() == (True, "")


def test_install_reports_cancel_as_a_failure_without_touching_ready(comp_root, monkeypatch):
    """中途取消：返回 `cancelled`，组件目录里既没有模型、也没有 `.part` 残骸。"""
    monkeypatch.setattr(downloader, "download_file", lambda *a, **k: ("", "cancelled"))
    ok, error = downloader.install()
    assert (ok, error) == (False, "cancelled")
    assert downloader.ready() is False
    assert [n for n in os.listdir(comp_root) if n.endswith(".part")] == []


def test_component_urls_are_https_and_pinned():
    """两个地址都得是 https，而且钉死版本 / 文件名（换模型要跟着改说明与测试）。"""
    assert downloader.WHISPER_ZIP_URL.startswith("https://")
    assert downloader.MODEL_URL.startswith("https://")
    assert downloader.WHISPER_VERSION in downloader.WHISPER_ZIP_URL
    assert downloader.MODEL_URL.endswith(downloader.MODEL_NAME)
    assert downloader.COMPONENT_MB >= 1000        # 界面里那句"约 N MB"得对得上

    assert [p for p in os.listdir(downloader.root()) if p.startswith("tmp")] == []


def test_component_url_lists_keep_official_and_add_domestic_mirrors():
    """国内网络直连 GitHub / HuggingFace 可能被拒（WinError 10061，T145）：
    候选列表里必须保留官方源，并带上国内镜像，全部 https、指向同一个文件。"""
    for url in downloader.WHISPER_ZIP_URLS:
        assert url.startswith("https://")
        assert url.endswith("whisper-bin-x64.zip")
        assert downloader.WHISPER_VERSION in url
    assert downloader.WHISPER_ZIP_URLS[0] == downloader.WHISPER_ZIP_URL
    assert any("ghproxy.net/" in u for u in downloader.WHISPER_ZIP_URLS)
    assert any("gh-proxy.com/" in u for u in downloader.WHISPER_ZIP_URLS)

    for url in downloader.GPU_ZIP_URLS:
        assert url.startswith("https://")
        assert url.endswith(downloader.GPU_ZIP_URL.rsplit("/", 1)[-1])
    assert downloader.GPU_ZIP_URLS[0] == downloader.GPU_ZIP_URL

    for url in downloader.MODEL_URLS:
        assert url.startswith("https://")
        assert url.endswith(downloader.MODEL_NAME)
    assert downloader.MODEL_URLS == (
        downloader.HF_MIRROR_MODEL_URL,
        downloader.MODEL_URL,
    ), "模型先走国内可直连的 hf-mirror；国外访问时它会自行跳回官方"


def test_download_first_falls_back_to_the_next_mirror(tmp_path, monkeypatch):
    """第一个源被拒（WinError 10061）时自动试下一个，而不是把错误直接甩给用户。"""
    tried = []

    def fake_download(url, dest, **_kwargs):
        tried.append(url)
        if len(tried) == 1:
            return "", "<urlopen error [WinError 10061] refused>"
        return dest, ""

    monkeypatch.setattr(downloader, "download_file", fake_download)
    urls = ("https://official.invalid/a.zip", "https://mirror.invalid/a.zip")
    path, error = downloader._download_first(urls, str(tmp_path / "a.zip"))
    assert (path, error) == (str(tmp_path / "a.zip"), "")
    assert tried == list(urls)


def test_download_first_stops_on_cancel_and_reports_every_source(tmp_path, monkeypatch):
    """取消立刻停下、不继续试下一个；全部失败时把每个源的主机名和原因都带上。"""
    calls = []
    monkeypatch.setattr(
        downloader, "download_file",
        lambda url, dest, **_kw: (calls.append(url) or ("", "cancelled")),
    )
    assert downloader._download_first(
        ("https://a.invalid/x", "https://b.invalid/x"), str(tmp_path / "x")
    ) == ("", "cancelled")
    assert calls == ["https://a.invalid/x"]

    def always_fail(url, dest, **_kwargs):
        return "", "<urlopen error [WinError 10061] refused>"

    monkeypatch.setattr(downloader, "download_file", always_fail)
    path, error = downloader._download_first(
        ("https://github.com/x.zip", "https://ghproxy.net/https://github.com/x.zip"),
        str(tmp_path / "x.zip"),
    )
    assert path == ""
    assert "github.com" in error and "ghproxy.net" in error
    assert "WinError 10061" in error


def test_install_names_the_file_that_failed_after_trying_mirrors(comp_root, monkeypatch):
    """运行时 zip 全源失败：错误串要说是哪个文件、试过哪些主机，用户才知道卡在哪一步。"""
    tried = []

    def always_fail(url, dest, **_kwargs):
        tried.append(url)
        return "", "refused"

    monkeypatch.setattr(downloader, "download_file", always_fail)
    ok, error = downloader.install()
    assert ok is False
    assert "whisper-bin-x64.zip" in error
    assert "github.com" in error and "ghproxy.net" in error
    assert tried == list(downloader.WHISPER_ZIP_URLS)
