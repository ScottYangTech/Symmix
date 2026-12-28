"""批量修复乱码 ID3 标签：备份 → 写入 → 自检 → 可回退。

为什么需要这个模块：程序读取时已经能"看懂"这类标签（`tags.repair_mojibake`，
见 TROUBLESHOOTING T21），但**文件本身还是坏的** —— 换个播放器、拷到手机上照样乱码。
这里负责把修好的文本真正写回文件，并且保证三件事：

1. 写之前先把原始 ID3 块备份到程序目录 `data/tagfix_backup/`（不往音乐目录里丢文件）；
2. 写完立刻做三重校验：回读标签、音频数据长度必须一字节不差、真解码开头几秒；
   任何一步不对就**自动回滚**，并把原因记在 item.message 里；
3. 回退**只针对本次窗口里刚修复过的那些文件**（列表里状态是 fixed / warned 的条目）：
   更早的备份不再被"一键批量还原"—— 那些文件现在可能已经被改名、移走或删掉，
   对用户来说既看不见也预料不到（T48）。

两个踩过的坑，写在这里免得再犯：

* **ID3v1 尾巴**：`ID3.save(..., v1=0)` 的字面意思是「把 ID3v1 标签删掉」——文件会
  整整少 128 字节，音频长度校验就会误报"音频数据长度变了"，回滚又只还原 ID3v2 块，
  v1 就此丢失。音乐库里 55% 的 mp3 都带这种尾标签，所以这里**先记下原始 128 字节、
  写完之后原样补回去**，文件大小和结构保持不变。
* **只读文件**：属性带「只读」的 mp3（从光盘/别人电脑拷来的很常见）根本写不进去，
  提前判断、直接标成"跳过"，不要让它跑到"写入失败 + 回滚也失败"那么吓人的分支里。

注意范围：只处理 mp3 的 ID3（`mp3` 是我们支持播放的格式里唯一可能带这种坏标签的）。
flac 的 VorbisComment / m4a 的 MP4 atom 都是强制 UTF-8，不存在这个坑。
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import time
from dataclasses import dataclass, field

from .config import APP_DIR, data_dir
from .tags import repair_mojibake

try:
    from mutagen import File as _MutagenFile
    from mutagen.id3 import ID3, Encoding, TextFrame

    AVAILABLE = True
except Exception:  # pragma: no cover
    _MutagenFile = None
    ID3 = Encoding = TextFrame = None
    AVAILABLE = False

# 只动这三个帧：标题 / 艺术家 / 专辑。封面（APIC）、歌词（USLT）、
# ReplayGain（RVA2）等其它帧一律原样保留。
FIELD_FRAMES = (("title", "TIT2"), ("artist", "TPE1"), ("album", "TALB"))

BACKUP_DIR = os.path.join(data_dir(APP_DIR), "tagfix_backup")
BACKUP_INDEX = "index.json"

STATUS_LABELS = {
    "pending": "待修复",
    "fixed": "已修复",
    "warned": "已修复（有警告）",
    "failed": "失败（已回滚）",
    "reverted": "已回退",
    "skipped": "跳过（只读/被占用）",
    # 回退时才发现文件已经不在了（修复后被别的程序删掉 / 改名 / 移走）
    "missing": "文件已不在",
}


@dataclass
class FixItem:
    """一首歌的修复任务：一个文件一条，三个字段一起处理。"""

    path: str
    duration: float = 0.0
    before: dict = field(default_factory=dict)
    after: dict = field(default_factory=dict)
    status: str = "pending"
    message: str = ""

    @property
    def name(self) -> str:
        return os.path.basename(self.path)

    @property
    def changed(self) -> list[str]:
        return [key for key, value in self.after.items() if value]

    def before_text(self) -> str:
        return _join_text(self.before)

    def after_text(self) -> str:
        return _join_text(self.after)


def _join_text(data: dict) -> str:
    title = data.get("title") or ""
    artist = data.get("artist") or ""
    if title and artist:
        return f"{title}\n{artist}"
    return title or artist or "（空）"


# ---------------------------------------------------------------- 扫描
def _id3_length(head: bytes) -> int:
    """根据 ID3v2 头算出整个标签块长度（含 padding / footer）。不是 ID3 返回 0。"""
    if len(head) < 10 or head[:3] != b"ID3":
        return 0
    size = (
        ((head[6] & 0x7F) << 21)
        | ((head[7] & 0x7F) << 14)
        | ((head[8] & 0x7F) << 7)
        | (head[9] & 0x7F)
    )
    return 10 + size + (10 if head[5] & 0x10 else 0)


def _v1_tail(path: str) -> bytes:
    """返回文件末尾的 ID3v1 标签（128 字节）；没有则返回 b""。

    ID3v1 只有 latin-1，装不下中文，中文曲子里它通常是「GBK 字节 + 标签头 TAG」的老格式。
    我们不解释它的内容，只负责**原样保住**——删掉它既会让文件变短（触发长度校验），
    也会让只认 ID3v1 的老设备/老播放器读不到信息。
    """
    try:
        size = os.path.getsize(path)
        if size < 128:
            return b""
        with open(path, "rb") as fh:
            fh.seek(-128, os.SEEK_END)
            tail = fh.read(128)
    except OSError:
        return b""
    return tail if tail[:3] == b"TAG" else b""


def _layout(path: str) -> tuple[int, int, int]:
    """返回 (ID3v2 块长度, 音频数据长度, ID3v1 尾标签长度)。

    音频长度修复前后必须相等。这里把 ID3v1 的 128 字节单独扣掉，否则带尾标签的文件
    「音频长度」会多算 128，删掉 / 补回 v1 时又对不上。
    """
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as fh:
            head = fh.read(10)
            tail = b""
            if size >= 138:
                fh.seek(-128, os.SEEK_END)
                tail = fh.read(3)
    except OSError:
        return 0, 0, 0
    tag_len = _id3_length(head)
    v1_len = 128 if tail == b"TAG" else 0
    return tag_len, max(0, size - tag_len - v1_len), v1_len


def _writable(path: str) -> bool:
    """只读属性 / 没权限的文件提前挡掉，别等到写入时才炸。"""
    try:
        if not os.stat(path).st_mode & 0o200:       # Windows 的"只读"会清掉写位
            return False
        return os.access(path, os.W_OK)
    except OSError:
        return False



def _duration(path: str) -> float:
    if _MutagenFile is None:
        return 0.0
    try:
        info = _MutagenFile(path).info
        return float(getattr(info, "length", 0.0) or 0.0)
    except Exception:
        return 0.0


def scan_file(path: str) -> FixItem | None:
    """检查单个文件；只有「声明 latin-1 + 能解出中文」的帧才会被收进来。"""
    if not AVAILABLE:
        return None
    try:
        tags = ID3(path)
    except Exception:
        return None
    item = FixItem(path=path)
    for attr, frame_id in FIELD_FRAMES:
        frame = tags.get(frame_id)
        if frame is None or getattr(frame, "encoding", None) != Encoding.LATIN1:
            # 只认「声明成 ISO-8859-1」的帧：UTF-16 帧不可能出现这种乱码
            continue
        try:
            text = str(frame.text[0])
        except Exception:
            continue
        fixed = repair_mojibake(text)
        if not fixed or fixed == text:
            continue
        item.before[attr] = text
        item.after[attr] = fixed
    if not item.after:
        return None
    item.duration = _duration(path)
    if not _writable(path):
        # 只读文件先标出来，不让它进"开始修复"的队列（否则必然 Permission denied）
        item.status = "skipped"
        item.message = "文件带只读属性：去掉「只读」后重新扫描即可修复"
    return item


def scan_paths(paths, progress=None, cancel=None) -> list[FixItem]:
    """批量扫描，返回所有需要修的文件（progress(done, total) 用于界面进度）。

    `cancel`（无参回调，返回 True = 别扫了）只在**退出路径**上会被置真：用户在
    "正在扫描 N 个文件的标签"时关窗口，这个循环得能收手，否则 QThread 会在运行中
    被析构、进程直接 abort（T44）。
    """
    items: list[FixItem] = []
    total = len(paths) or 1
    for index, path in enumerate(paths):
        if cancel is not None and cancel():
            break
        item = scan_file(path)
        if item is not None:
            items.append(item)
        if progress is not None and (index % 20 == 0 or index == total - 1):
            progress(index + 1, total)
    return items


# ---------------------------------------------------------------- 备份
def _key(path: str) -> str:
    return hashlib.sha1(os.path.abspath(path).encode("utf-8")).hexdigest()[:16]


def _index_path() -> str:
    return os.path.join(BACKUP_DIR, BACKUP_INDEX)


def _load_index() -> dict:
    try:
        with open(_index_path(), "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        return raw if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_index(index: dict) -> None:
    os.makedirs(BACKUP_DIR, exist_ok=True)
    tmp = _index_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, _index_path())


def backup_path_for(path: str) -> str:
    return os.path.join(BACKUP_DIR, _key(path) + ".id3bak")


def _backup(path: str) -> str:
    """把原始 ID3 块 + ID3v1 尾标签存到程序目录，返回备份文件路径。

    音频数据本身不动，所以不用备份；但 **ID3v1 尾巴必须一起存**——`save(v1=0)` 会把它删掉，
    只备份 ID3v2 块的话回滚就补不回来了。
    """
    with open(path, "rb") as fh:
        size = os.path.getsize(path)
        head = fh.read(10)
        tag_len = _id3_length(head)
        fh.seek(0)
        blob = fh.read(tag_len) if tag_len else b""
        tail = b""
        if size - tag_len >= 128:
            fh.seek(size - 128)
            tail = fh.read(128)
            if tail[:3] != b"TAG":
                tail = b""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    bak = backup_path_for(path)
    with open(bak, "wb") as fh:
        fh.write(blob)
        fh.write(tail)
    index = _load_index()
    index[_key(path)] = {
        "path": os.path.abspath(path),
        "at": time.time(),
        "size": len(blob),
        "v1": len(tail),
        "audio": max(0, size - len(blob) - len(tail)),
    }
    _save_index(index)
    return bak


def _load_backup(path: str) -> tuple[bytes, bytes, dict]:
    """读回备份，返回 (ID3v2 块, ID3v1 尾标签, index 记录)。

    兼容旧版备份：那时候只存了 ID3v2 块，index 里也没有 "v1"/"audio"，按老格式处理。
    """
    with open(backup_path_for(path), "rb") as fh:
        raw = fh.read()
    meta = _load_index().get(_key(path)) or {}
    v2 = int(meta.get("size") or 0)
    v1 = int(meta.get("v1") or 0)
    if 0 < v2 <= len(raw) and 0 <= v1 <= len(raw) - v2:
        return raw[:v2], raw[v2:v2 + v1], meta
    # index 丢了也别慌：靠 ID3v2 头里的长度反推
    guess = _id3_length(raw[:10])
    if guess and guess == len(raw):
        return raw, b"", meta
    if guess and guess == len(raw) - 128 and raw[-128:-125] == b"TAG":
        return raw[:guess], raw[guess:], meta
    return raw, b"", meta


def _put_v1(path: str, tail: bytes) -> None:
    """把原始 ID3v1 尾标签原样补回文件末尾（`save(v1=0)` 会把它删掉）。"""
    if not tail:
        return
    with open(path, "r+b") as fh:
        fh.seek(0, os.SEEK_END)
        size = fh.tell()
        if size >= 128:
            fh.seek(size - 128)
            if fh.read(3) == b"TAG":        # 万一还留着，先截掉，避免重复
                fh.seek(size - 128)
                fh.truncate()
        fh.seek(0, os.SEEK_END)
        fh.write(tail)


def _restore(path: str) -> None:
    """用备份把 ID3 块原样放回去（新标签可能变长，所以连音频起始位置一起重写）。"""
    blob, tail, meta = _load_backup(path)
    with open(path, "rb") as fh:
        data = fh.read()
    cut = _id3_length(data[:10])
    body = data[cut:]
    audio = int(meta.get("audio", -1) or -1)
    if 0 <= audio <= len(body):
        # 精确按备份时的音频长度截断，把我们补回去的 v1 去掉，再用原 v1 拼
        body = body[:audio]
    tmp = path + ".tagfix.tmp"
    with open(tmp, "wb") as fh:
        fh.write(blob)
        fh.write(body)
        fh.write(tail)
    os.replace(tmp, path)



def backup_stats() -> tuple[int, int]:
    """返回（备份文件数, 总字节），用于界面上提示备份占了多少空间。"""
    try:
        names = [n for n in os.listdir(BACKUP_DIR) if n.endswith(".id3bak")]
    except OSError:
        return 0, 0
    total = 0
    for name in names:
        try:
            total += os.path.getsize(os.path.join(BACKUP_DIR, name))
        except OSError:
            pass
    return len(names), total


# ---------------------------------------------------------------- 写入 + 自检
_PROBE_HEAD = 2 * 1024 * 1024   # 自检只读文件头 2MB：mp3 的 3 秒不到 50KB，够用了


def _probe_miniaudio(path: str, seconds: float) -> tuple[bool, str] | None:
    """用 miniaudio 解码开头几秒。返回 None 表示"这条路走不通，换别的"。"""
    try:
        import miniaudio
    except Exception:  # pragma: no cover
        return None
    try:
        with open(path, "rb") as fh:
            blob = fh.read(_PROBE_HEAD)
    except OSError as exc:
        return False, f"解码自检失败：{exc}"
    try:
        stream = miniaudio.stream_memory(
            blob,
            output_format=miniaudio.SampleFormat.SIGNED16,
            nchannels=2,
            sample_rate=44100,
            frames_to_read=4096,
        )
        frames = 0
        want = int(seconds * 44100)
        try:
            for chunk in stream:
                frames += len(chunk) // 2
                if frames >= want:
                    break
        finally:
            stream.close()
    except Exception:
        return None
    if frames <= 0:
        return False, "解码自检失败：读不到音频样本"
    return True, f"解码自检通过（{frames / 44100:.1f} 秒 @ 44100 Hz）"


def probe_playback(path: str, seconds: float = 3.0) -> tuple[bool, str]:
    """自检：真的解码开头几秒，确认改完标签的文件还能被播放器正常读出。

    不是"用喇叭放出来"——批量 500 首出声没有意义；解码这一步是播放的必经环节，
    能解出样本就说明文件结构没被写坏。

    优先用 miniaudio（和播放器实际走的是同一条解码路）：libsndfile 对尾部带垃圾的
    mp3（多余 ID3v1、0xAA 填充、最后一帧被截断）会直接抛 `Unspecified internal
    error.`，那会把本来能正常播放的文件误判成"写入出错"。
    """
    first = _probe_miniaudio(path, seconds)
    if first is not None:
        return first
    try:
        import soundfile as sf
    except Exception:  # pragma: no cover
        return True, "未安装 soundfile，跳过解码自检"
    try:
        data, rate = sf.read(
            path, frames=int(seconds * 48000), dtype="float32", always_2d=True
        )
    except Exception as exc:
        return False, f"解码自检失败：{exc}"
    if len(data) == 0 or rate <= 0:
        return False, "解码自检失败：读不到音频样本"
    return True, f"解码自检通过（{len(data) / rate:.1f} 秒 @ {int(rate)} Hz）"


def apply_item(item: FixItem, verify: bool = True) -> FixItem:
    """备份 → 写 UTF-16 文本帧 → 三重校验；任何一步失败都自动回滚。"""
    if not AVAILABLE:
        item.status, item.message = "failed", "缺少 mutagen，无法写标签"
        return item
    if not _writable(item.path):
        item.status = "skipped"
        item.message = "文件带只读属性：去掉「只读」后重新扫描即可修复（未改动文件）"
        return item
    _, audio_before, _ = _layout(item.path)
    v1_tail = _v1_tail(item.path)
    try:
        _backup(item.path)
    except Exception as exc:
        item.status, item.message = "failed", f"备份失败，未改动文件：{exc}"
        return item
    try:
        tags = ID3(item.path)
        for attr, frame_id in FIELD_FRAMES:
            new = item.after.get(attr)
            if not new:
                continue
            frame = tags.get(frame_id)
            if frame is None:
                tags.add(TextFrame(encoding=Encoding.UTF16, text=[new], frameid=frame_id))
            else:
                # ID3v2.3 里能存中文的只有 UTF-16（encoding=1）；继续用 latin-1 会写坏
                frame.encoding = Encoding.UTF16
                frame.text = [new]
        # v1=0 = 不要 ID3v1；它会把原有的 128 字节尾标签一并删掉，所以下面原样补回去
        tags.save(item.path, v1=0, v2_version=3)
        _put_v1(item.path, v1_tail)
    except Exception as exc:
        return _fail(item, f"写入失败：{exc}")

    # 校验 1：标签能否原样读回来
    try:
        check = ID3(item.path)
        for attr, frame_id in FIELD_FRAMES:
            new = item.after.get(attr)
            if not new:
                continue
            got = str(check.get(frame_id).text[0])
            if got != new:
                raise ValueError(f"{frame_id} 回读不一致：{got!r} != {new!r}")
    except Exception as exc:
        return _fail(item, f"回读校验失败：{exc}")

    # 校验 2：音频数据长度必须一个字节都没变（ID3v1 的 128 字节已单独扣掉）
    _, audio_after, _ = _layout(item.path)
    if audio_before and audio_after != audio_before:
        return _fail(item, "音频数据长度变了")

    # 校验 3：试播放（真解码开头几秒）
    if not verify:
        item.status, item.message = "fixed", "已修复（跳过解码自检）"
        return item
    ok, note = probe_playback(item.path)
    item.status = "fixed" if ok else "warned"
    item.message = note
    return item


def _try_restore(item: FixItem) -> bool:
    try:
        _restore(item.path)
        return True
    except Exception:
        return False


def _fail(item: FixItem, reason: str) -> FixItem:
    """统一收尾：尽量回滚，并把备份路径写进提示，方便用户手工恢复。"""
    if _try_restore(item):
        item.status = "failed"
        item.message = f"{reason}（已自动回滚，文件恢复原样）"
    else:
        item.status = "failed"
        item.message = f"{reason}；自动回滚也失败了，备份在 {backup_path_for(item.path)}"
    return item


def apply_items(items, progress=None, verify: bool = True, cancel=None) -> list[FixItem]:
    """批量写入；progress(done, total, item) 用来刷新界面。

    `cancel` 只在退出路径上置真。停在两个文件之间是安全的：每个文件的写入 + 校验 +
    失败回滚都是自成一体的一步（见 apply_item），不会留下写了一半的文件；
    没轮到的条目保持 `pending`。
    """
    total = len(items) or 1
    for index, item in enumerate(items):
        if cancel is not None and cancel():
            break
        apply_item(item, verify=verify)
        if progress is not None:
            progress(index + 1, total, item)
    return items


# ---------------------------------------------------------------- 回退
def revert_items(items, only_bad: bool = False, progress=None, cancel=None) -> int:
    """把已经写入的文件恢复成修复前的样子。

    only_bad=True 时只回退"已修复但有警告"的（失败项在写入时已经自动回滚过了）。
    返回真正回退了几个。`cancel` 同 apply_items：只在退出路径上置真。

    **只处理传进来的条目**，也就是本次窗口里刚修复过的那些。绝不去翻备份目录里
    更早的记录来"一键批量还原"：那些文件可能早被改名、移走或删掉，对用户来说
    既看不见也预料不到（T48）。文件已经不在硬盘上的条目记成 `missing` 并跳过 ——
    不能凭一份备份就在原路径"重建"出一个文件来。
    """
    if only_bad:
        targets = [item for item in items if item.status == "warned"]
    else:
        targets = [item for item in items if item.status in ("fixed", "warned")]
    total = len(targets) or 1
    done = 0
    for index, item in enumerate(targets):
        if cancel is not None and cancel():
            break
        if not os.path.isfile(item.path):
            # 修复之后用户可能在资源管理器里把它删了/改名了：如实说明，别硬写
            item.status = "missing"
            item.message = (
                f"硬盘上已经没有这个文件了，跳过回退（备份仍留在 {backup_path_for(item.path)}）"
            )
        else:
            try:
                _restore(item.path)
                item.status = "reverted"
                item.message = "已回退到修复前"
                done += 1
            except Exception as exc:
                item.status = "failed"
                item.message = f"回退失败：{exc}（备份在 {backup_path_for(item.path)}）"
        if progress is not None:
            progress(index + 1, total, item)
    return done


def clear_backups() -> None:
    """删掉全部备份（用户确认"不再需要回退"之后调用）。"""
    try:
        for name in os.listdir(BACKUP_DIR):
            if name.endswith(".id3bak") or name == BACKUP_INDEX:
                try:
                    os.unlink(os.path.join(BACKUP_DIR, name))
                except OSError:
                    pass
    except OSError:
        pass


# ---------------------------------------------------------------- 报告
def summarize(items) -> dict:
    out = {
        "total": len(items), "fixed": 0, "warned": 0,
        "failed": 0, "reverted": 0, "pending": 0, "skipped": 0, "missing": 0,
    }
    for item in items:
        out[item.status] = out.get(item.status, 0) + 1
    return out


def summary_text(items) -> str:
    """一句话汇总，界面底部和状态栏都用它。"""
    stat = summarize(items)
    if not stat["total"]:
        return "没有发现需要修复的标签"
    parts = [f"共 {stat['total']} 首"]
    if stat["fixed"]:
        parts.append(f"✅ 修复并播放自检通过 {stat['fixed']}")
    if stat["warned"]:
        parts.append(f"⚠️ 修复但自检有警告 {stat['warned']}")
    if stat["failed"]:
        parts.append(f"❌ 失败（已回滚）{stat['failed']}")
    if stat["skipped"]:
        parts.append(f"⏭️ 跳过（只读/被占用）{stat['skipped']}")
    if stat.get("missing"):
        parts.append(f"❔ 文件已不在 {stat['missing']}")
    if stat["reverted"]:
        parts.append(f"↩️ 已回退 {stat['reverted']}")
    if stat["pending"]:
        parts.append(f"待修复 {stat['pending']}")
    return " · ".join(parts)


def write_report(items, path: str) -> None:
    """导出 CSV（带 BOM，Excel 双击直接正常显示中文）。"""
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["文件", "状态", "修复前标题", "修复后标题", "修复前艺术家", "修复后艺术家", "自检/说明"]
        )
        for item in items:
            writer.writerow(
                [
                    item.path,
                    STATUS_LABELS.get(item.status, item.status),
                    item.before.get("title", ""),
                    item.after.get("title", ""),
                    item.before.get("artist", ""),
                    item.after.get("artist", ""),
                    item.message,
                ]
            )


