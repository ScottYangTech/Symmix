"""自建歌单数据层（`data\\playlists.json`）：校验 / 去重 / 顺序 / 落盘与文件联动。

在防什么：
* 歌单名不规范（空、过长、非法字符、内置视图名、大小写不同的重名）直接放进去，
  之后下拉菜单 / 标题会自相矛盾 —— 错误码由 `validate_name()` 统一给出；
* 同一首歌重复进同一张歌单（两边大小写不同也算同一首），列表里凭空多一行；
* 歌单写入失败 / 文件损坏不能让程序崩，也不能把用户的歌单文件悄悄删掉；
* 只改记录不动磁盘：文件被我们删掉 / 移动时才联动更新，拔盘 / 暂时连不上不改。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix import user_playlists as up  # noqa: E402


def _store(tmp_path):
    path = str(tmp_path / "playlists.json")
    return up.UserPlaylists(path), path


# ---------------------------------------------------------------- 名称校验
def test_validate_name_rules():
    """空 / 过长 / 非法字符 / 内置视图名 / 重名都要被挡住（重名不分大小写）。"""
    assert up.validate_name("  通勤  ") == ("通勤", up.NAME_OK)
    assert up.validate_name("")[1] == up.ERR_EMPTY
    assert up.validate_name("   ")[1] == up.ERR_EMPTY
    # 长度按字符数计（中文 / 英文同一个上限），不是按字节：20 个汉字和 20 个字母都合法。
    assert up.NAME_MAX == 20
    assert up.validate_name("x" * up.NAME_MAX)[1] == up.NAME_OK
    assert up.validate_name("x" * (up.NAME_MAX + 1))[1] == up.ERR_LONG
    assert up.validate_name("歌" * up.NAME_MAX)[1] == up.NAME_OK
    assert up.validate_name("歌" * (up.NAME_MAX + 1))[1] == up.ERR_LONG
    for bad in ('a/b', "a\\b", "a:b", "a*b", "a?b", 'a"b', "a<b", "a>b", "a|b", "a\x01b"):
        assert up.validate_name(bad)[1] == up.ERR_CHARS, bad
    for reserved in ("全部", "收藏", "all", "ALL", "Favorites"):
        assert up.validate_name(reserved)[1] == up.ERR_RESERVED, reserved
    assert up.validate_name("Rock", ["rock"])[1] == up.ERR_DUPLICATE
    assert up.validate_name("Rock", ["  ROCK  "])[1] == up.ERR_DUPLICATE
    assert up.validate_name("Rock", ["Jazz"])[1] == up.NAME_OK


# ---------------------------------------------------------------- 增删改
def test_create_rename_delete_and_ids(tmp_path):
    """新建 / 重命名 / 删除，id 唯一且重命名不能撞别人的名字。"""
    store, _ = _store(tmp_path)
    one, code = store.create("通勤")
    second, code2 = store.create("睡前")
    assert code == code2 == up.NAME_OK
    assert one and second and one["id"] != second["id"]
    assert store.exists(one["id"]) and store.name(one["id"]) == "通勤"
    assert store.names() == ["通勤", "睡前"]

    assert store.create("通勤")[1] == up.ERR_DUPLICATE
    assert store.rename(second["id"], "通勤") == up.ERR_DUPLICATE
    assert store.rename(second["id"], "睡前听") == up.NAME_OK
    assert store.name(second["id"]) == "睡前听"
    assert store.rename(second["id"], "睡前听") == up.NAME_OK  # 改回自己原来的名字可以
    assert store.rename("missing", "x") == up.ERR_NOT_FOUND
    assert store.delete(one["id"]) is True
    assert store.delete(one["id"]) is False
    assert not store.exists(one["id"])


def test_tracks_keep_order_and_dedupe_case_insensitively(tmp_path):
    """加入时按传入顺序记、大小写不同的同一路径只算一首；返回 (新加, 跳过)。"""
    store, _ = _store(tmp_path)
    item, _ = store.create("歌单")
    pid = item["id"]
    a = str(tmp_path / "Music" / "a.mp3")
    b = str(tmp_path / "Music" / "b.flac")
    added, skipped = store.add_tracks(pid, [a, b, a.upper(), "", "   "])
    assert (added, skipped) == (2, 3)
    assert store.tracks(pid) == [a, b]
    added, skipped = store.add_tracks(pid, [b, str(tmp_path / "c.wav")])
    assert (added, skipped) == (1, 1)
    assert store.tracks(pid) == [a, b, str(tmp_path / "c.wav")]
    assert store.add_tracks("missing", [a]) == (0, 1)


def test_remove_move_replace(tmp_path):
    """移除 / 上下移动 / 整体替换都只改顺序，不动别的歌单。"""
    store, _ = _store(tmp_path)
    one, _ = store.create("一")
    two, _ = store.create("二")
    a, b, c = (str(tmp_path / n) for n in ("a.mp3", "b.mp3", "c.mp3"))
    for item in (one, two):
        store.add_tracks(item["id"], [a, b, c])

    assert store.remove_track(one["id"], a.upper()) is True
    assert store.remove_track(one["id"], a) is False
    assert store.tracks(one["id"]) == [b, c]
    assert store.tracks(two["id"]) == [a, b, c]

    assert store.move_track(two["id"], 0, 2) is True
    assert store.tracks(two["id"]) == [b, c, a]
    assert store.move_track(two["id"], 2, 0) is True
    assert store.tracks(two["id"]) == [a, b, c]
    assert store.move_track(two["id"], 0, 99) is False
    assert store.remove_track_at(two["id"], 5) is False

    assert store.replace_tracks(one["id"], [c, c.upper(), a]) is True
    assert store.tracks(one["id"]) == [c, a]
    assert store.replace_tracks("missing", [a]) is False


def test_remove_everywhere_and_rename_track(tmp_path):
    """文件被我们删掉 / 移动：所有歌单一起撤掉 / 换路径；rename 撞到已有条目只删旧的不重复。"""
    store, _ = _store(tmp_path)
    one, _ = store.create("一")
    two, _ = store.create("二")
    a, b, c = (str(tmp_path / n) for n in ("a.mp3", "b.mp3", "c.mp3"))
    store.add_tracks(one["id"], [a, b])
    store.add_tracks(two["id"], [b, c])

    moved = str(tmp_path / "moved" / "b.mp3")
    assert store.rename_track(b, moved) == 2
    assert store.tracks(one["id"]) == [a, moved]
    assert store.tracks(two["id"]) == [moved, c]
    assert store.rename_track("", moved) == 0

    # 新路径已经在同一张歌单里：只删旧的那条，不制造重复（两张歌单里都有 c 被改）
    assert store.replace_tracks(one["id"], [a, moved, c]) is True
    assert store.rename_track(c, moved) == 2
    assert store.tracks(one["id"]) == [a, moved]
    assert store.tracks(two["id"]) == [moved]

    assert store.remove_track_everywhere(moved) == 2
    assert store.tracks(one["id"]) == [a]
    assert store.tracks(two["id"]) == []
    assert store.remove_track_everywhere(moved) == 0


# ---------------------------------------------------------------- 落盘 / 容错
def test_save_and_reload_roundtrip(tmp_path):
    """存盘再读回来：名字 / 顺序 / 路径一字不差；`from_playlists()` 是隔离的内存副本。"""
    store, path = _store(tmp_path)
    a, b = str(tmp_path / "a.mp3"), str(tmp_path / "b.mp3")
    item, _ = store.create("我的歌单", [a, b])
    assert store.save() is True
    assert os.path.isfile(path)

    again = up.UserPlaylists(path)
    assert again.playlists() == store.playlists()
    assert again.tracks(item["id"]) == [a, b]

    copy = up.UserPlaylists.from_playlists(store.playlists())
    copy.rename(item["id"], "副本")
    assert store.name(item["id"]) == "我的歌单"
    assert copy.name(item["id"]) == "副本"


def test_corrupt_file_is_tolerated_and_not_deleted(tmp_path):
    """坏文件 / 非 JSON / 非 dict：当空表继续跑，原文件留在原处不动。"""
    path = str(tmp_path / "playlists.json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("{not json")
    store = up.UserPlaylists(path)
    assert store.playlists() == []
    assert store.last_error
    assert os.path.isfile(path)
    with open(path, "r", encoding="utf-8") as fh:
        assert fh.read() == "{not json"

    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"playlists": [
            {"id": "dup", "name": "A", "tracks": ["x", "X", "", 3]},
            {"id": "dup", "name": "A", "tracks": ["y"]},
            {"id": "", "name": "B", "tracks": "bad"},
            "garbage",
        ]}, fh)
    store.load()
    playlists = store.playlists()
    assert [p["name"] for p in playlists] == ["A", "B"]
    assert playlists[0]["id"] != playlists[1]["id"]
    assert playlists[0]["tracks"] == ["x"]
    assert playlists[1]["tracks"] == []


def test_save_failure_returns_false_and_leaves_no_temp_file(tmp_path):
    """目标路径被目录占着 → save 回 False + last_error，临时文件清干净，不抛异常。"""
    target = tmp_path / "occupied.json"
    target.mkdir()
    store = up.UserPlaylists(str(target), load=False)
    store.create("歌单")
    assert store.save() is False
    assert store.last_error
    leftovers = [n for n in os.listdir(tmp_path) if n.startswith(".playlists-")]
    assert leftovers == []

