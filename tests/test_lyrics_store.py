"""歌词对照表（`lyrics/index.json`）的回归测试（纯领域层，不需要 Qt）。

在防什么：

1. **用户改过的歌词被覆盖**：这是最伤人的一种错（他花半小时对齐了时间轴，
   再点一次"分析"就全没了），所以 `edited=True` 必须挡住所有自动写入；
2. **原子写 / 坏文件自愈**：写到一半断电留下半份 JSON，下次启动必须当成空表
   继续跑，而不是让整个歌词功能崩掉（对照表坏了不该牵连用户的歌词文件）；
3. **改名 / 移动之后记录跟着走**：镜像文件不搬就会出现"目录里一堆没人认领的 .lrc"，
   而且旧路径那份还占着用户的磁盘；
4. **纯音乐标记与失败次数**：有了它们，"分析 300 首"才不会每次都从头再来。
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

from symmix import lyrics as lrc  # noqa: E402
from symmix import lyrics_store as store_mod  # noqa: E402
from symmix.lyrics_store import LyricsStore  # noqa: E402


@pytest.fixture()
def store(tmp_path):
    return LyricsStore(str(tmp_path / "lyrics"))


def make_audio(tmp_path, name: str = "song.mp3") -> str:
    path = tmp_path / name
    path.write_bytes(b"ID3" + b"x" * 32)
    return str(path)


def test_write_text_creates_mirror_file_and_record(tmp_path, store):
    audio = make_audio(tmp_path)
    dest = store.write_text(audio, "[00:01.00]一句\n", state=store_mod.STATE_GENERATED)
    assert dest == store.abs_path(lrc.mirror_rel_path(audio))
    assert os.path.isfile(dest)
    rel = store.rel_of(audio)
    assert rel.startswith("music/")
    assert store.state(audio) == store_mod.STATE_GENERATED
    # UTF-8 带 BOM（Windows 播放器读中文 .lrc 的必要条件）
    assert open(dest, "rb").read().startswith(b"\xef\xbb\xbf")


def test_index_roundtrip_and_case_insensitive_keys(tmp_path, store):
    audio = make_audio(tmp_path)
    store.write_text(audio, "[00:01.00]x\n", state=store_mod.STATE_IMPORTED)
    again = LyricsStore(str(tmp_path / "lyrics"))
    assert again.state(audio.upper()) == store_mod.STATE_IMPORTED

    audio2 = make_audio(tmp_path, "other.mp3")
    store.write_text(audio2, "[00:01.00]y\n", state=store_mod.STATE_IMPORTED)
    assert len(store.sources) == 2
    assert len(json.loads(open(store.path, encoding="utf-8").read())["sources"]) == 2


def test_fresh_detects_replaced_audio(tmp_path, store):
    audio = make_audio(tmp_path)
    store.write_text(audio, "[00:01.00]x\n", state=store_mod.STATE_SIDECAR)
    assert store.fresh(audio) is True

    # 同名文件被换成另一首歌（大小变了）：旧歌词必须作废
    with open(audio, "ab") as fh:
        fh.write(b"another song")
    assert store.fresh(audio) is False


def test_fresh_false_when_mirror_file_gone(tmp_path, store):
    audio = make_audio(tmp_path)
    dest = store.write_text(audio, "[00:01.00]x\n", state=store_mod.STATE_SIDECAR)
    os.unlink(dest)
    assert store.fresh(audio) is False
    assert store.has_lyrics(audio) is True     # 记录还在，只是文件没了


def test_edited_lyrics_are_never_overwritten(tmp_path, store):
    """用户手改过的歌词是最高优先级：自动写入一次都不许碰它。"""
    audio = make_audio(tmp_path)
    dest = store.write_text(audio, "[00:01.00]用户改过的\n", state=store_mod.STATE_GENERATED)
    store.set_edited(audio, True)
    again = store.write_text(audio, "[00:02.00]机器又想覆盖\n", state=store_mod.STATE_GENERATED)
    assert again == dest
    assert "用户改过的" in open(dest, encoding="utf-8-sig").read()

    forced = store.write_text(
        audio, "[00:03.00]重新生成\n", state=store_mod.STATE_GENERATED, force=True
    )
    assert forced == dest
    assert "重新生成" in open(dest, encoding="utf-8-sig").read()


def test_copy_sidecar_copies_bytes_verbatim(tmp_path, store):
    """原样拷贝：GBK 的 .lrc 抄进去之后仍然是 GBK 字节。"""
    audio = make_audio(tmp_path)
    sidecar = tmp_path / "song.lrc"
    raw = "[00:01.00]示例歌词\n".encode("gb18030")
    sidecar.write_bytes(raw)
    dest = store.copy_sidecar(audio, str(sidecar))
    assert dest and open(dest, "rb").read() == raw
    assert store.state(audio) == store_mod.STATE_SIDECAR


def test_rename_moves_mirror_file_and_key(tmp_path, store):
    audio = make_audio(tmp_path)
    dest = store.write_text(audio, "[00:01.00]x\n", state=store_mod.STATE_GENERATED)

    moved = str(tmp_path / "renamed.mp3")
    os.replace(audio, moved)
    assert store.rename(audio, moved) is True
    assert store.entry(audio) is None
    assert os.path.isfile(store.lrc_path(moved))
    assert not os.path.isfile(dest)               # 旧路径不留孤儿文件
    assert store.lrc_path(moved).endswith("renamed.lrc")


def test_remove_deletes_record_and_file(tmp_path, store):
    audio = make_audio(tmp_path)
    dest = store.write_text(audio, "[00:01.00]x\n", state=store_mod.STATE_GENERATED)
    assert store.remove(audio) is True
    assert store.entry(audio) is None
    assert not os.path.isfile(dest)


def test_forget_keeps_file_by_default(tmp_path, store):
    audio = make_audio(tmp_path)
    dest = store.write_text(audio, "[00:01.00]x\n", state=store_mod.STATE_GENERATED)
    assert store.forget(audio) is True
    assert store.entry(audio) is None
    assert os.path.isfile(dest)


def test_instrumental_marker_removes_lyrics_and_can_be_undone(tmp_path, store):
    audio = make_audio(tmp_path)
    dest = store.write_text(audio, "[00:01.00]全是幻听\n", state=store_mod.STATE_GENERATED)
    assert store.mark_instrumental(audio, engine="energy", confidence=0.91) is True
    assert store.state(audio) == store_mod.STATE_INSTRUMENTAL
    assert not os.path.isfile(dest)               # 错词不能留着
    assert store.has_lyrics(audio) is False
    assert store.fresh(audio) is False
    assert store.entry(audio)["confidence"] == 0.91

    assert store.clear_instrumental(audio) is True
    assert store.entry(audio) is None


def test_instrumental_refuses_edited_by_default_but_manual_force_clears_it(tmp_path, store):
    """自动判定不删手改歌词；用户手动点「这是纯音乐」走 `allow_edited=True` 一起清掉。"""
    audio = make_audio(tmp_path)
    original = store.write_text(
        audio, "[00:01.00]用户自己填的\n", state=store_mod.STATE_GENERATED
    )
    store.set_edited(audio, True)
    edited = store.write_edit_text(
        audio, "[00:01.00]手改副本\n", state=store_mod.STATE_GENERATED
    )
    assert original and edited and os.path.isfile(original) and os.path.isfile(edited)
    assert store.mark_instrumental(audio) is False
    assert store.has_lyrics(audio) is True
    assert os.path.isfile(original) and os.path.isfile(edited)

    assert store.mark_instrumental(audio, engine="user", allow_edited=True) is True
    assert store.state(audio) == store_mod.STATE_INSTRUMENTAL
    assert not store.entry(audio).get("edited")
    assert not os.path.exists(original) and not os.path.exists(edited)


def test_clear_instrumental_all_counts_only_markers(tmp_path, store):
    a = make_audio(tmp_path, "a.mp3")
    b = make_audio(tmp_path, "b.mp3")
    c = make_audio(tmp_path, "c.mp3")
    store.mark_instrumental(a)
    store.mark_instrumental(b)
    store.write_text(c, "[00:01.00]x\n", state=store_mod.STATE_GENERATED)
    assert store.clear_instrumental_all() == 2
    assert store.state(c) == store_mod.STATE_GENERATED


def test_attempts_stop_at_the_limit(tmp_path, store):
    audio = make_audio(tmp_path)
    for i in range(store_mod.MAX_ATTEMPTS):
        assert store.exhausted(audio) is False
        assert store.bump_attempts(audio) == i + 1
    assert store.exhausted(audio) is True
    assert store.state(audio) == store_mod.STATE_FAILED
    assert store.has_lyrics(audio) is False


def test_attempts_never_downgrade_existing_lyrics(tmp_path, store):
    audio = make_audio(tmp_path)
    store.write_text(audio, "[00:01.00]x\n", state=store_mod.STATE_GENERATED)
    store.bump_attempts(audio)
    assert store.state(audio) == store_mod.STATE_GENERATED


def test_content_owners_finds_duplicate_imports(tmp_path, store):
    a = make_audio(tmp_path, "a.mp3")
    b = make_audio(tmp_path, "b.mp3")
    text = "[00:01.00]同一份\n"
    store.write_text(a, text, state=store_mod.STATE_IMPORTED)
    store.write_text(b, text, state=store_mod.STATE_IMPORTED)
    digest = store.entry(a)["hash"]
    owners = store.content_owners(digest)
    assert set(owners) == {store_mod.path_key(a), store_mod.path_key(b)}
    assert store.content_owners("deadbeef") == []


def test_corrupt_index_is_treated_as_empty(tmp_path):
    """对照表被写坏（断电 / 手改）只丢记录，不能连带把功能弄崩。"""
    root = tmp_path / "lyrics"
    root.mkdir()
    (root / store_mod.INDEX_NAME).write_text("{ not json", encoding="utf-8")
    store = LyricsStore(str(root))
    assert store.sources == {}
    audio = make_audio(tmp_path)
    assert store.write_text(audio, "[00:01.00]x\n", state=store_mod.STATE_IMPORTED)
    assert LyricsStore(str(root)).state(audio) == store_mod.STATE_IMPORTED


def test_save_failure_returns_false_and_keeps_memory(tmp_path):
    """写不进去（索引路径是个目录）必须返回 False + 记原因，绝不抛异常。"""
    root = tmp_path / "lyrics"
    root.mkdir()
    (root / store_mod.INDEX_NAME).mkdir()        # 占位成目录：os.replace 一定失败
    store = LyricsStore(str(root))
    audio = make_audio(tmp_path)
    dest = store.write_text(audio, "[00:01.00]x\n", state=store_mod.STATE_IMPORTED)
    assert dest and os.path.isfile(dest)         # 歌词文件照样写成功
    assert store.last_error is not None


def test_drop_missing_only_cleans_sidecar_records(tmp_path, store):
    a = make_audio(tmp_path, "a.mp3")
    b = make_audio(tmp_path, "b.mp3")
    pa = store.write_text(a, "[00:01.00]x\n", state=store_mod.STATE_SIDECAR)
    pb = store.write_text(b, "[00:01.00]y\n", state=store_mod.STATE_GENERATED)
    os.unlink(pa)
    os.unlink(pb)
    assert store.drop_missing() == 1              # 只清 sidecar 那条
    assert store.entry(b) is not None


def test_counts_groups_by_state(tmp_path, store):
    a = make_audio(tmp_path, "a.mp3")
    b = make_audio(tmp_path, "b.mp3")
    store.write_text(a, "[00:01.00]x\n", state=store_mod.STATE_GENERATED)
    store.mark_instrumental(b)
    assert store.counts() == {store_mod.STATE_GENERATED: 1, store_mod.STATE_INSTRUMENTAL: 1}


def test_copy_reference_stores_state_and_origin(tmp_path, store):
    """参考歌词目录里的文件原样抄进歌词目录，并记下来源路径给界面显示。"""
    audio = make_audio(tmp_path)
    ref = tmp_path / "ref"
    ref.mkdir()
    source = ref / "Song.lrc"
    raw = "[00:01.00]示例歌词\n".encode("gb18030")
    source.write_bytes(raw)
    dest = store.copy_reference(audio, str(source))
    assert dest and open(dest, "rb").read() == raw
    assert store.state(audio) == store_mod.STATE_REFERENCE
    assert store.entry(audio)["origin"] == str(source)
    assert store.fresh(audio) is True


def test_write_edit_creates_copy_keeps_original_and_restores(tmp_path, store):
    """手改另存副本、原版不动；「恢复原来歌词」把生效文件切回原版。"""
    audio = make_audio(tmp_path)
    base = store.write_text(audio, "[00:01.00]程序生成的原词\n", state=store_mod.STATE_GENERATED)
    edited = store.write_edit_text(
        audio, "[00:01.00]用户改过的词\n", state=store_mod.STATE_GENERATED
    )
    assert edited and edited != base
    assert edited.endswith(".edited.lrc")
    assert store.lrc_path(audio) == edited
    assert store.base_path(audio) == base
    assert open(base, encoding="utf-8-sig").read().strip().endswith("程序生成的原词")
    assert "用户改过的词" in open(edited, encoding="utf-8-sig").read()
    entry = store.entry(audio)
    assert entry["edited"] is True and entry["base_rel"] == lrc.mirror_rel_path(audio)
    assert store.can_restore(audio) is True

    assert store.restore_original(audio) is True
    assert store.lrc_path(audio) == base
    assert store.entry(audio)["edited"] is False
    assert "base_rel" not in store.entry(audio)
    assert store.can_restore(audio) is False
    assert "程序生成的原词" in open(store.lrc_path(audio), encoding="utf-8-sig").read()
    assert os.path.isfile(edited), "手改副本留着不删（用户还能从目录里找回来）"


def test_write_edit_preserves_original_source_metadata(tmp_path, store):
    """手改副本只多一条 edited 标记：原歌词的来源（联网 provider / 时间轴 / origin）不能丢。"""
    audio = make_audio(tmp_path)
    store.write_text(
        audio,
        "[00:10.00]测试歌\\n",
        state=store_mod.STATE_ONLINE,
        provider="lrclib",
        timing_source="asr_anchors",
        timing_offset=1.4,
        origin="https://lrclib.net/api/get/1",
    )
    before = store.entry(audio)
    store.write_edit_text(audio, "[00:10.00]用户改过的词\\n", state=store_mod.STATE_ONLINE)
    entry = store.entry(audio)
    assert entry["edited"] is True
    assert entry["state"] == store_mod.STATE_ONLINE
    assert entry["provider"] == "lrclib"
    assert entry["timing_source"] == "asr_anchors"
    assert entry["timing_offset"] == pytest.approx(1.4)
    assert entry["origin"] == before["origin"]

    assert store.restore_original(audio) is True
    restored = store.entry(audio)
    assert restored["edited"] is False
    assert restored["provider"] == "lrclib" and restored["origin"] == before["origin"]


def test_rename_moves_edit_copy_and_its_original(tmp_path, store):
    """歌改名 / 移动时，生效副本和原版都要一起搬，旧路径不许留孤儿。"""
    audio = make_audio(tmp_path, "old.mp3")
    base = store.write_text(audio, "[00:01.00]原词\n", state=store_mod.STATE_GENERATED)
    edited = store.write_edit_text(
        audio, "[00:01.00]改词\n", state=store_mod.STATE_GENERATED
    )
    moved = str(tmp_path / "new.mp3")
    os.replace(audio, moved)
    assert store.rename(audio, moved) is True
    new_base = store.base_path(moved)
    new_edit = store.lrc_path(moved)
    assert new_base.endswith("new.lrc") and os.path.isfile(new_base)
    assert new_edit.endswith("new.edited.lrc") and os.path.isfile(new_edit)
    assert not os.path.isfile(base) and not os.path.isfile(edited)
    assert "改词" in open(new_edit, encoding="utf-8-sig").read()
