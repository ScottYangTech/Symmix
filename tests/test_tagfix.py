"""乱码标签的**写回**：备份 / 写入 / 自检 / 回退（对应 TROUBLESHOOTING T21 的第二步）。

读的时候能修好（`tags.repair_mojibake`）只是治标：文件换个播放器、拷到手机上还是乱码。
`symmix.tagfix` 负责把汉字真正写进文件，这里的测试盯住四件事：
备份能还原、封面等其它帧不丢、写坏能自动回滚、只回退异常项不误伤好的。
"""
import os
import stat
import sys

import numpy as np
import pytest
import soundfile as sf
from mutagen.id3 import APIC, ID3, TALB, TIT2, TPE1, Encoding

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix import tagfix  # noqa: E402
from symmix.tags import read_tags  # noqa: E402


def mojibake(text: str, encoding: str = "gbk") -> str:
    """造出「声明 latin-1、实际是 GBK/UTF-8 字节」的那种乱码字符串。"""
    return text.encode(encoding).decode("latin-1")


def make_mp3(
    path: str,
    title: str = "",
    artist: str = "",
    album: str = "",
    cover: bytes = b"",
    v1: bool = False,
) -> None:
    """最小 MP3（若干静音帧 + ID3v2.3 标签），编码字节写 0（=ISO-8859-1）。

    v1=True 时额外写一份 ID3v1 尾标签——真实音乐库里 55% 的 mp3 都是这种「v2 + v1」结构。
    """
    frame = b"\xff\xfb\x90\x64" + b"\x00" * 413
    with open(path, "wb") as fh:
        fh.write(frame * 40)
    tags = ID3()
    if title:
        tags.add(TIT2(encoding=0, text=[title]))
    if artist:
        tags.add(TPE1(encoding=0, text=[artist]))
    if album:
        tags.add(TALB(encoding=0, text=[album]))
    if cover:
        tags.add(APIC(encoding=0, mime="image/png", type=3, desc="cover", data=cover))
    tags.save(path, v1=2 if v1 else 1, v2_version=3)


@pytest.fixture()
def isolated_backups(tmp_path, monkeypatch):
    """把备份目录挪到临时目录，避免测试污染程序目录里的 tagfix_backup/。"""
    target = str(tmp_path / "bak")
    monkeypatch.setattr(tagfix, "BACKUP_DIR", target)
    return target


def test_scan_finds_only_broken_frames(isolated_backups, tmp_path):
    bad = str(tmp_path / "bad.mp3")
    make_mp3(bad, mojibake("示例标题A"), mojibake("示例艺术家"))
    item = tagfix.scan_file(bad)
    assert item is not None
    assert item.before["title"] == mojibake("示例标题A")
    assert item.after["title"] == "示例标题A"
    assert item.after["artist"] == "示例艺术家"

    good = str(tmp_path / "good.mp3")
    make_mp3(good, "Hello", "Björk")          # 真·西文，不许进候选
    assert tagfix.scan_file(good) is None

    plain = str(tmp_path / "plain.mp3")
    frame = b"\xff\xfb\x90\x64" + b"\x00" * 413
    with open(plain, "wb") as fh:
        fh.write(frame * 40)                   # 完全没有标签
    assert tagfix.scan_file(plain) is None


def test_scan_paths_reports_progress(isolated_backups, tmp_path):
    paths = []
    for index, title in enumerate(("示例标题A", "示例艺术家", "示例标题B")):
        path = str(tmp_path / f"s{index}.mp3")
        make_mp3(path, mojibake(title))
        paths.append(path)
    seen = []
    items = tagfix.scan_paths(paths, progress=lambda done, total: seen.append((done, total)))
    assert len(items) == 3
    assert seen[-1] == (3, 3)


def test_apply_writes_utf16_and_keeps_cover(isolated_backups, tmp_path):
    path = str(tmp_path / "song.mp3")
    cover = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    make_mp3(
        path,
        mojibake("示例标题A - 示例副标题"),
        mojibake("示例艺术家"),
        mojibake("示例流派"),
        cover=cover,
    )
    item = tagfix.scan_file(path)
    assert item is not None
    audio_before = tagfix._layout(path)[1]

    tagfix.apply_item(item, verify=False)
    assert item.status == "fixed", item.message

    tags = ID3(path)
    assert tags["TIT2"].encoding == Encoding.UTF16      # v2.3 里只有 UTF-16 存得住中文
    assert str(tags["TIT2"].text[0]) == "示例标题A - 示例副标题"
    assert str(tags["TPE1"].text[0]) == "示例艺术家"
    assert str(tags["TALB"].text[0]) == "示例流派"
    covers = tags.getall("APIC")
    assert len(covers) == 1 and covers[0].data == cover  # 封面一字节都不能丢
    assert ID3(path).version[:2] == (2, 3)               # 版本不许降级
    assert tagfix._layout(path)[1] == audio_before       # 音频数据没被碰
    assert read_tags(path)["title"] == "示例标题A - 示例副标题"


def test_apply_creates_backup_of_original_tag(isolated_backups, tmp_path):
    path = str(tmp_path / "song.mp3")
    make_mp3(path, mojibake("示例标题B"))
    with open(path, "rb") as fh:
        original_head = fh.read(10)
    item = tagfix.scan_file(path)
    tagfix.apply_item(item, verify=False)

    bak = tagfix.backup_path_for(path)
    assert os.path.exists(bak)
    with open(bak, "rb") as fh:
        blob = fh.read()
    assert blob[:3] == b"ID3" and blob[:10] == original_head
    assert tagfix.backup_stats()[0] == 1


def test_revert_restores_original_mojibake_bytes(isolated_backups, tmp_path):
    path = str(tmp_path / "song.mp3")
    make_mp3(path, mojibake("示例标题A"), mojibake("示例艺术家"))
    item = tagfix.scan_file(path)
    tagfix.apply_item(item, verify=False)
    assert ID3(path)["TIT2"].encoding == Encoding.UTF16

    assert tagfix.revert_items([item]) == 1
    assert item.status == "reverted"
    tags = ID3(path)
    assert tags["TIT2"].encoding == Encoding.LATIN1
    assert str(tags["TIT2"].text[0]) == mojibake("示例标题A")
    assert str(tags["TPE1"].text[0]) == mojibake("示例艺术家")


def test_write_failure_rolls_back_and_keeps_file(isolated_backups, tmp_path, monkeypatch):
    path = str(tmp_path / "song.mp3")
    make_mp3(path, mojibake("示例标题B"))
    item = tagfix.scan_file(path)
    with open(path, "rb") as fh:
        before = fh.read()

    real = tagfix.ID3

    class Boom(real):                      # 模拟磁盘满 / 文件被占用
        def save(self, *args, **kwargs):
            raise RuntimeError("磁盘已满")

    monkeypatch.setattr(tagfix, "ID3", Boom)
    tagfix.apply_item(item)

    assert item.status == "failed"
    assert "已自动回滚" in item.message
    with open(path, "rb") as fh:
        assert fh.read() == before                     # 一个字节都没变
    assert str(real(path)["TIT2"].text[0]) == mojibake("示例标题B")


def test_revert_only_bad_keeps_healthy_ones(isolated_backups, tmp_path):
    paths = []
    for index, title in enumerate(("示例标题A", "示例艺术家")):
        path = str(tmp_path / f"s{index}.mp3")
        make_mp3(path, mojibake(title))
        paths.append(path)
    items = [tagfix.scan_file(p) for p in paths]
    for item in items:
        tagfix.apply_item(item, verify=False)
    items[0].status = "fixed"
    items[1].status = "warned"             # 假设第二首自检有警告

    assert tagfix.revert_items(items, only_bad=True) == 1
    assert items[0].status == "fixed"
    assert items[1].status == "reverted"
    assert ID3(paths[0])["TIT2"].encoding == Encoding.UTF16   # 好的不许动
    assert ID3(paths[1])["TIT2"].encoding == Encoding.LATIN1  # 异常的已还原


def test_apply_keeps_id3v1_tail_intact(isolated_backups, tmp_path):
    """真实踩过的坑：`save(v1=0)` 会把 ID3v1 尾标签删掉 → 文件少 128 字节 → 被误判成失败。"""
    path = str(tmp_path / "song.mp3")
    make_mp3(path, mojibake("示例标题B"), mojibake("示例艺术家"), v1=True)
    with open(path, "rb") as fh:
        fh.seek(-128, os.SEEK_END)
        tail_before = fh.read()
    assert tail_before[:3] == b"TAG"
    assert tagfix._layout(path)[2] == 128          # _layout 要能认出这 128 字节

    item = tagfix.scan_file(path)
    assert item is not None
    tagfix.apply_item(item, verify=False)
    assert item.status == "fixed", item.message     # 不许报"音频数据长度变了"

    with open(path, "rb") as fh:
        fh.seek(-128, os.SEEK_END)
        assert fh.read() == tail_before             # ID3v1 一字节都没被改
    assert str(ID3(path)["TIT2"].text[0]) == "示例标题B"


def test_revert_restores_v1_and_is_byte_identical(isolated_backups, tmp_path):
    """回退之后文件要和修复前**完全一致**（连 ID3v1 尾巴都还原）。"""
    path = str(tmp_path / "song.mp3")
    make_mp3(path, mojibake("示例标题B"), mojibake("示例艺术家"), v1=True)
    with open(path, "rb") as fh:
        before = fh.read()

    item = tagfix.scan_file(path)
    tagfix.apply_item(item, verify=False)
    assert item.status == "fixed", item.message
    assert tagfix.revert_items([item]) == 1

    with open(path, "rb") as fh:
        assert fh.read() == before


def test_readonly_file_is_skipped_not_touched(isolated_backups, tmp_path):
    """只读文件（从光盘/别人电脑拷来的很常见）要提前标"跳过"，别等到写入时炸成"回滚也失败"。"""
    path = str(tmp_path / "readonly.mp3")
    make_mp3(path, mojibake("示例标题B"))
    with open(path, "rb") as fh:
        before = fh.read()

    os.chmod(path, stat.S_IREAD)
    try:
        item = tagfix.scan_file(path)
        assert item is not None
        assert item.status == "skipped"
        assert "只读" in item.message

        item.status = "pending"                     # 就算被强行塞进修复队列
        tagfix.apply_item(item, verify=False)
        assert item.status == "skipped"
        assert not os.path.exists(tagfix.backup_path_for(path))   # 没写就不该留备份
        with open(path, "rb") as fh:
            assert fh.read() == before
    finally:
        os.chmod(path, stat.S_IWRITE)


def test_probe_playback_decodes_real_audio(tmp_path):
    wav = str(tmp_path / "a.wav")
    sf.write(wav, np.zeros((4410, 2), dtype="float32"), 44100)
    ok, note = tagfix.probe_playback(wav)
    assert ok
    assert "解码自检通过" in note


def test_probe_playback_prefers_miniaudio(tmp_path, monkeypatch):
    """自检必须走播放器实际用的那条解码路。

    libsndfile 对"最后一帧被截断 + 尾部 ID3v1"的 mp3 会抛 Unspecified internal
    error.，但这类文件播放器放得好好的 —— 自检不能把刚修好的文件判成"写入出错"
    （示例标题D / 示例标题C 就是这么误报的）。
    """
    pytest.importorskip("miniaudio")
    path = str(tmp_path / "示例艺术家-示例标题C.mp3")
    t = np.arange(44100) / 44100.0
    sig = (np.sin(2 * np.pi * 440.0 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), 44100, format="MP3")
    with open(path, "rb") as fh:
        raw = fh.read()
    with open(path, "wb") as fh:
        fh.write(raw[:-100] + b"TAG" + bytes(124) + bytes([0xFF]))

    def boom(*args, **kwargs):
        raise RuntimeError("Unspecified internal error.")

    monkeypatch.setattr(sf, "read", boom)
    ok, note = tagfix.probe_playback(path)
    assert ok, note
    assert "解码自检通过" in note


def test_summary_and_csv_report(isolated_backups, tmp_path):
    path = str(tmp_path / "song.mp3")
    make_mp3(path, mojibake("示例标题A"), mojibake("示例艺术家"))
    item = tagfix.scan_file(path)
    tagfix.apply_item(item, verify=False)

    text = tagfix.summary_text([item])
    assert "修复并播放自检通过 1" in text

    out = str(tmp_path / "report.csv")
    tagfix.write_report([item], out)
    with open(out, "r", encoding="utf-8-sig") as fh:
        rows = fh.read().splitlines()
    assert "修复前标题" in rows[0]
    assert "示例标题A" in rows[1]


def test_clear_backups(isolated_backups, tmp_path):
    path = str(tmp_path / "song.mp3")
    make_mp3(path, mojibake("示例标题B"))
    tagfix.apply_item(tagfix.scan_file(path), verify=False)
    assert tagfix.backup_stats()[0] == 1
    tagfix.clear_backups()
    assert tagfix.backup_stats() == (0, 0)


def test_revert_skips_files_deleted_after_the_fix(isolated_backups, tmp_path):
    """修复之后文件被删掉，回退要如实跳过：不崩、也不凭备份"重建"一个文件（T48）。

    症状：用户修完标签、又在资源管理器里删掉或改名了几首，再点「全部回退」，
    旧代码直接拿备份往原路径写 —— 文件不在了就抛异常，那几条被记成"回退失败"，
    用户明明什么也没做错却看到一排红字。现在记成 `missing`：跳过、并说明备份还在。
    """
    path = str(tmp_path / "gone.mp3")
    make_mp3(path, mojibake("示例标题B"))
    item = tagfix.scan_file(path)
    tagfix.apply_item(item, verify=False)
    assert item.status == "fixed"

    os.remove(path)
    assert tagfix.revert_items([item]) == 0, "文件不在了，不该算回退成功"
    assert item.status == "missing"
    assert item.status in tagfix.STATUS_LABELS
    assert not os.path.exists(path), "不能凭一份备份在原路径上重建文件"
    assert "已经没有" in item.message
    assert "文件已不在" in tagfix.summary_text([item])

