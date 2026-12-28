"""本机识别这一层（T115 / T118）的纯逻辑：重采样、语音频段判定、LRC 解析与清洗。

这一层不许 import Qt、不许读配置、不许联网 —— 所以这里全部离线跑，一条用例都
不会真的启动 `whisper-cli.exe`（组件是**可选**下载的，测试机上本来就没有）。

在防什么：`voice_ratio()` 里那段"谱平坦度"闸门曾经被缩进到 `looks_instrumental()`
后面、成了永远执行不到的废代码，而当时**没有任何测试**盯着它 —— 纯正弦会被判成
人声，`looks_instrumental()` 于是把一首长笛曲报成"有歌词、只是没听出来"。
"""
from __future__ import annotations

import json

import numpy as np
import pytest

from symmix import asr, downloader


def _noise(seconds: float = 2.0, low: float = 0.0, high: float = 8000.0) -> np.ndarray:
    """一段定长白噪声（带通到 low~high），当"有能量、没语义"的素材用。"""
    rng = np.random.default_rng(20261213)
    count = int(asr.SAMPLE_RATE * seconds)
    data = rng.standard_normal(count).astype(np.float32)
    spec = np.fft.rfft(data)
    freqs = np.fft.rfftfreq(count, 1.0 / asr.SAMPLE_RATE)
    spec[(freqs < low) | (freqs > high)] = 0.0
    out = np.fft.irfft(spec, n=count)
    peak = float(np.max(np.abs(out))) or 1.0
    return (out / peak * 16000.0).astype(np.int16)


# ---------------------------------------------------------------- 重采样
def test_to_mono_16k_downmixes_stereo_and_resamples():
    """44.1k 立体声 → 16k 单声道，长度与振幅都得对得上（whisper.cpp 只吃这一种）。"""
    count = 44100
    left = np.full(count, 8000, dtype=np.int16)
    right = np.full(count, 4000, dtype=np.int16)
    pcm = np.stack([left, right], axis=1)

    mono = asr.to_mono_16k(pcm, 44100)

    assert mono.ndim == 1
    assert mono.dtype == np.int16
    assert abs(len(mono) - 16000) <= 1
    # 均值 (8000+4000)/2 = 6000，重采样不该把直流分量放大或衰减
    assert 5500 <= int(np.median(mono.astype(np.int32))) <= 6500


def test_to_mono_16k_accepts_mono_and_keeps_16k_input():
    """已经是单声道 16k 时原样返回（别多做一次重采样，那只会多一层误差）。"""
    pcm = np.arange(-1000, 1000, dtype=np.int16)
    mono = asr.to_mono_16k(pcm, asr.SAMPLE_RATE)
    assert mono.dtype == np.int16
    assert len(mono) == len(pcm)
    assert np.array_equal(mono, pcm)


def test_to_mono_16k_handles_degenerate_input():
    """空数组 / 极短输入不许崩（坏文件解出来就是 0 帧）。"""
    assert asr.to_mono_16k(np.zeros((0, 2), dtype=np.int16), 44100).size == 0
    assert asr.to_mono_16k(np.zeros((0,), dtype=np.int16), asr.SAMPLE_RATE).size == 0


def test_write_wav_round_trips_16k_mono(tmp_path):
    """`_write_wav()` 写出来的必须是 whisper.cpp 认的 16 kHz / 单声道 / 16 bit。"""
    import wave

    path = tmp_path / "a.wav"
    asr._write_wav(np.zeros(asr.SAMPLE_RATE, dtype=np.int16), str(path))
    with wave.open(str(path)) as fh:
        assert fh.getframerate() == asr.SAMPLE_RATE
        assert fh.getnchannels() == 1
        assert fh.getsampwidth() == 2
        assert fh.getnframes() == asr.SAMPLE_RATE


# ---------------------------------------------------------------- 语音频段
def test_voice_ratio_is_zero_for_silence_and_short_input():
    """静音、短于一个分析窗：返回 0，不抛异常（"没有证据"就是 0）。"""
    assert asr.voice_ratio(np.zeros(asr.SAMPLE_RATE, dtype=np.int16)) == 0.0
    assert asr.voice_ratio(np.zeros(100, dtype=np.int16)) == 0.0


def test_voice_ratio_ignores_a_pure_tone():
    """纯正弦（长笛 / 合成器持续音）**不算人声**：谱平坦度太低，整帧按 0 计。

    这一条就是那个"闸门被写成废代码"的回归测试 —— 去掉 `0.05 <= flatness`
    这个条件，440 Hz 满幅正弦会拿到接近 1.0 的语音占比，纯音乐就再也判不出来。
    """
    count = asr.SAMPLE_RATE * 2
    t = np.arange(count) / float(asr.SAMPLE_RATE)
    sine = np.sin(2 * np.pi * 440.0 * t) * 20000.0
    assert asr.voice_ratio(sine.astype(np.int16)) == 0.0


def test_voice_ratio_sees_energy_inside_the_voice_band():
    """语音频段里铺满的能量（近似人声的宽带）就该拿到高分。"""
    ratio = asr.voice_ratio(_noise(2.0, 300.0, 3400.0))
    assert ratio > asr.VOICE_MIN_RATIO


def test_voice_ratio_is_low_for_energy_outside_the_voice_band():
    """能量全在低频轰鸣 / 高频镲片里：占比低，才允许和"没听到词"一起判纯音乐。"""
    ratio = asr.voice_ratio(_noise(2.0, 8000.0, 12000.0))
    assert ratio < asr.VOICE_MIN_RATIO


def test_voice_ratio_only_samples_a_bounded_number_of_frames():
    """整首歌不许在识别线程里做几万帧 FFT：抽帧数封顶，结果仍在 0~1。"""
    long_noise = _noise(30.0, 300.0, 3400.0)
    ratio = asr.voice_ratio(long_noise, max_frames=50)
    assert 0.0 <= ratio <= 1.0


# ---------------------------------------------------------------- T175 本地抽样复核
def test_t175_sample_windows_spreads_fifty_percent_from_start_to_end():
    """T175 用户实测《示例歌名辛》(239 s)：联网说纯音乐前按 50% 时长抽样复核。

    默认方案 = 10 秒一块、均匀铺开：第一块从 0 秒起、最后一块终点贴曲尾，
    中间等距；块数 = round(239*0.5/10) = 12 块，覆盖约 120 秒（≈50%）。
    """
    windows = asr.sample_windows(239.0)
    assert windows[0][0] == 0.0
    assert windows[-1][1] == 239.0, "最后一块要落在曲尾"
    assert len(windows) == 12
    covered = sum(e - s for s, e in windows)
    assert 115.0 <= covered <= 125.0
    assert all(abs((e - s) - 10.0) < 0.01 for s, e in windows)
    # 均匀铺开：相邻两块起点间距一致（只差千分位取整），且互不重叠
    gaps = [windows[i + 1][0] - windows[i][0] for i in range(len(windows) - 1)]
    assert max(gaps) - min(gaps) < 0.002
    assert all(windows[i][1] <= windows[i + 1][0] + 1e-6 for i in range(len(windows) - 1))


def test_t175_sample_windows_handles_short_and_invalid_durations():
    """短歌 / 非法时长：短歌只抽一块（不超过总抽样时长），无效时长返回空列表。"""
    assert asr.sample_windows(0) == []
    assert asr.sample_windows(-5) == []
    assert asr.sample_windows(float("nan")) == []
    short = asr.sample_windows(5.0)
    assert len(short) == 1 and short[0][0] == 0.0
    assert abs((short[0][1] - short[0][0]) - 2.5) < 0.01
    assert asr.sample_windows(239.0, ratio=0.0) == []
    # 比例夹到 1.0：抽满整首也不越界
    full = asr.sample_windows(20.0, ratio=5.0)
    assert full[0][0] == 0.0 and full[-1][1] == 20.0


def test_t175_sample_windows_regions_start_middle_end():
    """start / middle / end 三种连续取样方式：分别贴开头 / 居中 / 贴结尾，块连续不重叠。"""
    start = asr.sample_windows(100.0, region="start")
    assert start[0][0] == 0.0 and len(start) == 5
    assert all(abs(start[i][0] - i * 10.0) < 0.01 for i in range(5))

    end = asr.sample_windows(100.0, region="end")
    assert end[-1][1] == 100.0 and len(end) == 5
    assert abs(end[0][0] - 50.0) < 0.01

    middle = asr.sample_windows(100.0, region="middle")
    assert len(middle) == 5
    assert abs(middle[0][0] - 25.0) < 0.01 and abs(middle[-1][1] - 75.0) < 0.01
    for group in (start, end, middle):
        assert all(group[i][1] <= group[i + 1][0] + 1e-6 for i in range(len(group) - 1))


def test_t175_sampled_voice_ratios_slices_each_window(monkeypatch):
    """每个抽样区间都按 16k 采样率切出来算 voice_ratio，块长 10 秒 = 160000 个采样点。"""
    mono = np.zeros(asr.SAMPLE_RATE * 60, dtype=np.int16)
    lengths: list[int] = []

    def fake_ratio(block, *, max_frames=600):
        lengths.append(len(block))
        return 0.1

    monkeypatch.setattr(asr, "voice_ratio", fake_ratio)
    ratios = asr.sampled_voice_ratios(mono, [(0.0, 10.0), (20.0, 30.0)])
    assert ratios == [0.1, 0.1]
    assert lengths == [asr.SAMPLE_RATE * 10, asr.SAMPLE_RATE * 10]


def test_t175_sampled_has_voice_is_true_when_any_block_has_voice(monkeypatch):
    """判定规则：**任一块**语音频段占比 ≥ 阈值就算「有人声」（宁可多跑识别，不误标纯音乐）。"""
    mono = np.zeros(asr.SAMPLE_RATE * 30, dtype=np.int16)
    seq = iter([0.0, 0.05, 0.0])

    monkeypatch.setattr(asr, "voice_ratio", lambda block, *, max_frames=600: next(seq))
    got = asr.sampled_has_voice(mono, duration=30.0)
    assert got["has_voice"] is True
    assert got["ratio"] == 0.05
    assert got["windows"], "返回里要把实际抽样的区间带上，便于排查"

    monkeypatch.setattr(asr, "voice_ratio", lambda block, *, max_frames=600: 0.001)
    quiet = asr.sampled_has_voice(mono, duration=30.0)
    assert quiet["has_voice"] is False
    assert quiet["ratio"] == 0.001


def test_t175_sampled_has_voice_on_real_noise_and_pure_tone():
    """真素材：语音频段的宽带噪声算人声；纯正弦（长笛 / 合成器）不算。"""
    voice = asr.sampled_has_voice(_noise(10.0, 300.0, 3400.0), windows=[(0.0, 10.0)])
    assert voice["has_voice"] is True and voice["ratio"] > asr.VOICE_MIN_RATIO

    count = asr.SAMPLE_RATE * 10
    t = np.arange(count) / float(asr.SAMPLE_RATE)
    sine = (np.sin(2 * np.pi * 440.0 * t) * 20000.0).astype(np.int16)
    piano_like = asr.sampled_has_voice(sine, windows=[(0.0, 10.0)])
    assert piano_like["has_voice"] is False



# ---------------------------------------------------------------- LRC 解析与清洗
def test_parse_lrc_reads_timestamps_and_skips_headers_and_lyrics_text():
    """whisper.cpp 的 `.lrc` → `[(起点秒, 一句)]`；`[by:…]` 这类头部不是歌词。"""
    text = "\n".join([
        "[by:whisper.cpp]",
        "[00:58.32]示例歌词第一句",
        "[01:00.38] 示例歌词第二句 ",
        "[01:40.34]",
        "不是时间轴的一行",
    ])
    rows = asr.parse_lrc(text)
    assert rows == [
        (58.32, "示例歌词第一句"),
        (60.38, "示例歌词第二句"),
        (100.34, ""),
    ]


def test_parse_lrc_handles_bad_input():
    """空串 / 垃圾文本 → 空列表，绝不抛（识别结果由第三方程序产生）。"""
    assert asr.parse_lrc("") == []
    assert asr.parse_lrc("进度 = 10%\n[xx:yy]不是时间") == []


def test_clean_line_trims_spaces_and_stray_punctuation():
    """句子两端的空白与孤立标点要清掉，中间连续空白收成一个。"""
    assert asr.clean_line("  示例歌词第一句 。 ") == "示例歌词第一句"
    assert asr.clean_line("hello   world,") == "hello world"
    assert asr.clean_line("") == ""


def test_filter_lines_drops_hallucinated_credit_lines():
    """T118：没人唱的地方 whisper.cpp 会编出「中文字幕志愿者」「优优独播剧场」。

    这几行既不是歌词，又会在卡片里顶掉真正的第一句 —— 整行丢掉。
    """
    rows = [
        (0.0, "中文字幕志愿者 人物A"),
        (30.0, "作词作曲 人物A"),
        (58.32, "示例歌词第一句"),
        (64.0, "优优独播剧场——YoYo Television Series Exclusive"),
        (70.0, "由 Amara.org 社群提供的字幕"),
        (74.0, "示例歌词第三句"),
    ]
    assert asr.filter_lines(rows) == [(58.32, "示例歌词第一句"), (74.0, "示例歌词第三句")]


def test_filter_lines_drops_role_and_name_credit_lines():
    """`制作人:张三` / `编曲：李四`：职务+冒号的行整行丢（一首歌开头能编出十行）。"""
    rows = [
        (3.0, "编曲:人物A"),
        (4.0, "制作人：人物A"),
        (6.0, "混音:人物A"),
        (18.0, "示例歌词第四句"),
        (24.0, "示例歌词第五句"),
    ]
    assert asr.filter_lines(rows) == [(18.0, "示例歌词第四句"), (24.0, "示例歌词第五句")]


def test_filter_lines_drops_traditional_credit_line_without_colon():
    """用户实测《01歌曲F》片头两行「人物O 詞曲 人物A」：冒号都没有，但是模型编的字幕。

    漏掉的是繁体 `詞曲`（HALLUCINATION 原来只有简体 `词曲`）—— 它就这么被写进了
    `.lrc`，用户看到佛曲里冒出「词曲 人物A」。整行按已知职务关键词丢弃，真实唱词保留。
    """
    rows = [
        (5.0, "人物O 詞曲 人物A"),
        (6.0, "人物O 詞曲 人物A"),
        (20.0, "阿罗 阿洛 阿洛 阿洛"),
    ]
    assert asr.filter_lines(rows) == [(20.0, "阿罗 阿洛 阿洛 阿洛")]


def test_filter_lines_keeps_real_lyrics_that_contain_credit_words():
    """T118 续：歌词里正常出现「作词 / 演唱 / 专辑 / 翻译」不许整行删掉。

    原来 `HALLUCINATION` 是一张大表，只要一行里出现这些词就当字幕幻觉丢掉；用户实测
    把真歌词吃掉了。现在职务词只在「职务:人名」或「职务 人名」这种字幕形态里才丢，
    硬幻觉（字幕 / 志愿者 / 平台名）仍然整行丢。
    """
    rows = [
        (5.0, "我的专辑"),
        (12.0, "作曲家的眼泪"),
        (20.0, "她演唱的歌"),
        (28.0, "翻译成风"),
        (36.0, "作词作曲 人物A"),
        (44.0, "人物O 詞曲 人物A"),
        (52.0, "吉他:人物C"),
        (60.0, "中文字幕志愿者 人物A"),
        (68.0, "只想好好听你唱"),
    ]
    assert asr.filter_lines(rows) == [
        (5.0, "我的专辑"),
        (12.0, "作曲家的眼泪"),
        (20.0, "她演唱的歌"),
        (28.0, "翻译成风"),
        (68.0, "只想好好听你唱"),
    ]


def test_credit_shape_keeps_colon_lyric_and_regular_line_with_role_word():
    """「她说: 别走」与「我的演唱会在冬天」都不是字幕条，必须保留。"""
    rows = [
        (10.0, "她说: 别走"),
        (20.0, "我的演唱会在冬天"),
        (30.0, "词不达意的时候"),
    ]
    assert asr.filter_lines(rows) == rows


def test_filter_lines_drops_a_title_line_in_the_first_seconds():
    """片头的「标题 - 艺人」是字幕幻觉（名字往往还是编的）：只在开头 10 秒内丢。"""
    rows = [
        (0.0, "示例标题 - 人物A"),
        (60.0, "示例标题 - 人物A"),
    ]
    assert asr.filter_lines(rows) == [(60.0, "示例标题 - 人物A")]


def test_filter_lines_keeps_a_real_song_title_line_later():
    """「她说: 别走」这种带冒号的**真歌词**不许被当成职务行吃掉。"""
    rows = [(40.0, "她说: 别走")]
    assert asr.filter_lines(rows) == [(40.0, "她说: 别走")]


def test_filter_lines_drops_filler_only_lines():
    """整行虚词 / 只有一个汉字：长音上的幻觉，不是一句歌词（T117 的规矩照旧）。"""
    rows = [(0.0, "的"), (2.0, "的都的"), (4.0, "示例歌词"), (9.0, "我")]
    assert asr.filter_lines(rows) == [(4.0, "示例歌词")]


def test_filter_lines_stops_a_decoding_loop():
    """同一句连着出现几十次 = 解码死循环（`-mc 0` 之前实测重复了 90 秒）：
    只留前几次，别让用户看到一屏一样的话。"""
    rows = [(float(i), "让他们的心变得更美好") for i in range(20)]
    kept = asr.filter_lines(rows)
    assert len(kept) == asr.LOOP_REPEAT_MAX
    assert all(text == "让他们的心变得更美好" for _t, text in kept)


def test_filter_lines_splits_over_long_lines():
    """一行 40 个字在卡片里放不下：折成几行，起点按估算往后摊（不能全挤在同一秒）。"""
    long_text = "一二三四五六七八九十" * 4          # 40 个字
    rows = asr.filter_lines([(10.0, long_text)])
    assert len(rows) >= 2
    assert all(len(text) <= asr.MAX_LINE_CHARS for _t, text in rows)
    assert [t for t, _ in rows] == sorted(t for t, _ in rows)
    assert rows[0][0] == 10.0 and rows[1][0] > 10.0
    assert "".join(text for _t, text in rows) == long_text


def test_filter_lines_does_not_chop_english_words_or_short_phrases():
    """T121：英文行绝不劈单词，也不把 `sample words` 折成 `yes you` / `will`。

    用户实测《Song A》的 `f` / `ront`、《Song B》的 `yes you` / `will`：
    旧实现中英共用 26 字硬切一刀造成的。英文按词折行、上限 60。
    """
    rows = asr.filter_lines([
        (10.0, "You will find a simple sample line"),
        (20.0, "Example English line in front of a word"),
        (30.0, "Another simple sample line here"),
    ])
    assert rows == [
        (10.0, "You will find a simple sample line"),
        (20.0, "Example English line in front of a word"),
        (30.0, "Another simple sample line here"),
    ]
    assert all(not text.startswith("ront") for _t, text in rows)
    assert any("front of a word" in text for _t, text in rows)


def test_filter_lines_wraps_long_english_lines_only_at_word_boundaries():
    """英文真的超长时只在空格处换行：把各段拼回去仍是原来的词（不劈词）。"""
    words = [f"word{i}" for i in range(24)]          # 远超 60 个字符
    line = " ".join(words) + " front"
    rows = asr.filter_lines([(5.0, line)])
    assert len(rows) >= 2
    assert [t for t, _ in rows] == sorted(t for t, _ in rows)
    assert all(len(text) <= asr.MAX_LINE_CHARS_LATIN for _t, text in rows)
    assert " ".join(text for _t, text in rows) == line       # 词一个不少、没被拦腰截断
    assert rows[0][0] == 5.0 and rows[1][0] > 5.0


def test_guess_language_keeps_chinese_but_frees_latin_titles():
    """T121：歌名 / 文件名有汉字 → `zh`，纯拉丁 → `auto`（英文歌前 2 分钟不再空）。"""
    assert asr.guess_language("歌曲H", "人物N") == "zh"
    assert asr.guess_language("222.Song A-Artist A", "") == asr.AUTO_LANGUAGE
    assert asr.guess_language("", "") == asr.AUTO_LANGUAGE


def test_transcribe_passes_language_and_thread_override(monkeypatch, tmp_path):
    """`-l` 与 `-t` 必须能按曲目覆盖（默认中文、单路按核数）。"""
    _setup(monkeypatch, tmp_path)
    seen: list = []
    _fake_popen(monkeypatch, [], seen=seen)
    asr.transcribe(np.zeros(asr.SAMPLE_RATE, dtype=np.int16),
                   language="auto", thread_count=3)
    args = seen[0][0]
    assert args[args.index("-l") + 1] == "auto"
    assert args[args.index("-t") + 1] == "3"


def test_filter_lines_keeps_a_repeated_chorus_at_different_times():
    """副歌真的会一首唱好几遍：**不同时刻**的同一句必须都留着（只治连续重复）。"""
    rows = [(10.0, "歌曲A"), (80.0, "歌曲A"), (150.0, "歌曲A")]
    assert asr.filter_lines(rows) == rows


# ---------------------------------------------------------------- 装配成歌词
def test_segments_to_lyrics_sorts_and_marks_timed():
    """片段 → `lyrics.Lyrics`：按时间排好、`timed=True`、来源标 `generated`。"""
    parsed = asr.segments_to_lyrics([(3.0, "第二句"), (1.0, "第一句")])
    assert parsed.timed is True
    assert parsed.source == "generated"
    assert [line.text for line in parsed.lines] == ["第一句", "第二句"]

    # 能直接交给 to_lrc()，且时间轴写成 [mm:ss.xx]
    text = asr.lrc.to_lrc(parsed)
    assert "[00:01.00]第一句" in text
    assert "[00:03.00]第二句" in text


def test_segments_to_lyrics_without_lines_is_untimed():
    """一句都没有时不许造出一个"带时间轴但空"的歌词对象。"""
    parsed = asr.segments_to_lyrics([])
    assert parsed.timed is False
    assert parsed.lines == []


def test_is_noise_text_keeps_short_ascii_words():
    """英文结果里的单字母（`a`）是正常歌词，不许跟中文虚词一起被丢掉（T117）。"""
    assert asr.is_noise_text("的") is True
    assert asr.is_noise_text("的了") is True
    assert asr.is_noise_text("的都的") is True
    assert asr.is_noise_text("") is True
    assert asr.is_noise_text("爱你") is False
    assert asr.is_noise_text("我们") is False
    assert asr.is_noise_text("a") is False


# ---------------------------------------------------------------- 纯音乐判据
def test_looks_instrumental_needs_both_evidence():
    """两个证据都指向"没人唱"才算纯音乐：只有一边不同意就什么都不标。"""
    quiet = asr.VOICE_MIN_RATIO - 0.1
    loud = asr.VOICE_MIN_RATIO + 0.1

    assert asr.looks_instrumental([], quiet) is True              # 没词 + 频段也不像人声
    assert asr.looks_instrumental([], loud) is False              # 有能量没词：可能是方言 / 小众语种
    assert asr.looks_instrumental([(0.0, "词")], quiet) is False  # 听到词了就不是纯音乐
    assert asr.looks_instrumental(None, 0.0) is True              # None 也当空结果


def test_looks_like_hallucination_recognises_piano_and_multilingual_outros():
    """T158：纯钢琴曲上 Whisper 编出的 `Terima kasih telah menonton` 等要认成幻觉。"""
    piano = [
        (0.02, "I am so happy to be able to share my life with you all"),
        (5.02, "I am so happy to be able to share my life with you all"),
        (10.02, "I am so happy to be able to share my life with you all"),
        (25.9, "Terima kasih telah menonton"),
        (55.9, "Terima kasih telah menonton"),
        (85.9, "Terima kasih telah menonton!"),
        (145.9, "Terima kasih telah menonton!"),
        (205.02, "Sampai jumpa di video selanjutnya"),
        (235.9, "Terima kasih telah menonton!"),
    ]
    assert asr.looks_like_hallucination(piano, duration=256.0) is True
    # 单行乐器名 / 重复职务字幕（实测古琴、钢琴曲上出现过）也算低信息量幻觉
    assert asr.looks_like_hallucination([(153.22, "Zither Harp")], duration=260.0) is True
    assert asr.looks_like_hallucination(
        [(12.02, "盗音:人物J"), (13.02, "盗音:人物J"), (14.02, "盗音:人物J")],
        duration=225.0,
    ) is True


def test_looks_like_hallucination_does_not_flag_real_song_lyrics():
    """T158：真人声歌（如 `Sample_Song_01_CH`，voice_ratio 只有 0.04）的几十行真歌词不能误判。"""
    song = [
        (5.0, "风轻吻过窗台"), (7.0, "阳光漫过旧裙摆"), (9.0, "猫咪蜷在臂弯"),
        (11.0, "杯里的茶还冒着暖"), (13.0, "街角的花慢慢开"), (15.0, "路人脚步放的慢"),
        (17.0, "我把烦轻轻摊开"), (19.0, "顺着云飘向远山"), (21.0, "所有疲惫都慢慢散开"),
        (23.0, "每寸时光都带着暖"), (25.0, "你看世界正把你偏爱"), (27.0, "温柔铺满每个小站"),
    ]
    assert asr.looks_like_hallucination(song, duration=60.0) is False
    # 真实副歌会重复，但整首仍有很多不同句子：不能被重复率误伤
    chorus = song + [(30.0, "所有疲惫都慢慢散开"), (33.0, "每寸时光都带着暖")]
    assert asr.looks_like_hallucination(chorus, duration=120.0) is False


def test_looks_instrumental_treats_hallucinated_piano_as_instrumental():
    """T158：钢琴曲有「识别段」但全是幻觉 + 语音频段能量极低 → 纯音乐，不写歌词。"""
    piano = [(0.02, "I am so happy to be able to share my life with you all"),
             (25.9, "Terima kasih telah menonton"),
             (55.9, "Terima kasih telah menonton")]
    assert asr.looks_instrumental(piano, 0.001, duration=256.0) is True
    # 只有内容像幻觉、频段能量却像人声：仍然保持保守，不判纯音乐
    assert asr.looks_instrumental(piano, asr.VOICE_MIN_RATIO + 0.1, duration=256.0) is False
    # 频段能量低、但不是幻觉而是真歌词：也不判纯音乐
    real = [(5.0, "风轻吻过窗台"), (7.0, "阳光漫过旧裙摆"), (9.0, "猫咪蜷在臂弯")]
    assert asr.looks_instrumental(real, 0.04, duration=60.0) is False



# ---------------------------------------------------------------- 跑 whisper.cpp（假进程）
class _FakeProc:
    """够 `asr._pump()` 用的最小进程替身：`stdout` 可迭代、`poll/wait/terminate` 齐全。"""

    def __init__(self, lines, code: int = 0):
        self.stdout = list(lines)
        self.returncode = code
        self.killed = False

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode

    def terminate(self):
        self.killed = True

    def kill(self):
        self.killed = True


def _setup(monkeypatch, tmp_path, *, ready: bool = True):
    """把 exe / 模型摆好（或故意不摆），并让 `downloader` 指向这个临时目录。"""
    pkgs = tmp_path / "extras" / "whisper"
    pkgs.mkdir(parents=True)
    exe = pkgs / "whisper-cli.exe"
    model = tmp_path / "models" / downloader.MODEL_NAME
    model.parent.mkdir(parents=True)
    if ready:
        exe.write_bytes(b"MZ")
        model.write_bytes(b"#")
    monkeypatch.setattr(downloader, "pkgs_dir", lambda: str(pkgs))
    monkeypatch.setattr(downloader, "exe_path", lambda: str(exe))
    monkeypatch.setattr(downloader, "model_path", lambda: str(model))
    monkeypatch.setattr(downloader, "ready", lambda: bool(ready))
    return pkgs, exe, model


def _fake_popen(monkeypatch, lines, *, lrc: str | None = None, code: int = 0, seen: list | None = None):
    """替换 `subprocess.Popen`：把参数记下来，需要时替 whisper.cpp 写出 `.lrc`。"""

    def factory(args, **kwargs):
        if seen is not None:
            seen.append((args, kwargs))
        if lrc is not None:
            base = args[args.index("-of") + 1]
            with open(base + ".lrc", "w", encoding="utf-8") as fh:
                fh.write(lrc)
        return _FakeProc(lines, code)

    monkeypatch.setattr(asr.subprocess, "Popen", factory)


def test_transcribe_refuses_without_the_component(monkeypatch, tmp_path):
    """组件不在：给一句人话（界面据此自动补下），不启动任何进程。"""
    _setup(monkeypatch, tmp_path, ready=False)
    monkeypatch.setattr(asr.subprocess, "Popen", lambda *a, **k: pytest.fail("不该起进程"))
    lines, error = asr.transcribe(np.zeros(asr.SAMPLE_RATE, dtype=np.int16))
    assert lines == []
    assert "识别组件" in error


def test_transcribe_returns_cancelled_before_starting(monkeypatch, tmp_path):
    """开跑前就被叫停：返回 `cancelled`（不算失败、不写文件、不动 attempts）。"""
    _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(asr.subprocess, "Popen", lambda *a, **k: pytest.fail("不该起进程"))
    assert asr.transcribe(np.zeros(1600, dtype=np.int16), cancel=lambda: True) == ([], "cancelled")


def test_transcribe_streams_lines_and_progress(monkeypatch, tmp_path):
    """识别途中"边听边出词"：每出一句就回调 `on_line`，进度按那句的起点换算。"""
    _setup(monkeypatch, tmp_path)
    stream = [
        "[00:00:10.000 --> 00:00:12.000]  第一句",
        "[00:01:40.000 --> 00:01:42.000]  第二句",
    ]
    seen: list = []
    _fake_popen(monkeypatch, stream, seen=seen)
    got: list[tuple[float, str]] = []
    percents: list[int] = []
    lines, error = asr.transcribe(
        np.zeros(asr.SAMPLE_RATE * 200, dtype=np.int16),          # 200 秒
        progress=percents.append,
        on_line=lambda when, text: got.append((when, text)),
    )
    assert error == ""
    assert got == [(10.0, "第一句"), (100.0, "第二句")]
    assert percents[0] == 5 and percents[-1] == 100
    # 参数里必须有这两条硬规矩：不启用 VAD、`-mc 0`（否则间奏会死循环）
    args = seen[0][0]
    assert "-mc" in args and args[args.index("-mc") + 1] == "0"
    assert not any(str(a).lower() == "--vad" for a in args)
    assert args[args.index("-l") + 1] == asr.LANGUAGE
    assert "-ojf" in args, "必须同时让 whisper.cpp 写 token 级时间戳（T153）"


def test_transcribe_prefers_the_lrc_file_and_filters_it(monkeypatch, tmp_path):
    """最终结果以 whisper.cpp 写出的 `.lrc` 为准（stderr 只有一部分，且带幻觉行）。"""
    _setup(monkeypatch, tmp_path)
    lrc = "\n".join([
        "[by:whisper.cpp]",
        "[00:00.00]中文字幕志愿者 人物A",
        "[00:58.32]示例歌词第一句",
        "[01:02.70]示例歌词下一句",
    ])
    _fake_popen(monkeypatch, ["[00:00:00.000 --> 00:00:02.000]  中文字幕志愿者 人物A"], lrc=lrc)
    lines, error = asr.transcribe(np.zeros(asr.SAMPLE_RATE * 120, dtype=np.int16))
    assert error == ""
    assert lines == [(58.32, "示例歌词第一句"), (62.7, "示例歌词下一句")]


def test_transcribe_turns_a_dead_process_into_text(monkeypatch, tmp_path):
    """进程异常退出又没有产出：返回错误串（界面记一次失败），绝不抛进线程。"""
    _setup(monkeypatch, tmp_path)
    _fake_popen(monkeypatch, ["boom: cannot load model"], code=3)
    lines, error = asr.transcribe(np.zeros(asr.SAMPLE_RATE * 5, dtype=np.int16))
    assert lines == []
    assert "识别进程异常退出" in error
    assert "boom" in error


def test_threads_leaves_headroom_for_the_player():
    """识别是和播放**同时**跑的：线程数必须有上限，不能把 CPU 吃干（音乐不许卡）。"""
    count = asr.threads()
    assert 1 <= count <= 8


def test_threads_budget_uses_cores_minus_one_and_caps_at_eight(monkeypatch):
    """单路识别预算 = min(8, max(1, 核数 - 1))：4 核给 3 条，不再只剩 1 条（T146）。"""
    for cores, expected in ((1, 1), (2, 1), (4, 3), (8, 7), (32, 8)):
        monkeypatch.setattr(asr.os, "cpu_count", lambda c=cores: c)
        assert asr.threads() == expected, f"{cores} 核应给 {expected} 条线程"
def test_filter_lines_drops_instrument_and_production_company_credits():
    """片尾字幕里的演奏者 / 制作公司同样整行丢掉（T120）。

    用户实测《歌曲C》片头被写进三行「吉他:人物C」、《示例歌名丑》三行
    「制作公司 : 人物D」。它们和「作词:张三」一样是训练数据里的字幕，不是歌词。
    """
    rows = [
        (4.0, "吉他:人物C"),
        (5.0, "吉他:人物C"),
        (7.0, "吉他:人物C"),
        (5.0, "制作公司 : 人物D"),
        (6.0, "制作公司 : 人物D"),
        (18.0, "示例歌词第四句"),
    ]
    assert asr.filter_lines(rows) == [(18.0, "示例歌词第四句")]


def test_retime_leading_silence_moves_first_line_to_the_real_vocal_start():
    """T121 续：长前奏被 whisper 算进第一句时，用段落结束时间把第一句放回真正开口处。

    实测《Song A》：第一段 `.lrc` 起点是 0、stderr 结束是 23.72，但真正开口在十几秒；
    第三句 25.58 又完全对得上 —— 不能靠下一句瞎猜，要用 stderr 的结束时间。
    """
    text = (
        "Sample line one is written only for testing, and it is kept, "
        "with enough words to exercise the retiming fallback here."
    )
    rows = [(0.0, text), (25.58, "And in this sample line of text")]
    fixed = asr.retime_leading_silence(rows, {0.0: 23.72})
    assert fixed[0][0] > 8.0
    assert fixed[0][0] < 23.0
    assert fixed[1] == (25.58, "And in this sample line of text")
    # 再折行之后第一段的第二行仍早于第三句，不会把后面几句挤乱
    wrapped = asr.filter_lines(fixed)
    assert wrapped[0][0] == fixed[0][0]
    assert all(t < 25.58 for t, _ in wrapped[:-1])


def test_retime_leading_silence_leaves_normal_starts_alone():
    """正常从 0 秒开口的短句（结束只有几秒）不许被挪走；没有结束时间也原样返回。"""
    rows = [(0.0, "Hello world"), (5.0, "Second line")]
    assert asr.retime_leading_silence(rows, {0.0: 2.0}) == rows
    assert asr.retime_leading_silence(rows, {}) == rows
    assert asr.retime_leading_silence(rows, None) == rows


def test_transcribe_retimes_a_long_intro_from_stderr_end(monkeypatch, tmp_path):
    """`_pump()` 必须收集 stderr 每段的结束时间，并据此修正首句起点。"""
    _setup(monkeypatch, tmp_path)
    text = (
        "Sample line one is written only for testing, and it is kept, "
        "with enough words to exercise the retiming fallback here."
    )
    stream = [
        "[00:00:00.000 --> 00:00:23.720]  " + text,
        "[00:00:25.580 --> 00:00:28.620]  And in this sample line of text",
    ]
    lrc = "\n".join([
        "[by:whisper.cpp]",
        "[00:00.00]" + text,
        "[00:25.58]And in this sample line of text",
    ])
    _fake_popen(monkeypatch, stream, lrc=lrc)
    lines, error = asr.transcribe(np.zeros(asr.SAMPLE_RATE * 45, dtype=np.int16))
    assert error == ""
    assert lines[0][0] > 8.0, "首句必须离开 0 秒，对齐真正开口的位置"
    assert any(t == 25.58 and "sample line of text" in s for t, s in lines)


def _full_json(segments):
    """构造与 whisper.cpp `-ojf` 同形的 JSON（只要 offsets / text / tokens）。"""
    return json.dumps({"transcription": segments}, ensure_ascii=False)


def test_parse_full_json_uses_first_real_token_start():
    """T153：段起点 0.00 不代表真正开口；第一个真实 token 的 offsets.from 才是。"""
    payload = _full_json([
        {
            "offsets": {"from": 0, "to": 6360},
            "text": "示例歌词第一句十个字",
            "tokens": [
                {"text": "[_BEG_]", "offsets": {"from": 0, "to": 0}},
                {"text": "示例", "offsets": {"from": 710, "to": 1420}},
                {"text": "歌词", "offsets": {"from": 1480, "to": 2130}},
                {"text": "[_TT_320]", "offsets": {"from": 6360, "to": 6360}},
            ],
        },
        {
            "offsets": {"from": 6360, "to": 11640},
            "text": "示例歌词第二句九字",
            "tokens": [
                {"text": "句", "offsets": {"from": 6850, "to": 6850}},
                {"text": "歌词", "offsets": {"from": 7120, "to": 7640}},
            ],
        },
    ])
    assert asr.parse_full_json(payload) == [
        (0.71, "示例歌词第一句十个字"),
        (6.85, "示例歌词第二句九字"),
    ]
    # 坏 JSON / 空内容不抛：调用方退回 `.lrc` + stderr 兜底
    assert asr.parse_full_json("") == []
    assert asr.parse_full_json("not json") == []
    assert asr.parse_full_json('{"transcription": "bad"}') == []


def test_pump_prefers_token_starts_over_speech_duration_estimate(tmp_path):
    """T153：《歌曲B》第一段 0.00→6.36、10 个字，旧公式估 1 秒 → 错推到 5.36。

    `-ojf` 里第一个真实 token 从 0.71 秒开始，必须直接采用它（第 2 句 6.85），
    不能再拿“字数 × 0.092”从段尾反推。
    """
    base = tmp_path / "asr"
    (tmp_path / "asr.lrc").write_text(
        "[by:whisper.cpp]\n[00:00.00]示例歌词第一句十个字\n[00:06.36]示例歌词第二句九字\n",
        encoding="utf-8",
    )
    (tmp_path / "asr.json").write_text(_full_json([
        {
            "offsets": {"from": 0, "to": 6360},
            "text": "示例歌词第一句十个字",
            "tokens": [
                {"text": "[_BEG_]", "offsets": {"from": 0, "to": 0}},
                {"text": "示例", "offsets": {"from": 710, "to": 1420}},
            ],
        },
        {
            "offsets": {"from": 6360, "to": 11640},
            "text": "示例歌词第二句九字",
            "tokens": [{"text": "句", "offsets": {"from": 6850, "to": 6850}}],
        },
    ]), encoding="utf-8")
    proc = _FakeProc([
        "[00:00:00.000 --> 00:00:06.360]  示例歌词第一句十个字",
        "[00:00:06.360 --> 00:00:11.640]  示例歌词第二句九字",
    ])
    lines, error = asr._pump(proc, str(base), 40.0, None, None, None)
    assert error == ""
    assert lines == [
        (0.71, "示例歌词第一句十个字"),
        (6.85, "示例歌词第二句九字"),
    ]
    assert lines[0][0] != pytest.approx(5.36, abs=1.0), "首句不许再被推到接近句尾"


def test_transcribe_passes_the_title_prompt_to_whisper(monkeypatch, tmp_path):
    """歌名 / 演唱者作为初始提示词传给 whisper.cpp（少编几句片头字幕，T120）。"""
    _setup(monkeypatch, tmp_path)
    seen: list = []
    _fake_popen(monkeypatch, [], seen=seen)
    asr.transcribe(
        np.zeros(asr.SAMPLE_RATE, dtype=np.int16),
        prompt="以下是普通话歌曲《歌曲C》的歌词，演唱者：人物K&人物L。",
    )
    args = seen[0][0]
    assert "--prompt" in args
    assert "歌曲C" in args[args.index("--prompt") + 1]


def test_transcribe_without_a_prompt_does_not_add_the_flag(monkeypatch, tmp_path):
    """没有标题时不许塞一个空的 `--prompt`：whisper.cpp 会把它当成一条空上下文。"""
    _setup(monkeypatch, tmp_path)
    seen: list = []
    _fake_popen(monkeypatch, [], seen=seen)
    asr.transcribe(np.zeros(asr.SAMPLE_RATE, dtype=np.int16))
    assert "--prompt" not in seen[0][0]


def test_prefix_retry_condition_only_triggers_on_a_hallucinated_first_window():
    """第一窗只吐片头幻觉、没有真歌词才重跑；长前奏没有幻觉不许白跑（《歌曲E》）。"""
    raw = [(0.0, "作词 : 人物S"), (18.0, "制作公司 : 人物S"), (30.0, "示例歌词")]
    kept = [(30.0, "示例歌词")]
    assert asr.needs_prefix_retry(raw, kept) is True
    assert asr.needs_prefix_retry([], kept) is False
    assert asr.needs_prefix_retry([(40.0, "第一句")], [(40.0, "第一句")]) is False
    assert asr.needs_prefix_retry(
        [(0.0, "作词 : 人物S"), (16.0, "示例开头一")],
        [(16.0, "示例开头一")],
    ) is False


def test_merge_prefix_rows_only_prepends_lines_before_the_main_result():
    """开头重跑只补主结果第一条之前的空档；30 秒之后以整曲结果为准，不重复。"""
    main = [(30.0, "示例歌词"), (34.8, "示例歌词下一句")]
    prefix = [(16.0, "示例开头一"), (18.0, "示例开头二"), (30.0, "示例开头六")]
    merged = asr.merge_prefix_rows(main, prefix)
    assert merged == [
        (16.0, "示例开头一"),
        (18.0, "示例开头二"),
        (30.0, "示例歌词"),
        (34.8, "示例歌词下一句"),
    ]
    # 边界重复（28.68 的「开头示例歌词」和 30.00 的「示例歌词」是同一句）：保留开头那句。
    boundary = asr.merge_prefix_rows(
        [(30.0, "示例歌词"), (34.8, "示例歌词下一句")],
        [(28.68, "开头示例歌词")],
    )
    assert boundary == [
        (28.68, "开头示例歌词"),
        (34.8, "示例歌词下一句"),
    ]


def test_transcribe_retries_the_prefix_and_restores_missed_opening_lyrics(monkeypatch, tmp_path):
    """防「17~30 秒有歌词却整段丢了」：整曲第一窗只吐字幕幻觉时，单独重听 10~40 秒。"""
    _setup(monkeypatch, tmp_path)
    main_lrc = "\n".join([
        "[by:whisper.cpp]",
        "[00:00.00]作词 : 人物S",
        "[00:18.00]制作公司 : 人物S",
        "[00:30.00]示例歌词",
        "[00:34.80]示例歌词下一句",
    ])
    # 前缀是 10~40 秒那片音频，所以它自己的时间轴从 0 起算；transcribe 要加回 10 秒偏移。
    prefix_lrc = "\n".join([
        "[by:whisper.cpp]",
        "[00:07.00]示例开头一",
        "[00:08.00]示例开头二",
        "[00:10.00]示例开头三",
        "[00:16.00]示例开头四",
        "[00:18.00]示例开头五",
        "[00:20.00]示例开头六",
    ])
    calls: list = []

    def factory(args, **kwargs):
        calls.append(args)
        base = args[args.index("-of") + 1]
        content = main_lrc if len(calls) == 1 else prefix_lrc
        with open(base + ".lrc", "w", encoding="utf-8") as fh:
            fh.write(content)
        return _FakeProc([], 0)

    monkeypatch.setattr(asr.subprocess, "Popen", factory)
    lines, error = asr.transcribe(np.zeros(asr.SAMPLE_RATE * 120, dtype=np.int16))
    assert error == ""
    assert len(calls) == 2, "第一窗只有幻觉时必须再单独跑一遍开头"
    assert calls[1][calls[1].index("-f") + 1].endswith("prefix.wav")
    assert lines[:5] == [
        (17.0, "示例开头一"),
        (18.0, "示例开头二"),
        (20.0, "示例开头三"),
        (26.0, "示例开头四"),
        (28.0, "示例开头五"),
    ]
    assert lines[5:] == [(30.0, "示例歌词"), (34.8, "示例歌词下一句")]


def test_transcribe_does_not_rerun_a_quiet_long_intro(monkeypatch, tmp_path):
    """前 30 秒既没歌词也没幻觉（纯长前奏）：只跑一遍，别让每首歌都多花一倍时间。"""
    _setup(monkeypatch, tmp_path)
    lrc = "[by:whisper.cpp]\n[00:40.00]第一句\n"
    calls: list = []

    def factory(args, **kwargs):
        calls.append(args)
        base = args[args.index("-of") + 1]
        with open(base + ".lrc", "w", encoding="utf-8") as fh:
            fh.write(lrc)
        return _FakeProc([], 0)

    monkeypatch.setattr(asr.subprocess, "Popen", factory)
    lines, error = asr.transcribe(np.zeros(asr.SAMPLE_RATE * 120, dtype=np.int16))
    assert error == ""
    assert lines == [(40.0, "第一句")]
    assert len(calls) == 1

def test_pump_stops_a_stalled_process_and_reports_a_timeout(monkeypatch, tmp_path):
    """T131：`MAX_STALL_SECONDS` 不再是死常量 —— 一直没有输出的子进程会被停掉并报超时。"""
    import threading

    monkeypatch.setattr(asr, "MAX_STALL_SECONDS", 0.15)
    release = threading.Event()

    class StalledProc:
        def __init__(self) -> None:
            self.returncode = None
            self.killed = False
            self.stdout = self._lines()

        def _lines(self):
            yield "progress = 10%\n"
            release.wait(1.0)
            yield ""

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            release.wait(min(0.2, float(timeout or 0.1)))
            return self.returncode

        def terminate(self):
            self.killed = True
            self.returncode = -1
            release.set()

        def kill(self):
            self.terminate()

    proc = StalledProc()
    lines, error = asr._pump(proc, str(tmp_path / "stalled"), 60.0, None, None, None)
    assert proc.killed is True
    assert lines == []
    assert "超时" in error
    assert error != "cancelled"

