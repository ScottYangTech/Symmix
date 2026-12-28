"""把收藏「物化」：把收藏的歌曲 / 图片**拷贝**到用户指定的两个收藏目录（T99）。

为什么是「拷贝」而不是「移动」：收藏本身只是一份路径白名单（见 `favorites.py`），
文件仍然躺在用户原来的曲库 / 相册里；物化只是"再放一份到我能一眼找到的地方"。
拷贝再怎么出错（磁盘满、半途关窗口、目标里已有同名文件）最多是目标目录里多几个
文件，**源文件一个字节都不动** —— 用户的原始素材永远安全。移动一旦中途失败，
收藏清单里的路径就成了"半新半旧"，比多占一份空间糟得多。

**两个目录分开给**（音乐一个、图片一个），程序不替用户猜，也不在某个根目录下面
自动建 `音乐/` `图片/` 子目录：路径是用户自己挑的资料（可能一个在曲库旁边、
一个在 NAS 上），和音乐 / 图片目录清单一样，谁也不该替他决定。

这两个目录只是**导出目的地**，默认不会自动进音乐 / 图片目录清单（T151）：
用户可能只是把收藏拷到 E 盘或另一个备份目录，并不希望它成为播放库的一部分；
想让它出现在播放列表 / 图片墙里，由用户自己在设置里「添加目录…」。

四条硬规则：

* **绝不覆盖**目标里的同名文件。大小相同、修改时间也相同（`shutil.copy2` 会保留
  mtime）视为"上次已经拷过"，跳过 —— 这样重复点「物化收藏」是幂等的，不会攒出
  `a (2).wav`、`a (3).wav`；内容不同（大小或 mtime 对不上）就改名为 `a (2).wav`
  再拷，用户可能在收藏目录里自己改过那张图、绝不能给他擦掉；
* **附属文件跟着歌走，但只拷同名的**：`song.mp3` 的 `song.lrc` / `song.jpg` 是一套；
  `cover.jpg` / `folder.jpg` 这类"整个专辑共用"的封面**不拷** —— 几百首歌挤进一个
  收藏目录时它们会互相顶掉，而且谁也说不清那张封面属于哪首；
* 单个文件失败只记账（`failed`），**不中断整批**：一首读不到不该让其余 200 首白拷；
* 被叫停时 `cancelled=True`，已经拷好的那些**留着**（它们本来就是副本，删掉更糟）。

这一层不 import Qt、不读配置、不拼中文句子：`check_target()` 返回的是**状态码**，
给用户看的那句话由界面层用 `trf()` 拼（不变量 13②）。
"""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field

from .mover import COVER_EXTS, LRC_EXT

KIND_MUSIC = "music"
KIND_IMAGE = "image"
KINDS = (KIND_MUSIC, KIND_IMAGE)

# 目标目录的校验结果（状态码，不是句子）
TARGET_OK = ""
TARGET_EMPTY = "empty"          # 还没选目录
TARGET_RELATIVE = "relative"    # 不是绝对路径
TARGET_NOT_DIR = "not_dir"      # 存在，但是个文件
TARGET_UNWRITABLE = "unwritable"

# 目标位置的判定结果
DEST_FREE = "free"              # 这个名字空着，直接用
DEST_RENAMED = "renamed"        # 同名文件内容不同 -> 换了个 `名字 (2)` 的名字
DEST_EXISTING = "existing"      # 同名、同大小、同修改时间 -> 上次已经拷过
DEST_FULL = "full"              # `名字 (2)` … `名字 (99)` 全被占了
MAX_RENAME = 99

# 同名冲突怎么处理（T104）：由用户在比对框里逐个挑，程序不替他决定。
# `find_conflicts()` 找出"同名但内容不同"的那几份并取好比对该用的全部事实，
# `ui/conflict_dialog.py` 把左右两份摊开给他看，选了「覆盖」才走 OVERWRITE。
CONFLICT_RENAME = "rename"       # 保留两份：新的那份改名为 `名字 (2)`
CONFLICT_OVERWRITE = "overwrite"  # 覆盖：用这次这份替换收藏目录里那份（收藏里就少一份）
POLICIES = (CONFLICT_RENAME, CONFLICT_OVERWRITE)

# 收藏**自己**就撞名（T107）：收藏目录是扁平的一个文件夹，`D:\曲库\a.wav` 和
# `E:\备份\a.wav` 都收藏了的话，它们会争同一个名字。所以物化分两轮：先在收藏内部
# 把名字定下来（`find_source_duplicates()` + `ui/dup_dialog.py`），再跟收藏目录里
# 现有的那份比（`find_conflicts()` + `ui/conflict_dialog.py`，T104）。
# 原来只有第二轮，于是"收藏里有两份同名的"这种情况谁也不问 —— 谁先拷谁占原名，
# 另一份悄悄变成 `名字 (2)`，用户根本不知道收藏里还藏着两份。
DUP_KEEP_ONE = "keep_one"    # 只留这一份：其余从收藏里去掉（硬盘上的文件不动）、也不拷
DUP_KEEP_ALL = "keep_all"    # 都保留：这一份用原名，其余拷成 `名字 (2)` / `(3)`…
DUP_HOWS = (DUP_KEEP_ONE, DUP_KEEP_ALL)

# 比对框里"哪一项不一样"的字段名：`diff_fields()` 返回这些键，句子由界面层拼
# （不变量 13②）。顺序就是界面上从上到下的顺序。
FIELD_SIZE = "size"          # 文件大小（音乐 / 图片都看这个）
FIELD_MTIME = "mtime"        # 文件修改日期
FIELD_SECONDS = "seconds"    # 音乐：时长
FIELD_PIXELS = "pixels"      # 图片：分辨率
FIELD_FRAMES = "frames"      # 图片：动图帧数（静图没有这一项）
# 判断"这两个文件是不是同一份"的时间容差（秒）：`shutil.copy2` 会保留 mtime，
# 但不同文件系统 / 不同 FAT 精度下会差个一两秒，留一点余量。
SAME_MTIME_TOLERANCE = 2.0


def check_target(path: str) -> str:
    """检查「收藏目录」能不能用，返回**状态码**（`TARGET_OK` = 可以用）。

    目录还不存在算是可以用（第一次物化时 `makedirs` 会建出来）：用户填一个
    `D:\\Music\\收藏` 就去拷，比"请先去资源管理器建个文件夹"合理得多。
    """
    raw = str(path or "").strip()
    if not raw:
        return TARGET_EMPTY
    try:
        expanded = os.path.expanduser(os.path.expandvars(raw))
    except (OSError, ValueError):
        return TARGET_RELATIVE
    if not os.path.isabs(expanded):
        return TARGET_RELATIVE
    if os.path.exists(expanded):
        if not os.path.isdir(expanded):
            return TARGET_NOT_DIR
        if not os.access(expanded, os.W_OK):
            return TARGET_UNWRITABLE
    return TARGET_OK



def companions(path: str) -> list[str]:
    """和这首音频同名的附属文件（歌词 + 封面图），绝对路径。

    **只认同名**（`song.mp3` → `song.lrc` / `song.jpg`）：约定名的专辑封面
    （`cover.jpg` / `folder.jpg`）故意不拷 —— 收藏目录是几十上百首歌挤在一起的
    扁平目录，一张共用封面搬进去只会和别人的顶掉，也说不清属于哪首。
    """
    folder = os.path.dirname(os.path.abspath(path)) or "."
    stem = os.path.splitext(os.path.basename(path))[0].lower()
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    picked: list[str] = []
    for name in names:
        base, ext = os.path.splitext(name)
        if base.lower() != stem:
            continue
        if ext.lower() == LRC_EXT or ext.lower() in COVER_EXTS:
            target = os.path.join(folder, name)
            if os.path.isfile(target):
                picked.append(target)
    return picked


def _same_content(left: str, right: str) -> bool:
    """两个文件看起来是同一份（大小相同 + 修改时间相差不超过容差）。"""
    try:
        a, b = os.stat(left), os.stat(right)
    except OSError:
        return False
    if a.st_size != b.st_size:
        return False
    return abs(a.st_mtime - b.st_mtime) <= SAME_MTIME_TOLERANCE


def free_name(folder: str, name: str, source: str) -> tuple[str, str]:
    """在 `folder` 里给 `name` 找一个能用的位置，返回 `(路径, 状态)`。"""
    candidate = os.path.join(folder, name)
    if not os.path.exists(candidate):
        return candidate, DEST_FREE
    if _same_content(source, candidate):
        return candidate, DEST_EXISTING
    stem, ext = os.path.splitext(name)
    for index in range(2, MAX_RENAME + 1):
        candidate = os.path.join(folder, f"{stem} ({index}){ext}")
        if not os.path.exists(candidate):
            return candidate, DEST_RENAMED
        if _same_content(source, candidate):
            return candidate, DEST_EXISTING
    return "", DEST_FULL


@dataclass
class Conflict:
    """目标里已经有同名、但内容不同的一份（T104）。

    只存"能拿去比对"的事实，不存句子：两个文件的大小 / 修改时间在 `find_conflicts()` 里
    取好，时长 / 分辨率 / 动图帧数由 `media_facts()` 补，界面（`ui/conflict_dialog.py`）
    再把这些数字拼成人话（不变量 13②）。
    """

    name: str
    source: str              # 这次要拷进去的那份（界面上在**左**边）
    existing: str            # 收藏目录里现有的那份（界面上在**右**边）
    source_size: int
    source_mtime: float
    existing_size: int
    existing_mtime: float
    kind: str = KIND_MUSIC
    source_seconds: float = 0.0
    existing_seconds: float = 0.0
    source_pixels: tuple[int, int] | None = None
    existing_pixels: tuple[int, int] | None = None
    source_frames: int = 0
    existing_frames: int = 0


def find_conflicts(paths, target_dir: str, kind: str = KIND_MUSIC) -> list[Conflict]:
    """`paths` 里有哪些文件名在 `target_dir` 里**已经有一份、内容还不一样**。

    判断口径和 `free_name()` 完全一致（大小 + mtime 容差内算"上次已经拷过"），
    所以"这里说冲突"和"真拷的时候会改名"永远对得上。目标目录不存在 / 源文件不在
    硬盘上的都跳过（那不是冲突，是另一类结果）。

    顺手把比对要用的时长 / 分辨率也取好：`media_facts()` 要开文件（mutagen / Pillow），
    放在界面线程里对上百个冲突就是几百毫秒的卡顿 —— 它是在后台的
    `ui.materialize_job.ConflictScan` 里跑的（不变量 26）。

    **同一个名字只报一次**：收藏里本来就有两份同名的（T107 的第一轮决定「都保留」）时，
    这两份都会跟收藏目录里那份撞上。可决定是按**名字**生效的 —— 同一个名字摆两行，
    用户在左边那份点了「覆盖」、右边那份还写着「不覆盖」，两行说的其实是同一件事。
    所以**第一个就是这个名字的全部**（它就是"用原名的那一份"，`plan_sources()` 已经把它
    排在最前面）：第一份跟收藏目录里那份一模一样时，这个名字根本没有冲突 —— 后来的
    同名的那些本来就要改名成 `名字 (2)`，不需要用户再选一次（否则每次物化都会为同一批
    同名文件弹一遍框，T111）。
    """
    target = str(target_dir or "").strip()
    if not target or not os.path.isdir(target):
        return []
    out: list[Conflict] = []
    seen: set[str] = set()
    for raw in paths or []:
        src = str(raw or "").strip()
        if not src or not os.path.isfile(src):
            continue
        name = os.path.basename(src)
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        cand = os.path.join(target, name)
        if not os.path.exists(cand) or _same_content(src, cand):
            continue
        try:
            a, b = os.stat(src), os.stat(cand)
        except OSError:
            continue
        mine, theirs = media_facts(src, kind), media_facts(cand, kind)
        out.append(
            Conflict(
                name=name,
                source=src,
                existing=cand,
                source_size=a.st_size,
                source_mtime=a.st_mtime,
                existing_size=b.st_size,
                existing_mtime=b.st_mtime,
                kind=kind,
                source_seconds=float(mine.get("seconds", 0.0) or 0.0),
                existing_seconds=float(theirs.get("seconds", 0.0) or 0.0),
                source_pixels=mine.get("pixels"),
                existing_pixels=theirs.get("pixels"),
                source_frames=int(mine.get("frames", 0) or 0),
                existing_frames=int(theirs.get("frames", 0) or 0),
            )
        )
    return out


@dataclass
class SourceItem:
    """收藏里同名的其中一份（T107）——只存"能拿去比对"的事实，句子由界面层拼。

    `media_facts()` 那位（时长 / 分辨率 / 动图帧数）也一并取好：界面层不该为了
    摆几行数字再开一遍文件。
    """

    path: str
    size: int = 0
    mtime: float = 0.0
    seconds: float = 0.0
    pixels: tuple[int, int] | None = None
    frames: int = 0


@dataclass
class SourceDup:
    """收藏里**彼此同名**的一组文件（T107）。`items` 的顺序 = 收藏清单里的顺序。"""

    name: str
    kind: str = KIND_MUSIC
    items: list[SourceItem] = field(default_factory=list)

    @property
    def paths(self) -> list[str]:
        return [item.path for item in self.items]


def find_source_duplicates(
    paths, kind: str = KIND_MUSIC, *, cancel=None, known=None
) -> list[SourceDup]:
    """`paths` 里有哪些**彼此同名**的文件（T107 第一轮）。

    为什么必须先问这一轮：收藏目录是一个扁平文件夹，`D:\\曲库\\a.wav` 和
    `E:\\备份\\a.wav` 都收藏了的话，它们只能有一份用原名，另一份必然被改名成
    `a (2).wav`。原来程序直接按收藏顺序拷，谁先谁占原名 —— 用户既不知道收藏里
    藏着一对同名文件，也没机会说"这两个其实我只留一份"。

    口径：**文件名小写相同**（Windows 不区分大小写）就算一组，只收硬盘上真的还在的
    文件；同一份文件在清单里出现两次不算"两个同名文件"（路径也相同）。返回的顺序
    = 第一次出现的顺序，组内顺序 = 收藏清单里的顺序（界面默认选第一份用原名）。

    `known`：上次物化时用户已经定过的那份顺序（`{小写名字: [路径…]}`，来自配置
    `favorite_dup_order`，T111）。**这个名字只要记过顺序就不再问**：用户已经说过
    "都保留、按这个顺序编号"，每点一次物化都重新弹一遍框、重新解一遍几十幅预览纯属
    浪费；之后再收藏进同名的新文件也直接排在记录末尾（于是它自然变成 `名字 (4)`）。

    `cancel`：无参回调，返回 True 就尽快收手（`QThread` 的 `isInterruptionRequested`）。
    `media_facts()` 要开文件，所以这个方法**只在后台线程里跑**（不变量 26）。
    """
    decided = dup_order_map(known or {})
    groups: dict[str, list[str]] = {}
    order: list[str] = []
    seen_paths: dict[str, set[str]] = {}
    for raw in paths or []:
        src = str(raw or "").strip()
        if not src or not os.path.isfile(src):
            continue
        key = os.path.basename(src).lower()
        if not key:
            continue
        path_key = os.path.normcase(os.path.abspath(src))
        bucket = seen_paths.setdefault(key, set())
        if path_key in bucket:      # 同一份文件被收藏了两次：那不是"两个同名文件"
            continue
        bucket.add(path_key)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(src)

    out: list[SourceDup] = []
    for key in order:
        members = groups[key]
        if len(members) < 2:
            continue
        if key in decided:          # 这名字上次已经定过顺序：不再重复问（T111）
            continue
        if cancel is not None and cancel():
            return out
        dup = SourceDup(name=os.path.basename(members[0]), kind=kind)
        for src in members:
            try:
                stat = os.stat(src)
                size, mtime = int(stat.st_size), float(stat.st_mtime)
            except OSError:
                continue
            facts = media_facts(src, kind)
            dup.items.append(
                SourceItem(
                    path=src,
                    size=size,
                    mtime=mtime,
                    seconds=float(facts.get("seconds", 0.0) or 0.0),
                    pixels=facts.get("pixels"),
                    frames=int(facts.get("frames", 0) or 0),
                )
            )
        if len(dup.items) >= 2:
            out.append(dup)
    return out


def dup_order_map(entries) -> dict[str, list[str]]:
    """配置里的 `favorite_dup_order` → `{小写文件名: [路径…]}`（坏数据一律丢掉，不抛）。

    形状见 `config.DEFAULTS["favorite_dup_order"]`。同一名字下的路径按 `normcase` 去重、
    **保留用户原来的写法**（Windows 不区分大小写，可拷出去的文件名要用原来那一种）。
    入口容忍任何脏数据：手改坏的 config.json 最多让这一组重新问一次，不该让物化炸掉。
    """
    out: dict[str, list[str]] = {}
    if isinstance(entries, dict):
        # 调用方（`find_source_duplicates` / `plan_sources`）传进来的就是
        # `{小写名字: [路径…]}`：同一条口径，一遍校验完事
        rows = [{"name": name, "paths": paths} for name, paths in entries.items()]
    elif isinstance(entries, (list, tuple)):
        rows = list(entries)
    else:
        return out
    for entry in rows:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip().lower()
        paths = entry.get("paths")
        if not name or not isinstance(paths, (list, tuple)):
            continue
        bucket = out.setdefault(name, [])
        seen = {os.path.normcase(p) for p in bucket}
        for raw in paths:
            path = str(raw or "").strip()
            if not path:
                continue
            key = os.path.normcase(path)
            if key in seen:
                continue
            seen.add(key)
            bucket.append(path)
    return out


def merge_dup_order(entries, groups) -> list[dict]:
    """把这一批定下来的顺序并进配置里的记录（纯函数，返回新的 `favorite_dup_order`）。

    * 已有记录**先原样保留**（包括这一批里没出现、可能只是暂时不在收藏里的路径）：
      它是"谁占原名"的历史，删掉的话同名的文件哪天回到收藏就换了编号；
    * `groups`（`{小写名字: [按拷贝顺序排好的路径…]}`，来自 `SourcePlan.order`）里
      还没记过的路径**追加在末尾** —— 这正是"后来又收藏进一个同名文件，它自然拿到
      下一个编号（(4)…）"的实现（T111），不需要再问用户一次。
    """
    merged = dup_order_map(entries)
    for raw_name, members in dict(groups or {}).items():
        name = str(raw_name or "").strip().lower()
        if not name:
            continue
        bucket = merged.setdefault(name, [])
        seen = {os.path.normcase(p) for p in bucket}
        for raw in members or []:
            path = str(raw or "").strip()
            if not path:
                continue
            key = os.path.normcase(path)
            if key in seen:
                continue
            seen.add(key)
            bucket.append(path)
    return [{"name": name, "paths": list(paths)} for name, paths in merged.items() if paths]


@dataclass
class SourcePlan:
    """第一轮决定落实之后的三份清单（全是路径，没有句子）。"""

    ordered: list[str] = field(default_factory=list)   # 按这个顺序拷（用原名的那份排最前）
    dropped: list[str] = field(default_factory=list)   # 用户说"只留一份"时被请出收藏的其余几份
    # 这一批里**同名的组**最终怎么排的：`{小写名字: [路径…]}`，顺序 = 谁先占原名。
    # 主窗口把它并进配置的 `favorite_dup_order`，下次物化不再重复比对（T111）。
    order: dict[str, list[str]] = field(default_factory=dict)


def _same_path(left: str, right: str) -> bool:
    if not left or not right:
        return False
    return os.path.normcase(os.path.abspath(left)) == os.path.normcase(os.path.abspath(right))


def plan_sources(paths, decisions=None, order=None) -> SourcePlan:
    """把第一轮的决定（`{小写文件名: {"which": 路径, "how": DUP_*}}`）落实成拷贝顺序。

    三件事，都在纯函数里做，界面层只负责显示：

    * **用原名的那一份排到同组最前面**：`materialize()` 按顺序拷，先到的占原名
      （`free_name()` 给后来的加 `(2)`），所以顺序就是"谁用原名"这件事本身；
    * 「只留一份」的那些**记进 `dropped`**：调用方把它们从收藏清单里去掉
      （硬盘上的文件一个字节都不动，只是不再收藏），也不会被拷进去。
    * `order`（上次记下的顺序，来自配置 `favorite_dup_order`）里有的名字：**照记录排**，
      记录里没有的（这次新收藏进来的同名文件）接在末尾 —— 它自然拿到下一个编号（T111）。

    没决定 / 认不出的组一律按"都保留"走：**绝不替用户取消收藏**（不变量 39）。
    `which` 指的不是这一组里的文件时也退回第一份，不抛异常。
    """
    items = [str(p) for p in (paths or []) if str(p or "").strip()]
    chosen: dict[str, tuple[str, str]] = {}
    for key, value in dict(decisions or {}).items():
        if not isinstance(value, dict):
            continue
        how = value.get("how")
        chosen[str(key).lower()] = (
            str(value.get("which") or ""),
            how if how in DUP_HOWS else DUP_KEEP_ALL,
        )
    remembered = dup_order_map(order or {})

    plan = SourcePlan()
    groups: dict[str, list[str]] = {}
    order_keys: list[str] = []
    for src in items:
        key = os.path.basename(src).lower()
        if key not in groups:
            groups[key] = []
            order_keys.append(key)
        groups[key].append(src)
    for key in order_keys:
        members = groups[key]
        if len(members) >= 2 and key in chosen:
            which, how = chosen[key]
            canonical = next((p for p in members if _same_path(p, which)), members[0])
            plan.ordered.append(canonical)
            rest = [p for p in members if not _same_path(p, canonical)]
            if how == DUP_KEEP_ONE:
                plan.dropped.extend(rest)
            else:
                plan.ordered.extend(rest)
                plan.order[key] = [canonical] + rest
            continue
        if len(members) >= 2 and key in remembered:
            # 上次已经定过：记录里的顺序优先，这次新出现的同名文件接在末尾（T111）
            rank = {os.path.normcase(p): index for index, p in enumerate(remembered[key])}
            sorted_members = sorted(
                members,
                key=lambda p: rank.get(os.path.normcase(p), len(rank)),
            )
            plan.ordered.extend(sorted_members)
            plan.order[key] = sorted_members
            continue
        plan.ordered.extend(members)
        if len(members) >= 2:
            plan.order[key] = members
    return plan


def diff_fields(conflict: Conflict) -> list[str]:
    """这两份文件**哪里不一样**（返回 `FIELD_*` 键，按界面上从上到下的顺序）。

    只报真的不一样的项：大小 / 修改日期是通用的；音乐再看时长，图片再看分辨率、
    动图帧数。某一侧读不出来（标签坏了 / 不是图）就不报那一项 —— 摆一行"未知 vs 4:12"
    只会让用户以为文件坏了。
    """
    out: list[str] = []
    if conflict.source_size != conflict.existing_size:
        out.append(FIELD_SIZE)
    if abs(conflict.source_mtime - conflict.existing_mtime) > SAME_MTIME_TOLERANCE:
        out.append(FIELD_MTIME)
    if (
        conflict.source_seconds > 0
        and conflict.existing_seconds > 0
        and abs(conflict.source_seconds - conflict.existing_seconds) > 0.5
    ):
        out.append(FIELD_SECONDS)
    if conflict.source_pixels and conflict.existing_pixels and (
        conflict.source_pixels != conflict.existing_pixels
    ):
        out.append(FIELD_PIXELS)
    if (
        conflict.source_frames > 1
        and conflict.existing_frames > 1
        and conflict.source_frames != conflict.existing_frames
    ):
        out.append(FIELD_FRAMES)
    return out


def media_facts(path: str, kind: str) -> dict:
    """比对用的补充信息：音乐给 `{"seconds": 秒数}`，图片给
    `{"pixels": (宽, 高)}`（动图再加 `"frames": 帧数`）。

    读不出来就返回空字典 —— 同名冲突的对话框本身还得能用，不能因为某个文件标签坏了
    就弹不出框。这两条依赖（mutagen / Pillow）都是**按需**导入：领域层其余部分
    （拷贝、改名、判断同名）跑起来不需要它们。
    """
    if kind == KIND_MUSIC:
        try:
            from mutagen import File as MutagenFile        # noqa: PLC0415 - 按需导入

            info = MutagenFile(path)
            length = float(getattr(getattr(info, "info", None), "length", 0.0) or 0.0)
        except Exception:        # noqa: BLE001 - 读不出时长不该挡住这次询问
            return {}
        return {"seconds": length} if length > 0 else {}
    try:
        from PIL import Image                              # noqa: PLC0415 - 按需导入

        with Image.open(path) as img:
            facts = {"pixels": (int(img.width), int(img.height))}
            # 动图才有"帧数"：静图的 `n_frames` 恒为 1，摆出来只是噪音
            frames = int(getattr(img, "n_frames", 1) or 1)
            if frames > 1:
                facts["frames"] = frames
            return facts
    except Exception:            # noqa: BLE001
        return {}


@dataclass
class MaterializeResult:
    """一次「物化」的结果（全是可以给界面直接用的数据，没有句子）。"""

    kind: str = KIND_MUSIC
    target: str = ""
    copied: list[str] = field(default_factory=list)          # 真正拷过去的主文件（新路径）
    companions: list[str] = field(default_factory=list)      # 跟着拷过去的歌词 / 封面
    renamed: list[tuple[str, str]] = field(default_factory=list)  # (新路径, 原文件名)
    overwritten: list[str] = field(default_factory=list)     # 同名、被这次的版本覆盖掉的那几份
    existed: int = 0                                         # 目标里已经有一模一样的
    missing: list[str] = field(default_factory=list)         # 源文件不在硬盘上
    failed: list[tuple[str, str]] = field(default_factory=list)   # (源路径, 系统给的错误)
    cancelled: bool = False
    error: str = ""           # 目标目录不可用 / 建不出来时的原因（系统错误串或状态码）

    @property
    def ok(self) -> bool:
        return not self.error and not self.failed

    @property
    def touched(self) -> int:
        """真正落盘的条目数（主文件 + 附属文件）。"""
        return len(self.copied) + len(self.companions)


def materialize(
    paths,
    target_dir: str,
    kind: str = KIND_MUSIC,
    *,
    cancel=None,
    progress=None,
    policy: str = CONFLICT_RENAME,
    decisions=None,
) -> MaterializeResult:
    """把 `paths` 里还在硬盘上的文件拷进 `target_dir`（保持文件名）。

    `cancel`：无参回调，返回 True 表示"别拷了"（关窗口时由 `QThread` 提供）；
    `progress(done, total)`：可选进度回调（每处理完一个源文件一次）；
    `policy`：同名但内容不同怎么办（T104）——`CONFLICT_RENAME` 改名为 `名字 (2)` 存成
    两份（默认），`CONFLICT_OVERWRITE` 用这次的版本替换收藏目录里那份；
    `decisions`：`{小写文件名: CONFLICT_*}`，用户在比对框里**逐个**挑的结果，优先于
    `policy`。没列到的文件仍按 `policy` 走。

    **默认仍是"绝不覆盖"**：真正要覆盖时必须是用户在比对框里亲手点的那一下
    （`ui/conflict_dialog.py`）。所以 `decisions` 里的值也夹一遍，认不出的当 RENAME。

    **同一个名字在这一批里只能覆盖一次**（T107）：收藏里本来就有两份同名的、用户又选了
    「都保留」时，两份都会走到 `free_name()` 看见目标里同名的那一份。第二份要是也按「覆盖」
    去写，它顶掉的是**第一份刚拷进去的副本** —— 两份收藏最后只剩一份，等于程序偷偷替用户
    做了个决定。所以名字在这批里出现第二次时一律改名（`名字 (2)`），覆盖只对第一份生效。
    """
    target = str(target_dir or "").strip()
    result = MaterializeResult(kind=kind, target=target)
    code = check_target(target)
    if code:
        result.error = code
        return result
    try:
        os.makedirs(target, exist_ok=True)
    except OSError as exc:
        result.error = exc.strerror or str(exc)
        return result

    items = [str(p) for p in (paths or []) if str(p or "").strip()]
    chosen = {
        str(key).lower(): (val if val in POLICIES else CONFLICT_RENAME)
        for key, val in dict(decisions or {}).items()
    }
    total = len(items)
    seen_names: set[str] = set()
    for index, src in enumerate(items):
        if cancel is not None and cancel():
            result.cancelled = True
            break
        if not os.path.isfile(src):
            result.missing.append(src)
            if progress:
                progress(index + 1, total)
            continue
        name = os.path.basename(src)
        file_policy = chosen.get(name.lower(), policy)
        if name.lower() in seen_names and file_policy == CONFLICT_OVERWRITE:
            file_policy = CONFLICT_RENAME
        seen_names.add(name.lower())
        dest, status = free_name(target, name, src)
        if status == DEST_FULL:
            result.failed.append((src, ""))
            if progress:
                progress(index + 1, total)
            continue
        if status == DEST_EXISTING:
            result.existed += 1
            if progress:
                progress(index + 1, total)
            continue
        overwrite = status == DEST_RENAMED and file_policy == CONFLICT_OVERWRITE
        if overwrite:
            dest = os.path.join(target, name)
        try:
            shutil.copy2(src, dest)
        except (OSError, shutil.Error) as exc:
            result.failed.append((src, getattr(exc, "strerror", None) or str(exc)))
            if progress:
                progress(index + 1, total)
            continue
        result.copied.append(dest)
        if overwrite:
            result.overwritten.append(dest)
        elif status == DEST_RENAMED:
            result.renamed.append((dest, name))
        if kind == KIND_MUSIC:
            for extra in companions(src):
                if cancel is not None and cancel():
                    break
                extra_dest, extra_status = free_name(target, os.path.basename(extra), extra)
                if extra_status in (DEST_FULL, DEST_EXISTING):
                    continue
                if extra_status == DEST_RENAMED:
                    # 歌词 / 封面跟着**歌**的决定走：歌覆盖了，附属文件也覆盖
                    if file_policy == CONFLICT_OVERWRITE:
                        extra_dest = os.path.join(target, os.path.basename(extra))
                    else:
                        continue
                try:
                    shutil.copy2(extra, extra_dest)
                except (OSError, shutil.Error):
                    continue          # 附属文件拷不动不算失败：歌已经在收藏目录里了
                result.companions.append(extra_dest)
        if progress:
            progress(index + 1, total)
    return result
