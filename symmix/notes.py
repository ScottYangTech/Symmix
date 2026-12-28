"""图片文字备注（T140）：一份**独立的图片路径 → 备注文本**表，不改动任何图片文件。

为什么单独一个 `notes.json`（而不是塞进 `config.json`）：

* `config.json` 是**设置**（小、可手改、有迁移、每 3 秒自动落盘）；备注是**用户数据**，
  和收藏（`favorites.json`）同一个道理 —— 混在一起等于每 3 秒重写一大坨 JSON，
  「恢复默认设置」还会把用户写的备注一起端掉；
* 备注文件坏了只丢备注，设置照旧；反过来也一样（同 T86）。

和收藏一样，**绝不按 `isfile()` 自动清理**：拔盘 / NAS 没开机只是"暂时不在"，
图片删进回收站也还能还原；只有用户亲手点「清除备注」（或把文本框清空保存）才删记录。
路径比较走 `favorites.path_key()`（Windows 大小写不敏感）。

文件格式（`<程序目录>\\data\\notes.json`，位于配置同目录的 `data\\` 下，不变量 24 / 42）::

    {"version": 1,
     "images": [{"path": "D:/Photos/IMG_0001.jpg",
                 "text": "海边拍的",
                 "updated_at": "2026-12-18 10:00:00"}]}

写入是**原子写**且**绝不抛异常**（和 `Config.save()` 一个规矩，不变量 32）：
返回 bool，原因记在 `last_error` 里，界面负责让用户当场看见。
"""
from __future__ import annotations

import json
import os
import tempfile
import time

from .config import data_dir
from .favorites import path_key

NOTES_VERSION = 1
NOTES_FILE = "notes.json"
IMAGES = "images"
# 单条备注的字数上限（用户定的）：界面计数器、编辑框截断、这里再兜一次底。
# T140 修订：从 300 提到 500（三行视口 + 自动滚动之后能放下的内容更多了）。
NOTE_MAX_CHARS = 500


def normalize_text(text) -> str:  # noqa: ANN001
    """把用户输入整理成要保存的备注：统一换行、去掉首尾空白、截到上限。"""
    if not isinstance(text, str):
        return ""
    out = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    return out[:NOTE_MAX_CHARS]


class Notes:
    """图片路径 → 备注文本；顺序按第一次写入的先后保留。"""

    def __init__(self, path: str | None = None) -> None:
        self.path = path or os.path.join(data_dir(), NOTES_FILE)
        self.last_error = ""
        self._items: list[dict] = []
        self._index: dict[str, dict] = {}
        self.load()

    # ------------------------------------------------------------ 读
    def load(self) -> None:
        """从磁盘读一遍；文件不存在 / 坏掉都当作"还没有备注"（绝不抛异常）。"""
        self._items = []
        self._index = {}
        data: object = {}
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except FileNotFoundError:
            data = {}
        except (OSError, ValueError) as exc:
            # 坏值只丢备注，不能让程序打不开（用户手改坏了也该能继续用）
            self.last_error = str(exc)
            data = {}
        if not isinstance(data, dict):
            data = {}
        raw = data.get(IMAGES)
        if not isinstance(raw, list):
            raw = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            item_path = item.get("path")
            if not isinstance(item_path, str) or not item_path.strip():
                continue
            text = normalize_text(item.get("text"))
            if not text:
                continue
            key = path_key(item_path)
            if not key or key in self._index:
                continue
            entry = {
                "path": item_path,
                "text": text,
                "updated_at": str(item.get("updated_at") or ""),
            }
            self._items.append(entry)
            self._index[key] = entry

    # ------------------------------------------------------------ 写
    def save(self) -> bool:
        """原子写回磁盘；成功返回 True，失败返回 False 并记 `last_error`。"""
        self.last_error = ""
        payload = {
            "version": NOTES_VERSION,
            IMAGES: [dict(item) for item in self._items],
        }
        tmp = ""
        try:
            folder = os.path.dirname(os.path.abspath(self.path)) or "."
            os.makedirs(folder, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".notes-", suffix=".json", dir=folder)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
            return True
        except OSError as exc:
            self.last_error = exc.strerror or str(exc)
            # 失败时别留半个临时文件在用户目录里
            if tmp:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            return False

    # ------------------------------------------------------------ 查询 / 修改
    def paths(self) -> list[str]:
        return [entry["path"] for entry in self._items]

    def get(self, path: str) -> str:
        entry = self._index.get(path_key(path))
        return str(entry["text"]) if entry else ""

    def is_note(self, path: str) -> bool:
        key = path_key(path)
        return bool(key) and key in self._index

    def set(self, path: str, text) -> bool:  # noqa: ANN001
        """写入一条备注；文本为空则删掉这条。返回写入之后是否仍有备注。"""
        key = path_key(path)
        if not key:
            return False
        clean = normalize_text(text)
        entry = self._index.get(key)
        if not clean:
            if entry is not None:
                self._remove_key(key)
            return False
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        if entry is not None:
            entry["path"] = str(path)
            entry["text"] = clean
            entry["updated_at"] = stamp
            return True
        new_entry = {"path": str(path), "text": clean, "updated_at": stamp}
        self._items.append(new_entry)
        self._index[key] = new_entry
        return True

    def remove(self, path: str) -> bool:
        """删掉一条备注，返回原来是否真的有。"""
        key = path_key(path)
        if not key or key not in self._index:
            return False
        self._remove_key(key)
        return True

    def rename(self, old: str, new: str) -> bool:
        """图片路径变了：把旧路径换成新路径，顺序不变。"""
        old_key, new_key = path_key(old), path_key(new)
        if not old_key or not new_key or old_key == new_key:
            return False
        entry = self._index.get(old_key)
        if entry is None:
            return False
        if new_key in self._index and self._index[new_key] is not entry:
            self._remove_key(new_key)
        self._index.pop(old_key, None)
        entry["path"] = str(new)
        self._index[new_key] = entry
        return True

    def _remove_key(self, key: str) -> None:
        self._index.pop(key, None)
        self._items = [entry for entry in self._items if path_key(entry["path"]) != key]
