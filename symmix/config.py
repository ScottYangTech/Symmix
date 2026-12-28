"""配置持久化：程序目录下的 config.json（便携，拷走即用）。"""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile

from . import zhconv


def app_dir() -> str:
    """程序的「便携目录」：`config.json` / `cache.json` / 崩溃日志都写在这里。

    源码运行时就是项目根目录。**打包成 exe 后必须改成 exe 自己所在的文件夹**：
    PyInstaller 单文件模式会把代码解压到 `%TEMP%\\_MEIxxxx` 再运行，`__file__`
    指向的是那个临时目录 —— 每次启动都是新的、退出就被删掉，照着它写配置等于
    「每次都从头开始」：目录清单没了、音量回去了、主题也回去了（T41）。
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


APP_DIR = app_dir()

# 用户交互数据（备注 / 收藏 / 歌词 / 标签修复备份）统一放在程序根目录下的 `data\`，
# `config.json` / `cache.json` / 崩溃日志仍留在程序根目录（用户可手改、可一眼找到）。
# base 参数给"配置文件所在目录"用：测试把 config.json 放临时目录时，data 也跟着过去，
# 绝不碰真实程序目录（不变量 24 / 32）。
DATA_DIRNAME = "data"


def data_dir(base: str | None = None) -> str:
    """用户数据目录：`<base>\\data`；未给 base 时用 `app_dir()`（程序根目录）。"""
    return os.path.join(base or app_dir(), DATA_DIRNAME)

# 几个数字参数的**合理范围**：下界不是 0、上界不是"足够大"，一律在这里定义，
# 设置窗口的数字框（setRange）、主窗口的夹值、测试都从这取，别各写一份。
# 为什么不让用户填到极大：填成 600 秒换一张图、8192 MB 内存，等于把一个"选项"
# 变成"事故"——用户根本不知道那是什么概念（T68）。
IMAGE_INTERVAL_MIN, IMAGE_INTERVAL_MAX = 1.0, 60.0      # 秒：看照片 1~60 秒一张
# 左下角状态栏回执的停留时间（秒）：默认 10，范围 6~60。
# **上界只到 60**（用户反馈）：回执是"说完就走"的一行字，能停两分钟就等于常驻；
# 真需要长时间看的内容（目录连不上 / 扫描出错）由出错类提示自己钉住，不靠这个值。
# **不给 0**："一直显示到下一个操作"会把这行永远钉在屏幕上，用户设一次就再也收不回去
# （出错类提示的"钉住"是程序自己用 `set_status(..., seconds=0)` 做的，不是配置项）。
# 下界 6 秒（用户定的 6~60）：再短就没看完就收走了，回执等于白写。
# **默认 10 秒**（用户定的，T110）：物化 / 扫描这类回执可能折成两行，8 秒读不完。
STATUS_SECONDS = 10.0
STATUS_SECONDS_MIN = 6.0
STATUS_SECONDS_MAX = 60.0
# 长音频闸门（分钟数 / 内存预算）：60~600 分钟 ≤ 4 GB。下限抬到 60 分钟（用户定的）：
# 不到一小时的曲子本来就该完整播放，设成 5 分钟只会把正常专辑曲目挡在门外。
TRACK_MINUTES_MIN, TRACK_MINUTES_MAX = 60, 600
TRACK_MEMORY_MIN, TRACK_MEMORY_MAX = 256, 4096
# 波形「随机」换色的间隔（秒）：默认 8，范围 1~60。
# **下限放到 1 秒**（用户点名要看"1 秒换一个色"是什么样）：这里只负责不越界，
# 真填 1 秒会不会眼花由用户自己决定 —— 设置窗口里那句提示写清了"选了「随机」才生效"。
WAVE_RANDOM_SECONDS = 8.0
WAVE_RANDOM_MIN, WAVE_RANDOM_MAX = 1.0, 60.0
# 「对比」同屏几条波形：2~5，默认 2（T155）。
# **下限是 2 而不是 1**：只留 1 条时屏幕上只有正在播放那条、没有"可比的第二首"，
# 可界面仍会切成对比模式那套较小的行高 —— 看起来像"对比开了却没生效"。
# 上限收到 5：2~3 条时每行可以画得更大、更容易看清波形起伏；4~5 条回到常规行高。
# 右键「跟当前播放音乐比对 / 对比这 N 个音乐」的临时会话不受这个默认值影响，
# 也**绝不改写**这里保存的默认条数（见不变量 44）。
COMPARE_ROWS_MIN, COMPARE_ROWS_MAX = 2, 5
COMPARE_ROWS_DEFAULT = 2
# 同时最多跑几路本机歌词识别（1~5，默认 2）：切歌后未完成的那首继续在后台跑，
# 新歌也立刻开一路 —— 1 路会排队等前面几分钟，5 路每路约 2.3 GB 内存（峰值）太吃机器。
LYRICS_PARALLEL_DEFAULT = 2
LYRICS_PARALLEL_MIN, LYRICS_PARALLEL_MAX = 1, 5
# 同时最多几路联网歌词搜索（1~5，默认 2）：联网只查 LRCLIB（自动等待后查一次，
# 也可在「重新生成」手动选择），每次 HTTP 请求之间还有全局限流（LRCLIB 约 90 次/分钟）。
# 并发只用来兜住极端情况，默认 2、上限 5 足够，
# 不要再把并发开大 —— 公共 API 的限流要自己守。
LYRICS_ONLINE_PARALLEL_DEFAULT = 2
LYRICS_ONLINE_PARALLEL_MIN, LYRICS_ONLINE_PARALLEL_MAX = 1, 5
# 歌词「自动获取」的等待时间（秒）：默认 15，范围 10~30（用户定的）。
# 没歌词的歌不再切过去就立刻联网 / 跑本机识别：先只显示一句倒计时提示，按**实际播放时间**
# 累计满这么久才开始自动流程（暂停冻结、切歌 / 停止清零）。本地没有歌词时先联网查 LRCLIB，
# 再本机识别；本地有多份时到点只询问当前曲目。
LYRICS_START_DELAY = 15
LYRICS_START_DELAY_MIN, LYRICS_START_DELAY_MAX = 10, 30
# 本机识别用的设备（T126）：`"cpu"`（默认，所有机器都能跑）/ `"gpu"`（NVIDIA CUDA，
# 比 CPU 快很多；只有探测到可用 NVIDIA 显卡时才提供这个选项）。手改越界一律回 CPU。
LYRICS_DEVICE_DEFAULT = "cpu"
LYRICS_DEVICES = ("cpu", "gpu")


def clamp_number(value, *, low, high, fallback):
    """把来自配置文件 / 界面的数字夹进 `[low, high]`。

    非数字（手改 config.json 写了个字符串）一律退回 `fallback` ——
    绝不把坏值直接塞进 `int()` 里炸掉启动流程。
    """
    try:
        return max(low, min(high, float(value)))
    except (TypeError, ValueError):
        return max(low, min(high, float(fallback)))

DEFAULTS: dict = {
    "version": 29,
    # 目录条目：{"path": "...", "enabled": True}
    "music_dirs": [],
    "image_dirs": [],
    "volume": 0.85,
    "play_mode": "shuffle",
    # 默认可视化：scope = A 实时波形（示波器）/ spectrum = B 频谱柱（Winamp）。
    # 默认给 **spectrum 频谱**：这台播放器本来就是"向 Winamp 致敬"，
    # 频谱柱才是那个年代一眼认得出的东西（用户点名的，T71）。
    "viz_mode": "spectrum",
    # 波形配色预设（名字见 theme.WAVE_PRESETS）：动态波形 / 整曲波形（含「对比」面板）
    # 各自独立。**默认三颗都是「随机（默认）」**（用户点名要的：缺省就自己换色，
    # 效果比固定一种好看）：到点从 18 个预设里重抽，抽到的那个不落盘。
    # 想固定一个色也行，设置窗口里挑就是了。
    "viz_color_wave": "random",
    "viz_color_bar": "random",
    # 波形颜色 / 界面强调色都可以设成 `"random"`（哨兵值，见 theme.RANDOM_PRESET）：到点从
    # 18 个预设里重抽一个。抽到的是哪一个**不落盘** —— 存了就不是"随机"了。
    # 间隔 1~60 秒、默认 8 秒（`WAVE_RANDOM_SECONDS/MIN/MAX`）。
    "viz_random_seconds": WAVE_RANDOM_SECONDS,
    # 界面强调色（播放键、音量条已播部分、勾选框、列表选中底纹）：同样是预设名。
    # 和波形配色分开存：波形可以有别的偏好，按钮不必跟着变。
    # 注意它**也**能设成「随机」，代价是每换一次都要整窗重套一遍 QSS（~4 ms，见 T72），
    # 所以间隔填 1 秒时音乐可能会被听出一顿 —— 用户自己选的值，不去阻止。
    "ui_accent": "random",
    # 界面主题：dark = 暗色（默认，原来的样子）/ light = 亮色（白底）。
    # 只给两套、不给自由配色 —— 波形色是和底色一起验过对比度的（见 theme.py 开头）。
    # 认不出的值退回暗色（theme.normalize_mode），所以老配置不用迁移。
    "ui_theme": "dark",
    # 音频输出设备：""=跟随系统默认；否则是 "主机API|设备名"（见 symmix/audio_devices.py）。
    # 存名字而不是索引：插拔设备后 PortAudio 的设备索引会整体偏移。
    "audio_device": "",
    "image_interval": 4.0,        # 秒（1~60，见 IMAGE_INTERVAL_MIN/MAX）
    # 可选值见 ui/slideshow.py 的 TRANSITIONS（随机 + 18 种真实切换，默认 random = 每张抽一种）
    "image_transition": "random",
    "image_fit": "contain",       # contain=完整显示整张图 / cover=铺满并裁切
    "image_random": True,
    # 图片缓存与预解码（用户要求"前后翻都缓存、且缓存张数可见可调"）：
    # image_cache = 最多记住多少张已缩放好的图（每张 ≈ 窗口面积 × 4 字节，约 2~3 MB）；
    # image_prefetch = 0 关闭 / 1 只提前解码下一张 / 2 下一张 + 上一张。
    # 预热只写缓存、不动播放顺序（见 slideshow._prefetch_next / T57），所以调大只有好处。
    "image_cache": 8,
    "image_prefetch": 2,
    "show_playlist": True,
    # 「对比」开关：默认关闭。关着只有正在播放的整曲波形（界面宽松），
    # 打开后下方再显示「正在播放 + 接下来 5 首」共 6 条波形，便于比对响度。
    "compare_mode": False,
    # 「对比」打开时一共同屏几条波形（2~5，默认 2，T155）：2 = 1 播 + 1 比，
    # 5 = 1 播 + 4 比。**下限是 2 不是 1**（用户定的）：设成 1 屏幕上就没有"可比的第二首"了，
    # 可界面仍会切成对比模式那套较小的行高，看着像"对比开了却没生效"。
    "compare_rows": COMPARE_ROWS_DEFAULT,
    # 主播放列表排序（只改变列表显示顺序）：default = 目录 + 文件名；其余按标题 / 艺术家 /
    # 时长 / 唱片集 / 流派 / 年份。**自建歌单永远保持用户拖动出来的顺序**，这里的值不作用于歌单。
    "playlist_sort": "default",
    # 排序方向：False = 正序（↑，默认）/ True = 倒序（↓）；同样只作用于「全部 / 收藏」视图。
    "playlist_sort_desc": False,
    # 可选扩展音频格式（m4a / aac / wma / ape 等）走 FFmpeg 解码（默认关）：
    # 打开后首次自动下载 FFmpeg 到 <程序目录>\\extras\\ffmpeg；关着时这些文件照旧跳过并提示。
    "extended_audio_enabled": False,
    # 扩展格式「现在支持 N 个文件」的统计是否已经报告过；升级前就开着开关的人
    # 第一次重扫也会看到一次，之后不再重复弹。
    "extended_audio_stats_seen": False,
    # 界面语言：zh = 中文（默认）/ en = English。运行期可随时切换，提示语同步跟着换。
    "language": "zh",
    # 左下角状态栏里那些「操作回执」停留多久（秒），到点自动收起那一行。
    # 范围 6~60（`STATUS_SECONDS_MIN/MAX`）：**不再支持 0 = 常驻** —— 设成 0 就再也收不回去。
    # 出错类提示**不受这个值影响**（程序自己用 `seconds=0` 钉住），
    # 免得"删除失败 · 文件还在硬盘上"这种话自己消失。
    "status_seconds": STATUS_SECONDS,
    # 长音频闸门：整曲解码进内存 ≈ 10.6 MB/分钟（44.1 kHz 立体声），所以"能放多长"
    # 由**内存**决定。两个值取小者生效：分钟数直观、内存上限才是真约束。
    # 默认 180 分钟 + 2048 MB → 2048 MB 约够 200 分钟，所以默认由"180 分钟"说话
    # （和以前写死的 3 小时一致）；机器内存吃紧时把 MB 调小即可。
    # 范围：分钟 5~600、内存 256~4096 MB（`TRACK_MINUTES_MIN/MAX` / `TRACK_MEMORY_MIN/MAX`）——
    # 再往上就不是"保护内存"，而是把整台机器拖死。
    # 超过上限的曲目会红字说明并自动跳下一首；达到上限一半的会在标题旁标一句
    # 「长音频 · 约占多少 MB」（不阻止播放）。改这两个值不用升 version。
    "max_track_minutes": 180,
    "max_track_memory_mb": 2048,

    # 「移动文件」：关掉时播放列表不显示移动按钮；打开时必须指定一个有效目录
    "move_enabled": False,
    "move_dir": "",
    # 「我的收藏」视图（T86）：True = 音乐列表 / 图片墙**只显示收藏的那些**。
    # 这是**视图**开关，不改任何文件：收藏本身是一份路径白名单
    # （`favorites.json`，见 symmix/favorites.py），两种视图共用同一份清单，
    # 切回「全部」只是把清单换回去，不会重新洗牌出"另一套"收藏。
    # 两个键分开记：音乐切回全部时图片墙不该跟着变（用户的要求是两边各管各的）。
    "favorites_only_music": False,
    # 当前正在看的自建歌单 id（空串 = 全部视图）。歌单本身存在 `data\playlists.json`；
    # 这里只记"上次看的是哪一张"，和 `favorites_only_music` 互斥（切歌单会清收藏开关）。
    "active_playlist_id": "",
    "favorites_only_image": False,
    # 「只看备注」（T140）：True = 图片墙只显示 `notes.json` 里有文字备注的那些。
    # 和 `favorites_only_image` **互斥**（T140 修订）：三种筛选只有全部 / 只看收藏 /
    # 只看备注，不存在"收藏且有备注"的交集；手改配置两个都写 true 时以只看备注为准。
    # 备注本身是用户数据，存在独立的 `notes.json` 里（见 symmix/notes.py）；
    # 这个键只记"上次是不是只看有备注的"，切视图不重扫磁盘。
    "notes_only_image": False,
    # 「物化收藏」的两个目标目录（T99）：把收藏的歌 / 图**拷贝**到用户自己挑的
    # 两个目录里（`symmix/materialize.py`），源文件一个字节都不动。
    # 为什么分开给两个、而不是一个根目录 + 程序建 `音乐/` `图片/` 子目录：
    # 路径是用户自己的资料（一个可能在曲库旁边、一个在 NAS 上），替他决定位置
    # 只会多出两个他不知道在哪的文件夹（用户点名要的形态）。
    # 这两个路径只是导出目的地，**不会自动进音乐 / 图片目录清单**（T151）：
    # 用户想把它当曲库看，自己在设置里「添加目录…」；不想看就让它留在清单外。
    "favorites_music_dir": "",
    "favorites_image_dir": "",
    # 物化时「收藏自己就同名」的那些文件，用户定过的那份**顺序**（T111）。
    # 形状：`[{"name": "<小写文件名>", "paths": ["…", "…"]}, …]`，`paths` 的顺序
    # 就是"谁用原名、谁变成 名字 (2) / (3) …"。第一次物化会问一次（`ui/dup_dialog.py`），
    # 用户选了「都保留」就把顺序记在这里；**下次物化直接照着这个顺序拷，不再重复问**
    # （收藏里有几百对同名时，每点一次物化都把几十个预览重新解一遍是纯浪费）。
    # 之后再收藏进同名的新文件：追加在这个列表末尾，于是它自然拿到下一个编号（(4)…），
    # 也不用再问。**只记名字顺序，不记任何文件内容**：收藏清单一变，这条记录最多
    # 多几个已经用不上的路径（`materialize.plan_sources()` 只认当前真在收藏里的）。
    "favorite_dup_order": [],
    # ---------------- 歌词（v1.3.0，T113/T114/T115）----------------
    # 「歌词功能」总开关（T116 起界面上只剩这一个）：打开 = 显示歌词面板 +
    # 自动收录歌曲旁边的 `.lrc` / 内嵌歌词 + 没有词就在本机自动识别（并自动下载组件）。
    # 默认**关**（用户定的，T113）：这块面板要占掉 112px，而绝大多数曲目
    # 手里根本没有 .lrc —— 一开机就空着一块「暂无歌词」比看不见它更糟。
    "lyrics_enabled": False,
    # **旧键，界面不再单独提供**：v10 及更早有两颗开关（显示面板 / 本机识别），
    # 用户反馈"其实就一个开关就够"。现在由 `MainWindow.set_lyrics_enabled()` 与
    # `lyrics_enabled` 一起写（老配置读进来时由 v10 → v11 迁移合并），留着是为了
    # 让手改过 `config.json` 的人不至于看到"我那行为什么没生效"。
    "lyrics_show": False,
    # 程序生成的歌词目录。空串 = `<程序目录>\lyrics`（便携：拷走整个文件夹就带着歌词一起走）。
    # 可以改成别的盘（歌词会越攒越多）。**音乐 / 图片目录永远只读**，
    # 任何生成的歌词都不许写进用户自己的曲库（见不变量 40）。
    "lyrics_root": "",
    # 用户指定的参考歌词目录（可选）：程序按歌名 / 文件名到这里找 .lrc / .srt / .txt
    # （递归子目录，只读）。与上面的「程序生成的歌词目录」分开配置 ——
    # 一个是程序自己收 / 生成的，一个是用户整理好的参考资料。
    "lyrics_ref_root": "",
    # 歌词文字的颜色：空串 = 跟随界面强调色（换配色时歌词一起变，看起来是一套）。
    # 想单独指定就写 theme.WAVE_PRESETS 里的预设名。
    "lyrics_color": "",
    # 识别引擎：T118 起只有 whisper.cpp 一档（`"whisper"`），旧配置里的 `""` / `"vosk"`
    # 一律按 whisper.cpp 跑 —— 保留这个键只是为了不破坏老 `config.json`。
    "lyrics_asr_engine": "",
    # 分析哪些歌："missing" = 只处理还没有歌词的（默认，省时间）；
    # "all" = 全部重跑（用户对识别质量不满意时用，会提示"这要跑很久"）。
    "lyrics_analyze_scope": "missing",
    # 程序在本机解析生成歌词时写哪种中文字形（T119 / T135）：
    # "simplified"（默认）或 "traditional"。**只影响之后由本机识别新生成的歌词**
    # （`ui/lyrics_job.LyricsJob` 在任务开始时取这个值，写盘前转换），
    # 旁挂 / 内嵌 / 参考目录 / 联网歌词一律按原文保存，已有歌词也不会因为改设置被批量重写；
    # 单首歌词需要转换时由用户点歌词卡片上的「繁简体转换」手动另存手改副本。
    # 认不出的值一律回默认简体（`zhconv.normalize_setting()`），绝不抛异常。
    "lyrics_script": zhconv.SCRIPT_DEFAULT,
    # 同时最多几路本机歌词识别（1~5，默认 2，T121）：切歌后旧任务继续跑、
    # 新歌另开一路；设 1 = 排队等前面做完。每路 whisper 峰值约 2.3 GB 内存。
    "lyrics_parallel": LYRICS_PARALLEL_DEFAULT,
    # 同时最多几路联网歌词搜索（1~5，默认 2）：联网只查 LRCLIB，本地没有歌词时
    # 自动获取等待后自动查一次，也可在「重新生成」手动选择；请求间全局限流 0.75 秒。
    # 请求之间还有节流；这个上限只是兜底，不要把并发开大（T152）。
    "lyrics_online_parallel": LYRICS_ONLINE_PARALLEL_DEFAULT,
    # 自动获取歌词的等待秒数（10~30，默认 15）：只按实际播放时间累计，
    # 本地没有歌词时先联网再本机识别；本地多份时到点询问当前曲目。
    # 暂停冻结、切歌 / 停止清零；已经有歌词、纯音乐、失败到上限的歌不等。
    "lyrics_start_delay": LYRICS_START_DELAY,
    # 本机识别设备（T126）：`"cpu"` 默认（所有机器都能跑）/ `"gpu"`（NVIDIA CUDA）。
    # 有可用 GPU 时界面会提示可以切到 GPU 加快识别；设成 GPU 但没检测到显卡、
    # 或 GPU 运行时被系统策略拦住时会自动退回 CPU，不会让歌词卡住。
    "lyrics_device": LYRICS_DEVICE_DEFAULT,
    # 联网歌词（只查 LRCLIB；本地没有歌词时自动等待后查一次，也可手动选择）：开启歌词功能做本地收录与自动流程，
    # 本机识别；只有用户在「重新生成」里明确选择「在线查找歌词（LRCLIB）」才发
    # HTTPS 请求（只发标题 / 艺术家 / 时长，绝不发送音频），并带请求间隔与
    # 429 / 503 `Retry-After` 退避。无头环境（自动化测试）同样不联网。
    # 上次退出时的状态：下次启动时尽量恢复
    "last_track": "",
    "last_position": 0.0,
    "last_image": "",
    "window": {"width": 1200, "height": 680},
}


def _same_type(value, default) -> bool:
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, (int, float)):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, type(default))


class Config:
    def __init__(self, path: str | None = None) -> None:
        self.path = path or os.path.join(APP_DIR, "config.json")
        self.data: dict = copy.deepcopy(DEFAULTS)

        self.last_error: str | None = None      # 最近一次 save() 的失败原因（T73）
        self.load()
        migrated = self._migrate()
        if migrated or not os.path.exists(self.path):
            self.save()   # 首次运行就落盘，方便用户直接编辑；写失败由 save() 自己记账

    # ---------- 读写 ----------
    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            return
        if not isinstance(raw, dict):
            return
        for k, default in DEFAULTS.items():
            if k not in raw:
                continue
            value = raw[k]
            if isinstance(default, dict):
                if isinstance(value, dict):
                    merged = copy.deepcopy(default)
                    for kk, dv in default.items():
                        if kk in value and _same_type(value[kk], dv):
                            merged[kk] = value[kk]
                    self.data[k] = merged
            elif k in ("music_dirs", "image_dirs"):
                if isinstance(value, list):
                    self.data[k] = [e for e in value if isinstance(e, dict) and e.get("path")]
            elif _same_type(value, default):
                self.data[k] = value
        for k in ("music_dirs", "image_dirs"):
            self.data[k] = [
                {"path": str(e["path"]), "enabled": bool(e.get("enabled", True))}
                for e in self.data[k]
            ]

    def _migrate(self) -> bool:
        """旧版本配置升级。返回是否改动过（需要落盘）。

        v1 -> v2：图片切换动画新增「随机」，并把旧配置的固定动画改成新的默认值。
        v2 -> v3：默认配色换成"暗色底那套"（动态波形绿 / 整曲波形藕紫 / 强调色杏橙）。
                  只动**还停在老默认值 `green`** 的那两项 —— 存着 `green` 的既可能是
                  "从没改过"、也可能是"特意选了绿"，程序分不出来；按产品默认走，
                  用户随时能在设置窗口改回去。已经换成别的预设的一律不碰。
        v3 -> v4：默认可视化从 A（示波器 scope）换成 B（频谱 spectrum，向 Winamp 致敬）。
                  同样只动**还停在老默认值 `scope`** 的配置：特意选了 A 的用户
                  分不出来，按产品默认走，随时能在设置窗口改回 A（T71）。
        v4 -> v5：图片切换间隔的默认值从 8 秒改成 4 秒（用户反馈"4 秒换图的感觉很好，
                  8 秒太长"）。同样只动**还停在老默认值 8.0** 的配置 ——
                  自己调过 6 / 10 / 30 秒的一律不碰，那是用户的选择。
        v5 -> v6：三处配色（动态波形 / 整曲波形 / 界面强调色）的默认值换成「随机」，
                  随机换色间隔默认 8 秒、对比条数默认 6、状态栏回执默认 8 秒（都是用户定的）。
                  同样只动**还停在老默认值**的配置（`green` / `plum` / `orange` / 10 条 /
                  15 秒 / 30 秒）—— 自己换过色、自己调过条数的一定不动。
                  另外顺手把两个"现在越界"的手改值夹回新下限：单曲时长 < 60 分钟 → 60，
                  状态栏停留 < 6 秒 → 6（`TRACK_MINUTES_MIN` / `STATUS_SECONDS_MIN`）。
        v6 -> v7：「物化收藏」的两个目标目录（`favorites_music_dir` / `favorites_image_dir`）
                  是全新配置项，默认空串 = 还没配 —— 不需要改任何旧值，只把版本号抬上来，
                  让老配置也把这两个键落盘（用户能直接手改）。
        v7 -> v8：状态栏回执的默认停留时间 8 秒 → 10 秒（用户定的，T110：回执可能折成两行，
                  8 秒读不完）。只动**还停在老默认值 8.0** 的配置，自己调过 6 / 30 秒的不碰；
                  另外新增 `favorite_dup_order`（物化时同名顺序的记忆），只抬版本号让老配置
                  也把空列表落盘。
        v8 -> v9：歌词（v1.3.0）。六项全新配置 —— `lyrics_root` 空 = `<程序目录>\\lyrics`，
                  `lyrics_enabled` 默认**关**（本机识别要下载组件，见 T115），
                  `lyrics_color` 空 = 跟随界面强调色。一个旧值都不改，只抬版本号
                  让老配置把这几个键也落盘（用户能直接手改）。
        v9 -> v10：`lyrics_show` 的默认值从**开**改成**关**（用户反馈：一开机就多出
                  一块 112px 的「暂无歌词」，而绝大多数曲目根本没有 .lrc）。
                  v9 的"默认开"只在开发期存在过、没有发布，所以这里把 v9 配置里的
                  `lyrics_show` 一律按新默认置 False；想要的人勾一次即可。
        v10 -> v11：两颗开关（`lyrics_show` 显示面板 / `lyrics_enabled` 本机识别）合并成
                  **一个**「开启歌词功能」（T116，用户原话："歌词开关其实就一个就够"）：
                  任一颗开着就算打开，两颗写同一个值。之后界面只写 `lyrics_enabled`，
                  `lyrics_show` 只作为旧键的镜像留着（老配置 / 手改过的人不会"设了没反应"）。
        v11 -> v12：`lyrics_script`（歌词字形，T119；旧配置里的值由 v19 → v20 收窄）。
                  `lyrics_delay`（全局时间偏移）已在 v20 → v21 删除，只保留单首歌
                  「编辑歌词」里的整首时间偏移。
        v12 -> v13：`lyrics_parallel`（同时最多几路本机识别，1~5，默认 2，T121）：
                  切歌后旧任务继续在后台跑、新歌另开一路；手改越界也夹回来。
        v13 -> v14：`lyrics_ref_root`（用户指定的参考歌词目录，默认空；T121 续）：
                  程序按歌名到这个目录里找现成歌词，只读、不写用户目录。
        v14 -> v15：`lyrics_start_delay`（没歌词的歌开唱多久后才自动本机识别，
                  10~30 秒，默认 15）：只按播放时间累计，暂停冻结、切歌 / 停止清零。
        v15 -> v16：`lyrics_device`（本机识别设备，`"cpu"` 默认 / `"gpu"` CUDA）：
                  全新配置项，默认 CPU；手改认不出的值一律回 CPU。
        v16 -> v17：联网歌词（早期版本有独立联网开关与可编辑源清单）：只在「开启歌词功能」
                  打开时生效，关着歌词功能一个请求都不发（T152 起这些旧键与自动联网均已废弃）。
        v17 -> v18：联网歌词源改为程序内置、写死（T130）：删掉 `lyrics_online_enabled`
                  与 `lyrics_online_sources` 两个旧键（T152 起联网只查 LRCLIB 且完全手动触发），
                  不再让用户编辑源清单。
        v18 -> v19：`lyrics_online_parallel`（同时最多几路联网搜索，T131 初设 5~20 默认 10；
                  T152 收窄为 1~5 默认 2）：联网线程内存很小，限的是同时发出的请求 / 线程数；
                  超出的歌排队。新键给默认值，手改越界也夹回区间。
        v19 -> v20：`lyrics_script` 收窄为只给本机生成的歌词用（T135）：
                  去掉「保持原样」档，默认改成 `"simplified"`；旧值 `""` / 认不出的值
                  一律回简体，`"traditional"` 原样保留。**升级不批量重写任何已有歌词文件**
                  （旁挂 / 内嵌 / 参考 / 联网都按原文；单首转换由歌词卡片上的按钮手动做）。
        v20 -> v21：删除全局歌词时间偏移 `lyrics_delay`（T136，用户确认不需要）：
                  设置页不再有这一项，配置里的旧键直接丢掉；显示层零偏移，需要单首微调
                  时用「编辑歌词」里的整首时间偏移（保存在手改副本里）。
        v21 -> v22：自建歌单：新增 `active_playlist_id`（默认空串 = 全部视图），只抬版本号
                  让老配置把这个键也落盘；歌单数据本身在 `data\\playlists.json`。
        v22 -> v23：图片切换删掉 Ken Burns（持续缓推不算一次性切换，T143），补两种真切换。
                  旧配置里选着 `kenburns` 的一律迁到 `fade`；其它值原样保留
                  （认不出的值仍由 `SlideshowWidget.set_transition()` 兜底成 `fade`）。
        v23 -> v24：联网歌词改为**只查 LRCLIB、手动触发、带请求节流**。并发上限收窄到
                  1~5（默认 2）：老的默认 10 自动迁到 2，其它值夹进新范围。
        v24 -> v25：「对比」默认条数改为 2、范围收窄到 2~5（T155）：旧配置里保存的
                  2~5 原样保留，6~10 / 越界值夹到 5，非法值回默认 2。迁移只动
                  `compare_rows` 这一个用户设置，右键临时对比会话本来就不写配置。
        v25 -> v26：新增主列表排序 `playlist_sort`（默认 `default`）与可选的扩展音频格式
                  开关 `extended_audio_enabled`（默认关；打开后自动下载 FFmpeg）。只抬版本号
                  让老配置也把这两个键落盘，不改变既有的列表顺序与扫描结果。
        v26 -> v27：主列表排序去掉「按目录」（默认顺序已经是目录 + 文件名，再给一个单独的
                  「按目录」没有意义），补上「按流派」（和搜索条件一致）。旧值 `directory`
                  迁回 `default`；认不出的值同样回默认。
        v27 -> v28：新增 `extended_audio_stats_seen`（默认 `false`）：升级前就已经打开扩展音频格式
                  并装好 FFmpeg 的用户，第一次重扫也会看到一次「现在支持多少个扩展格式文件」
                  的统计；报告过之后置 `true`，以后不再重复弹。
        v28 -> v29：主列表排序新增正序 / 倒序切换：`playlist_sort_desc`（默认 `false` = 正序），
                  取值只认 bool；老配置默认正序，不改变既有显示顺序。
        """
        try:
            version = int(self.data.get("version", 1) or 1)
        except (TypeError, ValueError):
            version = 1
        if version >= 29:
            return False
        if version < 2:
            self.data["image_transition"] = "random"
        if version < 3:
            old_default = "green"
            if self.data.get("viz_color_bar") == old_default:
                self.data["viz_color_bar"] = "plum"
            if self.data.get("ui_accent") == old_default:
                self.data["ui_accent"] = "orange"
        if version < 4:
            if str(self.data.get("viz_mode") or "").strip().lower() == "scope":
                self.data["viz_mode"] = DEFAULTS["viz_mode"]
        if version < 5:
            try:
                if abs(float(self.data.get("image_interval", 0.0)) - 8.0) < 1e-6:
                    self.data["image_interval"] = DEFAULTS["image_interval"]
            except (TypeError, ValueError):
                self.data["image_interval"] = DEFAULTS["image_interval"]
        if version < 6:
            # 配色：v3 之后的老默认是三色分开（绿 / 藕紫 / 杏橙），v2 之前更早的老默认
            # 是清一色 `green`。两套"老默认"都要认，否则从 v1 直接升上来的配置会漏掉。
            for key, old in (
                ("viz_color_wave", "green"),
                ("viz_color_bar", "plum"),
                ("viz_color_bar", "green"),
                ("ui_accent", "orange"),
                ("ui_accent", "green"),
            ):
                if self.data.get(key) == old:
                    self.data[key] = DEFAULTS[key]
            for key, old, low in (
                ("status_seconds", 15.0, STATUS_SECONDS_MIN),
                ("viz_random_seconds", 30.0, WAVE_RANDOM_MIN),
            ):
                try:
                    value = float(self.data.get(key, 0.0))
                except (TypeError, ValueError):
                    self.data[key] = DEFAULTS[key]
                    continue
                if abs(value - old) < 1e-6:
                    self.data[key] = DEFAULTS[key]
                elif value < low:      # 手改出来的越界值（状态栏 3 秒 / 随机 0 秒）
                    self.data[key] = low
            try:
                minutes = int(self.data.get("max_track_minutes", TRACK_MINUTES_MIN))
            except (TypeError, ValueError):
                minutes = TRACK_MINUTES_MIN
            self.data["max_track_minutes"] = max(TRACK_MINUTES_MIN, min(TRACK_MINUTES_MAX, minutes))
        if version < 8:
            try:
                value = float(self.data.get("status_seconds", 0.0))
            except (TypeError, ValueError):
                value = 0.0
            if abs(value - 8.0) < 1e-6:      # 还停在老默认：跟着新的产品默认走
                self.data["status_seconds"] = DEFAULTS["status_seconds"]
            elif value < STATUS_SECONDS_MIN:  # 手改出来的越界值
                self.data["status_seconds"] = STATUS_SECONDS_MIN
        if version < 10:
            # 歌词面板改成默认关（T113）：v9 的"默认开"没发布过，统一按新默认走。
            self.data["lyrics_show"] = False
        if version < 11:
            # 两颗开关合并成一颗（T116）：任何一颗开着都算"歌词功能开着"。
            enabled = bool(self.data.get("lyrics_show", False)) or bool(
                self.data.get("lyrics_enabled", False)
            )
            self.data["lyrics_enabled"] = enabled
            self.data["lyrics_show"] = enabled
        if version < 12:
            # 歌词字形（T119）：新键由 DEFAULTS 兜底（deepcopy 进来的），坏类型先回空串，
            # 再由 v19 → v20 / 通用的 normalize 收窄成简体或繁体。
            if not isinstance(self.data.get("lyrics_script"), str):
                self.data["lyrics_script"] = ""
        if version < 13:
            # 并行识别进程数（T121）：1~5 路，默认 2；手改越界也夹回来。
            self.data["lyrics_parallel"] = int(clamp_number(
                self.data.get("lyrics_parallel", LYRICS_PARALLEL_DEFAULT),
                low=LYRICS_PARALLEL_MIN,
                high=LYRICS_PARALLEL_MAX,
                fallback=LYRICS_PARALLEL_DEFAULT,
            ))
        if version < 14:
            if not isinstance(self.data.get("lyrics_ref_root"), str):
                self.data["lyrics_ref_root"] = ""
        if version < 15:
            # 自动获取歌词等待时间（秒）：10~30，默认 15；手改越界也夹回来。
            self.data["lyrics_start_delay"] = int(clamp_number(
                self.data.get("lyrics_start_delay", LYRICS_START_DELAY),
                low=LYRICS_START_DELAY_MIN,
                high=LYRICS_START_DELAY_MAX,
                fallback=LYRICS_START_DELAY,
            ))
        if version < 16:
            # 识别设备（T126）：只认 cpu / gpu，其余回默认 CPU。
            device = str(self.data.get("lyrics_device", LYRICS_DEVICE_DEFAULT) or "").strip().lower()
            self.data["lyrics_device"] = device if device in LYRICS_DEVICES else LYRICS_DEVICE_DEFAULT
        if version < 17:
            # 联网歌词（v17）：联网源从 v18 起写死在代码里，这里不再落任何旧键；
            # 保留这个分支只为了让迁移版本号顺序清楚（旧配置里的旧键由 load() 忽略）。
            pass
        if version < 18:
            self.data.pop("lyrics_online_enabled", None)
            self.data.pop("lyrics_online_sources", None)
        if version < 19:
            # 联网搜索并发上限：按当前常量夹回（T152 起 1~5、默认 2）。
            self.data["lyrics_online_parallel"] = int(clamp_number(
                self.data.get("lyrics_online_parallel", LYRICS_ONLINE_PARALLEL_DEFAULT),
                low=LYRICS_ONLINE_PARALLEL_MIN,
                high=LYRICS_ONLINE_PARALLEL_MAX,
                fallback=LYRICS_ONLINE_PARALLEL_DEFAULT,
            ))
        if version < 20:
            self.data["lyrics_script"] = zhconv.normalize_setting(
                self.data.get("lyrics_script", zhconv.SCRIPT_DEFAULT)
            )
        if version < 21:
            # T136：全局时间偏移整项删掉（不再有设置控件 / 显示层偏移）。
            self.data.pop("lyrics_delay", None)
        if version < 22:
            # 自建歌单：新键默认空串（全部视图）；坏类型一律回空串。
            if not isinstance(self.data.get("active_playlist_id"), str):
                self.data["active_playlist_id"] = ""
        if version < 23:
            # Ken Burns 已删除（T143）：老配置里选着它的迁到传统的淡入淡出。
            if str(self.data.get("image_transition", "") or "").strip().lower() == "kenburns":
                self.data["image_transition"] = "fade"
        if version < 24:
            # 联网歌词只剩 LRCLIB 且手动触发：旧的默认并发 10 迁到新默认 2，
            # 其它手改值也夹进 1~5，绝不让公共 API 被并发打爆。
            try:
                old_parallel = float(self.data.get("lyrics_online_parallel", 0) or 0)
            except (TypeError, ValueError):
                old_parallel = 0.0
            if abs(old_parallel - 10.0) < 1e-6:
                self.data["lyrics_online_parallel"] = LYRICS_ONLINE_PARALLEL_DEFAULT
            else:
                self.data["lyrics_online_parallel"] = int(clamp_number(
                    self.data.get("lyrics_online_parallel", LYRICS_ONLINE_PARALLEL_DEFAULT),
                    low=LYRICS_ONLINE_PARALLEL_MIN,
                    high=LYRICS_ONLINE_PARALLEL_MAX,
                    fallback=LYRICS_ONLINE_PARALLEL_DEFAULT,
                ))
        if version < 25:
            # 对比条数范围收窄到 2~5（T155）：旧配置里 6~10 的保存值夹到 5，
            # 2~5 原样保留，非法值回默认 2。不要在这里把 10 特殊回默认 ——
            # 那会让用户自己选过的 10 在升版本时被悄悄改成 2。
            self.data["compare_rows"] = int(clamp_number(
                self.data.get("compare_rows", COMPARE_ROWS_DEFAULT),
                low=COMPARE_ROWS_MIN,
                high=COMPARE_ROWS_MAX,
                fallback=COMPARE_ROWS_DEFAULT,
            ))
        if version < 26:
            # 主列表排序：认不出的值回默认（目录 + 文件名）；扩展音频默认关。
            sort = str(self.data.get("playlist_sort", "default") or "").strip().lower()
            if sort not in ("default", "title", "artist", "duration", "directory", "album", "year"):
                sort = "default"
            self.data["playlist_sort"] = sort
            if not isinstance(self.data.get("extended_audio_enabled"), bool):
                self.data["extended_audio_enabled"] = False
        if version < 27:
            # 排序选项调整：去掉「按目录」、新增「按流派」；旧的 directory 回默认。
            sort = str(self.data.get("playlist_sort", "default") or "").strip().lower()
            if sort not in ("default", "title", "artist", "duration", "album", "genre", "year"):
                sort = "default"
            self.data["playlist_sort"] = sort
        if version < 28:
            if not isinstance(self.data.get("extended_audio_stats_seen"), bool):
                self.data["extended_audio_stats_seen"] = False
        if version < 29:
            if not isinstance(self.data.get("playlist_sort_desc"), bool):
                self.data["playlist_sort_desc"] = False
        self.data["version"] = 29
        return True

    def save(self) -> bool:
        """把配置原子写进 `config.json`。**返回是否真的写成功**（T73）。

        为什么要返回 bool 而不是让异常冒出去：写不进去（exe 放在
        `C:\\Program Files` 这种没写权限的目录、磁盘满、文件被杀毒软件占着）
        是个**用户能修、但必须知道**的状态 —— 异常扔进槽函数只会进崩溃日志，
        用户那边的表现是"设置怎么改都记不住"，却完全不知道原因。
        现在调用方（`MainWindow._flush_config`）能在状态栏 / 红条上说一句
        「设置没能保存」，并且**下一句**就说清路径。

        `last_error` 留着最近一次失败原因（成功时清空），供提示文案直接引用。
        """
        self.last_error: str | None = None
        directory = os.path.dirname(self.path) or "."
        fd, tmp = -1, ""
        try:
            os.makedirs(directory, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=directory, prefix=".cfg-", suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fd = -1                      # 已经交给 fdopen，别在 finally 里再关一次
                json.dump(self.data, fh, ensure_ascii=False, indent=2)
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

    # ---------- 通用 ----------
    def get(self, key: str, default=None):
        return self.data.get(key, DEFAULTS.get(key, default))

    def set(self, key: str, value) -> None:
        self.data[key] = value

    # ---------- 目录 ----------
    def entries(self, which: str) -> list[dict]:
        return self.data["music_dirs" if which == "music" else "image_dirs"]

    def paths(self, which: str, *, enabled_only: bool = False) -> list[str]:
        items = self.entries(which)
        return [e["path"] for e in items if (e["enabled"] or not enabled_only)]

    def set_paths(self, which: str, paths: list[str]) -> None:
        """按给定顺序重建目录列表，尽量保留原有的勾选状态。"""
        old = {e["path"]: e["enabled"] for e in self.entries(which)}
        self.data["music_dirs" if which == "music" else "image_dirs"] = [
            {"path": p, "enabled": old.get(p, True)} for p in paths
        ]

    def set_enabled(self, which: str, path: str, enabled: bool) -> None:
        for e in self.entries(which):
            if e["path"] == path:
                e["enabled"] = bool(enabled)

    def remove_paths(self, which: str, paths: list[str]) -> list[str]:
        """按路径删除目录条目，返回实际被删掉的路径（未改动时返回空列表）。"""
        if not paths:
            return []
        targets = {os.path.normcase(os.path.abspath(p)) for p in paths if p}
        key = "music_dirs" if which == "music" else "image_dirs"
        kept: list[dict] = []
        removed: list[str] = []
        for entry in self.data[key]:
            if os.path.normcase(os.path.abspath(entry["path"])) in targets:
                removed.append(entry["path"])
            else:
                kept.append(entry)
        if removed:
            self.data[key] = kept
        return removed

    def prune_missing(self, *, kinds: tuple[str, ...] = ("music", "image")) -> dict[str, list[str]]:
        """把磁盘上已经不存在的目录从清单里删掉（只改内存，不落盘）。

        返回 {"music": [...], "image": [...]}，值为被删掉的路径。
        """
        removed: dict[str, list[str]] = {}
        for which in kinds:
            gone = [e["path"] for e in self.entries(which) if not os.path.isdir(e["path"])]
            removed[which] = self.remove_paths(which, gone)
        return removed
