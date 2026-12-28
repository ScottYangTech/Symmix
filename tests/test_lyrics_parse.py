"""歌词解析与镜像路径的回归测试（纯领域层，不需要 Qt）。

在防什么：

1. **时间轴**是歌词功能的命根子：多标签展开、`[offset:]` 方向搞反、
   冒号当小数点当小数点的老文件，错一处就是"每句都提前/延后几秒"，
   而这种错在界面上看起来只是"歌词对不上"，很难让人怀疑到解析器；
2. **中文编码**：GBK 存量歌词必须能读（`decode_bytes` 的顺序就是为它定的）；
3. **镜像路径**必须真的能在 Windows 上创建出来（非法字符 / 保留设备名 /
   超长路径），否则表现是"有的歌能存歌词、有的存不进去"。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

from symmix import lyrics  # noqa: E402
from symmix.lyrics import Lyrics, LyricLine  # noqa: E402


def test_parse_lrc_basic_timeline_sorted():
    text = "[00:12.50]第二句\n[00:01.00]第一句\n[01:02]第三句\n"
    parsed = lyrics.parse_lrc(text)
    assert parsed.timed is True
    assert [ln.text for ln in parsed.lines] == ["第一句", "第二句", "第三句"]
    assert parsed.lines[0].time == pytest.approx(1.0)
    assert parsed.lines[1].time == pytest.approx(12.5)
    assert parsed.lines[2].time == pytest.approx(62.0)


def test_parse_lrc_expands_multiple_tags_and_strips_word_tags():
    text = "[00:10.00][00:20.00]<00:10.00>副歌<00:11.00>重复\n"
    parsed = lyrics.parse_lrc(text)
    assert [ln.text for ln in parsed.lines] == ["副歌重复", "副歌重复"]
    assert [ln.time for ln in parsed.lines] == [pytest.approx(10.0), pytest.approx(20.0)]


def test_parse_lrc_offset_positive_moves_lyrics_earlier():
    text = "[offset:+500]\n[00:10.00]一句\n"
    parsed = lyrics.parse_lrc(text)
    assert parsed.lines[0].time == pytest.approx(9.5)

    text = "[offset:-500]\n[00:10.00]一句\n"
    assert lyrics.parse_lrc(text).lines[0].time == pytest.approx(10.5)


def test_parse_lrc_offset_never_goes_negative():
    parsed = lyrics.parse_lrc("[offset:+9000]\n[00:02.00]一句\n")
    assert parsed.lines[0].time == 0.0


def test_parse_lrc_keeps_metadata_out_of_lines():
    parsed = lyrics.parse_lrc("[ti:歌曲H]\n[ar:人物N]\n[00:01.00]示例歌词\n")
    assert parsed.meta == {"ti": "歌曲H", "ar": "人物N"}
    assert [ln.text for ln in parsed.lines] == ["示例歌词"]


def test_parse_lrc_accepts_colon_fraction_and_long_minutes():
    parsed = lyrics.parse_lrc("[123:04:50]很长的一首\n")
    assert parsed.lines[0].time == pytest.approx(123 * 60 + 4.5)


def test_parse_lrc_without_timestamps_is_still_lyrics():
    """.lrc 后缀不代表一定有轴：整段当静态歌词，绝不能判定"没有歌词"。"""
    parsed = lyrics.parse_lrc("第一行\n第二行\n")
    assert parsed.timed is False
    assert [ln.text for ln in parsed.lines] == ["第一行", "第二行"]
    assert parsed.line_at(999) == 0


def test_parse_srt_reads_start_time_and_joins_rows():
    text = (
        "1\n00:00:01,200 --> 00:00:03,000\n<i>第一句</i>\n\n"
        "2\n00:01:02,500 --> 00:01:05,000\n第二句\n换行也算同一句\n"
    )
    parsed = lyrics.parse_srt(text)
    assert [ln.text for ln in parsed.lines] == ["第一句", "第二句 换行也算同一句"]
    assert parsed.lines[0].time == pytest.approx(1.2)
    assert parsed.lines[1].time == pytest.approx(62.5)


def test_parse_auto_detects_the_three_formats():
    assert lyrics.parse_auto("[00:01.00]x").timed is True
    assert lyrics.parse_auto("1\n00:00:01,000 --> 00:00:02,000\ny").timed is True
    plain = lyrics.parse_auto("就是一段话\n")
    assert plain.timed is False and len(plain.lines) == 1


def test_line_at_boundaries():
    parsed = lyrics.parse_lrc("[00:10.00]a\n[00:20.00]b\n[00:30.00]c\n")
    assert parsed.line_at(0) == -1          # 前奏：还没有该亮的行
    assert parsed.line_at(10.0) == 0        # 正好等于时间点：那一行就是当前行
    assert parsed.line_at(19.99) == 0
    assert parsed.line_at(20.0) == 1
    assert parsed.line_at(9999) == 2
    assert parsed.text_at(25) == "b"
    assert Lyrics().line_at(1) == -1        # 空歌词不许炸


def test_empty_lyrics_and_plain_text():
    assert Lyrics().empty is True
    parsed = lyrics.parse_plain("a\n\nb\n")
    assert [ln.text for ln in parsed.lines] == ["a", "b"]
    assert parsed.plain_text() == "a\nb"
    assert parsed.empty is False


@pytest.mark.parametrize(
    "raw, expect",
    [
        ("示例歌词".encode("utf-8"), "示例歌词"),
        (b"\xef\xbb\xbf" + "示例歌词".encode("utf-8"), "示例歌词"),
        ("示例歌词".encode("gb18030"), "示例歌词"),
        ("示例歌词".encode("utf-16"), "示例歌词"),
    ],
)
def test_decode_bytes_handles_cjk_encodings(raw, expect):
    """GBK 存量歌词必须能读：UTF-8 严格解码失败后必须落到 GB18030。"""
    assert lyrics.decode_bytes(raw) == expect


def test_read_text_normalizes_newlines(tmp_path):
    path = tmp_path / "a.lrc"
    path.write_bytes(b"[00:01.00]a\r\n[00:02.00]b\r")
    assert lyrics.read_text(str(path)) == "[00:01.00]a\n[00:02.00]b\n"


def test_read_text_missing_file_returns_empty(tmp_path):
    assert lyrics.read_text(str(tmp_path / "nope.lrc")) == ""


def test_to_lrc_roundtrip():
    original = lyrics.parse_lrc("[00:03.30]一句\n[61:00.00]两句\n", source="generated")
    text = lyrics.to_lrc(original, title="歌", artist="人")
    assert text.startswith("[ti:歌]\n[ar:人]\n[by:Symmix]\n")
    again = lyrics.parse_lrc(text)
    assert [ln.text for ln in again.lines] == ["一句", "两句"]
    assert [round(ln.time, 2) for ln in again.lines] == [3.3, 3660.0]


def test_to_lrc_of_untimed_lyrics_is_plain_body():
    text = lyrics.to_lrc(lyrics.parse_plain("甲\n乙\n"), by="")
    assert text == "甲\n乙\n"


@pytest.mark.skipif(os.name != "nt", reason="盘符 / UNC 是 Windows 口径")
def test_mirror_rel_path_keeps_directory_under_drive_folder():
    rel = lyrics.mirror_rel_path(r"D:\Music\人物N\歌曲H.flac")
    assert rel == "music/D/Music/人物N/歌曲H.lrc"


@pytest.mark.skipif(os.name != "nt", reason="盘符 / UNC 是 Windows 口径")
def test_mirror_rel_path_cleans_illegal_segments():
    rel = lyrics.mirror_rel_path(r"D:\Music\a<b>c|d?\e*.mp3")
    assert "<" not in rel and ">" not in rel and "|" not in rel and "?" not in rel and "*" not in rel
    assert rel == "music/D/Music/abcd/e.lrc"


@pytest.mark.skipif(os.name != "nt", reason="盘符 / UNC 是 Windows 口径")
def test_mirror_rel_path_suffixes_reserved_device_names():
    """`CON.lrc` 在 Windows 上根本创建不出来：必须追加下划线。"""
    assert lyrics.mirror_rel_path(r"D:\Music\CON.mp3").endswith("/CON_.lrc")
    assert lyrics.mirror_rel_path(r"D:\Music\com1.mp3").endswith("/com1_.lrc")


@pytest.mark.skipif(os.name != "nt", reason="盘符 / UNC 是 Windows 口径")
def test_mirror_rel_path_puts_unc_under_special_folder():
    rel = lyrics.mirror_rel_path(r"\\NAS\share\Music\a.mp3")
    assert rel == "music/_unc/NAS/share/Music/a.lrc"


@pytest.mark.skipif(os.name != "nt", reason="盘符 / UNC 是 Windows 口径")
def test_mirror_path_falls_back_to_long_folder(tmp_path):
    """超长路径必须落到 `_long/<hash>.lrc`，否则 Windows 上 open() 直接失败。"""
    deep = "\\".join(["一层很长的目录名字"] * 20)
    audio = "D:\\" + deep + "\\一首歌.mp3"
    path = lyrics.mirror_path(str(tmp_path), audio)
    assert os.path.dirname(path) == os.path.join(str(tmp_path), "_long")
    name = os.path.basename(path)
    assert name.endswith(".lrc") and len(name) == 16 + 4

    # 同一首歌算两次必须得到同一个名字（对照表靠它反查）
    assert lyrics.mirror_path(str(tmp_path), audio) == path


@pytest.mark.skipif(os.name != "nt", reason="盘符 / UNC 是 Windows 口径")
def test_mirror_path_normal_case_joins_under_root(tmp_path):
    path = lyrics.mirror_path(str(tmp_path), r"D:\Music\a.mp3")
    assert path == os.path.join(str(tmp_path), "music", "D", "Music", "a.lrc")


def test_find_sidecar_prefers_lrc_then_srt_then_txt(tmp_path):
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"x")
    assert lyrics.find_sidecar(str(audio)) == ""
    (tmp_path / "song.txt").write_text("词", encoding="utf-8")
    (tmp_path / "song.srt").write_text("1\n00:00:01,000 --> 00:00:02,000\n词\n", encoding="utf-8")
    (tmp_path / "song.lrc").write_text("[00:01.00]词\n", encoding="utf-8")
    assert lyrics.find_sidecar(str(audio)) == str(tmp_path / "song.lrc")
    assert len(lyrics.find_sidecars(str(audio))) == 3


def test_find_sidecar_is_case_insensitive(tmp_path):
    """`SONG.LRC` 也要认：用户重命名时不会注意后缀大小写。"""
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"x")
    upper = tmp_path / "SONG.LRC"
    upper.write_text("[00:01.00]词\n", encoding="utf-8")
    found = lyrics.find_sidecar(str(audio))
    # Windows 的文件系统本身不区分大小写：返回的可能是用户请求的写法，
    # 关键是**找得到**、而且就是那一个文件（macOS / Linux 上则必须靠列目录比对）
    assert os.path.normcase(found) == os.path.normcase(str(upper))
    assert os.path.isfile(found)


def test_normalized_name_drops_brackets_and_case():
    assert lyrics.normalized_name("歌曲H (Live版)") == lyrics.normalized_name("歌曲H")
    assert lyrics.normalized_name("ABC - 123") == "abc123"
    assert lyrics.normalized_name("　全角　空格") == "全角空格"


def test_track_keys_offer_artist_title_variants():
    keys = lyrics.track_keys("歌曲H", "人物N", path=r"D:\m\歌曲H - 人物N.mp3")
    assert "人物n歌曲h" in keys
    assert "歌曲h人物n" in keys
    assert "歌曲h" in keys
    # 不允许空键（艺术家 / 歌名缺一个时不能把空格当键）
    assert "" not in lyrics.track_keys("", "", path="")

# ---------------------------------------------------------------- 内嵌歌词（T120）
def test_repair_mojibake_recovers_gbk_text_declared_as_latin1():
    """酷我 / 千千静听时代的 ID3 把 GBK 写成 Latin-1：读出来是乱码，必须能修回来。"""
    real = "[00:01.00]示例歌词第四句\n[00:03.00]示例歌词五\n"
    broken = real.encode("gb18030").decode("latin-1")
    assert lyrics.repair_mojibake(broken) == real
    # 真正是英文 / Latin-1 的文本一个字都不动（别把正常标签改坏）
    assert lyrics.repair_mojibake("Hello, café") == "Hello, café"


def test_read_embedded_uses_a_timed_text_frame(tmp_path, monkeypatch):
    """`TEXT` 帧里装着整份 LRC（酷我常见）时直接用它，而不是白跑一遍识别（T120）。

    只在**带时间轴**时才认：`TEXT` 的本来含义是"作词者"，一个作者名不许当歌词。
    """
    import sys
    import types

    real = "[ti:歌曲C]\n[00:00.87]歌曲C - 人物K&人物L\n[00:29.12]示例歌词第四句\n"

    class _Frame:
        def __init__(self, text):
            self.text = text

    class _Audio:
        tags = {"TEXT": _Frame([real.encode("gb18030").decode("latin-1")])}

    fake = types.SimpleNamespace(File=lambda _path: _Audio())
    monkeypatch.setitem(sys.modules, "mutagen", fake)
    path = tmp_path / "song.mp3"
    path.write_bytes(b"ID3" + b"0" * 32)

    parsed = lyrics.read_embedded(str(path))
    assert parsed is not None and parsed.timed is True
    assert [line.text for line in parsed.lines] == ["歌曲C - 人物K&人物L", "示例歌词第四句"]
    assert parsed.lines[1].time == pytest.approx(29.12)

    # 只有作者名、没有时间轴：不是歌词
    _Audio.tags = {"TEXT": _Frame(["人物K"])}
    assert lyrics.read_embedded(str(path)) is None


def test_read_embedded_uslt_with_timestamps_is_parsed_as_timed_lrc(tmp_path, monkeypatch):
    """USLT 里装着整份 LRC（部分中文 MP3 的常见写法）时必须保留时间轴（T122 续）。

    原来的 USLT 分支一律 `timed=False`：歌词卡片停在原地、编辑窗口的时间点全是空白，
    用户看到的就是“歌词内容对了、但时间轴没进来”。
    """
    import sys
    import types

    real = (
        "[ti:歌曲V]\n[ar:示例艺术家]\n[al:示例专辑]\n"
        "[00:02.00]歌曲V\n[00:05.00]演唱：示例艺术家\n[00:08.00]\n"
        "[00:10.24]示例歌词第一句\n[00:16.45]示例歌词第二句\n"
    )

    class _Frame:
        def __init__(self, text):
            self.text = text

    class _Audio:
        tags = {"USLT::eng": _Frame(real)}

    fake = types.SimpleNamespace(File=lambda _path: _Audio())
    monkeypatch.setitem(sys.modules, "mutagen", fake)
    path = tmp_path / "歌曲V.mp3"
    path.write_bytes(b"ID3" + b"0" * 32)

    parsed = lyrics.read_embedded(str(path))
    assert parsed is not None and parsed.timed is True
    assert parsed.meta.get("ti") == "歌曲V"
    first = next(line for line in parsed.lines if "示例歌词第一句" in line.text)
    assert first.time == pytest.approx(10.24)
    assert parsed.line_at(12.0) == parsed.lines.index(first)

    # 真的没有时间轴时仍按静态歌词处理（不算“没有歌词”）
    _Audio.tags = {"USLT::eng": _Frame("第一行\n第二行\n")}
    plain = lyrics.read_embedded(str(path))
    assert plain is not None and plain.timed is False
    assert [line.text for line in plain.lines] == ["第一行", "第二行"]


def test_reference_index_matches_title_filename_and_prefers_lrc(tmp_path):
    """参考歌词目录：递归查找、按歌名 / 文件名撞键、同名优先 `.lrc`。"""
    ref = tmp_path / "ref"
    (ref / "sub").mkdir(parents=True)
    lrc = ref / "sub" / "Song A.lrc"
    lrc.write_text("[00:01.00]on\n", encoding="utf-8")
    (ref / "Song A.txt").write_text("plain\n", encoding="utf-8")
    srt = ref / "Artist - Song.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nhi\n", encoding="utf-8")
    index = lyrics.build_reference_index(str(ref))

    audio = tmp_path / "222.Song A-Artist A.mp3"
    audio.write_bytes(b"x")
    assert lyrics.find_reference_lyrics(
        str(audio), str(ref), title="Song A", artist="Artist A", index=index
    ) == str(lrc)
    assert lyrics.find_reference_lyrics(
        str(audio), str(ref), title="Song", artist="Artist", index=index
    ) == str(srt)
    assert lyrics.find_reference_lyrics(
        str(audio), str(ref), title="Not There", index=index
    ) == ""
    assert lyrics.find_reference_lyrics(str(audio), "") == ""
    assert lyrics.build_reference_index(str(tmp_path / "missing")) == {}


def test_reference_index_keeps_same_name_versions_and_picks_exact_one(tmp_path):
    """T132：`歌名.lrc` 与 `歌名 (Live).lrc` 不能再互相顶掉；按严格版本键选对那份。"""
    ref = tmp_path / "ref"
    ref.mkdir()
    studio = ref / "Song.lrc"
    live = ref / "Song (Live).lrc"
    for path in (studio, live):
        path.write_text("[00:01.00]x\n", encoding="utf-8")
    index = lyrics.build_reference_index(str(ref))
    assert len(index["song"]) == 2          # 宽松键保留所有候选，不再只剩一个

    audio = tmp_path / "track.mp3"
    audio.write_bytes(b"x")
    assert lyrics.find_reference_lyrics(
        str(audio), str(ref), title="Song", index=index
    ) == str(studio)
    assert lyrics.find_reference_lyrics(
        str(audio), str(ref), title="Song (Live)", index=index
    ) == str(live)


def test_reference_lookup_disambiguates_same_name_artists_from_folders(tmp_path):
    """同名歌在不同歌手目录里：艺术家对得上就选那一份，对不上宁可空着（T132）。"""
    ref = tmp_path / "ref"
    jay = ref / "人物N" / "歌曲H.lrc"
    teng = ref / "人物T" / "歌曲H.lrc"
    for path in (jay, teng):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("[00:01.00]x\n", encoding="utf-8")
    index = lyrics.build_reference_index(str(ref))
    audio = tmp_path / "track.mp3"
    audio.write_bytes(b"x")

    assert lyrics.find_reference_lyrics(
        str(audio), str(ref), title="歌曲H", artist="人物N", index=index
    ) == str(jay)
    assert lyrics.find_reference_lyrics(
        str(audio), str(ref), title="歌曲H", artist="人物T", index=index
    ) == str(teng)

    # 没有任何艺术家 / 路径证据能区分两份同名候选：必须保守地一份都不选。
    unknown = lyrics.lookup_reference_lyrics(
        str(audio), str(ref), title="歌曲H", artist="", index=index
    )
    assert unknown.path == ""
    assert unknown.ambiguous == 2


def test_reference_lookup_rejects_explicit_artist_conflict(tmp_path):
    """只有一份同名文件、但文件名里的艺术家明确对不上：也不许拿它凑数。"""
    ref = tmp_path / "ref"
    ref.mkdir()
    other = ref / "人物T - 歌曲H.lrc"
    other.write_text("[00:01.00]x\n", encoding="utf-8")
    audio = tmp_path / "track.mp3"
    audio.write_bytes(b"x")

    result = lyrics.lookup_reference_lyrics(
        str(audio), str(ref), title="歌曲H", artist="人物N"
    )
    assert result.path == ""
    assert result.ambiguous == 1


def test_reference_lookup_is_ambiguous_for_identical_candidates(tmp_path):
    """两个目录里各有一份同名 `.lrc`、元数据也完全一样：返回 ambiguous，不随便挑。"""
    ref = tmp_path / "ref"
    for folder in ("a", "b"):
        path = ref / folder / "同名.lrc"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("[00:01.00]x\n", encoding="utf-8")
    index = lyrics.build_reference_index(str(ref))
    audio = tmp_path / "track.mp3"
    audio.write_bytes(b"x")

    result = lyrics.lookup_reference_lyrics(
        str(audio), str(ref), title="同名", index=index
    )
    assert result.path == ""
    assert result.ambiguous == 2


def test_instrumental_placeholder_notice_is_detected():
    """只有「标题行 + 此歌曲为纯音乐请欣赏」不算歌词（T128 续）。

    用户实测《示例歌曲N（吉他曲）》的 USLT 就是这两行；程序把它当
    歌词显示出来、行尾还亮着歌词图标。这里把纯函数的判据钉住：必须是完整的
    纯音乐声明，其余行只能是标题 / 歌手；真歌词里唱到「纯音乐」不许误判。
    """
    parsed = lyrics.parse_lrc(
        "[00:00.56]示例歌曲N（吉他曲） - 人物M\n"
        "[00:00.70]此歌曲为纯音乐请欣赏\n"
        "[00:00.87]\n"
    )
    assert lyrics.is_instrumental_placeholder(
        parsed, title="示例歌曲N（吉他曲）", artist="示例歌手"
    ) is True
    assert lyrics.is_instrumental_placeholder(lyrics.parse_plain("纯音乐，请欣赏\n")) is True
    assert lyrics.is_instrumental_placeholder(lyrics.parse_plain("Instrumental\n")) is True
    assert lyrics.is_instrumental_placeholder(lyrics.parse_plain("This song is instrumental\n")) is True

    # 真歌词里恰好唱到"纯音乐"：还有别的歌词行，不成立
    assert lyrics.is_instrumental_placeholder(lyrics.parse_lrc(
        "[00:01.00]纯音乐\n[00:05.00]真正的一句词\n"
    )) is False
    # 声明旁边跟着一句认不出的词：不是标题行，不成立
    assert lyrics.is_instrumental_placeholder(Lyrics(
        lines=[LyricLine(0.0, "陌生人"), LyricLine(0.0, "此歌曲为纯音乐请欣赏")],
        timed=False,
    )) is False
    assert lyrics.is_instrumental_placeholder(None) is False


def test_t166_instrumental_placeholder_accepts_lrclib_wording():
    """T166 用户实测（Composer A 的示例曲目）图 3：LRCLIB 给纯音乐的记录写的是
    `This track is instrumental`，旧判据只认 `This song is instrumental` / `Instrumental`，
    于是这句声明被当成歌词候选、程序又去跑本机识别。几种常见英文写法都要认；
    真歌词里出现这句再加别的行仍然不许误判。"""
    for text in (
        "This track is instrumental",
        "This track is instrumental.",
        "This is instrumental",
        "Instrumental track",
        "Instrumental version",
    ):
        assert lyrics.is_instrumental_placeholder(lyrics.parse_plain(text + "\n")) is True, text
    assert lyrics.is_instrumental_placeholder(lyrics.parse_plain(
        "Sample Piece in A-flat major, No. 1 - Performer A\nThis track is instrumental\n"
    )) is True
    assert lyrics.is_instrumental_placeholder(lyrics.parse_plain(
        "This track is instrumental\n真正的一句歌词\n"
    )) is False

