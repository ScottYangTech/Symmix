"""把文件移动到另一个目录（播放列表「移动文件」按钮的底层实现）。

设计原则：
* 只做“移动”，**绝不覆盖**目标目录里已有的同名文件；
* 任何一步失败，原文件都必须原封不动（先算好目标路径，确认没问题再动手）；
* 这里不碰界面、不读配置，纯 IO + 结果对象，方便单元测试。
* **附属文件跟着走**：同名 `.lrc` 歌词、同名封面图、`cover.jpg`/`folder.jpg`
  这类约定名封面和这首歌是"一套东西"，只搬音频等于把歌词留在旧目录
  （用户分目录整理时最常抱怨的就是这个）。附属文件搬不动**不算移动失败** ——
  音频已经在目标目录里了，回滚反而更糟；搬不动的记进 `skipped` 由界面如实说明。
"""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field

# 跟着音频一起搬的附属文件：歌词（任意大小写的 .lrc）+ 封面图
LRC_EXT = ".lrc"
COVER_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
# 约定俗成的封面文件名（不含扩展名）：mp3 目录里几乎都用这几个
COVER_NAMES = ("cover", "folder", "front", "album", "albumart", "artwork")


@dataclass
class MoveResult:
    """一次移动的结果。ok=False 时 error 是可以直接给用户看的原因。"""

    ok: bool
    new_path: str = ""
    error: str = ""
    # 一起搬过去的附属文件（**新**路径，给界面拼回执用）
    companions: list[str] = field(default_factory=list)
    # 想搬、但没搬成的附属文件（原路径）：目标已有同名文件 / 被别的程序占着。
    # 音频本身已经搬成功了，这里只是"这几个还留在原目录"。
    skipped: list[str] = field(default_factory=list)


def companion_files(path: str) -> list[str]:
    """和这首音频"配套"的附属文件（绝对路径）——同目录的歌词与封面。

    判定规则（刻意保守，宁可少搬也不错搬别人的东西）：
    1. **同名**歌词：`song.mp3` → `song.lrc` / `song.LRC`；
    2. **同名**封面图：`song.mp3` → `song.jpg` / `song.png` …；
    3. **约定名**封面：`cover.jpg` / `folder.jpg` / `front.png` / `albumart.jpg` …
       （每个名字只取一张，按文件名排序取第一张）。

    不碰的东西：别人的 `.lrc`（主名不同）、`.txt`/`.cue`/`.log`（不是这套文件的一部分）、
    目标目录里的任何文件。目录读不了（拔盘 / 权限）时返回空列表，绝不抛异常 ——
    这一步只是"顺手多搬几个"，不能因为它把整次移动搞崩。
    """
    full = os.path.abspath(path)
    folder = os.path.dirname(full) or "."
    stem = os.path.splitext(os.path.basename(full))[0].lower()
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []

    picked: list[str] = []
    seen: set[str] = set()

    def add(name: str) -> None:
        target = os.path.join(folder, name)
        key = os.path.normcase(target)
        if key in seen or not os.path.isfile(target):
            return
        seen.add(key)
        picked.append(target)

    for name in names:
        base, ext = os.path.splitext(name)
        if ext.lower() == LRC_EXT and base.lower() == stem:
            add(name)
    for name in names:
        base, ext = os.path.splitext(name)
        if ext.lower() in COVER_EXTS and base.lower() == stem:
            add(name)
    for wanted in COVER_NAMES:
        for name in names:
            base, ext = os.path.splitext(name)
            if ext.lower() in COVER_EXTS and base.lower() == wanted:
                add(name)
                break          # 同一个约定名只要一张（同名排序后取第一张）
    return picked


def _move_companions(path: str, dest_dir: str) -> tuple[list[str], list[str]]:
    """把 `path` 的附属文件搬到 `dest_dir`。返回 (搬过去的, 没搬成的)，都是路径列表。"""
    moved: list[str] = []
    skipped: list[str] = []
    for src in companion_files(path):
        target = os.path.join(dest_dir, os.path.basename(src))
        if os.path.normcase(os.path.abspath(target)) == os.path.normcase(os.path.abspath(src)):
            continue                       # 同一个文件（大小写不同的同一路径）
        if os.path.exists(target):
            skipped.append(src)            # 目标已有同名文件：绝不覆盖
            continue
        try:
            shutil.move(src, target)
        except (OSError, shutil.Error):
            skipped.append(src)
            continue
        moved.append(target)
    return moved, skipped


def plan_target(path: str, dest_dir: str) -> tuple[str, str]:
    """算出移动后的目标路径。返回 (new_path, error)，error 非空表示不能移。"""
    src = os.path.normpath(os.path.abspath(path))
    dest = os.path.normpath(os.path.abspath(dest_dir))
    if not os.path.isfile(src):
        return "", f"源文件已经不在硬盘上：{os.path.basename(src) or src}"
    if not os.path.isdir(dest):
        return "", f"目标目录不存在：{dest}"
    if os.path.normcase(os.path.dirname(src)) == os.path.normcase(dest):
        return "", "这个文件已经在目标目录里了。"
    new_path = os.path.join(dest, os.path.basename(src))
    if os.path.normcase(new_path) == os.path.normcase(src):
        return "", "这个文件已经在目标目录里了。"
    if os.path.exists(new_path):
        return "", f"目标目录里已经有同名文件：{os.path.basename(src)}"
    return new_path, ""


def move_file(path: str, dest_dir: str) -> MoveResult:
    """把 path 移到 dest_dir 下（保持文件名），成功后返回新的完整路径。

    音频搬成功后**顺手把附属文件（歌词 / 封面）也搬过去**：它们和这首歌是一套。
    附属文件搬不动（目标已有同名 / 被占用）只记进 `skipped`，整次移动仍然算成功 ——
    音频已经在目标目录里了，为了一个 `.lrc` 把音频再搬回来只会更乱。
    """
    new_path, error = plan_target(path, dest_dir)
    if error:
        return MoveResult(False, error=error)
    try:
        shutil.move(path, new_path)
    except (OSError, shutil.Error) as exc:
        reason = getattr(exc, "strerror", None) or str(exc) or "未知错误"
        return MoveResult(False, error=reason)
    if not os.path.isfile(new_path):
        return MoveResult(False, error=f"移动后找不到文件：{new_path}")
    moved, skipped = _move_companions(path, dest_dir)
    return MoveResult(True, new_path=new_path, companions=moved, skipped=skipped)
