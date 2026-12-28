"""播放列表 / 播放模式单元测试。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix.playlist import (  # noqa: E402
    MODE_REPEAT_ALL,
    MODE_REPEAT_ONE,
    MODE_SEQUENTIAL,
    MODE_SHUFFLE,
    MODE_SINGLE,
    Playlist,
    Track,
)


def make(n=5):
    return [Track(path=f"D:/m/{i}.mp3", title=f"t{i}") for i in range(n)]


def test_shuffle_is_permutation():
    pl = Playlist(make(8))
    order = pl.shuffle_order
    assert sorted(order) == list(range(8))


def test_shuffle_no_repeat_within_round():
    pl = Playlist(make(6), mode=MODE_SHUFFLE)
    pl.set_current(0)
    seen = [0]
    for _ in range(5):
        idx = pl.advance(auto=True)
        assert idx not in seen
        seen.append(idx)
    assert sorted(seen) == list(range(6))


def test_shuffle_reshuffles_after_round():
    pl = Playlist(make(4), mode=MODE_SHUFFLE)
    pl.set_current(0)
    for _ in range(3):
        pl.advance(auto=True)
    last = pl.current_index
    nxt = pl.advance(auto=True)
    assert nxt is not None and nxt != last


def test_manual_pick_starts_new_cycle():
    """手动选一首后，剩下的每一首都会各播放一次，才会出现重复。"""
    pl = Playlist(make(5), mode=MODE_SHUFFLE)
    pl.set_current(3)
    order = pl.shuffle_order
    assert order[0] == 3
    assert sorted(order[1:]) == [0, 1, 2, 4]
    played = [3]
    for _ in range(4):
        played.append(pl.advance(auto=True))
    assert sorted(played) == [0, 1, 2, 3, 4]
    assert len(set(played)) == 5


def test_sequential_stops_at_end():
    pl = Playlist(make(3), mode=MODE_SEQUENTIAL)
    pl.set_current(0)
    assert pl.next_index(auto=True) == 1
    pl.set_current(1)
    assert pl.next_index(auto=True) == 2
    pl.set_current(2)
    assert pl.next_index(auto=True) is None


def test_repeat_all_wraps():
    pl = Playlist(make(3), mode=MODE_REPEAT_ALL)
    pl.set_current(2)
    assert pl.next_index(auto=True) == 0


def test_repeat_one_stays():
    pl = Playlist(make(3), mode=MODE_REPEAT_ONE)
    pl.set_current(1)
    assert pl.next_index(auto=True) == 1
    assert pl.next_index(auto=False) == 2


def test_single_stops():
    pl = Playlist(make(3), mode=MODE_SINGLE)
    pl.set_current(1)
    assert pl.next_index(auto=True) is None
    assert pl.next_index(auto=False) == 2


def test_prev_linear():
    pl = Playlist(make(3), mode=MODE_SEQUENTIAL)
    pl.set_current(1)
    assert pl.prev_index() == 0
    pl.set_current(0)
    assert pl.prev_index() == 0


def test_prev_repeat_all_wraps():
    pl = Playlist(make(3), mode=MODE_REPEAT_ALL)
    pl.set_current(0)
    assert pl.prev_index() == 2


def test_cycle_mode():
    pl = Playlist(make(2))
    seen = {pl.mode}
    for _ in range(5):
        seen.add(pl.cycle_mode())
    assert len(seen) == 5


def test_set_tracks_keeps_current():
    pl = Playlist(make(3))
    pl.set_current(1)
    path = pl.current.path
    pl.set_tracks(make(3) + [Track(path="D:/m/9.mp3")])
    assert pl.current is not None
    assert pl.current.path == path


def test_search():
    pl = Playlist(make(3))
    assert len(pl.search("t1")) == 1
    assert len(pl.search("")) == 3


def test_search_matches_album_genre_and_year():
    """T136：搜索框除标题 / 艺术家 / 路径外，也认唱片集、流派、年份。"""
    tracks = [
        Track(
            path="D:/m/a.mp3", title="歌曲D", artist="人物F",
            album="歌曲J", genre="Blues", year="2004",
        ),
        Track(
            path="D:/m/b.mp3", title="歌曲L", artist="人物N",
            album="专辑B", genre="Pop", year="2003",
        ),
    ]
    pl = Playlist(tracks)
    assert pl.search("歌曲J") == [0]
    assert pl.search("blues") == [0]
    assert pl.search("2003") == [1]
    assert pl.search("Pop") == [1]
    assert pl.search("D:/m") == [0, 1]
    assert pl.search("没有这个人") == []


def test_index_of():
    pl = Playlist(make(3))
    assert pl.index_of("D:/m/1.mp3") == 1
    assert pl.index_of("D:/m/aaa.mp3") is None


def test_remove_shifts_current_index():
    """删掉前面的曲目后，当前曲目要跟着前移，不能指错人。"""
    pl = Playlist(make(4), mode=MODE_SEQUENTIAL)
    pl.set_current(2)
    removed = pl.remove(0)
    assert removed is not None and removed.title == "t0"
    assert len(pl.tracks) == 3
    assert pl.current is not None and pl.current.title == "t2"
    assert pl.current_index == 1


def test_remove_current_falls_to_next():
    """删掉的正是当前这首：落到原来位置的下一首，越界则退到最后一首。"""
    pl = Playlist(make(3), mode=MODE_SEQUENTIAL)
    pl.set_current(1)
    pl.remove(1)
    assert [t.title for t in pl.tracks] == ["t0", "t2"]
    assert pl.current is not None and pl.current.title == "t2"

    pl.set_current(1)
    pl.remove(1)                      # 删掉最后一首
    assert pl.current is not None and pl.current.title == "t0"
    assert pl.current_index == 0


def test_remove_last_track_clears_state():
    pl = Playlist(make(1))
    pl.set_current(0)
    pl.remove(0)
    assert pl.tracks == []
    assert pl.current is None
    assert pl.current_index is None
    assert pl.next_index(auto=True) is None


def test_remove_keeps_shuffle_order_consistent():
    """随机顺序里被删掉的索引要去掉，剩下的索引要整体前移。"""
    pl = Playlist(make(5), mode=MODE_SHUFFLE)
    pl.set_current(2)
    before = pl.shuffle_order
    pl.remove(0)
    after = pl.shuffle_order
    assert 4 not in after, "删除后索引不能越界"
    assert sorted(after) == sorted([i - 1 if i > 0 else i for i in before if i != 0])
    for _ in range(3):
        idx = pl.advance(auto=True)
        assert idx is not None and 0 <= idx < len(pl.tracks)


def test_remove_out_of_range_is_noop():
    pl = Playlist(make(2))
    assert pl.remove(-1) is None
    assert pl.remove(5) is None
    assert len(pl.tracks) == 2


def test_subtitle_is_always_the_folder_path():
    """列表副标题一律是目录路径（T76）。

    症状（用户报的）：同一个播放列表里，读到艺术家标签的行显示「某乐队」，
    没读到的行显示目录路径 —— 用户看到的就是"有的行有全路径、有的没有，显示不统一"。
    统一成目录之后，每一行都指得出"这首歌在哪"，同名曲目还能靠路径区分。
    """
    with_artist = Track(path="D:/music/A/AA.mp3", artist="某乐队")
    without = Track(path="D:/music/B/BB.mp3")
    assert with_artist.subtitle == os.path.dirname(with_artist.path)
    assert without.subtitle == os.path.dirname(without.path)
    assert "某乐队" not in with_artist.subtitle, "副标题不再随标签有没有而变脸"

