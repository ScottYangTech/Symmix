"""「移动文件」带上附属文件（歌词 / 封面）的测试。

覆盖的需求：
* `song.mp3` 搬走时，同名的 `song.lrc` / `song.jpg` 和约定名封面（`cover.jpg`、
  `folder.jpg`、`front.png` …）一起搬过去；
* **不搬别人的东西**：主名不同的 `.lrc`、`readme.txt`、别的封面一概不动；
* 目标目录里已经有同名文件 -> 那一个留在原处、记进 `skipped`，**绝不覆盖**；
* 附属文件搬不动**不算移动失败**：音频已经在目标目录里了，回滚只会更糟；
* 没有附属文件时两个列表都是空的（界面据此不写多余的说明）。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix import mover  # noqa: E402


def touch(path: str) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(b"x")
    return path


def make_song(folder: str, name: str = "song.mp3") -> str:
    """造一首"歌"：只要是个文件就行（mover 只看路径和 isfile）。"""
    return touch(os.path.join(folder, name))


# --------------------------------------------------------------- 挑哪些文件
def test_companions_pick_same_name_lyric_and_cover(tmp_path):
    """同名歌词（大小写不一样也认）和同名封面都算"这一套"。

    注意：Windows 文件系统大小写不敏感，`SONG.LRC` 和 `song.lrc` 是同一个文件，
    所以这里只造一份、靠**大写主名 + 大写扩展名**验证比对确实是"忽略大小写"的。
    """
    src = str(tmp_path / "src")
    song = make_song(src)                    # song.mp3
    lyric = touch(os.path.join(src, "Song.LRC"))
    cover = touch(os.path.join(src, "SONG.JPG"))

    picked = [os.path.basename(p) for p in mover.companion_files(song)]
    assert picked == ["Song.LRC", "SONG.JPG"], \
        "同名歌词与同名封面都要（比较时忽略大小写），先歌词后封面"
    for path in (lyric, cover):
        assert os.path.isfile(path), "挑文件绝不能把原文件弄丢"


def test_companions_pick_conventional_cover_names(tmp_path):
    """`cover` / `folder` / `front` … 这类约定名封面：每个名字只取一张。"""
    src = str(tmp_path / "src")
    song = make_song(src)
    touch(os.path.join(src, "cover.jpg"))
    touch(os.path.join(src, "cover.png"))      # 同一个名字只取排序第一张
    touch(os.path.join(src, "Folder.JPEG"))
    touch(os.path.join(src, "front.bmp"))

    picked = [os.path.basename(p) for p in mover.companion_files(song)]
    assert picked == ["cover.jpg", "Folder.JPEG", "front.bmp"], picked


def test_companions_ignore_other_files(tmp_path):
    """别人的歌词 / 说明文件 / 另一种图一概不搬 —— 宁可少搬，不错搬。"""
    src = str(tmp_path / "src")
    song = make_song(src)
    touch(os.path.join(src, "other.lrc"))
    touch(os.path.join(src, "readme.txt"))
    touch(os.path.join(src, "song.txt"))       # 同名但不是歌词 / 封面
    touch(os.path.join(src, "song.cue"))       # cue 不算这套
    touch(os.path.join(src, "back.jpg"))       # 不是约定名

    assert mover.companion_files(song) == []


def test_companions_of_a_bare_song_is_empty(tmp_path):
    """单独一个音频文件：两个列表都空，界面不用多说一个字。"""
    src = str(tmp_path / "src")
    song = make_song(src)
    dest = str(tmp_path / "dest")
    os.makedirs(dest)

    assert mover.companion_files(song) == []
    result = mover.move_file(song, dest)
    assert result.ok and result.companions == [] and result.skipped == []


def test_companion_files_survive_an_unreadable_folder(tmp_path, monkeypatch):
    """目录读不了（拔盘 / 权限）时返回空列表，绝不抛异常把整次移动搞崩。"""
    song = make_song(str(tmp_path / "src"))

    def boom(_path):
        raise OSError("disk gone")

    monkeypatch.setattr(mover.os, "listdir", boom)
    assert mover.companion_files(song) == []


# --------------------------------------------------------------- 一起搬
def test_move_carries_companions_along(tmp_path):
    """搬音频时歌词和封面一起走，`companions` 里是**新**路径。"""
    src = str(tmp_path / "src")
    dest = str(tmp_path / "dest")
    os.makedirs(dest)
    song = make_song(src)
    touch(os.path.join(src, "song.lrc"))
    touch(os.path.join(src, "cover.jpg"))

    result = mover.move_file(song, dest)
    assert result.ok, result.error
    assert os.path.isfile(os.path.join(dest, "song.mp3"))
    for name in ("song.lrc", "cover.jpg"):
        assert os.path.isfile(os.path.join(dest, name)), f"{name} 没跟着走"
        assert not os.path.exists(os.path.join(src, name)), f"{name} 还留在原目录"
    assert sorted(os.path.basename(p) for p in result.companions) == ["cover.jpg", "song.lrc"]
    assert all(os.path.dirname(p) == dest for p in result.companions), "回执里要写新路径"
    assert result.skipped == []


def test_companion_never_overwrites_an_existing_file(tmp_path):
    """目标目录已有同名歌词：那一个留在原处并记进 `skipped`，音频照样搬成功。

    为什么不整体失败：音频已经在目标目录里了，为了一个 `.lrc` 把音频再搬回来
    只会让用户看到"点了移动，结果两处都乱"。
    """
    src = str(tmp_path / "src")
    dest = str(tmp_path / "dest")
    song = make_song(src)
    touch(os.path.join(src, "song.lrc"))
    existing = touch(os.path.join(dest, "song.lrc"))
    with open(existing, "wb") as fh:
        fh.write(b"target-version")

    result = mover.move_file(song, dest)
    assert result.ok, result.error
    assert os.path.isfile(os.path.join(dest, "song.mp3"))
    assert result.skipped == [os.path.join(src, "song.lrc")]
    assert os.path.isfile(os.path.join(src, "song.lrc")), "没搬成的必须留在原目录"
    with open(existing, "rb") as fh:
        assert fh.read() == b"target-version", "绝不能覆盖目标目录里已有的文件"


def test_failed_audio_move_touches_no_companion(tmp_path):
    """音频因为目标里已有同名文件而失败时，附属文件一个都不许动。"""
    src = str(tmp_path / "src")
    dest = str(tmp_path / "dest")
    song = make_song(src)
    lrc = touch(os.path.join(src, "song.lrc"))
    touch(os.path.join(dest, "song.mp3"))

    result = mover.move_file(song, dest)
    assert not result.ok
    assert result.companions == [] and result.skipped == []
    assert os.path.isfile(song) and os.path.isfile(lrc), "失败路径必须原封不动"
