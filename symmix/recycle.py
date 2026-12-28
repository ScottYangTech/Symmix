"""删文件：优先扔进系统回收站，回收站不可用才物理删除。

为什么要这一步：删歌 / 删图都是**不可逆**动作，手一抖点错了就没了。
资源管理器里按 Delete 是把文件挪进回收站（还能还原），而我们原来直接
`os.remove()` —— 用户点错了只能哭。这里把语义对齐资源管理器。

为什么用 ctypes 而不是第三方库：本项目硬规矩是“不引新依赖”（`send2trash`
虽然好用，但要往用户的 venv 里塞东西）。Windows 的回收站由 Shell 提供，
`SHFileOperationW + FOF_ALLOWUNDO` 就是资源管理器按 Delete 走的那条路，
标准库里用 ctypes 直接调即可。

约定：
* `remove_file()` 返回 `TRASH` / `DELETE`，调用方据此决定提示文案
  （“已移入回收站，可从回收站还原” / “已从硬盘永久删除”）；
* 真的失败时**不吞异常**，抛 `OSError` 给上层 —— 上层必须如实告诉用户
  “文件还在硬盘上”；
* 环境变量 `SYMMIX_TRASH=0` 关掉回收站（自动化测试用：既不想往用户回收站里
  塞测试垃圾，也不想让结果依赖 Shell 的行为），`=1` 强制尝试；
* 非 Windows 平台没有回收站概念，直接退回物理删除。
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys

TRASH = "trash"      # 已移入系统回收站（可以还原）
DELETE = "delete"    # 直接物理删除（回收站不可用）

# FO_DELETE + 允许撤销（= 进回收站）+ 不弹确认/进度/错误框：我们自己给提示
_FOF_ALLOWUNDO = 0x0040
_FOF_NOCONFIRMATION = 0x0010
_FOF_SILENT = 0x0004
_FOF_NOERRORUI = 0x0400
_FOF_NOCONFIRMMKDIR = 0x0200


def trash_enabled() -> bool:
    """当前是否尝试走回收站（默认开；`SYMMIX_TRASH=0` 关掉）。"""
    return os.environ.get("SYMMIX_TRASH", "") != "0"


class _SHFILEOPSTRUCTW(ctypes.Structure):
    """`SHFileOperationW` 的参数结构（ctypes 版定义，字段顺序不能动）。"""

    _fields_ = [
        ("hwnd", ctypes.c_void_p),
        ("wFunc", ctypes.c_uint),
        ("pFrom", ctypes.c_wchar_p),
        ("pTo", ctypes.c_wchar_p),
        ("fFlags", ctypes.c_ushort),
        ("fAnyOperationsAborted", ctypes.c_int),
        ("hNameMappings", ctypes.c_void_p),
        ("lpszProgressTitle", ctypes.c_wchar_p),
    ]


def _shell_trash(path: str) -> bool:
    """调 Shell 把 path 移进回收站；成功返回 True。

    失败（平台不对 / API 报错 / 被撤销）返回 False，让上层退回物理删除。
    注意 pFrom 的**双 NUL 结尾**：SHFileOperationW 用双 NUL 表示列表结束，
    少一个 NUL 它会去读越界内存（历史上踩过，表现为随机的“参数错误”）。
    """
    if sys.platform != "win32":
        return False
    try:
        op = _SHFILEOPSTRUCTW()
        op.hwnd = None
        op.wFunc = 3            # FO_DELETE
        op.pFrom = os.path.normpath(os.path.abspath(path)) + "\0\0"
        op.pTo = None
        op.fFlags = (
            _FOF_ALLOWUNDO
            | _FOF_NOCONFIRMATION
            | _FOF_SILENT
            | _FOF_NOERRORUI
            | _FOF_NOCONFIRMMKDIR
        )
        result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        if result != 0 or op.fAnyOperationsAborted:
            return False
        # Shell 可能“报告成功但没真删”（比如文件被占用后弹过框）：用存在性兜底判断
        return not os.path.exists(path)
    except Exception:
        return False


def remove_file(path: str) -> str:
    """删除一个文件，返回 `TRASH`（进了回收站）或 `DELETE`（物理删除）。

    失败时抛 `OSError`：调用方必须保证原文件还在、并如实告诉用户。
    """
    path = os.path.abspath(path)
    if trash_enabled() and _shell_trash(path):
        return TRASH
    os.remove(path)
    return DELETE


# 系统回收站在 Shell 命名空间里的地址（资源管理器地址栏里粘这个就能进去）
RECYCLE_BIN_TARGET = "shell:RecycleBinFolder"


def bin_command() -> str:
    """打开回收站的完整命令行（抽出来是为了能单测，别在测试里真开窗子）。"""
    return f"explorer.exe {RECYCLE_BIN_TARGET}"


def open_bin() -> bool:
    """弹出 Windows 自己的回收站，让用户自己在里面挑要还原的文件。

    为什么**不自己做一个回收站**：那意味着我们要额外记一份账（谁、什么时候、
    从哪个目录删的、备份到哪），还得自己实现\"还原 / 彻底清空\"——
    而用户想要的只是\"我删错了，帮我找回来\"。系统回收站本来就在那儿，
    而且**它认得所有程序删掉的文件**（包括用户在资源管理器里删的），
    只做一件事：把那个窗口打开。

    无头环境（自动化测试）直接返回 False：绝不能给开发者弹一堆资源管理器。
    `SYMMIX_TRASH=0`（测试 / 关掉回收站模式）时也照样能打开 ——
    它看的是系统回收站，和我们这边的删除策略无关。
    """
    from .util import headless

    if headless() or sys.platform != "win32":
        return False
    try:
        # 传字符串而不是 list：和 util.reveal_in_explorer 一个道理，
        # `shell:` 这种带冒号的参数被逐 token 加引号后 explorer 会认不出来（T33）
        subprocess.Popen(bin_command())
        return True
    except OSError:
        return False

