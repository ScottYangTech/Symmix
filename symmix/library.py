"""曲库构建：扫描结果 -> Track 列表，带磁盘缓存避免每次重读标签。"""
from __future__ import annotations

import json
import os
import tempfile

from .config import APP_DIR
from .playlist import Track
from .tags import looks_garbled, read_tags, repair_mojibake

# 缓存结构版本（T136）：老缓存只有 title/artist/duration，没有唱片集 / 流派 / 年份。
# `get()` 比对版本号，老条目自动当未命中重读一次标签；读出来就写回新结构。
CACHE_SCHEMA = 2


class TagCache:
    """path -> {schema, mtime, size, title, artist, album, genre, year, duration}。"""

    def __init__(self, path: str | None = None) -> None:
        self.path = path or os.path.join(APP_DIR, "cache.json")
        self.data: dict[str, dict] = {}
        self._dirty = False
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if isinstance(raw, dict):
                self.data = raw
        except (OSError, ValueError):
            self.data = {}

    def save(self) -> None:
        if not self._dirty:
            return
        directory = os.path.dirname(self.path) or "."
        tmp = ""
        try:
            os.makedirs(directory, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=directory, prefix=".cache-", suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False)
            os.replace(tmp, self.path)
            self._dirty = False
        except OSError:
            # 写失败（磁盘满 / 被占用）时把临时文件删掉：否则会一直躺在
            # 程序目录里，被 git 当成新文件（曾经真的漏进过仓库一次）。
            if tmp:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass

    def get(self, path: str, stat: os.stat_result) -> dict | None:
        entry = self.data.get(path)
        if not entry:
            return None
        if entry.get("schema") != CACHE_SCHEMA:
            return None
        if entry.get("mtime") != stat.st_mtime or entry.get("size") != stat.st_size:
            return None
        return entry

    def put(self, path: str, stat: os.stat_result, info: dict) -> None:
        self.data[path] = {
            "schema": CACHE_SCHEMA,
            "mtime": stat.st_mtime,
            "size": stat.st_size,
            "title": info.get("title", ""),
            "artist": info.get("artist", ""),
            "album": info.get("album", ""),
            "genre": info.get("genre", ""),
            "year": info.get("year", ""),
            "duration": round(float(info.get("duration", 0.0) or 0.0), 3),
        }
        self._dirty = True


def build_tracks(files: list[str], cache: TagCache, progress=None, cancel=None) -> list[Track]:
    """把文件列表变成 Track 列表（尽量走缓存）。

    `cancel`（无参回调，返回 True = 别做了）是给**退出路径**用的：几万首曲目的
    标签读取要跑几十秒，用户在扫描途中关窗口时后台线程得能收手（T44）。
    """
    tracks: list[Track] = []
    total = len(files) or 1
    seen: set[str] = set()
    cancelled = False
    for i, path in enumerate(files):
        # 每 20 首问一次（一次 read_tags 就是一次文件解析，多一次函数调用无所谓）。
        if cancel is not None and i % 20 == 0 and cancel():
            cancelled = True
            break
        try:
            stat = os.stat(path)
        except OSError:
            continue
        entry = cache.get(path, stat)
        if entry is None:
            entry = None
            try:
                info = read_tags(path)
            except Exception:
                info = {
                    "title": "", "artist": "", "album": "", "genre": "", "year": "",
                    "duration": 0.0,
                }
            cache.put(path, stat, info)
            entry = cache.data[path]
        seen.add(path)
        # 老版本缓存里可能已经存了 latin-1 误解码的乱码标题（T21）：就地修好并
        # 标记为脏，build_tracks 末尾的 save() 会把它写回磁盘，用户不用手动重扫。
        old_title = entry.get("title") or ""
        old_artist = entry.get("artist") or ""
        old_album = entry.get("album") or ""
        old_genre = entry.get("genre") or ""
        title = repair_mojibake(old_title)
        artist = repair_mojibake(old_artist)
        album = repair_mojibake(old_album)
        genre = repair_mojibake(old_genre)
        # T171：转存工具写进 WMA 的坏标题（`֥Щ`ɣinstrumental`）重编码修不回来，只能当
        # 「没有标签」清空 —— 下面 Track 的标题会自动退回文件名主干，界面与联网查询
        # 都不再拿乱码去查。老缓存里可能已经躺着这种值，所以这里也挡一道并写回磁盘。
        if looks_garbled(title):
            title = ""
        if looks_garbled(artist):
            artist = ""
        if looks_garbled(album):
            album = ""
        if looks_garbled(genre):
            genre = ""
        if (
            title != old_title or artist != old_artist
            or album != old_album or genre != old_genre
        ):
            entry["title"] = title
            entry["artist"] = artist
            entry["album"] = album
            entry["genre"] = genre
            cache._dirty = True
        tracks.append(
            Track(
                path=path,
                title=title or os.path.splitext(os.path.basename(path))[0],
                artist=artist,
                album=album,
                genre=genre,
                year=str(entry.get("year", "") or ""),
                duration=float(entry.get("duration", 0.0) or 0.0),
            )
        )
        if progress and i % 40 == 0:
            progress(i, total)

    if cancelled:
        # 千万不能往下掉进"清理已消失文件的缓存"：此时 `seen` 只是被截断的前半段，
        # 没轮到的曲子会被当成"硬盘上已经没了"从 cache.json 里删掉，下次启动又得
        # 全量重读几万个标签。同样也别 save()：本次没扫完，写盘只会写进半份结果。
        return tracks

    # 顺手清理已消失文件的缓存
    stale = [k for k in cache.data if k not in seen]
    for key in stale:
        cache.data.pop(key, None)
        cache._dirty = True
    cache.save()
    return tracks
