"""目录集合的规范化、去重与嵌套（父子）关系判定。

设计原则：这里全部是纯函数，不读写磁盘、不弹窗，方便单元测试。
上层（设置对话框）负责把结果翻译成用户提示。
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

# 处理结果
ACTION_ADDED = "added"        # 正常加入
ACTION_DUPLICATE = "duplicate"  # 已存在
ACTION_CHILD = "nested_child"   # 新目录位于已有目录内部 -> 拒绝
ACTION_PARENT = "nested_parent"  # 新目录包含已有目录 -> 需要确认合并
ACTION_DRIVE_ROOT = "drive_root"  # 整个磁盘（C:\ / E:\）-> 拒绝（T67）


def clean(path: str) -> str:
    """返回用于存储/展示的规范路径（保留原始大小写）。"""
    p = str(path).strip()
    if len(p) >= 2 and p[0] == p[-1] and p[0] in "\"'":
        p = p[1:-1].strip()
    p = os.path.expanduser(os.path.expandvars(p))
    try:
        p = os.path.realpath(p)   # 解析符号链接 / junction
    except OSError:
        pass
    return os.path.normpath(os.path.abspath(p))


def key(path: str) -> str:
    """返回用于比较的键（Windows 下大小写不敏感）。"""
    return os.path.normcase(clean(path))


def _with_sep(p: str) -> str:
    return p if p.endswith(os.sep) else p + os.sep


def is_same(a: str, b: str) -> bool:
    return key(a) == key(b)


def is_inside(child: str, parent: str) -> bool:
    """child 是否严格位于 parent 之下（不含二者相同的情况）。"""
    c, p = key(child), key(parent)
    if c == p:
        return False
    return c.startswith(_with_sep(p))


def is_drive_root(path: str) -> bool:
    """是不是"整个磁盘"（`E:/` 这种盘符根）—— 这种路径不许当音乐 / 图片目录（T67）。

    为什么拦：磁盘根一旦进了清单，扫描就等于把整块盘递归走一遍（几十万个文件、
    可能好几分钟），而用户的音乐 / 图片总是放在某个文件夹里 —— 拖拽更是只会
    拖一个子目录进来。所以两条路（拖放进来 / 设置里「添加目录…」）都在这里拦。

    只认**盘符根**（`X:/`）：网络共享（UNC 路径，如 NAS 上的共享文件夹）不拦 ——
    它本身就已经是一个具体目录，很多用户就是把整个共享当图片库用的。
    """
    try:
        p = clean(path)
    except (OSError, ValueError):
        return False
    drive, rest = os.path.splitdrive(p)
    if not drive or drive.startswith("\\"):
        return False
    return rest.strip("\\/") == ""


def covers(root: str, path: str) -> bool:
    """path（文件或目录）是否落在 root 里面（含二者相同）。

    用来判断“把文件移走之后，它还在不在被监控的音乐目录里”。
    """
    r, p = key(root), key(path)
    return p == r or p.startswith(_with_sep(r))


# 移动目标目录的校验结果（返回给用户看的原因 / 空串表示没问题）
MOVE_OK = ""


def check_move_target(path: str) -> str:
    """检查「移动文件」的目标目录能不能用。

    返回空串表示可用；否则返回一句中文原因（上层直接拿去提示用户）。
    规则：必须非空、绝对路径、真实存在的目录、可写。
    """
    raw = str(path or "").strip()
    if not raw:
        return "还没有选择「移动文件」的目标目录。"
    if not os.path.isabs(os.path.expanduser(os.path.expandvars(raw))):
        return f"请填一个绝对路径（例如 D:\\Music\\收藏）：{raw}"
    try:
        target = clean(raw)
    except (OSError, ValueError):
        return f"路径无法识别：{raw}"
    if not os.path.exists(target):
        return f"目标目录不存在：{target}"
    if not os.path.isdir(target):
        return f"目标路径不是目录：{target}"
    if not os.access(target, os.W_OK):
        return f"目标目录不可写：{target}"
    return MOVE_OK


@dataclass
class AddPlan:
    """一次“添加目录”操作的结果（尚未落盘）。"""

    action: str
    dirs: list[str]                       # 处理后的完整目录列表
    message: str = ""
    added: str | None = None              # ACTION_ADDED 时：实际加入的路径
    parent: str | None = None             # ACTION_CHILD 时：包含它的父目录
    covered: list[str] = field(default_factory=list)  # ACTION_PARENT 时：被覆盖的子目录

    @property
    def ok(self) -> bool:
        return self.action == ACTION_ADDED

    @property
    def needs_confirm(self) -> bool:
        """是否是“新目录包含已有子目录，需要用户确认合并”。"""
        return self.action == ACTION_PARENT


def plan_add(existing: list[str], new_path: str, *, confirm_merge: bool = False) -> AddPlan:
    """计算把 new_path 加入 existing 集合的结果。

    confirm_merge=False 时，若 new_path 包含已有目录，返回 ACTION_PARENT 让上层去问用户；
    confirm_merge=True 时，则直接合并（移除被包含的子目录）。
    """
    new = clean(new_path)
    current = list(existing)

    if not new or not os.path.isabs(new):
        return AddPlan(ACTION_DUPLICATE, current, message=f"无效路径：{new_path}")

    # 整个磁盘（`E:/`）：直接拒绝。扫一遍 C 盘 / D 盘既慢又没有意义 ——
    # 用户的音乐 / 图片总是放在某个文件夹里（T67）。提示语由界面层重新拼（不变量 13②）。
    if is_drive_root(new):
        return AddPlan(
            ACTION_DRIVE_ROOT,
            current,
            message=(
                f"不支持整个磁盘：{new}\n"
                "请选择里面的某个文件夹（例如它的「音乐」「图片」子目录）。"
            ),
        )

    for item in current:
        if is_same(item, new):
            return AddPlan(
                ACTION_DUPLICATE,
                current,
                message=f"目录已经添加过了：\n{item}",
            )

    # 新目录在某个已有目录之下 -> 没必要单独添加
    parents = [item for item in current if is_inside(new, item)]
    if parents:
        parent = parents[0]
        return AddPlan(
            ACTION_CHILD,
            current,
            message=(
                f"目录 {new}\n位于已添加的目录之下：\n{parent}\n\n"
                "它已被上面的目录包含，不需要单独添加。"
            ),
            parent=parent,
        )

    # 新目录包含了已有目录 -> 会“吞掉”它们
    covered = [item for item in current if is_inside(item, new)]
    if covered:
        names = "\n".join(f"  • {c}" for c in covered)
        if not confirm_merge:
            return AddPlan(
                ACTION_PARENT,
                current,
                message=(
                    f"目录 {new}\n包含了已经添加的 {len(covered)} 个目录：\n{names}\n\n"
                    "确认合并吗？合并后这些子目录会被移除（它们本来就在新目录里面）。"
                ),
                covered=covered,
            )
        kept = [item for item in current if key(item) not in {key(c) for c in covered}]
        merged = kept + [new]
        return AddPlan(
            ACTION_ADDED,
            merged,
            message=f"已添加上级目录并合并 {len(covered)} 个子目录：\n{new}",
            added=new,
            covered=covered,
        )

    return AddPlan(ACTION_ADDED, current + [new], message=f"已添加目录：\n{new}", added=new)


def plan_remove(existing: list[str], path: str) -> list[str]:
    k = key(path)
    return [item for item in existing if key(item) != k]


def missing(dirs: list[str]) -> list[str]:
    """返回不存在的目录（用于启动时提示）。"""
    return [d for d in dirs if not os.path.isdir(d)]
