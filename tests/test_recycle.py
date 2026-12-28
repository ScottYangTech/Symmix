"""删文件走「系统回收站」的回归测试。

为什么值得单独测：删除是不可逆动作，用户点错了只会在回收站里找。
所以默认**必须**把文件挪进回收站（还能还原），只有回收站不可用
（非 Windows / Shell API 失败）时才退回物理删除 —— 两种结局的提示文案
必须分清楚，不能让用户以为删掉的东西还能还原。

测试里一律 `SYMMIX_TRASH=0` 关掉回收站：既不往用户真实回收站里塞临时文件，
也不让断言依赖 Shell 的行为。要验证“进回收站”那条路时，用 monkeypatch 把
`_shell_trash` 换成假实现。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

from symmix import recycle  # noqa: E402


def test_trash_enabled_follows_env(monkeypatch):
    monkeypatch.delenv("SYMMIX_TRASH", raising=False)
    assert recycle.trash_enabled() is True, "默认必须走回收站"
    monkeypatch.setenv("SYMMIX_TRASH", "0")
    assert recycle.trash_enabled() is False
    monkeypatch.setenv("SYMMIX_TRASH", "1")
    assert recycle.trash_enabled() is True


def test_physical_delete_when_trash_disabled(tmp_path, monkeypatch):
    """关掉回收站：文件真的没了，返回值是 DELETE。"""
    monkeypatch.setenv("SYMMIX_TRASH", "0")
    path = tmp_path / "a.mp3"
    path.write_bytes(b"x")
    assert recycle.remove_file(str(path)) == recycle.DELETE
    assert not path.exists()


def test_trash_path_reports_trash(tmp_path, monkeypatch):
    """回收站可用时返回值是 TRASH（调用方据此写“还能还原”的提示）。"""
    monkeypatch.setenv("SYMMIX_TRASH", "1")
    path = tmp_path / "a.mp3"
    path.write_bytes(b"x")
    monkeypatch.setattr(recycle, "_shell_trash", lambda _p: True)
    assert recycle.remove_file(str(path)) == recycle.TRASH


def test_falls_back_to_delete_when_shell_refuses(tmp_path, monkeypatch):
    """回收站调用失败（API 报错 / 平台不支持）不能把删除卡住，要退回物理删除。"""
    monkeypatch.setenv("SYMMIX_TRASH", "1")
    path = tmp_path / "a.mp3"
    path.write_bytes(b"x")
    monkeypatch.setattr(recycle, "_shell_trash", lambda _p: False)
    assert recycle.remove_file(str(path)) == recycle.DELETE
    assert not path.exists()


def test_missing_file_raises_oserror(tmp_path, monkeypatch):
    """文件本来就不在：要抛 OSError 让上层说清“文件还在硬盘上”，不许静默成功。"""
    monkeypatch.setenv("SYMMIX_TRASH", "0")
    with pytest.raises(OSError):
        recycle.remove_file(str(tmp_path / "gone.mp3"))


def test_shell_trash_never_raises_on_bad_input(tmp_path):
    """`_shell_trash` 只回答“成不成”，绝不往上抛异常（上层只管文件还在不在）。"""
    assert recycle._shell_trash(str(tmp_path / "nope.mp3")) in (True, False)
