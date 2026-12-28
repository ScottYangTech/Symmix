"""歌词对照表：`<歌词根目录>\\index.json`（音频绝对路径 → 镜像歌词的相对路径 + 状态）。

为什么要有这张表（而不是每次去猜）：

* 镜像路径是**能算出来**的（`lyrics.mirror_rel_path()`），但"这首歌的歌词是谁给的、
  什么时候给的、我们要不要覆盖它"算不出来 —— 用户自己放进去的、我们识别出来的、
  批量导入的，覆盖策略完全不同（用户改过的**永远不许**覆盖）；
* 判定成「纯音乐」的歌**没有歌词文件**：只有对照表里记一笔，才不会下次开机
  又把它送去识别一遍（用户点一次"分析 300 首"要跑几小时，绝不能白跑第二遍）；
* 失败次数要有上限（`MAX_ATTEMPTS`）：一首歌如果每次都识别失败，
  每点一次"开始分析"都重跑它，等于让整批活儿永远跑不完。

纪律（和 `Config.save()` 同一套，见不变量 32）：

* **原子写**（临时文件 + `os.replace`），`save()` 返回 `bool`、**绝不抛异常**，
  失败原因记在 `last_error` 里，由界面层用红条告诉用户；
* 坏文件只丢对照表、不丢用户的歌词文件：`json` 读不出来就当成空表继续跑；
* **键一律走 `path_key()`**（`normcase(abspath())`）：Windows 路径大小写不敏感，
  `D:\\Music\\a.mp3` 和 `d:\\music\\A.MP3` 是同一首歌；
* 相对路径在表里**总是 `/` 分隔**（JSON 里好读、跨平台不乱），落盘时才拼成系统路径。
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile

from .config import APP_DIR, data_dir
from . import lyrics as lrc

INDEX_NAME = "index.json"
INDEX_VERSION = 1

# 记录状态。有歌词的几种表示"有歌词"，后两种表示"没有、而且不必再试"。
STATE_SIDECAR = "sidecar"            # 从歌曲旁边抄进来的（.lrc/.srt/.txt）
STATE_REFERENCE = "reference"        # 从用户指定的参考歌词目录里找到并抄进来的
STATE_EMBEDDED = "embedded"          # 从音频标签里读出来的
STATE_IMPORTED = "imported"          # 用户批量导入的
STATE_GENERATED = "generated"        # 本机识别生成的
STATE_ONLINE = "online"              # 联网歌词（文本来自在线源，时间轴经本地锚点校准 / 沿用）
STATE_INSTRUMENTAL = "instrumental"  # 判定为纯音乐（没有歌词、也别再识别）
STATE_FAILED = "failed"              # 试过了、确实没结果（记次数，超上限就不再试）

WITH_LYRIC = (
    STATE_SIDECAR, STATE_REFERENCE, STATE_EMBEDDED, STATE_IMPORTED, STATE_GENERATED,
    STATE_ONLINE,
)
# 本地来源三档（T154）：选过的那一份记在 `source_choice`，候选集合记在
# `source_candidates`；都是**可选字段**，老 index.json 没有它们也能照常读。
LOCAL_STATES = (STATE_EMBEDDED, STATE_SIDECAR, STATE_REFERENCE)
# 同一首歌最多试几次识别：3 次够覆盖"这次模型没装好 / 电源断了"这类偶发，
# 又能保证一首歌不会永远占着队头（用户点一次分析要跑几小时）。
MAX_ATTEMPTS = 3


def path_key(path: str) -> str:
    """对照表 / 收藏 / 配置三处共用的"这首歌是谁"的键（大小写不敏感）。"""
    return os.path.normcase(os.path.abspath(str(path or "")))


def content_hash(data: bytes) -> str:
    """歌词内容的指纹：用来判"重复导入"（同一份歌词从两个目录导了两次）。"""
    return hashlib.sha1(data).hexdigest()


class LyricsStore:
    """`<程序目录>\\lyrics\\index.json` 的读写封装（纯逻辑，不 import Qt）。"""

    def __init__(self, root: str | None = None, *, index_path: str | None = None) -> None:
        self.root = os.path.abspath(str(root or os.path.join(data_dir(APP_DIR), lrc.LYRICS_DIRNAME)))
        self.path = os.path.abspath(index_path or os.path.join(self.root, INDEX_NAME))
        self.data: dict = {"version": INDEX_VERSION, "sources": {}}
        self.last_error: str | None = None
        self.load()

    # ---------------------------------------------------------------- 读写
    def load(self) -> None:
        """读对照表。坏文件 / 不存在一律当成空表（用户的歌词文件还在硬盘上）。"""
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            return
        if not isinstance(raw, dict) or not isinstance(raw.get("sources"), dict):
            return
        sources = {
            str(key): value
            for key, value in raw["sources"].items()
            if isinstance(value, dict)
        }
        try:
            version = int(raw.get("version") or INDEX_VERSION)
        except (TypeError, ValueError):
            version = INDEX_VERSION
        self.data = {"version": version, "sources": sources}

    def save(self) -> bool:
        """原子写对照表；**返回是否写成功**，绝不抛异常（同 `Config.save()`）。"""
        self.last_error = None
        directory = os.path.dirname(self.path) or "."
        fd, tmp = -1, ""
        try:
            os.makedirs(directory, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=directory, prefix=".lyr-", suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fd = -1
                json.dump(self.data, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
            return True
        except OSError as exc:
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
            if tmp:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
            self.last_error = str(exc) or exc.__class__.__name__
            return False

    # ---------------------------------------------------------------- 查询
    @property
    def sources(self) -> dict:
        return self.data.setdefault("sources", {})

    def entry(self, audio_path: str) -> dict | None:
        item = self.sources.get(path_key(audio_path))
        return item if isinstance(item, dict) else None

    def state(self, audio_path: str) -> str:
        item = self.entry(audio_path)
        return str((item or {}).get("state") or "")

    def has_lyrics(self, audio_path: str) -> bool:
        """对照表里算不算"有歌词"（还得看文件真在不在，见 `fresh()`）。"""
        return self.state(audio_path) in WITH_LYRIC

    def rel_of(self, audio_path: str) -> str:
        item = self.entry(audio_path) or {}
        return str(item.get("rel") or "")

    def lrc_path(self, audio_path: str) -> str:
        """这首歌当前生效的歌词文件**绝对路径**（没有记录时返回空串，不猜）。"""
        rel = self.rel_of(audio_path)
        if not rel:
            return ""
        return self.abs_path(rel)

    def base_path(self, audio_path: str) -> str:
        """用户手改前的原版歌词绝对路径（没改过时就是 `lrc_path()`）。"""
        item = self.entry(audio_path) or {}
        rel = str(item.get("base_rel") or "") or str(item.get("rel") or "")
        if not rel:
            return ""
        return self.abs_path(rel)

    def can_restore(self, audio_path: str) -> bool:
        """有没有「改之前的原版」可以恢复（只有编辑过副本才有）。"""
        item = self.entry(audio_path) or {}
        base_rel = str(item.get("base_rel") or "")
        if not base_rel:
            return False
        if str(item.get("rel") or "") == base_rel:
            return False
        return os.path.isfile(self.abs_path(base_rel))

    @staticmethod
    def _candidate_record(value) -> dict:
        """把本地候选（`lyrics.LocalLyricsSource` / dict）规整成可落盘的小字典。"""
        if isinstance(value, dict):
            raw = value
        elif hasattr(value, "to_dict"):
            raw = value.to_dict()
        else:
            raw = {"path": str(value or "")}
        kind = str(raw.get("kind") or "").strip()
        path = str(raw.get("path") or "")
        if not kind or not path:
            return {}
        try:
            lines = int(raw.get("lines") or 0)
        except (TypeError, ValueError):
            lines = 0
        return {
            "kind": kind,
            "path": path,
            "name": str(raw.get("name") or os.path.basename(path)),
            "timed": bool(raw.get("timed")),
            "lines": lines,
            "key": str(raw.get("key") or ""),
        }

    def local_candidates(self, audio_path: str) -> list[dict]:
        """这首歌上次探测到的本地候选集合（没有就返回空列表）。"""
        item = self.entry(audio_path) or {}
        raw = item.get("source_candidates")
        if not isinstance(raw, list):
            return []
        out: list[dict] = []
        for value in raw:
            record = self._candidate_record(value)
            if record:
                out.append(record)
        return out

    def local_choice(self, audio_path: str) -> dict | None:
        """用户确认过的本地来源（没有 / 格式坏了一律 None）。"""
        item = self.entry(audio_path) or {}
        record = self._candidate_record(item.get("source_choice"))
        return record or None

    def remember_local_candidates(
        self, audio_path: str, candidates, *, signature: str = "", save: bool = True
    ) -> bool:
        """记下候选集合（**只记元数据，不写歌词**）；集合和指纹都没变时不落盘。"""
        normalized: list[dict] = []
        for value in candidates or []:
            record = self._candidate_record(value)
            if record and not any(
                (old["kind"], old["path"]) == (record["kind"], record["path"])
                for old in normalized
            ):
                normalized.append(record)
        key = path_key(audio_path)
        old = self.sources.get(key)
        item = dict(old) if isinstance(old, dict) else {}
        changed = (
            not isinstance(old, dict)
            or item.get("source_candidates") != normalized
            or str(item.get("source_candidates_sig") or "") != str(signature or "")
        )
        if not changed:
            return False
        item["source_candidates"] = normalized
        if signature:
            item["source_candidates_sig"] = str(signature)
        else:
            item.pop("source_candidates_sig", None)
        self.sources[key] = item
        if save:
            self.save()
        return True

    def remember_local_choice(
        self,
        audio_path: str,
        candidate,
        *,
        signature: str = "",
        candidates=None,
        save: bool = True,
    ) -> bool:
        """记住用户选过的那一份本地来源（候选还在就永远优先，T154）。"""
        record = self._candidate_record(candidate)
        if not record:
            return False
        key = path_key(audio_path)
        old = self.sources.get(key)
        item = dict(old) if isinstance(old, dict) else {}
        if candidates is not None:
            normalized: list[dict] = []
            for value in candidates:
                entry = self._candidate_record(value)
                if entry and not any(
                    (old_one["kind"], old_one["path"]) == (entry["kind"], entry["path"])
                    for old_one in normalized
                ):
                    normalized.append(entry)
            item["source_candidates"] = normalized
        item["source_choice"] = record
        if signature:
            item["source_choice_sig"] = str(signature)
            if candidates is not None:
                item["source_candidates_sig"] = str(signature)
        else:
            item.pop("source_choice_sig", None)
            if candidates is None:
                item.pop("source_candidates_sig", None)
        self.sources[key] = item
        if save:
            self.save()
        return True

    def clear_local_choice(self, audio_path: str, *, save: bool = True) -> bool:
        """清掉已确认的本地来源（只动字段，不删歌词）。"""
        key = path_key(audio_path)
        item = self.sources.get(key)
        if not isinstance(item, dict):
            return False
        changed = False
        for name in ("source_choice", "source_choice_sig", "source_candidates", "source_candidates_sig"):
            if name in item:
                item.pop(name, None)
                changed = True
        if changed and save:
            self.save()
        return changed

    def abs_path(self, rel: str) -> str:
        return os.path.join(self.root, *str(rel or "").split("/"))

    def fresh(self, audio_path: str, *, stat=None) -> bool:
        """记录还在、歌词文件还在、音频也没被换掉 —— 可以直接拿来显示。

        `mtime` / `size` 是"这首歌没被换过"的凭据：用户把 `a.mp3` 换成另一首歌
        但文件名没变时，旧歌词必须作废重来（否则屏幕上放着新歌、念着旧词）。
        """
        item = self.entry(audio_path)
        if not item or item.get("state") not in WITH_LYRIC:
            return False
        path = self.lrc_path(audio_path)
        if not path or not os.path.isfile(path):
            return False
        if stat is None:
            try:
                stat = os.stat(audio_path)
            except OSError:
                return False
        try:
            return (
                abs(float(item.get("mtime", 0.0)) - float(stat.st_mtime)) < 1e-3
                and int(item.get("size", -1)) == int(stat.st_size)
            )
        except (TypeError, ValueError):
            return False

    def attempts(self, audio_path: str) -> int:
        item = self.entry(audio_path) or {}
        try:
            return int(item.get("attempts", 0) or 0)
        except (TypeError, ValueError):
            return 0

    def exhausted(self, audio_path: str) -> bool:
        """试到上限了：不再自动重试（用户仍可手动"重新分析这一首"）。"""
        return self.attempts(audio_path) >= MAX_ATTEMPTS

    def content_owners(self, digest: str) -> list[str]:
        """哪些歌用的是**同一份歌词内容**（重复导入检测用）。"""
        if not digest:
            return []
        return [
            key for key, item in self.sources.items()
            if isinstance(item, dict) and item.get("hash") == digest
        ]

    def counts(self) -> dict[str, int]:
        """按状态数一遍（设置页 / 状态栏摘要用）。"""
        out: dict[str, int] = {}
        for item in self.sources.values():
            if not isinstance(item, dict):
                continue
            state = str(item.get("state") or "")
            out[state] = out.get(state, 0) + 1
        return out

    # ---------------------------------------------------------------- 写入
    @staticmethod
    def _stat(audio_path: str) -> tuple[float, int]:
        """音频文件的 `(mtime, size)`；读不到给 `(0, 0)`（不该让写歌词失败）。"""
        try:
            info = os.stat(audio_path)
        except OSError:
            return 0.0, 0
        return float(info.st_mtime), int(info.st_size)

    def put(
        self,
        audio_path: str,
        *,
        rel: str,
        state: str,
        digest: str = "",
        engine: str = "",
        confidence: float = 0.0,
        attempts: int | None = None,
        origin: str | None = None,
        base_rel: str | None = None,
        edited: bool | None = None,
        text_source: str | None = None,
        timing_source: str | None = None,
        provider: str | None = None,
        timing_offset: float | None = None,
        note: dict | None = None,
        save: bool = True,
    ) -> dict:
        """写一条记录（**合并**旧记录：`edited` 这类用户标记不会被冲掉）。

        `origin` 记这份歌词是从哪儿来的（旁边 `.lrc` / 参考目录 / 音频内嵌）：
        界面要能告诉用户"现在用的是哪个文件"。传 `""` 表示清掉来源。
        """
        import time

        key = path_key(audio_path)
        item = dict(self.sources.get(key) or {})
        mtime, size = self._stat(audio_path)
        item.update({"rel": rel, "state": state, "mtime": mtime, "size": size})
        if state in WITH_LYRIC and digest:
            item["hash"] = digest
        if engine:
            item["engine"] = engine
        if confidence:
            item["confidence"] = round(float(confidence), 3)
        if attempts is not None:
            item["attempts"] = int(attempts)
        if origin is not None:
            if origin:
                item["origin"] = origin
            else:
                item.pop("origin", None)
        if base_rel is not None:
            if base_rel:
                item["base_rel"] = base_rel
            else:
                item.pop("base_rel", None)
        if edited is not None:
            item["edited"] = bool(edited)
        # 本地来源的选择只对「本地三档」有意义：换成联网 / 本机生成 / 纯音乐 / 失败时
        # 旧选择必须一起清掉，否则下次会拿着已经作废的 `source_choice` 去乱挑（T154）。
        if state not in LOCAL_STATES:
            for key_name in (
                "source_choice", "source_choice_sig",
                "source_candidates", "source_candidates_sig",
            ):
                item.pop(key_name, None)
        # 联网来源的元数据只挂在 `state=online` 的记录上：别的来源覆盖过来时一起清掉，
        # 免得界面上把「本机生成」写成「联网歌词（LRCLIB）」。
        if state != STATE_ONLINE:
            for key_name in ("text_source", "timing_source", "provider", "timing_offset", "note"):
                item.pop(key_name, None)
        else:
            if text_source is not None:
                item["text_source"] = str(text_source or "online")
            if timing_source is not None:
                item["timing_source"] = str(timing_source or "")
            if provider is not None:
                item["provider"] = str(provider or "")
            if timing_offset is not None:
                try:
                    item["timing_offset"] = round(float(timing_offset), 3)
                except (TypeError, ValueError):
                    item.pop("timing_offset", None)
            # T163：第二轮（别名 / 参照文本）采用时的结构化说明，来源行据此解释
            # 「歌手名写法不同 / 文本一致 N%」；传空 = 清掉。
            if note is not None:
                if isinstance(note, dict) and note:
                    item["note"] = {str(k): v for k, v in note.items()}
                else:
                    item.pop("note", None)
        item["updated"] = round(time.time(), 3)
        self.sources[key] = item
        if save:
            self.save()
        return item

    def set_edited(self, audio_path: str, flag: bool = True) -> bool:
        """记下"这份歌词用户动过"：置上之后 `write_bytes()` 再也不覆盖它。"""
        key = path_key(audio_path)
        item = self.sources.get(key)
        if not isinstance(item, dict):
            return False
        item["edited"] = bool(flag)
        return self.save()

    def write_bytes(
        self,
        audio_path: str,
        data: bytes,
        *,
        state: str,
        digest: str = "",
        engine: str = "",
        confidence: float = 0.0,
        rel: str = "",
        force: bool = False,
        origin: str | None = None,
        text_source: str | None = None,
        timing_source: str | None = None,
        provider: str | None = None,
        timing_offset: float | None = None,
        note: dict | None = None,
        save: bool = True,
    ) -> str:
        """把歌词字节写进镜像目录并记账；返回真正落盘的那个路径（失败返回空串）。

        **唯一**的写歌词入口（sidecar 拷贝 / 导入 / 生成都走它），三条死规矩：

        1. `edited=True` 的记录**永不覆盖**（用户手改过的版本说没就没了，
           这个功能就废了）—— 除非调用方显式 `force=True`（"重新生成"按钮）；
        2. 先写临时文件再 `os.replace`：写到一半断电也不会留下半份歌词
           （半份 LRC 的时间轴会错得很离谱，比没有更糟）；
        3. 目录按需创建（`music/D/...` 这条链第一次用时全都不存在）。
        """
        old = self.entry(audio_path) or {}
        if old.get("edited") and not force:
            existing = self.lrc_path(audio_path)
            if existing and os.path.isfile(existing):
                return existing
        rel = rel or lrc.mirror_rel_path(audio_path)
        dest = self.abs_path(rel)
        if not self._atomic_write(dest, data):
            return ""
        self.put(
            audio_path,
            rel=rel,
            state=state,
            digest=digest or content_hash(data),
            engine=engine,
            confidence=confidence,
            origin=origin,
            text_source=text_source,
            timing_source=timing_source,
            provider=provider,
            timing_offset=timing_offset,
            note=note,
            save=save,
        )
        return dest

    def write_text(self, audio_path: str, text: str, **kwargs) -> str:
        """`write_bytes()` 的文本版：统一按 **UTF-8 带 BOM** 落盘。

        为什么带 BOM：Windows 上的「媒体播放器」读 `.lrc` 时没有 BOM 会按系统 ANSI
        猜编码，中文歌词全变乱码（和 M3U 那边踩的是同一个坑，T89）。
        VLC / foobar2000 / 我们自己的 `decode_bytes()` 都认 BOM，多这 3 个字节没有代价。
        """
        raw = text.encode("utf-8")
        if not raw.startswith(b"\xef\xbb\xbf"):
            raw = b"\xef\xbb\xbf" + raw
        return self.write_bytes(audio_path, raw, **kwargs)

    def copy_sidecar(self, audio_path: str, sidecar_path: str, *, save: bool = True) -> str:
        """把歌曲旁边的歌词文件**原样**抄一份进镜像目录。

        原样 = 不重新序列化、不换编码：用户手里那份 `.lrc` 里可能有我们还没支持的
        标签（逐字时间、翻译行），转一道就是"改坏它"，而这份镜像将来可能就是
        他唯一的备份。
        """
        return self._copy_source(
            audio_path, sidecar_path, state=STATE_SIDECAR, save=save
        )

    def copy_reference(self, audio_path: str, reference_path: str, *, save: bool = True) -> str:
        """把「用户指定的参考歌词目录」里找到的歌词原样抄进镜像目录（只读来源）。"""
        return self._copy_source(
            audio_path, reference_path, state=STATE_REFERENCE, save=save
        )

    def _copy_source(
        self, audio_path: str, source_path: str, *, state: str, save: bool = True
    ) -> str:
        try:
            with open(source_path, "rb") as fh:
                data = fh.read()
        except OSError:
            return ""
        if not data.strip():
            return ""
        return self.write_bytes(
            audio_path,
            data,
            state=state,
            digest=content_hash(data),
            origin=str(source_path),
            save=save,
        )

    def write_edit(
        self,
        audio_path: str,
        data: bytes,
        *,
        state: str,
        engine: str = "",
        save: bool = True,
    ) -> str:
        """把用户手改的歌词写成**副本**（`歌名.edited.lrc`），原版一个字都不动。

        为什么不再直接覆盖当前 `rel`：用户改过的版本和程序生成 / 收集的原版
        都要留着 —— 改坏了能一键「恢复原来歌词」，下次点「重新生成」也有
        原版可参考。`index.json` 里 `rel` 指向副本、`base_rel` 记原版，
        所以 `lrc_path()` 仍然返回当前生效的那份。
        """
        old = self.entry(audio_path) or {}
        base_rel = (
            str(old.get("base_rel") or "")
            or str(old.get("rel") or "")
            or lrc.mirror_rel_path(audio_path)
        )
        edit_rel = lrc.edited_rel_path(base_rel)
        dest = self.abs_path(edit_rel)
        if not self._atomic_write(dest, data):
            return ""
        self.put(
            audio_path,
            rel=edit_rel,
            state=state,
            digest=content_hash(data),
            engine=engine,
            origin=None,
            base_rel=base_rel,
            edited=True,
            save=save,
        )
        return dest

    def write_edit_text(self, audio_path: str, text: str, **kwargs) -> str:
        """`write_edit()` 的文本版：同样按 UTF-8 带 BOM 落盘。"""
        raw = str(text or "").encode("utf-8")
        if not raw.startswith(b"\xef\xbb\xbf"):
            raw = b"\xef\xbb\xbf" + raw
        return self.write_edit(audio_path, raw, **kwargs)

    def restore_original(self, audio_path: str) -> bool:
        """「恢复原来歌词」：把当前生效的 `rel` 指回手改前的原版。

        原版文件一直在硬盘上（`base_rel`），所以恢复只是改记录、不重写任何
        内容；手改副本文件留着不删（用户反悔时可以再从目录里找回来）。
        """
        import time

        key = path_key(audio_path)
        item = self.sources.get(key)
        if not isinstance(item, dict):
            return False
        base_rel = str(item.get("base_rel") or "")
        if not base_rel:
            return False
        base = self.abs_path(base_rel)
        if not os.path.isfile(base):
            return False
        item["rel"] = base_rel
        item.pop("base_rel", None)
        item["edited"] = False
        mtime, size = self._stat(audio_path)
        item["mtime"], item["size"] = mtime, size
        try:
            with open(base, "rb") as fh:
                item["hash"] = content_hash(fh.read())
        except OSError:
            pass
        item["updated"] = round(time.time(), 3)
        self.sources[key] = item
        return self.save()

    @staticmethod
    def _atomic_write(dest: str, data: bytes) -> bool:
        directory = os.path.dirname(dest) or "."
        fd, tmp = -1, ""
        try:
            os.makedirs(directory, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=directory, prefix=".lyr-", suffix=".tmp")
            with os.fdopen(fd, "wb") as fh:
                fd = -1
                fh.write(data)
            os.replace(tmp, dest)
            return True
        except OSError:
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
            if tmp:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
            return False

    # ---------------------------------------------------------------- 变更
    def forget(
        self, audio_path: str, *, delete_file: bool = False, save: bool = True
    ) -> bool:
        """删掉这首歌的记录（`delete_file=True` 时连镜像歌词文件一起删）。

        对着干的两种事要分清：**忘记**（删歌 / 换歌 / 判定纯音乐）和
        **暂时读不到**（盘没插）—— 后者什么都不能动，白名单式的记录一律自愈。
        `save=False` 只给批量操作（`mark_instrumental_many()`）用：先改内存，最后落一次盘。
        """
        key = path_key(audio_path)
        item = self.sources.pop(key, None)
        if not isinstance(item, dict):
            return False
        if delete_file:
            rels: set[str] = set()
            for key_name in ("rel", "base_rel"):
                rel = str(item.get(key_name) or "")
                if not rel:
                    continue
                rels.add(rel)
                # 手改副本可能已经通过「恢复原来歌词」切回原版、不在 `rel` 里了，
                # 但它仍是这首歌的歌词文件：删歌时一并清掉，别留孤儿。
                rels.add(lrc.edited_rel_path(rel))
            for rel in rels:
                path = self.abs_path(rel) if rel else ""
                if path and os.path.isfile(path):
                    try:
                        os.unlink(path)
                    except OSError:
                        pass
        if not save:
            return True
        return self.save()

    def remove(self, audio_path: str) -> bool:
        """用户说"这首歌的歌词不要了"：记录 + 镜像文件一起清掉。"""
        return self.forget(audio_path, delete_file=True)

    def rename(self, old_path: str, new_path: str) -> bool:
        """歌被改名 / 移动了（我们自己的「移动文件」）：记录跟着走。

        镜像文件也一起搬（`os.replace`，同一个盘内是原子操作）：
        不搬的话旧路径下会留一份再没人认领的 `.lrc`，用户的歌词目录越用越乱。
        搬不动（跨盘 / 文件被占用）就**保留原相对路径**，宁可路径旧一点，
        也不能把已经写好的歌词弄丢。
        """
        old_key, new_key = path_key(old_path), path_key(new_path)
        item = self.sources.pop(old_key, None)
        if not isinstance(item, dict):
            return False

        def _move(old_rel: str, wanted_rel: str) -> str:
            if not old_rel:
                return old_rel
            src = self.abs_path(old_rel)
            dest = self.abs_path(wanted_rel)
            if os.path.normcase(src) != os.path.normcase(dest) and os.path.isfile(src):
                try:
                    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
                    os.replace(src, dest)
                    return wanted_rel
                except OSError:
                    return old_rel
            if os.path.normcase(src) == os.path.normcase(dest):
                return wanted_rel
            return old_rel

        old_rel = str(item.get("rel") or "")
        old_base = str(item.get("base_rel") or "")
        new_base = lrc.mirror_rel_path(new_path)
        if old_rel:
            if old_base and old_base != old_rel:
                # 当前是手改副本：原版与副本都要搬，否则原版会留在旧路径变孤儿
                moved_base = _move(old_base, new_base)
                wanted_edit = lrc.edited_rel_path(moved_base)
                moved_edit = _move(old_rel, wanted_edit)
                item["base_rel"] = moved_base
                item["rel"] = moved_edit
            else:
                item["rel"] = _move(old_rel, new_base)
                item.pop("base_rel", None)
        mtime, size = self._stat(new_path)
        item["mtime"], item["size"] = mtime, size
        self.sources[new_key] = item
        return self.save()

    def bump_attempts(self, audio_path: str) -> int:
        """记一次"试过了、没结果"；返回累计次数（达到 `MAX_ATTEMPTS` 就不再自动重试）。"""
        key = path_key(audio_path)
        item = dict(self.sources.get(key) or {})
        try:
            count = int(item.get("attempts", 0) or 0) + 1
        except (TypeError, ValueError):
            count = 1
        item["attempts"] = count
        item.setdefault("state", STATE_FAILED)
        if not self.has_lyrics(audio_path):
            item["state"] = STATE_FAILED
        self.sources[key] = item
        self.save()
        return count

    def mark_instrumental(
        self,
        audio_path: str,
        *,
        engine: str = "",
        confidence: float = 0.0,
        allow_edited: bool = False,
    ) -> bool:
        """记成「纯音乐」：没有歌词文件，但**也不要再送去识别**。

        为什么删掉可能存在的镜像歌词：判定纯音乐的前提是"我们确认这首歌没人唱"，
        留着上次生成的满屏错词只会让用户以为判定没生效（撤销时重新分析就好）。

        `allow_edited=True` 只给**用户手动点「这是纯音乐」**那条路（T136 续）：
        用户已经明确下了结论，手改副本也要一起清掉，不能让按钮看起来没反应。
        自动判定仍然保持默认 `False`，绝不替用户删掉手改过的歌词。
        """
        old = self.entry(audio_path) or {}
        if old.get("edited") and not allow_edited:
            return False        # 自动判定不许删掉用户手改过的那份歌词
        self.forget(audio_path, delete_file=True)
        self.put(audio_path, rel="", state=STATE_INSTRUMENTAL, engine=engine, confidence=confidence)
        return True

    def mark_instrumental_many(
        self,
        audio_paths,
        *,
        engine: str = "",
        confidence: float = 0.0,
        allow_edited: bool = False,
    ) -> int:
        """批量记成「纯音乐」：一条记录一次落盘（返回实际记了几首）。

        和单首 `mark_instrumental()` 的语义完全一致（含 `allow_edited` 的保护规则），
        只是把每次 `forget()` / `put()` 各写一次盘合并成最后 `save()` 一次 ——
        右键一次标几十首时，不能每首都重写一遍 `index.json`。
        """
        keys: set[str] = set()
        marked = 0
        for audio_path in audio_paths or []:
            key = path_key(audio_path)
            if not key or key in keys:
                continue
            keys.add(key)
            old = self.entry(audio_path) or {}
            if old.get("edited") and not allow_edited:
                continue        # 自动判定不许删掉用户手改过的那份歌词
            self.forget(audio_path, delete_file=True, save=False)
            self.put(
                audio_path,
                rel="",
                state=STATE_INSTRUMENTAL,
                engine=engine,
                confidence=confidence,
                save=False,
            )
            marked += 1
        if marked:
            self.save()
        return marked

    def clear_instrumental(self, audio_path: str) -> bool:
        """撤销「纯音乐」标记（用户说"这首明明有词"）：删记录，下次重新分析。"""
        if self.state(audio_path) != STATE_INSTRUMENTAL:
            return False
        return self.forget(audio_path)

    def clear_instrumental_all(self) -> int:
        """一次撤销全部纯音乐标记；返回撤销了几条（误判最容易是"整张专辑"）。"""
        keys = [
            key for key, item in list(self.sources.items())
            if isinstance(item, dict) and item.get("state") == STATE_INSTRUMENTAL
        ]
        for key in keys:
            self.sources.pop(key, None)
        if keys:
            self.save()
        return len(keys)

    def drop_missing(self, *, kinds: tuple[str, ...] = (STATE_SIDECAR,)) -> int:
        """清掉"元数据还在、镜像文件却没了"的记录（只动我们自己抄进来的那种）。

        只对 `sidecar` 生效：那份是"从歌曲旁边抄的副本"，副本没了下次自动重抄；
        用户导入 / 我们生成的记录留着，文件真丢了再重新生成也不迟（而且
        可能是他自己挪到别处了）。
        """
        gone = 0
        for key, item in list(self.sources.items()):
            if not isinstance(item, dict) or item.get("state") not in kinds:
                continue
            rel = str(item.get("rel") or "")
            if rel and os.path.isfile(self.abs_path(rel)):
                continue
            self.sources.pop(key, None)
            gone += 1
        if gone:
            self.save()
        return gone
