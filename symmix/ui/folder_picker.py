"""全程序唯一的「选择目录」入口（T102）：一律用 **Windows 自己那个** 文件夹选择框。

为什么要有这个模块：原来同一个程序里有**两种长相**的选目录框（用户当场提的）——

* 「收藏目录」/「移动文件」走 `QFileDialog.getExistingDirectory()`，弹的是系统框
  （左边一棵"此电脑 / 各盘符"树、上边一条面包屑、下边「选择文件夹」），和资源管理器
  一个样；
* 「音乐目录 / 图片目录 → 添加目录…」走的是 Qt **自己画**的那一套（`Look in:`、
  `Directory:`、`Choose`），暗色主题下还得自己补 QSS 才看得见选中项 ——
  用户的原话是"目录结构怪怪的，好像是自己编写的，而不是调用 Windows 自身的那种"。

两条路都留着才是真问题：同一个动作在不同页面上长相不同，用户会怀疑自己点错了地方。
所以现在统一：**单选**直接 `QFileDialog.getExistingDirectory()`（本来就是原生）；
**多选**走原生 `IFileOpenDialog`（`FOS_PICKFOLDERS | FOS_ALLOWMULTISELECT`）——
Windows 的文件夹框从 Vista 起就支持 Ctrl / Shift 多选，只是 Qt 的 `getExistingDirectory`
把它包装成了"只能选一个"，`QFileDialog` 的非原生模式又没有系统树 / 面包屑。

三条纪律：

* COM 这条路走不通（非 Windows、CoCreateInstance 失败、任何异常）才退回 `_qt_multi()`
  那套 Qt 自绘框，**绝不因为拿不到原生框就让用户选不了目录**；
* 「用户点了取消」和"这条路不可用"必须分清：前者返回 `[]`（别再弹第二个框），
  后者返回 `None`（交给调用方退回自绘框）；
* 无头环境一律返回空、绝不开任何框（不变量 8）。
"""
from __future__ import annotations

import ctypes
import os
import sys
import uuid

from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QListView,
    QTreeView,
    QToolButton,
)

from .. import theme
from ..util import headless

# ---- IFileOpenDialog 的开关常量（`shobjidl_core.h`）
FOS_NOCHANGEDIR = 0x00000008
FOS_PICKFOLDERS = 0x00000020
FOS_FORCEFILESYSTEM = 0x00000040
FOS_ALLOWMULTISELECT = 0x00000200
FOS_PATHMUSTEXIST = 0x00000800
# SIGDN_FILESYSPATH：把 IShellItem 转成"能直接给 Python 用"的磁盘路径
SIGDN_FILESYSPATH = 0x80058000
CLSCTX_INPROC_SERVER = 1
COINIT_APARTMENTTHREADED = 2
ERROR_CANCELLED = 0x800704C7          # HRESULT_FROM_WIN32(ERROR_CANCELLED)

CLSID_FILE_OPEN_DIALOG = "DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7"
IID_IFILE_OPEN_DIALOG = "d57c7288-d4ad-4768-be02-9d969532d960"
IID_ISHELL_ITEM = "43826d1e-e718-42ee-bc55-a1e261c37bfe"


# ---------------------------------------------------------------- 对外入口
def pick_dir(parent, title: str, start: str = "") -> str:
    """挑**一个**目录，返回路径；取消 / 无头环境返回空串。

    单选没有必要自己写 COM：`getExistingDirectory()` 弹的就是系统框（用户截图里
    那种左边一棵盘符树的），和「收藏目录」两个框现在的长相完全一致。
    """
    if headless():
        return ""
    return QFileDialog.getExistingDirectory(parent, title, start or "")


def pick_dirs(parent, title: str, start: str = "", *, multiple: bool = True) -> list[str]:
    """挑目录，`multiple=True` 时支持 Ctrl / Shift 多选，返回**只含目录**的路径表。

    先试原生多选（`_native_multi`）；返回 `None` 说明这条路不可用，退回 Qt 自绘框。
    两条路都只在"用户真的确认了"时返回路径，取消一律返回 `[]`。
    """
    if headless():
        return []
    if not multiple:
        one = pick_dir(parent, title, start)
        return [one] if one else []
    picked = _native_multi(parent, title, start)
    if picked is None:
        picked = _qt_multi(parent, title, start)
    return [p for p in picked if os.path.isdir(p)]


# ---------------------------------------------------------------- 原生多选（COM）
class _GUID(ctypes.Structure):
    """和 `GUID` 一模一样的内存布局（16 字节，小端）。"""

    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def of(cls, text: str) -> "_GUID":
        return cls.from_buffer_copy(uuid.UUID(text).bytes_le)


def _method(ptr, index: int, restype, *argtypes):
    """取 COM 对象虚表里的第 `index` 个函数，包成可调用的原型。"""
    table = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(table[index])


def _release(ptr) -> None:
    try:
        _method(ptr, 2, ctypes.c_ulong)(ptr)
    except Exception:        # noqa: BLE001 - 释放失败不该影响"用户选了什么"
        pass


def _native_multi(parent, title: str, start: str):
    """原生多选文件夹。返回 `list[str]`；`None` = 这条路不可用（调用方退回自绘框）。"""
    if sys.platform != "win32":
        return None
    try:
        return _com_pick_many(parent, title, start)
    except Exception:        # noqa: BLE001 - 任何一步不通都退回自绘框，绝不让用户选不了目录
        return None


def _com_pick_many(parent, title: str, start: str):
    ole32 = ctypes.WinDLL("ole32")
    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    ole32.CoInitializeEx.restype = ctypes.c_long
    # 主线程多半已经被 Qt 初始化成 STA（此时返回 S_FALSE 或 RPC_E_CHANGED_MODE），
    # 两种都不影响后面用 COM —— 这个返回值故意不判。
    ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED)

    ole32.CoCreateInstance.argtypes = [
        ctypes.POINTER(_GUID),
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.POINTER(_GUID),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    ole32.CoCreateInstance.restype = ctypes.c_long

    dialog = ctypes.c_void_p()
    clsid = _GUID.of(CLSID_FILE_OPEN_DIALOG)
    iid = _GUID.of(IID_IFILE_OPEN_DIALOG)
    hr = ole32.CoCreateInstance(
        ctypes.byref(clsid), None, CLSCTX_INPROC_SERVER, ctypes.byref(iid), ctypes.byref(dialog)
    )
    if hr != 0 or not dialog.value:
        return None          # 系统里没有 IFileOpenDialog：交给自绘框
    try:
        # SetOptions(9) —— 把"挑文件夹 + 允许多选 + 必须存在"一次设好
        _method(dialog, 9, ctypes.c_long, ctypes.c_uint32)(
            dialog,
            FOS_PICKFOLDERS | FOS_ALLOWMULTISELECT | FOS_FORCEFILESYSTEM
            | FOS_PATHMUSTEXIST | FOS_NOCHANGEDIR,
        )
        if title:
            _method(dialog, 17, ctypes.c_long, ctypes.c_wchar_p)(dialog, title)   # SetTitle
        _set_start_folder(dialog, start)
        hwnd = ctypes.c_void_p(int(parent.winId())) if parent is not None else None
        hr = _method(dialog, 3, ctypes.c_long, ctypes.c_void_p)(dialog, hwnd)     # Show
        if hr & 0xFFFFFFFF == ERROR_CANCELLED:
            return []                                                           # 用户点了取消
        if hr != 0:
            return None
        return _collect_results(dialog)
    finally:
        _release(dialog)


def _set_start_folder(dialog, start: str) -> None:
    """让框打开时停在用户上次用的那个目录（失败就算了，从"此电脑"开始选也一样能用）。"""
    if not start or not os.path.isdir(start):
        return
    try:
        shell32 = ctypes.WinDLL("shell32")
        shell32.SHCreateItemFromParsingName.argtypes = [
            ctypes.c_wchar_p,
            ctypes.c_void_p,
            ctypes.POINTER(_GUID),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        shell32.SHCreateItemFromParsingName.restype = ctypes.c_long
        item = ctypes.c_void_p()
        iid = _GUID.of(IID_ISHELL_ITEM)
        hr = shell32.SHCreateItemFromParsingName(
            start, None, ctypes.byref(iid), ctypes.byref(item)
        )
        if hr != 0 or not item.value:
            return
        try:
            _method(dialog, 12, ctypes.c_long, ctypes.c_void_p)(dialog, item)    # SetFolder
        finally:
            _release(item)
    except Exception:        # noqa: BLE001
        return


def _collect_results(dialog) -> list[str]:
    """`GetResults()` → 每个 `IShellItem` 的磁盘路径。"""
    results = ctypes.c_void_p()
    hr = _method(dialog, 27, ctypes.c_long, ctypes.POINTER(ctypes.c_void_p))(
        dialog, ctypes.byref(results)
    )
    if hr != 0 or not results.value:
        return []
    out: list[str] = []
    try:
        count = ctypes.c_uint32()
        hr = _method(results, 7, ctypes.c_long, ctypes.POINTER(ctypes.c_uint32))(
            results, ctypes.byref(count)
        )
        if hr != 0:
            return []
        for index in range(count.value):
            item = ctypes.c_void_p()
            hr = _method(
                results, 8, ctypes.c_long, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)
            )(results, index, ctypes.byref(item))
            if hr != 0 or not item.value:
                continue
            try:
                path = _display_name(item)
            finally:
                _release(item)
            if path:
                out.append(path)
    finally:
        _release(results)
    return out


def _display_name(item) -> str:
    """`IShellItem::GetDisplayName(SIGDN_FILESYSPATH)` → `D:\\Music\\…`。"""
    name = ctypes.c_wchar_p()
    hr = _method(item, 5, ctypes.c_long, ctypes.c_int, ctypes.POINTER(ctypes.c_wchar_p))(
        item, SIGDN_FILESYSPATH, ctypes.byref(name)
    )
    if hr != 0 or not name.value:
        return ""
    try:
        return name.value
    finally:
        try:
            ole32 = ctypes.WinDLL("ole32")
            ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
            ole32.CoTaskMemFree(ctypes.cast(name, ctypes.c_void_p))
        except Exception:        # noqa: BLE001
            pass


# ---------------------------------------------------------------- 兜底：Qt 自绘框
def _picker_qss() -> str:
    """自绘「选择目录」框里**被选中的文件夹**必须一眼看出来（T67）。

    只有兜底路径会用到：原生框由系统画，选中的一行永远是系统高亮。
    自绘框里的文件夹列表 / 树不在主界面 QSS 的覆盖范围里 —— 暗色主题下选中项还是
    系统默认那点灰底，用户的原话是"能选中，但没有标亮的感觉"。这里给选中项加一圈
    **主题前景色的描边**（暗色 = 白框、亮色 = 近黑框），再叠一层浅底纹。
    颜色一律从 `theme` 取（换主题自动跟随，不写死白 / 黑）。
    """
    return (
        "QTreeView, QListView {"
        f" background: {theme.PANEL_HI}; color: {theme.TEXT};"
        f" border: 1px solid {theme.BORDER}; }}"
        "QTreeView::item, QListView::item { padding: 3px 4px; }"
        "QTreeView::item:hover, QListView::item:hover {"
        f" background: {theme.rgba(theme.TEXT, 0.10)}; }}"
        "QTreeView::item:selected, QListView::item:selected {"
        f" background: {theme.rgba(theme.TEXT, 0.18)};"
        f" border: 1px solid {theme.TEXT}; color: {theme.TEXT}; }}"
    )


def _lock_picker_views(dialog) -> None:
    """兜底的自绘框只用来**挑目录**：多选，但不许拖放搬运、不许新建空目录（T75）。

    原生框没有这两个问题（系统框本来就不接受拖放搬家），这条防护是给 `_qt_multi()`
    留的 —— 万一原生路径在这台机器上走不通，也不能让用户把磁盘上的文件夹拖没了。
    """
    views = [
        v for v in dialog.findChildren(QAbstractItemView)
        if isinstance(v, (QListView, QTreeView))
    ]
    if isinstance(dialog, (QListView, QTreeView)):
        # 测试里的替身同时充当"对话框"和它内部那张列表
        views.insert(0, dialog)
    for view in views:
        view.setSelectionMode(QAbstractItemView.ExtendedSelection)   # 一次多选几个目录
        view.setDragEnabled(False)
        view.setAcceptDrops(False)
        view.setDropIndicatorShown(False)
        view.setDragDropMode(QAbstractItemView.NoDragDrop)
    for btn in dialog.findChildren(QToolButton):
        if not isinstance(btn, QToolButton):
            continue
        hint = f"{btn.objectName()} {btn.text()} {btn.toolTip()}".lower()
        if "newfolder" in hint or "新建文件夹" in hint or "new folder" in hint:
            btn.setEnabled(False)
            btn.hide()


def _qt_multi(parent, title: str, start: str) -> list[str]:
    """原生多选走不通时的兜底：Qt 自绘框 + 把里面的列表 / 树改成多选（T66 / T75）。"""
    dialog = QFileDialog(parent, title)
    dialog.setFileMode(QFileDialog.Directory)
    dialog.setOption(QFileDialog.DontUseNativeDialog, True)   # 原生模式拿不到内部视图
    dialog.setOption(QFileDialog.ShowDirsOnly, True)
    # 只读：这个框是"挑业务目录"，不是文件管理器 —— 模型层面也不许改名 / 移动 / 新建
    dialog.setOption(QFileDialog.ReadOnly, True)
    dialog.setStyleSheet(_picker_qss())
    if start:
        dialog.setDirectory(start)
    _lock_picker_views(dialog)
    if dialog.exec() != QDialog.Accepted:
        return []
    return dialog.selectedFiles()
