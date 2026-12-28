"""收藏（喜欢）：一份**路径白名单**，不复制、不移动、不改动任何文件。

为什么要单独一个文件（而不是塞进 `config.json`）：

* `config.json` 是**设置**：小、可手改、有 `DEFAULTS` / `version` 迁移、每 3 秒自动落盘。
  收藏是**用户数据**，条目会长到几千条 —— 混在一起等于每 3 秒重写一大坨 JSON，
  而且"恢复默认设置"和"我的收藏"会搅在同一份文件里，语义很别扭；
* 收藏文件坏了只丢收藏，设置照旧；反过来也一样（T86）。

为什么不用真正的符号链接（`mklink`）：那要管理员权限或开发者模式，便携程序最忌讳这个；
杀软对 symlink 敏感；用户在资源管理器里搬一下文件夹，链接就断了还看不出原因。
记一行绝对路径更轻、可以手改，顺手还能导成 `.m3u`（`write_m3u()`）。

存进去的**只有路径**（不是"复制了一份歌"）—— 所以用户在原位置删掉文件，这条收藏就失效。
哲学和目录清单一致（不变量 6 / T66）：**绝不自动清理**。移动硬盘拔着、NAS 没开机的时候
那些文件本来就只是"暂时不在"，程序不该替用户决定"这些收藏不要了"。只有三种情况会动记录：

* 用户自己点那颗 ♥（取消收藏）；
* 我们用**自己的**按钮真的动了那个文件（删除 → 取消收藏；移动 → 改路径）；
* 用户在**设置里**把一个目录移出清单，并且在弹出的选择里**亲手**点了
  「移出并取消这 N 条收藏」（T109）—— 这时才批量取消那个目录下的收藏，
  而且只在点「保存」那一刻执行（点「取消」关窗一个字节都不动）。

文件格式（`<程序目录>\\data\\favorites.json`，位于配置同目录的 `data\\` 下，不变量 24 / 38）::

    {"version": 1,
     "tracks": ["D:/Music/A/01.flac"],
     "images": ["D:/Photos/IMG_0001.jpg"]}

写入是**原子写**且**绝不抛异常**（和 `Config.save()` 一个规矩，不变量 32）：
返回 bool，原因记在 `last_error` 里，界面负责让用户当场看见。
"""
from __future__ import annotations

import json
import os
import tempfile

from .config import data_dir
from .dirs import covers

FAVORITES_VERSION = 1
FAVORITES_FILE = "favorites.json"

# 导出清单的两种后缀（T89）。**后缀决定落盘编码**，不是随便起的名字：
# * `.m3u8`  → UTF-8 **无** BOM（国际惯例，VLC / foobar2000 / iTunes / 安卓车机都认）；
# * `.m3u`   → UTF-8 **带** BOM（BOM 是 Windows 那边唯一的"这是 UTF-8"提示）。
#   Windows「媒体播放器」（MSIX 那个新版本）不带 BOM 时会按系统 ANSI 猜编码，
#   中文歌名一律乱码；带上 BOM 它能正确认成 UTF-8 —— 用户要的就是"双击能打开"。
M3U_SUFFIX = ".m3u"
M3U8_SUFFIX = ".m3u8"
PLAYLIST_SUFFIXES = (M3U_SUFFIX, M3U8_SUFFIX)

TRACKS = "tracks"
IMAGES = "images"


def path_key(path: str) -> str:
    """路径的比较键（Windows 上不区分大小写；相对路径先变成绝对路径）。"""
    text = str(path or "")
    if not text:
        return ""
    try:
        return os.path.normcase(os.path.abspath(text))
    except (OSError, ValueError):        # 极端路径（非法字符 / 超长）：宁可原样比
        return text


class Favorites:
    """音乐侧 / 图片侧两份收藏清单（各自独立，互不影响）。

    `tracks` 与 `images` 分开放：用户的要求是"听歌的收藏、看图的收藏各记各的"。
    """

    def __init__(self, path: str | None = None) -> None:
        self.path = path or os.path.join(data_dir(), FAVORITES_FILE)
        self.last_error = ""
        self._tracks: list[str] = []
        self._images: list[str] = []
        self._track_keys: set[str] = set()
        self._image_keys: set[str] = set()
        self.load()

    # ------------------------------------------------------------ 读
    def load(self) -> None:
        """从磁盘读一遍；文件不存在 / 坏掉都当作"还没有收藏"（绝不抛异常）。"""
        self._tracks, self._images = [], []
        data: object = {}
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except FileNotFoundError:
            data = {}
        except (OSError, ValueError) as exc:
            # 坏值只丢收藏，不能让程序打不开（用户手改坏了也该能继续用）
            self.last_error = str(exc)
            data = {}
        if not isinstance(data, dict):
            data = {}
        self._tracks = self._clean(data.get(TRACKS))
        self._images = self._clean(data.get(IMAGES))
        self._track_keys = {path_key(p) for p in self._tracks}
        self._image_keys = {path_key(p) for p in self._images}

    @staticmethod
    def _clean(raw) -> list[str]:        # noqa: ANN001
        """把磁盘上的那一坨整理成"路径字符串列表"（顺手去重、丢掉非字符串）。"""
        out: list[str] = []
        seen: set[str] = set()
        if not isinstance(raw, list):
            return out
        for item in raw:
            # 兼容两种写法：纯字符串，或者 {"path": "...", "at": "..."}（留了扩展位）
            path = item.get("path") if isinstance(item, dict) else item
            if not isinstance(path, str) or not path.strip():
                continue
            key = path_key(path)
            if key in seen:
                continue
            seen.add(key)
            out.append(path)
        return out

    # ------------------------------------------------------------ 写
    def save(self) -> bool:
        """原子写回磁盘；成功返回 True，失败返回 False 并记 `last_error`（不抛异常）。"""
        self.last_error = ""
        payload = {
            "version": FAVORITES_VERSION,
            TRACKS: list(self._tracks),
            IMAGES: list(self._images),
        }
        tmp = ""
        try:
            folder = os.path.dirname(os.path.abspath(self.path)) or "."
            os.makedirs(folder, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".favorites-", suffix=".json", dir=folder)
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

    # ------------------------------------------------------------ 音乐侧
    def track_paths(self) -> list[str]:
        return list(self._tracks)

    def is_track(self, path: str) -> bool:
        key = path_key(path)
        return bool(key) and key in self._track_keys

    def toggle_track(self, path: str) -> bool:
        """点一下收藏 / 再点一下取消，返回**点击之后**的状态（True = 已收藏）。"""
        key = path_key(path)
        if not key:
            return False
        if key in self._track_keys:
            self._track_keys.discard(key)
            self._tracks = [p for p in self._tracks if path_key(p) != key]
            return False
        self._track_keys.add(key)
        self._tracks.append(str(path))
        return True

    def remove_track(self, path: str) -> bool:
        """无条件取消收藏（删除 / 移出曲库时由程序自己调用），返回是否真的删了一条。"""
        key = path_key(path)
        if not key or key not in self._track_keys:
            return False
        self._track_keys.discard(key)
        self._tracks = [p for p in self._tracks if path_key(p) != key]
        return True

    def remove_tracks(self, paths) -> int:
        """一次性取消一批歌曲收藏，返回真正去掉的条数（T109，`save()` 由调用方做一次）。

        为什么要有批量版：设置里"目录移出清单"可能一次带走上千条收藏，逐条调
        `remove_track()` 既不必要（结果一样）又容易写成"每删一条就落一次盘"。
        """
        keys = {path_key(p) for p in paths}
        keys.discard("")
        if not keys:
            return 0
        before = len(self._tracks)
        self._track_keys -= keys
        self._tracks = [p for p in self._tracks if path_key(p) not in keys]
        return before - len(self._tracks)

    def rename_track(self, old: str, new: str) -> bool:
        """文件被我们移动了：把收藏里的旧路径换成新路径（顺序不变）。"""
        return self._rename(self._tracks, self._track_keys, old, new)

    def replace_tracks(self, paths) -> bool:
        """整份歌曲收藏换成 `paths`（去重保序，不落盘；维护窗口保存时用，图片收藏不动）。"""
        self._tracks = self._clean([str(p) for p in (paths or []) if str(p or "").strip()])
        self._track_keys = {path_key(p) for p in self._tracks}
        return True

    # ------------------------------------------------------------ 图片侧
    def image_paths(self) -> list[str]:
        return list(self._images)

    def is_image(self, path: str) -> bool:
        key = path_key(path)
        return bool(key) and key in self._image_keys

    def toggle_image(self, path: str) -> bool:
        key = path_key(path)
        if not key:
            return False
        if key in self._image_keys:
            self._image_keys.discard(key)
            self._images = [p for p in self._images if path_key(p) != key]
            return False
        self._image_keys.add(key)
        self._images.append(str(path))
        return True

    def remove_image(self, path: str) -> bool:
        key = path_key(path)
        if not key or key not in self._image_keys:
            return False
        self._image_keys.discard(key)
        self._images = [p for p in self._images if path_key(p) != key]
        return True

    def remove_images(self, paths) -> int:
        """一次性取消一批图片收藏，返回真正去掉的条数（同 `remove_tracks()`，T109）。"""
        keys = {path_key(p) for p in paths}
        keys.discard("")
        if not keys:
            return 0
        before = len(self._images)
        self._image_keys -= keys
        self._images = [p for p in self._images if path_key(p) not in keys]
        return before - len(self._images)

    def rename_image(self, old: str, new: str) -> bool:
        return self._rename(self._images, self._image_keys, old, new)

    # ------------------------------------------------------------ 内部
    @staticmethod
    def _rename(items: list[str], keys: set[str], old: str, new: str) -> bool:
        old_key, new_key = path_key(old), path_key(new)
        if not old_key or not new_key or old_key == new_key:
            return False
        if old_key not in keys:
            return False
        keys.discard(old_key)
        for i, path in enumerate(items):
            if path_key(path) == old_key:
                items[i] = str(new)
                break
        keys.add(new_key)
        return True


def paths_under(items, roots) -> list[str]:
    """`items` 里落在 `roots` 这些目录（含子目录）中的那些，顺序不变（纯函数，T109）。

    判据只有一份：`dirs.covers()` —— 和 `MainWindow._in_scope()` / `_in_library()`
    完全同源。**别再写一套 `startswith`**：`D:\\Music` 与 `D:\\Music2` 的前缀一样，
    用字符串前缀判断会把隔壁目录的收藏也数进去。

    `roots` 里有互相嵌套的条目也没关系：这里是逐个 item 判断"任意一个 root 盖住它吗"，
    同一条收藏永远不会被数两次。
    """
    roots = [str(r) for r in roots if str(r or "").strip()]
    if not roots:
        return []
    return [str(p) for p in items if any(covers(root, str(p)) for root in roots)]


def with_playlist_suffix(path: str, preferred: str = M3U_SUFFIX) -> str:
    """把用户在「另存为」里敲的名字整理成带播放清单后缀的路径（纯函数，可单测）。

    三条规矩（T89）：

    * 已经写成 `.m3u` / `.m3u8`（大小写不敏感）→ **原样保留**：用户自己选的后缀说了算，
      别把他特意敲的 `.m3u8` 改成 `.m3u`（写下去的编码也跟着这个后缀走，见 `write_m3u()`）；
    * **一点后缀都没有** → 补上 `preferred`（默认 `.m3u`）；
    * 敲了别的后缀（`.txt` 之类）→ 也原样保留：悄悄改名比"文件名叫什么"更让人意外，
      而且能不能播由内容决定，不由后缀决定。

    `preferred` 只认 `.m3u8`，其余一律当 `.m3u` —— 免得界面传来个空串补出个无名文件。
    """
    text = str(path or "").strip()
    if not text:
        return ""
    lower = text.lower()
    if lower.endswith(PLAYLIST_SUFFIXES):
        return text
    if os.path.splitext(lower)[1]:       # 用户敲了别的后缀：认他的
        return text
    suffix = M3U8_SUFFIX if str(preferred).lower() == M3U8_SUFFIX else M3U_SUFFIX
    return text + suffix


def write_m3u(path: str, entries) -> tuple[bool, str]:
    """把收藏的曲目写成一份播放清单，返回 `(成功, 错误原因)`。

    为什么白送这个功能：我们存的就是"一行一个绝对路径"，导出等于照抄一遍 ——
    用户在别的播放器（Windows「媒体播放器」/ VLC / foobar2000）里接着听自己的收藏，
    这是最省事的路。**注意**：清单里是**本机绝对路径**，换台机器 / 拷到手机上就
    一条也放不出来（T97），界面与文档里都不许承诺"手机能放"。
    格式用扩展 M3U（`#EXTINF:秒数,标题`），VLC / foobar2000 / Windows「媒体播放器」
    都认。

    **落盘编码由后缀决定**（T89）：`.m3u8` → UTF-8 无 BOM；其余（`.m3u`）→ UTF-8 带 BOM。
    原来这里只写 `.m3u8`、理由写的是"`.m3u` 按系统 ANSI 落盘会乱码" —— 那句话是错的：
    后缀不会决定编码，是我们自己 `open(..., encoding=…)` 决定的。中文乱码的真正原因是
    Windows「媒体播放器」在没有 BOM 时按系统 ANSI 猜编码，所以给 `.m3u` 加 BOM 就解决了，
    而 `.m3u8` 按惯例保持无 BOM（有些老播放器会把 BOM 当成第一行内容的一部分）。

    `entries` 是 `(路径, 标题, 秒数)` 的可迭代对象；标题 / 秒数缺了也能写
    （那一行只写路径），因为"能听"比"信息全"重要。
    """
    lines = ["#EXTM3U"]
    for entry in entries:
        if isinstance(entry, str):
            file_path, title, seconds = entry, "", 0
        else:
            file_path = str(entry[0] or "")
            title = str(entry[1] or "") if len(entry) > 1 else ""
            try:
                seconds = int(float(entry[2])) if len(entry) > 2 else 0
            except (TypeError, ValueError):
                seconds = 0
        if not file_path:
            continue
        if title or seconds:
            lines.append(f"#EXTINF:{max(0, seconds)},{title}")
        lines.append(file_path)
    try:
        # 后缀决定编码（T89）：`.m3u8` 无 BOM、`.m3u` 带 BOM，见函数说明。
        encoding = "utf-8" if str(path).lower().endswith(M3U8_SUFFIX) else "utf-8-sig"
        with open(path, "w", encoding=encoding, newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")
    except OSError as exc:
        return False, (exc.strerror or str(exc))
    return True, ""
