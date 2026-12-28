"""标签读取：ID3 声明 latin-1、实际写 GBK 字节的乱码修复（T21）。

真实案例（本机 25:06 的那首）：`D:\\...\\示例艺术家-示例标题A.mp3`
文件名是正常中文，但 ID3v2.3 的 TIT2/TPE1 帧 encoding=0（=ISO-8859-1），
里面装的却是 GBK 字节，于是界面上显示成 `Ê¾Àý±êÌâA - Ê¾Àý¸±±êÌâ ...`。
"""
import json
import os
import sys
import tempfile

import numpy as np
import soundfile as sf
from mutagen.id3 import ID3, TALB, TCON, TDRC, TIT2, TPE1

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix.library import TagCache, build_tracks  # noqa: E402
from symmix.tags import looks_garbled, read_tags, repair_mojibake  # noqa: E402


def mojibake(text: str, encoding: str = "gbk") -> str:
    """造出“声明 latin-1、实际是 GBK/UTF-8 字节”的那种乱码字符串。"""
    return text.encode(encoding).decode("latin-1")


def make_mp3(path: str, title: str, artist: str) -> None:
    """写一个能被 mutagen 认出来的最小 MP3（若干静音帧 + ID3v2.3 标签）。"""
    frame = b"\xff\xfb\x90\x64" + b"\x00" * 413      # MPEG1 Layer3 128kbps 44.1kHz
    with open(path, "wb") as fh:
        fh.write(frame * 40)
    tags = ID3()
    tags.add(TIT2(encoding=0, text=[title]))         # 0 = ISO-8859-1（声明与实际不符）
    tags.add(TPE1(encoding=0, text=[artist]))
    tags.save(path)


def test_repair_mojibake_fixes_gbk_title_and_artist():
    assert repair_mojibake(mojibake("示例标题A - 示例副标题")) == "示例标题A - 示例副标题"
    assert repair_mojibake(mojibake("示例艺术家")) == "示例艺术家"


def test_repair_mojibake_fixes_utf8_bytes_declared_as_latin1():
    """另一种常见情况：标签其实写成 UTF-8，但编码字节仍是 0。"""
    assert repair_mojibake(mojibake("示例标题B", encoding="utf-8")) == "示例标题B"


def test_repair_mojibake_keeps_normal_text():
    for text in ("", "Hello", "Café del Mar", "Björk", "Mötley Crüe", "Ångström",
                 "Ñandú", "示例标题A", "示例外文标题"):
        assert repair_mojibake(text) == text, text


def test_repair_mojibake_handles_mixed_number_latin_chinese_title():
    """真实案例：「005.Artist E - 示例标题」——汉字占比很低，也必须能修。"""
    assert repair_mojibake(mojibake("005.Artist E - 示例标题")) == "005.Artist E - 示例标题"
    assert repair_mojibake(mojibake("117.Artist F - 示例标题")) == "117.Artist F - 示例标题"


def test_read_tags_repairs_gbk_id3_frame():
    path = os.path.join(tempfile.mkdtemp(), "song.mp3")
    make_mp3(path, mojibake("示例标题A - 示例副标题"), mojibake("示例艺术家"))
    info = read_tags(path)
    assert info["title"] == "示例标题A - 示例副标题"
    assert info["artist"] == "示例艺术家"
    assert info["duration"] > 0


def make_tagged_mp3(path: str, *, title: str, artist: str, album: str,
                    genre: str, date: str = "") -> None:
    """写一个带标题 / 艺术家 / 唱片集 / 流派 / 年份的最小 MP3（T136）。"""
    frame = b"\xff\xfb\x90\x64" + b"\x00" * 413
    with open(path, "wb") as fh:
        fh.write(frame * 40)
    tags = ID3()
    tags.add(TIT2(encoding=3, text=[title]))
    tags.add(TPE1(encoding=3, text=[artist]))
    tags.add(TALB(encoding=3, text=[album]))
    tags.add(TCON(encoding=3, text=[genre]))
    if date:
        tags.add(TDRC(encoding=3, text=[date]))
    tags.save(path)


def test_read_tags_reads_album_genre_and_year_and_cache_keeps_them():
    """T136：唱片集 / 流派 / 年份要读出来进 Track 与 cache.json；老缓存自动重读一次。"""
    root = tempfile.mkdtemp()
    path = os.path.join(root, "song.mp3")
    make_tagged_mp3(
        path, title="歌曲D", artist="人物F", album="歌曲J",
        genre="Blues", date="2004-01-01",
    )
    info = read_tags(path)
    assert info["album"] == "歌曲J"
    assert info["genre"] == "Blues"
    assert info["year"] == "2004"

    # 老版本写下的缓存没有 schema / 唱片集字段：必须当未命中重读，而不是继续返回空专辑
    cache_path = os.path.join(root, "cache.json")
    stat = os.stat(path)
    with open(cache_path, "w", encoding="utf-8") as fh:
        json.dump({path: {
            "mtime": stat.st_mtime, "size": stat.st_size,
            "title": "旧标题", "artist": "旧歌手", "duration": 1.0,
        }}, fh, ensure_ascii=False)
    tracks = build_tracks([path], TagCache(cache_path))
    assert tracks[0].title == "歌曲D"
    assert tracks[0].album == "歌曲J"
    assert tracks[0].genre == "Blues"
    assert tracks[0].year == "2004"
    fresh = TagCache(cache_path)
    assert fresh.data[path]["album"] == "歌曲J"
    assert fresh.data[path]["genre"] == "Blues"
    assert fresh.data[path]["year"] == "2004"


def test_read_tags_falls_back_to_filename_when_tag_missing():
    path = os.path.join(tempfile.mkdtemp(), "中文文件名.mp3")
    frame = b"\xff\xfb\x90\x64" + b"\x00" * 413
    with open(path, "wb") as fh:
        fh.write(frame * 40)
    assert read_tags(path)["title"] == "中文文件名"


def test_old_cache_titles_are_repaired_and_saved_back():
    """老版本已经把乱码写进 cache.json 了：重扫时不能因为 mtime 相同就继续显示乱码。"""
    root = tempfile.mkdtemp()
    music = os.path.join(root, "m")
    os.makedirs(music)
    wav = os.path.join(music, "x.wav")
    sf.write(wav, np.zeros((2205, 2), dtype="float32"), 22050)

    cache_path = os.path.join(root, "cache.json")
    cache = TagCache(cache_path)
    cache.put(wav, os.stat(wav), {
        "title": mojibake("示例标题A"), "artist": mojibake("示例艺术家"), "duration": 0.1,
    })
    cache._dirty = True
    cache.save()                                    # 模拟“当年写下的乱码缓存”

    tracks = build_tracks([wav], TagCache(cache_path))
    assert tracks[0].title == "示例标题A"
    assert tracks[0].artist == "示例艺术家"

    fresh = TagCache(cache_path)                    # 修好之后要顺手写回磁盘
    assert fresh.data[wav]["title"] == "示例标题A"
    assert fresh.data[wav]["artist"] == "示例艺术家"


def test_looks_garbled_flags_broken_wma_titles_and_keeps_real_titles():
    """T171：转存工具写进 WMA 的坏标签要认出来，真实的其他文字歌名不能误伤。

    用户实测 `てすと歌手-てすと歌名乙.wma` 的标题是 `֥Щ`ɣinstrumental`（希伯来 +
    西里尔 + 英文残片），界面就显示成「乱码 + instrumental」；同一批转存文件里还有
    `ӭ`、`Ч`、`ө֮`、`11 ףգ`、`ѻ- Ԥı(2012 DJQQ Club M`。原字节已经丢了，修不回来，
    只能当「没有标签」退回文件名 —— 但真俄文 / 希腊文 / 日文 / 中文歌名一个都不能动。
    """
    for bad in ("֥Щ`ɣinstrumental", "֥Щ`", "ӭ", "Ч", "ө֮", "ֽ ku", "11 ףգ",
                "ѻ- Ԥı(2012 DJQQ Club M"):
        assert looks_garbled(bad), bad
    for good in ("", " ", "Hello", "Café del Mar", "Björk", "Mötley Crüe",
                 "てすと歌手-てすと歌名乙", "てすと歌名乙", "示例歌名丙", "歌曲D",
                 "Кино", "Кино - Спокойная ночь", "Ελλάδα", "てすと歌名", "한국 노래",
                 "DJ Клуб", "-", "12345"):
        assert not looks_garbled(good), good


def test_read_tags_falls_back_to_filename_when_title_is_garbled():
    """T171：标题是坏字节残片时 `read_tags()` 直接返回文件名主干。

    以前只在「标题为空」时兜底，带英文残片的坏标题（`instrumental`）不算空，于是一路
    显示到标题栏和播放列表里；现在坏标题也当「没有标签」。
    """
    root = tempfile.mkdtemp()
    path = os.path.join(root, "てすと歌手-てすと歌名乙.mp3")
    make_tagged_mp3(path, title="֥Щ`ɣinstrumental", artist="", album="", genre="")
    info = read_tags(path)
    assert info["title"] == "てすと歌手-てすと歌名乙"
    assert info["artist"] == ""


def test_old_cache_garbled_title_is_cleared_and_falls_back_to_filename():
    """T171：老缓存里已经存了坏标题时，重扫要把它清掉并退回文件名（不用手动删 cache.json）。"""
    root = tempfile.mkdtemp()
    music = os.path.join(root, "m")
    os.makedirs(music)
    wav = os.path.join(music, "てすと歌手-てすと歌名乙.wav")
    sf.write(wav, np.zeros((2205, 2), dtype="float32"), 22050)

    cache_path = os.path.join(root, "cache.json")
    cache = TagCache(cache_path)
    cache.put(wav, os.stat(wav), {
        "title": "֥Щ`ɣinstrumental", "artist": "", "duration": 0.1,
    })
    cache._dirty = True
    cache.save()                                    # 模拟"当年写下的乱码缓存"

    tracks = build_tracks([wav], TagCache(cache_path))
    assert tracks[0].title == "てすと歌手-てすと歌名乙"

    fresh = TagCache(cache_path)                    # 清掉之后要顺手写回磁盘
    assert fresh.data[wav]["title"] == ""
