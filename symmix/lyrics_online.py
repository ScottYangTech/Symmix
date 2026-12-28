"""联网歌词：只查 LRCLIB 的公开 HTTPS API，且由用户主动触发。

这一层**纯领域逻辑**（不 import Qt、不读配置、不拼中文句子、不碰网络以外的状态）：

* 只走 **HTTPS**，固定超时与响应大小上限，带可识别的 `User-Agent`；
* **只查 LRCLIB 一家**（`https://lrclib.net/api/search`），不再访问任何网页接口；
* 请求里永远只有元数据（标题 / 艺术家 / 时长），**绝不发送音频**；
* 请求之间至少间隔 `MIN_REQUEST_INTERVAL` 秒（LRCLIB 对已识别客户端约 90 次/分钟），
  429 / 503 会按 `Retry-After` 有限重试，避免把公共实例打成限流；
* 评分 = 标题 + 艺术家 + 时长；低 confidence 只当候选，不覆盖本地结果；
* 时间轴：同歌手且元数据强匹配时，在线时间轴用本地 ASR 锚点算一个**全局偏移**校准；
  翻唱 / 艺术家不符 / 时间轴对不上时，绝不复用原唱时间轴，改为按本机识别锚点重建；
* 纯文本：按行/字与 ASR 锚点对齐后重建时间轴；没有锚点又不够强时不覆盖本地结果。

**联网是完全手动的**：开启歌词功能只做本地收录与本机识别；只有用户在
「重新生成」里明确选择「在线查找歌词（LRCLIB）」时才调用这里。无头环境
（自动化测试）一律不发起请求（见主窗口调用点）。

**T163 两轮查询 + 文件名元数据修复**（用户实测《歌曲甲》：本机标签歌手 `歌甲`，在线
记录写成 `歌乙`，按「歌名 + 歌手」查到带时间轴的那一版只有纯文本，自动流程只能退回
2~3 分钟的本机识别）。规则全部集中在这里，调用方只传原始元数据：

1. **元数据组装**（`metadata_hypotheses()`）：标签歌名 + 歌手齐全就原样用；缺一项时由
   文件名补（先剥 `(Live)` / `（伴奏）` / `[HQ]` 这类后缀；分隔符 `- – — _ | · ~`；
   纯中文才按空格拆，中英混写只在「中文块 ↔ 英文块」交界处拆，纯英文不拆）。把文件名
   拆出来的词**与原标签字段相同 / 互相包含时不能拿来填缺的那一项**（防止把「歌甲 - 歌曲甲」
   整个当歌手名再查一遍）。多歌手用 `、` 连起来交给 `query_variants()`（整串 → 空格 → 逐个，
   拿到像样结果就停）。文件名只有一个词（认不出歌手）→ 只用歌名 + 时长查。
2. **第一轮**：按每个 `(歌名, 歌手)` 假设查；**带时间轴 + 歌名吻合 + 时长差 ≤
   `DURATION_MATCH_TOLERANCE` + 歌手 ≥ `STRICT_ARTIST_MIN`** 立即采用，不再发任何请求。
   本轮里任何 `meta_score ≥ MEDIUM_CONFIDENCE` 的候选都作为**参照文本**（实际在线歌词）。
3. **第二轮**（第一轮没采用才发）：只用歌名查（不带歌手）。有参照文本 → 候选歌词文本与
   参照文本相似度 ≥ `TEXT_MATCH_MIN` 即采用它的时间轴（`note.kind="text_match"`）；没有
   参照文本 → 歌手相似度 ≥ `ALIAS_ARTIST_MIN` **且**「候选专辑名含本机 ≥2 字的歌手名，或
   双方专辑名相似」二者之一（`album_corroborates()`，`note.kind="alias_artist"`）。这样被
   采用的候选打 `alias_adopted=True`：不再要求 `meta_score ≥ STRONG_CONFIDENCE`（歌名写法
   错一个字的元数据分永远到不了 0.78，用户却正是要这一份）。
4. **本机识别门槛**（`merge_with_asr()`）：歌手没有严格匹配（也不是别名采用）时，在线文本
   与本机识别文本相似度必须 ≥ `ASR_TEXT_MIN_SIM` 才保留在线文本，否则不覆盖本机结果。
5. **比对前统一字形**（`_cmp_text()`）：标题 / 歌词 / 识别文本比对都先过 `zhconv.to_simplified`
   再归一化，简繁混写不会把同一句判成不同句；落盘仍是原样字形，不改写用户文件。

**T164 纯英文文件名也拆连字符 → T167 只认一个边界（文件名叫 `歌手-歌名`、标签又不齐时）**：T163 的纯英文分支
只认「两侧带空格的连接符」，萨克斯 / 小提琴 / 吉他这类曲库里的 `Artist A-Title A`、
`Artist D_Artist G-Title F` 全都退回「整串文件名 = 歌名」。规则按字形分两支、共用
同一条流水线（`filename_token_lists()`）：

1. **公共预处理**：剥末尾括注 `(Live)` / `（伴奏）` / `[HQ]` → 剥没闭合的半截括号
   `Song (Live` → 剥去重后缀 `Title E-1` → 剥开头曲目编号（`[126]` `(126)` `126.` `126、`
   `126)`、**新加** `401 - ` 与零填充的 `01示例曲目`）→ 剥 T162 的「专辑名 + 编号 + 分隔符」。
2. **纯中文**：沿用 T163 规则（`- – — _ | · ~` 全当分隔符，第一个拆开、其余并到右边）。
3. **纯英文**：边界按可信度挑一个，不再同时试好几个——
   ① 两侧带空格的连接符 / `| · ~` 最可信（`Artist W - Title T`、`Band-T - Title Q`）：
   只按它拆一次，**不再拿连字符当边界**（否则 `Band-T` 里的连字符会被当成边界，拆出
   `Band` / `T - Title Q`），也**不再补「整串当歌名」**（会多出一条 `(整串, "")` 的
   废假设）；② 没有带空格的分隔符时用连字符的**最后一个**（`Artist O-P-Title K`、
   `Artist Q-777_Artist R-Title L`、`Artist X-Y-Title U`、`Artist O-P-Title K` 的正确
   边界都在最后一个，前面的连字符属于歌手名；旧规则把**第一个**也放进来且排在前面，
   结果是优先级最高的候选恰好是错的那个）；连续的一串连字符（`--`）不算边界，它是标题的
   一部分（`Title--O`）；③ 连字符一个都没有时用第一个 `_`
   （`Artist N_Piano Sonata…`）。`_` 出现在边界左侧表示多个歌手（`Artist D、Artist G`，
   交给 `query_variants()`）；纯英文永远不按空格拆。整串只有一个连字符且没有任何空白
   （`Self-Control` / `Alpha-Beta`）时两种解释都留：整串当歌名优先，再试左右互换。
   只认出一个连字符边界时把整串补在最后当「只有歌名」的兜底（`Self-induced Split`）；
   一个边界都认不出时整串就是唯一的 token。
4. **泛称歌手**：`Various Artists` / `Classical Artists` / `群星` 这类写法不是具体歌手，
   当「没有歌手」处理（留空），不再拿它去查。
5. **标签其实只是把文件名劈成两半**（`_online_meta()` 对 `示例歌名 - 示例艺术家` 会劈出
   歌手 `示例歌名`、歌名 `示例艺术家`）：这种情况把标签这一种顺序放前面，再把文件名推导的
   另一种顺序补在后面，两个方向都查得到（最多仍是 `FILENAME_HYPOTHESIS_MAX` 条）。

**T165 没有歌手标签的文件也要能采用 / 繁体歌名也要查得到 / 合格候选挑时长最接近的一档**：
用户实测《示例歌名丑.mp3》（标签只有歌名、没有歌手）：LRCLIB 明明返回了 12 条带时间轴记录，
自动流程却还是掉进几分钟的本机识别；《示例歌名丑.mp3》（繁体文件名）更是一条都查不到。规则：

1. **本机没有歌手标签时，第一轮采用只看「带时间轴 + 歌名吻合 + 时长吻合」**：
   只有**所有**元数据假设都没有歌手（`artist_unknown`）才放宽，一旦标签或文件名能给出歌手，
   仍然要求歌手 ≥ `STRICT_ARTIST_MIN` + `artist_ok`（不能因为少数歌名相同的歌就乱采用）。
   这样被采用的候选打 `title_only=True`，与 `alias_adopted` 一样不受
   `meta_score ≥ STRONG_CONFIDENCE` / 歌手匹配门槛限制（`adopt_timed_candidate()` /
   `merge_with_asr()` / `best_candidate()` 都认这两个标记）。
2. **在全部满足采用条件的候选里挑「时长最接近本机时长」的一档**（`_pick_closest_duration()`）：
   第一轮、第二轮的采用不再“谁先返回用谁”，而是把同一轮里所有合格候选放一起，
   先比 `|本机时长 - 候选时长|`，时长差相同再比元数据分 / 行数（第二轮文本一致优先）。
3. **繁体 / 简体歌名都试着查**（`is_chinese_meta()` / `title_script_variants()` /
   `script_query_variants()`）：含汉字且不含假名 / 谚文的歌名（与歌手名）按
   **简体 → 繁体 → 原样** 生成查询变体，按查询字符串去重，`query_variants()` 语义不变；
   第一轮某个变体拿到合格候选就停（简体查得到就不再查繁体），第二轮只查歌名的
   标题变体同理。查询只用来看，**不改写本机元数据、也不改写落盘歌词的字形**。

**T166 中文三段文件名取最后一段当歌名 / 联网结果只有一句纯音乐声明 / 去掉来源行的「本地生成」提示**：
三个都是用户实测出来的：

1. **中文文件名三段以上**（`人物G-专辑A09-示例歌名壬.mp3`，标签标题就是文件名本身）：T163 的
   中文分支把「第一段当歌手、其余并成一段」当歌名（`专辑A09 示例歌名壬`），LRCLIB 一条都查不到。
   现在 `_chinese_token_lists()` 对三段以上**先给 `[第一段, 最后一段]`**（第一段当歌手、
   最后一段当歌名，按「歌手 - 专辑+编号 - 歌名」这种曲库写法），再保留旧的合并兜底。
2. **纯音乐声明也是结论**（`Composer A_Sample Piece … .mp3`）：LRCLIB 对纯音乐曲目的 `plainLyrics`
   就是 `This track is instrumental`。它不是歌词，但也不是「没找到」：候选内容命中
   `lyrics.is_instrumental_placeholder()` + 歌名吻合 `TITLE_MATCH_MIN` + 时长差 ≤
   `INSTRUMENTAL_DURATION_TOLERANCE`（比同版歌词的 2.5 秒宽松：钢琴曲不同演奏的时长本来
   就会差几秒，而且这里没有歌词文本可输错）时，候选打 `instrumental=True`、`note={"kind":
   "instrumental"}`、分数抬到 `STRONG_CONFIDENCE`，主窗口直接记成
   `state=instrumental`、**不再跑本机识别**（纯音乐上 Whisper 会编出整屏幻觉歌词）。
   只有「第一轮 / 第二轮都没采用到真正的歌词」时才走这一步 —— 有带时间轴歌词的候选永远优先；
   自动判定仍不覆盖用户手改过的歌词。`_is_preferred()`（采用为歌词的、或标记为纯音乐的）
   在 `best_candidate()` 与收尾排序里都排第一。
3. **来源行 / 状态行不再附加「如不满意可点「重新生成」→「本地生成」」**：那一截只是提示，
   用户看着像「哪里冒出来的一句」，而且面板一长就被省略成半截（T165 已把全部说明写清楚）。

**T169 叠了多层副本后缀的文件名要剥干净（` - 副本` / ` - Copy` × N）**：

用户实测 `SampleArtist_Sample Piece in A-flat major, No. 1 - 副本 - 副本 - 副本 - 副本.mp3` 与
`123456_Sample Piece in A-flat major, No. 1 - 副本 × 5.mp3`（标签标题就是整个文件名、没有歌手）：
`_online_meta()` 按第一个 ` - ` 把叠出的副本后缀劈成了「标题」，拿 `副本 - 副本…` 去查
LRCLIB 一条也搜不到，只能退回整首本机识别。规则：

1. `strip_filename_suffixes()` 循环剥掉**全部**复制标记（`副本` / `拷贝` / `拷貝` / `Copy`，
   可带 `(2)` 编号与夹在中间的半截扩展名 `… - Copy.mp3 - 副本`）；真歌名里的 `副本之歌` /
   `Hard Copy` 不动；
2. 开头曲目编号顺带认 `123456_歌名` 这种「6 位数字 + 下划线 + 无空格」写法；
3. 纯英文文件名里「连字符后面紧跟小写字母」的是词内连字符（`A-flat` / `F-sharp`），不当边界：
   `Composer A_Sample Piece in A-flat major…` 落到下划线边界，`Sample Piece in A-flat major…` 保持整串；
4. `metadata_hypotheses()` 认出「标题只剩副本标记、歌手就是去掉副本后的整段文件名」
   （`_is_copy_marker_text()` + `_tag_is_filename_split()`）时整组假标签丢掉，按没有标签处理，
   由文件名推导（会剥掉全部副本标记再拆）。剥干净后 LRCLIB 能查到 `Performer A` 那条
   `instrumental: true` 记录（T166 规则），直接记成纯音乐、不再跑本机识别。

**T174 「纯音乐」声明与核实结论分开（源站只算声明）/ T175 主窗口本地抽样复核**：

用户实测《示例歌名辛》（示例艺术家，FLAC，239 秒）：LRCLIB 返回一条同名但本来是别的艺术家
（282 秒）的 `instrumental: true` 记录，播放器直接把它记成纯音乐、不再识别歌词。
根因是 `_fetch_lrclib()` 拿到 `instrumental: true` 就把候选标成 `instrumental=True`，
而 T166 的「歌名吻合 + 时长差 ≤ 5 秒」门槛只负责把合格的那条再标一遍，
**从不清掉没通过门槛的候选身上的 true**；`_is_preferred()` 又把它排到第一位，
主窗口看到 `cand.instrumental` 就当结论用了（`confidence` 只有 0.547 也照用）。

规则：
1. `OnlineCandidate.instrumental_declared` = **源站声明**（`instrumental: true` /
   `This track is instrumental`），`OnlineCandidate.instrumental` = **已核实结论**。
   `_fetch_lrclib()` 只写 `instrumental_declared=True`；从 `_FETCHERS` 拿回来的候选
   一律当「声明」（`fetch()` 里把 `instrumental=True` 归到 declared），
   只有 `search_candidates()` 的 T166 门槛（歌名吻合 `TITLE_MATCH_MIN` + 时长差
   ≤ `INSTRUMENTAL_DURATION_TOLERANCE` + 第一 / 第二轮都没采用到真歌词）
   才允许把 `instrumental` 置 True（同时补上 `instrumental_declared=True` 标来源）。
2. `_is_preferred()` 只认**已核实**的 `instrumental`（以及已采用的 `alias_adopted` /
   `title_only`）；未通过门槛的声明候选不再排第一，也不会被主窗口当成结论。
3. `adopt_timed_candidate()` / `merge_with_asr()` 对任何「纯音乐声明」候选
   （`_candidate_is_instrumental()` 为真）都直接返回不采用 —— 无论是否已核实，
   声明句本身永远不当歌词写盘。
4. `to_dict()` / `candidate_from_dict()` 两个字段都往返；空文本候选只要有声明
   就仍然合法（不能被「空文本 = 不合法」丢掉）。
5. 主窗口拿到**已核实**的 `instrumental` 后，还要经 T175 的本地抽样复核（见 `asr.py`）
   才能真的记成纯音乐；复核发现人声就丢掉这条联网结论、继续本机识别。

**T176 同文本的重复候选不能「先到先留」**：

用户实测《示例歌名庚》（`人物T - 示例歌名庚.mp3`，标签只有标题、没有歌手，211.55 秒）：
按「歌名 + 歌手」查到 20 条记录，其中 10 条带时间轴的**歌词文本一字不差**（同一份 LRC
被不同专辑 / 压制反复上传），时长从 202 秒到 215 秒不等。`search_candidates()` 结尾按
「来源 + 歌名 + 歌手 + 歌词文本前 120 字」去重，旧写法**先到先留**，留下了列表第一条
（202 秒，离本机差 9.5 秒，过不了 `DURATION_MATCH_TOLERANCE` 2.5 秒的门槛），把后面
真正对得上的 211 秒那条当重复丢掉了。第一轮其实已经用 `_pick_closest_duration()`
挑中了合格候选，但返回给主窗口的列表里没有它，只能退化成「纯文本 + 几分钟本机识别」。
规则：同文本重复时留下**更像本机这一版**的那条（`_dedup_rank()`：已判优先 → 分数 →
带时间轴 → 时长更接近本机 → 行数多），并且已经判为采用（`adopted`）的那一条永远
不许被去重掉。源站返回顺序与本机时长无关，去重不能改变「哪一版才是这首歌」。

**T170 标签标题带末尾括注（`示例歌名癸 (Live)`）时，干净歌名也要查一次**：

用户实测 `示例歌名癸 (Live) - 示例艺术家.flac`（标签标题 `示例歌名癸 (Live)`、歌手 `示例艺术家`）：
`strip_filename_suffixes()` 只在文件名主干的**末尾**剥 `(Live)`，而真实标签标题走的是
`clean_track_title()`——它只剥曲目编号 / 歌手前后缀 / 专辑+编号前缀，**不剥括注**；
`(Live)` 又夹在文件名中间（`示例歌名癸 (Live) - 示例艺术家`），`_stem_halves()` 也查不出假标签。
于是唯一假设就是 `(示例歌名癸 (Live), 示例艺术家)`：LRCLIB 对带 `(Live)` 的标题只返回
纯文本，带时间轴的 11 条全在干净歌名 `示例歌名癸` 下，采用不了只能退回本机识别。
规则：`metadata_hypotheses()` 的 `add()` 在标题带末尾括注时，**原样与剥掉括注的干净歌名**
都加成假设（原样排前面）——`(Live)` / `（伴奏）` / `[HQ]` / 半截括号与副本后缀都走同一个
`strip_filename_suffixes()`；这只是多一条查询假设，不改写本机元数据、也不改写落盘歌词。
"""
from __future__ import annotations

import difflib
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime

from . import PROJECT_URL, __version__, lyrics as lrc, zhconv
from .pinyin_data import PINYIN
from .tags import looks_garbled

SOURCE_LRCLIB = "lrclib"
BUILTIN_SOURCES: tuple[str, ...] = (SOURCE_LRCLIB,)
SOURCE_LABELS = {
    SOURCE_LRCLIB: "LRCLIB",
}
# 设置页把网址写出来：用户看得见我们只查这一家公开 API。
# 只发元数据（歌名 / 艺术家 / 时长），不接收音频。
SOURCE_URLS = {
    SOURCE_LRCLIB: "https://lrclib.net",
}
DEFAULT_SOURCES: tuple[str, ...] = BUILTIN_SOURCES

# 可识别客户端：LRCLIB 文档要求第三方应用带上应用名 / 版本 / 联系方式（项目主页）。
USER_AGENT = (
    f"Symmix/{__version__} ({PROJECT_URL}; local music player; lyrics lookup via LRCLIB)"
)
HTTP_TIMEOUT = 6.0
HTTP_MAX_BYTES = 2_000_000          # 一个 JSON 响应最多读 2 MB（歌词 / 搜索列表够用了）
# LRCLIB 的公开频率指引：已识别客户端约 90 次/分钟。这里按每 0.75 秒最多一次
# （80 次/分钟）串行节流，给搜索 + 重试留一点余量。
MIN_REQUEST_INTERVAL = 0.75
MAX_HTTP_RETRIES = 2                # 429 / 503 最多重试两次
MAX_RETRY_AFTER = 30.0              # Retry-After 再长也不让用户干等超过 30 秒
RETRY_FALLBACK_SECONDS = 5.0
_REQUEST_LOCK = threading.Lock()
_LAST_REQUEST = float("-inf")
MAX_CANDIDATES = 8
CACHE_MAX = 96
CACHE_VERSION = 1

# 分数档位：>= STRONG 自动采用；MEDIUM 以上且能用本地时间轴校准时采用；
# 低于 MEDIUM 只记候选、不覆盖本机结果。
STRONG_CONFIDENCE = 0.78
MEDIUM_CONFIDENCE = 0.55
LOW_CONFIDENCE = 0.35
TIMING_SHIFT_MIN = 1.0               # 小于 1 秒的偏移不动（拟合噪声）
TIMING_OFFSET_MAX = 20.0             # 全局偏移超过 20 秒：不是同一版时间轴
TIMING_MAD_MAX = 5.0                 # 匹配行偏移的中位绝对偏差上限
LINE_MATCH_THRESHOLD = 0.34
ANCHOR_MATCH_THRESHOLD = 0.26
# 带时间轴的候选只要不比最高分低这么多，就优先用它（T131）：纯文本哪怕分数略高，
# 也得再跑一遍本机识别才能配上时间轴；时间轴现成的候选能省掉整首歌的识别。
# 差距超过这个余量（纯文本明显更像这首歌）时才仍按分数取纯文本。
TIMED_PREFERENCE_MARGIN = 0.12
CHARS_PER_SECOND_CJK = 4.0
CHARS_PER_SECOND_LATIN = 12.0

# T163 两轮查询 / 文件名元数据修复的全部阈值（规则见模块文档字符串）。
TITLE_MATCH_MIN = 0.99               # 第一 / 二轮采用：歌名必须吻合到这种程度
DURATION_MATCH_TOLERANCE = 2.5       # 时长差不超过 2.5 秒（超过就算不是同一版）
STRICT_ARTIST_MIN = 0.72             # 第一轮直接采用要求的歌手相似度（与 _artist_similarity 同门槛）
ALIAS_ARTIST_MIN = 0.50              # 第二轮「别名采用」的歌手相似度下限（还要专辑相互印证）
TEXT_MATCH_MIN = 0.90                # 第二轮有参照文本时要求的歌词文本相似度
ASR_TEXT_MIN_SIM = 0.35              # 歌手不严格匹配时，在线文本与本机识别文本的最低相似度
FILENAME_HYPOTHESIS_MAX = 4          # 元数据假设最多列几条（防止请求爆炸）
ALBUM_MATCH_MIN = 0.85               # 双方专辑名相似度下限（别名采用的另一条印证）
# T166：联网结果只有一句纯音乐声明（`This track is instrumental`）时的时长容差。
# 比「同一版歌词」的 2.5 秒宽松：不同演奏 / 压制（钢琴曲尤其多）时长本来就会差几秒，
# 而且这里没有歌词文本可输错 —— 只是把「这首歌是纯音乐」记下来，不写任何歌词。
INSTRUMENTAL_DURATION_TOLERANCE = 5.0

# 归一化与「是不是东亚文字」：汉字之外也保留假名 / 谚文（T164）——只认汉字的话，
# 纯假名 / 纯韩文的歌名会被归一化成空串，连一条假设都生成不出来。
_NORM_BAD = re.compile(r"[^0-9a-z\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]+")
_LATIN = re.compile(r"[A-Za-z]+")
_CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]")
# T165：简体 / 繁体只对「纯汉字（不含假名 / 谚文）」的元数据做查询字形转换，
# 日文汉字与韩文汉字的简繁转换没有意义，反而可能把歌名改坏。
_HAN = re.compile(r"[\u4e00-\u9fff]")
_KANA_HANGUL = re.compile(r"[\u3040-\u30ff\uac00-\ud7af]")
# 曲库里的标题常带「126.」「01 -」这种曲目编号，甚至把艺术家也塞进标题：
# 用户实测 `126.人物F - 歌曲D` 原样发给 LRCLIB 一条都查不到。只剥高置信前缀：
# ①「编号 + 明确标点」、②「已知艺术家 + 连接符」、③ 下方 `_ALBUM_TRACK_PREFIX`
# 的「专辑名 + 曲目编号 + 分隔符」；不碰《2002 年的第一场雪》《7 Demo Song》
# 这类本来就是标题一部分的数字。
# T164 补两种曲库里真实存在的写法：`401 - 歌手 - 歌名`（编号 + 连字符 + 空格，必须有空格，
# 所以 `123-456` 不动）与 `01示例曲目`（零填充编号紧跟汉字，`2002年…` 不以 0 开头所以不动）。
_LEADING_TRACK_NO = re.compile(
    r"^\s*(?:\[\d{1,4}\]|\(\d{1,4}\)|\d{1,4}\s*[.、．)）]"
    r"|\d{1,4}\s*[-–—_]\s+|\d{1,6}\s*_(?!\d)|0\d{1,2}(?=[\u4e00-\u9fff]))\s*"
)
# 另一种常见标签写法：专辑名与曲目编号粘在标题前面，`示例专辑02-测试歌`。
# 只认「专辑名（至少含一个文字，不含空白 / 连字符）+ 紧贴的 1~4 位编号 +
# 分隔符（`-–—_|.、`）+ 真正标题」这一种高置信形状：LRCLIB 的 search 是字面匹配，
# 带着 `示例专辑02-` 来查一条都搜不到（实测有前缀 0 条、剥掉后同歌手带时间轴 14 条）。
_ALBUM_TRACK_PREFIX = re.compile(
    r"^\s*(?=[^\s\-–—_|]*[\u4e00-\u9fffA-Za-z])"
    r"[^\s\-–—_|]{1,24}?"
    r"(?:\[\d{1,4}\]|\(\d{1,4}\)|\d{1,4})"
    r"[-–—_|.、]\s*"
    r"([^\s\-–—_|].*?)\s*$"
)
# 多歌手：元数据里常见「人物P,人物Q,人物R;」「A / B」「A & B」「A feat. B」。
# 只认明确的分隔符；`AC/DC` 这种没有空格的斜杠保持原样，避免把乐队名拆坏。
_ARTIST_SPLIT = re.compile(
    r"[,，、;；]|\s+[/&]\s+|\s+(?:feat\.?|ft\.?|featuring)\s+",
    re.IGNORECASE,
)
# 文件名清理（T163 / T164）：剥末尾的 `(Live)` / `（伴奏）` / `[HQ]` / `【…】` 这类括注后缀、
# 复制 / 截断工具留下的半截括号与 `-1` 去重后缀；再按分隔符拆歌名与歌手。
_FN_SUFFIX = re.compile(r"\s*(?:\([^()]*\)|（[^（）]*）|\[[^\[\]]*\]|【[^【】]*】)\s*$")
# 末尾没闭合的括号（`Title D (Parallel Uni`）：括号从没闭上，不可能是歌名的一部分。
_FN_SUFFIX_OPEN = re.compile(r"\s*[\(（\[【][^()（）\[\]【】]*$")
# 复制去重后缀：`Title E-1` / `Song_2` → `Title E` / `Song`。最多两位数字，
# `Band-182` 这种三位数字（真实歌名 / 乐队名）不会被剥掉。
_FN_COPY_SUFFIX = re.compile(r"\s*[-–—_]\s*\d{1,2}\s*$")
# 复制标记（T169）：资源管理器 / 同步工具叠出的 ` - 副本` / ` - 拷贝` / ` - 拷貝` / ` - Copy`
# （可带 `(2)` 编号、可能叠好几层、中间还可能夹着半截扩展名 —— `… - Copy.mp3 - 副本 - 副本`）。
# 中文标记允许空格或连字符分隔（`歌曲 副本` / `歌曲 - 副本`）；英文 `Copy` 必须带 `-` / `_`
# 分隔符（避免把 `Hard Copy` 这种真正的歌名当成副本后缀）。`strip_filename_suffixes()` 循环剥到没有为止。
_FN_COPY_MARK = re.compile(
    r"(?:\s*[-–—_]\s*|\s+)(?:副本|拷贝|拷貝)"
    r"(?:\s*[\(（]\d{1,2}[\)）])?(?:\s*\.[A-Za-z0-9]{2,5})?\s*$"
    r"|\s*[-–—_]\s*copy"
    r"(?:\s*[\(（]\d{1,2}[\)）])?(?:\s*\.[A-Za-z0-9]{2,5})?\s*$",
    re.IGNORECASE,
)
# 整串是不是只剩复制标记（`副本 - 副本 - 副本` / `Copy - Copy.mp3`，T169）：去掉复制词、
# 半截扩展名和分隔符后什么都不剩才算，`副本之歌` / `Hard Copy` 这种真歌名不算。
_COPY_WORD_RE = re.compile(r"(?:副本|拷贝|拷貝|copy)", re.IGNORECASE)
_COPY_EXT_RE = re.compile(r"\.(?:mp3|wav|flac|m4a|aac|ape|wma|ogg|m4b|opus)\b", re.IGNORECASE)
_FN_SEP = re.compile(r"\s*[-–—_|·~]\s*")
# 纯英文文件名：两侧带空格的连接符 / 竖线 / 中点 / 波浪号（T163），
# 以及不带空格的连字符边界（T164，见 `_english_token_lists`）。
_FN_SEP_SPACED = re.compile(r"\s+[-–—_|·~]\s+|\s*[|·~]\s*")
_LETTER = re.compile(r"[A-Za-z]")
# 「读得懂的字符」（拉丁字母 / 数字 / 汉字 / 假名 / 谚文）：乱码标签像 `ӭ` / `ʱ¡` 一个都不含。
_WORD = re.compile(r"[0-9A-Za-z\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")
# 中文块 / 非中文块（连续段），用于判断「中英混写」时只在交界处拆一次。
_SCRIPT_RUN = re.compile(r"[\u4e00-\u9fff]+|[^\s\u4e00-\u9fff]+")
# 泛称歌手（T164）：`Various Artists` / `Classical Artists` / `群星` 这类写法不是具体歌手，
# 联网查询时当「没有歌手」处理（否则拿「群星 + 歌名」去查一条也搜不到）。
_GENERIC_ARTISTS = (
    "various artists", "various", "v.a.", "va", "classical artists",
    "unknown", "unknown artist", "群星", "合辑", "未知", "未知歌手", "未知艺术家",
)
_SEARCH_CACHE: "OrderedDict[tuple, list[dict]]" = OrderedDict()


def normalize_sources(value) -> list[str]:
    """把配置里的源清单规整成「按优先级排列的已知源 id」，去重、忽略认不出的。"""
    if not isinstance(value, (list, tuple)):
        return list(DEFAULT_SOURCES)
    out: list[str] = []
    for item in value:
        sid = str(item or "").strip().lower()
        if sid in SOURCE_LABELS and sid not in out:
            out.append(sid)
    return out


def source_label(source_id: str) -> str:
    return SOURCE_LABELS.get(str(source_id or "").lower(), str(source_id or ""))


def source_url(source_id: str) -> str:
    """源的站点地址（设置页展示用；认不出返回空串）。"""
    return SOURCE_URLS.get(str(source_id or "").lower(), "")


def clear_cache() -> None:
    _SEARCH_CACHE.clear()


def _norm(text: str) -> str:
    return _NORM_BAD.sub("", str(text or "").casefold())


def _cmp_text(text: str) -> str:
    """比对前统一字形：繁体先转简体，再按 `_norm()` 归一化（T163）。

    只用于比较：落盘 / 显示仍是用户原文，一个字节都不改。
    """
    return _norm(zhconv.to_simplified(str(text or "")))


def _latin_tokens(text: str) -> list[str]:
    return [tok.casefold() for tok in _LATIN.findall(text)]


def phonetic_tokens(text: str) -> list[str]:
    """把文本拆成「读音 token」：汉字 → 拼音音节（未收录按原字），拉丁按词。"""
    out: list[str] = []
    buf: list[str] = []
    for ch in str(text or ""):
        if "\u4e00" <= ch <= "\u9fff":
            if buf:
                out.extend(_latin_tokens("".join(buf)))
                buf = []
            out.append(PINYIN.get(ch, ch))
        else:
            buf.append(ch)
    if buf:
        out.extend(_latin_tokens("".join(buf)))
    return out


def phonetic_key(text: str) -> str:
    return " ".join(phonetic_tokens(text))


def _seq_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return max(0.86, min(1.0, len(a) / max(1, len(b))))
    return difflib.SequenceMatcher(None, a, b).ratio()


def text_similarity(a: str, b: str) -> float:
    """文字相似度：字形 + 读音（拼音）两层取加权最大。

    同音错字（「示例歌」vs「示李歌」）字形相似度很低，但拼音 `shi li ge` 全同；
    只比字形会把正确的在线歌词判成"不相关"。比对前统一转简体（T163）。
    """
    sa, sb = zhconv.to_simplified(str(a or "")), zhconv.to_simplified(str(b or ""))
    na, nb = _norm(sa), _norm(sb)
    if not na or not nb:
        return 0.0
    char_sim = _seq_ratio(na, nb)
    pa, pb = phonetic_key(sa), phonetic_key(sb)
    phon_sim = _seq_ratio(pa, pb)
    if not phon_sim and pa == na and pb == nb:
        phon_sim = char_sim
    score = 0.4 * char_sim + 0.6 * max(char_sim, phon_sim)
    return max(0.0, min(1.0, score))


def _char_weight(text: str) -> float:
    norm = _norm(text)
    if not norm:
        return 1.0
    cjk = len(_CJK.findall(norm))
    latin = len(norm) - cjk
    return max(1.0, cjk + latin * 0.35)


def split_artists(artist: str) -> list[str]:
    """把元数据里的多歌手串拆成名字列表（纯函数，去空、去重、保持顺序）。

    `人物P,人物Q,人物R;` → `["人物P", "人物Q", "人物R"]`。
    只按明确的多人分隔符拆；`AC/DC` 这种没有空格的斜杠不拆，避免弄坏乐队名。
    """
    raw = str(artist or "").strip()
    if not raw:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for part in _ARTIST_SPLIT.split(raw):
        name = str(part or "").strip(" \t\r\n.。")
        key = _norm(name)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(name)
    return out


def _artist_similarity(artist: str, cand_artist: str) -> tuple[float, bool]:
    """多歌手相似度：整串相同给满分，否则按名字逐个比对、任一歌手对得上就算匹配。

    实测痛点：《歌曲M》的标签是 `人物P,人物Q,人物R;`，在线源往往只写
    `人物Q` 或 `人物Q / 人物R`（顺序还可能不同）。只拿整串做序列相似度会把
    正确结果判成「艺术家不符」，进而丢掉自动采用的机会。
    """
    if not str(artist or "").strip() or not str(cand_artist or "").strip():
        return 0.55, False
    la, ca = _cmp_text(artist), _cmp_text(cand_artist)
    if not la or not ca:
        return 0.55, False
    whole = max(_seq_ratio(la, ca), text_similarity(str(artist), str(cand_artist)))
    l_names = split_artists(str(artist)) or [str(artist)]
    c_names = split_artists(str(cand_artist)) or [str(cand_artist)]
    pairs = [[text_similarity(a, b) for b in c_names] for a in l_names]
    best_pair = max((max(row) for row in pairs if row), default=0.0)
    local_cover = sum(max(row) for row in pairs if row) / max(1, len(l_names))
    cand_cover = sum(max(pairs[i][j] for i in range(len(l_names))) for j in range(len(c_names))) / max(1, len(c_names))
    coverage = 0.5 * (local_cover + cand_cover)
    score = max(whole, 0.55 * best_pair + 0.45 * coverage)
    score = max(0.0, min(1.0, score))
    return score, score >= STRICT_ARTIST_MIN


def _strip_artist_affix(text: str, artist: str) -> str:
    """去掉标题里已知艺术家的前缀 / 后缀：`人物F - 歌曲D` → `歌曲D`。"""
    out = str(text or "").strip()
    names = []
    for name in list(split_artists(artist)) + [str(artist or "").strip()]:
        if name and name not in names:
            names.append(name)
    for name in sorted(names, key=len, reverse=True):
        esc = re.escape(name)
        prefix = re.match(rf"^\s*{esc}\s*[-–—_|/]\s*(.+)$", out)
        if prefix and prefix.group(1).strip():
            out = prefix.group(1).strip()
            continue
        suffix = re.match(rf"^(.+?)\s*[-–—_|/]\s*{esc}\s*$", out)
        if suffix and suffix.group(1).strip():
            out = suffix.group(1).strip()
    return out


def _strip_album_track_prefix(text: str) -> str:
    """剥掉「专辑名 + 曲目编号 + 分隔符」前缀：`示例专辑02-示例歌名丑` → `示例歌名丑`（纯函数）。

    只剥一次、只在能留下非空标题时动作；没有命中返回原文。
    T164：前缀本身太短（`X21-`、`U2-`，归一化后不足 4 个字符）时更像「歌手名 + 连字符」，
    不当成专辑名 + 曲目编号，原样返回（`X21 - Title R` 的歌手不能被吃掉）。
    """
    raw = str(text or "").strip()
    m = _ALBUM_TRACK_PREFIX.match(raw)
    if not m:
        return raw
    if len(_cmp_text(raw[:m.start(1)])) < 4:
        return raw
    rest = m.group(1).strip()
    if not _norm(rest) or _norm(rest) == _norm(raw):
        return raw
    return rest


def clean_track_title(title: str, artist: str = "") -> str:
    """把「126.人物F - 歌曲D」归一成联网检索用的「歌曲D」（纯函数）。

    都只在高置信时动作：先剥开头曲目编号（必须带 `.` / `、` / `)` 等分隔符），
    再剥已知艺术家的前缀 / 后缀，最后剥「专辑名 + 曲目编号 + 分隔符」前缀
    （`示例专辑02-示例歌名丑` → `示例歌名丑`）并再剥一次艺术家前后缀。原样标题仍会在
    `metadata_score()` 里与候选比对，只是查询串变干净后 LRCLIB 才找得到同一歌手的
    那一版（T136 / T162）。
    """
    raw = str(title or "").strip()
    if not raw:
        return ""
    cleaned = _LEADING_TRACK_NO.sub("", raw, count=1).strip() or raw
    cleaned = _strip_artist_affix(cleaned, artist) or cleaned
    cleaned = _strip_album_track_prefix(cleaned) or cleaned
    cleaned = _strip_artist_affix(cleaned, artist) or cleaned
    return cleaned.strip()


def strip_filename_suffixes(stem: str) -> str:
    """剥掉文件名末尾的附加物（T163 / T164 / T169，纯函数）。

    依次剥末尾成对括注（`歌曲甲 (Live)` / `歌曲甲（伴奏）` / `歌曲甲 [HQ]`）、没闭合的半截括号
    （`Song (Live`）、复制去重后缀（`Title E-1`）与复制标记（` - 副本` / ` - Copy`，可叠好几层，
    可带 `(2)` 编号）—— 循环剥到没有为止；剥完必须还剩东西，没有命中返回原文。
    """
    raw = str(stem or "").strip()
    while raw:
        changed = False
        for pattern in (_FN_SUFFIX, _FN_SUFFIX_OPEN, _FN_COPY_SUFFIX, _FN_COPY_MARK):
            m = pattern.search(raw)
            if not m:
                continue
            trimmed = raw[:m.start()].strip()
            if not trimmed or trimmed == raw:
                continue
            raw = trimmed
            changed = True
            break
        if not changed:
            break
    return raw


def _is_copy_marker_text(text: str) -> bool:
    """整串是不是只剩复制标记 / 叠出的副本后缀（T169，纯函数）。

    `副本` / `副本 - 副本 - 副本` / `Copy - Copy.mp3` / `拷贝 (2)` → True；
    `副本之歌` / `Hard Copy` 这种真正的歌名 → False（去掉复制词后还有别的文字）。
    """
    raw = str(text or "").strip()
    if not raw or not _COPY_WORD_RE.search(raw):
        return False
    rest = _COPY_WORD_RE.sub("", raw)
    rest = _COPY_EXT_RE.sub("", rest)
    rest = re.sub(r"[\s\-–—_|·~()（）\[\]【】\d.,，、。！？!?]+", "", rest)
    return not rest


def _tag_is_filename_split(title: str, artist: str, stem: str) -> bool:
    """标签的 (歌名, 歌手) 是不是 `_online_meta()` 把文件名按第一个 ` - ` 劈成两半（T169，纯函数）。

    未打标签的文件，标题就是文件名本身；`_online_meta()` 在没歌手时按 `" - "` 劈一次。
    叠了副本后缀的文件因此会劈出「歌手 = 去掉副本后的文件名、标题 = 副本 - 副本…」这组假标签。
    这里只做字符串层面的核对：把两半按顺序拼回去，正好等于文件名主干。
    """
    t, a, s = _cmp_text(title), _cmp_text(artist), _cmp_text(stem)
    return bool(t and a and s and f"{a}{t}" == s)


def is_generic_artist(name: str) -> bool:
    """是不是「Various Artists / 群星」这类泛称歌手（T164，纯函数）。

    这类写法不是具体歌手：当日志 / 文件名里出现时按「没有歌手」处理，
    只拿歌名去查，而不是拿「群星」当艺术家去搜。
    """
    key = _cmp_text(name)
    if not key:
        return False
    return any(key == _cmp_text(item) for item in _GENERIC_ARTISTS)


def _artist_list_text(text: str) -> str:
    """把边界左侧用 `_` 连接的多个歌手转成 `、` 连接（T164，纯函数）。

    `Artist D_Artist G` → `Artist D、Artist G`；只有一个名字时顺手去掉两侧的 `_` / 连字符
    （`Pserd_-` → `Pserd`）。`、` 会被 `query_variants()` 当成多歌手分隔符。
    """
    raw = str(text or "").strip().strip(" _-–—|·~").strip()
    parts = [p.strip() for p in raw.split("_") if p.strip()]
    if len(parts) >= 2:
        return "、".join(parts)
    return raw.strip("_").strip()


def _english_token_lists(cleaned: str) -> list[list[str]]:
    """纯英文文件名的候选切分（T164 / T167，纯函数）。

    边界按可信度**只挑一个**（旧规则把第一个连字符也放进来，优先级最高的候选恰好是错的那个）：

    * 两侧带空格的连接符 / `| · ~` 优先，且只按它拆一次——不再拿连字符当边界
      （`Band-T - Title Q` 里 `Band-T` 的连字符不是边界），也不再补「整串当歌名」
      （`Artist W - Title T` 多出一条 `("Artist W - Title T", "")` 的废假设，白花请求）；
    * 没有带空格的分隔符时用连字符的**最后一个**（`Artist O-P-Title K`、
      `Artist Q-777_Artist R-Title L`、`Artist O-P-Title K` 的正确边界都在最后一个）；
      **连续的一串连字符（`--`）不算边界**，它是标题的一部分（`Title--O`）；
    * 连字符后面紧跟小写字母的不算边界（`A-flat` / `F-sharp` / `B-flat` 这类词内连字符，
      T169）：`Sample Piece in A-flat major…` 不会被拆成 `Sample Piece in A` / `flat major…`，
      `Composer A_Sample Piece in A-flat major…` 也能正确落到下划线这个边界；
    * 连字符一个都没有时用第一个 `_`（`Artist N_Piano Sonata…`）；
    * 整串只有一个连字符又**没有任何空白**（`Self-Control` / `Alpha-Beta`）时两种解释都留：
      整串当歌名优先，再试左右互换；两边不是字母（`123-456` / `Band-182`）时不拆；
    * 只认出一个连字符边界时把整串补在最后当兜底（`Self-induced Split`）；带空格的分隔符
      已经在中间，不再补整串；
    * 纯英文不按空格拆（`7 Demo Song` 不拆）；认不出边界时只剩整串一个 token。
    """
    # 连续的 `-`（`--`）不算边界：它在标题里是连接号 / 破折号（`Title--O`）。
    # 后面紧跟小写字母的也不算边界：`A-flat` / `F-sharp` 这种词内连字符（T169）。
    hyphens = [
        i for i, ch in enumerate(cleaned)
        if ch in "-–—"
        and 0 < i < len(cleaned) - 1
        and cleaned[i - 1] not in "-–—"
        and cleaned[i + 1] not in "-–—"
        and not cleaned[i + 1].islower()
    ]
    spaced = _FN_SEP_SPACED.search(cleaned)
    if spaced is not None and (spaced.start() == 0 or spaced.end() >= len(cleaned)):
        spaced = None
    if not spaced and len(hyphens) == 1 and not any(ch.isspace() for ch in cleaned):
        cut = hyphens[0]
        left, right = _artist_list_text(cleaned[:cut]), cleaned[cut + 1:].strip()
        if _LETTER.search(left) and _LETTER.search(right):
            return [[cleaned], [left, right]]
        return [[cleaned]]

    out: list[list[str]] = []
    seen: set[tuple[str, str]] = set()

    def push(start: int, end: int) -> None:
        left = _artist_list_text(cleaned[:start])
        right = cleaned[end:].strip()
        if not left or not right:
            return
        k_left, k_right = _cmp_text(left), _cmp_text(right)
        if not k_left or not k_right or (k_left, k_right) in seen:
            return
        seen.add((k_left, k_right))
        out.append([left, right])

    if spaced is not None:
        # 带空格的分隔符已经明确了边界：不再试连字符（`Band-T` 里那个连字符不是边界）。
        push(spaced.start(), spaced.end())
    elif hyphens:
        # 只取最后一个连字符：前面的连字符属于歌手名（`Artist O-P-Title K`）。
        push(hyphens[-1], hyphens[-1] + 1)
    if not out and "_" in cleaned:
        cut = cleaned.index("_")
        push(cut, cut + 1)
    if not out:
        return [[cleaned]]
    if len(out) == 1 and spaced is None and hyphens:
        # 只认出一个连字符边界时把整串也补上（带连字符的歌名：`Self-induced Split`），最后才查。
        out.append([cleaned])
    return out


def _chinese_token_lists(cleaned: str) -> list[list[str]]:
    """含中文文件名的切分（T163 规则 + T166 三段以上的「取最后一段当歌名」）。

    * 两段（`歌甲 - 歌曲甲`）：沿用 T163，「歌手, 歌名」这一种；
    * 三段以上（用户实测 `人物G-专辑A09-示例歌名壬`：歌手 - 专辑+曲目编号 - 歌名）：
      **先给 `[第一段, 最后一段]`**（第一段当歌手、最后一段当歌名），再保留旧的
      「第一段 + 其余合并」兜底 —— 旧规则会把 `专辑A09 示例歌名壬` 整段当歌名，
      LRCLIB 字面匹配一条都搜不到。
    """
    parts = [p.strip() for p in _FN_SEP.split(cleaned) if p.strip()]
    if len(parts) >= 2:
        if len(parts) == 2:
            return [parts]
        out = [[parts[0], parts[-1]]]
        merged = " ".join(parts[1:])
        if merged and merged != parts[-1] and parts[-1] != parts[0]:
            out.append([parts[0], merged])
        return out
    runs = [r.strip() for r in _SCRIPT_RUN.findall(cleaned) if r.strip()]
    if len(runs) == 2:
        return [runs]
    return [[cleaned]] if cleaned else []


def filename_token_lists(stem: str) -> list[list[str]]:
    """文件名主干的全部候选切分（T164，纯函数），每项是 1~2 个 token。

    * 公共预处理：`strip_filename_suffixes()` → 剥开头曲目编号 → 剥「专辑名 + 编号 + 分隔符」；
    * 之后按字形分两支：含中文走 T163 规则（`_chinese_token_lists`），纯英文走 T164
      连字符规则（`_english_token_lists`）；两支共用同一条流水线。
    """
    clean = strip_filename_suffixes(stem)
    if not clean:
        return []
    cleaned = _LEADING_TRACK_NO.sub("", clean, count=1).strip() or clean
    cleaned = _strip_album_track_prefix(cleaned) or cleaned
    if not cleaned:
        return []
    if _CJK.search(cleaned):
        return _chinese_token_lists(cleaned)
    return _english_token_lists(cleaned)


def filename_tokens(stem: str) -> list[str]:
    """把文件名主干拆成 1~2 个 token（T163 / T164，纯函数）。

    返回**优先候选**；全部候选见 `filename_token_lists()`（纯英文可能有第二个边界）：
    * 先剥末尾附加物与开头曲目编号、`专辑名 + 编号 + 分隔符` 前缀；
    * 含中文：有明确分隔符（`- – — _ | · ~`）按第一个拆两段（多段时右边并成一段）；
      没有分隔符时只有「中文块 ↔ 英文块」两段（或纯中文按空格两段）才拆；
    * 纯英文：两侧带空格的连接符 / `| · ~`，否则连字符边界，否则 `_`；
      `Self-Control`（整串只有一个连字符且没有空白）整串优先、不在这里拆；
      `7 Demo Song` 这类纯英文不按空格拆；
    * 认不出就返回单元素列表（只当歌名用）。
    """
    lists = filename_token_lists(stem)
    return list(lists[0]) if lists else []


def _token_collides(token: str, field: str) -> bool:
    """文件名 token 与原标签字段相同 / 互相包含 → 不能拿来填缺的那一项（T163）。"""
    nt, nf = _cmp_text(token), _cmp_text(field)
    if not nt or not nf:
        return False
    if len(nt) < 2 or len(nf) < 2:
        return nt == nf
    return nt == nf or nt in nf or nf in nt


def _stem_halves(title: str, artist: str, stem: str) -> bool:
    """(歌名, 歌手) 是不是只是把文件名按「 - 」劈成两半的结果（T164，纯函数）。

    `MainWindow._online_meta()` 在没有歌手标签时会按 `" - "` 劈一次，`歌甲 - 歌曲甲` 正好
    劈对，但 `示例歌名 - 示例艺术家` 这种「歌名 - 歌手」写法会被劈反。这种「假标签」不算
    可信标签：标签这一种顺序放前面，文件名推导的另一种顺序补在后面，两个方向都查得到。
    """
    base = stem if " - " in stem else strip_filename_suffixes(stem)
    if " - " not in base:
        return False
    left, right = base.split(" - ", 1)
    lt = _cmp_text(strip_filename_suffixes(title))
    la = _cmp_text(artist)
    lk, rk = _cmp_text(left), _cmp_text(strip_filename_suffixes(right))
    if not lt or not la or lt == la:
        return False
    return (lt == lk and la == rk) or (lt == rk and la == lk)


def metadata_hypotheses(title: str, artist: str, stem: str = "") -> list[tuple[str, str]]:
    """组装联网查询用的 `(歌名, 歌手)` 假设列表（T163 / T164，纯函数，最多 `FILENAME_HYPOTHESIS_MAX` 条）。

    * 标签歌名 + 歌手都齐全：原样一组，不看文件名（`Various Artists` / `群星` 这类泛称
      歌手当「没有歌手」，由文件名 / 歌名的另一侧补，T164）；
    * 只缺其中一项：由文件名补缺的那一项（冲突的 token 不要）；
    * 标签里歌名就是文件名本身（等于没读到标题）：当作没标题，全部靠文件名；
    * 「标签」只是 `_online_meta()` 把文件名按 ` - ` 劈成两半：标签顺序先试，另一种顺序补上；
    * 叠了副本后缀的文件被劈出的「标题」只剩 `副本 - 副本 - 副本`（T169）：整组假标签丢掉，
      按没有标签处理，由文件名推导（会剥掉全部副本标记再拆）；
    * 标题带末尾括注（`示例歌名癸 (Live)` / `歌曲甲（伴奏）` / `歌曲甲 [HQ]`，T170）：原样与剥掉
      括注的干净歌名都列出（原样优先）。LRCLIB 对 `(Live)` 标题常常只有纯文本，干净歌名才有
      带时间轴的那一版；
    * 文件名候选（`filename_token_lists()`，纯英文最多两个边界）每个都出两种顺序
      （`歌手 - 歌名` 优先）；一个 token → 只有歌名。
    多歌手保留原串（或 `、` 连接的多歌手），交给 `query_variants()` 拆整串 / 空格 / 逐个。
    """
    tag_title = str(title or "").strip()
    tag_artist = str(artist or "").strip()
    if tag_title and stem:
        # 标签标题只是文件名回退（扫描器读不到标题时就是这么填的）：别把它当真实标签。
        # 要比**原始** stem 与剥过后缀的 stem 两份：未打标签的文件标题就是带 `(Live)` 的原文件名（T164）。
        stem_keys = {_cmp_text(stem), _cmp_text(strip_filename_suffixes(stem))}
        if _cmp_text(tag_title) in stem_keys:
            tag_title = ""
        elif _is_copy_marker_text(tag_title) and _tag_is_filename_split(tag_title, tag_artist, stem):
            # T169：叠出的副本后缀被 `_online_meta()` 劈成了「标题」（只剩「副本 - 副本…」），
            # 配对的「歌手」其实是去掉副本后的整段文件名 —— 两个都是文件名回退，按没有标签处理。
            tag_title = ""
            tag_artist = ""
    if tag_title and (not _WORD.search(tag_title) or looks_garbled(tag_title)):
        # 乱码 / 只剩标点的标题（`ӭ`、`֥Щ`ɣinstrumental`、`-`）读不懂：当没有标题，退回文件名
        # （T164 / T171）。只认「有没有一个可读字符」挡不住夹了英文残片的坏标题
        # （`֥Щ`ɣinstrumental` 含 `instrumental`，旧判据照样放行，结果拿整串乱码去查）。
        tag_title = ""
    if tag_artist and (
        is_generic_artist(tag_artist) or not _WORD.search(tag_artist)
        or looks_garbled(tag_artist)
    ):
        tag_artist = ""
    if tag_title:
        tag_title = clean_track_title(tag_title, tag_artist) or tag_title
    stem_derived = bool(
        tag_title and tag_artist and stem and _stem_halves(tag_title, tag_artist, stem)
    )

    pair_list: list[tuple[str, str]] = []
    for tokens in (filename_token_lists(stem) if stem else []):
        if len(tokens) == 2:
            first, second = tokens
            if is_generic_artist(first) and not is_generic_artist(second):
                pair_list.append((second, ""))
            elif is_generic_artist(second) and not is_generic_artist(first):
                pair_list.append((first, ""))
            else:
                pair_list.append((second, first))
                pair_list.append((first, second))
        elif len(tokens) == 1:
            pair_list.append((tokens[0], ""))

    out: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def add(t: str, a: str) -> None:
        t = str(t or "").strip()
        a = str(a or "").strip()
        if a and is_generic_artist(a):
            a = ""
        t = clean_track_title(t, a) or t
        # T170：标题带末尾括注（`示例歌名癸 (Live)` / `歌曲甲（伴奏）` / `歌曲甲 [HQ]`）时，
        # 原样与剥掉括注的干净歌名都加成假设：LRCLIB 对 `(Live)` 标题常常只有纯文本，
        # 干净歌名才有带时间轴的那一版。**原样排前面**（真有 Live 版歌词先用它），干净
        # 的只是多一条假设，不改写本机元数据；比对仍以原标签 / 假设为准。
        stripped = strip_filename_suffixes(t)
        clean_stripped = clean_track_title(stripped, a) if stripped and stripped != t else ""
        for value in (t, clean_stripped):
            if not value:
                continue
            key = (_cmp_text(value), _cmp_text(a))
            if not key[0] or key in seen:
                continue
            seen.add(key)
            out.append((value, a))

    if tag_title and tag_artist and not stem_derived:
        add(tag_title, tag_artist)
    elif tag_title and tag_artist:
        # 「标签」只是文件名劈出来的两半：先试标签给的顺序，再补文件名推导的另一种顺序。
        if (_LETTER.search(tag_title) or _CJK.search(tag_title)) and (
            _LETTER.search(tag_artist) or _CJK.search(tag_artist)
        ):
            add(tag_title, tag_artist)
        for f_title, f_artist in pair_list:
            if f_title:
                add(f_title, f_artist)
    elif tag_title:
        for f_title, f_artist in pair_list:
            if f_artist and not _token_collides(f_artist, tag_title):
                add(tag_title, f_artist)
        if not out:
            add(tag_title, "")
    elif tag_artist:
        for f_title, f_artist in pair_list:
            candidate = f_title
            if candidate and _token_collides(candidate, tag_artist):
                stripped = _strip_artist_affix(candidate, tag_artist)
                if stripped and not _token_collides(stripped, tag_artist):
                    add(stripped, tag_artist)
                continue
            if candidate:
                add(candidate, tag_artist)
        if not out:
            add(tag_artist, "")
    else:
        for f_title, f_artist in pair_list:
            if f_title:
                add(f_title, f_artist)
    return out[:FILENAME_HYPOTHESIS_MAX]


def album_corroborates(cand_album: str, local_artist: str, local_album: str = "") -> bool:
    """候选专辑名能否为「歌手名写法不同」作证（T163，纯函数）。

    两条之一成立即可：① 候选专辑名里含本机歌手名（≥2 个字的拆分歌手名）；
    ② 双方专辑名相似度 ≥ `ALBUM_MATCH_MIN`。
    """
    ca = _cmp_text(cand_album)
    if not ca:
        return False
    names = split_artists(str(local_artist or "")) or [str(local_artist or "")]
    for name in names:
        key = _cmp_text(name)
        if len(key) >= 2 and key in ca:
            return True
    la = _cmp_text(local_album)
    if la and _seq_ratio(ca, la) >= ALBUM_MATCH_MIN:
        return True
    return False


def query_variants(title: str, artist: str) -> list[tuple[str, str]]:
    """生成联网查询的歌名 / 艺术家组合：归一标题、合并、再逐个歌手。

    这是「三个名字分开或一起找」的落点：先把标题里的曲目编号 / 艺术家前缀 /
    专辑名 + 曲目编号前缀剥掉（`126.人物F - 歌曲D`、`示例专辑02-示例歌名丑` →
    `歌曲D` / `示例歌名丑`），再按原样查；查不到就把
    `人物P,人物Q,人物R;` 合成空格版、并分别用每一位歌手查一遍。
    调用方只在某个组合没拿到像样候选时才试下一个，避免无谓放大请求数。
    """
    title = clean_track_title(str(title or "").strip(), str(artist or "").strip())
    artist = str(artist or "").strip()
    out: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def add(t: str, a: str) -> None:
        t = str(t or "").strip()
        a = str(a or "").strip()
        # 这里按**查询字符串**去重（保留标点 / 空格差异）：`A,B,C` 与 `A B C`
        # 归一化成同一串，但发给搜索接口时是两种不同的查法，都得试。
        key = (t.casefold(), a.casefold())
        if not _norm(t) or key in seen:
            return
        seen.add(key)
        out.append((t, a))

    add(title, artist)
    names = split_artists(artist)
    if len(names) > 1:
        add(title, " ".join(names))
        for name in names:
            add(title, name)
    return out


def is_chinese_meta(text: str) -> bool:
    """这段元数据是不是「纯汉字」写法（含汉字、且不含假名 / 谚文，T165）。

    只有纯汉字的标题 / 歌手才做简繁查询转换：日文、韩文里的汉字转简繁没有意义，
    反而可能把歌名改坏；纯英文 / 数字的标题没有可转换的字形。
    """
    s = str(text or "")
    return bool(_HAN.search(s)) and not _KANA_HANGUL.search(s)


def title_script_variants(title: str) -> list[str]:
    """歌名（或歌手名）的查询字形变体：简体 → 繁体 → 原样，按字面去重（T165）。

    例：`測試歌名甲` → [`测试歌名甲`, `測試歌名甲`]；`测试歌名甲` → [`测试歌名甲`, `測試歌名甲`]；
    英文 / 假名 / 谚文 → 原样一种。**只用于查询**，不改写本机元数据与落盘歌词。
    """
    t = str(title or "").strip()
    if not t:
        return []
    out: list[str] = []
    seen: set[str] = set()

    def add(value: str) -> None:
        value = str(value or "").strip()
        if value and value.casefold() not in seen:
            seen.add(value.casefold())
            out.append(value)

    if is_chinese_meta(t):
        add(zhconv.to_simplified(t))
        add(zhconv.to_traditional(t))
    add(t)
    return out


def script_query_variants(title: str, artist: str) -> list[tuple[str, str]]:
    """把 `query_variants()` 的结果按字形展开：简体 → 繁体 → 原样（T165）。

    先按 `title_script_variants()`（简体优先）与歌手名的同规则变体配对，再各自走
    `query_variants()`（整串 → 空格 → 逐个歌手），按查询字符串去重。调用方拿到
    像样的带时间轴候选就停：简体查得到时不会再多发繁体 / 原样请求。
    """
    out: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def add(t: str, a: str) -> None:
        t = str(t or "").strip()
        a = str(a or "").strip()
        key = (t.casefold(), a.casefold())
        if not t or key in seen:
            return
        seen.add(key)
        out.append((t, a))

    artist_variants = title_script_variants(artist) or [""]
    for t_variant in title_script_variants(title):
        for a_variant in artist_variants:
            for q_title, q_artist in query_variants(t_variant, a_variant):
                add(q_title, q_artist)
    if not out and _norm(title):
        add(str(title or "").strip(), str(artist or "").strip())
    return out


def _is_adopted(cand: OnlineCandidate) -> bool:
    """这个候选已经被在线查询判定为「直接采用」（T163 别名 / T165 无歌手按歌名时长）。"""
    return bool(getattr(cand, "alias_adopted", False) or getattr(cand, "title_only", False))


def _is_preferred(cand: OnlineCandidate) -> bool:
    """在线结果里「优先用这条」的候选：被采用为**歌词**的，或被**核实**为**纯音乐**的（T166 / T174）。

    纯音乐不能并进 `_is_adopted()`：那会让 `adopt_timed_candidate()` / `merge_with_asr()`
    把 `This track is instrumental` 当成歌词写进歌词文件。
    T174：这里只认**已核实**的 `instrumental`（过了歌名 + 时长门槛），源站声明
    `instrumental_declared` 不能让它排第一 —— 否则《示例歌名辛》那种同名别版记录会顶掉
    真正该走的本机识别。`adopt_timed_candidate()` / `merge_with_asr()` 另有声明守卫。
    """
    return bool(_is_adopted(cand) or getattr(cand, "instrumental", False))


@dataclass
class OnlineCandidate:
    """一个在线候选歌词（文本 + 元数据 + 分数）。"""

    source: str
    title: str = ""
    artist: str = ""
    album: str = ""
    duration: float = 0.0
    text: str = ""
    timed: bool = False
    lines: list[tuple[float, str]] = field(default_factory=list)
    meta_score: float = 0.0
    score: float = 0.0
    artist_match: bool = False
    agreement: float = 0.0
    # T163：第二轮（歌名单独查）靠文本参照 / 专辑印证被采用的候选。
    # `alias_adopted=True` 时不再要求 `meta_score >= STRONG_CONFIDENCE`；
    # `note` 是给来源行显示的结构化说明（`{"kind", "online_artist", "match" / "album"}`）。
    alias_adopted: bool = False
    # T165：本机完全没有歌手标签时，第一轮按「带时间轴 + 歌名吻合 + 时长吻合」采用的候选。
    # 与 `alias_adopted` 一样不受 `meta_score >= STRONG_CONFIDENCE` / 歌手匹配门槛限制。
    title_only: bool = False
    # T166 / T174：联网记录声明「这是纯音乐」——
    # * `instrumental_declared` = **源站声明**（LRCLIB 的 `instrumental: true`，或歌词字段
    #   只有一句 `This track is instrumental`）。它只是源站的说法，**不是结论**；
    # * `instrumental` = **已核实结论**：只有 `search_candidates()` 的 T166 门槛
    #   （第一 / 第二轮都没采用到真歌词 + 歌名吻合 + 时长差 ≤ 5 秒）才会把它置 True。
    # 主窗口只认 `instrumental`（还要经 T175 本地抽样复核）才记 `state=instrumental`；
    # 无论哪种，`adopt_timed_candidate()` / `merge_with_asr()` 都不把声明当歌词写盘。
    instrumental_declared: bool = False
    instrumental: bool = False
    note: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "title": self.title,
            "artist": self.artist,
            "album": self.album,
            "duration": float(self.duration or 0.0),
            "text": self.text,
            "timed": bool(self.timed),
            "lines": [[float(t), str(s)] for t, s in self.lines],
            "meta_score": float(self.meta_score),
            "score": float(self.score),
            "artist_match": bool(self.artist_match),
            "agreement": float(self.agreement),
            "alias_adopted": bool(self.alias_adopted),
            "title_only": bool(self.title_only),
            "instrumental_declared": bool(self.instrumental_declared),
            "instrumental": bool(self.instrumental),
            "note": dict(self.note or {}),
        }


def candidate_from_dict(data) -> OnlineCandidate | None:
    """从后台线程传回来的 dict 还原候选；不合法返回 None（绝不抛）。"""
    if isinstance(data, OnlineCandidate):
        return data
    if not isinstance(data, dict):
        return None
    lines: list[tuple[float, str]] = []
    raw_lines = data.get("lines")
    if isinstance(raw_lines, list):
        for item in raw_lines:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                try:
                    lines.append((max(0.0, float(item[0])), str(item[1])))
                except (TypeError, ValueError):
                    continue
    text = str(data.get("text") or "")
    if not lines and text:
        parsed = lrc.parse_auto(text)
        lines = [(ln.time, ln.text) for ln in parsed.lines]
    # T166 / T174：纯音乐声明 / 已核实结论的候选本来就没有歌词文本（LRCLIB 的
    # `instrumental: true` 记录歌词字段是 null），不能因为“空文本”就判为不合法，
    # 否则后台线程传回来的声明 / 结论会被这条校验悄悄丢掉。
    if (
        not lines
        and not text
        and not bool(data.get("instrumental", False))
        and not bool(data.get("instrumental_declared", False))
    ):
        return None
    try:
        duration = float(data.get("duration") or 0.0)
        meta_score = float(data.get("meta_score") or data.get("score") or 0.0)
        score = float(data.get("score") or meta_score)
        agreement = float(data.get("agreement") or 0.0)
    except (TypeError, ValueError):
        duration = meta_score = score = agreement = 0.0
    raw_note = data.get("note")
    return OnlineCandidate(
        source=str(data.get("source") or ""),
        title=str(data.get("title") or ""),
        artist=str(data.get("artist") or ""),
        album=str(data.get("album") or ""),
        duration=max(0.0, duration),
        text=text or "\n".join(s for _t, s in lines),
        timed=bool(data.get("timed") if "timed" in data else any(t > 0 for t, _s in lines)),
        lines=lines,
        meta_score=max(0.0, min(1.0, meta_score)),
        score=max(0.0, min(1.0, score)),
        artist_match=bool(data.get("artist_match", False)),
        agreement=max(0.0, agreement),
        alias_adopted=bool(data.get("alias_adopted", False)),
        title_only=bool(data.get("title_only", False)),
        instrumental_declared=bool(data.get("instrumental_declared", False)),
        instrumental=bool(data.get("instrumental", False)),
        note=dict(raw_note) if isinstance(raw_note, dict) else {},
    )


def metadata_score(
    title: str,
    artist: str,
    duration: float,
    cand_title: str,
    cand_artist: str,
    cand_duration: float,
) -> tuple[float, bool]:
    """标题 / 艺术家 / 时长三项匹配分（0~1）+ 艺术家是否对得上。"""
    # 标题比对两边都先归一化：本地 `126.人物F - 歌曲D` 与候选 `歌曲D` 应该
    # 算满分；候选 `歌曲D-人物F` 里带的艺术家名字也一并剥掉（T136）。
    local_title = clean_track_title(title, artist)
    cand_clean = clean_track_title(cand_title, artist)
    t_sim = _seq_ratio(_cmp_text(local_title), _cmp_text(cand_clean))
    if artist:
        a_sim, artist_ok = _artist_similarity(artist, cand_artist)
    else:
        a_sim = 0.55                   # 本地读不到艺术家：中性，不奖不罚
        artist_ok = False
    d_ok = 0.55
    try:
        d1, d2 = float(duration or 0.0), float(cand_duration or 0.0)
    except (TypeError, ValueError):
        d1 = d2 = 0.0
    if d1 > 1.0 and d2 > 1.0:
        diff = abs(d1 - d2)
        if diff <= 2.5:
            d_ok = 1.0
        elif diff <= 6.0:
            d_ok = 0.82
        elif diff <= 12.0:
            d_ok = 0.5
        else:
            d_ok = max(0.0, 0.35 - (diff - 12.0) / 120.0)
    score = 0.5 * t_sim + 0.25 * a_sim + 0.25 * d_ok
    return max(0.0, min(1.0, score)), artist_ok


# ------------------------------------------------------------------ HTTP / 源适配
def _check_https(url: str) -> None:
    parsed = urllib.parse.urlparse(str(url or ""))
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise ValueError("only https URLs are allowed")


def _throttle() -> None:
    """串行化请求起点：两次 HTTP 请求之间至少隔 `MIN_REQUEST_INTERVAL` 秒。"""
    global _LAST_REQUEST
    with _REQUEST_LOCK:
        now = time.monotonic()
        wait = float(MIN_REQUEST_INTERVAL) - (now - float(_LAST_REQUEST or 0.0))
        if wait > 0.0:
            time.sleep(wait)
        _LAST_REQUEST = time.monotonic()


def _retry_after_seconds(value) -> float | None:
    """解析 `Retry-After`（秒数或 HTTP 日期）；认不出返回 None。"""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        seconds = float(text)
        return max(0.0, seconds)
    except (TypeError, ValueError):
        pass
    try:
        when = parsedate_to_datetime(text)
        if when is None:
            return None
        return max(0.0, when.timestamp() - time.time())
    except (TypeError, ValueError, OverflowError):
        return None


def _http_get_json(url: str, *, timeout: float = HTTP_TIMEOUT, max_bytes: int = HTTP_MAX_BYTES):
    """读取一个 HTTPS JSON 响应：限制大小 / 超时 / User-Agent，非 HTTPS 直接拒绝。

    429 / 503 会按 `Retry-After` 退避并有限重试（最多 `MAX_HTTP_RETRIES` 次），
    每次请求前都会经过 `_throttle()` 限速。
    """
    _check_https(url)
    raw = b""
    for attempt in range(MAX_HTTP_RETRIES + 1):
        _throttle()
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.8,en;q=0.6",
        }
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=float(timeout)) as resp:  # noqa: S310 - 已校验 https
                raw = resp.read(int(max_bytes) + 1)
            break
        except urllib.error.HTTPError as exc:
            retryable = exc.code in (429, 503)
            if not retryable or attempt >= MAX_HTTP_RETRIES:
                raise
            header = ""
            try:
                header = exc.headers.get("Retry-After", "") if exc.headers else ""
            except Exception:              # noqa: BLE001 - 坏 header 当没给
                header = ""
            delay = _retry_after_seconds(header)
            if delay is None:
                delay = float(RETRY_FALLBACK_SECONDS)
            delay = min(float(MAX_RETRY_AFTER), max(0.0, delay))
            if delay > 0.0:
                # LRCLIB 指引：遵守 Retry-After 的前提下加一点随机抖动（最多 +30%），
                # 免得大量客户端同一秒一起重试；封顶仍不超过 MAX_RETRY_AFTER。
                delay = min(float(MAX_RETRY_AFTER), delay * (1.0 + random.uniform(0.0, 0.30)))
                time.sleep(delay)
    if len(raw) > int(max_bytes):
        raise ValueError("response too large")
    return json.loads(raw.decode("utf-8", "replace"))


def _candidate_from_text(
    source: str,
    title: str,
    artist: str,
    duration: float,
    text: str,
    *,
    album: str = "",
) -> OnlineCandidate | None:
    raw = str(text or "").strip()
    if not raw:
        return None
    parsed = lrc.parse_auto(raw)
    if parsed.empty:
        return None
    lines = [(max(0.0, float(ln.time)), str(ln.text)) for ln in parsed.lines if str(ln.text).strip()]
    if not lines:
        return None
    return OnlineCandidate(
        source=source,
        title=str(title or ""),
        artist=str(artist or ""),
        album=str(album or ""),
        duration=max(0.0, float(duration or 0.0)),
        text=raw,
        timed=bool(parsed.timed),
        lines=lines,
    )


def _fetch_lrclib(title: str, artist: str, duration: float, *, timeout: float):
    base = "https://lrclib.net/api/search?"
    params: dict = {}
    if artist:
        params["track_name"] = title
        params["artist_name"] = artist
    else:
        params["q"] = title
    data = _http_get_json(base + urllib.parse.urlencode(params), timeout=timeout)
    if not isinstance(data, list) or not data:
        if artist:
            data = _http_get_json(
                base + urllib.parse.urlencode({"q": f"{title} {artist}".strip()}),
                timeout=timeout,
            )
        else:
            data = []
    out: list[OnlineCandidate] = []
    if not isinstance(data, list):
        return out
    for item in data[:12]:
        if not isinstance(item, dict):
            continue
        text = item.get("syncedLyrics") or item.get("plainLyrics") or ""
        if not str(text).strip() and item.get("instrumental") is True:
            # T166 / T174：LRCLIB 对纯音乐有两种返回形态 —— ① `plainLyrics` 写一句
            # `This track is instrumental`（走下面的文本解析，再被判为纯音乐占位句）；
            # ② `instrumental: true` 且歌词字段为 null（实测Composer A《Sample Piece in A-flat
            # major, No. 1》就是这样）。第 ② 种如果照旧丢给 `_candidate_from_text`，
            # 空文本会直接返回 None、整条记录被扔掉，后面就只能跑本机识别，纯钢琴曲上
            # Whisper 会编出整屏幻觉歌词。所以这里保留一条空文本候选。
            # **T174：这里只打 `instrumental_declared=True`（源站声明），不是结论** ——
            # 用户实测《示例歌名辛》(239 s) 命中过一条同名别版（282 s）的 `instrumental: true`，
            # 只有过了 `search_candidates()` 的歌名 + 5 秒时长门槛才配打 `instrumental=True`。
            out.append(
                OnlineCandidate(
                    source=SOURCE_LRCLIB,
                    title=str(item.get("trackName") or ""),
                    artist=str(item.get("artistName") or ""),
                    album=str(item.get("albumName") or ""),
                    duration=max(0.0, float(item.get("duration") or 0.0)),
                    text="",
                    timed=False,
                    lines=[],
                    instrumental_declared=True,
                )
            )
            continue
        cand = _candidate_from_text(
            SOURCE_LRCLIB,
            str(item.get("trackName") or ""),
            str(item.get("artistName") or ""),
            float(item.get("duration") or 0.0),
            str(text),
            album=str(item.get("albumName") or ""),
        )
        if cand is not None:
            out.append(cand)
    return out


_FETCHERS = {
    SOURCE_LRCLIB: _fetch_lrclib,
}


# ------------------------------------------------------------------ 缓存 / 搜索
def _cache_key(
    path: str,
    title: str,
    artist: str,
    duration: float,
    sources: list[str],
    *,
    stem: str = "",
    album: str = "",
) -> tuple:
    mtime = size = 0
    if path:
        try:
            info = os.stat(path)
            mtime, size = int(info.st_mtime_ns), int(info.st_size)
        except OSError:
            mtime = size = 0
    return (
        CACHE_VERSION, os.path.normcase(os.path.abspath(str(path or ""))),
        mtime, size, _norm(title), _norm(artist), round(float(duration or 0.0), 1),
        tuple(sources), _cmp_text(stem), _cmp_text(album),
    )


def _cache_get(key: tuple) -> list[OnlineCandidate] | None:
    raw = _SEARCH_CACHE.get(key)
    if raw is None:
        return None
    _SEARCH_CACHE.move_to_end(key)
    out = []
    for item in raw:
        cand = candidate_from_dict(item)
        if cand is not None:
            out.append(cand)
    return out


def _cache_put(key: tuple, candidates: list[OnlineCandidate]) -> None:
    _SEARCH_CACHE[key] = [c.to_dict() for c in candidates[:MAX_CANDIDATES]]
    _SEARCH_CACHE.move_to_end(key)
    while len(_SEARCH_CACHE) > CACHE_MAX:
        _SEARCH_CACHE.popitem(last=False)


def best_candidate(candidates) -> OnlineCandidate | None:
    """在候选里挑最该用的那一条（T131）。

    排序不能只看 `score`：一条 0.92 分的纯文本和一条 0.84 分的带时间轴 LRC，
    后者只差一点点却能让整首歌**不用再跑本机识别**；只取 `candidates[0]`
    会挑中纯文本，然后白白等几分钟，或在本机识别为空时把联网结果丢掉。
    所以带时间轴的候选只要分数在最高分 `TIMED_PREFERENCE_MARGIN` 以内、
    且达到 `MEDIUM_CONFIDENCE`，就优先选它；否则按原来的 (score, timed, 行数) 取。
    """
    items = [c for c in (candidates or []) if c is not None]
    if not items:
        return None
    # T165：已经被判为「直接采用」的候选（别名采用 / 无歌手按歌名时长采用）必须排第一，
    # 否则会被行数更多但没被采用的同名候选顶掉，主窗口收到它又回去跑本机识别。
    # T166：标记为「纯音乐」的候选同理（主窗口收到它才会记成纯音乐、不再跑本机识别）。
    preferred = [c for c in items if _is_preferred(c)]
    if preferred:
        items = preferred
    top = max(float(c.score or 0.0) for c in items)
    timed = [
        c for c in items
        if c.timed and float(c.score or 0.0) >= max(MEDIUM_CONFIDENCE, top - TIMED_PREFERENCE_MARGIN)
    ]
    pool = timed or items
    return max(
        pool,
        key=lambda c: (float(c.score or 0.0), bool(c.timed), len(c.lines or [])),
    )


def _apply_cross_source_consistency(candidates: list[OnlineCandidate]) -> None:
    """两个源都返回同一首且文本互相印证时给一点加分。"""
    for cand in candidates:
        best = 0.0
        for other in candidates:
            if other is cand or other.source == cand.source:
                continue
            meta, _ = metadata_score(
                cand.title, cand.artist, cand.duration,
                other.title, other.artist, other.duration,
            )
            if meta < 0.55:
                continue
            sim = text_similarity(cand.text, other.text)
            if sim > best:
                best = sim
        cand.agreement = round(best, 3)
        if best >= 0.65:
            cand.score = min(1.0, cand.score + 0.06 + 0.04 * best)


def _title_match_ratio(title: str, artist: str, cand_title: str) -> float:
    """歌名吻合度（0~1）：两边都先清掉曲目编号 / 歌手前后缀，再统一字形比对（T163）。"""
    local = _cmp_text(clean_track_title(str(title or ""), str(artist or "")))
    cand = _cmp_text(clean_track_title(str(cand_title or ""), str(artist or "")))
    return _seq_ratio(local, cand)


def _duration_close(d1, d2, *, tolerance: float = DURATION_MATCH_TOLERANCE) -> bool:
    """两边时长都有效且差 ≤ 容差才算同一版（T163；T166 纯音乐声明可用更宽的容差）。"""
    try:
        a, b = float(d1 or 0.0), float(d2 or 0.0)
    except (TypeError, ValueError):
        return False
    return a > 1.0 and b > 1.0 and abs(a - b) <= float(tolerance)


def _duration_diff(duration, cand_duration) -> float:
    """候选时长与本机时长的差（无效时长排到最后，T165）。"""
    try:
        a, b = float(duration or 0.0), float(cand_duration or 0.0)
    except (TypeError, ValueError):
        return 1e9
    if a <= 0.0 or b <= 0.0:
        return 1e9
    return abs(a - b)


def _pick_closest_duration(entries, duration):
    """在全部合格候选里挑「时长最接近本机时长」的一档（T165）。

    `entries` 是 `[(candidate, payload), ...]`，`payload`（第一轮是 None，第二轮是 note）
    原样带回。时长差相同再比元数据分 / 分数 / 文本一致优先 / 行数，保证结果稳定。
    """
    best = None
    best_key = None
    for cand, payload in entries:
        diff = _duration_diff(duration, cand.duration)
        kind = str((payload or {}).get("kind") or "") if isinstance(payload, dict) else ""
        key = (
            diff,
            -float(cand.meta_score or 0.0),
            -float(cand.score or 0.0),
            0 if kind == "text_match" else 1,
            -len(cand.lines or []),
        )
        if best_key is None or key < best_key:
            best = (cand, payload)
            best_key = key
    return best if best is not None else (None, None)


def _dedup_rank(cand: OnlineCandidate, duration: float) -> tuple:
    """同歌词文本的重复候选里「留下谁」的排序（T176，纯函数）。

    源站返回顺序和本机时长没有任何关系，所以不能「先到先留」。依次比：
    已判优先（采用 / 已核实纯音乐）→ 分数 → 带时间轴 → 时长更接近本机 → 行数多。
    """
    return (
        bool(_is_preferred(cand)),
        float(cand.score or 0.0),
        bool(cand.timed),
        -_duration_diff(duration, cand.duration),
        len(cand.lines or []),
    )


def _score_candidate(cand: OnlineCandidate, hypotheses, duration: float) -> dict:
    """一个候选在全部元数据假设下的最佳成绩（T163）。

    返回 `meta` / `artist_ok` / `title_ratio` / `artist_sim` / `title` / `artist`
    （后两项是成绩最好的那条假设，别名采用时用来判断专辑印证与歌手写法）。
    """
    best = {
        "meta": 0.0, "artist_ok": False, "title_ratio": 0.0,
        "artist_sim": 0.0, "title": "", "artist": "",
    }
    for h_title, h_artist in hypotheses or []:
        meta, artist_ok = metadata_score(
            h_title, h_artist, duration, cand.title, cand.artist, cand.duration,
        )
        title_ratio = _title_match_ratio(h_title, h_artist, cand.title)
        if str(h_artist or "").strip():
            artist_sim, _ok = _artist_similarity(h_artist, cand.artist)
        else:
            artist_sim = 0.55            # 没有歌手：中性，不奖不罚
        if meta > best["meta"]:
            best = {
                "meta": meta, "artist_ok": bool(artist_ok), "title_ratio": title_ratio,
                "artist_sim": artist_sim, "title": str(h_title or ""),
                "artist": str(h_artist or ""),
            }
    return best


def _candidate_text(cand: OnlineCandidate) -> str:
    """候选的纯歌词文本（逐行拼回、**不带时间标签**，T163 文本参照比对用）。"""
    lines = [str(s).strip() for _t, s in cand.lines if str(s).strip()]
    if lines:
        return "\n".join(lines)
    return str(cand.text or "").strip()


def _candidate_is_instrumental(cand: OnlineCandidate) -> bool:
    """候选是不是「纯音乐声明」（T166 / T174，判据在 `lyrics.is_instrumental_placeholder`）。

    实测 LRCLIB 对纯音乐曲目有两种形态：① `plainLyrics` 写一句
    `This track is instrumental`；② `instrumental: true` 且没有任何歌词文本
    （`_fetch_lrclib` 会构造一个 `instrumental_declared=True` 的空文本候选）。
    两者都只是**源站声明**，不是歌词、也不等于已核实的结论；`instrumental_declared`
    与已经过门槛的 `instrumental` 都算声明来源。
    """
    if bool(getattr(cand, "instrumental_declared", False)):
        return True
    if bool(getattr(cand, "instrumental", False)):
        return True
    text = _candidate_text(cand)
    if not text.strip():
        return False
    return lrc.is_instrumental_placeholder(lrc.parse_plain(text))


def _reference_text(items: list[OnlineCandidate], infos: dict[int, dict]) -> str:
    """从第一轮候选里挑一份「像样的在线歌词文本」当参照（T163）。

    门槛是 `MEDIUM_CONFIDENCE`（低分候选不配当参照，免得把第二轮带偏）。
    """
    best, best_key = "", (-1.0, -1)
    for cand in items:
        info = infos.get(id(cand)) or {}
        if float(info.get("meta") or 0.0) < MEDIUM_CONFIDENCE:
            continue
        text = _candidate_text(cand)
        if not text.strip():
            continue
        key = (float(info.get("meta") or 0.0), len(text))
        if key > best_key:
            best, best_key = text, key
    return best


def _mark_alias_adopted(cand: OnlineCandidate, info: dict, note: dict) -> OnlineCandidate:
    """第二轮采用：打别名标记 + 结构化来源说明 + 分数抬到强匹配档（T163）。"""
    cand.alias_adopted = True
    cleaned = {k: v for k, v in (note or {}).items() if v not in ("", None)}
    if not info.get("artist_ok") and cand.artist:
        cleaned.setdefault("online_artist", cand.artist)
    cand.note = cleaned
    cand.score = max(float(cand.score or 0.0), STRONG_CONFIDENCE)
    return cand


def _mark_title_only_adopted(cand: OnlineCandidate, info: dict) -> OnlineCandidate:
    """第一轮「本机没有歌手标签」时采用：打 `title_only` 标记 + 来源说明（T165）。"""
    cand.title_only = True
    note = {"kind": "title_only"}
    if cand.artist:
        note["online_artist"] = cand.artist
    cand.note = {k: v for k, v in note.items() if v not in ("", None)}
    cand.score = max(float(cand.score or 0.0), STRONG_CONFIDENCE)
    return cand


def search_candidates(
    title: str,
    artist: str,
    duration: float,
    sources=None,
    *,
    path: str = "",
    timeout: float = HTTP_TIMEOUT,
    cancel=None,
    force: bool = False,
    stem: str = "",
    album: str = "",
) -> tuple[list[OnlineCandidate], list[str]]:
    """按标题 / 艺术家 / 时长查在线歌词；返回 (按分数从高到低, 出错信息)。

    **只走元数据**，不发送任何音频；缓存按「路径 + mtime + size + 源清单 + 文件名」
    记，同一首歌同一组源只查一次。单个源失败只记一条错误，不影响其余源。
    `force=True`（用户手动「重新生成」选了联网）跳过缓存读取，真的重新查一次；
    新结果仍写回缓存，之后的普通查询可以用上（T147）。
    `stem`（文件名主干）/ `album`（本机专辑标签）用于 T163 的元数据修复与第二轮印证，
    规则见模块文档字符串：第一轮 `(歌名, 歌手)` 直接采用，第二轮只用歌名查（参照文本 /
    专辑印证），两轮都没采用就交给本机识别融合。T165：本机完全没有歌手标签时第一轮只按
    歌名 + 时长采用（`title_only=True`）；歌名 / 歌手名按简体 → 繁体 → 原样发查询变体；
    每轮在全部合格候选里挑时长最接近本机时长的一档（`_pick_closest_duration()`）。
    """
    srcs = normalize_sources(sources if sources is not None else list(DEFAULT_SOURCES))
    errors: list[str] = []
    if not srcs:
        return [], errors
    key = _cache_key(path, title, artist, duration, srcs, stem=stem, album=album)
    if not force:
        hit = _cache_get(key)
        if hit is not None:
            return hit, errors
    hypotheses = metadata_hypotheses(title, artist, stem)
    if not hypotheses:
        fallback = clean_track_title(str(title or "").strip(), str(artist or "").strip())
        if fallback:
            hypotheses = [(fallback, str(artist or "").strip())]
    collected: list[OnlineCandidate] = []
    # T165：只有「全部假设都没有歌手」时才放宽第一轮采用条件（本机没有歌手标签）；
    # 标签 / 文件名能给出歌手时，仍要求歌手严格相似，避免拿同名别歌的歌词。
    artist_unknown = not any(str(a or "").strip() for _t, a in hypotheses)
    adopted: OnlineCandidate | None = None
    for sid in srcs:
        if callable(cancel) and cancel():
            return [], errors
        fetcher = _FETCHERS.get(sid)
        if fetcher is None:
            continue
        source_error = ""
        source_count = 0
        source_items: list[OnlineCandidate] = []
        infos: dict[int, dict] = {}
        tried: set[tuple[str, str]] = set()

        def fetch(q_title: str, q_artist: str) -> list[OnlineCandidate]:
            nonlocal source_error, source_count
            sig = (str(q_title or "").casefold(), str(q_artist or "").casefold())
            if sig in tried:
                return []
            tried.add(sig)
            if callable(cancel) and cancel():
                return []
            try:
                got = fetcher(q_title, q_artist, float(duration or 0.0), timeout=timeout)
            except Exception as exc:                 # noqa: BLE001 - 一个源 / 一个组合挂了继续试
                source_error = f"{sid}: {exc.__class__.__name__}: {exc}"
                return []
            out: list[OnlineCandidate] = []
            for cand in got or []:
                # T174：抓取器拿回来的 `instrumental=True` 只是**源站声明**，
                # 一律归到 `instrumental_declared`，结论由下面的 T166 门槛统一给出。
                if bool(getattr(cand, "instrumental", False)):
                    cand.instrumental_declared = True
                    cand.instrumental = False
                # 评分始终对着**本机元数据（含文件名修复后的假设）**算；
                # 查询用的单个歌手只是检索手段（T131）。
                info = _score_candidate(cand, hypotheses, duration)
                infos[id(cand)] = info
                cand.meta_score = round(float(info.get("meta") or 0.0), 4)
                cand.artist_match = bool(info.get("artist_ok"))
                cand.score = float(info.get("meta") or 0.0)
                source_count += 1
                collected.append(cand)
                source_items.append(cand)
                out.append(cand)
            return out

        def strict_ok(cand: OnlineCandidate) -> bool:
            """第一轮直接采用：带时间轴 + 歌名吻合 + 时长吻合 + 歌手严格相似（T163）。

            T165：本机完全没有歌手标签时（`artist_unknown`）不再要求歌手——只有歌名与
            时长能核对；一旦有歌手，仍然要歌手严格相似。
            """
            info = infos.get(id(cand)) or {}
            if not (
                bool(cand.timed)
                and _duration_close(duration, cand.duration)
                and float(info.get("title_ratio") or 0.0) >= TITLE_MATCH_MIN
            ):
                return False
            if artist_unknown:
                return True
            return (
                float(info.get("artist_sim") or 0.0) >= STRICT_ARTIST_MIN
                and bool(info.get("artist_ok"))
            )

        # ---- 第一轮：按每个 (歌名, 歌手) 假设查（整串 → 空格 → 逐个，简繁字形都试） ----
        for h_title, h_artist in hypotheses:
            if adopted is not None:
                break
            variants = script_query_variants(h_title, h_artist)
            if not variants and _norm(h_title):
                variants = [(h_title, "")]
            round1_pool: list[tuple[OnlineCandidate, dict | None]] = []
            for q_title, q_artist in variants:
                if callable(cancel) and cancel():
                    return [], errors
                got = fetch(q_title, q_artist)
                best_meta = 0.0
                best_timed_meta = 0.0
                for cand in got:
                    info = infos.get(id(cand)) or {}
                    meta = float(info.get("meta") or 0.0)
                    best_meta = max(best_meta, meta)
                    if cand.timed:
                        best_timed_meta = max(best_timed_meta, meta)
                    if strict_ok(cand):
                        round1_pool.append((cand, None))
                # 这一组合里拿到合格候选：停在这里（简体查得到就不查繁体 / 原样），
                # 再从本轮全部合格候选里挑时长最接近本机时长的一档（T165）。
                if round1_pool:
                    picked, _payload = _pick_closest_duration(round1_pool, duration)
                    if picked is not None:
                        if artist_unknown:
                            adopted = _mark_title_only_adopted(
                                picked, infos.get(id(picked)) or {}
                            )
                        else:
                            adopted = picked
                    break
                # 这个组合已经拿到「像样且带时间轴」的候选就不再用其他歌手名重复请求；
                # 只有纯文本时继续试下一个歌手名（多歌手标签），别让一个纯文本候选
                # 挡掉后面可能存在的带时间轴版本（T131）。
                if best_meta >= MEDIUM_CONFIDENCE and best_timed_meta >= MEDIUM_CONFIDENCE:
                    break

        # ---- 第二轮：第一轮没采用才发；只用歌名查（不带歌手） ----
        if adopted is None:
            reference = _reference_text(source_items, infos)
            titles: list[str] = []
            seen_titles: set[str] = set()
            for h_title, _h_artist in hypotheses:
                cleaned = clean_track_title(h_title, "")
                # T165：歌名的简繁字形都试（按查询字符串去重，不能用会统一字形的 _cmp_text）
                for variant in title_script_variants(cleaned):
                    key_t = variant.casefold()
                    if variant and key_t and key_t not in seen_titles:
                        seen_titles.add(key_t)
                        titles.append(variant)
            for q_title in titles:
                if callable(cancel) and cancel():
                    return [], errors
                got = fetch(q_title, "")
                # 简体字形已经拿到「够像样且带时间轴」的候选，就不再查繁体 / 原样变体
                if any(
                    bool(c.timed)
                    and _duration_close(duration, c.duration)
                    and float((infos.get(id(c)) or {}).get("title_ratio") or 0.0) >= TITLE_MATCH_MIN
                    and float((infos.get(id(c)) or {}).get("meta") or 0.0) >= MEDIUM_CONFIDENCE
                    for c in got
                ):
                    break
            # 评估：本轮里所有带时间轴的候选（含第一轮拿到的）按「参照文本」或
            # 「歌手别名 + 专辑印证」采用；全部合格的候选里挑时长最接近的一档（T165），
            # 一条都不过就一个都不采用（T163）。
            ranked = sorted(
                source_items,
                key=lambda c: (float(c.score or 0.0), bool(c.timed)),
                reverse=True,
            )
            pool: list[tuple[OnlineCandidate, dict | None]] = []
            for cand in ranked:
                if not cand.timed or not _duration_close(duration, cand.duration):
                    continue
                info = infos.get(id(cand)) or {}
                if float(info.get("title_ratio") or 0.0) < TITLE_MATCH_MIN:
                    continue
                note: dict | None = None
                if reference:
                    sim = text_similarity(reference, _candidate_text(cand))
                    if sim >= TEXT_MATCH_MIN:
                        note = {"kind": "text_match", "online_artist": cand.artist,
                                "match": round(sim, 3)}
                if note is None:
                    local_artist = str(info.get("artist") or "").strip()
                    if (
                        float(info.get("artist_sim") or 0.0) >= ALIAS_ARTIST_MIN
                        and album_corroborates(cand.album, local_artist, album)
                    ):
                        note = {"kind": "alias_artist", "online_artist": cand.artist,
                                "album": cand.album}
                if note is not None:
                    pool.append((cand, note))
            if pool:
                picked, note = _pick_closest_duration(pool, duration)
                if picked is not None:
                    adopted = _mark_alias_adopted(
                        picked, infos.get(id(picked)) or {}, note or {},
                    )
        # ---- T166：候选内容只是一句「纯音乐声明」（LRCLIB 给纯音乐的记录写着
        # `This track is instrumental`）：真正的歌词一条都没采用到，而本机元数据
        # （歌名吻合 + 时长差在宽松容差内）能对上这条记录时，把它当作「这首歌是纯音乐」
        # 的结论；不标的话会接着跑本机识别，纯钢琴曲上 Whisper 会编出整屏幻觉歌词。
        if adopted is None:
            inst_pool: list[tuple[OnlineCandidate, dict | None]] = []
            for cand in source_items:
                if not _candidate_is_instrumental(cand):
                    continue
                info = infos.get(id(cand)) or {}
                if float(info.get("title_ratio") or 0.0) < TITLE_MATCH_MIN:
                    continue
                if not _duration_close(
                    duration, cand.duration,
                    tolerance=INSTRUMENTAL_DURATION_TOLERANCE,
                ):
                    continue
                inst_pool.append((cand, None))
            if inst_pool:
                picked, _payload = _pick_closest_duration(inst_pool, duration)
                if picked is not None:
                    # T174：只有过了「没采用到真歌词 + 歌名吻合 + 5 秒时长容差」这道门，
                    # 才把源站声明升级为**已核实结论**（主窗口还要再经 T175 本地抽样复核）。
                    picked.instrumental_declared = True
                    picked.instrumental = True
                    note_inst = {"kind": "instrumental"}
                    if picked.artist:
                        note_inst["online_artist"] = picked.artist
                    picked.note = note_inst
                    picked.score = max(float(picked.score or 0.0), STRONG_CONFIDENCE)
                    adopted = picked
        if source_count == 0 and source_error:
            errors.append(source_error)
    # T176：一份歌词文本在源站常常对应好几个不同时长的压制版本（实测《示例歌名庚》按
    # 「歌名 + 歌手」查回来 20 条，其中 10 条带时间轴的歌词文本一模一样，时长 202~215 秒
    # 不等）。旧写法「先到先留」留下了列表第一条（202 秒，离本机 211.55 秒差 9.5 秒，
    # 过不了 2.5 秒的采用门槛），把后面真正对得上的 211 秒那条当重复丢掉了 ——
    # 第一轮其实已经挑中了合格候选，返回给主窗口的列表里却没有它，只能退化成
    # 「纯文本 + 几分钟本机识别」。现在同文本重复时**留下更像本机这一版的那条**，
    # 并且已经判为采用的那一条永远不许被去重掉。
    seen_at: dict[tuple, int] = {}
    unique: list[OnlineCandidate] = []
    for cand in collected:
        sig = (cand.source, _norm(cand.title), _norm(cand.artist), _norm(cand.text)[:120])
        pos = seen_at.get(sig)
        if pos is None:
            seen_at[sig] = len(unique)
            unique.append(cand)
            continue
        if cand is adopted or _dedup_rank(cand, duration) > _dedup_rank(unique[pos], duration):
            unique[pos] = cand
    _apply_cross_source_consistency(unique)
    # T165：已被判为直接采用的候选排在前面（不再被行数更多的同名候选顶掉）
    # T166：标记为纯音乐的候选同样排在前面
    unique.sort(
        key=lambda c: (bool(_is_preferred(c)), c.score, c.timed, len(c.lines)),
        reverse=True,
    )
    preferred = best_candidate(unique)
    if preferred is not None:
        ordered = [preferred] + [c for c in unique if c is not preferred]
    else:
        ordered = unique
    result = ordered[:MAX_CANDIDATES]
    _cache_put(key, result)
    return result, errors


# ------------------------------------------------------------------ 时间轴 / 融合
def _clean_segments(segments) -> list[tuple[float, str]]:
    out: list[tuple[float, str]] = []
    for item in segments or []:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            continue
        try:
            t = max(0.0, float(item[0]))
        except (TypeError, ValueError):
            continue
        text = str(item[1] or "").strip()
        if text:
            out.append((t, text))
    out.sort(key=lambda row: row[0])
    return out


def _match_pairs(
    online_lines: list[tuple[float, str]],
    asr_lines: list[tuple[float, str]],
    *,
    threshold: float = LINE_MATCH_THRESHOLD,
) -> list[tuple[int, int, float]]:
    """按顺序做加权 LCS 对齐，返回 [(asr_idx, online_idx, 相似度), …]。"""
    n, m = len(asr_lines), len(online_lines)
    if not n or not m:
        return []
    sim = [[0.0] * m for _ in range(n)]
    for i, (_t, atext) in enumerate(asr_lines):
        for j, (_t2, otext) in enumerate(online_lines):
            s = text_similarity(atext, otext)
            if s >= threshold:
                sim[i][j] = s
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        row, prev = dp[i], dp[i - 1]
        for j in range(1, m + 1):
            best = prev[j] if prev[j] >= row[j - 1] else row[j - 1]
            s = sim[i - 1][j - 1]
            if s > 0.0 and prev[j - 1] + s > best:
                best = prev[j - 1] + s
            row[j] = best
    pairs: list[tuple[int, int, float]] = []
    i, j = n, m
    while i > 0 and j > 0:
        s = sim[i - 1][j - 1]
        if s > 0.0 and abs(dp[i][j] - (dp[i - 1][j - 1] + s)) < 1e-9:
            pairs.append((i - 1, j - 1, s))
            i -= 1
            j -= 1
        elif dp[i - 1][j] >= dp[i][j - 1]:
            i -= 1
        else:
            j -= 1
    pairs.reverse()
    return pairs


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _mad(values: list[float], center: float) -> float:
    if not values:
        return 0.0
    return _median([abs(v - center) for v in values])


def align_timed_to_asr(
    online_lines: list[tuple[float, str]],
    asr_segments,
) -> dict | None:
    """同歌手 / 同一版时，用本地 ASR 锚点求一个**全局时间偏移**。

    返回 None 表示"锚点不足 / 偏移乱跳"，调用方应改走时间轴重建。
    """
    asr_lines = _clean_segments(asr_segments)
    if len(asr_lines) < 2 or len(online_lines) < 2:
        return None
    pairs = _match_pairs(online_lines, asr_lines, threshold=LINE_MATCH_THRESHOLD)
    if len(pairs) < 2:
        return None
    offsets = [asr_lines[i][0] - online_lines[j][0] for i, j, _s in pairs]
    med = _median(offsets)
    spread = _mad(offsets, med)
    matched_ratio = len(pairs) / max(1, min(len(asr_lines), len(online_lines)))
    if abs(med) > TIMING_OFFSET_MAX or spread > TIMING_MAD_MAX:
        return None
    if len(pairs) < 3 and matched_ratio < 0.35:
        return None
    shift = med if abs(med) >= TIMING_SHIFT_MIN else 0.0
    lines = [(max(0.0, float(t) + shift), str(s)) for t, s in online_lines]
    return {
        "lines": lines,
        "offset": round(shift, 3),
        "matches": len(pairs),
        "mad": round(spread, 3),
        "shifted": bool(shift),
    }


def _read_rate(text: str) -> float:
    norm = _norm(text)
    cjk = len(_CJK.findall(norm))
    return CHARS_PER_SECOND_CJK if cjk >= max(2, len(norm) // 3) else CHARS_PER_SECOND_LATIN


def _spread_timing(
    online_lines: list[tuple[float, str]],
    asr_lines: list[tuple[float, str]],
    duration: float = 0.0,
) -> list[tuple[float, str]]:
    """没有任何匹配锚点时：按字数在本地识别的起止范围内铺开（不冒充在线时间轴）。"""
    if not online_lines:
        return []
    start = asr_lines[0][0] if asr_lines else 0.0
    last = asr_lines[-1][0] if asr_lines else 0.0
    end = max(last, float(duration or 0.0) * 0.92)
    if end <= start:
        end = start + max(4.0, sum(_char_weight(s) for _t, s in online_lines) / CHARS_PER_SECOND_CJK)
    weights = [_char_weight(s) for _t, s in online_lines]
    total = sum(weights) or 1.0
    cursor = start
    out: list[tuple[float, str]] = []
    for (_t, text), weight in zip(online_lines, weights):
        out.append((max(0.0, cursor), text))
        cursor += (end - start) * (weight / total)
    return out


def rebuild_timing(
    online_lines: list[tuple[float, str]],
    asr_segments,
    *,
    duration: float = 0.0,
) -> dict | None:
    """按本地 ASR 锚点重建整份歌词的时间轴（翻唱 / 纯文本 / 在线时间轴对不上时用）。"""
    asr_lines = _clean_segments(asr_segments)
    if not online_lines or not asr_lines:
        return None
    pairs = _match_pairs(online_lines, asr_lines, threshold=ANCHOR_MATCH_THRESHOLD)
    if not pairs:
        return {
            "lines": _spread_timing(online_lines, asr_lines, duration),
            "matches": 0,
            "source": "asr_spread",
        }
    anchors: dict[int, float] = {}
    for i, j, _s in pairs:
        anchors.setdefault(j, float(asr_lines[i][0]))
    n = len(online_lines)
    weights = [_char_weight(s) for _t, s in online_lines]
    times: list[float | None] = [None] * n
    for j, t in anchors.items():
        times[j] = t
    anchor_idx = sorted(anchors)

    def fill(lo: int, hi: int, t0: float, t1: float) -> None:
        if hi < lo:
            return
        total = sum(weights[lo:hi + 1]) or 1.0
        acc = 0.0
        for idx in range(lo, hi + 1):
            if times[idx] is not None:
                acc += weights[idx]
                continue
            times[idx] = max(0.0, t0 + (t1 - t0) * (acc / total))
            acc += weights[idx]

    first = anchor_idx[0]
    if first > 0:
        fill(0, first - 1, 0.0, max(0.0, anchors[first]))
    for a, b in zip(anchor_idx, anchor_idx[1:]):
        if b - a > 1:
            fill(a + 1, b - 1, anchors[a], max(anchors[a], anchors[b]))
    last_i = anchor_idx[-1]
    cursor = float(anchors[last_i])
    for idx in range(last_i + 1, n):
        cursor += weights[idx] / _read_rate(online_lines[idx][1])
        times[idx] = cursor
    prev = -1.0
    out: list[tuple[float, str]] = []
    for idx, (_t, text) in enumerate(online_lines):
        value = times[idx] if times[idx] is not None else prev + 0.2
        value = max(0.0, float(value), prev)
        prev = value
        out.append((value, text))
    return {"lines": out, "matches": len(pairs), "source": "asr_anchors"}


@dataclass
class MergeResult:
    """在线文本 + 本地时间轴 / 全局偏移校准的结果。"""

    adopted: bool = False
    timed: bool = False
    lines: list[tuple[float, str]] = field(default_factory=list)
    confidence: float = 0.0
    text_source: str = "online"
    timing_source: str = ""          # online / online_shifted / asr_anchors / asr_spread / plain
    provider: str = ""
    timing_offset: float = 0.0
    reason: str = ""                 # adopted / low_confidence / cover_needs_anchors / no_anchors / empty
    asr_similarity: float = 0.0
    meta_score: float = 0.0
    # T163：第二轮（别名 / 参照文本）采用的说明，写进 `lyrics_store` 记录，来源行显示。
    note: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "adopted": self.adopted,
            "timed": self.timed,
            "lines": [[float(t), str(s)] for t, s in self.lines],
            "confidence": self.confidence,
            "text_source": self.text_source,
            "timing_source": self.timing_source,
            "provider": self.provider,
            "timing_offset": self.timing_offset,
            "reason": self.reason,
            "asr_similarity": self.asr_similarity,
            "meta_score": self.meta_score,
            "note": dict(self.note or {}),
        }


def _candidate_lines(cand: OnlineCandidate) -> list[tuple[float, str]]:
    lines = [(max(0.0, float(t)), str(s).strip()) for t, s in cand.lines if str(s).strip()]
    return lines or [(0.0, s.strip()) for s in str(cand.text or "").splitlines() if s.strip()]


def adopt_timed_candidate(cand: OnlineCandidate) -> MergeResult:
    """不跑本机识别时直接采用在线时间轴（仅限元数据强匹配的同歌手版本）。

    T163：第二轮被「参照文本 / 专辑印证」采用的候选（`alias_adopted=True`）不再
    要求 `meta_score >= STRONG_CONFIDENCE` —— 歌手名写法不同的元数据分永远到不了
    强匹配档，采用它的依据已经换成歌词文本 / 专辑印证。
    T165：本机没有歌手标签、第一轮按歌名 + 时长采用的候选（`title_only=True`）同样
    不受 `meta_score` / 歌手匹配门槛限制。
    T174：纯音乐声明（`_candidate_is_instrumental()`）无论是否已核实都不当歌词采用。
    """
    if _candidate_is_instrumental(cand):
        return MergeResult(reason="instrumental", provider=cand.source,
                           note=dict(cand.note or {}))
    lines = _candidate_lines(cand)
    if not lines:
        return MergeResult(reason="empty", provider=cand.source)
    meta = float(cand.score or cand.meta_score or 0.0)
    timed = bool(cand.timed)
    adopted_flag = _is_adopted(cand)
    trusted = bool(cand.artist_match or adopted_flag or not cand.artist)
    strong = meta >= STRONG_CONFIDENCE or adopted_flag
    ok = strong and timed and trusted
    return MergeResult(
        adopted=ok,
        timed=timed,
        lines=lines if timed else [(0.0, s) for _t, s in lines],
        confidence=round(meta, 3),
        timing_source="online" if timed else "plain",
        provider=cand.source,
        reason="adopted" if ok else "needs_asr",
        meta_score=round(meta, 3),
        note=dict(cand.note or {}),
    )


def merge_with_asr(
    candidate,
    asr_segments,
    *,
    duration: float = 0.0,
) -> MergeResult:
    """把在线候选与本地 ASR 结果融合：文本用在线歌词，时间轴用本地锚点校准 / 重建。"""
    cand = candidate_from_dict(candidate)
    if cand is None:
        return MergeResult(reason="empty")
    if _candidate_is_instrumental(cand):
        # T174：纯音乐声明（含已核实结论）永远不当歌词融合，哪怕 ASR 为空。
        return MergeResult(reason="instrumental", provider=cand.source,
                           note=dict(cand.note or {}))
    lines = _candidate_lines(cand)
    if not lines:
        return MergeResult(reason="empty", provider=cand.source)
    meta = float(cand.score or cand.meta_score or 0.0)
    asr_lines = _clean_segments(asr_segments)
    online_text = " ".join(s for _t, s in lines)
    asr_text = " ".join(s for _t, s in asr_lines)
    sim = text_similarity(online_text, asr_text) if asr_lines else 0.0
    confidence = max(0.0, min(1.0, 0.65 * meta + 0.35 * sim))
    base = MergeResult(
        confidence=round(confidence, 3),
        provider=cand.source,
        asr_similarity=round(sim, 3),
        meta_score=round(meta, 3),
        note=dict(cand.note or {}),
    )
    adopted_flag = _is_adopted(cand)
    if confidence < MEDIUM_CONFIDENCE and meta < MEDIUM_CONFIDENCE and not adopted_flag:
        base.reason = "low_confidence"
        return base
    # T163：歌手没有严格匹配（也不是别名采用）时，在线文本必须跟本机识别文本
    # 有一定相似度才保留，否则宁可用本机识别结果，也不能拿错歌的歌词覆盖。
    if (
        asr_lines
        and not cand.artist_match
        and not adopted_flag
        and sim < ASR_TEXT_MIN_SIM
    ):
        base.reason = "low_confidence"
        return base
    if not asr_lines:
        strong = meta >= STRONG_CONFIDENCE or adopted_flag
        if strong and (cand.artist_match or adopted_flag or not cand.artist):
            base.adopted = True
            base.timed = bool(cand.timed)
            base.lines = lines if cand.timed else [(0.0, s) for _t, s in lines]
            base.timing_source = "online" if cand.timed else "plain"
            base.reason = "adopted"
        else:
            base.reason = "no_anchors" if cand.timed else "needs_asr"
        return base
    if cand.timed:
        if (cand.artist_match or adopted_flag) and meta >= MEDIUM_CONFIDENCE:
            aligned = align_timed_to_asr(lines, asr_lines)
            if aligned is not None:
                base.adopted = True
                base.timed = True
                base.lines = aligned["lines"]
                base.timing_source = "online_shifted" if aligned["shifted"] else "online"
                base.timing_offset = float(aligned.get("offset") or 0.0)
                base.reason = "adopted"
                return base
        if not (cand.artist_match or adopted_flag) and meta < STRONG_CONFIDENCE:
            rebuilt = rebuild_timing(lines, asr_lines, duration=duration)
            if rebuilt is not None and confidence >= MEDIUM_CONFIDENCE:
                base.adopted = True
                base.timed = True
                base.lines = rebuilt["lines"]
                base.timing_source = rebuilt["source"]
                base.reason = "adopted"
                return base
            base.reason = "cover_needs_anchors"
            return base
        rebuilt = rebuild_timing(lines, asr_lines, duration=duration)
        if rebuilt is not None and confidence >= MEDIUM_CONFIDENCE:
            base.adopted = True
            base.timed = True
            base.lines = rebuilt["lines"]
            base.timing_source = rebuilt["source"]
            base.reason = "adopted"
            return base
        base.reason = "cover_needs_anchors"
        return base
    if confidence >= MEDIUM_CONFIDENCE:
        rebuilt = rebuild_timing(lines, asr_lines, duration=duration)
        if rebuilt is not None:
            base.adopted = True
            base.timed = True
            base.lines = rebuilt["lines"]
            base.timing_source = rebuilt["source"]
            base.reason = "adopted"
            return base
    base.reason = "low_confidence"
    return base


def result_to_lyrics(result: MergeResult) -> lrc.Lyrics:
    """把融合结果转回 `lyrics.Lyrics`（主窗口序列化 / 显示用）。"""
    lines = [lrc.LyricLine(float(t), str(s)) for t, s in result.lines if str(s).strip()]
    return lrc.Lyrics(lines=lines, timed=bool(result.timed and lines), source=result.provider)
