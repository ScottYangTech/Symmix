"""播放列表数据模型：曲目、播放模式、随机（洗牌）顺序。"""
from __future__ import annotations

import os
import random
from dataclasses import dataclass

from .util import format_time

MODE_SHUFFLE = "shuffle"
MODE_SEQUENTIAL = "sequential"
MODE_REPEAT_ALL = "repeat_all"
MODE_REPEAT_ONE = "repeat_one"
MODE_SINGLE = "single"

MODE_ORDER = [MODE_SHUFFLE, MODE_SEQUENTIAL, MODE_REPEAT_ALL, MODE_REPEAT_ONE, MODE_SINGLE]
MODE_LABELS = {
    MODE_SHUFFLE: "随机播放",
    MODE_SEQUENTIAL: "顺序播放",
    MODE_REPEAT_ALL: "列表循环",
    MODE_REPEAT_ONE: "单曲循环",
    MODE_SINGLE: "单曲播放",
}
MODE_ICONS = {
    MODE_SHUFFLE: "🔀",
    MODE_SEQUENTIAL: "➡",
    MODE_REPEAT_ALL: "🔁",
    MODE_REPEAT_ONE: "🔂",
    MODE_SINGLE: "⏏",
}

# 主播放列表的显示排序（只改变列表顺序，不改任何文件 / 自建歌单记录）。
SORT_DEFAULT = "default"
SORT_TITLE = "title"
SORT_ARTIST = "artist"
SORT_DURATION = "duration"
SORT_ALBUM = "album"
SORT_GENRE = "genre"
SORT_YEAR = "year"
SORT_ORDER = [
    SORT_DEFAULT, SORT_TITLE, SORT_ARTIST, SORT_DURATION,
    SORT_ALBUM, SORT_GENRE, SORT_YEAR,
]
SORT_LABELS = {
    SORT_DEFAULT: "默认顺序（目录 + 文件名）",
    SORT_TITLE: "按标题",
    SORT_ARTIST: "按艺术家",
    SORT_DURATION: "按时长",
    SORT_ALBUM: "按唱片集",
    SORT_GENRE: "按流派",
    SORT_YEAR: "按年份",
}


SORT_ARROW_ASC = "↑"
SORT_ARROW_DESC = "↓"


def normalize_sort(mode) -> str:
    value = str(mode or "").strip().lower()
    return value if value in SORT_LABELS else SORT_DEFAULT


def sort_label(mode=SORT_DEFAULT, descending=False) -> str:
    """下拉框里的选项文字：排序名后面带 ↑（正序）/ ↓（倒序）。"""
    arrow = SORT_ARROW_DESC if descending else SORT_ARROW_ASC
    return f"{SORT_LABELS[normalize_sort(mode)]} {arrow}"


def sort_choices():
    """下拉框的全部选项：每个排序方式都给出正序、倒序两项。"""
    return [(mode, desc) for mode in SORT_ORDER for desc in (False, True)]


def sort_choice_key(mode=SORT_DEFAULT, descending=False) -> str:
    """下拉框 itemData 的稳定键；`mode` 本身仍表示正序，保持配置兼容。"""
    mode = normalize_sort(mode)
    return f"{mode}:desc" if descending else mode


def parse_sort_choice(value) -> tuple[str, bool]:
    raw = str(value or "").strip().lower()
    if raw.endswith(":desc"):
        return normalize_sort(raw[:-5]), True
    if raw.endswith(":asc"):
        return normalize_sort(raw[:-4]), False
    return normalize_sort(raw), False


def _sort_text(value) -> tuple[bool, str]:
    text = str(value or "").strip()
    return (not bool(text), text.casefold())


def sort_tracks(tracks, mode=SORT_DEFAULT, *, descending=False):
    """按显示模式返回排好序的新列表（稳定排序；空值排在最后）。

    默认顺序是**目录 + 文件名**（完整路径小写比较），和扫描出来的列表顺序一致。
    `descending=True` 只反转有值的条目，缺标题 / 缺艺术家 / 时长为 0 等空值
    在正序和倒序里都留在最后 —— 倒序时把「没有标签的歌」顶到最前面会误导用户。
    这只用于「全部 / 收藏」视图；自建歌单有用户亲手拖动出来的顺序，永远不经过这里。
    """
    mode = normalize_sort(mode)
    descending = bool(descending)
    items = list(tracks or [])
    if mode == SORT_DEFAULT:
        return sorted(
            items,
            key=lambda t: os.path.normcase(os.path.abspath(t.path)).lower(),
            reverse=descending,
        )
    def text_key(value, *tiebreakers):
        missing, text = _sort_text(value)
        return (missing, text, *(_sort_text(item)[1] for item in tiebreakers))

    if mode == SORT_TITLE:
        key_fn = lambda t: text_key(t.title, t.path)
    elif mode == SORT_ARTIST:
        key_fn = lambda t: text_key(t.artist, t.title, t.path)
    elif mode == SORT_DURATION:
        def key_fn(t):
            value = float(t.duration or 0.0)
            return (value <= 0.0, value, _sort_text(t.title)[1], _sort_text(t.path)[1])
    elif mode == SORT_ALBUM:
        key_fn = lambda t: text_key(t.album, t.title, t.path)
    elif mode == SORT_GENRE:
        key_fn = lambda t: text_key(t.genre, t.title, t.path)
    elif mode == SORT_YEAR:
        def key_fn(t):
            raw = str(t.year or "").strip()
            digits = "".join(ch for ch in raw if ch.isdigit())
            return (not bool(digits), int(digits) if digits else 999999, _sort_text(t.title)[1])
    else:
        return items
    present: list = []
    missing: list = []
    for track in items:
        (missing if key_fn(track)[0] else present).append(track)
    present.sort(key=key_fn, reverse=descending)
    missing.sort(key=key_fn)
    return present + missing


@dataclass
class Track:
    path: str
    title: str = ""
    artist: str = ""
    duration: float = 0.0
    album: str = ""
    genre: str = ""
    year: str = ""

    def __post_init__(self) -> None:
        if not self.title:
            self.title = os.path.splitext(os.path.basename(self.path))[0]

    @property
    def duration_text(self) -> str:
        return format_time(self.duration) if self.duration else "--:--"

    @property
    def subtitle(self) -> str:
        # 副标题一律是**目录路径**，不再先看艺术家（T76）。
        # 原来写的是 `self.artist or os.path.dirname(self.path)`：读到艺术家标签的那些行
        # 显示「艺术家」，读不到的显示目录 —— 同一个列表里两种长相，用户以为是 bug
        # （"有的时候能显示完整路径，有的时候有部分没显示，显示不统一"）。
        # 而且艺术家信息本来就常常缺失 / 混杂（文件名里带 -、feat. 等等），
        # 只有目录才是"这首歌在哪"的唯一稳定答案，同名曲目也靠它区分。
        return os.path.dirname(self.path)


class Playlist:
    """管理曲目集合 + 当前曲目 + 各种播放模式。

    随机模式的语义：维护一条洗牌后的顺序队列，一轮之内不重复；
    一轮放完后重新洗牌，并保证新的一轮不会以刚放完的那首开头。
    """

    def __init__(self, tracks: list[Track] | None = None, mode: str = MODE_SHUFFLE) -> None:
        self._tracks: list[Track] = list(tracks or [])
        self.mode = mode if mode in MODE_ORDER else MODE_SHUFFLE
        self.current_index: int | None = None
        self._order: list[int] = []
        self._order_pos: int = 0
        if self._tracks:
            self._reshuffle()

    # ---------- 集合 ----------
    @property
    def tracks(self) -> list[Track]:
        return self._tracks

    def __len__(self) -> int:
        return len(self._tracks)

    @property
    def current(self) -> Track | None:
        if self.current_index is None or not (0 <= self.current_index < len(self._tracks)):
            return None
        return self._tracks[self.current_index]

    def set_tracks(self, tracks: list[Track], *, keep_current: bool = True) -> None:
        current_path = self.current.path if (keep_current and self.current) else None
        self._tracks = list(tracks)
        self._order = []
        self._order_pos = 0
        if not self._tracks:
            self.current_index = None
            return
        self._reshuffle()
        if current_path:
            idx = self.index_of(current_path)
            self.current_index = idx
            if idx is not None:
                self.set_current(idx)
            return
        self.current_index = None

    def index_of(self, path: str) -> int | None:
        target = os.path.normcase(os.path.abspath(path))
        for i, t in enumerate(self._tracks):
            if os.path.normcase(os.path.abspath(t.path)) == target:
                return i
        return None

    def remove(self, index: int) -> Track | None:
        """移除某一首（文件被物理删除后同步用），保持当前曲目和随机顺序的合理性。"""
        if not (0 <= index < len(self._tracks)):
            return None
        removed = self._tracks.pop(index)
        n = len(self._tracks)

        # 随机顺序里同步去掉这一项，并把它后面的索引前移
        self._order = [i - 1 if i > index else i for i in self._order if i != index]
        self._order_pos = max(0, min(self._order_pos, len(self._order)))

        cur = self.current_index
        if cur is not None:
            if cur == index:
                # 删掉的就是当前这首：落到原来的下一位，越界则退到最后一首
                self.current_index = index if index < n else (n - 1 if n else None)
            elif cur > index:
                self.current_index = cur - 1

        if not self._tracks:
            self._tracks = []
            self._order = []
            self._order_pos = 0
            self.current_index = None
        return removed

    def search(self, text: str) -> list[int]:
        """按标题 / 艺术家 / 唱片集 / 流派 / 年份 / 路径做简单过滤（T136），返回索引。"""
        text = (text or "").strip().lower()
        if not text:
            return list(range(len(self._tracks)))
        out = []
        for i, t in enumerate(self._tracks):
            hay = (
                f"{t.title} {t.artist} {getattr(t, 'album', '')} "
                f"{getattr(t, 'genre', '')} {getattr(t, 'year', '')} {t.path}"
            ).lower()
            if text in hay:
                out.append(i)
        return out

    # ---------- 随机顺序 ----------
    def _reshuffle(self, start_after: int | None = None) -> None:
        n = len(self._tracks)
        order = list(range(n))
        random.shuffle(order)
        if n > 1 and start_after is not None and order[0] == start_after:
            order.append(order.pop(0))
        self._order = order
        self._order_pos = 0

    @property
    def shuffle_order(self) -> list[int]:
        return list(self._order)

    def set_current(self, index: int | None) -> None:
        """用户显式选了一首：以它作为新一轮的起点，其余曲目重新洗牌。

        这样保证"随机播放时，一轮之内不会重复"，符合直觉。
        """
        self.current_index = index
        if index is None or not self._tracks:
            return
        rest = [i for i in range(len(self._tracks)) if i != index]
        random.shuffle(rest)
        self._order = [index] + rest
        self._order_pos = 1

    def advance(self, *, auto: bool = False) -> int | None:
        """按当前模式前进到下一首，并把 current_index 更新过去。"""
        idx = self.next_index(auto=auto)
        if idx is not None:
            self.current_index = idx
        return idx

    def retreat(self) -> int | None:
        idx = self.prev_index()
        if idx is not None:
            self.current_index = idx
        return idx


    # ---------- 前进 / 后退 ----------
    def next_index(self, *, auto: bool = False) -> int | None:
        """auto=True 表示“当前这首放完了”，False 表示用户点了下一首。"""
        n = len(self._tracks)
        if n == 0:
            return None
        i = self.current_index
        if i is None:
            # 还没播过任何一首：随机模式从洗牌队列的头开始，其余模式就是列表第一首。
            # （`_order` 在任何模式下都存着一份洗牌顺序，顺序模式拿它当队首会随机起头，
            #   跟 `play_current_or_first()` 实际播的第 0 首对不上，见 TROUBLESHOOTING T25。）
            if self.mode == MODE_SHUFFLE and self._order:
                return self._order[0]
            return 0

        if self.mode == MODE_REPEAT_ONE:
            return i if auto else self._linear(i, allow_wrap=True)
        if self.mode == MODE_SINGLE:
            return None if auto else self._linear(i, allow_wrap=False)
        if self.mode == MODE_SHUFFLE:
            if self._order_pos >= n:
                self._reshuffle(start_after=i)
            if self._order_pos >= n:
                return None
            idx = self._order[self._order_pos]
            self._order_pos += 1
            return idx if idx != i else self.next_index(auto=auto)
        return self._linear(i, allow_wrap=self.mode == MODE_REPEAT_ALL)

    def _linear(self, i: int, *, allow_wrap: bool) -> int | None:
        n = len(self._tracks)
        if i + 1 < n:
            return i + 1
        return 0 if (allow_wrap and n) else None

    def prev_index(self) -> int | None:
        n = len(self._tracks)
        if n == 0:
            return None
        i = self.current_index
        if i is None:
            return None
        if self.mode == MODE_SHUFFLE:
            try:
                pos = self._order.index(i)
            except ValueError:
                return random.choice([x for x in range(n) if x != i]) if n > 1 else i
            if pos > 0:
                self._order_pos = pos - 1
                return self._order[pos - 1]
            others = [x for x in range(n) if x != i]
            return random.choice(others) if others else i
        if i - 1 >= 0:
            return i - 1
        return n - 1 if self.mode in (MODE_REPEAT_ALL, MODE_REPEAT_ONE) else 0

    def peek_next(self, count: int = 2) -> list[int]:
        """**看一眼**接下来会放哪几首（不动播放状态，不改随机顺序的游标）。

        这一步是纯查询：主界面下方那两行"下一首 / 下下首"预览靠它取曲目，
        所以绝对不能有副作用 —— 否则每刷新一次预览就等于替用户按了一次「下一首」。

        语义与 `next_index(auto=False)`（用户点下一首）一致：
        * 随机：沿洗牌队列往后数，跳过当前这首；一轮数完就按下一轮的顺序接着数
          （新一轮会重新洗牌，这里只能给个近似，反正每次切歌都会重算）；
        * 单曲循环 / 列表循环：会绕回列表开头；顺序播放 / 单曲播放：到末尾就没有了。
        """
        n = len(self._tracks)
        if n <= 0 or count <= 0:
            return []

        cur = self.current_index
        out: list[int] = []
        if cur is None:                      # 还没开始播：接下来就是队列第一首
            # 和 `next_index()` 保持同一个"队首"语义：随机模式是洗牌队列的头，
            # 其余模式是列表第 0 首（`_order` 在顺序模式下也是洗过的，不能拿来当队首，
            # 否则预览会随机起头、还常常凑不满一行 —— 见 TROUBLESHOOTING T25）。
            if self.mode == MODE_SHUFFLE and self._order:
                cur = self._order[0]
            else:
                cur = 0
            out.append(cur)

        if self.mode == MODE_SHUFFLE:
            pos = self._order_pos
            for _ in range(n * 2 + count):    # 上限兜底，防止数据异常时死循环
                if len(out) >= count:
                    break
                if pos >= n:
                    pos = 0                   # 一轮放完：按下一轮的顺序预览
                if not self._order:
                    break
                idx = self._order[pos]
                pos += 1
                if idx == cur:
                    continue
                out.append(idx)
                cur = idx
            return out

        wrap = self.mode in (MODE_REPEAT_ALL, MODE_REPEAT_ONE)
        idx = cur
        for _ in range(n * 2 + count):
            if len(out) >= count:
                break
            if idx + 1 < n:
                idx += 1
            elif wrap:
                idx = 0
            else:
                break
            out.append(idx)
        return out

    def cycle_mode(self) -> str:
        idx = MODE_ORDER.index(self.mode) if self.mode in MODE_ORDER else 0
        self.mode = MODE_ORDER[(idx + 1) % len(MODE_ORDER)]
        return self.mode

    def total_duration(self) -> float:
        return sum(t.duration or 0.0 for t in self._tracks)


