"""本机语音识别（T115 / T118）：whisper.cpp 把一首歌听成带时间轴的歌词。

这一层是**纯领域逻辑**：不 import Qt、不读配置文件、不拼界面句子。四件事：

* **重采样** —— `to_mono_16k()`：引擎解出来的是 `int16 (n, 2) @ 44.1k`，
  whisper.cpp 只吃 **16 kHz 单声道**；
* **跑识别** —— `transcribe()`：把 PCM 写成临时 WAV，起 `whisper-cli.exe`，
  一边读它的 stderr 一边把已经听出来的句子交给界面（"边听边出词"，T118）；
* **后处理** —— `filter_lines()`：丢掉字幕幻觉 / 整行虚词 / 死循环重复，
  再把过长的句子按字数折开；
* **判纯音乐** —— `voice_ratio()` + `looks_instrumental()`：语音频段能量不像人声时，
  识别为空 **或** 整段结果只是 Whisper 在多语言片尾套话上的幻觉 / 低信息重复，
  才认定"这首是纯音乐"（T158）。

为什么从 Vosk 换成 whisper.cpp（T118）：中文小模型听**唱**段只会吐虚词 ——
用户实测《歌曲A》5 分钟只得到 168 个词，大半是「的 / 的都的」；同一首
Whisper large-v3 能听出约 90% 的歌词与时间轴（对照见 `.shots/asr-spike/REPORT.md`）。

三条**实测**出来的硬规矩（改之前先看 TROUBLESHOOTING 的 T118）：

1. **不许开 VAD**：Silero VAD 只认"说"不认"唱"，开着它整首会被切成十几段废词；
2. **必须 `-mc 0`**：默认带上下文时，间奏里会死循环重复同一句（实测重复了 90 秒）；
3. **语言写死**：`-l auto` 在这类曲子上会猜成 `la`（拉丁语），只能由配置指定
   `zh` / `en`（默认 `zh`，见 `LANGUAGE`）。

为什么纯音乐判定要两个条件（T114）：只靠"识别结果为空"会误判 —— 慢歌、方言、
伴奏压过人声都会得到空结果；只靠"能量"也不行 —— 电音 / 器乐在 300~3400 Hz 里
也有大量能量（古筝曲实测 0.19，和人声几乎分不开）。两个都不同意时**什么都不标**，
只记一次失败（`LyricsStore.bump_attempts()`），下次再试。

运行时 / 模型是**按需下载**的（`downloader.py`），这一层只管"装没装、能不能跑"：
没装时 `ready()` 返回 False，界面层据此自动补下（不变量 8：无头不弹框、不联网）。
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import wave

import numpy as np

from . import downloader, lyrics as lrc

SAMPLE_RATE = 16000          # whisper.cpp 只吃 16 kHz 单声道
VOICE_LOW_HZ = 300           # 人声基频 + 前几个共振峰的集中区
VOICE_HIGH_HZ = 3400         # 超过这个频率基本是齿音 / 伴奏的镲片
VOICE_MIN_RATIO = 0.55       # 语音频段能量占比低于这个数：不像人声
LANGUAGE = "zh"              # `-l`：中文曲库为主；英文库改 `en`（`auto` 会猜错，见上）
MAX_LINE_CHARS = 26          # 一行超过这么多字就折成两行（卡片里放不下）
# 英文（拉丁字母）一行能放下的字比中文多得多，而且**绝不许从单词中间劈开**：
# 原来中文、英文共用 26 个字，把 `front` 劈成 `f` / `ront`、`sample words` 劈成
# `yes you` / `will`（用户实测的《Song A》《Song B》）。英文按词折行、上限放到 60。
MAX_LINE_CHARS_LATIN = 60
LOOP_REPEAT_MAX = 3          # 同一句连续出现超过这么多次 = 解码死循环，只留前几次
MAX_STALL_SECONDS = 900      # 单首歌的识别兜底上限（0.3 倍时长也够 45 分钟的歌）
AUTO_LANGUAGE = "auto"       # 纯英文 / 拉丁曲目用它：实测《Song C》`-l zh` 前 2 分钟只吐幻觉

# ---------------------------------------------------------------- 联网纯音乐结论的本地抽样复核（T175）
# 背景（T174 / T175）：LRCLIB 的 `instrumental: true` / 一句 `This track is instrumental`
# 只是**源站声明**。用户实测《示例歌名辛》（示例艺术家，239 s）命中过一条同名别版（282 s）的
# 声明，被直接记成纯音乐。声明的「歌名吻合 + 5 秒时长容差」门槛在 `lyrics_online.py`；
# 过了门槛之后，主窗口还要在这里再问一次本机音频：**按下面这组常量抽样算语音频段占比，
# 只要有一段像人声就不标纯音乐**，改为继续本机识别。
#
# 这组常量是内部策略，**不进设置界面、不写配置文件**：它只决定「联网说纯音乐时本机怎么
# 复核」，用户不需要也不应该去调。改这里之前先看 TROUBLESHOOTING 的 T174 / T175。
ONLINE_INSTRUMENTAL_LOCAL_CHECK = True      # False = 关闭本地复核（回退到 T166 直接采信）
ONLINE_INSTRUMENTAL_SAMPLE_RATIO = 0.5      # 抽整首歌时长的 50%
ONLINE_INSTRUMENTAL_SAMPLE_REGION = "spread"  # "spread" 均匀铺开（默认）/ "start" / "middle" / "end"
ONLINE_INSTRUMENTAL_SAMPLE_BLOCK_SECONDS = 10.0  # 每块 10 秒
ONLINE_INSTRUMENTAL_SAMPLE_MAX_FRAMES = 80  # 每块最多算多少帧 FFT（10 s ≈ 156 帧）
ONLINE_INSTRUMENTAL_SAMPLE_VOICE_MIN_RATIO = 0.02  # 任一块语音频段占比 ≥ 这个数 = 像人声

# whisper.cpp 在没有唱段的地方会"编"出训练数据里的字幕台词（实测：
# 「中文字幕志愿者 人物A」「优优独播剧场——YoYo Television Series Exclusive」
# 「明镜需要您的支持 欢迎订阅」「由 Amara.org 社群提供的字幕」）。它们是**整句**
# 幻觉，和真正的歌词完全不搭，按关键词整句丢掉最省事（T118）。
#
# 2026-12 拆分：原来一张大表把「作词 / 作曲 / 演唱 / 专辑 / 翻译 / 微信」这类
# 正常歌词里也可能出现的词也一并整行丢掉，用户实测把真歌词吃掉了。现在分成两层：
# * **硬幻觉**（`HALLUCINATION_HARD`）：字幕 / 志愿者 / 平台名 / 感谢观看这类
#   明确不是歌词的短语，出现就整行丢；
# * **推广 / 字幕残留**（`HALLUCINATION_PROMO`）：订阅 / 公众号 / 微信 / 翻译…
#   只有整行像字幕条（短、没有歌词标点）时才丢；
# * **职务词**（`CREDIT_ROLE_TEXT`）：只认 `职务:人名`，或整行是「职务 人名」/
#   「人名 职务 人名」这种字幕形态；「作曲家的眼泪」「我的专辑」这类真歌词保留。
# `HALLUCINATION` 保留为两张关键词表的并集，兼容旧调用 / 旧文档里的名字。
_HALLUCINATION_HARD_TEXT = (
    r"字幕|字幕组|字幕組|志愿者|志願者|"
    r"Amara|Subscribe|YoYo|优优独播|明镜|明鏡|"
    r"感谢观看|感謝觀看|谢谢观看|謝謝觀看|"
    r"未经许可|未經許可|版权所有|版權所有"
)
_HALLUCINATION_PROMO_TEXT = (
    r"欢迎订阅|關注訂閱|关注订阅|请订阅|請訂閱|订阅频道|订阅本频道|訂閱頻道|"
    r"欢迎打赏|求打赏|打赏|打賞|求点赞|点赞关注|点赞订阅|求转发|转发抽奖|一键三连|"
    r"加微信|加我微信|微信公众号|微信号|公众号|公眾號|粉丝群|QQ群|群号|群號|"
    r"歌词编辑|歌詞編輯|翻译[:：]|翻譯[:：]|校对[:：]|校對[:：]|"
    r"未经授权|未經授權"
)
HALLUCINATION_HARD = re.compile(rf"(?:{_HALLUCINATION_HARD_TEXT})", re.I)
HALLUCINATION_PROMO = re.compile(rf"(?:{_HALLUCINATION_PROMO_TEXT})", re.I)
HALLUCINATION = re.compile(
    rf"(?:{_HALLUCINATION_HARD_TEXT}|{_HALLUCINATION_PROMO_TEXT})", re.I
)
# 职务词表：长词在前，避免 `製作` 抢先于 `製作公司` 吃掉半截。
CREDIT_ROLE_TEXT = (
    r"制作公司|製作公司|唱片公司|发行公司|發行公司|出品方|出品人|"
    r"制作人|製作人|制作方|製作方|录音师|錄音師|混音师|混音師|"
    r"艺术总监|藝術總監|作[词詞]|作曲|詞曲|编曲|編曲|"
    r"录音|錄音|混音|母带|母帶|监制|監製|策划|策劃|企划|企劃|"
    r"统筹|統籌|宣发|宣發|发行|發行|版权|版權|授权|授權|"
    r"演唱|歌手|原唱|翻唱|和声|和聲|伴唱|合唱|指挥|指揮|演奏|伴奏|"
    r"吉他|結他|贝斯|貝斯|贝司|鼓手|键盘|鍵盤|钢琴|鋼琴|提琴|弦乐|弦樂|"
    r"二胡|古筝|古箏|笛子|萨克斯|薩克斯|口琴|手风琴|手風琴|"
    r"导演|導演|翻译|翻譯|校对|校對|出品|作詞|编|词|詞|曲|鼓"
)
# `作词:张三` / `制作人：李四` 这种"职务:人名"整行也是训练数据里的字幕残留（实测
# 一首歌的开头能连着编出十行）。只认**已知职务词**，不做通用的"冒号"判断 ——
# 「她说: 别走」这种真歌词不能被吃掉。
#
# 2026-12 补：用户实测《歌曲C》片头出现三行「吉他:人物C」、《示例歌名丑》三行
# 「制作公司 : 人物D」—— 这两个都不是"词曲作者"那一档，原来的表里没有，于是整行
# 留进了歌词。乐器演奏者 / 制作公司同样是训练数据里的片尾字幕，一并认掉。
CREDIT_COLON = re.compile(rf"^\s*(?:{CREDIT_ROLE_TEXT})\s*[:：]")
_CREDIT_ROLE_EXACT = re.compile(rf"^(?:{CREDIT_ROLE_TEXT})")
_CREDIT_TOKEN_SPLIT = re.compile(r"[\s:：,，、/|·•]+")
_LYRIC_PUNCTUATION = re.compile(r"[，。！？；,.!?;~～…]")
# 开头几秒的「标题 - 艺人」：whisper.cpp 会把片头字幕念成这一行（名字往往是编的）。
TITLE_LINE_SECONDS = 10.0
# 纯音乐 / 静音上 Whisper 常把训练数据里的视频片尾套话当歌词吐出来（T158）：
# 「Terima kasih telah menonton!」「Sampai jumpa di video selanjutnya」
# 「I am so happy to be able to share my life with you all」「Zither Harp」…
# 这些**不能**像硬幻觉关键词那样逐行删（真歌词里也可能出现 "thank you for watching"），
# 而是当整段结果全是这类句子 + 语音频段能量低时，整首判成纯音乐。
HALLUCINATION_BOILERPLATE = re.compile(
    r"^\s*(?:"
    r"i am so happy to be able to share my life with you all|"
    r"thank(?:s| you) for watching|"
    r"see you (?:in |on )?the next video|"
    r"terima kasih (?:telah|sudah|kerana) menonton|"
    r"sampai jumpa (?:lagi )?di video (?:selanjutnya|berikutnya)|"
    r"gracias por ver(?: el video)?|"
    r"obrigad[oa] por assistir|"
    r"merci d'avoir regard[ée]|"
    r"danke f(?:ü|u)rs? zuschauen|"
    r"спасибо за просмотр|"
    r"ご視聴ありがとうございました|"
    r"시청해주셔서 감사합니다|"
    r"cảm ơn (?:các bạn )?đã xem"
    r")[\s!！?？.。~～…,，]*$",
    re.I,
)
HALLUCINATION_REPEAT_RATIO = 0.5      # 重复行占一半以上：典型 30 秒一窗吐同一句
# 小模型 / Whisper 在长音上还会吐一串虚词（「的」「的都的」）—— 整行只有这些字
# 就当作没听见（T117 的规矩照旧）。
NOISE_CHARS = set("的了着过是在啊呀哦嗯吧呢吗嘛啦就还也都")
# whisper.cpp 的 stderr 每出一句就打印一行：`[00:01:02.700 --> 00:01:05.580]  文本`
_SEGMENT = re.compile(
    r"^\[(\d+):(\d+):([\d.]+) --> (\d+):(\d+):([\d.]+)\]\s*(.*)$"
)
# 开头被长前奏/纯音乐压到 0 秒的第一段：只有推算出的真实起点比 0 大这么多
# 才纠正，避免把正常从 0 秒开始的歌词挪歪（T121 续）。
MIN_INTRO_SHIFT = 2.0
# whisper.cpp 每次看 30 秒窗口。前 30 秒如果只吐出被过滤掉的片头字幕（作词 / 制作公司），
# 后面真正的歌词可能被整段跳过（实测《歌曲E》丢了 17~30 秒）—— 这时把开头单独再听一遍。
# 截 0~40 秒仍然会偶尔先吐片头字幕（余下的长前奏又诱发幻觉）；**跳过前 10 秒、截 10~40 秒**
# 实测能稳定找回《歌曲E》16.97 / 17.98 / 21.02 / 28.68 秒的句子。别"顺手"把它改回从 0 开始。
PREFIX_WINDOW_SECONDS = 30.0
PREFIX_RETRY_SKIP_SECONDS = 10.0
PREFIX_RETRY_SECONDS = 40.0
_PROGRESS = re.compile(r"progress\s*=\s*(\d+)\s*%")
_EXE_FLAGS = 0x08000000      # CREATE_NO_WINDOW：pythonw / 打包后的 exe 别闪黑框


class ASRError(RuntimeError):
    """识别过程出错（组件没装 / 模型坏了 / 解码失败）。句子由界面层拼。"""


def ready(device: str = "cpu") -> bool:
    """运行时 + 模型都在硬盘上（**不启动进程**：界面层每 3 秒都会问一次）。

    `device="gpu"` 时查的是 CUDA 运行时；默认不传参仍是 CPU 那一份（老调用不变）。
    """
    if device == "gpu":
        return downloader.ready("gpu")
    return downloader.ready()


def reset_model() -> None:
    """兼容旧调用（重下组件之后叫一声）。识别用的是子进程，没有常驻模型可丢。"""


def threads() -> int:
    """单路识别可用的线程预算：留下 1 个逻辑核给播放 / 界面，最多 8 条。

    原来取 `cores // 2`，主窗口又按**配置的**并行数（默认 2）除了一次：
    单首歌在 4 核虚拟机上只剩 1 条线程，CPU 只用两成、却要跑十几分钟。
    现在单路直接吃满预算（4 核 → 3 条、8 核 → 7 条），多路并行时由
    `MainWindow._launch_lyrics_job()` 按实际同时运行的路数再摊薄。
    """
    cores = os.cpu_count() or 4
    return max(1, min(8, max(1, cores - 1)))


_CJK = re.compile(r"[\u4e00-\u9fff]")


def guess_language(*texts) -> str:
    """按歌名 / 文件名猜 whisper 的 `-l`：有汉字 → `zh`，纯拉丁 → `auto`（T121）。

    为什么不能一刀切写 `zh`：实测《Song C》前 45 秒在 `-l zh` 下只吐
    「中文字幕提供」这类幻觉（被过滤后前 2 分钟整段没词），`-l en` / `-l auto`
    从第 0 秒起就完整。也不能全部 `auto`：中文歌在 `auto` 下实测会被猜成 `la`
    （拉丁语），所以有汉字就仍用 `zh`。
    """
    for text in texts or ():
        if _CJK.search(str(text or "")):
            return LANGUAGE
    return AUTO_LANGUAGE


def _is_latin(text: str) -> bool:
    """这一行是不是英文 / 拉丁文字（没有汉字、有字母）。"""
    s = str(text or "")
    if _CJK.search(s):
        return False
    return any(ch.isascii() and ch.isalpha() for ch in s)


# ---------------------------------------------------------------- PCM 处理
def to_mono_16k(pcm, rate: int) -> np.ndarray:
    """`int16 (n, 2) @ rate` → `int16 (m,) @ 16 kHz`。

    线性插值就够：44.1k→16k 的线性插值误差远小于模型本身的声学误差，而
    `scipy.signal.resample_poly` 会多一个依赖。真的是单声道输入也能吃
    （`mean(axis=1)`）。
    """
    data = np.asarray(pcm)
    if data.ndim > 1:
        data = data.mean(axis=1)
    data = data.astype(np.float32)
    rate = int(rate or 0) or SAMPLE_RATE
    if rate == SAMPLE_RATE:
        mono = data
    else:
        count = int(round(len(data) * SAMPLE_RATE / float(rate)))
        if count <= 0:
            return np.zeros(0, dtype=np.int16)
        # `endpoint=False`：最后一个点别落在 `len(data)` 上（越界取 0 会拖出一个咔哒声）
        positions = np.linspace(0.0, max(0.0, len(data) - 1.0), count)
        mono = np.interp(positions, np.arange(len(data)), data)
    return np.clip(mono, -32768, 32767).astype(np.int16)


def voice_ratio(mono16, *, max_frames: int = 600) -> float:
    """语音频段（300~3400 Hz）能量占比的均值，取值 0~1。

    只抽 `max_frames` 帧算（整首歌几万帧全做 FFT 要几百毫秒）：
    均匀取样比"只看前 10 秒"靠谱 —— 前奏经常是纯伴奏，用它判断会误判成纯音乐。
    每帧再乘一个"谱平坦度"系数：纯正弦（长笛 / 合成器持续音）在这一档里
    非常平坦（flatness < 0.05），人声的谐波结构没这么极端，按 0 计。
    """
    data = np.asarray(mono16)
    if data.size < 1024:
        return 0.0
    x = data.astype(np.float32) / 32768.0
    win, hop = 1024, 1024
    total_frames = (len(x) - win) // hop + 1
    if total_frames <= 0:
        return 0.0
    indexes = np.linspace(0, total_frames - 1, min(total_frames, max_frames)).astype(int)
    freqs = np.fft.rfftfreq(win, 1.0 / SAMPLE_RATE)
    band = (freqs >= VOICE_LOW_HZ) & (freqs <= VOICE_HIGH_HZ)
    if not band.any():
        return 0.0
    window = np.hanning(win).astype(np.float32)
    ratios: list[float] = []
    for index in indexes:
        frame = x[index * hop: index * hop + win] * window
        power = np.abs(np.fft.rfft(frame)) ** 2
        total = float(power.sum())
        if total <= 1e-9:
            ratios.append(0.0)
            continue
        part = power[band]
        ratio = float(part.sum()) / total
        mean = float(part.mean()) + 1e-12
        flatness = math.exp(float(np.log(part + 1e-12).mean())) / mean
        # 纯音（flatness 很低的持续音）不算人声；太"白"（接近噪声）也不算。
        ratios.append(ratio if 0.05 <= flatness <= 0.75 else 0.0)
    if not ratios:
        return 0.0
    return float(sum(ratios) / len(ratios))


def sample_windows(
    duration: float,
    *,
    ratio: float | None = None,
    region: str | None = None,
    block_seconds: float | None = None,
) -> list[tuple[float, float]]:
    """T175：按「时长 × 比例」生成抽样区间（秒，`[(起点, 终点), ...]`，纯函数）。

    * `ratio` 默认 `ONLINE_INSTRUMENTAL_SAMPLE_RATIO`（50%），夹到 (0, 1]；
    * `block_seconds` 默认 `ONLINE_INSTRUMENTAL_SAMPLE_BLOCK_SECONDS`（10 秒/块），
      单块不会超过总抽样时长；块数 `round(总时长 / 块长)` 至少 1 块；
    * `region`（默认 `ONLINE_INSTRUMENTAL_SAMPLE_REGION` = `"spread"`）：
      - `"spread"`：第一块从 0 秒开始、最后一块在曲尾结束，中间各块等距铺开；
      - `"start"` / `"middle"` / `"end"`：连续几块分别贴着开头 / 居中 / 贴着结尾。
    时长无效 / 比例无效返回空列表；所有区间都夹在 `[0, duration]` 内。
    """
    try:
        dur = float(duration or 0.0)
    except (TypeError, ValueError):
        return []
    if not (dur > 0.0):
        return []
    try:
        r = float(ONLINE_INSTRUMENTAL_SAMPLE_RATIO if ratio is None else ratio)
    except (TypeError, ValueError):
        r = float(ONLINE_INSTRUMENTAL_SAMPLE_RATIO)
    r = max(0.0, min(1.0, r))
    total = dur * r
    if total <= 0.0:
        return []
    try:
        block = float(
            ONLINE_INSTRUMENTAL_SAMPLE_BLOCK_SECONDS if block_seconds is None
            else block_seconds
        )
    except (TypeError, ValueError):
        block = float(ONLINE_INSTRUMENTAL_SAMPLE_BLOCK_SECONDS)
    if block <= 0.0:
        block = float(ONLINE_INSTRUMENTAL_SAMPLE_BLOCK_SECONDS)
    block = min(block, total, dur)
    count = max(1, int(round(total / block)))
    span = min(dur, block * count)
    if span <= 0.0:
        return []
    mode = str(ONLINE_INSTRUMENTAL_SAMPLE_REGION if region is None else region).strip().lower()
    if mode == "start":
        first, step = 0.0, block
    elif mode == "end":
        first, step = max(0.0, dur - span), block
    elif mode == "middle":
        first, step = max(0.0, (dur - span) / 2.0), block
    elif count <= 1:
        first, step = 0.0, block
    else:
        # spread：第一块从 0 起，最后一块终点落在曲尾，中间等距
        first = 0.0
        step = max(0.0, (dur - block) / float(count - 1))
    out: list[tuple[float, float]] = []
    for idx in range(count):
        start = min(max(0.0, first + idx * step), dur)
        end = min(dur, start + block)
        if end > start:
            out.append((round(start, 3), round(end, 3)))
    return out


def sampled_voice_ratios(
    mono16,
    windows,
    *,
    max_frames: int | None = None,
) -> list[float]:
    """T175：对每个抽样区间算 `voice_ratio()`（`mono16` 须是 16 kHz 单声道 int16）。"""
    data = np.asarray(mono16)
    if data.ndim > 1:
        data = data.mean(axis=1)
    frames = int(
        ONLINE_INSTRUMENTAL_SAMPLE_MAX_FRAMES if max_frames is None else max_frames
    )
    frames = max(1, frames)
    out: list[float] = []
    for item in windows or ():
        try:
            start, end = float(item[0]), float(item[1])
        except (TypeError, ValueError, IndexError):
            continue
        a = max(0, int(round(start * SAMPLE_RATE)))
        b = min(len(data), int(round(end * SAMPLE_RATE)))
        if b - a < 1024:
            out.append(0.0)
            continue
        out.append(float(voice_ratio(data[a:b], max_frames=frames)))
    return out


def sampled_has_voice(
    mono16,
    *,
    duration: float = 0.0,
    windows=None,
    threshold: float | None = None,
    max_frames: int | None = None,
) -> dict:
    """T175：抽样复核「这首里有没有像人声的段落」，返回可直接塞进信号 payload 的 dict。

    判据是**任一块**的语音频段占比 ≥ `threshold`（默认
    `ONLINE_INSTRUMENTAL_SAMPLE_VOICE_MIN_RATIO`）：纯音乐上只要有一段像人声
    （哪怕只有前奏里的一句念白）就不标纯音乐 —— 宁可多跑一次本机识别，
    也不要把有人唱的歌永久记成纯音乐、再不再分析。返回：
    `{"has_voice", "ratio", "ratios", "windows"}`（`ratio` 是各块最大值）。
    """
    try:
        dur = float(duration or 0.0)
    except (TypeError, ValueError):
        dur = 0.0
    if windows is None:
        windows = sample_windows(dur)
    wins = [(float(s), float(e)) for s, e in (windows or ())]
    ratios = sampled_voice_ratios(mono16, wins, max_frames=max_frames)
    try:
        limit = float(
            ONLINE_INSTRUMENTAL_SAMPLE_VOICE_MIN_RATIO if threshold is None else threshold
        )
    except (TypeError, ValueError):
        limit = float(ONLINE_INSTRUMENTAL_SAMPLE_VOICE_MIN_RATIO)
    top = max(ratios) if ratios else 0.0
    return {
        "has_voice": bool(ratios) and top >= limit,
        "ratio": round(float(top), 4),
        "ratios": [round(float(x), 4) for x in ratios],
        "windows": [[s, e] for s, e in wins],
    }


def is_noise_text(text: str) -> bool:
    """整行都是虚词 / 只有一个汉字 —— 这是模型的幻觉，不是一句歌词（T117）。

    只对付**中文**：单个英文字母（`a`）在正常结果里也出现过，不能当噪声丢掉。
    """
    chars = [ch for ch in str(text or "") if ch.isalnum()]
    if not chars:
        return True
    if len(chars) == 1:
        return not chars[0].isascii()
    return all(ch in NOISE_CHARS for ch in chars)



# ---------------------------------------------------------------- 结果整理
def clean_line(text: str) -> str:
    """去掉 whisper.cpp 前后的空白与孤立标点，中间连续空白收成一个。"""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return text.strip(" .,，。、;；:：-—_|/\\")


def parse_lrc(text: str) -> list[tuple[float, str]]:
    """whisper.cpp 的 `.lrc` → `[(起点秒, 一句)]`（只认 `[mm:ss.xx]` 那一行）。"""
    rows: list[tuple[float, str]] = []
    for raw in str(text or "").splitlines():
        line = raw.strip()
        if not line.startswith("["):
            continue
        match = re.match(r"^\[(\d+):(\d+(?:\.\d+)?)\]\s*(.*)$", line)
        if not match:
            continue
        seconds = int(match.group(1)) * 60 + float(match.group(2))
        rows.append((round(seconds, 2), match.group(3)))
    return rows


def _split_latin(text: str, *, max_chars: int = MAX_LINE_CHARS_LATIN) -> list[str]:
    """英文按**词**折行：绝不从单词中间劈开（T121）。

    原来和中文共用“每 26 个字符切一刀”，于是 `front` → `f` / `ront`、
    `sample words` → `yes you` / `will`。英文一行本来就能放得下更多字，
    真的超长也只在空格处换行；单个词本身超长就整词留着（宁可长一点也不劈词）。
    """
    words = str(text or "").split()
    if not words:
        return []
    chunks: list[str] = []
    current: list[str] = []
    length = 0
    for word in words:
        extra = len(word) + (1 if current else 0)
        if current and length + extra > max_chars:
            chunks.append(" ".join(current))
            current = [word]
            length = len(word)
        else:
            current.append(word)
            length += extra
    if current:
        chunks.append(" ".join(current))
    return chunks


def _split_long(rows, *, max_chars: int = MAX_LINE_CHARS):
    """一行太长就折开（卡片里一行放不下，硬塞会顶到边上）。

    时间是按字数**比例**摊的：whisper.cpp 的 LRC 只有每行起点，没有词级时间，
    折出来的后半句只能估算 —— 但比“一行 40 个字”在整个卡片里横着强。
    中文按字数折；英文按词折、上限更宽（T121，见 `_split_latin`）。
    """
    out: list[tuple[float, str]] = []
    for start, text in rows:
        latin = _is_latin(text)
        limit = MAX_LINE_CHARS_LATIN if latin else max_chars
        if len(text) <= limit:
            out.append((start, text))
            continue
        if latin:
            chunks = _split_latin(text, max_chars=limit)
            step = 0.12                 # 英文：约 0.12 秒一个字母（只用于折出来的后半句）
        else:
            chunks = [text[i: i + max_chars] for i in range(0, len(text), max_chars)]
            step = 0.092                # 中文：约 0.092 秒一个字（2.4 秒 / 26 字）
        elapsed = 0.0
        for chunk in chunks:
            out.append((round(start + elapsed, 2), chunk))
            elapsed += max(1.0, len(chunk) * step)
    return out


def estimate_speech_seconds(text: str) -> float:
    """按歌词字数估这段文字念/唱完要多久（和 `_split_long` 用的是同一套步长）。"""
    value = str(text or "").strip()
    if not value:
        return 0.0
    if _is_latin(value):
        chunks = _split_latin(value)
        step = 0.12
    else:
        chunks = [value[i: i + MAX_LINE_CHARS] for i in range(0, len(value), MAX_LINE_CHARS)]
        step = 0.092
    return sum(max(1.0, len(chunk) * step) for chunk in chunks)


def retime_leading_silence(rows, segment_ends=None):
    """修正「长前奏被算进第一句」的时间轴（T121 续，**T153 起只做兜底**）。

    实测《Song A》：whisper.cpp 给出的第一段是 `[00:00.00]` 起、`23.72` 结束，
    但真正开口要晚得多；`.lrc` 只有起点，于是第一句从 0 秒就亮着，前奏还没放完
    第一段已经唱完，而第三句（25.58）又完全对得上。stderr 里每段的**结束时间**
    是准的 —— 用「结束时间 − 这段文字估算时长」就能把第一段放回它真正开始的
    位置，再交给 `filter_lines()` 按比例折行。

    **正常路径不再用这个估算（T153）**：`-ojf` JSON 里的 token 起点就是实际
    发音时间；按字数估时长会把慢歌整句唱 5 秒的情况算成 1 秒，首句被推到
    5.36 秒（《歌曲B》实测）。这里只在旧组件 / JSON 文件缺失时兜底。

    `segment_ends` 是 `{起点秒: 结束秒}`（`_pump()` 从 stderr 收集）。没有结束
    时间时原样返回，**绝不靠下一句瞎猜**：下一句可能隔着一整段间奏。
    """
    if not rows or not isinstance(segment_ends, dict) or not segment_ends:
        return rows
    try:
        start = float(rows[0][0])
    except (TypeError, ValueError, IndexError):
        return rows
    if start > 0.75:
        return rows
    end = None
    best_gap = 1.0
    for key, value in segment_ends.items():
        try:
            gap = abs(float(key) - start)
            finish = float(value)
        except (TypeError, ValueError):
            continue
        if gap <= best_gap and finish > start:
            best_gap = gap
            end = finish
    if end is None:
        return rows
    first_text = str(rows[0][1] or "")
    estimate = estimate_speech_seconds(first_text)
    if estimate <= 0:
        return rows
    new_start = max(0.0, float(end) - estimate)
    if new_start - start < MIN_INTRO_SHIFT:
        return rows
    if len(rows) > 1:
        try:
            next_start = float(rows[1][0])
        except (TypeError, ValueError):
            next_start = 0.0
        if next_start > 0 and new_start >= next_start:
            new_start = max(start, next_start - max(1.0, estimate))
    return [(round(new_start, 2), rows[0][1]), *list(rows[1:])]


def _offset_seconds(value) -> float | None:
    """whisper.cpp JSON 的 `offsets`（毫秒）→ 秒；坏值返回 None。"""
    try:
        return max(0.0, float(value) / 1000.0)
    except (TypeError, ValueError):
        return None


def _first_token_start(segment: dict) -> float | None:
    """一段里第一个**真实** token 的起点（跳过 `[_BEG_]` / `[_TT_...]` 等特殊 token）。"""
    tokens = segment.get("tokens") if isinstance(segment, dict) else None
    for token in tokens or []:
        if not isinstance(token, dict):
            continue
        text = str(token.get("text") or "").strip()
        if not text or text.startswith("[_") or text.startswith("<|"):
            continue
        offsets = token.get("offsets") or {}
        value = offsets.get("from")
        if value is None:
            value = offsets.get("to")
        seconds = _offset_seconds(value)
        if seconds is not None:
            return seconds
    return None


def parse_full_json(text: str):
    """whisper.cpp `-ojf` JSON → `[(第一个真实 token 起点秒, 整段句子)]`。

    段级 `timestamps.from` 经常是 0（第一段包含前奏）或上一段的结束点，并不是
    真正开口的时刻；`tokens[*].offsets.from` 才是模型给出的发音起点。
    这里只取时间，不改句子文本（JSON 的 token 文本可能把汉字拆成半截）。
    坏 JSON / 空内容一律返回空列表，调用方退回 `.lrc` + stderr 兜底。
    """
    try:
        data = json.loads(str(text or ""))
    except (TypeError, ValueError):
        return []
    segments = data.get("transcription") if isinstance(data, dict) else None
    if not isinstance(segments, list):
        return []
    rows: list[tuple[float, str]] = []
    for segment in segments:
        if not isinstance(segment, dict):
            continue
        sentence = str(segment.get("text") or "").strip()
        if not sentence:
            continue
        offsets = segment.get("offsets") or {}
        segment_start = _offset_seconds(offsets.get("from")) or 0.0
        started = _first_token_start(segment)
        rows.append((round(segment_start if started is None else started, 2), sentence))
    return rows


def _is_role_token(token: str) -> bool:
    """这个独立片段是不是**完全由职务词组成**（`作词` / `作词作曲` / `詞曲`）。"""
    value = str(token or "").strip()
    if not value:
        return False
    while value:
        match = _CREDIT_ROLE_EXACT.match(value)
        if not match or not match.group(0):
            return False
        value = value[match.end():]
    return True


def _looks_like_credit_line(line: str) -> bool:
    """整行像片头 / 片尾字幕条，而不是一句歌词（T118 续）。

    只处理**没有冒号**的形态，例如实测过的「作词作曲 人物A」、
    「人物O 詞曲 人物A」、「吉他 人物C」。判据故意收得很窄：

    * 一段独立片段必须**整个**是职务词（`作曲家的眼泪` 整段不是，保留）；
    * 整行很短、没有歌词标点，并且至少两段（或本身是一个 4 字以上的职务串）；
    * 单字片段只认整段（`她 的 吉他` 才两段以上，不会因为一个「曲」字误伤长句）。
    """
    value = str(line or "").strip()
    if not value or _LYRIC_PUNCTUATION.search(value) or len(value) > 30:
        return False
    tokens = [part for part in _CREDIT_TOKEN_SPLIT.split(value) if part]
    if not tokens:
        return False
    roles = [token for token in tokens if _is_role_token(token)]
    if not roles:
        return False
    if len(tokens) == 1:
        # 只有一段时必须是足够长的职务串（`作词作曲` / `制作公司`）；
        # 单独一个「吉他」「曲」可能真是歌词，不动它。
        return len(tokens[0]) >= 4
    # 多段：第一段是职务词（后面跟名字），或中间夹着职务词且其余都是短名字。
    if _is_role_token(tokens[0]):
        return True
    return len(tokens) <= 4 and all(len(token) <= 6 for token in tokens)


def _is_credit(start: float, line: str) -> bool:
    """这一行是不是"训练数据里的字幕"而不是歌词（T118 / T118 续）。

    五类：① 硬字幕幻觉（`HALLUCINATION_HARD`）；② 推广 / 字幕残留在短句里
    （`HALLUCINATION_PROMO`）；③ `职务:人名`（`CREDIT_COLON`）；④ 没有冒号的
    「职务 人名」字幕条（`_looks_like_credit_line`）；⑤ 开头 10 秒内的
    「标题 - 艺人」。第 ①② 类只按形态丢，**不再因为歌词里出现「作词 / 演唱 /
    专辑 / 翻译」就整行删掉**（T118 续）。
    """
    if HALLUCINATION_HARD.search(line):
        return True
    if HALLUCINATION_PROMO.search(line) and len(line) <= 30 and not _LYRIC_PUNCTUATION.search(line):
        return True
    if CREDIT_COLON.match(line):
        return True
    if _looks_like_credit_line(line):
        return True
    return float(start) <= TITLE_LINE_SECONDS and " - " in line and len(line) <= 24


def filter_lines(rows):
    """丢掉幻觉 / 虚词 / 死循环，再把过长的句子折开。

    * **字幕幻觉**（`_is_credit`）：whisper.cpp 在没人唱的地方会编出
      「中文字幕志愿者」「优优独播剧场」「制作人:张三」这类训练数据里的台词；
    * **整行虚词**（`is_noise_text`）：长音上吐「的 / 的都的」；
    * **死循环**：同一句连续出现超过 `LOOP_REPEAT_MAX` 次（`-mc 0` 之后基本不会再
      出现，但模型偶尔仍会卡住，留个闸门比让用户看到 50 行同一个句子强）。
    """
    out: list[tuple[float, str]] = []
    previous, run = "", 0
    for start, text in rows or []:
        line = clean_line(text)
        if not line:
            continue
        if _is_credit(start, line):
            continue
        if is_noise_text(line):
            continue
        if line == previous:
            run += 1
            if run > LOOP_REPEAT_MAX:
                continue
        else:
            previous, run = line, 1
        out.append((round(float(start), 2), line))
    return _split_long(out)


def needs_prefix_retry(raw_rows, lines, *, window: float = PREFIX_WINDOW_SECONDS) -> bool:
    """开头这一窗要不要单独重跑一遍（防「片头幻觉把真歌词带过去」）。

    实测《歌曲E》整曲 218 秒跑完时，whisper.cpp 前 30 秒只编了 19 秒
    「作词 / 制作公司」字幕，后面 17~30 秒真正的歌词一句都没有，第一条结果直接从
    30.00 秒开始；跳过前 10 秒、把 10~40 秒单独喂一遍就找回了 16/18/20/26/28 秒的句子。

    触发条件必须**窄**：开头 30 秒里一句保留下来的歌词都没有，但模型确实在这 30 秒里
    输出过东西（那些东西被 `_is_credit()` / `is_noise_text()` 丢掉了）。长前奏的纯音乐
    既没有歌词也没有幻觉 → 不重跑，别让每首歌都白多跑一遍。
    """
    try:
        if not raw_rows:
            return False
        for start, _text in lines or []:
            if float(start) < float(window):
                return False
        return any(float(start) < float(window) for start, _text in raw_rows)
    except (TypeError, ValueError):
        return False


def merge_prefix_rows(main_rows, prefix_rows):
    """把「单独重跑开头」听出来的几句拼回主结果（只补主结果第一条之前的）。

    主结果从 30.00 秒开始时，开头重跑给出的 16/18/20/26/28 秒都排在它前面；
    30.00 秒之后一律以整曲那一遍为准 —— 那一段本来就没丢，混进来只会重复。
    同一时间点 + 同一句去重（测试里的假进程两次返回同一份 `.lrc` 时保持幂等）。
    边界那句也要看一眼：开头重跑给出 28.68「开头示例歌词」，主结果在 30.00 又给一次
    「示例歌词」—— 同一句的两种听法挨在一起，保留开头那句（时间更准、内容更全）。
    """
    main = [(float(t), str(s)) for t, s in (main_rows or [])]
    prefix = [(float(t), str(s)) for t, s in (prefix_rows or [])]
    if not prefix:
        return main
    first = min((t for t, _ in main), default=float("inf"))
    added = [(t, s) for t, s in prefix if t < first - 0.01]
    if not added:
        return main
    if main:
        last_t, last_s = max(added, key=lambda item: item[0])
        first_t, first_s = main[0]
        a, b = last_s.strip(), first_s.strip()
        overlap = bool(a and b) and (a == b or (len(a) >= 2 and a in b) or (len(b) >= 2 and b in a))
        if overlap and 0.0 <= first_t - last_t <= 2.5:
            main = main[1:]
    merged: list[tuple[float, str]] = []
    seen: set[tuple[float, str]] = set()
    for t, s in sorted([*added, *main], key=lambda item: item[0]):
        key = (round(t, 2), s)
        if key in seen:
            continue
        seen.add(key)
        merged.append((t, s))
    return merged


def segments_to_lyrics(segments, *, source: str = "generated") -> lrc.Lyrics:
    """`[(起点, 句子)]` → `lyrics.Lyrics`（带时间轴，能直接交给 `to_lrc()`）。"""
    lines = [
        lrc.LyricLine(float(t), str(s).strip()) for t, s in (segments or []) if str(s).strip()
    ]
    lines.sort(key=lambda line: line.time)
    return lrc.Lyrics(lines=lines, timed=bool(lines), source=source)


def _repeat_key(text: str) -> str:
    """比较重复行时忽略大小写与标点（中文 / 外文都适用）。"""
    return re.sub(r"[\W_]+", " ", str(text or "").lower()).strip()


def looks_like_hallucination(segments, *, duration: float = 0.0) -> bool:
    """整段结果像不像 Whisper 在没人唱的地方编出来的字幕（T158）。

    只回答"内容像不像幻觉"，**不**判断是不是纯音乐 —— 调用方还要看 `voice_ratio()`。
    三类证据（命中任意一条即可）：
    * 每一行都是多语言片尾套话（`HALLUCINATION_BOILERPLATE`）；
    * 重复行占比 ≥ 一半（非语音段上 Whisper 常每 30 秒吐同一句）；
    * 60 秒以上的曲目只剩**同一句**（`Zither Harp` / 重复的 `盗音:…` 这种单行结果）。
    """
    rows = [(float(t), clean_line(s)) for t, s in (segments or [])]
    rows = [(t, s) for t, s in rows if s]
    if not rows:
        return False
    if all(HALLUCINATION_BOILERPLATE.match(s) for _t, s in rows):
        return True
    keys = [_repeat_key(s) for _t, s in rows]
    total = len(rows)
    unique = set(keys)
    if total >= 3 and (total - len(unique)) / float(total) >= HALLUCINATION_REPEAT_RATIO:
        return True
    if float(duration or 0.0) >= 60.0 and len(unique) <= 1:
        return True
    return False


def looks_instrumental(segments, ratio: float, *, duration: float = 0.0) -> bool:
    """两个证据都指向"没人唱"才认定为纯音乐（T114 / T158）。

    ① 语音频段能量不像人声（`ratio < VOICE_MIN_RATIO`，没通过就一律不算）；
    ② 识别结果为空，**或者**整段结果只是典型幻觉 / 重复的低信息字幕（T158）。
    只有 ① 不够：真人声也可能因为伴奏 / 录音质量拿到低 `voice_ratio()`（测试曲
    `Sample_Song_01_CH` 只有 0.04），它的歌词是几十行不重复的真句子，不能误判成纯音乐。
    """
    if float(ratio) >= VOICE_MIN_RATIO:
        return False
    if not segments:
        return True
    return looks_like_hallucination(segments, duration=duration)


# ---------------------------------------------------------------- 跑 whisper.cpp
def _write_wav(mono16, path: str) -> None:
    """16 kHz 单声道 int16 → WAV（whisper.cpp 只认文件，喂不了内存里的 PCM）。"""
    data = np.asarray(mono16)
    if data.ndim > 1:
        data = data.mean(axis=1)
    pcm = np.clip(data, -32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(SAMPLE_RATE)
        fh.writeframes(pcm.tobytes())


def _stop(proc) -> None:
    """叫停子进程：先 terminate，赖着不走再 kill（不变量 26 的精神）。"""
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:                    # noqa: BLE001 - 已经退出 / 平台差异
        try:
            proc.kill()
        except Exception:                # noqa: BLE001
            pass



def _whisper_args(exe: str, model: str, wav: str, base: str, *, language: str,
                  thread_count: int | None, prompt: str) -> list[str]:
    """拼一次 whisper.cpp 的命令行（整曲与「开头重跑」共用同一套硬参数）。"""
    args = [
        exe,
        "-m", model,
        "-f", wav,
        "-l", str(language or LANGUAGE),
        "-t", str(int(thread_count) if thread_count else threads()),
        "-mc", "0",                    # 不带上下文：否则间奏里会死循环重复一句
        "-of", base,
        "-olrc",
        "-ojf",                        # token 级时间戳：每句按真实发音起点对齐（T153）
    ]
    # 初始提示词（歌名 / 演唱者）：不是万能药，但能让模型少编几句片头字幕（T120）。
    if prompt:
        args.extend(["--prompt", str(prompt)])
    return args


def transcribe(mono16, *, progress=None, cancel=None, on_line=None, language: str | None = None,
               prompt: str = "", thread_count: int | None = None, device: str = "cpu"):
    """把整首歌跑一遍 whisper.cpp；返回 `([(起点, 句子)], 错误串)`。

    * `progress(percent)`：按**已经听出来的那句的起点**换算（比解析进度条稳）；
    * `on_line(start, text)`：每听出一句就叫一次，界面据此"边听边出词"；
    * `cancel()`：为真就杀掉子进程、返回 `"cancelled"`（不写文件、不算失败）；
    * `device`：`"cpu"`（默认，CPU 版运行时）/ `"gpu"`（CUDA 版运行时；靠
      `extras\\whisper-cuda` 里自带的 cublas / cudart，不要求另装 CUDA Toolkit）。

    错误一律以字符串返回（组件没装 / 进程挂了 / 被取消）：线程层不用包一层 try
    就能区分"没听出来"和"跑挂了"（不变量 26）。
    """
    if cancel is not None and cancel():
        return [], "cancelled"
    use_gpu = str(device or "").strip().lower() == "gpu"
    if use_gpu:
        if not ready("gpu"):
            return [], "GPU 识别组件还没装好（重新打开一次「开启歌词功能」会自动补下）"
        exe = downloader.exe_path("gpu")
    else:
        if not ready():
            return [], "识别组件还没装好（重新打开一次「开启歌词功能」会自动补下）"
        exe = downloader.exe_path()
    model = downloader.model_path()
    if not (os.path.isfile(exe) and os.path.isfile(model)):
        return [], "识别组件还没装好（找不到 whisper-cli.exe 或模型文件）"

    audio = np.asarray(mono16)
    duration = max(0.001, len(audio) / float(SAMPLE_RATE))
    folder = tempfile.mkdtemp(prefix="symmix-asr-")

    def _run(part, wav_path: str, base_path: str, seconds: float, *, prog, stream,
             raw_sink: list, finish_progress: bool):
        args = _whisper_args(
            exe, model, wav_path, base_path,
            language=str(language or LANGUAGE),
            thread_count=thread_count,
            prompt=prompt,
        )
        try:
            _write_wav(part, wav_path)
            try:
                proc = subprocess.Popen(
                    args,
                    cwd=downloader.pkgs_dir(),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                    creationflags=_EXE_FLAGS if os.name == "nt" else 0,
                )
            except OSError as exc:
                return [], f"识别组件启动失败：{exc}"
            return _pump(
                proc, base_path, seconds, prog, cancel, stream,
                raw_sink=raw_sink, finish_progress=finish_progress,
            )
        except Exception as exc:                 # noqa: BLE001 - 子进程 / 文件系统
            return [], f"识别过程中出错：{exc}"

    try:
        raw_rows: list[tuple[float, str]] = []
        rows, error = _run(
            audio, os.path.join(folder, "audio.wav"), os.path.join(folder, "asr"),
            duration, prog=progress, stream=on_line, raw_sink=raw_rows,
            finish_progress=False,
        )
        if error:
            return rows, error
        # 第一窗只吐片头幻觉 / 虚词、真歌词整段被跳过时，把开头单独重听一遍再拼回去。
        # 跳过前 10 秒再听 10~40 秒：那 10 秒长前奏最容易诱出「作词 / 制作公司」幻觉。
        if needs_prefix_retry(raw_rows, rows):
            start_at = min(len(audio), int(PREFIX_RETRY_SKIP_SECONDS * SAMPLE_RATE))
            end_at = min(len(audio), int(PREFIX_RETRY_SECONDS * SAMPLE_RATE))
            if end_at > start_at:
                prefix_raw: list[tuple[float, str]] = []
                prefix_rows, prefix_error = _run(
                    audio[start_at:end_at],
                    os.path.join(folder, "prefix.wav"),
                    os.path.join(folder, "prefix"),
                    max(0.001, (end_at - start_at) / float(SAMPLE_RATE)),
                    prog=None, stream=None, raw_sink=prefix_raw,
                    finish_progress=False,
                )
                if prefix_error == "cancelled":
                    return [], "cancelled"
                if not prefix_error:
                    offset = start_at / float(SAMPLE_RATE)
                    shifted = [(round(float(t) + offset, 2), s) for t, s in prefix_rows]
                    rows = merge_prefix_rows(rows, shifted)
        if progress is not None:
            progress(100)
        return rows, ""
    finally:
        shutil.rmtree(folder, ignore_errors=True)



def _pump(proc, base: str, duration: float, progress, cancel, on_line, *,
          raw_sink: list | None = None, finish_progress: bool = True):
    """读 `whisper-cli.exe` 的输出：边出词边回调，最后以它写的 `.lrc` 为准。

    为什么要线程：`for raw in proc.stdout` 是**阻塞**的，用户点取消时如果不杀进程，
    这一行永远不返回（关窗口时就是"卡住不动"）。所以另起一条只干一件事的小线程，
    每 0.2 秒问一次 `cancel()`，为真就 terminate —— 管道随进程一起结束，读循环自然退出。

    `raw_sink` 收集过滤前的原始行（`needs_prefix_retry()` 要据此判断第一窗是不是
    只吐了片头幻觉）；`finish_progress=False` 时不在这一遍末尾报 100（后面可能还要
    单独重跑开头，真正的 100 由 `transcribe()` 在全部结束后再报）。
    """
    stopped = {"flag": ""}
    tick = threading.Event()
    last_output = [time.monotonic()]

    def _watch() -> None:
        while proc.poll() is None:
            if cancel is not None and cancel():
                stopped["flag"] = "cancelled"
                _stop(proc)
                return
            # 兜底上限（T131 之前这个常量定义了却没人用）：whisper.cpp 卡死时
            # 既没有输出也不退出，不设限就会一直占着识别槽位。只有**持续没有
            # 任何输出**这么久才停，正常在跑的长歌（进度行一直在刷）不会被误杀。
            if time.monotonic() - last_output[0] > max(0.05, float(MAX_STALL_SECONDS)):
                stopped["flag"] = "stalled"
                _stop(proc)
                return
            tick.wait(0.2)

    threading.Thread(target=_watch, daemon=True).start()

    streamed = 0
    tail: list[str] = []
    segment_ends: dict[float, float] = {}
    try:
        for raw in proc.stdout or []:
            line = (raw or "").rstrip()
            if not line:
                continue
            last_output[0] = time.monotonic()
            tail.append(line)
            if len(tail) > 12:
                tail.pop(0)
            match = _SEGMENT.match(line)
            if match:
                start = (
                    int(match.group(1)) * 3600
                    + int(match.group(2)) * 60
                    + float(match.group(3))
                )
                finish = (
                    int(match.group(4)) * 3600
                    + int(match.group(5)) * 60
                    + float(match.group(6))
                )
                segment_ends[round(start, 2)] = finish
                text = clean_line(match.group(7) or "")
                if text and on_line is not None:
                    on_line(round(start, 2), text)
                if progress is not None:
                    progress(min(99, int(start * 100 / duration)))
                streamed += 1
                continue
            hit = _PROGRESS.search(line)
            if hit and progress is not None:
                progress(min(99, int(hit.group(1))))
    finally:
        try:
            proc.wait(timeout=20)
        except Exception:                    # noqa: BLE001
            _stop(proc)
        tick.set()

    if stopped["flag"] == "cancelled":
        return [], "cancelled"
    if stopped["flag"] == "stalled":
        return [], (
            f"识别超时：whisper.cpp 超过 {int(MAX_STALL_SECONDS)} 秒没有任何输出，"
            "已停止（可以换一首或稍后再试）"
        )

    rows: list[tuple[float, str]] = []
    target = base + ".lrc"
    if os.path.isfile(target):
        try:
            with open(target, encoding="utf-8", errors="replace") as fh:
                rows = parse_lrc(fh.read())
        except OSError:
            rows = []
    # T153：优先用 `-ojf` JSON 里每段第一个真实 token 的起点。第 2 句起也常比
    # `.lrc` 的段起点早 0.5~0.7 秒；首句更不能用“字数 × 0.092”反推（慢歌一句唱
    # 5 秒会被算成 1 秒，整句被推到 5.36 秒——用户实测《歌曲B》）。
    token_rows: list[tuple[float, str]] = []
    json_target = base + ".json"
    if os.path.isfile(json_target):
        try:
            with open(json_target, encoding="utf-8", errors="replace") as fh:
                token_rows = parse_full_json(fh.read())
        except OSError:
            token_rows = []
    if token_rows:
        rows = token_rows
    if not rows and not streamed and proc.returncode not in (0, None):
        detail = next((t for t in reversed(tail) if t.strip()), "")
        return [], f"识别进程异常退出（{proc.returncode}）{('：' + detail) if detail else ''}"
    if raw_sink is not None:
        raw_sink.extend(rows)
    if progress is not None and finish_progress:
        progress(100)
    if token_rows:
        return filter_lines(rows), ""
    return filter_lines(retime_leading_silence(rows, segment_ends)), ""
