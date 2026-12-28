"""联网歌词（v24：只查 LRCLIB、手动触发、带节流）领域层 + 主窗口链路测试。

在防什么：
1. 只查 LRCLIB 公开 HTTPS API，不发音频；非 HTTPS 一律拒绝；没有 歌词网站A / 歌词网站B；
2. 请求之间按 `MIN_REQUEST_INTERVAL` 节流，429 / 503 按 Retry-After 有限重试；
3. 同歌手的时间轴用本地 ASR 锚点算全局偏移；翻唱 / 艺术家不符时**绝不**直接复用原唱时间轴；
4. 纯文本歌词用本地 ASR 锚点重建时间轴，低 confidence 不覆盖本机结果；
5. **自动路径绝不联网**（哪怕歌词功能开着、不是无头）；无头环境同样不发请求；
6. 配置 v23 → v24 收窄并发上限（旧默认 10 → 2，范围 1~5）。
"""
from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

from symmix import lyrics_online as lo  # noqa: E402
from symmix import lyrics_store as lyr_store  # noqa: E402
from symmix.config import DEFAULTS, Config  # noqa: E402


@pytest.fixture(autouse=True)
def _clear_online_cache():
    lo.clear_cache()
    yield
    lo.clear_cache()


def cand(**kw):
    src_text = kw.pop("text", "")
    lines = kw.pop("lines", None)
    if lines is None:
        parsed = lo.lrc.parse_auto(src_text)
        lines = [(ln.time, ln.text) for ln in parsed.lines]
    return lo.OnlineCandidate(
        source=kw.pop("source", "lrclib"),
        title=kw.pop("title", "测试歌"),
        artist=kw.pop("artist", "测试歌手"),
        duration=kw.pop("duration", 240.0),
        text=src_text or "\n".join(s for _t, s in lines),
        timed=kw.pop("timed", any(t > 0 for t, _s in lines)),
        lines=list(lines),
        meta_score=kw.pop("meta_score", 0.9),
        score=kw.pop("score", 0.9),
        artist_match=kw.pop("artist_match", True),
        **kw,
    )


def test_best_candidate_prefers_nearby_timed_over_slightly_higher_plain():
    """T131：带时间轴的候选只差一点分时优先选它，省掉整首歌本机识别。"""
    plain = cand(text="测试歌\n山风吹过老石桥", timed=False, score=0.92, meta_score=0.92)
    timed = cand(
        text="[00:10.00]测试歌\n[00:20.00]山风吹过老石桥",
        timed=True, score=0.84, meta_score=0.84,
    )
    picked = lo.best_candidate([plain, timed])
    assert picked is timed
    # 纯文本明显更匹配（差距超过余量）时仍按分数取纯文本。
    plain_strong = cand(text="测试歌", timed=False, score=0.98, meta_score=0.98)
    timed_weak = cand(
        text="[00:10.00]别的歌", timed=True, score=0.60, meta_score=0.60,
    )
    assert lo.best_candidate([plain_strong, timed_weak]) is plain_strong


def test_search_candidates_puts_a_nearby_timed_candidate_first_and_keeps_trying_variants(
    monkeypatch,
):
    """T131：同一源里纯文本分数略高也把带时间轴的排在前面；只有纯文本时不提前停止歌手重试。"""
    calls: list[str] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append(artist)
        if artist == "张三,李四,王五;":
            # 第一条组合只有纯文本（旧逻辑会就此停手，错过后面带时间轴的版本）。
            return [cand(
                source="lrclib", title="长街灯火亮", artist="李四", duration=252,
                text="长街灯火亮\n两排树影摇", timed=False,
            )]
        if artist == "张三 李四 王五":
            return [cand(
                source="lrclib", title="长街灯火亮", artist="李四", duration=252,
                text="[00:20.00]长街灯火亮\n[00:30.00]两排树影摇", timed=True,
            )]
        raise AssertionError(f"拿到带时间轴的版本后不该再请求：{artist}")

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    candidates, errors = lo.search_candidates(
        "长街灯火亮", "张三,李四,王五;", 252, ["lrclib"], path="D:/music/sample1.mp3",
    )
    assert errors == []
    assert calls == ["张三,李四,王五;", "张三 李四 王五"]
    assert candidates[0].timed is True
    assert candidates[0] is lo.best_candidate(candidates)


def test_pinyin_similarity_handles_homophone_misrecognition():
    """同音错字（测试歌 / 山风吹过老实桥）：字形相似度低，读音相似度要高。"""
    sim = lo.text_similarity("山风吹过老石桥", "山风吹过老实桥")
    assert sim >= 0.65
    assert lo.text_similarity("完全不同的一段文字", "another song") < 0.3
    assert "bie" in lo.phonetic_tokens("别")


def test_normalize_sources_keeps_order_and_rejects_unknown():
    assert lo.normalize_sources(["site_a", "lrclib", "lrclib", "bad"]) == ["lrclib"]
    assert lo.normalize_sources([]) == []
    assert lo.normalize_sources("oops") == ["lrclib"]


def test_builtin_sources_are_lrclib_only():
    """T152：联网只查 LRCLIB 公开 API，其它源（含旧的 歌词网站A / 歌词网站B）彻底移除。"""
    assert lo.DEFAULT_SOURCES == ("lrclib",)
    assert lo.BUILTIN_SOURCES == ("lrclib",)
    assert lo.source_label("lrclib") == "LRCLIB"
    assert lo.source_url("lrclib") == "https://lrclib.net"
    assert lo.source_url("site_a") == ""
    assert lo.source_url("site_b") == ""
    assert lo.source_url("unknown") == ""
    assert set(lo._FETCHERS) == {"lrclib"}
    assert not hasattr(lo, "SOURCE_SITE_A")
    assert not hasattr(lo, "SOURCE_SITE_B")
    assert not hasattr(lo, "_fetch_site_a")
    assert not hasattr(lo, "_fetch_site_b")
    assert "Symmix/" in lo.USER_AGENT
    assert "github.com/ScottYangTech/Symmix" in lo.USER_AGENT


def test_metadata_score_rewards_exact_match_and_penalizes_duration():
    good, artist_ok = lo.metadata_score("测试歌", "测试歌手", 240, "测试歌", "测试歌手", 241)
    bad, bad_artist = lo.metadata_score("测试歌", "测试歌手", 240, "测试歌", "别人", 450)
    assert good > 0.95 and artist_ok is True
    assert bad < good and bad_artist is False


def test_split_artists_handles_multi_artist_tags_without_breaking_band_names():
    """多歌手标签按明确分隔符拆开；没有空格的 AC/DC 不能被拆成两个人。"""
    assert lo.split_artists("张三,李四,王五;") == ["张三", "李四", "王五"]
    assert lo.split_artists("李四 / 王五") == ["李四", "王五"]
    assert lo.split_artists("A & B feat. C") == ["A", "B", "C"]
    assert lo.split_artists("AC/DC") == ["AC/DC"]
    assert lo.split_artists("  ") == []
    assert lo.split_artists("张三, 张三;李四") == ["张三", "李四"]


def test_query_variants_try_combined_and_each_artist_separately():
    """`长街灯火亮`：先原样，再把三个人名合成空格版，最后逐个歌手查。"""
    assert lo.query_variants("长街灯火亮", "张三,李四,王五;") == [
        ("长街灯火亮", "张三,李四,王五;"),
        ("长街灯火亮", "张三 李四 王五"),
        ("长街灯火亮", "张三"),
        ("长街灯火亮", "李四"),
        ("长街灯火亮", "王五"),
    ]
    assert lo.query_variants("Yellow", "Coldplay") == [("Yellow", "Coldplay")]
    assert lo.query_variants("Yellow", "") == [("Yellow", "")]


def test_clean_track_title_strips_track_number_and_artist_affix():
    """T136：标签标题 `126.测试歌手 - 测试歌` 要归一成 `测试歌`，但别误伤正常数字标题。"""
    assert lo.clean_track_title("126.测试歌手 - 测试歌", "测试歌手") == "测试歌"
    assert lo.clean_track_title("测试歌手 - 测试歌", "测试歌手") == "测试歌"
    assert lo.clean_track_title("测试歌 - 测试歌手", "测试歌手") == "测试歌"
    assert lo.clean_track_title("01、Yellow", "Coldplay") == "Yellow"
    assert lo.clean_track_title("2002年的示例歌曲", "人物G") == "2002年的示例歌曲"
    assert lo.clean_track_title("7 Demo Song", "Lukas Graham") == "7 Demo Song"
    assert lo.query_variants("126.测试歌手 - 测试歌", "测试歌手") == [("测试歌", "测试歌手")]

    score, artist_ok = lo.metadata_score(
        "126.测试歌手 - 测试歌", "测试歌手", 274.86, "测试歌", "测试歌手", 275.0,
    )
    assert score == 1.0 and artist_ok is True
    # 候选标题里带本地艺术家（`测试歌-测试歌手`）也按同一个标题比对
    score2, _ = lo.metadata_score(
        "126.测试歌手 - 测试歌", "测试歌手", 274.86, "测试歌-测试歌手", "测试歌手", 275.0,
    )
    assert score2 == 1.0


def test_search_candidates_queries_the_cleaned_title(monkeypatch):
    """T136：发给源的查询串必须是干净的 `测试歌`，不是带编号 / 歌手前缀的原标题。"""
    queries: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        queries.append((title, artist))
        return [cand(
            source="lrclib", title="测试歌", artist="测试歌手", duration=275.0,
            text="[00:20.00]第一句测试歌词\n[00:30.00]第二句测试歌词\n",
        )]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    candidates, errors = lo.search_candidates(
        "126.测试歌手 - 测试歌", "测试歌手", 274.86, ["lrclib"], path="D:/music/sample2.mp3",
    )
    assert errors == []
    assert queries == [("测试歌", "测试歌手")]
    assert candidates and candidates[0].meta_score == 1.0
    assert lo.adopt_timed_candidate(candidates[0]).adopted is True


def test_clean_track_title_strips_album_track_prefix():
    """T162：标题把专辑名 + 曲目编号粘在前面（`示例专辑02-测试歌`）时要剥成 `测试歌`。

    防的是：LRCLIB 的 search 是字面匹配，带着 `示例专辑02-` 整串查一条都搜不到，
    自动流程只能回退到整首本机识别；同时别误伤正常数字标题与普通连字符标题。
    """
    assert lo.clean_track_title("示例专辑02-测试歌", "测试歌手") == "测试歌"
    assert lo.clean_track_title("示例专辑03-测试歌", "") == "测试歌"
    assert lo.clean_track_title("126.测试歌手 - 示例专辑02-测试歌", "测试歌手") == "测试歌"
    assert lo.clean_track_title("测试歌手 - 示例专辑02-测试歌", "测试歌手") == "测试歌"
    assert lo.query_variants("示例专辑02-测试歌", "测试歌手") == [("测试歌", "测试歌手")]
    # 不误伤：正常数字标题、纯数字连字符、没有「专辑名 + 编号 + 分隔符」形状的都保持原样。
    assert lo.clean_track_title("2002年的示例歌曲", "人物G") == "2002年的示例歌曲"
    assert lo.clean_track_title("7 Demo Song", "Lukas Graham") == "7 Demo Song"
    assert lo.clean_track_title("123-456", "") == "123-456"
    assert lo.clean_track_title("测试歌 - 测试歌手", "测试歌手") == "测试歌"


def test_search_candidates_queries_bare_title_after_album_track_prefix(monkeypatch):
    """T162：`示例专辑02-测试歌` 发给源的是 `测试歌`，同歌手带时间轴候选直接采用。"""
    queries: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        queries.append((title, artist))
        return [cand(
            source="lrclib", title="测试歌", artist="测试歌手", duration=275.0,
            text="[00:20.00]第一句测试歌词\n[00:30.00]第二句测试歌词\n",
        )]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    candidates, errors = lo.search_candidates(
        "示例专辑02-测试歌", "测试歌手", 274.86, ["lrclib"], path="D:/music/sample3.mp3",
    )
    assert errors == []
    assert queries == [("测试歌", "测试歌手")]
    assert candidates and candidates[0].meta_score == 1.0
    assert lo.adopt_timed_candidate(candidates[0]).adopted is True


def test_multi_artist_metadata_accepts_any_member_in_any_order():
    """在线源只写其中一位、或顺序不同，也要把这首歌判为同一个艺术家匹配。"""
    scores = []
    for cand_artist in ("李四", "李四 / 王五", "王五、李四、张三"):
        score, artist_ok = lo.metadata_score(
            "长街灯火亮", "张三,李四,王五;", 252,
            "长街灯火亮", cand_artist, 252,
        )
        assert artist_ok is True
        assert score >= lo.STRONG_CONFIDENCE
        scores.append(score)
    bad, bad_ok = lo.metadata_score(
        "长街灯火亮", "张三,李四,王五;", 252,
        "长街灯火亮", "完全不同的歌手", 252,
    )
    assert bad_ok is False
    assert bad < min(scores)


def test_search_retries_individual_artists_after_multi_artist_query_fails(monkeypatch):
    """整串歌手名查不到（甚至报错）时继续用单个歌手重试，找到就停、不记成最终错误。"""
    calls: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append((title, artist))
        if artist == "张三,李四,王五;":
            raise RuntimeError("404")
        if artist == "李四":
            return [cand(
                source="lrclib", title="长街灯火亮", artist="李四", duration=252,
                text="[00:20.00]长街灯火亮\n[00:30.00]两排树影摇\n",
            )]
        return []

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    candidates, errors = lo.search_candidates(
        "长街灯火亮", "张三,李四,王五;", 252, ["lrclib"], path="D:/music/sample3.mp3",
    )
    assert errors == []
    assert calls == [
        ("长街灯火亮", "张三,李四,王五;"),
        ("长街灯火亮", "张三 李四 王五"),
        ("长街灯火亮", "张三"),
        ("长街灯火亮", "李四"),
    ]
    assert len(candidates) == 1
    assert candidates[0].artist == "李四"
    assert candidates[0].artist_match is True
    assert candidates[0].meta_score >= lo.STRONG_CONFIDENCE


def test_http_only_allows_https():
    with pytest.raises(ValueError):
        lo._http_get_json("http://example.com/lyrics.json")


def test_lrclib_search_uses_only_metadata_and_scores(monkeypatch):
    """适配器只把标题 / 艺术家 / 时长放进请求；返回带时间轴的 LRC 候选。"""
    seen: list[str] = []

    def fake_json(url, **kwargs):
        seen.append(url)
        assert "audio" not in url.lower()
        return [{
            "trackName": "测试歌", "artistName": "测试歌手", "duration": 240,
            "syncedLyrics": "[ti:测试歌]\n[00:38.74]山风吹过老石桥\n[00:48.21]河面倒映着晚霞\n",
        }]

    monkeypatch.setattr(lo, "_http_get_json", fake_json)
    candidates, errors = lo.search_candidates(
        "测试歌", "测试歌手", 240, ["lrclib"], path="D:/music/a.mp3",
    )
    assert errors == []
    assert len(candidates) == 1
    assert candidates[0].timed is True
    assert candidates[0].lines[0][1] == "山风吹过老石桥"
    assert candidates[0].artist_match is True
    assert "track_name=" in seen[0] and "artist_name=" in seen[0]
    again, _ = lo.search_candidates("测试歌", "测试歌手", 240, ["lrclib"], path="D:/music/a.mp3")
    assert len(again) == 1 and len(seen) == 1


def test_http_requests_are_throttled(monkeypatch):
    """T152：两次 HTTP 请求起点至少间隔 `MIN_REQUEST_INTERVAL` 秒。"""
    waits: list[float] = []
    monkeypatch.setattr(lo, "_LAST_REQUEST", 100.0)
    ticks = iter([100.1, 100.85])
    monkeypatch.setattr(lo.time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(lo.time, "sleep", lambda seconds: waits.append(round(float(seconds), 3)))
    lo._throttle()
    assert waits == [0.65]
    # 没有历史记录（首次请求）时不等待。
    waits.clear()
    monkeypatch.setattr(lo, "_LAST_REQUEST", float("-inf"))
    monkeypatch.setattr(lo.time, "monotonic", lambda: 200.0)
    lo._throttle()
    assert waits == []


def test_http_429_honours_retry_after_then_succeeds(monkeypatch):
    """T152：429 / 503 必须按 Retry-After 退避（有限次），不能立刻重试打爆公共 API。"""
    import urllib.error
    from email.message import Message

    class FakeResponse:
        def __init__(self, body: bytes) -> None:
            self._body = body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, n: int = -1) -> bytes:
            return self._body

    calls: list[str] = []
    sleeps: list[float] = []
    headers = Message()
    headers["Retry-After"] = "2"

    def fake_urlopen(req, timeout=0):
        calls.append(req.full_url)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many", headers, None)
        return FakeResponse(b'[{"trackName": "x"}]')

    monkeypatch.setattr(lo, "_throttle", lambda: None)
    monkeypatch.setattr(lo.time, "sleep", lambda seconds: sleeps.append(float(seconds)))
    monkeypatch.setattr(lo.urllib.request, "urlopen", fake_urlopen)
    data = lo._http_get_json("https://lrclib.net/api/search?q=x")
    assert data == [{"trackName": "x"}]
    assert len(calls) == 2
    # T152：至少按 Retry-After 等 2 秒，另加最多 30% 的随机抖动。
    assert len(sleeps) == 1 and 2.0 <= sleeps[0] <= 2.6
    assert lo._retry_after_seconds("3") == 3.0
    assert lo._retry_after_seconds("") is None


def test_timed_same_artist_gets_global_offset_from_asr():
    c = cand(text="[00:10.00]山风吹过老石桥\n[00:20.00]河面倒映着晚霞\n")
    asr = [(11.5, "山风吹过老实桥"), (21.3, "河面倒映着晚霞")]
    merged = lo.merge_with_asr(c, asr)
    assert merged.adopted is True
    assert merged.timing_source == "online_shifted"
    assert merged.timing_offset == pytest.approx(1.4, abs=0.15)
    assert merged.lines[0][0] == pytest.approx(11.4, abs=0.15)
    assert merged.lines[1][1] == "河面倒映着晚霞"


def test_cover_version_never_blindly_reuses_original_timing():
    """翻唱 / 艺术家不符：没有本机锚点时只当候选，绝不直接采用原时间轴。"""
    c = cand(
        text="[00:10.00]第一句\n[00:20.00]第二句\n",
        artist="原唱歌手", artist_match=False, score=0.6, meta_score=0.6,
    )
    assert lo.adopt_timed_candidate(c).adopted is False
    assert lo.merge_with_asr(c, []).adopted is False
    rebuilt = lo.merge_with_asr(c, [(30.0, "第一句"), (40.0, "第二句")])
    assert rebuilt.adopted is True
    assert rebuilt.timing_source == "asr_anchors"
    assert rebuilt.lines[0][0] == pytest.approx(30.0)
    assert rebuilt.lines[1][0] == pytest.approx(40.0)


def test_plain_text_uses_online_text_with_local_timing():
    c = cand(
        text="山风吹过老石桥\n河面倒映着晚霞\n远处传来钟声\n",
        timed=False,
        lines=[(0.0, "山风吹过老石桥"), (0.0, "河面倒映着晚霞"), (0.0, "远处传来钟声")],
        score=0.75, meta_score=0.75, artist_match=True,
    )
    asr = [(12.0, "山风吹过老实桥"), (22.0, "河面倒映着晚霞"), (34.0, "远处传来钟声")]
    merged = lo.merge_with_asr(c, asr)
    assert merged.adopted is True
    assert merged.timed is True
    assert merged.timing_source in ("asr_anchors", "asr_spread")
    assert [s for _t, s in merged.lines] == ["山风吹过老石桥", "河面倒映着晚霞", "远处传来钟声"]
    assert merged.lines[0][0] == pytest.approx(12.0, abs=1.0)
    assert merged.lines[-1][0] >= 30.0


def test_low_confidence_candidate_does_not_overwrite_local_result():
    c = cand(text="[00:10.00]完全无关的歌词\n", score=0.2, meta_score=0.2, artist_match=False)
    merged = lo.merge_with_asr(c, [(10.0, "本地识别出的测试歌词")])
    assert merged.adopted is False
    assert merged.reason in ("low_confidence", "cover_needs_anchors")


def test_online_metadata_roundtrip_and_store_clears_on_other_state(tmp_path):
    c = cand(text="[00:10.00]测试歌\n")
    restored = lo.candidate_from_dict(c.to_dict())
    assert restored is not None and restored.timed is True and restored.lines[0][0] == 10.0
    store = lyr_store.LyricsStore(str(tmp_path / "lyrics"))
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    dest = store.write_text(
        str(audio), "[00:10.00]测试歌\n", state=lyr_store.STATE_ONLINE,
        provider="lrclib", timing_source="online_shifted", timing_offset=1.4,
    )
    assert dest and os.path.isfile(dest)
    entry = store.entry(str(audio))
    assert entry["state"] == lyr_store.STATE_ONLINE
    assert entry["provider"] == "lrclib" and entry["timing_source"] == "online_shifted"
    store.write_text(str(audio), "[00:10.00]本机词\n", state=lyr_store.STATE_GENERATED, force=True)
    entry = store.entry(str(audio))
    assert "provider" not in entry and "timing_source" not in entry


def test_config_v24_narrows_online_parallel_and_drops_old_online_keys(tmp_path):
    """T152：并发默认 2（范围 1~5）；旧默认 10 迁到 2、手改越界夹回 5。"""
    cfg = Config(str(tmp_path / "default.json"))
    assert cfg.get("version") == DEFAULTS["version"] >= 24
    assert "lyrics_online_enabled" not in DEFAULTS
    assert "lyrics_online_sources" not in DEFAULTS
    assert cfg.get("lyrics_online_parallel") == 2

    path = tmp_path / "old.json"
    path.write_text(json.dumps({"version": 16, "lyrics_enabled": True}), encoding="utf-8")
    old = Config(str(path))
    assert old.get("version") == DEFAULTS["version"]
    assert "lyrics_online_enabled" not in old.data
    assert "lyrics_online_sources" not in old.data
    assert old.get("lyrics_online_parallel") == 2

    old_default = tmp_path / "old_default.json"
    old_default.write_text(json.dumps({
        "version": 23, "lyrics_online_parallel": 10,
    }), encoding="utf-8")
    migrated = Config(str(old_default))
    assert migrated.get("lyrics_online_parallel") == 2, "旧的默认 10 要迁到新默认 2"

    keep = tmp_path / "keep.json"
    keep.write_text(json.dumps({
        "version": 17, "lyrics_enabled": True, "lyrics_online_enabled": False,
        "lyrics_online_sources": ["site_a", "bad", "site_a"],
        "lyrics_online_parallel": 999,
    }), encoding="utf-8")
    kept = Config(str(keep))
    assert kept.get("version") == DEFAULTS["version"]
    assert "lyrics_online_enabled" not in kept.data
    assert "lyrics_online_sources" not in kept.data
    assert kept.get("lyrics_enabled") is True
    assert kept.get("lyrics_online_parallel") == 5


def test_auto_lyrics_tries_online_once_then_falls_back_to_asr(tmp_path, monkeypatch):
    """T154：自动流程（本地没有）先联网查一次；查过 / 没结果才走本机识别，不重复联网。"""
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    win = MainWindow(cfg)
    online: list[str] = []
    local: list[str] = []
    monkeypatch.setattr(
        win, "_start_online_lyrics_job",
        lambda path, force=False: online.append(path) or True,
    )
    monkeypatch.setattr(
        win, "_start_lyrics_job",
        lambda path, force=False, restart=False: local.append(path),
    )
    monkeypatch.setattr(win, "_maybe_download_lyrics_components", lambda: False)
    monkeypatch.setattr(win, "_lyrics_ready", lambda: True)
    monkeypatch.setattr(mw, "headless", lambda: False)
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    try:
        win._maybe_auto_lyrics(str(audio), None, False)
        assert online == [str(audio)], "本地没有歌词时自动流程先联网查一次"
        assert local == [], "联网还没结果，不能同时抢跑本机识别"
        win._maybe_auto_lyrics(str(audio), None, False)
        assert online == [str(audio)], "同一首歌一轮自动获取只联网一次"
        assert local == [str(audio)], "联网查过之后才轮到本机识别"
        win.set_lyrics_enabled(False, save=False)
        win._maybe_auto_lyrics(str(audio), None, False)
        assert online == [str(audio)] and local == [str(audio)]
    finally:
        win.close()
        win.deleteLater()


def test_window_writes_online_result_and_source_line(tmp_path, monkeypatch):
    from symmix.playlist import Track
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setattr(mw, "headless", lambda: True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    win = MainWindow(cfg)
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    track = Track(path=str(audio), title="测试歌", artist="测试歌手", duration=240.0)
    win.playlist.set_tracks([track])
    win.playlist.current_index = 0
    try:
        c = cand(text="[00:38.74]山风吹过老石桥\n[00:48.21]河面倒映着晚霞\n")
        win._online_job_done({"path": str(audio), "ok": True, "candidate": c.to_dict(), "errors": []})
        assert win.lyrics.state(str(audio)) == lyr_store.STATE_ONLINE
        assert win.lyrics_panel.state() == "timed"
        assert "联网歌词" in win.lyrics_panel.source()
        assert "LRCLIB" in win.lyrics_panel.source()
        assert "不得商用" in win.lyrics_panel.source(), "联网歌词的来源行缺少个人学习 / 不得商用声明"
        assert win.lyrics.entry(str(audio))["provider"] == "lrclib"
        assert "已采用联网歌词" in win.status_label.text()
    finally:
        win.close()
        win.deleteLater()


def test_window_edited_online_lyrics_still_show_original_source(tmp_path, monkeypatch):
    """手改联网歌词后：记录里的 provider 不丢，来源行写清「改自 联网歌词（LRCLIB）」。"""
    from symmix.playlist import Track
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setattr(mw, "headless", lambda: True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    win = MainWindow(cfg)
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    track = Track(path=str(audio), title="测试歌", artist="测试歌手", duration=240.0)
    win.playlist.set_tracks([track])
    win.playlist.current_index = 0
    try:
        c = cand(text="[00:38.74]山风吹过老石桥\n[00:48.21]河面倒映着晚霞\n")
        win._online_job_done({"path": str(audio), "ok": True, "candidate": c.to_dict(), "errors": []})
        before = win.lyrics.entry(str(audio))
        assert before["provider"] == "lrclib"

        win.lyrics.write_edit_text(
            str(audio), "[00:38.74]山风吹过老石桥（改）\n", state=lyr_store.STATE_ONLINE
        )
        entry = win.lyrics.entry(str(audio))
        assert entry["edited"] is True and entry["provider"] == "lrclib"
        assert entry["timing_source"] == before.get("timing_source", "")
        win._lyrics_cache.clear()
        source = win._lyrics_source_text(str(audio))
        assert "你修改的副本" in source
        assert "联网歌词" in source and "LRCLIB" in source
    finally:
        win.close()
        win.deleteLater()


def test_window_reports_plain_online_candidate_and_adopts_it_when_asr_is_empty(
    tmp_path, monkeypatch,
):
    """T131：纯文本候选也要有回执；ASR 装好后识别为空也不能丢掉强匹配的在线纯文本。"""
    from symmix.playlist import Track
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setattr(mw, "headless", lambda: True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    win = MainWindow(cfg)
    audio = tmp_path / "plain-song.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    track = Track(path=str(audio), title="测试歌", artist="测试歌手", duration=240.0)
    win.playlist.set_tracks([track])
    win.playlist.current_index = 0
    try:
        # 1) 纯文本、分数中等：不能采用，但状态行必须说清楚“联网找到了纯文本”。
        medium = cand(
            text="测试歌\n山风吹过老石桥", timed=False, score=0.7, meta_score=0.7,
        )
        monkeypatch.setattr(win, "_lyrics_ready", lambda: False)
        monkeypatch.setattr(win, "_maybe_download_lyrics_components", lambda: False)
        win._online_job_done({
            "path": str(audio), "ok": True, "candidate": medium.to_dict(), "errors": [],
        })
        assert "纯文本歌词" in win.status_label.text()
        assert "LRCLIB" in win.status_label.text()

        # 2) 强匹配纯文本 + ASR 返回空 segments：必须采用在线文本，不能标纯音乐。
        strong = cand(
            text="测试歌\n山风吹过老石桥", timed=False,
            score=lo.STRONG_CONFIDENCE + 0.05, meta_score=lo.STRONG_CONFIDENCE + 0.05,
            artist_match=True,
        )
        win._online_candidates[win._lyrics_key(str(audio))] = strong.to_dict()
        win._lyrics_job_done({
            "path": str(audio), "ok": True, "force": False,
            "ratio": 0.0, "segments": [],
        })
        assert win.lyrics.state(str(audio)) == lyr_store.STATE_ONLINE
        parsed = win._load_lyrics(str(audio), force=True)
        assert parsed is not None and "测试歌" in parsed.plain_text()
        assert win.lyrics.state(str(audio)) != lyr_store.STATE_INSTRUMENTAL

        # 3) ASR 进程失败同样可以先采用这份强匹配在线纯文本。
        win.lyrics.forget(str(audio), delete_file=True)
        win._online_candidates[win._lyrics_key(str(audio))] = strong.to_dict()
        win._lyrics_job_done({
            "path": str(audio), "ok": False, "error": "boom", "force": False,
            "ratio": 0.0, "segments": [],
        })
        assert win.lyrics.state(str(audio)) == lyr_store.STATE_ONLINE
    finally:
        win.close()
        win.deleteLater()


def test_online_jobs_are_queued_fifo_above_the_parallel_limit(tmp_path, monkeypatch):
    """T131：联网搜索有并发上限，满员排队不丢请求，任一条 finished 后自动接着起。"""
    from symmix.playlist import Track
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setattr(mw, "headless", lambda: True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    win = MainWindow(cfg)
    tracks = []
    audios = []
    for name in ("a.mp3", "b.mp3"):
        audio = tmp_path / name
        audio.write_bytes(b"ID3" + b"0" * 32)
        audios.append(str(audio))
        tracks.append(Track(path=str(audio), title=name[:-4], artist="X", duration=120.0))
    win.playlist.set_tracks(tracks)
    win.playlist.current_index = 1
    monkeypatch.setattr(win, "_online_parallel_limit", lambda: 1)
    monkeypatch.setattr(win, "_online_meta", lambda path: ("Song", "Artist", 120.0))

    class FakeJob:
        def __init__(self, path: str) -> None:
            self.path = path

        def isRunning(self) -> bool:            # noqa: N802
            return True

        def requestInterruption(self) -> None:  # noqa: N802
            pass

    launched: list[tuple[str, bool]] = []

    def fake_launch(path: str, *, force: bool = False) -> bool:
        launched.append((path, force))
        win._online_jobs[win._lyrics_key(path)] = FakeJob(path)
        return True

    monkeypatch.setattr(win, "_launch_online_job", fake_launch)
    try:
        assert win._start_online_lyrics_job(audios[0]) is True
        assert win._start_online_lyrics_job(audios[1]) is True
        assert launched == [(audios[0], False)]
        assert win._online_queued(audios[1]) is True
        assert win._online_queue == [(audios[1], False)]

        fake = win._online_jobs[win._lyrics_key(audios[0])]
        monkeypatch.setattr(mw.MainWindow, "sender", lambda self: fake)
        win._online_job_finished()
        assert launched == [(audios[0], False), (audios[1], False)]
        assert win._online_queue == []
        assert win._online_queued(audios[1]) is False
    finally:
        win.close()
        win.deleteLater()


def test_window_merges_online_text_with_asr_timing(tmp_path, monkeypatch):
    from symmix.playlist import Track
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setattr(mw, "headless", lambda: True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    win = MainWindow(cfg)
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    track = Track(path=str(audio), title="测试歌", artist="测试歌手", duration=240.0)
    win.playlist.set_tracks([track])
    win.playlist.current_index = 0
    try:
        c = cand(
            text="[00:10.00]山风吹过老石桥\n[00:20.00]河面倒映着晚霞\n",
            artist="原唱", artist_match=False, score=0.6, meta_score=0.6,
        )
        win._online_candidates[win._lyrics_key(str(audio))] = c.to_dict()
        win._write_generated_lyrics(
            str(audio), [(30.0, "山风吹过老实桥"), (40.0, "河面倒映着晚霞")], quiet=True,
        )
        entry = win.lyrics.entry(str(audio))
        assert entry["state"] == lyr_store.STATE_ONLINE
        assert entry["timing_source"] == "asr_anchors"
        parsed = win._load_lyrics(str(audio), force=True)
        assert parsed is not None
        assert parsed.lines[0].text == "山风吹过老石桥"
        assert parsed.lines[0].time == pytest.approx(30.0)
    finally:
        win.close()
        win.deleteLater()


def test_settings_lyrics_switch_disables_options_and_shows_source_urls(tmp_path):
    """T130 / T136：总开关关掉时下面所有选项变灰但值不变；没有联网开关 / 联网源按钮；
    源清单写清网址、不可编辑；全局「时间偏移」已整项删除，只剩字形下拉框。"""
    from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QTabWidget
    from symmix.ui.settings_dialog import SettingsDialog

    app = QApplication.instance() or QApplication([])
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", False)
    cfg.set("lyrics_script", "traditional")
    cfg.set("lyrics_parallel", 3)
    cfg.set("lyrics_online_parallel", 12)
    cfg.set("lyrics_start_delay", 22)
    dlg = SettingsDialog(cfg)
    try:
        tabs = dlg.findChild(QTabWidget)
        tabs.setCurrentWidget(dlg.lyrics_page)
        dlg.show()
        app.processEvents()
        assert dlg.lyrics_enabled.isEnabled() is True
        assert dlg.lyrics_options.isEnabled() is False
        assert not hasattr(dlg, "lyrics_online_enabled")
        assert not hasattr(dlg, "btn_online_sources")
        assert not hasattr(dlg, "lyrics_delay")
        text = dlg.lyrics_online_sources_label.text()
        assert "lrclib.net" in text
        assert "music.lyricswebsitea.com" not in text and "lyricswebsiteb" not in text
        assert "自动获取等待" in text and "429 / 503" in text
        assert "0.75 秒" in text and "手动选择" in text
        assert "联网源…" not in text
        assert "不得用于商业用途" in text, f"设置页缺少联网歌词免责声明：{text}"

        # T135：中文简繁设置只管本机生成歌词，只有简体 / 繁体两档，旁边写明范围
        assert dlg.lyrics_script.count() == 2
        assert dlg.lyrics_script.itemData(0) == "simplified"
        assert dlg.lyrics_script.itemData(1) == "traditional"
        labels = [label.text() for label in dlg.lyrics_page.findChildren(QLabel)]
        assert any("程序本地解析的中文简繁设置" in text for text in labels), labels
        assert not any("时间偏移" in text for text in labels), labels
        hint = dlg.lyrics_script_hint.text()
        assert "旁挂 .lrc" in hint and "联网歌词" in hint and "繁简体转换" in hint
        assert "手改副本" in hint
        # T136 续 / T137：说明统一叫「中文简繁设置」、不再出现旧的「字形设置」；
        # 统计已搬回「歌词」标题后面的括号里，不再和说明挤在同一段。
        assert "中文简繁设置" in hint and "字形设置" not in hint
        stats = dlg.lyrics_stats.text()
        assert stats.startswith("（已收录") and "首判定为纯音乐）" in stats
        switch = dlg.lyrics_online_hint.text()
        assert "打开后显示歌词面板" in switch and "手动选择" in switch
        assert "LRCLIB" in switch and "100%" in switch
        assert "多份会先让你选" in switch and "本地没有时" in switch
        assert any("自动获取歌词等待（10~30 秒）" in text for text in labels), labels
        assert any(
            "先自动联网查 LRCLIB" in text and "本机识别" in text and "多份" in text
            for text in labels
        ), labels
        assert "0.75" in dlg.lyrics_online_sources_label.text()
        assert not any("打开后：显示歌词面板" in text for text in labels)
        assert not any("字形设置" in text for text in labels)

        # 关着的时候值原样在控件里；打开总开关后整块可用、值仍未变
        assert dlg.lyrics_script.currentData() == "traditional"
        assert dlg.lyrics_parallel.value() == 3
        assert dlg.lyrics_online_parallel.value() == 5
        assert dlg.lyrics_start_delay.value() == 22
        dlg.lyrics_enabled.setChecked(True)
        assert dlg.lyrics_options.isEnabled() is True
        dlg.lyrics_enabled.setChecked(False)
        assert dlg.lyrics_options.isEnabled() is False
        assert dlg.lyrics_script.currentData() == "traditional"
        assert dlg.lyrics_parallel.value() == 3
        assert dlg.lyrics_online_parallel.value() == 5
        assert dlg.lyrics_start_delay.value() == 22

        # 字形下拉框按字长收窄（T130），不再有和它同排的数字框
        assert dlg.lyrics_script.sizeAdjustPolicy() == QComboBox.AdjustToContents
        assert dlg.lyrics_script.width() < dlg.width() * 0.6
    finally:
        dlg.deleteLater()


# ------------------------------------------------------------------ T163 两轮查询 / 文件名元数据修复
def test_cmp_text_and_text_similarity_normalize_script():
    """T163：比对前统一字形（繁 → 简），简繁混写不会把同一句判成不同句。"""
    assert lo._cmp_text("愛") == lo._cmp_text("爱")
    assert lo._cmp_text("舊夢") == lo._cmp_text("旧梦")
    assert lo.text_similarity("舊夢飛翔", "旧梦飞翔") >= 0.99
    # 字形归一化只用于比较：不改写原文（原文照旧是繁体）
    assert lo.zhconv.to_simplified("舊夢") == "旧梦"


def test_strip_filename_suffixes_and_tokens():
    """T163：文件名后缀 / 分隔符 / 中英交界的拆分规则。"""
    assert lo.strip_filename_suffixes("歌曲甲 (Live)") == "歌曲甲"
    assert lo.strip_filename_suffixes("歌曲甲（伴奏）[HQ]") == "歌曲甲"
    assert lo.strip_filename_suffixes("(纯伴奏)") == "(纯伴奏)"   # 剥完不能为空
    assert lo.filename_tokens("歌甲 - 歌曲甲 (Live)") == ["歌甲", "歌曲甲"]
    assert lo.filename_tokens("歌曲甲_歌甲") == ["歌曲甲", "歌甲"]
    assert lo.filename_tokens("歌曲甲 RenwuV") == ["歌曲甲", "RenwuV"]        # 中英交界
    assert lo.filename_tokens("歌甲 歌曲甲") == ["歌甲", "歌曲甲"]           # 纯中文按空格
    assert lo.filename_tokens("Self-Control") == ["Self-Control"]       # 纯英文词内连字符不拆
    assert lo.filename_tokens("7 Demo Song") == ["7 Demo Song"]         # 纯英文不按空格拆
    assert lo.filename_tokens("歌曲甲") == ["歌曲甲"]


def test_metadata_hypotheses_repair_from_filename():
    """T163：标签齐全不看文件名；缺一项由文件名补；标签标题就是文件名时当作没标题。"""
    assert lo.metadata_hypotheses("歌曲甲", "歌甲", "随便什么文件名") == [("歌曲甲", "歌甲")]
    assert lo.metadata_hypotheses("歌曲甲", "", "歌甲 - 歌曲甲") == [("歌曲甲", "歌甲")]
    assert lo.metadata_hypotheses("", "歌甲", "歌甲 - 歌曲甲") == [("歌曲甲", "歌甲")]
    hyps = lo.metadata_hypotheses("歌甲 - 歌曲甲", "", "歌甲 - 歌曲甲")
    assert hyps[0] == ("歌曲甲", "歌甲")
    assert ("歌甲", "歌曲甲") in hyps
    # 冲突：token 与原标签字段相同 / 互相包含，不能拿来填缺的那一项
    assert lo.metadata_hypotheses("歌曲甲", "", "歌曲甲 - 歌曲甲") == [("歌曲甲", "")]
    assert lo.metadata_hypotheses("歌甲 - 歌曲甲", "歌甲", "歌甲 - 歌曲甲") == [("歌曲甲", "歌甲")]
    # 都没标签：两种顺序，最多 FILENAME_HYPOTHESIS_MAX 条
    assert lo.metadata_hypotheses("", "", "歌甲 - 歌曲甲") == [("歌曲甲", "歌甲"), ("歌甲", "歌曲甲")]
    assert lo.metadata_hypotheses("", "", "歌曲甲") == [("歌曲甲", "")]
    assert len(lo.metadata_hypotheses("", "", "歌甲 - 歌曲甲")) <= lo.FILENAME_HYPOTHESIS_MAX
    # 多歌手原串保留，交给 query_variants() 拆整串 / 空格 / 逐个
    assert lo.metadata_hypotheses("长街灯火亮", "张三,李四,王五;", "x") == [
        ("长街灯火亮", "张三,李四,王五;")
    ]


def test_album_corroborates_requires_artist_or_album_match():
    """T163：别名采用的专辑印证：候选专辑含歌手名，或双方专辑名相似。"""
    assert lo.album_corroborates("歌甲精选", "歌甲", "") is True
    assert lo.album_corroborates("歌曲甲", "歌甲", "歌曲甲") is True
    assert lo.album_corroborates("别的专辑", "歌甲", "歌曲甲") is False
    assert lo.album_corroborates("", "歌甲", "歌曲甲") is False


def _two_round_fetch(monkeypatch, round1, round2):
    """T163：按「有没有歌手」返回第一轮 / 第二轮的假响应，并记录查询串。"""
    calls: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append((title, artist))
        return list(round1 if artist else round2)

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    return calls


def test_two_round_text_reference_adopts_misspelled_artist(monkeypatch):
    """T163 用户实测《歌曲甲》：第一轮按「歌名 + 歌手」只拿到纯文本（在线写成「歌乙」），
    第二轮只用歌名查拿到带时间轴版本，文本一致 → 直接采用时间轴，省掉 2~3 分钟本机识别。"""
    plain = "山风吹过老石桥\n河面倒映着晚霞\n远处传来钟声"
    timed_lines = [
        (10.0, "山风吹过老石桥"), (20.0, "河面倒映着晚霞"), (30.0, "远处传来钟声"),
    ]
    round1 = [
        cand(source="lrclib", title="歌曲甲", artist="歌乙", duration=250.0,
             text=plain, timed=False),
    ]
    round2 = [
        cand(source="lrclib", title="歌曲甲", artist="歌乙", duration=250.0,
             text="[00:10.00]山风吹过老石桥\n[00:20.00]河面倒映着晚霞\n[00:30.00]远处传来钟声\n",
             timed=True, lines=timed_lines),
    ]
    calls = _two_round_fetch(monkeypatch, round1, round2)
    got, errors = lo.search_candidates(
        "歌曲甲", "歌甲", 250.0, ["lrclib"], path="D:/music/歌曲甲.mp3", stem="歌曲甲",
    )
    assert errors == []
    assert calls == [("歌曲甲", "歌甲"), ("歌曲甲", "")], "第一轮没采用就必须再用纯歌名查一遍"
    timed = next(c for c in got if c.timed)
    assert timed.alias_adopted is True
    assert timed.note["kind"] == "text_match"
    assert timed.note["online_artist"] == "歌乙"
    assert float(timed.note["match"]) >= lo.TEXT_MATCH_MIN
    adopted = lo.adopt_timed_candidate(timed)
    assert adopted.adopted is True
    assert adopted.timing_source == "online"
    assert adopted.note["kind"] == "text_match"
    assert got[0] is timed, "被采用的带时间轴候选要排在第一位"



def test_two_round_alias_needs_album_corroboration(monkeypatch):
    """T163：第一轮什么都没查到（没有参照文本）时，第二轮要靠专辑印证才采用。"""
    def timed_only(album):
        return [
            cand(source="lrclib", title="歌曲甲", artist="歌乙", duration=250.0,
                 album=album, text="[00:10.00]第一句测试歌词\n", timed=True),
        ]

    _two_round_fetch(monkeypatch, [], timed_only("歌甲精选"))
    got, _errors = lo.search_candidates(
        "歌曲甲", "歌甲", 250.0, ["lrclib"], path="D:/music/a.mp3", stem="歌曲甲",
    )
    timed = next(c for c in got if c.timed)
    assert timed.alias_adopted is True
    assert timed.note["kind"] == "alias_artist"
    assert timed.note["online_artist"] == "歌乙"
    assert lo.adopt_timed_candidate(timed).adopted is True

    # 专辑对不上、又没有参照文本 → 不能采用（宁可交给本机识别）
    lo.clear_cache()
    _two_round_fetch(monkeypatch, [], timed_only("另一张专辑"))
    got2, _errors2 = lo.search_candidates(
        "歌曲甲", "歌甲", 250.0, ["lrclib"], path="D:/music/b.mp3", stem="歌曲甲",
    )
    timed2 = next(c for c in got2 if c.timed)
    assert timed2.alias_adopted is False
    assert lo.adopt_timed_candidate(timed2).adopted is False


def test_two_round_text_reference_rejects_unrelated_text(monkeypatch):
    """T163：第二轮候选歌词文本与参照文本对不上（< TEXT_MATCH_MIN）就不采用。"""
    round1 = [
        cand(source="lrclib", title="歌曲甲", artist="歌甲", duration=250.0,
             text="山风吹过老石桥\n河面倒映着晚霞\n远处传来钟声", timed=False),
    ]
    round2 = [
        cand(source="lrclib", title="歌曲甲", artist="歌乙", duration=250.0,
             text="[00:10.00]另一首完全不同歌词\n[00:20.00]与参照文本毫无关系\n", timed=True),
    ]
    _two_round_fetch(monkeypatch, round1, round2)
    got, _errors = lo.search_candidates(
        "歌曲甲", "歌甲", 250.0, ["lrclib"], path="D:/music/c.mp3", stem="歌曲甲",
    )
    timed = next(c for c in got if c.timed)
    assert timed.alias_adopted is False
    assert lo.adopt_timed_candidate(timed).adopted is False


def test_two_round_requires_duration_close(monkeypatch):
    """T163：时长差超过 DURATION_MATCH_TOLERANCE 秒就不是同一版，文本再像也不采用。"""
    plain = "山风吹过老石桥\n河面倒映着晚霞\n远处传来钟声"
    round1 = [
        cand(source="lrclib", title="歌曲甲", artist="歌甲", duration=250.0,
             text=plain, timed=False),
    ]
    round2 = [
        cand(source="lrclib", title="歌曲甲", artist="歌甲", duration=262.0,
             text="[00:10.00]山风吹过老石桥\n[00:20.00]河面倒映着晚霞\n[00:30.00]远处传来钟声\n",
             timed=True),
    ]
    _two_round_fetch(monkeypatch, round1, round2)
    got, _errors = lo.search_candidates(
        "歌曲甲", "歌甲", 250.0, ["lrclib"], path="D:/music/d.mp3", stem="歌曲甲",
    )
    timed = next(c for c in got if c.timed)
    assert timed.alias_adopted is False


def test_search_repairs_missing_artist_from_filename(monkeypatch):
    """T163：标签只有歌名、文件名是「歌手 - 歌名」时，第一轮就用文件名补出来的歌手查。"""
    calls: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append((title, artist))
        if artist == "歌甲":
            return [
                cand(source="lrclib", title="歌曲甲", artist="歌甲", duration=250.0,
                     text="[00:10.00]第一句测试歌词\n", timed=True),
            ]
        return []

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    got, errors = lo.search_candidates(
        "歌曲甲", "", 250.0, ["lrclib"], path="D:/music/x.mp3", stem="歌甲 - 歌曲甲",
    )
    assert errors == []
    assert calls == [("歌曲甲", "歌甲")], "第一轮直接强匹配就采用，不再发第二轮"
    assert got and got[0].artist_match is True
    assert lo.adopt_timed_candidate(got[0]).adopted is True


def test_single_word_stem_queries_title_only(monkeypatch):
    """T163：文件名只有一个词（认不出歌手）→ 只用歌名查，第二轮不重复发同一请求。"""
    calls: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append((title, artist))
        return []

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    lo.search_candidates(
        "歌曲甲", "", 250.0, ["lrclib"], path="D:/music/歌曲甲.mp3", stem="歌曲甲",
    )
    assert calls == [("歌曲甲", "")]


def test_merge_with_asr_rejects_online_text_when_artist_differs_and_text_differs():
    """T163：歌手没有严格匹配时，在线文本与本机识别文本 < ASR_TEXT_MIN_SIM 就不保留。"""
    c = cand(
        text="[00:10.00]完全无关的在线歌词内容\n",
        artist="别的歌手", artist_match=False, score=0.8, meta_score=0.8,
    )
    merged = lo.merge_with_asr(c, [(10.0, "本机识别出的另一首歌的歌词")])
    assert merged.adopted is False
    assert merged.reason == "low_confidence"

    # 文本相似度够高时仍按本机锚点重建（不因为歌手写法不同就丢掉对照）
    c2 = cand(
        text="[00:10.00]山风吹过老石桥\n[00:20.00]河面倒映着晚霞\n",
        artist="别的歌手", artist_match=False, score=0.8, meta_score=0.8,
    )
    merged2 = lo.merge_with_asr(c2, [(12.0, "山风吹过老实桥"), (22.0, "河面倒映着晚霞")])
    assert merged2.adopted is True



def test_store_note_roundtrip_and_cleared_on_other_state(tmp_path):
    """T163：`lyrics_store.put(note=…)` 落盘，换成本机生成时一起清掉（不再说「歌手名写法不同」）。"""
    store = lyr_store.LyricsStore(str(tmp_path / "lyrics"))
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    note = {"kind": "text_match", "online_artist": "歌乙", "match": 0.99}
    store.write_text(
        str(audio), "[00:10.00]测试歌\n", state=lyr_store.STATE_ONLINE,
        provider="lrclib", note=note,
    )
    entry = store.entry(str(audio))
    assert entry["note"] == note
    store.write_text(str(audio), "[00:10.00]本机词\n", state=lyr_store.STATE_GENERATED, force=True)
    assert "note" not in store.entry(str(audio))


def test_window_alias_adopted_online_lyrics_explain_in_source_line(tmp_path, monkeypatch):
    """T163：别名采用的联网歌词在来源行 / 状态行写清「歌手名写法不同（歌乙）」和文本一致率。"""
    from symmix.playlist import Track
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setattr(mw, "headless", lambda: True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    win = MainWindow(cfg)
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    track = Track(path=str(audio), title="测试歌", artist="测试歌手", duration=240.0)
    win.playlist.set_tracks([track])
    win.playlist.current_index = 0
    try:
        c = cand(
            text="[00:10.00]山风吹过老石桥\n[00:20.00]河面倒映着晚霞\n",
            artist="歌乙", artist_match=False, score=0.6, meta_score=0.6,
            alias_adopted=True,
            note={"kind": "text_match", "online_artist": "歌乙", "match": 0.99},
        )
        win._online_job_done({"path": str(audio), "ok": True, "candidate": c.to_dict(), "errors": []})
        assert win.lyrics.state(str(audio)) == lyr_store.STATE_ONLINE
        source = win.lyrics_panel.source()
        assert "歌手名写法不同" in source and "歌乙" in source
        assert "99%" in source
        assert "重新生成" not in source and "本地生成" not in source
        status = win.status_label.text()
        assert "已采用联网歌词" in status and "歌手名写法不同" in status
        assert win.lyrics.entry(str(audio))["note"]["kind"] == "text_match"
    finally:
        win.close()
        win.deleteLater()


def test_online_job_carries_stem_and_album_for_metadata_repair():
    """T163：后台联网线程把文件名主干 / 专辑标签一起带过去（仍然只发元数据）。"""
    from symmix.ui.lyrics_job import OnlineLyricsJob

    job = OnlineLyricsJob("x.mp3", title="歌曲甲", artist="", duration=250.0,
                          stem="歌甲 - 歌曲甲", album="歌曲甲")
    assert job.stem == "歌甲 - 歌曲甲" and job.album == "歌曲甲"
    plain = OnlineLyricsJob("x.mp3")
    assert plain.stem == "" and plain.album == ""


def test_window_online_meta_helper_hypotheses_repair_from_filename(tmp_path, monkeypatch):
    """T163：主窗口用文件名补出 (歌名, 歌手) 假设，供状态行显示与联网线程使用；`_online_meta` 仍是三元组。"""
    from symmix.playlist import Track
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setattr(mw, "headless", lambda: True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    win = MainWindow(cfg)
    audio = tmp_path / "歌甲 - 歌曲甲.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    track = Track(path=str(audio), title="歌甲 - 歌曲甲", artist="", duration=250.0, album="歌曲甲")
    win.playlist.set_tracks([track])
    win.playlist.current_index = 0
    try:
        title, artist, duration = win._online_meta(str(audio))
        assert (title, artist, duration) == ("歌曲甲", "歌甲", 250.0)
        stem, album = win._online_extra_meta(str(audio))
        assert stem == "歌甲 - 歌曲甲" and album == "歌曲甲"
        hypotheses = win._online_hypotheses(str(audio))
        assert hypotheses[0] == ("歌曲甲", "歌甲")
        assert win._online_display_title(str(audio)) == "歌曲甲"
    finally:
        win.close()
        win.deleteLater()


# ------------------------------------------------------------------ T164 纯英文文件名也拆连字符
def test_t164_english_hyphen_filenames_split_into_artist_and_title():
    """T164：萨克斯 / 小提琴这类 `歌手-歌名` 的纯英文文件名（标签又不齐）也要拆开。

    防的是：T163 纯英文只认「两侧带空格的连接符」，`Artist A-Title A` 整串当歌名，
    联网只拿整串文件名去查，一条也搜不到，只能退回整首本机识别。
    """
    assert lo.filename_tokens("Artist A-Title A") == ["Artist A", "Title A"]
    assert lo.metadata_hypotheses("", "", "Artist A-Title A")[0] == (
        "Title A", "Artist A",
    )
    assert lo.metadata_hypotheses("", "", "Artist A-Title B")[0] == (
        "Title B", "Artist A",
    )
    # 末尾括注 / 半截括号 / 复制去重后缀先剥掉再拆
    assert lo.filename_tokens("Artist A-Title C(Remastered 2016)") == [
        "Artist A", "Title C",
    ]
    assert lo.filename_tokens("Artist B-Title D (Parallel Uni") == [
        "Artist B", "Title D",
    ]
    assert lo.filename_tokens("Artist C-Title E-1") == ["Artist C", "Title E"]
    # `_` 在边界左侧 = 多个歌手，合成 `、` 交给 query_variants() 拆着试
    assert lo.metadata_hypotheses("", "", "Artist D_Artist G-Title F")[0] == (
        "Title F", "Artist D、Artist G",
    )
    assert lo.metadata_hypotheses("", "", "Artist I_Artist J-Title G")[0] == (
        "Title G", "Artist I、Artist J",
    )
    assert lo.metadata_hypotheses(
        "", "", "Artist K_Artist L_Artist M-Title H"
    )[0] == ("Title H", "Artist K、Artist L、Artist M")
    # 没有连字符时退回 `_`（Musopen 的 `作曲家_曲名`）
    assert lo.filename_tokens("Artist N_Title I no. 1 in F minor, Op. 2 no. 1") == [
        "Artist N", "Title I no. 1 in F minor, Op. 2 no. 1",
    ]
    # 带连字符的歌手名：第一个边界错、最后一个边界对，两个都在候选里
    assert lo.metadata_hypotheses("", "", "Artist O-P-Title K").index(
        ("Title K", "Artist O-P")
    ) >= 0
    assert len(lo.metadata_hypotheses("", "", "Artist O-P-Title K")) <= lo.FILENAME_HYPOTHESIS_MAX
    assert ("Title L", "Artist Q-777、Artist R") in lo.metadata_hypotheses(
        "", "", "Artist Q-777_Artist R-Title L"
    )


def test_t164_track_number_prefix_and_brackets_in_english_names():
    """T164：`401 - 歌手 - 歌名 (年份)` 与 `01示例曲目` 这种曲目编号也要先剥掉。

    防的是：三段式文件名（编号 - 歌手 - 歌名）以前会拆成 `['401', '歌手 - 歌名']`；
    `123-456`（不带空格）与 `2002年的示例歌曲`（不以 0 开头）不能被当成编号剥掉。
    """
    assert lo.metadata_hypotheses(
        "", "", "401 - Artist S - Title M (1960)"
    )[0] == ("Title M", "Artist S")
    assert lo.metadata_hypotheses(
        "", "", "402 - Artist T - Title N (1970)"
    )[0] == ("Title N", "Artist T")
    hyps = lo.metadata_hypotheses(
        "", "", "418 - Artist U - Title--O (1969)"
    )
    assert hyps[0] == ("Title--O", "Artist U")
    assert lo.metadata_hypotheses("", "", "42° - Title P")[0] == ("Title P", "42°")
    # 带连字符的歌手名不能被误拆（`Band-T`、`X21`）
    assert lo.metadata_hypotheses("", "", "Band-T - Title Q")[0] == (
        "Title Q", "Band-T",
    )
    assert lo.clean_track_title("X21 - Title R", "") == "X21 - Title R"
    assert lo.metadata_hypotheses("", "", "X21 - Title R")[0] == (
        "Title R", "X21",
    )
    # 负例：纯数字连字符、正常数字标题、纯英文不按空格拆、词内连字符歌名都不受影响
    assert lo.clean_track_title("123-456", "") == "123-456"
    assert lo.filename_tokens("123-456") == ["123-456"]
    assert lo.filename_tokens("Band-182") == ["Band-182"]
    assert lo.filename_tokens("7 Demo Song") == ["7 Demo Song"]
    assert lo.filename_tokens("Self-Control") == ["Self-Control"]
    assert lo.metadata_hypotheses("", "", "Self-Control")[0] == ("Self-Control", "")
    # 一词歌手 + 一词歌名（没有空白）两种解释都留：整串歌名优先，再试左右互换
    assert lo.metadata_hypotheses("", "", "Alpha-Beta") == [
        ("Alpha-Beta", ""), ("Beta", "Alpha"), ("Alpha", "Beta"),
    ]
    # 带空格的连字符歌名：整串也补在最后当兜底
    assert ("Self-induced Split", "") in lo.metadata_hypotheses("", "", "Self-induced Split")
    # 零填充编号紧跟汉字（古筝 / 示例流派曲库的常见写法）
    assert lo.filename_tokens("01示例曲目") == ["示例曲目"]
    assert lo.filename_tokens("01 - 示例曲目") == ["示例曲目"]
    assert lo.filename_tokens("2002年的示例歌曲") != ["示例歌曲"]


def test_t164_generic_artists_are_treated_as_unknown():
    """T164：`Various Artists` / `Classical Artists` / `群星` 不是歌手，当「没有歌手」查。

    防的是：拿「群星 + 歌名」去 LRCLIB 查一条也搜不到，白花一整轮请求。
    """
    assert lo.is_generic_artist("Various Artists") is True
    assert lo.is_generic_artist("Classical Artists") is True
    assert lo.is_generic_artist("群星") is True
    assert lo.is_generic_artist("v.a.") is True
    assert lo.is_generic_artist("歌甲") is False
    assert lo.metadata_hypotheses("歌曲甲", "群星", "群星 - 歌曲甲") == [("歌曲甲", "")]
    assert lo.metadata_hypotheses("", "", "Various Artists - Some Song")[0] == ("Some Song", "")
    assert lo.metadata_hypotheses("", "", "歌曲乙 - 群星")[0] == ("歌曲乙", "")
    assert lo.metadata_hypotheses("", "", "群星 - 示例歌名戊")[0] == ("示例歌名戊", "")
    assert lo.metadata_hypotheses("", "", "Classical Artists-示例歌名己")[0] == ("示例歌名己", "")


def test_t164_stem_halves_and_unusable_tags_fall_back_to_filename():
    """T164：主窗口按 ` - ` 劈出来的「假标签」与读不懂的乱码标签都要回落文件名。

    防的是：① `示例歌名 - 示例艺术家` 被 `_online_meta()` 劈成歌手=示例歌名 / 歌名=示例艺术家，
    只查这一个反向假设；② 未打标签但文件名带 `(Live)` 时标题是带括号的原文件名，
    T163 拿剥过后缀的 stem 去比，比不相等 → 整个文件名被当成真标签（示例歌名乙(Live) 不再拆）；
    ③ 乱码标题（`ӭ`）或只剩 `-` 的标题生成不出任何假设。
    """
    assert lo.metadata_hypotheses("示例艺术家", "示例歌名", "示例歌名 - 示例艺术家") == [
        ("示例艺术家", "示例歌名"), ("示例歌名", "示例艺术家"),
    ]
    assert lo.metadata_hypotheses("示例艺术家-示例歌名乙(Live)", "", "示例艺术家-示例歌名乙(Live)") == [
        ("示例歌名乙", "示例艺术家"), ("示例艺术家", "示例歌名乙"),
    ]
    assert lo.metadata_hypotheses("ӭ", "", "示例歌名丙") == [("示例歌名丙", "")]
    assert lo.metadata_hypotheses("-", "", "人物丙 - 示例歌名丁") == [
        ("示例歌名丁", "人物丙"), ("人物丙", "示例歌名丁"),
    ]
    # 有真实标签（与文件名两半一致）时标签顺序仍排第一
    hyps = lo.metadata_hypotheses("歌曲甲 (Live)", "歌甲", "歌甲 - 歌曲甲 (Live)")
    assert hyps[:2] == [("歌曲甲 (Live)", "歌甲"), ("歌曲甲", "歌甲")]


def test_t164_kana_and_hangul_titles_are_not_normalized_away():
    """T164：纯假名 / 纯韩文的歌名也要能生成假设（归一化保留假名与谚文）。"""
    assert lo.metadata_hypotheses("", "", "てすと歌手 - てすと歌名") == [
        ("てすと歌名", "てすと歌手"), ("てすと歌手", "てすと歌名"),
    ]
    assert lo.metadata_hypotheses("てすと歌名B", "", "てすと歌名B") == [("てすと歌名B", "")]
    assert lo.metadata_hypotheses("", "", "한글제목") == [("한글제목", "")]


# ------------------------------------------------------------------ T167 纯英文文件名只认一个边界
def test_t167_spaced_separator_is_the_only_boundary_and_no_whole_string():
    """T167：两侧带空格的分隔符就是唯一边界——不再试连字符，也不再补「整串当歌名」。

    防的是：`Band-T - Title Q` 里 `Band-T` 自身的连字符被当成边界，拆出
    `Band` / `T - Title Q` 这种废候选；`Artist W - Title T` 还多补一条
    `("Artist W - Title T", "")`，白花一轮请求。两条废假设以前都排在正确候选附近。
    """
    assert lo.filename_token_lists("Band-T - Title Q") == [
        ["Band-T", "Title Q"]
    ]
    assert lo.metadata_hypotheses("", "", "Band-T - Title Q") == [
        ("Title Q", "Band-T"), ("Band-T", "Title Q"),
    ]
    assert lo.filename_token_lists("Artist W - Title T") == [["Artist W", "Title T"]]
    assert lo.metadata_hypotheses("", "", "Artist W - Title T") == [
        ("Title T", "Artist W"), ("Artist W", "Title T"),
    ]
    assert lo.filename_token_lists("42° - Title P") == [["42°", "Title P"]]
    # 其余写法：`| · ~` 也算带空格的分隔符，同样只拆一次；
    # 歌名里的连字符（`Title S-2X`）不再被当成第二个边界
    assert lo.filename_token_lists("Artist S | Title S-2X") == [["Artist S", "Title S-2X"]]
    assert lo.metadata_hypotheses("", "", "Artist S | Title S-2X") == [
        ("Title S-2X", "Artist S"), ("Artist S", "Title S-2X"),
    ]


def test_t167_last_hyphen_is_the_boundary_never_the_first():
    """T167：没有带空格的分隔符时，连字符的**最后一个**才是边界，第一个不再进候选。

    防的是：`Artist X-Y-Title U`（歌手里带连字符，T164 实测曲库里的 `Artist O-P-Title K`）
    以前把第一个连字符也放进候选且排在前面，优先级最高的假设恰好是错的。
    """
    assert lo.filename_token_lists("Artist X-Y-Title U")[0] == ["Artist X-Y", "Title U"]
    assert lo.metadata_hypotheses("", "", "Artist X-Y-Title U")[0] == (
        "Title U", "Artist X-Y",
    )
    assert lo.metadata_hypotheses("", "", "Artist O-P-Title K")[0] == (
        "Title K", "Artist O-P",
    )
    assert lo.metadata_hypotheses("", "", "Artist O-P-Title K")[0] == (
        "Title K", "Artist O-P",
    )
    assert lo.metadata_hypotheses("", "", "Artist Q-777_Artist R-Title L")[0] == (
        "Title L", "Artist Q-777、Artist R",
    )
    assert lo.metadata_hypotheses("", "", "X21-Title R")[0] == (
        "Title R", "X21",
    )
    # 第一个连字符不再作为边界出现（`Artist X` / `Y-Title U` 这种废候选必须没有）
    assert ["Artist X", "Y-Title U"] not in lo.filename_token_lists("Artist X-Y-Title U")


def test_t167_consecutive_dashes_are_not_a_boundary():
    """T167：连续的一串连字符（`--`）是标题里的连接号，不能当边界拆开。

    防的是：`418 - 歌手 - Title--O (1969)` 这种曲目，`--` 被当成边界，
    拆出 `Title` / `O`，歌手名也跟着错位。
    """
    assert lo.filename_token_lists("Title--O") == [["Title--O"]]
    hyps = lo.metadata_hypotheses("", "", "418 - Artist U - Title--O (1969)")
    assert hyps[0] == ("Title--O", "Artist U")
    assert ["Title", "O"] not in lo.filename_token_lists("Title--O")


# ------------------------------------------------------------------ T165 无歌手标签 / 繁体歌名 / 挑时长最接近的一档
def test_t165_title_only_round1_adopts_without_artist(monkeypatch):
    """T165 用户实测《示例歌名丑.mp3》（标签只有歌名、没有歌手）：
    LRCLIB 明明返回了带时间轴记录，旧逻辑却因为 `artist_ok=False` 第一轮永远不采用，
    第二轮采用的候选又被行数更多的同名候选顶掉，最后掉进几分钟本机识别。
    现在：第一轮只按歌名 + 时长采用（`title_only=True`），不再发第二轮。"""
    calls: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append((title, artist))
        return [
            # 0：字段写反的脏记录（歌名位置写的是歌手名）→ 歌名吻合不了
            cand(source="lrclib", title="人物G", artist="示例歌名丑", duration=333.0,
                 text="[00:10.00]脏记录\n", timed=True),
            # 1：官方记录（时长最接近 332.832）
            cand(source="lrclib", title="示例歌名丑", artist="人物G", duration=333.0,
                 album="专辑A", text="[00:10.00]第一句\n[00:20.00]第二句\n", timed=True),
            # 2：同名重复版本，行数更多但时长差更大
            cand(source="lrclib", title="示例歌名丑", artist="Dao Lang", duration=330.0,
                 text="[00:10.00]重复版本一\n[00:12.00]重复版本二\n[00:15.00]重复版本三\n",
                 timed=True),
        ]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    got, errors = lo.search_candidates(
        "示例歌名丑", "", 332.832, ["lrclib"], path="D:/music/示例歌名丑.mp3", stem="示例歌名丑",
    )
    assert errors == []
    assert calls == [("示例歌名丑", "")], "第一轮采用后不再发第二轮 / 繁体变体请求"
    adopted = got[0]
    assert adopted.title_only is True and adopted.alias_adopted is False
    assert adopted.note["kind"] == "title_only"
    assert adopted.note["online_artist"] == "人物G"
    assert adopted.artist == "人物G", "时长最接近的应是官方那一条（不是行数更多的 330 秒版本）"
    assert lo.best_candidate(got) is adopted
    direct = lo.adopt_timed_candidate(adopted)
    assert direct.adopted is True and direct.timing_source == "online"
    assert direct.note["kind"] == "title_only"
    # 纯文本 / 无本机锚点也要认得 title_only（不会被歌手门槛挡住）
    assert lo.merge_with_asr(adopted.to_dict(), []).adopted is True


def test_t165_title_only_still_requires_duration_and_title(monkeypatch):
    """T165：没有歌手标签也不是「只要带时间轴就用」——时长差 > 容差、歌名不吻合都不采用。"""
    def fake_duration_off(title, artist, duration, *, timeout):
        return [cand(source="lrclib", title="示例歌名丑", artist="人物G", duration=350.0,
                     text="[00:10.00]第一句\n", timed=True)]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_duration_off)
    got, _errors = lo.search_candidates(
        "示例歌名丑", "", 332.832, ["lrclib"], path="D:/music/off.mp3", stem="示例歌名丑",
    )
    assert all(not c.title_only and not c.alias_adopted for c in got)
    assert all(not lo.adopt_timed_candidate(c).adopted for c in got)

    lo.clear_cache()

    def fake_wrong_title(title, artist, duration, *, timeout):
        return [cand(source="lrclib", title="完全不同的歌名", artist="人物G", duration=333.0,
                     text="[00:10.00]第一句\n", timed=True)]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_wrong_title)
    got2, _errors2 = lo.search_candidates(
        "示例歌名丑", "", 332.832, ["lrclib"], path="D:/music/wrong.mp3", stem="示例歌名丑",
    )
    assert all(not c.title_only and not c.alias_adopted for c in got2)
    assert all(not lo.adopt_timed_candidate(c).adopted for c in got2)


def test_t165_round1_picks_closest_duration_among_qualified(monkeypatch):
    """T165：第一轮有多条都满足采用条件时，挑时长最接近的一档（不是谁先返回用谁）。"""
    def fake_fetch(title, artist, duration, *, timeout):
        return [
            cand(source="lrclib", title="歌曲甲", artist="歌甲", duration=252.4,
                 text="[00:10.00]远一点\n", timed=True),
            cand(source="lrclib", title="歌曲甲", artist="歌甲", duration=249.1,
                 text="[00:10.00]最接近\n[00:20.00]第二句\n", timed=True),
            cand(source="lrclib", title="歌曲甲", artist="歌甲", duration=250.9,
                 text="[00:10.00]次接近\n", timed=True),
        ]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    got, errors = lo.search_candidates(
        "歌曲甲", "歌甲", 250.0, ["lrclib"], path="D:/music/near.mp3", stem="歌曲甲",
    )
    assert errors == []
    picked = got[0]
    assert picked.duration == 249.1, "合格候选里挑时长差最小的一档"
    assert picked.artist_match is True
    assert lo.adopt_timed_candidate(picked).adopted is True


def test_t165_artist_present_still_needs_strict_artist_match(monkeypatch):
    """T165：有歌手标签时仍要歌手严格相似——不能因为时长 / 歌名相同就拿别歌的歌词。"""
    calls: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append((title, artist))
        if artist:
            return [cand(source="lrclib", title="歌曲甲", artist="歌乙", duration=270.0,
                         text="[00:10.00]别人唱的版本\n", timed=True)]
        return []

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    got, _errors = lo.search_candidates(
        "歌曲甲", "歌甲", 250.0, ["lrclib"], path="D:/music/strict.mp3", stem="歌曲甲",
    )
    assert calls == [("歌曲甲", "歌甲"), ("歌曲甲", "")]
    assert all(not c.title_only and not c.alias_adopted for c in got)
    assert all(not lo.adopt_timed_candidate(c).adopted for c in got)


def test_t165_round2_picks_closest_duration_and_sorts_adopted_first(monkeypatch):
    """T165：第二轮多条文本一致时也挑时长最接近的一档，且被采用的候选排第一，
    不再被行数更多的未采用候选顶掉（否则主窗口收到未采用候选又回去跑本机识别）。"""
    plain = "山风吹过老石桥\n河面倒映着晚霞\n远处传来钟声"
    round1 = [
        cand(source="lrclib", title="歌曲甲", artist="歌乙", duration=250.0,
             text=plain, timed=False),
    ]
    round2 = [
        cand(source="lrclib", title="歌曲甲", artist="歌乙", duration=251.8,
             text="[00:10.00]山风吹过老石桥\n[00:20.00]河面倒映着晚霞\n"
                  "[00:30.00]远处传来钟声\n[00:40.00]多出来的一行\n", timed=True),
        cand(source="lrclib", title="歌曲甲", artist="歌乙", duration=250.2,
             text="[00:10.00]山风吹过老石桥\n[00:20.00]河面倒映着晚霞\n"
                  "[00:30.00]远处传来钟声\n", timed=True),
    ]
    _two_round_fetch(monkeypatch, round1, round2)
    got, errors = lo.search_candidates(
        "歌曲甲", "歌甲", 250.0, ["lrclib"], path="D:/music/r2.mp3", stem="歌曲甲",
    )
    assert errors == []
    picked = got[0]
    assert picked.duration == 250.2
    assert picked.alias_adopted is True
    assert picked.note["kind"] == "text_match"
    assert lo.best_candidate(got) is picked
    assert lo.adopt_timed_candidate(picked).adopted is True


def test_t165_best_candidate_prefers_adopted_over_longer_non_adopted():
    """T165：已被判为直接采用的候选必须排第一，哪怕另一条分数更高、行数更多。"""
    adopted = cand(
        text="[00:10.00]第一句\n[00:20.00]第二句\n", score=0.78, meta_score=0.78,
        alias_adopted=True, note={"kind": "text_match"},
    )
    longer = cand(
        text="\n".join(f"[00:{i:02d}.00]别的版本第 {i} 句" for i in range(1, 60)),
        score=0.95, meta_score=0.95,
    )
    assert lo.best_candidate([longer, adopted]) is adopted
    # title_only 同样适用
    title_only = cand(
        text="[00:10.00]只有歌名匹配\n", score=0.8, meta_score=0.8, title_only=True,
    )
    assert lo.best_candidate([longer, title_only]) is title_only


def test_t165_script_variants_order_and_helpers():
    """T165：查询字形变体按简体 → 繁体 → 原样，去重；英文 / 假名 / 谚文不动；不改 query_variants 语义。"""
    assert lo.is_chinese_meta("測試歌名甲") is True
    assert lo.is_chinese_meta("测试歌名甲") is True
    assert lo.is_chinese_meta("Song") is False
    assert lo.is_chinese_meta("てすと歌名") is False
    assert lo.is_chinese_meta("한글제목") is False
    assert lo.title_script_variants("測試歌名甲") == ["测试歌名甲", "測試歌名甲"]
    assert lo.title_script_variants("测试歌名甲") == ["测试歌名甲", "測試歌名甲"]
    assert lo.title_script_variants("Long Song") == ["Long Song"]
    assert lo.title_script_variants("てすと歌名") == ["てすと歌名"]
    # 查询变体：简体优先，其次繁体；去重按字面
    variants = lo.script_query_variants("測試歌名甲", "")
    assert variants == [("测试歌名甲", ""), ("測試歌名甲", "")]
    # 歌手名也做简繁转换（简繁不同时才多一条）
    variants2 = lo.script_query_variants("測試歌名甲", "張三")
    assert variants2[0] == ("测试歌名甲", "张三")
    assert ("測試歌名甲", "張三") in variants2
    # query_variants() 本身语义不变（不做字形转换）
    assert lo.query_variants("測試歌名甲", "") == [("測試歌名甲", "")]
    assert lo.query_variants("测试歌名甲", "") == [("测试歌名甲", "")]


def test_t165_traditional_filename_queries_simplified_first_and_adopts(monkeypatch):
    """T165 用户实测《測試歌名甲.mp3》（繁体文件名 / 标签）：
    旧逻辑拿繁体原样去查 LRCLIB 一条都搜不到；现在先查简体，拿到合格候选就停。"""
    calls: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append((title, artist))
        if title == "测试歌名甲":
            return [cand(source="lrclib", title="测试歌名甲", artist="人物G", duration=333.0,
                         text="[00:10.00]第一句\n", timed=True)]
        raise AssertionError(f"简体已经查到合格候选，不该再查：{title}")

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    got, errors = lo.search_candidates(
        "測試歌名甲", "", 332.832, ["lrclib"], path="D:/music/測試歌名甲.mp3", stem="測試歌名甲",
    )
    assert errors == []
    assert calls == [("测试歌名甲", "")]
    assert got[0].title_only is True
    assert lo.adopt_timed_candidate(got[0]).adopted is True
    assert got[0].title == "测试歌名甲", "采用结果按在线原样保存，不改写成本机字形"

    # 简体一条都查不到时，退回繁体原样再查
    lo.clear_cache()
    calls2: list[tuple[str, str]] = []

    def fake_fetch2(title, artist, duration, *, timeout):
        calls2.append((title, artist))
        if title == "測試歌名甲":
            return [cand(source="lrclib", title="測試歌名甲", artist="人物G", duration=333.0,
                         text="[00:10.00]第一句\n", timed=True)]
        return []

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch2)
    got2, errors2 = lo.search_candidates(
        "測試歌名甲", "", 332.832, ["lrclib"], path="D:/music/測試歌名甲2.mp3", stem="測試歌名甲",
    )
    assert errors2 == []
    assert calls2 == [("测试歌名甲", ""), ("測試歌名甲", "")]
    assert got2[0].title_only is True
    assert lo.adopt_timed_candidate(got2[0]).adopted is True


def test_t165_round2_title_variants_try_simplified_then_traditional(monkeypatch):
    """T165：第二轮只查歌名时也按简体 → 繁体试；简体拿到够像样的带时间轴候选就停，
    简体没有结果才查繁体。"""
    plain = "山风吹过老石桥\n河面倒映着晚霞"
    timed = "[00:10.00]山风吹过老石桥\n[00:20.00]河面倒映着晚霞\n"

    def make_fetcher(timed_title, calls):
        def fake_fetch(title, artist, duration, *, timeout):
            calls.append((title, artist))
            if artist:
                if title == "测试歌名甲":
                    return [cand(source="lrclib", title="测试歌名甲", artist="歌乙",
                                 duration=250.0, text=plain, timed=False)]
                return []
            if title == timed_title:
                return [cand(source="lrclib", title=timed_title, artist="歌乙",
                             duration=250.0, text=timed, timed=True)]
            return []
        return fake_fetch

    calls: list[tuple[str, str]] = []
    monkeypatch.setitem(lo._FETCHERS, "lrclib", make_fetcher("测试歌名甲", calls))
    got, _errors = lo.search_candidates(
        "測試歌名甲", "歌甲", 250.0, ["lrclib"], path="D:/music/r2s.mp3", stem="測試歌名甲",
    )
    assert calls[-1] == ("测试歌名甲", ""), "第二轮先查简体"
    assert ("測試歌名甲", "") not in calls, "简体已拿到合格候选，不再查繁体"
    adopted = next(c for c in got if c.alias_adopted)
    assert adopted.duration == 250.0 and adopted.timed is True

    # 简体没结果 → 查繁体原样
    lo.clear_cache()
    calls2: list[tuple[str, str]] = []
    monkeypatch.setitem(lo._FETCHERS, "lrclib", make_fetcher("測試歌名甲", calls2))
    got2, _errors2 = lo.search_candidates(
        "測試歌名甲", "歌甲", 250.0, ["lrclib"], path="D:/music/r2t.mp3", stem="測試歌名甲",
    )
    assert ("测试歌名甲", "") in calls2 and ("測試歌名甲", "") in calls2
    assert calls2.index(("测试歌名甲", "")) < calls2.index(("測試歌名甲", ""))
    adopted2 = next(c for c in got2 if c.alias_adopted)
    assert adopted2.title == "測試歌名甲"


def test_t165_title_only_roundtrip_and_merge_with_asr():
    """T165：`title_only` 在 dict 往返后不丢；本机识别文本一致时按在线时间轴采用。"""
    c = cand(
        text="[00:10.00]山风吹过老石桥\n[00:20.00]河面倒映着晚霞\n",
        artist="人物G", artist_match=False, score=0.8875, meta_score=0.8875,
        title_only=True, note={"kind": "title_only", "online_artist": "人物G"},
    )
    restored = lo.candidate_from_dict(c.to_dict())
    assert restored is not None
    assert restored.title_only is True and restored.alias_adopted is False
    assert restored.note == {"kind": "title_only", "online_artist": "人物G"}
    merged = lo.merge_with_asr(
        c.to_dict(), [(10.0, "山风吹过老石桥"), (20.0, "河面倒映着晚霞")],
    )
    assert merged.adopted is True


def test_t165_window_title_only_online_lyrics_explain_in_source_line(tmp_path, monkeypatch):
    """T165：无歌手标签按歌名 + 时长采用的来源说明要写「本机没有歌手标签」，
    不能说成「歌手名写法不同」（本机根本没写歌手）。"""
    from symmix.playlist import Track
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setattr(mw, "headless", lambda: True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    win = MainWindow(cfg)
    audio = tmp_path / "示例歌名丑.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    track = Track(path=str(audio), title="示例歌名丑", artist="", duration=332.832)
    win.playlist.set_tracks([track])
    win.playlist.current_index = 0
    try:
        c = cand(
            text="[00:10.00]山风吹过老石桥\n[00:20.00]河面倒映着晚霞\n",
            title="示例歌名丑", artist="人物G", duration=332.832,
            artist_match=False, score=0.8875, meta_score=0.8875,
            title_only=True, note={"kind": "title_only", "online_artist": "人物G"},
        )
        win._online_job_done({"path": str(audio), "ok": True, "candidate": c.to_dict(), "errors": []})
        assert win.lyrics.state(str(audio)) == lyr_store.STATE_ONLINE
        source = win.lyrics_panel.source()
        assert "本机没有歌手标签" in source and "人物G" in source
        assert "歌手名写法不同" not in source
        assert "重新生成" not in source and "本地生成" not in source
        status = win.status_label.text()
        assert "已采用联网歌词" in status and "本机没有歌手标签" in status
        assert win.lyrics.entry(str(audio))["note"]["kind"] == "title_only"
    finally:
        win.close()
        win.deleteLater()


# ------------------------------------------------------------------ T166 三段中文文件名 / 纯音乐声明 / 去掉「本地生成」提示
def test_t166_chinese_three_segment_filename_takes_last_part_as_title():
    """T166 用户实测《人物G-专辑A09-示例歌名壬.mp3》（标签标题就是文件名本身、没有歌手）：
    旧规则把「第一段当歌手、其余并成一段」当歌名（`专辑A09 示例歌名壬`），LRCLIB 一条都搜不到。
    三段以上要先给 [第一段, 最后一段]（歌手 - 专辑+编号 - 歌名），旧合并规则只做兜底。"""
    assert lo.filename_tokens("人物G-专辑A09-示例歌名壬") == ["人物G", "示例歌名壬"]
    lists = lo.filename_token_lists("人物G-专辑A09-示例歌名壬")
    assert lists[0] == ["人物G", "示例歌名壬"]
    assert ["人物G", "专辑A09 示例歌名壬"] in lists
    hyps = lo.metadata_hypotheses(
        "人物G-专辑A09-示例歌名壬", "", "人物G-专辑A09-示例歌名壬",
    )
    assert hyps[0] == ("示例歌名壬", "人物G")
    # 带空格的同样按分隔符拆（`歌手 - 专辑 - 歌名`）
    assert lo.filename_tokens("歌甲 - 专辑 - 歌曲甲") == ["歌甲", "歌曲甲"]
    # 两段的老规则一点没变
    assert lo.filename_tokens("歌甲 - 歌曲甲") == ["歌甲", "歌曲甲"]
    assert lo.metadata_hypotheses("", "", "歌甲 - 歌曲甲") == [
        ("歌曲甲", "歌甲"), ("歌甲", "歌曲甲"),
    ]


def test_t166_three_segment_search_adopts_timed_lyrics(monkeypatch):
    """T166：《人物G-专辑A09-示例歌名壬.mp3》按 (示例歌名壬, 人物G) 查，带时间轴的同名候选直接采用。"""
    calls: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append((title, artist))
        if title == "示例歌名壬" and artist == "人物G":
            return [cand(source="lrclib", title="示例歌名壬", artist="人物G", duration=273.0,
                         album="专辑A", text="[00:10.00]第一句\n[00:20.00]第二句\n",
                         timed=True)]
        return []

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    got, errors = lo.search_candidates(
        "人物G-专辑A09-示例歌名壬", "", 272.952, ["lrclib"],
        path="D:/music/人物G-专辑A09-示例歌名壬.mp3", stem="人物G-专辑A09-示例歌名壬",
    )
    assert errors == []
    assert calls[0] == ("示例歌名壬", "人物G"), "不能用「专辑A09 示例歌名壬」整段去查"
    adopted = got[0]
    assert adopted.title == "示例歌名壬" and adopted.artist == "人物G"
    assert adopted.artist_match is True, "文件名给出的歌手也能严格匹配"
    assert adopted.title_only is False
    assert adopted.timed is True
    assert lo.adopt_timed_candidate(adopted).adopted is True


def test_t166_online_instrumental_placeholder_is_marked_not_adopted_as_lyrics(monkeypatch):
    """T166 用户实测Composer A 的示例曲目（纯钢琴曲）：LRCLIB 记录只有一句 `This track is instrumental`。
    它不是歌词，而是「这是纯音乐」的结论：候选打 `instrumental=True`、`note.kind` 记
    instrumental，`adopt_timed_candidate()` / `merge_with_asr()` 都不许把它当歌词写盘。"""
    def fake_fetch(title, artist, duration, *, timeout):
        return [cand(
            source="lrclib", title="Sample Piece in A-flat major, No. 1", artist="Performer A",
            album="Complete Sample Pieces", duration=131.0,
            text="This track is instrumental", timed=False,
            artist_match=False, score=0.5, meta_score=0.5,
        )]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    got, errors = lo.search_candidates(
        "Sample Piece in A-flat major, No. 1", "Composer A", 134.452, ["lrclib"],
        path="D:/music/composer a.mp3", stem="Composer A_Sample Piece in A-flat major, No. 1",
    )
    assert errors == []
    first = got[0]
    assert first.instrumental is True
    assert first.note["kind"] == "instrumental" and first.note["online_artist"] == "Performer A"
    assert lo.best_candidate(got) is first, "纯音乐候选要排第一，主窗口才会收到它"
    assert lo.adopt_timed_candidate(first).adopted is False, "不能把纯音乐声明当歌词采用"
    assert lo.merge_with_asr(first.to_dict(), []).adopted is False
    restored = lo.candidate_from_dict(first.to_dict())
    assert restored is not None and restored.instrumental is True


def test_t166_instrumental_placeholder_requires_title_and_duration(monkeypatch):
    """T166：纯音乐声明也要歌名吻合 + 时长差 ≤ INSTRUMENTAL_DURATION_TOLERANCE
    （比同版歌词宽松，但别歌 / 差太远的版本不能拿来标纯音乐）。"""
    def fake_wrong_title(title, artist, duration, *, timeout):
        return [cand(source="lrclib", title="完全不同的歌名", artist="Performer A",
                     duration=131.0, text="This track is instrumental", timed=False)]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_wrong_title)
    got, _errors = lo.search_candidates(
        "Sample Piece in A-flat major, No. 1", "Composer A", 134.452, ["lrclib"],
        path="D:/music/wrong-title.mp3", stem="Composer A_Sample Piece in A-flat major, No. 1",
    )
    assert all(not c.instrumental for c in got)

    lo.clear_cache()

    def fake_far_duration(title, artist, duration, *, timeout):
        return [cand(source="lrclib", title="Sample Piece in A-flat major, No. 1",
                     artist="Performer A", duration=100.0,
                     text="This track is instrumental", timed=False)]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_far_duration)
    got2, _errors2 = lo.search_candidates(
        "Sample Piece in A-flat major, No. 1", "Composer A", 134.452, ["lrclib"],
        path="D:/music/far-duration.mp3", stem="Composer A_Sample Piece in A-flat major, No. 1",
    )
    assert all(not c.instrumental for c in got2)


def test_t166_real_lyrics_win_over_instrumental_placeholder(monkeypatch):
    """T166：同一轮里既有带时间轴的真歌词、又有纯音乐声明时，永远采用真歌词。"""
    def fake_fetch(title, artist, duration, *, timeout):
        return [
            cand(source="lrclib", title="歌曲甲", artist="歌甲", duration=250.0,
                 text="This track is instrumental", timed=False),
            cand(source="lrclib", title="歌曲甲", artist="歌甲", duration=250.2,
                 text="[00:10.00]第一句真歌词\n[00:20.00]第二句真歌词\n", timed=True),
        ]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    got, _errors = lo.search_candidates(
        "歌曲甲", "歌甲", 250.0, ["lrclib"], path="D:/music/real-lyrics.mp3", stem="歌曲甲",
    )
    adopted = got[0]
    assert adopted.timed is True and adopted.instrumental is False
    assert all(not c.instrumental for c in got)
    assert lo.adopt_timed_candidate(adopted).adopted is True




def test_t166_window_online_instrumental_marks_song_and_skips_asr(tmp_path, monkeypatch):
    """T166：联网结果只有一句 `This track is instrumental` 时，主窗口把它记成纯音乐，
    绝不接着跑本机识别（用户实测：一跑识别，纯钢琴曲上就编出整屏幻觉歌词）。"""
    from symmix.playlist import Track
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setattr(mw, "headless", lambda: True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    win = MainWindow(cfg)
    audio = tmp_path / "Composer A_Sample Piece in A-flat major, No. 1.mp3"
    audio.write_bytes(b"ID3" + b"0" * 64)
    track = Track(path=str(audio), title="Sample Piece in A-flat major, No. 1",
                  artist="Composer A", duration=134.452)
    win.playlist.set_tracks([track])
    win.playlist.current_index = 0
    asr_calls: list[str] = []
    monkeypatch.setattr(win, "_start_auto_asr", lambda path, **kw: asr_calls.append(path))

    def fake_sample_start(path, c, *, force=False, quiet=False):
        """T175：抽样复核线程改用同步替身 —— 纯钢琴曲上「没听到人声」。"""
        key = win._lyrics_key(path)
        win._sample_pending[key] = (c.to_dict(), bool(force), bool(quiet))
        win._instrumental_sample_done({
            "path": str(path), "ok": True, "has_voice": False,
            "ratio": 0.0, "ratios": [], "windows": [],
        })
        return True

    monkeypatch.setattr(win, "_start_instrumental_sample_check", fake_sample_start)
    try:
        c = cand(
            source="lrclib", title="Sample Piece in A-flat major, No. 1",
            artist="Performer A", album="Complete Sample Pieces", duration=131.0,
            text="This track is instrumental", timed=False,
            artist_match=False, score=0.78, meta_score=0.78,
            instrumental=True, note={"kind": "instrumental", "online_artist": "Performer A"},
        )
        win._online_job_done({"path": str(audio), "ok": True, "candidate": c.to_dict(),
                              "errors": []})
        assert win.lyrics.state(str(audio)) == lyr_store.STATE_INSTRUMENTAL
        assert win.lyrics.has_lyrics(str(audio)) is False, "纯音乐不该写进任何歌词文件"
        assert win.lyrics.entry(str(audio))["engine"] == "online"
        status = win.status_label.text()
        assert "纯音乐" in status and "LRCLIB" in status
        assert asr_calls == [], "已经知道是纯音乐，不许再跑本机识别"
    finally:
        win.close()
        win.deleteLater()


# ------------------------------------------------------------------ T169 叠了多层副本后缀的文件名
def test_t169_copy_markers_are_all_stripped():
    """T169 用户实测：文件名叠了好几层副本后缀（`- 副本 - 副本 …` / `- Copy - Copy`）时，
    一层都不剥，整串脏文件名拿去查 LRCLIB 一条也搜不到，只能退回整首本机识别。
    现在把全部复制标记（含 `(2)` 编号、夹在中间的半截 `.mp3`）都循环剥掉；真歌名不动。"""
    assert lo.strip_filename_suffixes("歌曲甲 - 副本") == "歌曲甲"
    assert lo.strip_filename_suffixes("歌曲甲 - 副本 - 副本 - 副本 - 副本") == "歌曲甲"
    assert lo.strip_filename_suffixes("歌曲甲 - 拷贝 - 拷貝") == "歌曲甲"
    assert lo.strip_filename_suffixes("歌曲甲 - Copy - Copy - Copy") == "歌曲甲"
    assert lo.strip_filename_suffixes("歌曲甲 - 副本 (2) - 副本") == "歌曲甲"
    assert lo.strip_filename_suffixes("歌曲甲 - Copy (2)") == "歌曲甲"
    # 叠出来的副本后缀中间夹着半截扩展名（`… - Copy.mp3 - 副本` / `… - Copy - Copy.mp3.mp3`）
    assert lo.strip_filename_suffixes(
        "Sample Piece in A-flat major, No. 1 - Copy.mp3 - 副本 - 副本"
    ) == "Sample Piece in A-flat major, No. 1"
    assert lo.strip_filename_suffixes(
        "Sample Piece in A-flat major, No. 1 - Copy - Copy - Copy.mp3"
    ) == "Sample Piece in A-flat major, No. 1"
    # 真正的歌名不动
    assert lo.strip_filename_suffixes("Hard Copy") == "Hard Copy"
    assert lo.strip_filename_suffixes("副本之歌") == "副本之歌"
    assert lo.strip_filename_suffixes("副本") == "副本"
    # 整串只剩复制标记时才认成「假标题」
    assert lo._is_copy_marker_text("副本") is True
    assert lo._is_copy_marker_text("副本 - 副本 - 副本 - 副本") is True
    assert lo._is_copy_marker_text("Copy - Copy.mp3") is True
    assert lo._is_copy_marker_text("副本之歌") is False
    assert lo._is_copy_marker_text("Hard Copy") is False


def test_t169_leading_track_number_glued_with_underscore():
    """T169：`123456_歌曲名` 这种「数字 + 下划线 + 无空格」的开头曲目编号以前一条规则都不认
    （老规则只认 1~4 位且要求下划线后有空格），整串连编号一起拿去查。现在也要先剥掉。"""
    assert lo.filename_tokens("123456_Sample Piece in A-flat major, No. 1") == [
        "Sample Piece in A-flat major, No. 1"
    ]
    assert lo.metadata_hypotheses("", "", "123456_Sample Piece in A-flat major, No. 1") == [
        ("Sample Piece in A-flat major, No. 1", "")
    ]
    # 老规则的几种写法不受影响
    assert lo.filename_tokens("401 - Artist S - Title M") == ["Artist S", "Title M"]
    assert lo.filename_tokens("01示例曲目") == ["示例曲目"]
    assert lo.filename_tokens("123-456") == ["123-456"]
    # 下划线前的编号上限 6 位：7 位以上不当成曲目编号剥掉
    assert lo.filename_tokens("1234567_Sample Piece in A-flat major, No. 1") == [
        "1234567", "Sample Piece in A-flat major, No. 1",
    ]


def test_t169_word_internal_hyphen_is_not_a_boundary():
    """T169：纯英文文件名里「连字符后面紧跟小写字母」的是词内连字符（`A-flat` / `F-sharp`），
    不能当歌手与歌名的边界。以前 `Composer A_Sample Piece in A-flat major…` 被拆成
    `Composer A、Sample Piece in A` / `flat major…`，正确的下划线边界根本排不上用场。"""
    assert lo.filename_token_lists("Composer A_Sample Piece in A-flat major, No. 1") == [
        ["Composer A", "Sample Piece in A-flat major, No. 1"]
    ]
    assert lo.filename_token_lists("SampleArtist_Sample Piece in A-flat major, No. 1") == [
        ["SampleArtist", "Sample Piece in A-flat major, No. 1"]
    ]
    assert lo.filename_token_lists("Sample Piece in A-flat major, No. 1") == [
        ["Sample Piece in A-flat major, No. 1"]
    ]
    # T167 的大写开头连字符边界一点没变
    assert lo.metadata_hypotheses("", "", "Artist O-P-Title K")[0] == (
        "Title K", "Artist O-P",
    )
    assert lo.metadata_hypotheses("", "", "Artist X-Y-Title U")[0] == (
        "Title U", "Artist X-Y",
    )
    assert lo.filename_tokens("Self-Control") == ["Self-Control"]


def test_t169_copied_sample_piece_metadata_hypotheses():
    """T169 用户实测《SampleArtist_Sample Piece … - 副本 - 副本 - 副本 - 副本.mp3》与
    《123456_Sample Piece … - 副本 × 5.mp3》（标签标题就是整个文件名、没有歌手）：
    `_online_meta()` 按第一个 ` - ` 把叠出的副本后缀劈成了「标题」，旧逻辑只会拿
    `副本 - 副本…` 去查。现在丢掉这组假标签，从文件名得到正确假设且不含任何副本残留。"""
    stem = "SampleArtist_Sample Piece in A-flat major, No. 1 - 副本 - 副本 - 副本 - 副本"
    hyps = lo.metadata_hypotheses(
        "副本 - 副本 - 副本 - 副本", "SampleArtist_Sample Piece in A-flat major, No. 1", stem,
    )
    assert hyps[0] == ("Sample Piece in A-flat major, No. 1", "SampleArtist")
    assert all("副本" not in t and "副本" not in a for t, a in hyps)

    stem2 = "123456_Sample Piece in A-flat major, No. 1 - 副本 - 副本 - 副本 - 副本 - 副本"
    assert lo.metadata_hypotheses(
        "副本 - 副本 - 副本 - 副本 - 副本", "123456_Sample Piece in A-flat major, No. 1", stem2,
    ) == [("Sample Piece in A-flat major, No. 1", "")]

    # `Copy` 写法、夹着半截 `.mp3` 的叠法同样处理
    stem3 = "Sample Piece in A-flat major, No. 1 - Copy.mp3 - 副本 - 副本"
    assert lo.metadata_hypotheses(
        "Copy.mp3 - 副本 - 副本", "Sample Piece in A-flat major, No. 1", stem3,
    ) == [("Sample Piece in A-flat major, No. 1", "")]


def test_t169_copied_sample_piece_files_adopt_online_instrumental(monkeypatch):
    """T169：两个叠了副本后缀的示例曲目文件查 LRCLIB 能拿到 `Performer A` 那条
    `instrumental: true` 记录（131 s，本机 134.452 s，差 3.45 s 在 T166 的 5 秒容差内）——
    以前发给 LRCLIB 的是 `副本 - 副本…`，一条都搜不到，只能跑几分钟本机识别。"""
    calls: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append((title, artist))
        if "Sample Piece in A-flat major" in title:
            return [cand(
                source="lrclib", title="Sample Piece in A-flat major, No. 1",
                artist="Performer A", album="Complete Sample Pieces", duration=131.0,
                text="", timed=False, instrumental=True,
                artist_match=False, score=0.5, meta_score=0.5,
            )]
        return []

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    cases = [
        (
            "SampleArtist_Sample Piece in A-flat major, No. 1 - 副本 - 副本 - 副本 - 副本",
            "副本 - 副本 - 副本 - 副本",
            "SampleArtist_Sample Piece in A-flat major, No. 1",
        ),
        (
            "123456_Sample Piece in A-flat major, No. 1 - 副本 - 副本 - 副本 - 副本 - 副本",
            "副本 - 副本 - 副本 - 副本 - 副本",
            "123456_Sample Piece in A-flat major, No. 1",
        ),
    ]
    for stem, titled, artist in cases:
        lo.clear_cache()
        calls.clear()
        got, errors = lo.search_candidates(
            titled, artist, 134.452, ["lrclib"],
            path=f"D:/music/{stem[:6]}.mp3", stem=stem,
        )
        assert errors == []
        best = lo.best_candidate(got)
        assert best is not None and best.instrumental is True
        assert best.title == "Sample Piece in A-flat major, No. 1"
        assert best.artist == "Performer A"
        assert calls, "必须真的拿干净的歌名去查"
        assert all("副本" not in q[0] and "副本" not in q[1] for q in calls)


# ------------------------------------------------------------------ T170 标签标题带 (Live) 等末尾括注
def test_t170_bracket_suffix_in_tag_title_also_tries_clean_title():
    """T170 用户实测《示例歌名癸 (Live) - 示例艺术家.flac》：标签标题是 `示例歌名癸 (Live)`、
    歌手 `示例艺术家`。`clean_track_title()` 只剥曲目编号 / 歌手前后缀 / 专辑+编号前缀、
    不剥括注，而 `(Live)` 又夹在文件名中间（`示例歌名癸 (Live) - 示例艺术家`）——旧逻辑只有
    `(示例歌名癸 (Live), 示例艺术家)` 一条假设：LRCLIB 对带 `(Live)` 的标题只返回纯文本，
    带时间轴的 11 条全在干净歌名 `示例歌名癸` 下，只能退回本机识别。
    现在带末尾括注的标题会把「原样 → 剥掉括注的干净歌名」两条都列为假设。"""
    assert lo.metadata_hypotheses(
        "示例歌名癸 (Live)", "示例艺术家", "示例歌名癸 (Live) - 示例艺术家"
    ) == [("示例歌名癸 (Live)", "示例艺术家"), ("示例歌名癸", "示例艺术家")]
    # 没有标签、靠文件名推导时，同样要剥出干净歌名（`(Live)` 夹在中间也要剥）
    hyps = lo.metadata_hypotheses("", "", "示例歌名癸 (Live) - 示例艺术家")
    assert ("示例歌名癸 (Live)", "示例艺术家") in hyps
    assert ("示例歌名癸", "示例艺术家") in hyps
    # `（伴奏）` / `[HQ]` 走同一个 strip_filename_suffixes()
    assert lo.metadata_hypotheses("歌曲甲（伴奏）", "歌甲", "x") == [
        ("歌曲甲（伴奏）", "歌甲"), ("歌曲甲", "歌甲"),
    ]
    assert lo.metadata_hypotheses("歌曲甲 [HQ]", "歌甲", "x") == [
        ("歌曲甲 [HQ]", "歌甲"), ("歌曲甲", "歌甲"),
    ]
    # 没有括注的标题一条都不多；有真实标签时原样仍排第一（不能先改写用户的标签）
    assert lo.metadata_hypotheses("歌曲甲", "歌甲", "x") == [("歌曲甲", "歌甲")]
    assert lo.metadata_hypotheses(
        "歌曲甲 (Live)", "歌甲", "歌甲 - 歌曲甲 (Live)"
    )[:2] == [("歌曲甲 (Live)", "歌甲"), ("歌曲甲", "歌甲")]


def test_t170_live_title_fetches_clean_title_and_adopts_timed_lyrics(monkeypatch):
    """T170 用户实测：LRCLIB 对 `示例歌名癸 (Live)` 只返回纯文本（7 条、0 条带时间轴），
    干净歌名 `示例歌名癸` 有 11 条带时间轴（最接近的 258.56 s，本机 257.94 s，差 0.62 s）。
    旧逻辑只查带 `(Live)` 的那一条假设，采用不了 → 自动流程只能跑本机识别（截图停在 6%）。
    现在原样假设只拿到纯文本时，会再用干净歌名查一次并直接采用带时间轴的那一版。"""
    calls: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append((title, artist))
        if title == "示例歌名癸 (Live)":
            return [cand(
                source="lrclib", title="示例歌名癸 (Live)", artist="示例艺术家",
                duration=258.56, text="乌蒙山连着山外山\n月光洒下了响水滩", timed=False,
            )]
        if title == "示例歌名癸":
            return [cand(
                source="lrclib", title="示例歌名癸", artist="示例艺术家", duration=258.56,
                text="[00:24.00]乌蒙山连着山外山\n[00:31.00]月光洒下了响水滩",
                timed=True,
            )]
        return []

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    got, errors = lo.search_candidates(
        "示例歌名癸 (Live)", "示例艺术家", 257.94, ["lrclib"],
        path="D:/music/示例歌名癸 (Live) - 示例艺术家.flac",
        stem="示例歌名癸 (Live) - 示例艺术家",
    )
    assert errors == []
    assert calls[0] == ("示例歌名癸 (Live)", "示例艺术家"), "原样假设先试，不能先改写用户的标签"
    assert ("示例歌名癸", "示例艺术家") in calls, "带括注的标题只拿到纯文本时要再查干净歌名"
    best = lo.best_candidate(got)
    assert best is not None and best.timed is True
    assert best.title == "示例歌名癸" and best.duration == 258.56
    assert best is got[0]
    direct = lo.adopt_timed_candidate(best)
    assert direct.adopted is True and direct.timing_source == "online"
    assert len(direct.lines) == 2


# ------------------------------------------------------------------ T171 坏标签（乱码 + 英文残片）
def test_t171_garbled_tag_title_with_latin_fragment_falls_back_to_filename():
    """T171 用户实测 `てすと歌手-てすと歌名乙.wma`：转存工具写进 WMA 的标签标题是坏字节
    残片 `֥Щ`ɣinstrumental`（希伯来 + 西里尔 + 英文残片），歌手标签也是残片 `ԭ`。旧判据只问
    「有没有一个可读字符」——`instrumental` 恰好可读，于是坏标题被当成真标签，联网查询拿
    整串乱码去查一条都查不到，自动流程只能跑本机识别（截图停在 6%）。现在坏标题当「没有
    标签」，按文件名的 `-` 拆出 `(てすと歌名乙, てすと歌手)`（LRCLIB 有带时间轴的记录，
    218 s，本机 217.66 s）。
    """
    expected = [("てすと歌名乙", "てすと歌手"), ("てすと歌手", "てすと歌名乙")]
    assert lo.metadata_hypotheses("֥Щ`ɣinstrumental", "", "てすと歌手-てすと歌名乙") == expected
    # 扫描器已经退回文件名时（`Track.title` 就是文件名主干）结果一样
    assert lo.metadata_hypotheses(
        "てすと歌手-てすと歌名乙", "", "てすと歌手-てすと歌名乙"
    ) == expected
    # 纯假名歌名不能被归一化 / 清洗吃掉
    assert lo.metadata_hypotheses("てすと歌名乙", "", "x") == [("てすと歌名乙", "")]


def test_t171_garbled_title_filename_split_adopts_timed_lrclib_record(monkeypatch):
    """T171：清掉坏标题后按文件名拆出的 `(てすと歌名乙, てすと歌手)` 直接采用带时间轴记录。

    这是「用户点重新生成 → 联网查到 → 不再跑整首本机识别」那一跳的回归：以前拿乱码去查
    返回空，只能退化成本机识别。
    """
    calls: list[tuple[str, str]] = []

    def fake_fetch(title, artist, duration, *, timeout):
        calls.append((title, artist))
        if title == "てすと歌名乙" and artist == "てすと歌手":
            return [cand(
                source="lrclib", title="てすと歌名乙", artist="てすと歌手",
                duration=218.0,
                text="[00:00.24] 飛翔いたら 戻らないと言って\n[00:06.60] 目指したのは 蒼い 蒼い あの空",
                timed=True,
            )]
        return []

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    hyps = lo.metadata_hypotheses("֥Щ`ɣinstrumental", "", "てすと歌手-てすと歌名乙")
    got, errors = lo.search_candidates(
        hyps[0][0], hyps[0][1], 217.663, ["lrclib"],
        path="D:/music/てすと歌手-てすと歌名乙.wma",
        stem="てすと歌手-てすと歌名乙",
    )
    assert errors == []
    assert calls and calls[0] == ("てすと歌名乙", "てすと歌手")
    best = lo.best_candidate(got)
    assert best is not None and best.timed is True
    direct = lo.adopt_timed_candidate(best)
    assert direct.adopted is True and direct.timing_source == "online"
    assert len(direct.lines) == 2


# ------------------------------------------------------------------ T174 纯音乐声明与核实结论分开
def test_t174_feitian_declared_instrumental_with_wrong_duration_is_not_verified(monkeypatch):
    """T174 用户实测《示例歌名辛》（示例艺术家，FLAC，239 s）：LRCLIB 返回同名别版
    （人物丁，282 s）的 `instrumental: true`。旧逻辑 `_fetch_lrclib()` 一见
    `instrumental: true` 就把它标成结论，T166 的 5 秒时长门槛只负责「再标一遍」、
    从不清掉没通过门槛的候选身上的 true；`_is_preferred()` 又把它排第一位，主窗口
    直接记成纯音乐、不再识别歌词（confidence 只有 0.547 也照用）。
    现在源站只写 `instrumental_declared`，过不了「歌名吻合 + 5 秒时长」门槛就永远
    不是结论。"""
    def fake_fetch(title, artist, duration, *, timeout):
        return [cand(
            source="lrclib", title="示例歌名辛", artist="人物丁", duration=282.0,
            text="", timed=False, instrumental=True,
            artist_match=False, score=0.547, meta_score=0.547,
        )]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    got, errors = lo.search_candidates(
        "示例歌名辛", "示例艺术家", 239.0, ["lrclib"],
        path="D:/music/示例歌名辛.flac", stem="示例歌名辛 - 示例艺术家",
    )
    assert errors == []
    assert got, "源站声明候选仍留在列表里当参考"
    assert all(c.instrumental is False for c in got), "43 秒时长差，绝不能当纯音乐结论"
    declared = [c for c in got if c.instrumental_declared]
    assert declared, "源站声明要保留下来（便于排查 / 来源说明），只是不能当结论"
    assert all(lo._is_preferred(c) is False for c in declared), "未核实的声明不能排第一"
    assert lo.best_candidate(got).instrumental is False


def test_t174_fetch_lrclib_only_marks_declaration(monkeypatch):
    """T174：`_fetch_lrclib()` 见到 `instrumental: true` 只打 `instrumental_declared`。"""
    payload = [{
        "trackName": "示例歌名辛", "artistName": "人物丁", "albumName": "",
        "duration": 282.0, "instrumental": True,
        "syncedLyrics": None, "plainLyrics": None,
    }]
    monkeypatch.setattr(lo, "_http_get_json", lambda url, timeout: payload)
    out = lo._fetch_lrclib("示例歌名辛", "", 239.0, timeout=1.0)
    assert len(out) == 1
    assert out[0].instrumental_declared is True
    assert out[0].instrumental is False, "抓取层只给声明，核实是 search_candidates 的事"


def test_t174_declared_instrumental_never_adopted_as_lyrics():
    """T174：任何纯音乐声明（未核实 / 已核实）都不能被当成歌词采用或融合。"""
    placeholder = cand(
        source="lrclib", title="歌曲甲", artist="歌甲", duration=250.0,
        text="This track is instrumental", timed=False,
        instrumental_declared=True, score=0.9, meta_score=0.9,
    )
    assert lo.adopt_timed_candidate(placeholder).adopted is False
    assert lo.merge_with_asr(placeholder.to_dict(), []).adopted is False
    empty_decl = cand(
        source="lrclib", title="歌曲甲", artist="歌甲", duration=250.0,
        text="", lines=[], timed=False,
        instrumental_declared=True, score=0.9, meta_score=0.9,
    )
    assert lo.adopt_timed_candidate(empty_decl).adopted is False
    assert lo.merge_with_asr(
        empty_decl.to_dict(), [(1.0, "一句本机识别文本")]
    ).adopted is False


def test_t174_candidate_roundtrip_keeps_declaration_and_verdict():
    """T174：`to_dict()` / `candidate_from_dict()` 两个字段都往返；只有声明的空文本候选合法。"""
    declared = cand(text="", lines=[], timed=False, instrumental_declared=True)
    back = lo.candidate_from_dict(declared.to_dict())
    assert back is not None
    assert back.instrumental_declared is True and back.instrumental is False

    verified = cand(
        text="", lines=[], timed=False, instrumental_declared=True, instrumental=True,
    )
    both = lo.candidate_from_dict(verified.to_dict())
    assert both is not None
    assert both.instrumental_declared is True and both.instrumental is True

    raw = {"source": "lrclib", "title": "x"}
    assert lo.candidate_from_dict(dict(raw, instrumental_declared=True)) is not None
    assert lo.candidate_from_dict(raw) is None, "空文本又没有声明 → 仍是不合法候选"


def test_t174_window_unverified_declaration_never_marks_instrumental(tmp_path, monkeypatch):
    """T174：主窗口只认已核实的 `instrumental`；未核实的声明（《示例歌名辛》那条）既不标纯音乐，
    也不去跑本地抽样复核，按正常流程继续本机识别。"""
    from symmix.playlist import Track
    from symmix.ui import main_window as mw
    from symmix.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setattr(mw, "headless", lambda: True)
    cfg = Config(str(tmp_path / "config.json"))
    cfg.set("lyrics_enabled", True)
    cfg.set("lyrics_show", True)
    win = MainWindow(cfg)
    audio = tmp_path / "示例歌名辛 - 示例艺术家.flac"
    audio.write_bytes(b"fLaC" + b"0" * 64)
    track = Track(path=str(audio), title="示例歌名辛", artist="示例艺术家", duration=239.0)
    win.playlist.set_tracks([track])
    win.playlist.current_index = 0
    sample_calls: list[str] = []
    continue_calls: list[str] = []
    monkeypatch.setattr(
        win, "_start_instrumental_sample_check",
        lambda path, c, **kw: sample_calls.append(str(path)) or True,
    )
    monkeypatch.setattr(
        win, "_continue_after_online",
        lambda path, **kw: continue_calls.append(str(path)),
    )
    try:
        c = cand(
            source="lrclib", title="示例歌名辛", artist="人物丁", duration=282.0,
            text="", lines=[], timed=False,
            artist_match=False, score=0.547, meta_score=0.547,
            instrumental_declared=True,
        )
        win._online_job_done({"path": str(audio), "ok": True, "candidate": c.to_dict(),
                              "errors": []})
        assert win.lyrics.state(str(audio)) != lyr_store.STATE_INSTRUMENTAL
        assert sample_calls == [], "未核实的声明不配进本地复核，更不配标纯音乐"
        assert continue_calls == [str(audio)], "按正常流程继续本机识别"
    finally:
        win.close()
        win.deleteLater()



def test_t176_duplicate_lyrics_keep_the_version_matching_local_duration(monkeypatch):
    """T176：同一份歌词文本对应多个时长版本时，去重要留下**与本机时长对得上**的那一条。

    防的是《示例歌名庚》（`人物T - 示例歌名庚.mp3`，211.55 秒）：LRCLIB 按「歌名 + 歌手」
    返回 20 条，其中 10 条带时间轴的歌词一字不差、时长 202~215 秒不等。旧写法「先到先留」
    留下第一条 202 秒（离本机差 9.5 秒，过不了 2.5 秒的采用门槛），把真正对得上的
    211 秒那条当重复丢掉了 —— 主窗口只拿到一条纯文本，只能退回几分钟的本机识别。
    """
    synced = "[00:11.25] 第一句示例歌词\n[00:36.40] 第二句示例歌词\n"
    plain = "第一句示例歌词\n第二句示例歌词\n"

    def fake_fetch(title, artist, duration, *, timeout):
        return [
            cand(source="lrclib", title="示例歌名庚", artist="人物T", duration=202.0,
                 text=synced),
            cand(source="lrclib", title="示例歌名庚", artist="人物T", duration=211.0,
                 text=synced),
            cand(source="lrclib", title="示例歌名庚", artist="人物T",
                 duration=211.693333, text=plain, timed=False),
        ]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    candidates, errors = lo.search_candidates(
        "示例歌名庚", "人物T", 211.55, ["lrclib"], path="D:/music/示例歌名庚.mp3",
        force=True, stem="人物T - 示例歌名庚",
    )
    assert errors == []
    assert len(candidates) == 2, "同一份歌词文本只留一条；纯文本那条不算重复"
    assert candidates[0].duration == 211.0 and candidates[0].timed is True
    assert candidates[0] is lo.best_candidate(candidates)
    merge = lo.adopt_timed_candidate(candidates[0])
    assert merge.adopted is True and merge.timed is True and merge.lines


def test_t176_adopted_candidate_is_never_dropped_by_dedup(monkeypatch):
    """T176：已经判为采用（这里是无歌手标签按歌名 + 时长采用）的那条不许被去重掉。

    去重只能合并「同一份歌词」，不能把主窗口要用的那一条换成列表里更早出现、
    时长对不上的另一版。
    """
    synced = "[00:11.25] 第一句示例歌词\n[00:36.40] 第二句示例歌词\n"

    def fake_fetch(title, artist, duration, *, timeout):
        return [
            cand(source="lrclib", title="示例歌名", artist="示例歌手", duration=240.0,
                 text=synced),
            cand(source="lrclib", title="示例歌名", artist="示例歌手", duration=211.55,
                 text=synced),
        ]

    monkeypatch.setitem(lo._FETCHERS, "lrclib", fake_fetch)
    candidates, errors = lo.search_candidates(
        "示例歌名", "", 211.55, ["lrclib"], path="D:/music/示例歌名.mp3", force=True,
    )
    assert errors == []
    assert len(candidates) == 1
    assert candidates[0].duration == 211.55
    assert candidates[0].title_only is True
    assert candidates[0] is lo.best_candidate(candidates)

