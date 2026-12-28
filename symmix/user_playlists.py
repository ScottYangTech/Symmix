"""自建歌单（用户播放列表）：一份独立的用户数据文件，不改动任何音乐文件。

为什么不塞进 `config.json`：和收藏（`favorites.py`）同一个道理 —— 设置小、可手改、
每 3 秒自动落盘；歌单是用户整理的资料，可能很长，坏了也不该把设置一起带崩。
文件固定放在 `<程序目录>\\data\\playlists.json`（`config.data_dir()`，不变量 24）。

文件格式::

    {"version": 1,
     "playlists": [
       {"id": "pl_1a2b3c4d5e", "name": "人物G", "tracks": ["D:/Music/a.flac"]}
     ]}

几条纪律：
* **列表顺序 = 播放顺序**：歌单里的 `tracks` 就是用户排好的次序；
* **路径按 `favorites.path_key()` 比**（Windows 不区分大小写），同一首不会重复进同一张歌单；
* **绝不按 `isfile()` 自动清理**：拔盘 / NAS 没开机时文件只是暂时不在，歌单照留；
  只有用户自己从歌单移除、或我们用**自己的**删除 / 移动按钮动了文件时才改记录；
* **写盘失败不抛异常**：`save()` 返回 bool、`last_error` 记原因（同 `Favorites.save()`）；
* 这一层**不 import Qt、不读配置、不拼中文句子**：校验失败返回错误码，文案由界面层拼。
"""
from __future__ import annotations

import json
import os
import tempfile
import uuid

from .config import data_dir
from .favorites import path_key

PLAYLISTS_VERSION = 1
PLAYLISTS_FILE = "playlists.json"

# 左边歌单栏在中文 / 英文下都要能完整显示「名字（N 首）」：20 个汉字或 20 个拉丁字符
# 都能放下（40 个汉字会超出左栏，用户实测被截断）。按字符数计，不按字节。
NAME_MAX = 20
# 与主界面已有的「全部 / 收藏」视图同名会让标题和切视图的含义打架，直接保留。
RESERVED_NAMES = ("全部", "收藏", "all", "favorites")
# Windows 文件名非法字符 + 控制字符（歌单名会出现在导出 / 配置里，先挡掉）。
_BAD_NAME_CHARS = set('\\/:*?"<>|')

NAME_OK = ""
ERR_EMPTY = "empty"
ERR_LONG = "too_long"
ERR_CHARS = "invalid_chars"
ERR_RESERVED = "reserved"
ERR_DUPLICATE = "duplicate"
ERR_NOT_FOUND = "not_found"
ERR_WRITE = "write_failed"


def clean_name(name) -> str:
    """去掉首尾空白（歌单名不允许用空格开头 / 结尾）。"""
    return str(name or "").strip()


def name_key(name) -> str:
    """重名比较键：去空白 + 不区分大小写（Windows 口径）。"""
    return clean_name(name).casefold()


def validate_name(name, taken_names=()) -> tuple[str, str]:
    """校验一个歌单名，返回 `(整理后的名字, 错误码)`；合法时错误码是 `NAME_OK`（空串）。

    `taken_names` 是**除自己以外**已有的名字（重命名时由调用方排除自己）。
    """
    text = clean_name(name)
    if not text:
        return text, ERR_EMPTY
    if len(text) > NAME_MAX:
        return text, ERR_LONG
    if any(ch in _BAD_NAME_CHARS or ord(ch) < 32 for ch in text):
        return text, ERR_CHARS
    if any(text.casefold() == str(x).casefold() for x in RESERVED_NAMES):
        return text, ERR_RESERVED
    taken = {name_key(x) for x in (taken_names or []) if clean_name(x)}
    if name_key(text) in taken:
        return text, ERR_DUPLICATE
    return text, NAME_OK


def clean_tracks(raw) -> list[str]:
    """把磁盘上 / 界面上传来的一串路径整理成"去重后的路径列表"（保序）。"""
    out: list[str] = []
    seen: set[str] = set()
    if not isinstance(raw, (list, tuple)):
        return out
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            continue
        key = path_key(item)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def _new_id(existing: set[str]) -> str:
    while True:
        candidate = "pl_" + uuid.uuid4().hex[:10]
        if candidate not in existing:
            return candidate


def normalize_items(raw) -> list[dict]:
    """把读进来 / 界面传回来的数据规整成 `[{id,name,tracks}]`（坏条目丢掉，绝不抛异常）。"""
    out: list[dict] = []
    if not isinstance(raw, list):
        return out
    ids: set[str] = set()
    names: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        name = clean_name(item.get("name"))
        if not name:
            continue
        key = name_key(name)
        if key in names:
            continue
        pid = item.get("id")
        pid = str(pid).strip() if isinstance(pid, str) else ""
        if not pid or pid in ids:
            pid = _new_id(ids)
        ids.add(pid)
        names.add(key)
        out.append({"id": pid, "name": name, "tracks": clean_tracks(item.get("tracks"))})
    return out


class UserPlaylists:
    """`data\\playlists.json` 的读写与纯数据操作。"""

    def __init__(self, path: str | None = None, *, load: bool = True) -> None:
        self.path = path or os.path.join(data_dir(), PLAYLISTS_FILE)
        self.last_error = ""
        self._items: list[dict] = []
        if load:
            self.load()

    @classmethod
    def from_playlists(cls, playlists) -> "UserPlaylists":
        """建一份**内存里**的副本（维护窗口改的是它，点「保存」才交回主窗口落盘）。"""
        store = cls(path="", load=False)
        store.replace_all(playlists)
        return store

    # ------------------------------------------------------------ 读
    def load(self) -> None:
        """从磁盘读一遍；不存在 / 坏掉都当空表（绝不抛异常，也不删用户的歌单文件）。"""
        self.last_error = ""
        data: object = {}
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except FileNotFoundError:
            data = {}
        except (OSError, ValueError) as exc:
            self.last_error = str(exc)
            data = {}
        if not isinstance(data, dict):
            data = {}
        self._items = normalize_items(data.get("playlists"))

    # ------------------------------------------------------------ 写
    def save(self) -> bool:
        """原子写回磁盘；失败返回 False + `last_error`（不抛异常、不留临时文件）。"""
        self.last_error = ""
        if not self.path:
            self.last_error = "no path"
            return False
        payload = {"version": PLAYLISTS_VERSION, "playlists": self.playlists()}
        tmp = ""
        try:
            folder = os.path.dirname(os.path.abspath(self.path)) or "."
            os.makedirs(folder, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".playlists-", suffix=".json", dir=folder)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
            return True
        except OSError as exc:
            self.last_error = exc.strerror or str(exc)
            if tmp:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            return False

    # ------------------------------------------------------------ 查询
    def playlists(self) -> list[dict]:
        """全部歌单的副本（含 id / name / tracks），顺序 = 用户列表顺序。"""
        return [
            {"id": item["id"], "name": item["name"], "tracks": list(item["tracks"])}
            for item in self._items
        ]

    def names(self) -> list[str]:
        return [item["name"] for item in self._items]

    def exists(self, pid: str) -> bool:
        return self._find(pid) is not None

    def get(self, pid: str) -> dict | None:
        item = self._find(pid)
        if item is None:
            return None
        return {"id": item["id"], "name": item["name"], "tracks": list(item["tracks"])}

    def tracks(self, pid: str) -> list[str]:
        item = self._find(pid)
        return list(item["tracks"]) if item is not None else []

    def name(self, pid: str) -> str:
        item = self._find(pid)
        return item["name"] if item is not None else ""

    def index_of(self, pid: str) -> int:
        for i, item in enumerate(self._items):
            if item["id"] == pid:
                return i
        return -1

    def _find(self, pid: str) -> dict | None:
        for item in self._items:
            if item["id"] == pid:
                return item
        return None

    def _taken_names(self, exclude_id: str = "") -> list[str]:
        return [item["name"] for item in self._items if item["id"] != exclude_id]

    # ------------------------------------------------------------ 歌单本身
    def create(self, name: str, tracks=None) -> tuple[dict | None, str]:
        """新建歌单，返回 `(歌单副本, 错误码)`；失败时歌单为 None。"""
        text, code = validate_name(name, self._taken_names())
        if code != NAME_OK:
            return None, code
        item = {
            "id": _new_id({x["id"] for x in self._items}),
            "name": text,
            "tracks": clean_tracks(tracks or []),
        }
        self._items.append(item)
        return {"id": item["id"], "name": item["name"], "tracks": list(item["tracks"])}, NAME_OK

    def rename(self, pid: str, name: str) -> str:
        """重命名歌单；返回 `NAME_OK`（空串）或错误码。"""
        item = self._find(pid)
        if item is None:
            return ERR_NOT_FOUND
        text, code = validate_name(name, self._taken_names(exclude_id=pid))
        if code != NAME_OK:
            return code
        item["name"] = text
        return NAME_OK

    def delete(self, pid: str) -> bool:
        before = len(self._items)
        self._items = [item for item in self._items if item["id"] != pid]
        return len(self._items) != before

    # ------------------------------------------------------------ 歌单里的曲目
    def add_tracks(self, pid: str, paths) -> tuple[int, int]:
        """把一批曲目加进歌单（自动去重），返回 `(新加入数, 被跳过数)`。"""
        item = self._find(pid)
        if item is None:
            return 0, len(list(paths or []))
        before = {path_key(p) for p in item["tracks"]}
        added = 0
        skipped = 0
        for raw in list(paths or []):
            if not isinstance(raw, str) or not raw.strip():
                skipped += 1
                continue
            key = path_key(raw)
            if not key or key in before:
                skipped += 1
                continue
            before.add(key)
            item["tracks"].append(raw)
            added += 1
        return added, skipped

    def remove_track(self, pid: str, path: str) -> bool:
        """从某张歌单里移除一首，返回是否真的移除了（其他歌单不动）。"""
        item = self._find(pid)
        if item is None:
            return False
        key = path_key(path)
        if not key:
            return False
        before = len(item["tracks"])
        item["tracks"] = [p for p in item["tracks"] if path_key(p) != key]
        return len(item["tracks"]) != before

    def remove_track_at(self, pid: str, index: int) -> bool:
        item = self._find(pid)
        if item is None or not (0 <= index < len(item["tracks"])):
            return False
        del item["tracks"][index]
        return True

    def replace_tracks(self, pid: str, paths) -> bool:
        """整张歌单的曲目换成 `paths`（去重保序）；歌单不存在返回 False。"""
        item = self._find(pid)
        if item is None:
            return False
        item["tracks"] = clean_tracks(list(paths or []))
        return True

    def move_track(self, pid: str, old_index: int, new_index: int) -> bool:
        """把第 `old_index` 首移到 `new_index`（其余曲目相对顺序不变）。"""
        item = self._find(pid)
        if item is None:
            return False
        tracks = item["tracks"]
        n = len(tracks)
        if not (0 <= old_index < n) or not (0 <= new_index < n):
            return False
        if old_index == new_index:
            return True
        path = tracks.pop(old_index)
        tracks.insert(new_index, path)
        return True

    # ------------------------------------------------------------ 文件联动
    def remove_track_everywhere(self, path: str) -> int:
        """文件被**我们**删掉 / 移出曲库：所有歌单里的这条一起撤掉，返回撤掉的条数。"""
        key = path_key(path)
        if not key:
            return 0
        removed = 0
        for item in self._items:
            before = len(item["tracks"])
            item["tracks"] = [p for p in item["tracks"] if path_key(p) != key]
            removed += before - len(item["tracks"])
        return removed

    def rename_track(self, old: str, new: str) -> int:
        """文件被我们移动：所有歌单里的旧路径换成新路径，返回改动的条数。

        新路径如果已经在同一张歌单里（大小写不同也算同一首），就只删旧的那条，
        不制造重复条目。
        """
        old_key, new_key = path_key(old), path_key(new)
        if not old_key or not new_key or old_key == new_key:
            return 0
        changed = 0
        for item in self._items:
            tracks = item["tracks"]
            if not any(path_key(p) == old_key for p in tracks):
                continue
            has_new = any(path_key(p) == new_key for p in tracks)
            out: list[str] = []
            for p in tracks:
                if path_key(p) != old_key:
                    out.append(p)
                elif not has_new:
                    out.append(str(new))
                    changed += 1
                else:
                    changed += 1
            item["tracks"] = out
        return changed

    # ------------------------------------------------------------ 整体替换（维护窗口保存）
    def replace_all(self, playlists) -> bool:
        """用维护窗口改好的副本整体替换内存表（规整 / 去重，不落盘）。"""
        self._items = normalize_items(playlists)
        return True
