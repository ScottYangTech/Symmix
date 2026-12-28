"""单实例互斥（B4）：同一份程序目录不许同时开两个 Symmix。

为什么值得有测试：这条路径全靠一个 Windows 命名互斥体（`CreateMutexW`），
它有两个特别容易写错的地方 ——

1. **句柄必须一直握着**：`CreateMutexW` 返回句柄后如果把 `CloseHandle` 掉了，
   互斥体立刻消失，第二个实例照样能起来（表现是"这功能昨天还好好的"）；
2. **判重靠的是 `GetLastError() == 183`**，不是"返回值为空"。返回空只在真出错时发生，
   而"已经有人开着"是**成功拿到句柄** + 错误码 183 —— 写反了要么永远拦不住、
   要么永远起不来。

所以这里不测"函数返回什么"，而是**真的开一个子进程**去抢同一个名字 ——
这是唯一能证明"跨进程互斥真的生效"的方式（同进程内再调一次永远返回 True，
见 `test_same_process_reacquire_is_harmless`）。

另一半是 `main._single_instance_ok()` 的三条界限：`--selftest` 不许占互斥体
（打包自检经常在用户开着 Symmix 的时候跑）、拿不到时只说"已经在运行"、
退出码是 0（双击第二次不是故障）。
"""
from __future__ import annotations

import os
import subprocess
import sys
import uuid

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest  # noqa: E402

if sys.platform != "win32":                       # 互斥体只在 Windows 上生效
    pytest.skip("单实例互斥只在 Windows 上生效", allow_module_level=True)

import main as main_module  # noqa: E402
from symmix import instance  # noqa: E402


def unique_name() -> str:
    """每个用例一个自己的互斥体名字：别和开发者正开着的 Symmix 撞车。"""
    return "Local\\SymmixTest-" + uuid.uuid4().hex[:12]


def child_tries(name: str, *, allow_multi: bool = False) -> bool:
    """在**另一个进程**里试着拿同一个互斥体，返回它拿到的结果。"""
    code = (
        "import sys; sys.path.insert(0, %r)\n"
        "from symmix import instance\n"
        "print(instance.acquire(%r))\n" % (ROOT, name)
    )
    env = dict(os.environ)
    env.pop(instance.ENV_ALLOW_MULTI, None)
    if allow_multi:
        env[instance.ENV_ALLOW_MULTI] = "1"
    out = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    assert out.returncode == 0, out.stderr
    return out.stdout.strip().endswith("True")


@pytest.fixture()
def held():
    """拿一个临时互斥体，用完一定放开（否则后续用例在同一进程里会被自己挡住）。"""
    name = unique_name()
    assert instance.acquire(name) is True
    try:
        yield name
    finally:
        instance.release()


# ---------------------------------------------------------------- 跨进程互斥
def test_another_process_is_refused_while_we_hold_it(held):
    """攥着互斥体时，另一个进程必须拿不到（这就是"不许开第二个窗口"）。"""
    assert child_tries(held) is False


def test_after_release_a_new_process_can_start():
    """放开之后新进程能起来：退出程序 / 关窗口之后不该还得重启一次系统。"""
    name = unique_name()
    assert instance.acquire(name) is True
    assert child_tries(name) is False
    instance.release()
    assert child_tries(name) is True


def test_same_process_reacquire_is_harmless():
    """同一进程再调一次直接 True：进程内没有"第二份自己"这回事。"""
    name = unique_name()
    try:
        assert instance.acquire(name) is True
        assert instance.acquire(name) is True
    finally:
        instance.release()


def test_env_escape_hatch_lets_both_run(held):
    """`SYMMIX_ALLOW_MULTI=1` 放行：开发时同时开几个版本对比用。"""
    assert child_tries(held, allow_multi=True) is True


def test_release_twice_is_safe():
    """重复 release 不许抛（closeEvent 与进程收尾都可能调一次）。"""
    name = unique_name()
    instance.acquire(name)
    instance.release()
    instance.release()


# ---------------------------------------------------------------- 名字
def test_mutex_name_is_folder_scoped(tmp_path):
    """名字按程序目录区分：便携软件拷到别处就是另一份，两份可以同时开。"""
    a = instance.mutex_name(str(tmp_path / "a"))
    b = instance.mutex_name(str(tmp_path / "b"))
    assert a != b
    assert a == instance.mutex_name(str(tmp_path / "a"))      # 同一个目录永远同一个名字
    assert a.startswith("Local\\"), "必须用 Local\\：Global\\ 需要额外权限、还会跨用户会话"
    assert "\\" not in a[len("Local\\"):], "名字里不许带路径，只要有\\就又是路径拼串了"


def test_mutex_name_is_case_insensitive_like_windows_paths(tmp_path):
    """Windows 路径不区分大小写：`D:\\Music` 与 `d:\\music` 是同一份程序。"""
    upper = str(tmp_path / "Music")
    lower = upper.lower()
    assert instance.mutex_name(upper) == instance.mutex_name(lower)


def test_renaming_the_exe_or_the_script_does_not_escape_the_mutex(monkeypatch, tmp_path):
    """改个文件名还是同一份程序：指纹只取**程序目录**，不取 `argv[0]`。

    用户点名要确认的两件事：① 把 `Symmix.exe` 拷成 `a.exe` 再双击；② 把 `main.py`
    改名成 `test.py` 再 `python test.py` —— 两种都还是"同一个文件夹里的同一个程序"，
    必须被同一把锁拦住。反过来，**拷到另一个文件夹**是另一份便携副本（各有各的
    `config.json`），按 §不变量 31 就该各开各的，这条也顺手钉住。
    """
    from symmix import config

    monkeypatch.setattr(config, "APP_DIR", str(tmp_path))
    base = instance.mutex_name()
    for argv0 in ("Symmix.exe", "a.exe", "main.py", "test.py", "whatever.pyw"):
        monkeypatch.setattr(instance.sys, "argv", [argv0])
        assert instance.mutex_name() == base, f"argv[0]={argv0} 算出了另一个互斥名"
    assert instance.mutex_name(str(tmp_path.parent)) != base, "换一个文件夹该是另一份便携副本"


# ---------------------------------------------------------------- main() 的接线
def test_no_windows_never_blocks_startup(monkeypatch):
    """非 Windows / 系统调用失败一律放行：互斥是便利功能，不能变成"程序打不开"。"""
    monkeypatch.setattr(instance.sys, "platform", "linux")
    name = unique_name()
    assert instance.acquire(name) is True
    instance.release()


def test_selftest_does_not_take_the_mutex(monkeypatch):
    """`--selftest` 不占互斥体：用户开着 Symmix 时跑打包自检不该失败。"""
    calls: list[str] = []
    monkeypatch.setattr(main_module.sys, "argv", ["Symmix.exe", "--selftest"])
    monkeypatch.setattr(instance, "acquire", lambda *a, **k: calls.append("acquire") or False)
    assert main_module._single_instance_ok() is True
    assert calls == [], "自检路径不该去抢互斥体"


def test_second_window_says_it_is_already_running(monkeypatch):
    """抢不到时只说"已经在运行"，而且不是错误图标（这不是故障）。"""
    shown: list[tuple] = []
    monkeypatch.setattr(main_module.sys, "argv", ["Symmix.exe"])
    monkeypatch.setattr(instance, "acquire", lambda *a, **k: False)
    monkeypatch.setattr(
        main_module, "_show_fatal", lambda title, text, **kw: shown.append((title, text, kw))
    )
    assert main_module._single_instance_ok() is False
    assert shown, "必须给用户一句解释，不能静默退出"
    title, text, kw = shown[0]
    assert "已经在运行" in title
    assert "一个窗口" in text
    assert kw.get("icon") == 0x40, "信息图标：别用红叉吓用户"


def test_main_exits_cleanly_when_already_running(monkeypatch):
    """第二个实例的退出码是 0（双击第二次是正常操作，不该像出错）。"""
    monkeypatch.setattr(main_module, "preflight", lambda: True)
    monkeypatch.setattr(main_module, "_single_instance_ok", lambda: False)
    assert main_module.main() == 0

