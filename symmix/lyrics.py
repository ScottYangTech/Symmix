"""歌词：找文件、认编码、解析时间轴、算"汇总目录"里的镜像路径。

这一层是**纯领域逻辑**：不 import Qt、不读 `config.json`、不拼中文句子
（句子一律由界面层用 `trf()` 拼，见不变量 13）。三件事各归各：

* **找** —— `find_sidecar()`：歌曲旁边有没有 `歌名.lrc` / `.srt` / `.txt`
  （大小写不敏感：`Song.LRC` 也算）。**只读**，绝不往音乐目录写任何东西；
* **解** —— `decode_bytes()` / `parse_lrc()` / `parse_srt()` / `parse_plain()`：
  中文 `.lrc` 里 GBK 存量很大，先认 BOM，再严格 UTF-8，最后 GB18030 兜底；
* **放** —— `mirror_rel_path()`：所有歌词抄进程序自己的 `<程序目录>\\data\\lyrics\\`，
  并且**保留源文件的目录结构**（`D:\\Music\\人物N\\歌曲H.mp3` →
  `lyrics\\music\\D\\Music\\人物N\\歌曲H.lrc`），用户打开这个文件夹就像打开曲库一样。

为什么歌词一定要汇总到我们自己的目录（用户定的）：① 音乐目录可能在 NAS / 只读盘上；
② 用户的目录布局是他自己整理的，我们多塞一个 `.lrc` 就是破坏（同 T108「源文件原地不动」）；
③ 生成 / 导入的歌词质量参差，混进源目录后用户分不清哪份是自己精挑的。
源目录里**已经有**的歌词只读、不搬、不改名 —— 只是抄一份镜像进来。

时间轴语义（LRC 的全部意义就在这里）：
``[mm:ss.xx]`` 一行一词，`[offset:±毫秒]` 是**全局微调**（正数表示"歌词要提前出现"，
即把所有时间戳减去这个值 —— 和主流播放器的口径一致）。
一行里堆多个时间标签表示同一句要重复出现（副歌），解析时展开成多条。
增强型 LRC 的 `<mm:ss.xx>` 词级标签**先忽略**（只按行显示）：
做逐字高亮要重画一版，收益远不如先把行级做扎实。
"""
from __future__ import annotations

import os
import re
from bisect import bisect_right
from dataclasses import dataclass, field

# 汇总目录的名字：`<程序目录>\data\lyrics`（见 lyrics_store.LyricsStore）。
LYRICS_DIRNAME = "lyrics"
# 歌曲旁边认的歌词后缀，**顺序即优先级**（.lrc 带时间轴，最优先）。
SIDECAR_EXTS = (".lrc", ".srt", ".txt")
# 汇总目录里的默认后缀：不管来源是 .txt 还是内嵌标签，落盘统一写 `.lrc`
# （全库一个后缀才好批量处理；来源是 sidecar `.lrc` 时是**原样拷贝字节**，不重新序列化）。
MIRROR_EXT = ".lrc"

# `[mm:ss]` / `[mm:ss.xx]` / `[mm:ss.xxx]` / `[mm:ss:xx]`（最后一种在老文件里见过，
# 冒号当小数点用）。分钟最多 4 位（超过 99 分钟的现场版确实存在）。
_LRC_TIME = re.compile(r"\[(\d{1,4}):([0-5]?\d)(?:[.:](\d{1,3}))?\]")
# `[ti:标题]` / `[ar:艺术家]` / `[al:专辑]` / `[by:制作]` / `[length:03:12]`
_LRC_META = re.compile(r"^\[([A-Za-z_]+):(.*)\]$")
# 增强型 LRC 的词级标签：解析时直接丢掉，不参与行级时间。
_WORD_TAG = re.compile(r"<\d{1,4}:\d{1,2}(?:[.:]\d{1,3})?>")
# `[offset:+250]`：正数 = 歌词提前 250 毫秒。
_OFFSET = re.compile(r"^\[\s*offset\s*:\s*([+-]?\d+)\s*\]$", re.IGNORECASE)
# SRT 的 `00:00:01,000 --> 00:00:04,000`
_SRT_TIME = re.compile(
    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*"
    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})"
)
# SRT 里常见的内联样式标签 `<i>` `<b>` `<font color=…>`：显示时不要它们。
_SRT_TAG = re.compile(r"<[^>]{1,40}>")

# 镜像路径的安全上限：Windows 默认 MAX_PATH 是 260，留出文件名和 `index.json` 的余量。
MAX_MIRROR_PATH = 240
# 盘符根 / UNC 都要在镜像里有一个合法的目录名（`D:` 里的冒号不能直接用）。
_UNC_DIR = "_unc"
_LONG_DIR = "_long"
_ILLEGAL_CHARS = set('<>:"|?*')
# Windows 保留设备名：`CON.lrc` 这种文件根本创建不出来，追加一个下划线避开。
_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


@dataclass(frozen=True)
class LyricLine:
    """一行歌词：`time` 是秒（无时间轴时为 0），`text` 是要显示的那句话。"""

    time: float
    text: str


@dataclass
class Lyrics:
    """一份解析好的歌词。

    `timed=False` 表示"没有时间轴"（`.txt` / 内嵌 `USLT`）：只能整段静态显示，
    不滚动、不高亮 —— 但这首歌**有词**，界面上不该说"没有歌词"。
    """

    lines: list[LyricLine] = field(default_factory=list)
    timed: bool = True
    source: str = ""
    meta: dict[str, str] = field(default_factory=dict)
    # 每帧都去 `[ln.time for ln in lines]` 会白白分配一批列表；算一次就够。
    _times: list[float] | None = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        self.lines = [ln for ln in self.lines if isinstance(ln, LyricLine)]

    @property
    def empty(self) -> bool:
        return not any(ln.text.strip() for ln in self.lines)

    def line_at(self, seconds: float) -> int:
        """当前该高亮第几行（最后一个 `time <= seconds` 的下标）。

        -1 表示"还没唱到第一行"（前奏）：面板从第 0 行开始显示、只是不高亮。
        无时间轴的歌词恒为 0（静态显示时第一行就是"当前行"）。
        """
        if not self.lines:
            return -1
        if not self.timed:
            return 0
        if self._times is None:
            self._times = [ln.time for ln in self.lines]
        try:
            pos = max(0.0, float(seconds))
        except (TypeError, ValueError):
            pos = 0.0
        return bisect_right(self._times, pos) - 1

    def text_at(self, seconds: float) -> str:
        idx = self.line_at(seconds)
        return self.lines[idx].text if 0 <= idx < len(self.lines) else ""

    def plain_text(self) -> str:
        """整段文字（给"另存为 / 复制"用；`.txt` 也走这里）。"""
        return "\n".join(ln.text for ln in self.lines)


def _fraction(text: str | None) -> float:
    """.5 / .50 / .500 → 0.5 秒（按小数位补齐，不按字符猜）。"""
    if not text:
        return 0.0
    return int(text) / (10 ** len(text))


def _stamp(minutes: str, seconds: str, fraction: str | None) -> float:
    return int(minutes) * 60 + int(seconds) + _fraction(fraction)


# 内嵌 / 旁挂歌词里常见的"纯音乐声明"：只写了这一句（外加一行标题 / 歌手），
# 并不是真歌词。用户实测《示例歌曲N（吉他曲）》的 USLT 就是
# 「歌名 - 歌手」+「此歌曲为纯音乐请欣赏」两行，程序把它当歌词显示出来，
# 行尾还亮着歌词图标。识别成纯音乐后，图标和面板那句纯音乐说明才对得上。
_INSTRUMENTAL_NOTICE = re.compile(
    r"^(?:"
    # T166：LRCLIB 给纯音乐曲目的记录写的是 `This track is instrumental`（也认
    # `This is instrumental` / `Instrumental track` / `Instrumental version` 与句末句点）。
    r"(?:this\s+(?:(?:song|track)\s+)?is\s+)?instrumental(?:\s+(?:track|version))?"
    r"|(?:此|本|该|這|这)?(?:歌曲|曲目)?(?:是|为|為)?\s*"
    r"(?:纯音乐|純音樂)(?:\s*[，,。.!！]?\s*(?:请|請)?(?:欣赏|欣賞))?"
    r")[。.!！]?$",
    re.IGNORECASE,
)
# 标题行常见的「歌名 - 歌手」写法（横杠两边有空格；中文里的 `示例厂牌-示例歌曲N`
# 这种连写不算，它靠与 track title 比对来认）。
_TITLE_LINE_SEP = re.compile(r"\s[-–—~|｜]\s")


def is_instrumental_placeholder(
    lyrics: Lyrics | None, *, title: str = "", artist: str = ""
) -> bool:
    """这份"歌词"是不是只有一句纯音乐声明（外加标题 / 歌手行）？

    判据刻意收紧：必须至少有一行是完整的纯音乐声明，且**其余每一行**要么是
    标题 / 歌手（含 ` - ` 分隔或与传入的 title / artist 对得上），要么是空行。
    真歌词里某一句恰好唱到「纯音乐」不会被误判 —— 还有别的歌词行就不成立。
    """
    if lyrics is None:
        return False
    rows = [str(ln.text or "").strip() for ln in lyrics.lines]
    rows = [row for row in rows if row]
    if not rows:
        return False
    notices = [row for row in rows if _INSTRUMENTAL_NOTICE.match(row)]
    if not notices:
        return False
    others = [row for row in rows if row not in notices]
    if len(others) > 1:
        return False
    title_s = str(title or "").strip().lower()
    artist_s = str(artist or "").strip().lower()
    for row in others:
        low = row.lower()
        if title_s and (title_s in low or low in title_s):
            continue
        if artist_s and (artist_s in low or low in artist_s):
            continue
        if _TITLE_LINE_SEP.search(row):
            continue
        return False
    return True


def decode_bytes(raw: bytes) -> str:
    """按 BOM → UTF-8 → GB18030 → latin-1 的顺序解码歌词字节。

    为什么不是一句 `raw.decode("utf-8")`：中文 `.lrc` 里 GBK 存量极大
    （千千静听时代批量生产的那些），直接 UTF-8 会在**第一行就抛异常**，
    而这个功能的价值恰恰是"用户手里那堆老歌词能直接读"。
    顺序很重要：UTF-8 先试（严格模式），失败才落到 GB18030；
    GB18030 几乎什么都能解，所以它必须排在最后 —— 放前面会把乱码当成功。
    """
    if not raw:
        return ""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", "replace")
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", "replace")      # 带 BOM，字节序靠 BOM 自己说
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    try:
        return raw.decode("gb18030")
    except UnicodeDecodeError:
        return raw.decode("latin-1", "replace")


def read_text(path: str) -> str:
    """读一个歌词文件的全文（读不了返回空串 —— 缺一个歌词不该让播放流程中断）。"""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError:
        return ""
    text = decode_bytes(raw)
    # 有些文件用 \r 单独换行（老 Mac / 某些工具导出）
    return text.replace("\r\n", "\n").replace("\r", "\n")


def parse_lrc(text: str, *, source: str = "") -> Lyrics:
    """解析标准 / 增强型 LRC。

    规则（都是真实文件里见过的形态）：

    * 一行前面可以堆**多个**时间标签（副歌复用同一句），全部展开；
    * `[offset:+250]` 只管时间、不产生歌词行；正数 = 歌词提前；
    * `[ti:]` `[ar:]` 这类元数据收进 `meta`，不当歌词；
    * `<mm:ss.xx>` 词级标签丢掉（第一版只做行级）；
    * 有一行时间都没有、但确实有文字 → 当**无时间轴**歌词返回（同 `.txt`），
      而不是返回空 —— 只说"没词"会把用户的 `.lrc` 判死。
    """
    lines: list[LyricLine] = []
    meta: dict[str, str] = {}
    offset = 0.0
    loose: list[str] = []          # 没有时间标签的散行（有的文件头部有说明文字）
    for raw_line in (text or "").split("\n"):
        line = raw_line.strip()
        if not line:
            continue
        hit = _OFFSET.match(line)
        if hit:
            try:
                offset = -int(hit.group(1)) / 1000.0
            except ValueError:
                offset = 0.0
            continue
        times: list[float] = []
        rest = line
        while True:
            m = _LRC_TIME.match(rest)
            if not m:
                break
            times.append(_stamp(m.group(1), m.group(2), m.group(3)))
            rest = rest[m.end():]
        if times:
            body = _WORD_TAG.sub("", rest).strip()
            for stamp in times:
                lines.append(LyricLine(max(0.0, stamp + offset), body))
            continue
        m = _LRC_META.match(line)
        if m:
            meta[m.group(1).strip().lower()] = m.group(2).strip()
            continue
        loose.append(_WORD_TAG.sub("", line).strip())
    if not lines:
        # 一个时间标签都没有：当成无轴歌词整段显示（`.lrc` 后缀不代表一定有轴）
        body = [t for t in loose if t]
        return Lyrics(
            lines=[LyricLine(0.0, t) for t in body],
            timed=False,
            source=source,
            meta=meta,
        )
    lines.sort(key=lambda ln: ln.time)
    return Lyrics(lines=lines, timed=True, source=source, meta=meta)


def parse_srt(text: str, *, source: str = "") -> Lyrics:
    """解析 `.srt` 字幕成和时间轴歌词同一份结构（起点当这一句的时间）。"""
    lines: list[LyricLine] = []
    blocks = re.split(r"\n\s*\n", (text or "").strip())
    for block in blocks:
        rows = [r.strip() for r in block.split("\n") if r.strip()]
        if not rows:
            continue
        stamp_at = -1
        stamp: float = 0.0
        for i, row in enumerate(rows):
            m = _SRT_TIME.search(row)
            if m:
                stamp_at = i
                stamp = (
                    int(m.group(1)) * 3600
                    + int(m.group(2)) * 60
                    + int(m.group(3))
                    + _fraction(m.group(4))
                )
                break
        if stamp_at < 0:
            continue
        body = " ".join(_SRT_TAG.sub("", r).strip() for r in rows[stamp_at + 1:])
        body = body.strip()
        if body:
            lines.append(LyricLine(stamp, body))
    lines.sort(key=lambda ln: ln.time)
    return Lyrics(lines=lines, timed=bool(lines), source=source)


def parse_plain(text: str, *, source: str = "") -> Lyrics:
    """无时间轴的纯文本歌词：整段静态显示，一行一个 `LyricLine`（`time` 恒 0）。"""
    body = [row.strip() for row in (text or "").split("\n")]
    return Lyrics(
        lines=[LyricLine(0.0, row) for row in body if row],
        timed=False,
        source=source,
    )


def parse_auto(text: str, *, source: str = "") -> Lyrics:
    """按内容猜格式（后缀不可靠：`.lrc` 里可能一行时间都没有）。"""
    if "-->" in (text or "") and _SRT_TIME.search(text or ""):
        return parse_srt(text, source=source)
    if _LRC_TIME.search(text or ""):
        return parse_lrc(text, source=source)
    return parse_plain(text, source=source)


def load_file(path: str, *, source: str = "") -> Lyrics:
    """读 + 解析一个歌词文件；读不了返回空 `Lyrics`（不抛异常）。"""
    lyrics = parse_auto(read_text(path), source=source)
    if not lyrics.source:
        lyrics.source = source
    return lyrics


def to_lrc(lyrics: Lyrics, *, title: str = "", artist: str = "", by: str = "Symmix") -> str:
    """把歌词序列化成标准 LRC（识别结果 / 导入结果 / 内嵌标签落盘时用）。

    带 `[by:]` 是为了让用户一眼看出这份是程序生成的 —— 他没自己放歌词时
    看到这个标记就知道"这是机器听的，可能不准"，而不是以为原曲自带。
    """
    head: list[str] = []
    if title:
        head.append(f"[ti:{title}]")
    if artist:
        head.append(f"[ar:{artist}]")
    if by:
        head.append(f"[by:{by}]")
    body: list[str] = []
    if lyrics.timed:
        for line in lyrics.lines:
            total = max(0.0, float(line.time))
            minutes = int(total // 60)
            seconds = total - minutes * 60
            body.append(f"[{minutes:02d}:{seconds:05.2f}]{line.text}")
    else:
        body.extend(line.text for line in lyrics.lines)
    return "\n".join(head + body) + "\n"


def _cjk_count(text: str) -> int:
    return sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")


def repair_mojibake(text: str) -> str:
    """修 ID3 里\"声明成 Latin-1、实际是 GBK\"的文字（T120）。

    实测：《歌曲C》那个 MP3 的 `TEXT` 帧里装着整份带时间轴的歌词，但 ID3v2.3
    的编码位写的是 Latin-1，`mutagen` 老老实实按 Latin-1 解出来就是
    `ÌúÑªµ¤ÐÄ - ÂÞÎÄ&ÕçÄÝ`。直接拿去显示等于乱码，而库里这类老文件并不少
    （千千静听 / 酷我时代的批量标签都是这么写的）。
    只在\"解出来汉字更多\"时才替换：真 Latin-1 文本（英文 / 法文）不会被改坏。
    """
    try:
        raw = str(text or "").encode("latin-1")
    except UnicodeEncodeError:
        return str(text or "")
    try:
        decoded = raw.decode("gb18030")
    except UnicodeDecodeError:
        return str(text or "")
    return decoded if _cjk_count(decoded) > _cjk_count(str(text or "")) else str(text or "")


def read_embedded(path: str) -> Lyrics | None:
    """读音频文件里的内嵌歌词：ID3 `USLT` / `SYLT` / 带时间轴的 `TEXT`、FLAC `LYRICS`、MP4 `©lyr`。

    内嵌歌词是\"用户什么都不用做就有词\"的那一档，`mutagen` 本来就在依赖里
    （读标签用的同一个库），所以这一档是白送的。读不到返回 `None`。
    任何异常都吞掉：一个坏标签不该让整个歌词流程失败。

    `TEXT` 那一档是 T120 补的：它本来是\"作词者\"字段，但酷我 / 千千静听时代
    很多文件把整份 LRC 塞在这里。只在**确实带时间轴**时才当真（否则一个作者名
    会被当成一句歌词）；顺带修 Latin-1 声明的 GBK 乱码（`repair_mojibake()`）。
    """
    if not path or not os.path.isfile(path):
        return None
    try:
        import mutagen
    except Exception:            # pragma: no cover - mutagen 是硬依赖，装不上就是打包坏了
        return None
    try:
        audio = mutagen.File(path)
    except Exception:
        return None
    if audio is None:
        return None
    # --- ID3（mp3）：USLT 无时间轴、SYLT 有时间轴（少见）
    tags = getattr(audio, "tags", None)
    if tags is not None and hasattr(tags, "keys"):
        try:
            for key in list(tags.keys()):
                if not str(key).startswith("USLT"):
                    continue
                frame = tags[key]
                text = getattr(frame, "text", "")
                if isinstance(text, list):
                    text = "\n".join(str(t) for t in text)
                text = repair_mojibake(str(text or "").strip())
                if text:
                    # USLT 的语义是“无同步歌词”，但现实里很多文件（例如部分中文
                    # MP3）把整份带 `[mm:ss.xx]` 的 LRC 塞进了 USLT。只要内容里
                    # 真的有时间轴就按 LRC 解析，不能再一律当静态文本 —— 那会让
                    # 歌词卡片永远停在原地、编辑窗口也看不到时间点（T122 续）。
                    if _LRC_TIME.search(text):
                        parsed = parse_auto(text, source="embedded")
                        if not parsed.empty:
                            return parsed
                    lines = [LyricLine(0.0, row) for row in text.split("\n") if row.strip()]
                    return Lyrics(lines=lines, timed=False, source="embedded")
        except Exception:
            pass
        # --- SYLT：`[(文字, 毫秒)]`（极少见，但读到了就该用）
        try:
            for key in list(tags.keys()):
                if not str(key).startswith("SYLT"):
                    continue
                frame = tags[key]
                rows = getattr(frame, "text", None) or []
                lines = []
                for row in rows:
                    if isinstance(row, (tuple, list)) and len(row) >= 2:
                        lines.append(LyricLine(max(0.0, float(row[1]) / 1000.0), str(row[0])))
                if lines:
                    return Lyrics(lines=lines, timed=True, source="embedded")
        except Exception:
            pass
        # --- TEXT / 其他文本帧：只认**带 LRC 时间轴**的那份（酷我时代的常见写法）
        try:
            for key in list(tags.keys()):
                try:
                    frame = tags[key]
                except Exception:
                    continue
                text = getattr(frame, "text", "")
                if not text or isinstance(text, (bytes, bytearray)):
                    continue
                if isinstance(text, (list, tuple)):
                    if any(isinstance(row, (tuple, list)) for row in text):
                        continue
                    text = "\n".join(str(row) for row in text)
                text = repair_mojibake(str(text))
                if len(text) < 20 or not _LRC_TIME.search(text):
                    continue
                parsed = parse_auto(text, source="embedded")
                if not parsed.empty and parsed.timed:
                    return parsed
        except Exception:
            pass

    # --- FLAC / Vorbis comment
    try:
        for key, value in (audio.tags or {}).items():
            if str(key).lower() not in ("lyrics", "unsyncedlyrics", "lyric"):
                continue
            text = "\n".join(value) if isinstance(value, list) else str(value)
            parsed = parse_auto(str(text), source="embedded")
            if not parsed.empty:
                return parsed
    except Exception:
        pass
    # --- MP4 `©lyr`：mutagen 会把它解成字符串
    try:
        for key in ("\xa9lyr", "lyrics"):
            value = audio.get(key) if hasattr(audio, "get") else None
            if not value:
                continue
            text = value[0] if isinstance(value, list) and value else value
            parsed = parse_auto(str(text), source="embedded")
            if not parsed.empty:
                return parsed
    except Exception:
        pass
    return None


def _safe_segment(segment: str) -> str:
    """把一截路径变成 Windows 上真能创建出来的名字。

    三件事：① 去掉 `<>:"|?*` 和控制字符（`D:` 的冒号不能进路径）；
    ② 去掉结尾的点和空格（Windows 会静默吃掉，`abd.` 和 `abd` 会撞名）；
    ③ 保留设备名（`CON` / `COM1`）追加下划线 —— 否则那个文件根本建不出来。
    """
    out = "".join(ch for ch in segment if ch not in _ILLEGAL_CHARS and ord(ch) >= 32)
    out = out.strip().rstrip(".")
    if not out:
        out = "_"
    if out.split(".")[0].upper() in _RESERVED_NAMES:
        out += "_"
    return out


def mirror_rel_path(audio_path: str, *, ext: str = MIRROR_EXT) -> str:
    """算出这首歌的歌词在汇总目录里的**相对路径**（总是 `/` 分隔）。

    形态（用户定的）：`music/<盘符>/<原目录…>/<歌名>.lrc`，
    例如 `D:\\Music\\人物N\\歌曲H.flac` → `music/D/Music/人物N/歌曲H.lrc`。
    为什么保留整条目录：用户自己的曲库是按专辑 / 歌手分层的，汇总目录里
    保持同样的层级，他打开 `lyrics\\music\\D\\...` 就能一路找到那首歌，
    而且**同名不同目录**的两首歌不会互相顶掉（这是扁平目录做不到的）。

    UNC 路径（`\\\\NAS\\share\\a.mp3`）的第一级目录叫 `_unc`：
    服务器名 + 共享名两个都是路径分段，不能有冒号、也不能和盘符混淆。
    """
    raw = os.path.abspath(str(audio_path or ""))
    drive, rest = os.path.splitdrive(raw)
    stem = os.path.splitext(os.path.basename(raw))[0] or "untitled"
    parts: list[str] = ["music"]
    if drive.startswith("\\\\"):
        server = [p for p in drive.lstrip("\\").split("\\") if p]
        parts.append(_UNC_DIR)
        parts.extend(_safe_segment(p) for p in server)
    else:
        letter = drive.rstrip(":") or "_"
        parts.append(_safe_segment(letter))
    for seg in rest.split("\\"):
        if seg:
            parts.append(_safe_segment(seg))
    parts[-1] = _safe_segment(stem) + ext
    return "/".join(parts)


def convert_lyric_text(text: str, transform) -> str:  # noqa: ANN001 - callable(str) -> str
    """只转换歌词正文、原样保留 LRC 结构（T135）。

    手动「繁简体转换」要守住的东西：时间标签（一行多个也不打散）、`[ti:]` / `[ar:]`
    这类元数据、`[offset:]`、换行与缩进、增强型 LRC 的词级标签位置，一个都不许动 ——
    只把**显示出来的那句词**交给 `transform`。没有时间标签的散行 / 纯文本整行转换；
    元数据行不转（那是标签，不是歌词）。
    """
    raw = str(text or "")
    if not raw:
        return ""
    out: list[str] = []
    for line in raw.split("\n"):
        stripped = line.strip()
        if not stripped or _LRC_META.match(stripped) or _OFFSET.match(stripped):
            out.append(line)
            continue
        cut = len(line) - len(line.lstrip())
        prefix = line[:cut]
        rest = line[cut:]
        tags = ""
        while True:
            hit = _LRC_TIME.match(rest)
            if not hit:
                break
            tags += hit.group(0)
            rest = rest[hit.end():]
        body = update_body = rest
        try:
            update_body = str(transform(body))
        except Exception:            # pragma: no cover - 纯函数不该抛，兜一层不毁结构
            update_body = body
        out.append(prefix + tags + update_body)
    return "\n".join(out)


def edited_rel_path(rel: str) -> str:
    """用户手改副本的相对路径：`.../歌名.lrc` → `.../歌名.edited.lrc`（T121 续）。

    程序生成 / 抄进来的原版留在原路径不动；用户改的那份另存一个副本，并把它
    记成当前生效 (`index.json` 的 `rel`)。这样「恢复原来歌词」只要把 `rel`
    指回原版即可，原版从来没有被覆盖过。
    """
    value = str(rel or "").replace("\\", "/")
    base, ext = os.path.splitext(value)
    return f"{base}.edited{ext or MIRROR_EXT}"


def mirror_path(root: str, audio_path: str, *, ext: str = MIRROR_EXT) -> str:
    """`mirror_rel_path()` 的绝对路径版本。

    整条路径超过 `MAX_MIRROR_PATH` 时改用 `_long/<sha1前16位>.lrc`：
    真实存在的超长曲名（整张专辑压成一首、文件名带一整段介绍）会让
    `open()` 直接报 `OSError`，而用户看到的是"歌词存不进去"。
    哈希只取路径的一部分，足够避免撞名；对照表里记着原始音频路径，
    所以这个"看不懂的文件名"永远能反查回去。
    """
    import hashlib

    root = os.path.abspath(str(root or "."))
    full = os.path.join(root, *mirror_rel_path(audio_path, ext=ext).split("/"))
    if len(full) <= MAX_MIRROR_PATH:
        return full
    raw = os.path.normcase(os.path.abspath(str(audio_path or "")))
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]
    return os.path.join(root, _LONG_DIR, digest + ext)


def find_sidecars(audio_path: str) -> list[str]:
    """歌曲旁边**所有**同名歌词文件（`.lrc` / `.srt` / `.txt`，按优先级排序）。

    大小写不敏感：`Song.LRC` 也要认（Windows 上常见，用户重命名时不会注意）。
    做法是"先按原样试一次，没有才列目录比对" —— 列目录在几千首的批量扫描里
    是白花的钱，绝大多数歌旁边根本没有歌词。
    """
    if not audio_path:
        return []
    base, _ = os.path.splitext(str(audio_path))
    found: list[str] = []
    for ext in SIDECAR_EXTS:
        candidate = base + ext
        if os.path.isfile(candidate):
            found.append(candidate)
    folder = os.path.dirname(str(audio_path))
    stem = os.path.basename(base).casefold()
    try:
        names = sorted(os.listdir(folder or "."))
    except OSError:
        names = []
    for ext in SIDECAR_EXTS:
        for name in names:
            root, suffix = os.path.splitext(name)
            if suffix.casefold() != ext or root.casefold() != stem:
                continue
            path = os.path.join(folder, name)
            if os.path.isfile(path) and path not in found:
                found.append(path)
    return found


def find_sidecar(audio_path: str) -> str:
    """优先级最高的那个同名歌词文件（没有就返回空串）。"""
    found = find_sidecars(audio_path)
    return found[0] if found else ""


# 本地来源的固定优先级（T154）：内嵌 → 旁边文件 → 参考歌词目录。
# 字符串和 `lyrics_store.STATE_*` 同名，但这一层不 import store（避免循环依赖）。
LOCAL_KIND_EMBEDDED = "embedded"
LOCAL_KIND_SIDECAR = "sidecar"
LOCAL_KIND_REFERENCE = "reference"
LOCAL_KINDS = (LOCAL_KIND_EMBEDDED, LOCAL_KIND_SIDECAR, LOCAL_KIND_REFERENCE)


@dataclass(frozen=True)
class LocalLyricsSource:
    """一份可用的本地歌词来源（只读探测结果，不包含任何写入动作）。"""

    kind: str
    path: str
    name: str = ""
    timed: bool = False
    lines: int = 0
    placeholder: bool = False

    @property
    def key(self) -> str:
        """稳定的身份键：`kind:规范化绝对路径`（大小写不敏感）。"""
        raw = os.path.normcase(os.path.abspath(str(self.path or "")))
        return f"{self.kind}:{raw}"

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "path": self.path,
            "name": self.name,
            "timed": bool(self.timed),
            "lines": int(self.lines),
            "key": self.key,
        }


def _local_source_from_lyrics(
    kind: str,
    path: str,
    parsed: Lyrics | None,
    *,
    title: str = "",
    artist: str = "",
) -> LocalLyricsSource | None:
    if parsed is None or parsed.empty:
        return None
    name = os.path.basename(str(path or ""))
    return LocalLyricsSource(
        kind=kind,
        path=str(path or ""),
        name=name,
        timed=bool(parsed.timed),
        lines=len(parsed.lines),
        placeholder=bool(is_instrumental_placeholder(parsed, title=title, artist=artist)),
    )


def collect_local_lyrics_sources(
    audio_path: str,
    *,
    title: str = "",
    artist: str = "",
    reference_path: str | None = None,
    reference_root: str = "",
    reference_index: dict | None = None,
) -> list[LocalLyricsSource]:
    """按固定顺序列出这首歌的**全部**本地歌词来源（只读）。

    顺序是 T154 定死的：**内嵌 → 歌曲旁边同名文件（.lrc / .srt / .txt）→
    参考歌词目录**。同一档里有几份就列几份（例如同时有 `song.lrc` 和
    `song.srt`），由调用方决定“只有一份就直接用 / 多份让用户选”。
    纯音乐声明也会列出来（`placeholder=True`），调用方据此决定是否标纯音乐；
    空文件 / 读不出来的文件不列。
    """
    out: list[LocalLyricsSource] = []
    audio = str(audio_path or "")
    if not audio or not os.path.isfile(audio):
        return out

    embedded = read_embedded(audio)
    item = _local_source_from_lyrics(
        LOCAL_KIND_EMBEDDED, audio, embedded, title=title, artist=artist
    )
    if item is not None:
        out.append(item)

    for sidecar in find_sidecars(audio):
        parsed = load_file(sidecar, source=LOCAL_KIND_SIDECAR)
        item = _local_source_from_lyrics(
            LOCAL_KIND_SIDECAR, sidecar, parsed, title=title, artist=artist
        )
        if item is not None:
            out.append(item)

    if reference_path is None and str(reference_root or "").strip():
        reference_path = lookup_reference_lyrics(
            audio,
            reference_root,
            title=title,
            artist=artist,
            index=reference_index,
        ).path
    if reference_path and os.path.isfile(str(reference_path)):
        parsed = load_file(str(reference_path), source=LOCAL_KIND_REFERENCE)
        item = _local_source_from_lyrics(
            LOCAL_KIND_REFERENCE, str(reference_path), parsed, title=title, artist=artist
        )
        if item is not None:
            out.append(item)
    return out


def local_sources_signature(sources: list[LocalLyricsSource]) -> str:
    """候选集合的指纹（含文件大小 / mtime）：用来发现来源文件被换过。"""
    parts: list[str] = []
    for item in sources:
        try:
            info = os.stat(item.path)
            size, mtime = int(info.st_size), int(info.st_mtime_ns)
        except OSError:
            size, mtime = 0, 0
        parts.append(f"{item.key}|{size}|{mtime}")
    return "|".join(parts)


def normalized_name(text: str) -> str:
    """把"歌名 / 文件名"压成一个便于比对的键（导入时对不上号就靠它）。

    做四件事：全角转半角、去掉 `(...)` / `（...）` 里的附加说明
    （`歌名(电影版)` 和 `歌名` 应当能对上）、去掉所有空白与标点、转小写。
    只用于**比对**，绝不拿去当文件名。
    """
    value = str(text or "")
    out: list[str] = []
    for ch in value:
        code = ord(ch)
        if 0xFF01 <= code <= 0xFF5E:
            ch = chr(code - 0xFEE0)      # 全角 ASCII → 半角
        elif code == 0x3000:
            ch = " "                     # 全角空格
        out.append(ch)
    value = "".join(out)
    value = re.sub(r"[\(（\[【].*?[\)）\]】]", "", value)
    value = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "", value)
    return value.casefold()


def normalized_name_strict(text: str) -> str:
    """保留括号里版本信息的比对键（`Song (Live)` → `songlive`，`Song` → `song`）。

    `normalized_name()` 会去掉 `(...)` 附加说明（`歌名(电影版)` 与 `歌名` 能对上），
    这在参考目录只有一个候选时很好用；但同一个目录里同时有 `歌名.lrc` 和
    `歌名 (Live).lrc` 时，两者会被压成同一个键，旧实现用 `dict[str, str]` 存一份，
    后扫到的直接把先扫到的顶掉（T132）。严格键只去掉空白 / 标点、**保留括号内容**，
    用来在多个同名候选里挑中真正对应这个版本的那一份。
    """
    value = str(text or "")
    out: list[str] = []
    for ch in value:
        code = ord(ch)
        if 0xFF01 <= code <= 0xFF5E:
            ch = chr(code - 0xFEE0)
        elif code == 0x3000:
            ch = " "
        out.append(ch)
    value = "".join(out)
    value = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "", value)
    return value.casefold()


def track_keys(title: str, artist: str, *, path: str = "") -> list[str]:
    """一首歌可以有哪几个"能被歌词文件名对上"的键（按可靠性从高到低）。

    导入时（P1）拿目录里 `*.lrc` 的主名去撞这些键：`艺术家 - 歌名`、
    `歌名 - 艺术家`、光歌名、光文件名。多给几个变体是因为中文曲库里
    这两种写法都极常见（`人物N - 歌曲H` / `歌曲H - 人物N`）。
    """
    keys: list[str] = []
    candidates = [
        f"{artist} - {title}",
        f"{title} - {artist}",
        title,
        os.path.splitext(os.path.basename(str(path or "")))[0],
    ]
    for value in candidates:
        key = normalized_name(value)
        if key and key not in keys:
            keys.append(key)
    return keys


def _reference_stem_variants(stem: str) -> list[str]:
    """一个文件主名能拿来做键的几种写法（含去掉开头曲目编号的变体）。"""
    variants: list[str] = []
    for value in (
        str(stem or ""),
        re.sub(r"^\s*\d+\s*[._\-、)\]]?\s+", "", str(stem or "")),
        re.sub(r"^\s*\d+\s*[._\-]\s*", "", str(stem or "")),
    ):
        if value and value not in variants:
            variants.append(value)
    return variants


def _reference_stem_keys(stem: str) -> set[str]:
    """参考歌词目录里一个文件主名能对上哪几个键（宽松键，去掉版本括号）。"""
    keys = {normalized_name(value) for value in _reference_stem_variants(stem)}
    keys.discard("")
    return keys


def _reference_stem_strict_keys(stem: str) -> set[str]:
    """保留括号版本信息的严格键（`Song (Live)` 与 `Song` 不再压成同一个键）。"""
    keys = {normalized_name_strict(value) for value in _reference_stem_variants(stem)}
    keys.discard("")
    return keys


# 常见文件名里的「艺术家 - 歌名」分隔：两边有空格的短横 / 破折号，或汉字之间的无空格短横。
_ARTIST_SPLIT = re.compile(r"\s+[-–—]\s+|\s*[–—]\s*|(?<=[\u4e00-\u9fff])\s*-\s*(?=[\u4e00-\u9fff])")


def _reference_split_parts(stem: str) -> list[tuple[str, str]]:
    """从文件名里试着拆出 `(左, 右)` 两段（`人物N - 歌曲H` / `Song A - Artist A`）。"""
    pairs: list[tuple[str, str]] = []
    for value in _reference_stem_variants(stem):
        parts = _ARTIST_SPLIT.split(value, maxsplit=1)
        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
            pair = (parts[0].strip(), parts[1].strip())
            if pair not in pairs:
                pairs.append(pair)
    return pairs


@dataclass(frozen=True)
class ReferenceEntry:
    """参考歌词目录里的**一份**文件（同名多份时每份都要留着，不能只存一个路径）。"""

    path: str
    stem: str = ""
    ext: str = ""
    keys: tuple[str, ...] = ()
    strict_keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class ReferenceLookup:
    """参考歌词查找结果：`path` 为空且 `ambiguous > 0` = 有候选但无法保守确认。"""

    path: str = ""
    ambiguous: int = 0


def _entry_from_str(path: str) -> ReferenceEntry:
    """兼容旧的 `dict[str, str]` 索引（测试 / 旧缓存直接丢字符串进来）。"""
    stem, ext = os.path.splitext(os.path.basename(str(path or "")))
    return ReferenceEntry(path=str(path or ""), stem=stem, ext=ext.casefold())


def _as_reference_entries(value) -> list[ReferenceEntry]:
    if not value:
        return []
    if isinstance(value, ReferenceEntry):
        return [value]
    if isinstance(value, str):
        return [_entry_from_str(value)]
    if isinstance(value, (list, tuple, set)):
        out: list[ReferenceEntry] = []
        for item in value:
            if isinstance(item, ReferenceEntry):
                out.append(item)
            elif isinstance(item, str):
                out.append(_entry_from_str(item))
        return out
    return []


def build_reference_index(root: str) -> dict[str, list[ReferenceEntry]]:
    """扫一遍「用户指定的参考歌词目录」，返回 `规范化名字 → [ReferenceEntry, …]`。

    递归子目录、只读、不写任何东西。同一个键必须保留**所有**候选（原来用
    `dict[str, str]` 只存一份，`歌名.lrc` 和 `歌名 (Live).lrc` / 两个不同歌手目录下
    的同名文件谁路径短谁留下，用户看到的就是“参考歌词总是拿了别人的那一份”，T132）。
    扩展名优先级与按曲名 / 艺术家消歧都留给 `lookup_reference_lyrics()`。
    目录不存在 / 读不了返回空表 —— 参考目录只是加分项，不能让它拖垮播放。
    """
    base = os.path.abspath(str(root or ""))
    if not base or not os.path.isdir(base):
        return {}
    rank = {ext: i for i, ext in enumerate(SIDECAR_EXTS)}
    table: dict[str, list[ReferenceEntry]] = {}
    for folder, dirs, files in os.walk(base):
        dirs.sort(key=str.casefold)
        for name in sorted(files, key=str.casefold):
            stem, ext = os.path.splitext(name)
            ext = ext.casefold()
            if ext not in rank:
                continue
            path = os.path.join(folder, name)
            keys = set(_reference_stem_keys(stem)) | set(_reference_stem_strict_keys(stem))
            # 文件名是「艺术家 - 歌名」时，歌名本身也该能查到（原来只有整串键）。
            for left, right in _reference_split_parts(stem):
                for part in (left, right):
                    for value in (normalized_name(part), normalized_name_strict(part)):
                        if value:
                            keys.add(value)
            entry = ReferenceEntry(
                path=path,
                stem=stem,
                ext=ext,
                keys=tuple(sorted(_reference_stem_keys(stem))),
                strict_keys=tuple(sorted(_reference_stem_strict_keys(stem))),
            )
            for key in keys:
                bucket = table.setdefault(key, [])
                if not any(os.path.normcase(item.path) == os.path.normcase(path) for item in bucket):
                    bucket.append(entry)
    return table


def _track_keys_strict(title: str, artist: str, *, path: str = "") -> list[str]:
    keys: list[str] = []
    for value in (
        f"{artist} - {title}",
        f"{title} - {artist}",
        title,
        os.path.splitext(os.path.basename(str(path or "")))[0],
    ):
        key = normalized_name_strict(value)
        if key and key not in keys:
            keys.append(key)
    return keys


def _artist_matches(candidate: str, artist: str) -> bool:
    """候选文件名 / 目录里的艺术家与当前歌曲的艺术家是否对得上（含多歌手标签）。"""
    c = normalized_name(candidate)
    a = normalized_name(artist)
    if not c or not a:
        return False
    if c == a:
        return True
    if len(c) >= 2 and c in a:
        return True
    if len(a) >= 3 and a in c:
        return True
    return False


def _reference_score(entry: ReferenceEntry, title: str, artist: str, audio_path: str) -> tuple[int, bool]:
    """给一个候选打分，并报告是否存在**明确的艺术家冲突**。"""
    qtitle = normalized_name(title)
    qstrict = normalized_name_strict(title)
    qfile = os.path.splitext(os.path.basename(str(audio_path or "")))[0]
    qfile_loose = normalized_name(qfile)
    qfile_strict = normalized_name_strict(qfile)
    stem = entry.stem or os.path.splitext(os.path.basename(entry.path))[0]
    variants = _reference_stem_variants(stem)
    score = 0
    conflict = False

    if qfile_loose and any(normalized_name(v) == qfile_loose for v in variants):
        score += 4
    elif qfile_strict and any(normalized_name_strict(v) == qfile_strict for v in variants):
        score += 3

    if qtitle:
        if any(normalized_name(v) == qtitle for v in variants):
            score += 2
        elif qstrict and any(normalized_name_strict(v) == qstrict for v in variants):
            score += 2
    if qstrict:
        if any(normalized_name_strict(v) == qstrict for v in variants):
            score += 2
        elif qtitle and any(normalized_name(v) == qtitle for v in variants):
            score += 1

    for left, right in _reference_split_parts(stem):
        sides = (
            (left, right, normalized_name(right), normalized_name_strict(right)),
            (right, left, normalized_name(left), normalized_name_strict(left)),
        )
        for _artist_side, _title_side, candidate_title, title_strict in sides:
            title_hit = bool(
                qtitle and candidate_title == qtitle
                or qstrict and title_strict == qstrict
            )
            if not title_hit:
                continue
            score += 2
            if qstrict and title_strict == qstrict:
                score += 1
            other = _artist_side
            if artist and other:
                if _artist_matches(other, artist):
                    score += 3
                else:
                    conflict = True

    parent = os.path.basename(os.path.dirname(os.path.abspath(entry.path)))
    if artist and parent and _artist_matches(parent, artist):
        score += 2
    return score, conflict


def lookup_reference_lyrics(
    audio_path: str,
    root: str,
    *,
    title: str = "",
    artist: str = "",
    index: dict | None = None,
) -> ReferenceLookup:
    """按歌名 / 艺术家 / 文件名找参考歌词；**候选分不清时宁可不选**（T132）。

    旧实现是 `dict[str, str]`：同名不同版本 / 不同歌手只留一份（按扩展名、路径长度
    挑），于是《歌名》可能拿到《歌名 (Live)》或另一个歌手的歌词。现在按下面顺序：
    1. 候选先用文件名 / 目录里的艺术家信息消歧；**明确冲突的直接排除**；
    2. 同分时只按 `SIDECAR_EXTS` 的扩展名优先级选（`.lrc` > `.srt` > `.txt`）；
    3. 仍然分不出（多份同扩展名的同名候选）→ 返回空路径 + `ambiguous=N`，
       由调用方走自己的备用来源，并在界面说明“这次没有自动采用”。
    """
    if not str(root or "").strip():
        return ReferenceLookup()
    table = index if index is not None else build_reference_index(root)
    if not table:
        return ReferenceLookup()
    query_keys = list(track_keys(title, artist, path=audio_path))
    for key in _track_keys_strict(title, artist, path=audio_path):
        if key not in query_keys:
            query_keys.append(key)

    candidates: list[ReferenceEntry] = []
    seen: set[str] = set()
    for key in query_keys:
        entries = _as_reference_entries(table.get(key))
        if not entries:
            continue
        for entry in entries:
            norm = os.path.normcase(os.path.abspath(entry.path))
            if norm in seen or not entry.path or not os.path.isfile(entry.path):
                continue
            seen.add(norm)
            candidates.append(entry)
        if candidates:
            break
    if not candidates:
        return ReferenceLookup()

    rank = {ext: i for i, ext in enumerate(SIDECAR_EXTS)}
    scored: list[tuple[int, int, str, ReferenceEntry]] = []
    for entry in candidates:
        score, conflict = _reference_score(entry, title, artist, audio_path)
        if conflict:
            continue
        ext = (entry.ext or os.path.splitext(entry.path)[1]).casefold()
        scored.append((score, rank.get(ext, len(rank)), entry.path.casefold(), entry))
    if not scored:
        return ReferenceLookup("", len(candidates))
    best_score = max(item[0] for item in scored)
    best = [item for item in scored if item[0] == best_score]
    best_rank = min(item[1] for item in best)
    narrowed = [item for item in best if item[1] == best_rank]
    if len(narrowed) == 1:
        return ReferenceLookup(narrowed[0][3].path)
    return ReferenceLookup("", len(narrowed))


def find_reference_lyrics(
    audio_path: str,
    root: str,
    *,
    title: str = "",
    artist: str = "",
    index: dict | None = None,
) -> str:
    """按歌名 / 文件名到参考歌词目录里找一份现成歌词；没有或分不清返回空串。

    `index` 由调用方缓存（`build_reference_index()` 的结果）：几千首曲目每首
    都重扫一遍目录太慢；主窗口在设置目录变化时清缓存即可。
    需要知道“为什么没选”（界面提示）时用 `lookup_reference_lyrics()`。
    """
    return lookup_reference_lyrics(
        audio_path, root, title=title, artist=artist, index=index
    ).path
