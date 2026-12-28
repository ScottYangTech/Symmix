# AGENTS.md · 给 AI 编程助手的作业手册

[English](AGENTS.md) ｜ **中文**

> 这是给 **AI 工具**（Cline / Copilot / Claude Code …）读的作业手册，不是给用户看的功能介绍。
> 三份**工程**文档各管一段，别混：
> * [README.zh-CN.md](README.zh-CN.md) —— **是什么**：功能、快捷键、架构、测试与成果（给人看的总览）；
> * [TROUBLESHOOTING.zh-CN.md](TROUBLESHOOTING.zh-CN.md) —— **为什么这么改**：每个踩过的坑的症状 / 根因 / 修法；
> * 本文件 —— **动手时必须遵守什么**：命令、分层边界、不变量、改动清单、验收标准。
> * [PHILOSOPHY.zh-CN.md](PHILOSOPHY.zh-CN.md) —— **不算工程文档**：一篇关于"隐藏控件不重绘"的随笔，
>   不参与验收、不改任何行为；别把它当规格，也别为了"对齐文档"去改它。
>
> 改完代码请同步更新 README 的功能/测试条数；改了本文件里的命令或约定，README 的文档索引也要一致。

## 0. 文档语言与双语同步（AI 必读）

根目录的正式文档成对维护：`NAME.md` 是**英文默认 / 事实基准**，`NAME.zh-CN.md` 是**中文镜像**；
两份顶部互相链接，README 中英索引都登记两份。`LICENSE` 永远是标准英文 MIT 原文；
`LICENSE.zh-CN.md` 只是非官方中文参考译本（有歧义以英文为准，绝不改 `LICENSE` 去加附加条件）。

AI 工具每次要改文档，先按这五条判断，不要问“该改中文还是英文”：

1. **先找配对文件**：同 basename + `.zh-CN.md`（反向由 `.zh-CN.md` 去掉后缀），或看顶部互链；
   改之前把两份都读一遍，确认当前事实是否已经分叉。
2. **事实变化必须两份同批改**：功能、命令、不变量、测试条数、排障结论、版本记录……只要是真的信息变化，
   就在**同一次改动 / 同一个提交**里更新两份；不许“先写一份、另一份以后补”。
3. **顺序固定：先英文 `NAME.md`，再按语义同步 `NAME.zh-CN.md`**。作者先给中文草稿时，把中文当草稿，
   但提交前仍要补齐英文默认版并核对两边事实一致。
4. **只有纯语言修正可以只动一侧**（错别字、译名、断句），且要确认另一侧没有同样的错；
   不确定时先看 README 的「文档维护约定 / Bilingual maintenance contract」。
5. **改完跑 `tests/test_docs_bilingual.py`**（检查成对文件存在、顶部互链、许可证译本链接）。
   根目录文档现在都配齐了中英两份（含 TROUBLESHOOTING），一律走上面这套成对维护；
   新文档要两种语言都补齐之后再登记进索引。

## 1. 项目是什么

Windows 上的本地音乐播放器 + 图片墙（PySide6 + numpy + PortAudio/soundcard + miniaudio）。
纯本地运行：不联网、不写注册表、不依赖 VLC，整个程序就是一个文件夹，拷走就能用。
单进程桌面程序，无服务端、无数据库（只有 `config.json` 和 `cache.json`）。
需要交给**没装 Python** 的人时，用 `build_exe.bat` 打成一个 `Symmix.exe`（见 §5-F）。

## 2. 环境与命令（照抄，别自创）

| 目的 | 命令 |
|---|---|
| 解释器 | `.\.venv\Scripts\python.exe`（PowerShell；系统 Python 没装依赖） |
| 全部测试（改完必跑） | `.\.venv\Scripts\python.exe -m pytest tests -q` |
| 单个测试文件 | `.\.venv\Scripts\python.exe -m pytest tests\test_next_preview.py -q` |
| 界面截图冒烟 | `.\.venv\Scripts\python.exe tests\ui_smoke.py .shots` |
| 绘制耗时基准 | `.\.venv\Scripts\python.exe tests\perf_viz.py` |
| 打一个免装 Python 的 exe | `build_exe.bat`（补依赖 → `tools\make_icon.py` → `python -m PyInstaller --clean symmix.spec`，产物 `dist\Symmix.exe`） |
| 打包后自检 | `dist\Symmix.exe --selftest`，退出码 0 = 依赖 / Qt 插件 / 音频后端都在 |
| 会出声的冒烟（谨慎） | `tests\smoke_engine.py`、`tests\smoke_audio_ui.py` |
| 大曲库领域层基准 | `.\.venv\Scripts\python.exe tests\perf_playlist.py`（默认合成 15000 首；传目录则真扫真读标签，缓存写临时目录） |
| 真实曲库整窗冒烟（只读） | `.\.venv\Scripts\python.exe tests\smoke_big_library.py D:\Symmix\Music`（发版前跑一次） |
| 对账测试数 | `.\.venv\Scripts\python.exe tools\check_test_counts.py`（退出码 0 = README.md / README.zh-CN.md 的逐文件表与散文总数都跟 `pytest --collect-only` 一致） |

* 截图产物在 `.shots\*.png`，用「读图片」的方式看布局与配色。**离屏渲染没有中文字体，
  文字会变成方框** —— 只看布局、间距、颜色，不要据此判断文案。
* 不允许：`pip install` 新依赖、让程序联网、改 `venv` 里的东西、用 `git commit --no-verify` 绕过检查。
  **唯一的例外是 `requirements-build.txt` 里的 PyInstaller**：它只是"把程序压成 exe"的构建工具，
  运行时一行都不 import，所以不进 `requirements.txt`；要装就 `pip install -r requirements-build.txt`。
* 运行期配置在用户目录的 `config.json`；测试里一律用 `tmp_path` 造临时配置，不要碰真实配置与真实音乐库。
* **改文档 / 批量替换只许用 `encoding="utf-8"` 写**：别用 PowerShell 的 `Set-Content` / `>`
  改这几个 `.md`（默认按系统 ANSI 落盘，`⚙ ☰ ▶ ⏸ ⏮ ⏭ ⏹ ↺ ↻ ⟳ ⚠ ✅ ≥ ↔` 这些 GBK 表外的字符
  会被写成 ASCII 问号，一次就把按钮名、T21 锚点、`≥3:1` 全毁掉，且**不可逆**）。要批量改就
  `.\.venv\Scripts\python.exe -c "...Path(...).write_text(t, encoding='utf-8', newline='')"`，
  改完 `git diff` 看一眼：中文正文里的问号应该是**全角** `？`，看到半角就是踩了这个坑。

## 3. 目录与分层（依赖只能单向向下）

仓库根 = **入口 + 脚本 + 文档 + 测试**（`main.py` / `Symmix.bat` / `build_exe.bat` / `symmix.spec` /
`requirements*.txt` / `assets/` / `tools/` / `tests/` / `.md`），Python 代码全在 `symmix/` 这个
**包**里，界面再放 `symmix/ui/`。这是「扁平包布局」，合理且别动：① 有了包才能 `import symmix.x`
（`main.py` 只是个瘦入口，测试才能逐模块 import）；② PyInstaller 靠这一个包的边界收集代码；
③ 根目录再放 `.py` 就会和包名混淆、也容易被当成脚本误执行。**不要**为了"少一层"把
`symmix/ui/` 拍平到根目录。

| 层 | 文件 | 职责 |
|---|---|---|
| 界面层 | `symmix/ui/main_window.py` | 主窗口装配、所有用户操作汇总、状态栏/提示条 |
| | `symmix/ui/viz.py` | 自绘：示波器 / 频谱 / 整曲波形条 / 「对比」面板（2\~5 行：1 条正在播放 + 1\~4 条待比较，T155） |
| | `symmix/ui/playlist_panel.py` | 播放列表（搜索、双击播放、每行 目录 / 移动 / 删除 三个按钮） |
| | `symmix/ui/playlist_manager_dialog.py` | 「维护歌单」窗口（T46，不变量 43）：只改内存副本、点「保存」才落盘；拖动 / 上移 / 下移 / 置顶 / 置底 / 移除曲目；「我的收藏」固定排最前；多选导出与删除；硬盘上暂时找不到的文件只标出不自动删 |
| | `symmix/ui/playlist_name_dialog.py` | 新建 / 重命名歌单对话框：把 `user_playlists.validate_name()` 的错误码翻成当前语言的一句人话，名称不合法时拦住「确定」（不变量 43） |
| | `symmix/ui/settings_dialog.py`、`tagfix_dialog.py`、`slideshow.py` | 设置 / 乱码标签修复 / 图片墙 |
| | `symmix/ui/threads.py` | 后台 QThread 的登记 / 礼貌停机 / 兜底硬退出（T44，不变量 26） |
| | `symmix/ui/materialize_job.py` | 「物化收藏」的后台线程：`SourceDupScan` 查收藏**自己**的同名、`ConflictScan` 查跟收藏目录的同名冲突、`MaterializeScan` 拷贝（都可被叫停，T99 / T104 / T107，不变量 39） |
| | `symmix/ui/conflict_dialog.py` | 同名冲突比对框（左 = 这次要拷进去的、右 = 收藏目录里现有的，逐个选「覆盖」/「都留着」，T104，不变量 39） |
| | `symmix/ui/dup_dialog.py` | 第一轮：收藏**自己**就同名的那些，一组一页、卡片折行，逐组定「谁占原名、其余取消收藏 / 都保留」（T107，不变量 39） |
| | `symmix/theme.py` | 纯 QSS 与颜色常量（换皮只动这里） |
| | `symmix/ui/notice.py`、`i18n.py` + `i18n_catalog.py` | 顶部提示条（左右各一条）/ 中英词表与控件树翻译 |
| | `symmix/ui/note_bar.py` | 图片备注：固定三行视口（超过三行自动滚动、所有可见行统一跟歌词配色）+ 编辑框（`QTextEdit` / `0 / 500` 计数 / 保存取消清除，T140） |
| | `symmix/ui/text_style.py` | 正文字号共用的那一份放大（`body_font()`，歌词卡片与图片备注条都用 1.2×；只算字体，不碰颜色 / 文件，T140 修订） |
| | `symmix/ui/check_box.py` | 带对勾的复选框（QSS 只会填色，对勾是 `paintEvent` 里补的，见 T34） |
| | `symmix/ui/arrow_widgets.py` | 数字框上下箭头 / 下拉框三角（QSS 画不出三角，`paintEvent` 里补，见 T63；设置窗口的数字框与下拉框一律用它） |
| | `symmix/ui/bin_button.py` | 标题栏那颗「回收站」：垃圾桶图标自己画（不抄微软图形），点一下弹系统回收站（T80） |
| | `symmix/ui/color_combo.py` | 带色块的配色下拉框（名字在左、颜色方块在右，折叠状态也画；T71 —— 设置窗口的三颗配色下拉框一律用它） |
| | `symmix/ui/folder_picker.py` | 「选择目录」的唯一入口：单选走原生 `getExistingDirectory()`、多选走 `IFileOpenDialog`（`FOS_PICKFOLDERS\|FOS_ALLOWMULTISELECT`），COM 不可用才退回 Qt 自绘框 —— 一个程序只许有一种选目录长相（T102） |
| `symmix/ui/heart.py` | 一颗红心：`heart_path()` / `paint_heart()` / `HeartButton`。行尾那颗 ♥ 和图片墙那颗收藏**共用这一份画法**（T87） |
| `symmix/ui/elided_label.py` | `ElidedLabel`：`sizeHint()` 按全文、`minimumSizeHint()` 横向报 0、按宽度自己省略结尾 —— 长曲名不许把左半栏顶宽（T87） |
| `symmix/ui/status_line.py` | `StatusLine`：左下角回执自动折行、最多两行、超过才补「…」；横向永远报 0 宽（长路径不许把窗口顶宽），`text()` 永远是完整原文（T110） |
| | `symmix/ui/lyrics_panel.py` | 歌词卡片：当前句高亮、两句之间按比例滚动、无时间轴静态显示、`empty / instrumental` 一行说明；**默认隐藏，打开「开启歌词功能」后没词也露着并写清"现在在做什么"**（T113 / T114 / T116） |
| | `symmix/ui/lyrics_job.py` | 歌词的四个后台线程，都可叫停、都走 `ui_threads.track()`：`LyricsJob`（本机识别，T115）、`OnlineLyricsJob`（联网查 LRCLIB，T154）、`InstrumentalSampleJob`（本机 50% 抽样人声复核，T175）、`ComponentDownload`（下组件，T115） |
| | `symmix/ui/lyrics_source_dialog.py` | 歌词来源两级选择框（T154）：顶层「本地歌词 / 联网（LRCLIB）/ 本地生成 / 取消」，本地按钮写清 0 / 1 / 多份；二级选择列出类型 / 文件名 / 时间轴 / 行数，上次选过的只做默认高亮、可改选（只画界面，探测与写盘在主窗口） |
| | | `symmix/ui/lyrics_status.py` | 行尾歌词状态图标（7 种 / 不可点击 / 除失败外跟强调色 / 只在有正在识别的行时转圈，T125） |
| | | `symmix/ui/lyrics_edit_dialog.py` | 歌词编辑框：时间列只读、歌词可改，只写 `<程序目录>\data\lyrics` 的 `.edited.lrc` 副本（T120 / T122） |
| | | `symmix/ui/export_dialog.py` | 「导出播放列表」来源选择框（我的收藏或某张自建歌单；列表内容与写盘在主窗口） |
| | | `symmix/ui/ffmpeg_job.py` | 可选 FFmpeg 组件的后台安装线程（`ui_threads.track()`，可叫停） |
| | | `symmix/ui/shortcuts_dialog.py` | F1 快捷键一览框（单一来源 `SHORTCUT_ROWS`，无头环境不 exec） |

| 领域层 | `symmix/playlist.py` | 曲目、5 种播放模式、洗牌顺序（**不依赖 Qt**） |
| | `symmix/dirs.py`、`mover.py`、`scanner.py`、`library.py` | 目录规则（纯函数）/ 真正移动文件 / 扫描 / 曲库+标签缓存 |
| | `symmix/lyrics.py` | 歌词查找 / 解码（BOM→UTF-8→GB18030）/ LRC·SRT·纯文本解析 / 镜像路径（盘符、UNC、`_long` 兜底）/ 内嵌标签（**不依赖 Qt**） |
| | `symmix/asr.py` | 本机识别的纯逻辑：16 kHz 单声道混音、`voice_ratio()`（340–3000 Hz 占比 + 频谱平坦度闸门）、短语折行（英文按词、绝不劈词，T121）、「两条证据」判纯音乐；**起 `whisper-cli.exe`（whisper.cpp v1.7.6 + large-v3 q5_0）跑识别**，参数 VAD 关 / `-mc 0` 实测定死、`-l` 按歌名猜（中文 `zh` / 拉丁 `auto`，T121），`_is_credit()` 过滤幻觉字幕（T118）（**不依赖 Qt**，T115 / T118 / T121） |
| | `symmix/zhconv.py` | 简体 ⇄ 繁体字形转换（T119）：OpenCC 单字表 + 自写多音词表（头发 / 干净 / 公里 / 心里…），词段先摘出再逐字翻；`convert()` / `to_simplified()` / `to_traditional()` / `normalize()`（**不依赖 Qt**，只提供纯函数） |
| | | `symmix/hardware.py` | 纯标准库的本机 CPU / GPU 探测（T126）：CPU 型号 / 核心 / 内存、NVIDIA 显卡（`nvidia-smi`：型号 / 显存 / 驱动 / CUDA 可用），决定 `lyrics_device` 能不能选 GPU、并把显卡型号交给 GPU 下拉项（设置页不再铺开详细清单） |
| | | `symmix/typography.py` | 界面字号的唯一来源：语义 token × `FONT_SCALE = 1.2`，QSS 与自绘控件共用；播放条图标固定 17 / 22 px（`tests/test_typography.py`，不依赖 Qt） |
| | | `symmix/ffmpeg_support.py` | 可选的 FFmpeg 扩展音频组件（默认关、不依赖 Qt）：只下载解压 `ffmpeg.exe`、SHA-256 + 版本号双重校验、原子替换、取消不留残件、经 ffmpeg 解码扩展格式 |
| | | `symmix/audio_devices.py` | 音频输出设备枚举 / 匹配 / 友好名称（T77 / T79 / T138）：按名字而非索引记设备、用「主机 API\|设备名」区分、跟随 Windows 当前默认输出端点；不依赖 Qt、无全局状态 |
| | | `symmix/lyrics_online.py` | 联网歌词，纯领域逻辑：只查 LRCLIB 的 HTTPS 客户端（只发元数据、0.75 秒全局串行节流、429/503 按 `Retry-After` 有限重试）、标题 / 艺术家 / 时长评分、两轮查询 + 文件名元数据修复、别名 / 无歌手采用、时间轴校准与文本对齐、联网纯音乐「源站声明」与「已核实结论」拆分（T152 / T163\~T176） |
| | | `symmix/lyrics_timing.py` | 歌词识别耗时 / 剩余时间估算（纯逻辑，不依赖 Qt / 不读配置）：按本阶段全程平均速度、进度回退只重置速度起点、不足 5% 或样本不足返回 `None`（T128 / T146） |
| | | `symmix/pinyin_data.py` | 常用汉字静态拼音表（纯数据，不依赖第三方包），供 `lyrics_online.text_similarity()` 做同音容错（T131） |


| 基础层 | `symmix/engine.py` | 整曲解码 → 内存 → PortAudio 输出、峰值、示波器/频谱数据 |
| | `symmix/recycle.py`、`config.py`、`favorites.py`、`notes.py`、`lyrics_store.py`、`downloader.py`、`materialize.py`、`util.py` | 送进系统回收站 / 配置（原子写 + 迁移）/ 收藏白名单 + M3U/M3U8 导出 / 图片文字备注 `data\notes.json`（原子写、500 字、绝不自动清理，T140）/ 歌词对照表 `data\lyrics\index.json`（原子写、`edited` 永不覆盖、纯音乐与失败标记，T113）/ 识别组件下载（纯 stdlib：运行时 zip 只解 5 个文件、模型流式 .dl-*.part + os.replace()、取消清干净、**只补缺的那部分**，T115 / T118）/ 物化收藏（拷贝、绝不覆盖、幂等，T99）/ 格式化与 `headless()` |
| | `symmix/tags.py`、`tagfix.py` | 音频标签读取（标题 / 艺术家 / 唱片集 / 流派 / 年份；latin-1→GBK 乱码修复、坏标签识别 T171）/ 批量乱码标签写回：先备份到 `data\tagfix_backup\`，写入后三重自检（回读 / 音频长度不变 / 真解码），任何一步不对自动回滚；ID3v1 尾标签原样保住；「全部还原」只回退本窗口修复过的条目（T48，不变量 10） |
| | `symmix/instance.py` | 单实例互斥（`CreateMutexW`，`Local\Symmix-<程序目录哈希>`）：第二个实例弹提示并以 0 退出；非 Windows / API 失败一律放行；`--selftest` 与 `SYMMIX_ALLOW_MULTI=1` 不占锁（T31，不变量 31） |
| | `symmix/user_playlists.py` | 自建歌单 `data\playlists.json`（原子写、`save()` 返回 bool 且不抛）：名称校验 1\~20 字、大小写不敏感去重、有序曲目、改名 / 删除钩子、绝不自动清理（不变量 43，T156） |

硬规则：
1. `ui/` 可以 import 下面各层；**下面各层绝不许 import `ui/`**（否则无头测试、纯逻辑单测全崩）。
2. 自绘控件只负责画：不写文件、不碰播放器状态，数据由 `main_window` 推进去。
   唯一的例外是 `NextUpPanel`（「对比」预览）——它要在后台**只读**地解码下一首来算波形，
   必须走 `engine.decode_audio()`、开线程 + `Signal` 回主线程，不许在主线程里解。
3. 规则写成纯函数放领域层，界面层只做"取参数 → 调函数 → 显示结果"。
   例：目录嵌套判断在 `dirs.py`，播放顺序在 `playlist.py`，不在 `main_window.py` 里写 if/else。

## 4. 绝对不能破坏的不变量

改动前先读代码里对应的注释，这些都是踩过原生崩溃/数据损坏才定下来的。

1. **音频流固定在专用线程**：WASAPI 走 COM，流属于创建它的线程单元，跨线程 `stop()/close()`
   会让进程直接消失。所有流操作只能通过 `engine.py` 里的调用队列进去。
2. **采样率不变就复用同一条流**：反复开关设备又慢又容易踩 PortAudio 原生坑；
   只有采样率变了才必须先关旧流。
3. **`Playlist.peek_next(count)` 是只读的**：它给「对比」预览取数据，
   绝不能推进 `_order_pos`、不能改 `current_index`、不能重洗牌。
   加新的"预测类"查询时，照这个规矩来（`tests/test_next_preview.py` 会抓副作用）。
4. **`play_index(index, autoplay, *, manual, position)` 的 `manual` 语义**：
   `manual=True`（用户点歌 / 跳播）→ `set_current()` 重开一轮随机；
   `manual=False`（自动下一首 / 上一首 / 删歌接续）→ 直接改 `current_index`，不重洗牌。
   弄反了随机播放就会重复或跳歌。
5. **删除 / 移动的顺序："先算好下一首，再动文件"**：正在听的那首不能被"先摘列表再删文件"搞乱。
   失败路径必须保证原文件原地不动，并如实告诉用户"文件还在硬盘上"。
6. **状态栏的 `_status_auto`**：只有"自动生成的状态"（现在就是**空**）才允许被播放状态变化覆盖；
   扫描进度、出错、删除提示这类明确信息不能被抢走。
   **状态栏不再写「正在播放 X / 已暂停 X」**：曲名和完整路径常驻左上角标题，这里只放
   "用户刚做了一件事"的回执，说完收回空（`_refresh_status()` 就是 `_set_auto_status("")`，
   见 T46）；播 / 停看播放键的 ▶ ⏸ 就够，别再把曲名抄一遍。
   **视图切换类动作（A/B、播放模式、主题、显隐播放列表）一个字都不写**：屏幕上当场就变了
   （T48）。**空串 = 把这一行整个收起**（`_show_status_row()`，`isHidden()` 为真），
   不是留一行空白 —— 那 13px 高度还给界面，左列底部的说明行才和右侧按钮行对齐；
   显隐时记得 `_schedule_fit()`（对比模式高度账要重算，否则波形压到列表上，T23）。
   **保存设置（`open_settings()` → `_apply_settings()`）一个字都不写，连空串也不写**：
   改移动目录 / 配色 / 切换间隔都是正常修改，没有回执可给（T51，`test_session.py` 会抓）。
   **停留时间走配置 `status_seconds`（默认 10 秒，范围 6\~60 秒，设置里没有"常驻"这一档）**：
   `set_status(text)` 不传 `seconds` 就用它，到点整行收起（T49）。
   **长回执自动折行、最多两行（T110）**：`ui/status_line.StatusLine` 一行装不下就折成两行
   （超过两行补「…」），到点整行收起、两行的高度一起还回去；它横向永远报 0 宽，
   长路径不许把窗口顶宽。
   **不许再允许 0 = 常驻**（T68）：这行是"说完就走"的回执，能设成常驻就再也收不回去，
   `STATUS_SECONDS_MIN = 6` 把 0 / 负数 / 手改的 99999 一起夹回区间；
   **上界也只到 60**（用户反馈）：能停两分钟就等于常驻，`STATUS_SECONDS_MAX = 60`。
   **唯一允许在"视图切换"时说一句的是「对比」条数不够（T69）**：曲目比 `compare_rows` 少时
   屏幕上少了 N 条，用户看不出原因（以为开关没生效 / 还没加载完），由
   `_compare_short_receipt()` 写一句「目录里只有 4 首歌：同屏 4 条波形（设置里是 5 条）」，
   只在用户自己点开（`save=True`）时写、按 `status_seconds` 自动收；够摆满时一个字都不写。
   **这句话现在由纯函数 `_compare_short_text()` 生成，三个地方共用（T106）**：
   ① 用户点开「对比」；② **`open_settings()` 里这个数真的变了**（比对 `before_rows`，
   改别的设置仍然一个字都不写，T51）；③ `_library_ready()` 把这句话拼进扫描摘要的末尾
   —— 启动时对比模式是按配置恢复的（`save=False`），没有第 ③ 条就没人解释"为什么少一条"。
   「我的收藏」视图里说「我的收藏」而不是"目录里"，别让用户以为整个曲库只剩这几首。
   **另一个例外是「取消收藏了正在播的那首」（T94）**：声音真的停了 / 换了一首，
   这是用户看不见原因的结果（他点的是 ♥），所以 `_drop_orphan_playback()` 写一句
   「已取消收藏正在播放的这首歌：… 播放已停止 / 接着播放 X」，按 `status_seconds` 自收。
   **失败 / 出错类一律 `set_status(msg, seconds=0)` 钉住**（扫描出错、删除 / 移动失败、
   打不开目录）—— "文件还在硬盘上"这种话自己消失是最糟的。
   **唯一的例外是「播放出错」（T66）**：文件读不到往往是一次性事件（拔盘 / 盘还没挂上），
   红条与状态栏都按 `_status_seconds()` 计时，到点自己收；而且 `_library_ready()` 又扫到歌时
   立刻 `_clear_music_error()` 撤掉。同一条错在红条**已经消失之后**再犯要重新亮一次
   （判 `_error_shown != msg or notice.isHidden()`），不许因为"显示过"就再也不响。
   删除 / 移动回执的 `_delete_status_seconds` / `_move_status_seconds` 由 `_apply_settings()`
   从同一个配置值刷新，别各写一份常量。
   **保存设置不等于重扫曲库**：`open_settings()` 先 `_dir_signature()` 记指纹，
   只有音乐 / 图片目录清单（路径或勾选状态）真的变了才 `reload_library()` ——
   改移动目录 / 配色 / 切换间隔却整库重扫一遍，还会顺带在状态栏报一条
   「音乐 3624 首 · 图片 64345 张 · 已跳过 440 个…」（T49）。
7. **配置原子写 + 新配置项必须有默认值**：在 `config.py` 的 `DEFAULTS` 里加默认值，
   改变旧行为要写进 `_migrate()` 并升 `version`；危险功能一律默认关闭。
8. **弹窗前必须 `util.headless()` 判断**：否则自动化测试会卡在模态框上永远不返回。
9. **中文路径解码必须走 miniaudio 内存解码**：`miniaudio.decode_file(path)` 走 Windows ANSI 接口，
   路径带中文就返回 -1。`decode_audio()` 里"先 `open()` 读字节再 `decode()`"那段不能删。
10. **写回 ID3 时必须原样保住 ID3v1 尾标签**：`mutagen` 的 `save(v1=0)` 会连带删掉末尾 128 字节，
    导致文件变短、校验误报。相关逻辑在 `tagfix` 相关模块里，别"顺手简化"。
    **「全部回退」只回退本窗口里刚修过的条目**（状态是 `fixed` / `warned` 的那些），
    绝不按 `data\tagfix_backup/index.json` 去"静默批量还原"更早的备份 —— 那些文件可能早被
    改名 / 移走 / 删掉，用户在这个窗口里根本看不到它们（T48，`revert_all_backups()` 已删）。
    回退前逐条 `os.path.isfile()`：文件不在了就记成 `missing` 并跳过，
    **不许凭一份备份在原路径上重建文件**，消息里写明备份还在哪个路径。
11. **删文件一律走 `recycle.remove_file()`**：它先把文件送进系统回收站（能还原），
    回收站不可用才 `os.remove()`。别在别处直接 `os.remove()` —— 用户点错了就再也找不回来。
    提示文案必须按返回值区分"已移入回收站（可还原）"和"已从硬盘物理删除"。
12. **提示条是左右两条**：`show_notice(..., side="music"|"image")` —— 音乐侧的事写左半，
    图片侧的事写右半。别把它们合回一条，否则用户分不清刚动的是歌还是图。
13. **界面文字必须能双语**：静态文案交给 `i18n.localize()`（原文记在控件 `_zh_*` 属性里），
    运行期拼出来的句子用 `trf()` / `tr()`；新文案记得往 `i18n_catalog.CATALOG` 补英文。
    三个容易漏的地方：① 数字框的**单位后缀**（`QDoubleSpinBox.setSuffix(" 秒")`）不在 `text()`
    里，靠 `localize()` 的 `QAbstractSpinBox` 分支翻；② 领域层拼出来的中文串（如
    `ScanResult.message()`）不能直接塞进弹窗、只把名词换成英文 —— 那会拼出
    「可播放photo 5 个」，句子模板要留在界面层走 `trf()`（`settings_dialog.scan_message()`，T43）；
    ③ 标点也算文案（英文里不能出现「、」「等 N 种」）。
    **存在 Python 属性里的成品文字要随界面语言重推（T172 / T173）**：`localize()` 只扫控件的
    text / tooltip / 下拉项，歌词卡片的 `_source` / `_hint`、状态栏回执这类整句不重推就停在旧语言。
    `MainWindow._refresh_lyrics_panel_texts()` 只按内存重拼歌词卡片两句，**不要在那里调 `_sync_lyrics()`**
    （会挂等待倒计时、起任务、写回执）。`tr()` / `trf()` 返回 `i18n.Translated`（`str` 子类，
    记着中文模板与参数；`i18n.join_text()` / `+` 让拼接整串也能重拼），`_retranslate_status()` 据此
    把还挂着的状态栏回执换成新语言：临时回执就地重拼、**不重排 `_status_timer`**；`seconds=0`
    钉住的错误必须继续可见（能重拼就重拼，否则保留原文）；拼不回来的临时回执按提示条一样收起。
    `StatusLine` 标了 `_i18n_dynamic`，`localize()` 绝不能把某条回执缓存成 `_zh_text` 再顶掉新回执
    （`tests/test_status_i18n.py`）。
    **菜单栏那三条（文件 / 播放 / 帮助）另走一条路**：中文原文在造菜单时存进
    `MainWindow._menu_sources`（只认 `_add_menu()`，别直接 `bar.addMenu("…")`），
    `retranslate()` 里 `_retranslate_menu()` 直接查表重设 `setTitle()` +
    `menuAction().setText()` —— 不能只靠 `localize()` 的 `_zh_title` 缓存，
    缓存一旦记成英文标题就再也翻不回来（T47）。
14. **图片墙的后退 / 前进是"一条路来回走"，不是两条单行道**：`prev_image()` 用
    `_begin_show(..., remember=False)`（往回翻不能再把当前这张压回 `_history`，否则两张图
    来回弹、按钮永不置灰），并且退走**之前**把眼前这张压进 `_forward`；
    `_begin_transition()` 要先 `_take_forward_path()`，这条路空了才 `_take_path()` 抽新图 ——
    和音乐「后退再前进回到同一首」一致，不许退回 B 之后前进跳到 D（T53）。
    `set_images()` / `drop_current()` / `_drop_gone()` 里 `_history` 和 `_forward` 必须**一起清洗**。
    手动翻页（「◀ 上一张」/「下一张 ▶」）都要把 `_elapsed` 清零，让自动轮播重新计时。
15. **`Delete` 键什么都不删（不删歌、不删图、不删文件），删东西只认带「删除」字样的按钮**：
    这条走了两步。第一步（T31）：`TrackList` 不再吃 `Delete` —— 它删的是"当前选中项"，
    而选中项随手一点、按一下方向键就变了，误删一次文件就没了。第二步（T81）：**图片墙上也取消**：
    原来"焦点在图片墙上时 `Delete` 删当前图"，可用户点一下照片只是想看清楚点 ——
    焦点这个前提他看不见，按一下 `Delete` 就少一张照片。所以 `MainWindow._handle_key` 里
    `Delete` 直接 `return False`，F1 表（`SHORTCUT_ROWS`）里也没有它。删歌走播放列表行尾的
    「删除」、删图走「删除图片」—— 两个字写在按钮上，那才是"看得见后果"的操作。
    **错删的东西靠标题栏那颗「回收站」按钮找回来**（不变量 36）。
    三个行尾按钮的几何统一由 `action_button_rects()` 生成（委托绘制与鼠标命中测试共用），
    「删除」和另外两个之间必须留出 `ACTION_DELETE_GAP`（16px）—— 它是红色调的危险操作。
    第一个按钮的文字必须是动宾「打开目录」（英文 `Open folder`），不能只写名词「目录」；
    按钮宽度一律走 `action_button_widths()` 按字体量出来（`action_font()` 8pt，绘制与量宽共用），
    别写死常量 —— 否则四个汉字 / 英文短语会被直接裁掉（T36）。
16. **跳转目录一律走 `util.reveal_in_explorer()`**：它自己判断 `headless()` 并返回 `False`，
    别在 `ui/` 里直接调 `subprocess` / `os.startfile`，否则自动化测试会真的给开发者
    弹一堆资源管理器窗口。它内部拼的是 `explorer /select,"<path>"` **一条字符串**
    （`util.explorer_select_command()`），别改回 `Popen(["explorer", f"/select,{p}"])` ——
    那样引号会包住整个参数，explorer 认不出开关，会跳到「文档」（T33）。
    **首选 `_shell_open_and_select()`**（`SHOpenFolderAndSelectItems`，T105）：`explorer /select`
    是交给已在运行的那个 explorer 进程处理的，它忙 / 那个文件夹本来就开着时经常只把窗口
    拉到前面、**不选中**那一行（用户报的"打开目录以后文件没被高亮"）。上面那条命令行保留
    做兜底（非 Windows / COM 起不来时），`tests/test_open_dir.py` 两条用例分别钉着这两条路。
17. **勾选框一律用 `ui/check_box.CheckBox`，别用裸 `QCheckBox`**：QSS 的
    `::indicator:checked` 只能填色、画不出对勾，勾没勾全靠颜色变化，用户看不出（T34）。
    `CheckBox` 在 `super().paintEvent()` 之后往 `SE_CheckBoxIndicator` 里补一笔对勾；
    指示框位置要用 `style().subElementRect(...)` 问样式要，别自己算坐标。
    **同一类"QSS 画不出的图形"还有数字框的上下箭头和下拉框的三角**（T63）：
    `QSpinBox` / `QDoubleSpinBox` / `QComboBox` 被 QSS 接管外观后 Qt 就不再画默认箭头，
    `::up-arrow` 只认 `image: url(...)`（border 拼三角形在老版本上像能用，在 Qt6 里根本不生效）。
    所以设置窗口一律用 `ui/arrow_widgets.py` 的 `SpinBox` / `DoubleSpinBox` / `ComboBox`，
    三角形由它们在 `paintEvent` 里补画，颜色取 `theme.TEXT`（换主题自动跟随）；
    `ARROW_BUTTON_W` 必须和 QSS 里 `::up-button { width: 18px }` 保持一致
    （`tests/test_spin_arrows.py` 会抓裸类与颜色）。
    **配色下拉框再用 `ui/color_combo.ColorCombo`**（T71）：每一项右端画一块那个颜色、
    折叠状态也画，名字和颜色一眼对得上 —— 用户原话"文字描述的是一个颜色，看起来可能是
    另一个颜色"。色块颜色走 `theme.wave_preset(key)`（亮色主题下是压暗一档的实际值），
    设置窗口里由 `_sync_preset_mode()` 按「本窗口选中的主题」重算。别改回裸 `QComboBox` +
    `setItemIcon()`（图标只排在名字左边，和"名字在左、方块在右"不一致，`tests/test_color_combo.py` 会抓）。
18. **图片墙底部那排按钮的文字不能被压窄**：字号走 QSS `QToolButton#slideFooter`（12px），
    右侧栏最小宽度由 `MainWindow._fit_slide_footer()` 按"**窄排法里最宽那一行**的按钮 sizeHint
    之和 + 间距"钉住。加/改按钮文字后 `retranslate()` 会重算一次；否则 `QHBoxLayout`
    会静默压窄、`QToolButton` 把文字省略成"打开目…"（T35）。
    **按钮排几排由宽度决定，不是写死的**（`SlideFooterBar`，T42）：
    宽度 ≥ `single_width()`（八颗 sizeHint + 间距 + 删除前 10px 隔离带）→ 一排
    `◀ 上一张 / 下一张 ▶ / ↺ 逆时针 / ↻ 顺时针 / 打开目录 / 暂停·继续 / 全屏 ......... 删除图片`；
    否则 → 两排（第 1 行 `_nav_buttons`、第 2 行 `_action_buttons`，`_fit_slide_footer()`
    仍按这两排算最小宽度，八颗一排算会把 980px 窗口顶宽）。
    **最小宽度按真实间距算**（`4px × (n-1)`，挂「删除图片」那行再加 `DELETE_GAP = 10`）：
    原来写死的 `4 * (n + 1)` 对带隔离带的那行少了 2px，加「全屏」之后英文下正好把
    `Delete photo` 压窄 2px（T56）。
    两个死规矩：① `SlideFooterBar.minimumSizeHint()` 的水平方向必须放开成 0，
    否则窗口拉宽过一次就再也缩不回两排；② 换语言后要 `refresh()` 重判（文字长短变了）。
    旋转两颗的位置是用户点名要的：**任何排法下**都紧跟「下一张」。
19. **两套主题（暗 / 亮）只有一份色表定义**：所有颜色只许出现在 `theme.PALETTES` 里，
    自绘控件不许写死色号，叠加色一律 `_c(theme.LINE, alpha)`（暗色 LINE = 白、亮色 = 近黑）。
    `theme.set_mode()` 是**进程级**的（就地改写模块级 `BG / TEXT / LINE / VIZ_TOP / IMAGE_BG …`），
    所以：① 写测试碰到它必须还原暗色（`tests/test_theme_mode.py` 的 autouse fixture）；
    ② 换主题时**画进像素缓存**的东西必须显式失效 —— 动态波形的背景缓存 key 带 `theme.mode()`，
    图片墙走 `refresh_theme()` 清 `_cache` 并重合成（留白色烤在 QPixmap 里了，T37）；
    ③ 亮色下波形颜色由 `theme.wave_preset(name, MODE_LIGHT)` 自动压暗到与白底对比度 ≥3:1，
    **不许**为了"好看"放宽这个门槛，也不许亮色下让用户拿到看不清的颜色。
    暗色是"不许动一个像素"的基线：`test_theme_mode.py` 会逐项比对改造前的色号。
20. **图片旋转是"这一张的临时视图"，不是图片属性**：`SlideshowWidget.rotate_current()`
    只把角度记在内存里（`_rotation` + `_rotation_path`），**绝不写文件、不写配置**；
    凡是真正改 `_cur_path` 的地方（`_show_first` / `drop_current` / `_begin_show` /
    `_on_tick` 切换完成 / `set_images`）都必须调 `_reset_rotation()` —— 用户的需求是
    "只对当前的图片管用，换图之后恢复正常显示"，连「◀ 上一张」退回同一张也算新的一张。
    旋转必须在**缩放之前**做（`_load_scaled(path, rotation)` 先 `_rotated_size()` 换宽高、
    再按转完的尺寸缩放），先缩后转会被 `_compose()` 裁成一条；`resizeEvent` / `set_fit` /
    `refresh_theme` 走 `_apply_current_rotation()`，漏掉角度会让转过的图一改窗口大小就弹回去（T38）。
21. **图片墙的说明文字（完整路径 / 随机显示全部·收藏 N 张）必须画在图片外面**：由
    `slideshow.SlideCaption` 单独占一行，排在 `SlideshowWidget` **下面**；
    内容由主窗口 `_sync_slide_caption()` 在 `_on_poll()` 里比对签名后推进去。
    别再加回 `SlideshowWidget.paintEvent` 里 —— 原来那两行字压着照片底部的 78px
    黑色渐隐带，用户看到的就是"文字盖住了图片"（T39）。
    这一行用 `theme.MUTED`（画在主题背景上），亮色主题自动变深灰，**不许写死白字**。
    **「N 张」前面必须写清是哪个集合的 N**（T108）：「随机显示全部 N 张」/
    「随机显示收藏 N 张」，跟着 `slideshow.favorites_only` 切换。只写「随机 11 张」时，
    用户在整库几千张的情况下看到 11 会以为数字坏了（他问过"这个 11 是哪来的"）；
    右端那颗按钮写的是"点了会变成哪样"，两句话分工，别让它们各说各的。
    **也不许给这一行挂 tooltip**：路径已经整行画出来了，鼠标扫过去再弹一个内容
    一模一样的悬浮框，只是把照片又挡一次（`test_image_caption.py` 断言
    `toolTip() == ""`，T45）。播放列表左下角原来那行常驻操作说明已经按用户要求
    **整行移除**（`_hint` / `_update_hint` / `HINT_GAP` 都已删，T148）；别再加回
    常驻说明或让列表弹重复 tooltip（T46）。
    **「一看名字就知道干什么」的按钮同样不许挂 tooltip**（T45 续 / T48）：`◀ 上一张` /
    `下一张 ▶` / `打开目录` / `暂停图片` / `全屏`·`退出全屏` / 播放条整排 `⏮ ▶ ⏭ ⏹` /
    `☰`（显隐播放列表）/ `↺ 逆时针` / `↻ 顺时针` 一律 `setToolTip("")`，整块图片墙也不再弹那段
    多行操作说明 —— 鼠标一停就冒框、"时不时弹出来晃眼睛"。**同一排里别一半有一半没有**：
    用户就是这么挑出"不合理"的（T48）。
    只有"光看图标读不出后果"的才留提示：播放模式（图标只画当前模式，读不出点了会换成
    哪一种）、删除图片（移入回收站可还原）、静音（图标读不出是开还是关）、
    **A/B**（按钮文字只写"现在显示哪种"，读不出点一下会变成哪种 —— 用户点名要的，
    tooltip 写「点击切换到频谱 / 波形」，T54）、**收藏与图片筛选按钮**（音乐侧「只听收藏 /
    播放全部」、图片侧「只看备注 / 只看收藏 / 显示全部」光看几个字读不出它是筛选开关，用户原话
    "有这个提示用户才知道有这个功能"，T87；T140 修订后都是**固定文字按钮、当前那颗亮底纹**）、
    **图片墙那颗 ♥**（只有一颗心，读不出点下去是"加进收藏"还是"取消收藏"，T87）。
    A/B 的文字由 `_update_viz_button()` 写「A 波形 / B 频谱」，tooltip 说"点了之后"，
    两句话分工，别把 tooltip 写成重复当前状态。
    `tests/test_ui_labels.py::test_self_explanatory_buttons_have_no_tooltip` 钉着这条。
22. **暗 / 亮主题必须有一键入口**：标题栏 `btn_theme`（**文字写的是"现在哪套"**：
    暗色写「暗 / Dark」、亮色写「亮 / Light」，**勾上 = 现在就是亮色**）走
    `MainWindow.toggle_theme()` → `_apply_theme()`，立刻生效并写进 `config.json` 的 `ui_theme`。
    它和设置窗口「播放与显示 → 界面主题」是同一条路，别另写一份只改 QSS 的快捷逻辑（T39）。
    文字由 `_update_theme_button()` 按 `theme.mode()` 写，和「A 波形 / B 频谱」那颗一个规矩
    （写当前状态、tooltip 说"点了会变成哪种"）；**不许再写死「亮」**——用户的原话是
    "一直是一个「亮」字，是不是应该动态变为亮和暗之间切换"（T70）。
    **换主题不许重新解码照片**：图片墙的解码缓存（`slideshow._src`）与主题无关，
    `refresh_theme()` 只清合成缓存 `_cache`（T70 / `tests/test_theme_switch_cost.py`）。
23. **`app.installEventFilter(self)` 必须在 `closeEvent` 里 `removeEventFilter(self)`**：
    `QApplication` 对装上去的过滤器是**强引用**，不摘的话这个主窗口连同整棵控件树、
    所有定时器永远不会被回收。后果在测试里最明显 —— 每次 `app.setStyleSheet()`
    都要把所有还活着的控件重新 polish，十几条用例之后就慢到单次 77 秒（T40）。
24. **`config.json` / `cache.json` / 崩溃日志的位置一律问 `config.app_dir()`**：源码运行时它是
    项目根，`sys.frozen`（打包成 exe）时它必须是 **exe 自己所在的文件夹**。绝不能再用
    `__file__` 推 —— 单文件 exe 的 `__file__` 在 `%TEMP%\_MEIxxxx`，是每次启动都新建、
    退出即删的解压目录，写进去等于"设置永远保存不上"（T41，
    `tests/test_core.py::test_app_dir_points_at_the_exe_when_frozen` 会抓）。
    同理：exe 要放在用户**有写权限**的目录，别指望 `C:\Program Files`。
    用户交互数据（`favorites.json` / `notes.json` / `lyrics\` / `tagfix_backup\`）统一放在
    **`<程序根目录>\data\`**（`config.data_dir()`，窗口按 `config.json` 所在目录推导，
    测试放临时目录时不会碰真实数据）：设置留在根目录、交互数据集中收纳，两者仍互不牵连。
25. **exe 图标与标题栏图标共用 `main.app_icon_pixmap()`**：`assets/symmix.ico` 由
    `tools/make_icon.py` 从这一个函数生成（7 种尺寸）。别另画一版图标、也别手改 `.ico`
    —— 图形是「相框里五根竖条」（相框 = 图片墙、竖条 = 均衡器 / 音乐，T100）：
    一个图标同时说清"听歌 + 看图"。历史是两步：原来只有五根竖线（只说了"音律"），
    T98 改成「相框 + 太阳 + 一条心跳波形」，用户看图后指出"像是方框里站着一个小人"
    （太阳 = 脑袋、折线 = 身子），于是 T100 把五根竖条装回相框里 —— 横平竖直没有歧义。
    想换图形先渲对比图（16/32/64/256 的实操尺寸），别直接改。
    —— 换图标只能改 `app_icon_pixmap()` 再重跑 `tools\make_icon.py` 与 `build_exe.bat`。
    打包后一律先 `dist\Symmix.exe --selftest` 验一遍（退出码 0），再交给用户。

26. **退出前必须先请后台线程停、再有限等待，等不到就走 `os._exit()`**：
    `QThread` 在 `run()` 还没返回时被析构，Qt 不是抛异常而是**直接 `abort()`**
    （Windows 退出码 `0xC0000409`）—— 曲库几万个文件、扫描要跑几十秒时点关闭就会踩到，
    用户看到的是"刚打开就崩了"（T44）。规矩：① 所有后台线程在 `__init__` 里
    `ui_threads.track(self)`（`symmix/ui/threads.py`）；② 长循环（扫目录 / 读标签 /
    修标签写盘）都要收一个 `cancel` 回调、传 `self.isInterruptionRequested`；
    ③ `ScanResult.cancelled` 为真的结果**只能丢弃**：别拿去重建播放列表，
    更别拿半份结果去清缓存（`build_tracks` 被叫停时连 `cache.json` 都不许写）；
    ④ `closeEvent` 走 `ui_threads.wait_all(MainWindow.CLOSE_WAIT_MS)`，`main()` 在事件循环
    结束后发现 `running()` 非空就 `exit_hard()`。别为了"求稳"把超时调大：关窗口卡 5 秒
    和崩溃一样糟，硬退出的底气是"配置与缓存早已落盘、扫描只读"。

27. **启动恢复 = 直接接着放，不许停在"载入好但没出声"**（T68）：`_restore_last_track()` 走
    `play_index(index, autoplay=True, position=…)`。三条规矩：① 有断点接断点；
    ② **断点记不住（0 / 被写坏）就从这首的头部放** —— 不记得秒数也比让用户自己点一下强；
    ③ 上次停在结尾 `RESTORE_TAIL_GUARD`（3 秒）内 → 也从头开始（否则一打开就跳下一首）。
    图片墙启动就自己轮播，音乐侧不能反过来等用户按 ▶。用户自己点歌仍会清掉
    `_stash_playback()` 那条记录（T67），别把歌抢回去（`tests/test_session.py` 钉着）。

28. **设置里的数字参数必须"有合理上下限 + 范围写进标签"**（T68）：范围只在
    `config.py` 顶部定义一份（`IMAGE_INTERVAL_MIN/MAX`、`STATUS_SECONDS_MIN/MAX`、
    `TRACK_MINUTES_MIN/MAX`、`TRACK_MEMORY_MIN/MAX`、`WAVE_RANDOM_MIN/MAX`、
    `COMPARE_ROWS_MIN/MAX/DEFAULT`），数字框 `setRange` 与标签文字
    「切换间隔（1\~60 秒）」都对着它写；`_apply_settings()` / `_apply_long_audio_limit()`
    读配置时也用 `clamp_number()` 夹一遍（手改 `config.json` 也一样兜住）。
    当前这套区间（T85 定的，用户逐个给的；对比条数 T155 收窄）：切换间隔 1\~60 秒、状态栏回执 6\~60 秒、
    单曲时长 60\~600 分钟、内存 256\~4096 MB、随机换色 1\~60 秒、对比条数 **2\~5（默认 2，T155）**
    —— 下限仍是 2：设成 1 屏幕上没有"可比的第二首"，可界面仍是对比模式那套
    较小的行高，看着像"对比开了却没生效"；上界从 10 收到 5，让 2 / 3 / 4\~5 行分别拿到
    96 / 76 / 52px 与 32 / 24 / 16px 的振幅上限。配置 v24 → v25 把老值夹进 2\~5
    （3 保留、6 / 10 → 5、非法值 → 2）。
    别为了"灵活"把上界放到 600 秒 / 720 分钟 / 8192 MB，也别留 0 = 常驻那种死角
    （`tests/test_settings_ranges.py` + `tests/test_status_seconds.py`）。

29. **「对比」面板里同一首绝不出现两次**（T69）：`Playlist.peek_next()` 在单曲循环 / 列表循环 /
    随机模式下**会绕回去接着数**（那是"下一首真的会放什么"的正确语义，别去改它，
    `tests/test_next_preview.py` 钉着），但**拿来填预览行就是错的** —— 目录里 4 首歌、
    设置里 5 条，会硬凑出重复波形，用户一眼看出"这些是凑数的"。
    所以去重发生在面板侧：`NextUpPanel.refresh()` 按索引去重、重复即视为"后面没有新歌"，
    剩下的行 `setVisible(False)`，面板高度跟着 `visible_rows` 变矮（`_relayout()`）。
    曲目不够时点开「对比」要回一句「目录里只有 4 首歌：同屏 4 条波形（设置里是 5 条）」
    （`MainWindow._compare_short_receipt()`，只在 `save=True` 时写、按 `status_seconds` 自收）；
    **够摆满时一个字都不写**（T48）。别用模态框解释这件事（会把播放流程钉住）。

30. **未处理异常必须落进 `symmix_error.log`，而且必须覆盖到"回调里"**：`main._install_excepthooks()`
    在 `main()` 一开始就装上 `sys.excepthook` + `threading.excepthook`。
    理由是踩出来的：原来只有 `main()` 外面那一层 `try/except` 能写日志，可真正会出事的地方全在
    槽函数（按钮 / `QTimer`）、`QThread.run`、普通 `threading.Thread`（对比面板解码、引擎线程）里，
    PySide6 对这些异常的处理是"打到 stderr 然后继续"，而 `Symmix.bat` 用隐藏控制台启动、打包后的 exe
    连控制台都没有 —— 用户看到的是"点了没反应 / 闪退，日志里什么都没有"。
    三条纪律：① 日志**追加**（带时间戳），同一会话踩两次坑两次都在，不是覆盖；
    ② 超过 `main._CRASH_LOG_MAX`（256 KB）只留最近一半，别让它跟用户目录跑几年后占满磁盘；
    ③ 装钩子要**幂等**（`sys._symmix_excepthooks` 标记），重复装会把钩子套成洋葱、一次异常写两遍。
    `tests/test_crash_log.py` 钉着这五条（含"槽里抛异常"那条真实路径）。

31. **一个程序目录只许开一个实例，但"便利功能绝不能变成程序打不开"**：`symmix/instance.py` 用
    `CreateMutexW` 建 `Local\Symmix-<程序目录 SHA1 前16位>`，靠 `ERROR_ALREADY_EXISTS`(183) 判重。
    四条纪律：① 名字**带程序目录哈希**，别写死 `Symmix` —— 便携副本拷到别处应该能各自打开；
    哈希前先 `normcase`，Windows 路径不区分大小写；
    **指纹只取程序目录，不取 `argv[0]`**（用户点名问过的两条）：把 `Symmix.exe` 拷成 `a.exe`、
    或者把 `main.py` 改名成 `test.py` 再跑，仍然是同一把锁 —— 用户问的就是这两条；
    `tests/test_single_instance.py` 逐个 argv[0] 比对同一个互斥名；② 非 Windows、API 调用失败、任何异常
    **一律放行**（宁可重复开窗，也不能因为互斥炸了让人打不开程序）；③ `--selftest` 与
    `SYMMIX_ALLOW_MULTI=1` **不抢锁**（打包自检、自动化测试要能并发跑）；④ 第二个实例只弹一句
    「已经在运行」的信息提示（`icon=0x40`）并以**退出码 0** 结束 —— 那不是错误。
    `main()` 的 `finally` 里必须 `instance.release()`（异常退出也得松手，否则用户以为"崩一次就再也打不开"）。
    `tests/test_single_instance.py` 钉着这五条（跨进程真抢一次）。

32. **配置写不下去必须让用户当场看见，而且只提醒一次**：`Config.save()` **返回 `bool`、绝不抛异常**
    （`self.last_error` 记原因）；失败时清掉临时文件。理由：写配置的地方全是槽函数与定时器，
    在那里抛异常只会进崩溃日志，用户看到的永远是"设置怎么又没了"，而不知道磁盘满了 / 文件被
    占用 / 目录只读。界面侧走 `MainWindow._flush_config()`：失败 → 音乐侧红条 + 状态栏
    `set_status(msg, seconds=0)` **钉住**（这是"文件安全"类回执，不许自己消失），成功 → `_clear_save_error()` 撤掉；
    3 秒一次的自动落盘用 `_save_warned` 只提醒一次，否则同一条错误每 3 秒刷一遍屏。
    `tests/test_config_save.py` 钉着这七条（含 `_save_config_soon` 那条真实定时器路径）。

33. **「刷新设备」必须是"关流 → `Pa_Terminate` + `Pa_Initialize` → 重开流"，不能只再查一次设备表**（T77）：
    PortAudio 的设备表是初始化那一刻的**快照**，之后接上的蓝牙音箱它根本不知道，
    `sd.query_devices()` 只是再读一遍那份旧表 —— 用户看到的是"能听歌但列表里没有它，退出重开才刷得到"。
    所以 `AudioOptions.refresh()` 必须走 `SettingsDialog(on_rescan=…)` → `MainWindow` 传进来的
    `engine.refresh_devices()`：**在音频线程里** `_close_stream_now()` → `audio_devices.rescan()`
    （sounddevice 的 `_terminate()` / `_initialize()`）→ 清 `_device_fallback` → `_open_stream_now()`。
    顺序不能反（terminate 会作废正在用的流，不变量 1）；缺私有接口 / 缺依赖一律返回 `False`、不许抛。
    `Pa_GetDefaultOutputDevice()` 给的默认索引也来自那份旧表，所以同一个根因还会让
    「跟随系统默认」切不过去（系统默认已经换成蓝牙，索引还指着老设备）。
    `tests/test_device_refresh.py` 五条钉着（假 sounddevice 的设备表只在 `_initialize()` 时刷新）。

34. **移动正在播放的曲目后，左上角那条完整路径要立刻跟着换**（T78）：`move_track()` 的
    "目标目录还在监控范围里"分支原来只改了 `track.path` / `engine.path` / `last_track`，
    再 `playlist_panel.refresh()`（列表重画了），可标题那两行只在 `play_index()` / `retranslate()`
    里重设 —— 于是列表是新目录、左上角还是旧目录，非得切一次歌才恢复。
    所以 `was_current` 时还要 `title_label.setText()` + `_set_sub(new_path)` +
    `_apply_window_title()` + `_refresh_preview()`（「对比」第 1 条也带这首的目录）。
    移出监控范围那条路本来就会切下一首 / 清空，不用额外处理。
    `tests/test_move.py::test_moving_playing_track_inside_library_updates_the_header_path` 钉着。

35. **设备失联（蓝牙关机 / 拔耳机）之后声音必须自己接回系统默认**（T79）：`sync_output_device()`
    每 3 秒被 `_on_poll()` 调一次，原来在 `_stream is None` 时直接 `return False` —— 而设备断开时
    PortAudio 会把流停掉、开流也可能失败把 `_stream` 清成 None，于是**再也没人重开**，用户只能
    "切到别的输出再切回来"才有声音。三条规矩：① 流没了不许短路，`_recover_stream_now()` 在
    **有曲目且本来在放**时自己重开（停止 / 播完 / 退出都不许凭空开流）；② 流在但
    `active is False`（PortAudio 把流停了）也要重建；③ **设备身份要按名字比，不能只比索引**：
    重新枚举之后设备表整体前移，扬声器可能正好落到蓝牙原来的索引上（`audio_devices.name_at()`），
    索引相同 + 名字相同才算"没变"。用户手动指定设备打不开时现有的 `_device_fallback` 语义不变
    （退回默认后不每 3 秒重试）。**`_reopen_now()` 开流失败时也不许把 `_playing` 抹成 False** ——
    抹掉之后 `_recover_stream_now()` 连触发条件都不满足，"刷新设备失败"就真的没人再重开了。
    ④ **Windows 默认端点变了而 PortAudio 的默认索引仍是旧的**（外放插耳机好几分钟不切，T138）：
    `_sync_device_now()` 在跟随系统默认时先问 `audio_devices.system_default_output_id()`
    （Core Audio `IMMDeviceEnumerator::GetDefaultAudioEndpoint`，失败返回空串、不抛），
    端点 ID 变了就调用 `_refresh_devices_now()`（关流 → `terminate`/`initialize` → 按新默认重开）；
    指定了输出设备时绝不能被 Windows 默认抢走，已经切过去之后下一次轮询不许重复重建。
    `tests/test_device_loss.py` 八条钉着。

36. **回收站只做"入口"，不自己做一套**（T80）：删除一直是 `recycle.remove_file()` 送进**系统回收站**，
    可界面上原来没有任何入口能回到那儿（用户删错了才发现）。标题栏 ⚙ 右边那颗垃圾桶
    （`ui/bin_button.RecycleBinButton`，图标在 `paintEvent` 里画：盖子 + 桶身 + 三条竖纹，
    颜色取 `theme.TEXT` / `theme.MUTED`，**不抠微软的回收站图** —— 那是微软的图形资源）
    点一下走 `recycle.open_bin()` → `explorer.exe shell:RecycleBinFolder`。三条纪律：
    ① 命令**整条字符串**传 `Popen`（`shell:` 带冒号，逐 token 加引号后 explorer 认不出来，同 T33）；
    ② 无头环境 / 非 Windows 一律返回 `False` —— 自动化测试绝不能给开发者弹资源管理器；
    ③ 打不开时 `MainWindow.open_recycle_bin()` 在状态栏说一句，别让按钮点了没反应。
    **别"顺手"去做回收站界面**：那要额外记一份"谁、什么时候、从哪儿删的、备份在哪"的账，
    还会和真实磁盘状态对不上（用户又在资源管理器里删了别的、备份目录被删了…）。
    系统回收站认得所有程序删掉的文件，我们只需要把它打开（`tests/test_recycle_bin.py` 钉着）。
37. **"关于"里的项目主页必须是一条能点的链接**（T82 附带）：地址只有一份 ——
    `symmix.PROJECT_URL`（`https://github.com/ScottYangTech/Symmix`），仓库建好之后也不再变。
    **不许用 `QMessageBox.about()`**：那个静态函数里的 `<a href>` 是"看得见、点不动"的死字
    （内部 QLabel 既不开 `openExternalLinks`、也没人接 `linkActivated`）。现在是 `_about_box()`
    自己建一个 QMessageBox，拿到 `qt_msgbox_label`，把 `linkActivated` 接到 `_open_project_page()`
    → `util.open_url()`（内部判 `headless()`，测试里点一下不会真开浏览器）。
    `_about()` 只在非无头环境里 `exec()`（不变量 8）；`_about_box()` 单独抽出来给测试用。
    **「关于」还要写清两个"不看不发现"的功能**：勾上「移动文件」后行尾可以一键把一首歌搬到
    收藏目录（**别在这句里列"连歌词 / 封面"**：这一句只回答"按钮干什么"，附属文件是同名文件
    跟随的细节，写在 README 与 `mover.companion_files()` 里，塞进「关于」反而让人以为要额外配），
    以及**把文件夹拖进窗口**就能加目录（左半音乐 / 右半图片、先扫再加）。
    **「关于」还要写清 ♥ 收藏和导出（T92）**：两条 —— ① 喜欢的音乐 / 图片都能点 ♥ 收藏
    （音乐的心在播放列表行尾、图片的心在图片墙底部），之后用「只听收藏」/「只看收藏」只看这些；
    ② 收藏的歌曲能导出成 M3U / M3U8，交给**这台电脑上的** Windows 媒体播放器 / VLC / foobar2000
  （清单里是本机绝对路径，**别写「手机」**，T97）。
    补了这两条之后英文正文变长，`_about_box()` 的正文宽度下限是 **640**（768 高的笔记本屏
    才够得着「确定」，`test_i18n.py` 的"关于别高过 760px"钉着）。
    这两件事都藏在设置里或靠手势触发，用户不知道就等于没做（`tests/test_random_colors.py` 里
    `test_about_mentions_move_and_drag` 钉着；新增说明要同时补 `i18n_catalog` 的英文）。

38. **收藏（♥）是一份独立文件里的路径白名单，绝不自动清理**（T86）：`symmix/favorites.py`
    把歌 / 图两组**绝对路径**存在 **`data\favorites.json`**（`config.data_dir()`，原子写、
    `save()` 返回 `bool` 且绝不抛、`last_error` 记原因），**不要**塞进 `config.json` ——
    那是"设置"（小、可手改、有 `DEFAULTS` / 迁移、3 秒自动落盘），收藏是用户数据，
    混在一起等于每 3 秒重写一大坨 JSON，"恢复默认"还会连收藏一起端掉。
    四条纪律：① **`path_key()` 大小写不敏感**（Windows），所有查询 / 增删都走它；
    ② **绝不按 `isfile()` 自动清理**：拔盘 / NAS 没开机只是"暂时不在"，只有用户自己点 ♥、
    或我们用**自己的按钮**真的删了（→ 取消收藏）/ 移动了（→ `rename`）才动记录；
    ③ **切「我的收藏 / 只看收藏」视图不许 `reload_library()`**，一律从内存里的
    `MainWindow._all_tracks` + `slideshow._all_images` 重算（`keep_current=True`），
    否则点一下 ♥ 就要等十几秒重扫；`_all_tracks_ready` 用来区分"扫过但 0 首"和"还没扫过"
    （`_all_tracks or ...` 那写法会让拔盘后列表永远清不空）；
    **视图变宽时取图池要跟着"补货"（T88）**：`slideshow._apply_favorites()` 原来只对
    `_pool` 做减法，点「显示全部」之后池子里剩的还是那几张收藏，`_take_path()` 又只在池子
    空了才补牌 —— 用户看到的是"先把收藏放完才轮到别的图"。放宽时按"这个视图下还没看过的图"
    （排除池内 / `_history` / `_forward` / 眼前这张 / 预热那张）追加进池子并 `shuffle` 一次，
    且**不许动 `_all_images`**。音乐侧没有这个坑（按列表下标走）；
    **"白名单里有"不等于"现在看得见"（T108）**：扫描只认清单里的目录，所以屏幕上的收藏
    = 白名单 ∩ 清单；凡是要照着白名单干活的**批量动作**（目前是「物化收藏」）都必须先过
    一遍 `MainWindow._in_scope()`，否则会出现"屏幕上只剩 3 张、拷出来 3000 张"
    （用户报的原文：「物化动作跟目前看到的收藏图片不一致」）。**清单本身照样一个字都不动**
    —— 目录加回清单，那些收藏立刻回来。
    ④ **导出的后缀由用户挑、后缀决定编码**（T89）：`.m3u`（默认）= UTF-8 **带 BOM**
    —— Windows「媒体播放器」没有 BOM 时会按系统 ANSI 猜编码，中文歌名全乱码；
    `.m3u8` = UTF-8 **无 BOM**（VLC / foobar2000 / iTunes 的通行写法）。
    **清单里存的是本机绝对路径**，所以界面与文档里都不许出现「手机」/「拷到手机上听」
    —— 那是一个承诺不了的事（T97），`tests/test_random_colors.py` 钉着「关于」正文。
    补后缀走 `favorites.with_playlist_suffix()`（纯函数）：已有 `.m3u` / `.m3u8` 一个字都不改、
    没后缀才补选中的那个、别偷偷改用户敲的后缀；回执里的路径必须是**真正写出去的那个**。
    只导歌曲：回执只说歌曲（`已导出 N 首收藏到：…`）**一个字都不提图片** —— 用户没问、
    那个张数还会因为"清单不自动清理"而偏大（T92）；走**左下角状态行**、按 `status_seconds`
    自己收，**不许上顶部红条**（红条是"文件出事了"的颜色；只有真写不进文件时才红条 + 钉住）。
    "还没收藏歌曲"同理只写状态行。空清单不写空文件。
    界面上：行尾那颗 ♥ 走 `action_button_rects()` 的 `fav` 槽（在「打开目录」左边、
    `ACTION_FAV_W` 内宽、`ACTION_FAV_GAP` 之间留空），图片墙的 **「只看备注 / 只看收藏 /
    显示全部」三颗筛选跟着路径说明行走**（`_caption_row`），**别塞进底部那排** —— 英文窄窗口
    会把它们顶宽、文字被裁（不变量 18）。**「显示全部」必须永远贴在路径行右端（T91）**：
    筛空时说明文字会 `hide()`，这一行只剩定宽按钮，`QHBoxLayout` 会把多出来的宽度摊成间距、
    把它们摆到行中间；所以文字收起时 `_sync_caption_spacer()` 要在前面插一个 `Expanding`
    空白项、文字回来时摘掉（只在显隐真的变了那一刻动布局，别每帧插一次）。
    **三颗固定按钮、互斥单选（T140 修订）**：`只看备注` → `Notes only`、`只看收藏` →
    `Favorites only`、`显示全部` → `Show all`；当前那颗靠 `QToolButton#slideFooter[accentToggle="true"]:checked`
    亮**实心整曲波形色 + 深墨字**（不画对勾，跟 `viz_color_bar` 随机 / 预设换色一起动，T141），三颗都挂 tooltip（见不变量 21 的例外清单）。点一颗把另外两种关掉
    （`MainWindow.set_image_filter()`），**没有交集、没有「取消备注筛选」**，别再退回
    "一颗按钮改字来回切"（T90 已删）。音乐侧拆成 `只听收藏 / 播放全部` 两颗固定按钮
    （`Favorites only` / `Play all`，`#headerToggle[accentToggle="true"]:checked` 亮整曲波形色），和图片侧左右对齐；
    停在自建歌单视图时「播放歌单 ▾」用 `[active="true"]` 亮同一套整曲波形色。
    图片墙那颗收藏是 **`ui/heart.HeartButton`（只画一颗心、不写字）**，和行尾那颗共用
    `heart.heart_path()` / `paint_heart()` —— 用户原话"以这个左边的红心为主吧，
    点上红心就是收藏，不点红心就是不是收藏"。别再给它写「♥ 已收藏」两个字的文字状态。
    `_caption_row` 的高度是 `setFixedHeight(SlideCaption.HEIGHT + 1)` **钉死的**：
    没有图时说明文字会 hide、图库一张图都没有且没开任何筛选时三颗筛选也 hide
    （`total_images == 0`），只剩子控件的 sizeHint 撑就会把整行压成 0 高
    （`test_dpi_layout` 的"可见控件不许被压没"当场红）；
    已经开着某种筛选时三颗都必须留着 —— 「显示全部」是退回全部视图的入口，另外两颗用来换筛选。
    收藏写不进去要当场说一句（同不变量 32 的规矩），别让用户以为"点了没反应"。
    **把一个目录移出清单 / 取消勾选时，里面的收藏要问一次怎么办（T109）**：屏幕上的收藏是
    "白名单 ∩ 清单"，只在设置里动目录就悄悄少掉一批收藏，用户既不知道原因也没地方决定。
    规矩四条：① 判据只有 `favorites.paths_under()`（`dirs.covers`，**不是字符串前缀** ——
    移出 `D:\Music` 不许连带 `D:\Music2`）；② `SettingsDialog._ask_scope_choice()` 三颗按钮，
    **默认「移出目录，收藏留着」**，无头环境也走这一支（不变量 8）、一个字节都不动；
    ③ 只有用户亲手点「移出并取消这 N 条收藏」才删记录，而且**必须在所有校验都过、
    `accept()` 之前**（任何一条 `return` 都意味着这次保存没发生，收藏也不能先没了）；
    ④ 回执三条（去掉了 N 首 / M 张、只是暂时不显示、写不进去 → 红条 + `seconds=0` 钉住），
    并且先记进 `_status_after_scan` —— 目录清单变了必定重扫，直接写会被摘要顶掉（T103）；
    ⑤ 真取消了收藏，`open_settings()` 要立刻 `_apply_favorites_views()`（歌曲再补
    `_rebuild_music_view()`）：**两处**界面当场跟着变、不重扫盘（同 T86 / T94），
    只刷播放列表会让图片墙还挂着刚取消的图。
    `tests/test_favorites.py` 钉着这 18 条，这一批由 `tests/test_favorite_scope.py`（15 条）钉着。

39. **「物化收藏」只拷贝、绝不移动，而且必须幂等**（T99）：`symmix/materialize.py` 把收藏的歌 / 图
    拷进**两个用户自己挑的目录**（`favorites_music_dir` / `favorites_image_dir`，谁配了就拷谁），
    因为收藏本来只是一份路径白名单，物化只是"再放一份到我一眼找得到的地方"。
    四条纪律：
    ① **绝不覆盖**：目标里同名 + 同大小 + mtime 相差 ≤ `SAME_MTIME_TOLERANCE`（2 秒，
    `copy2` 会保留 mtime）视为"上次已经拷过"→ 跳过，这才是"再点一次不会攒出一走廊 `a (2).wav`"
    的来源；**同名但内容不同**（用户在收藏目录里改过那张图）→ 改名 `名字 (2)` 存，
    `(2)…(99)` 全占满就如实记进 `failed`，**不许死循环、也不许覆盖**；
    ② **收藏目录只是导出目的地，默认绝不自动进音乐 / 图片目录清单**（T151）：
    用户可能只是把收藏拷到备份盘 / NAS，不希望它变成曲库的一部分；要看得见就自己在
    设置 → 音乐 / 图片目录 →「添加目录…」。「保存设置」和「物化完成」都不许补目录
    （`MainWindow._sync_favorite_dirs()` 已删；它曾在每次 `_apply_settings()` 里把用户
    刚删掉的收藏目录塞回去）；
    ③ **附属文件只跟同名**（`song.mp3` → `song.lrc` / `song.jpg`），`cover.jpg` / `folder.jpg`
    这类整个专辑共用的封面不拷 —— 扁平收藏目录里它们会互相顶掉；附属文件拷不动**不算失败**
    （歌已经在里面了）；单个文件失败只记账，**不中断整批**；被叫停时已经拷好的**留着**；
    ④ 这一层**不 import Qt、不读配置、不拼中文句子**：`check_target()` 返回 `TARGET_*` 状态码，
    句子由 `MainWindow._target_problem_text()` / `_materialize_receipt()` 用 `trf()` 拼；
    回执只报**数**（"已拷贝 N 首…（含 N 个歌词 / 封面，N 个已经在收藏目录里）"），
    别逐个列文件名；走左下角状态行、按 `status_seconds` 自己收，
    **真有文件没拷成**（权限 / 磁盘满）才红条 + `set_status(..., seconds=0)` 钉住。
    拷贝在 `ui/materialize_job.MaterializeScan` 里跑（`ui_threads.track()` + cancel 回调，
    不变量 26），**不许在主线程里 `copy2` 几十上百个文件**。
    ⑤ **一个能用的收藏目录都没有时不许"只在状态行嘀咕一句"**（T100）：用户点菜单、屏幕闪一下，
    既没说是配置问题、也看不到结果。`materialize_favorites()` 排不出任何活儿时走
    `_ask_favorite_dirs()` —— 无头环境直接返回 False（不变量 8），有界面才弹一句把话说满、
    按钮就是 **「去设置…」**，点了 `open_settings(page="favorites")` **直接停在 设置 →
    「收藏目录」**（`SettingsDialog(page=…)` → `tabs.setCurrentWidget(fav_page)` + 焦点落在
    第一个输入框），用户保存返回后**这一次物化自己接着做完**，不用再点一次菜单。
    点了「取消」就只写那句"去哪儿配"，不许再弹第二个框、也不许沉默。
    ⑥ **回执要能活过它自己触发的那次重扫**（T103）：有任何文件落盘时 `_materialize_done()`
    会 `reload_library()`（用户若把收藏目录加进了清单，新副本才会被扫进来），
    而重扫结束时 `_library_ready()` 要整句改写成
    「音乐 N 首 · 图片 N 张…」—— 回执先写就被当场顶掉（用户看到的第一次物化"什么都没说"，
    第二次才冒出"都还在收藏目录里"）。所以回执一律先记进 `_status_after_scan = (text, failed)`，
    由 `_library_ready()` 读走并 `parts.insert(0, …)` 摆在最前面，失败时 `seconds=0` 钉住。
    ⑦ **"同名但内容不同"必须先问用户，不许只默默另存一份**（T104）：拷贝前先起
    `ConflictScan`（后台，`materialize.find_conflicts()` 顺手取好时长 / 分辨率 / 动图帧数），
    有冲突才弹 `ui/conflict_dialog.py`：**左 = 这次要拷进去的、右 = 收藏目录里现有的**；
    数字上面先摆两幅**看得见的东西**（用户点名要的）：音乐走 `viz.PeakPreview`（和整曲波形
    同一套画法、同一个色）、图片走 `ThumbPreview` + `QImageReader.setScaledSize()` 就地降采样；
    两侧全解不出来就**不摆空轨道**、退回纯文字比对，框照样能用（`materialize_job.load_preview()`
    必须在 `ConflictScan` 里跑 —— 整曲解码在主线程要几百毫秒）；
    只列真的不一样的项（`materialize.diff_fields()` → `FIELD_SIZE` / `FIELD_MTIME` /
    `FIELD_SECONDS` / `FIELD_PIXELS` / `FIELD_FRAMES`）。每个文件两颗按钮：「覆盖」= 左压右、
    「不覆盖」= 右边不动、左边改名 `名字 (2)`；另有「全部覆盖」/「全部不覆盖（都留着）」/
    「取消这次物化」。选择按**小写文件名**记成 `decisions` 交给
    `materialize.materialize(..., decisions=…)`，**逐文件生效**，认不出的值当 RENAME。
    三条死规矩：① 默认仍是"绝不覆盖"，覆盖只能来自用户点的那一下；② 无头环境不弹框、
    按默认"都留着"拷（不变量 8）；③ 关掉框 = 这次别拷（一句「已取消这次物化：收藏目录里的
    文件一个都没动」，不起拷贝也不起重扫）。回执多一句「{n} 个同名文件按你的选择覆盖了原来那份」。
    ⑧ **收藏自己就同名的，必须比"收藏 vs 收藏目录"更早问**（T107）：收藏目录是一个**扁平**
    文件夹，而收藏清单是跨目录的路径白名单 —— `D:\曲库\歌曲I.mp3` 和 `E:\备份\歌曲I.mp3` 都
    点过 ♥ 的话，它们天生争同一个目标名字。原来只有第 ⑦ 条那一轮，于是谁先拷谁占原名、
    另一份**一声不响**变成 `歌曲I (2).mp3`，用户既不知道收藏里藏着两份，也没机会说"我只留一份"
    （他报的就是这个）。所以第 ⑦ 条前再加一轮：
    * `materialize.find_source_duplicates(paths, kind)` 按**小写文件名**分组（Windows 口径；
      只收硬盘上还在、彼此路径不同的），取好大小 / mtime / 时长 / 分辨率；预览由
      `ui/materialize_job.SourceDupScan` 在后台算（`dup_previews()`，整曲解码不许上主线程）；
    * 窗口 `ui/dup_dialog.py`：**一组一页**（`QStackedWidget`），一份名字有 4 份以上时卡片
      按 **3 张一排折行下移**、页里能滚（框不许长到屏幕外面去），底部写「第 k 组 / 共 N 组
      （还有 M 组待决定）」；每份先给一幅看得见的东西 + 数字，点「用这一份」选谁占原名
      （选中卡片描边 + 按钮变 `✓ 用这一份`）；两颗按钮 =「保留这一份，其余取消收藏」
      （`DUP_KEEP_ONE`）与「这一份用原名，其余都留着」（`DUP_KEEP_ALL`），
      另有「剩下的都按『都保留』」；关掉框 = 这次别拷；
    * `materialize.plan_sources()` 把决定翻成**拷贝顺序 + 要取消收藏的清单**（纯函数）：
      选中那份排到同组最前（先到的占原名），`DUP_KEEP_ONE` 的其余几份进 `dropped`；
      `MainWindow._apply_source_dups()` 才落盘 `favorites.remove_track/remove_image()` +
      刷新行尾 ♥ / 图片墙那颗心，回执「已从收藏里去掉 N 个同名文件（硬盘上的文件都还在原处）」；
    * 三条死规矩：① **没有决定一律"都保留"**（无头环境、用户没点到的那组）——
      绝不替用户取消收藏；② 「只留一份」**只动收藏清单**，硬盘上的源文件一个字节都不动、
      也不拷进收藏目录；③ **同一个名字在这一批里只能覆盖一次** —— 两份同名 + 第二轮选了
      「覆盖」时第二份必须改名，否则它顶掉的是第一份刚拷进去的副本（两份收藏最后只剩一份）；
      同理 `find_conflicts()` 对同一个名字**只报一条**（决定按名字生效，摆两行会自相矛盾）。
    ⑨ **只拷"现在还能看到"的收藏**（T108）：`data\favorites.json` 不自动清理，可屏幕上的收藏
    是"白名单 ∩ 目录清单"。所以 `materialize_favorites()` 先走
    `_scoped_favorites()` → `_in_scope()`（`dirs.covers()` + `cfg.paths(which, enabled_only=True)`，
    和移动文件那边的判据同源），把已经不在清单里的那些**排除出这一批**；被排除的不是错误，
    只写一句「N 张收藏的图片不在当前的图片目录里，这次没有拷（把那些目录加回清单再物化就行）」
    走左下角状态行（红条留给文件出事）；**一个都没剩下**时也要说这句、不起线程。
    收藏记录本身一个字都不动 —— 加回目录就回来，绝不替用户取消收藏。
    ⑩ **用户定过的同名顺序要记住，下次物化不再重复比对**（T111）：`favorite_dup_order`
    记的是 `[{"name": 小写文件名, "paths": [谁用原名, (2), (3)…]}]`，只记顺序、不记文件内容。
    `find_source_duplicates(..., known=…)` 里这个名字有记录就**不再问**（预览也不解）；
    `plan_sources(..., order=…)` 照记录排，新收藏进来的同名文件接在末尾 —— 目标里已有
    `(2)` `(3)` 时它自然变成 `(4)`。`merge_dup_order()` 只追加、不删历史（某份暂时取消收藏，
    回来还是原编号）。`find_conflicts()` 同一个名字只看第一份：第一份和目标里那份一样时
    **这个名字就没有冲突**（同名副本改名是既定行为），不再每次都弹第二轮框。
    记顺序只发生在 `_apply_source_dups()`（真正要拷的时候），绝不动收藏清单。
    `tests/test_materialize.py` 钉着这 27 条，`tests/test_conflict_dialog.py` 钉着比对框 16 条，
    `tests/test_dup_dialog.py` 钉着第一轮 23 条（含“记过的不再问、新来的接成 (3)”）。

40. **歌词只许写进 `<程序目录>\data\lyrics\`，音乐 / 图片目录永远只读**（T113）：用户的曲库是
    他自己整理的，目录可能在 NAS / 只读盘上；往里放 `.lrc` 等于替他改资料，而且
    「哪份是我自己的、哪份是程序抄的」再也分不清。四条纪律：
    ① **唯一写出口**是 `lyrics_store.LyricsStore.write_bytes()`（原子写：临时文件 + `os.replace`）——
    从旁边抄的（`copy_sidecar()` 原样拷贝**字节**，GBK 的 `.lrc` 抄进去还是 GBK）、
    内嵌标签导出的（`lyrics.to_lrc()`，UTF-8 **带 BOM**，否则 Windows 播放器按 ANSI 猜编码、
    中文全乱码，同 T89）、以后批量导入 / 本机识别的都走它；源目录那份 `.lrc` **只读不搬、不改名**。
    ② **镜像保留原目录结构**：`D:\Music\人物N\歌曲H.mp3` → `data\lyrics\music\D\Music\人物N\歌曲H.lrc`
    （`lyrics.mirror_rel_path()`，纯函数）——同名不同目录的两首歌不会互相顶掉，用户打开这个
    文件夹就能一路找到那首；UNC 走 `_unc\服务器\共享\...`，整条路径超过
    `MAX_MIRROR_PATH`（240）退到 `_long\<sha1[:16]>.lrc`（Windows 的 MAX_PATH 先保住）；
    非法字符 / 结尾的点 / `CON` 这类保留设备名由 `_safe_segment()` 处理，别在别处另写一份。
    ③ **`data\lyrics\index.json` 是唯一记账处**（`LyricsStore`，`save()` 原子写、返回 `bool` 不抛，
    同不变量 32）：音频路径（`normcase(abspath)`）→ `rel` + 状态
    （sidecar / embedded / imported / generated / instrumental / failed）+ 音频的 `mtime` / `size`
    （同名文件被换成另一首歌时旧歌词必须作废）+ 内容 `hash`（重复导入判定）+ `attempts`
    （上限 3，试到上限就不再自动重试）。坏文件当空表继续跑，**绝不**因为它坏了去删用户的歌词文件。
    ④ **`edited` 一旦置上，自动写入永不覆盖**（只有显式 `force=True` 的「重新生成」能动）：
    用户花时间对齐过的时间轴是这个功能最值钱的东西；纯音乐标记也不许删掉 `edited` 的那份。
    移动走 `rename()`（镜像文件一起搬，旧路径不留孤儿）；删歌（用户手工删掉文件）走
    `_purge_lyrics_for_deleted_track()`：正在识别 / 排队的任务叫停、等待倒计时作废，
    `LyricsStore.remove()` 连记录（含纯音乐 / 失败）与 `rel` / `base_rel` 两份歌词文件一起清掉
    （父目录不在的拔盘不算，歌词留着）；切歌时的读取顺序固定是 **对照表 → 旁边 `.lrc` → 内嵌标签**，
    别倒过来（那会每次都用源目录那份把用户改过的覆盖掉）。
    界面上：面板在整曲波形与「对比」之间。**歌词功能只有一颗总开关**（`lyrics_enabled`，
    配置 v10 → v11 把旧的 `lyrics_show` / `lyrics_enabled` 合并、任一颗开着就算开；
    `lyrics_show` 之后只做旧键镜像）——用户原话"歌词开关其实就一个就够"（T116）。
    打开之后**有没有歌词都露着**，没词时写一行"现在在做什么"的说明（正在下组件 / 正在识别 /
    确实没听出词），别再退回"没词就 `hide()`"，也别再教用户"点文件菜单"：菜单里那条
    「本机识别歌词」和设置里的「下载识别组件…」按钮**都已经删掉**（T116）。
    关着才整块收起（那 112px 还给波形与列表）；在 `_fit_compare_frame()` 里它是**优先级最低**
    的一笔（波形行 → 列表 2 行 → 动态波形 → 歌词，凑不满 `LYRICS_MIN_H` 就收起）；
    `_on_poll()` 里推进位置要判 `isHidden()` 而不是 `isVisible()`
    （主窗口没显示时后者恒为假，歌词会停在第一句 —— 这个 TypeError 被 `except` 吞掉过一次）。
    ⑤ **本机识别也走 `write_bytes()`，绝不直接写曲库**（T115 / T118）：`symmix/asr.py` 是纯逻辑
    （不 import Qt / 配置），`ui/lyrics_job.py` 的 `LyricsJob` / `ComponentDownload` 走
    `ui_threads.track()` + `cancel` 回调（不变量 26）；**"纯音乐"要两条证据**（`asr.voice_ratio()` 低
    **且** 识别为空或整段结果只是典型幻觉/低信息重复），只成立一条就什么都不写、下次再试，误判由
    「文件 → 撤销「纯音乐」标记（当前歌曲）」补救，且撤销不许动 `edited` 那份。
    **纯音乐判定必须先于写盘，并接住“有段落但全是幻觉”（T158）**：`_lyrics_job_done()` 原来是
    `if segments: 写盘 return` 再判纯音乐 —— Whisper 在纯钢琴曲上编出 `Terima kasih telah menonton`
    等片段时 `segments` 非空，判定永远执行不到（实测 `voice_ratio=0.00099` 仍写入 9 行假歌词）。
    规矩：① 先 `asr.looks_instrumental(segments, ratio, duration=seconds)` 再决定写不写盘，命中就清
    在线候选 + `_mark_instrumental()`；② `asr.looks_like_hallucination()` 只认整段像幻觉（全部是
    `HALLUCINATION_BOILERPLATE` 多语言片尾套话 / 重复行占比 ≥ 50% / ≥60 秒只剩同一句），**不**做
    逐行关键词硬删（真歌词里可能有 "thank you for watching"）；③ `voice_ratio` 仍然是硬门槛 ——
    `Sample_Song_01_CH` 真唱只有 0.04，绝不能单靠它判纯音乐，几十行不重复的真歌词必须照常写盘；
    ④ `transcribe()` 的返回签名不变，时长由 `LyricsJob` 放进 `payload["seconds"]` 传给判定。
    组件哈希与社区同类案例的核对记录见 `TROUBLESHOOTING.md` T158（**不是后门**：本地 5 个文件与
    GitHub `v1.7.6` 官方 zip 成员一致，模型 SHA-256 与 HuggingFace LFS oid 一致）。
    **引擎是 whisper.cpp，不是 Vosk（T118）**：`asr.transcribe()` 起 `whisper-cli.exe` 跑
    `ggml-large-v3-q5_0.bin`，参数**实测定死、不许"优化"回去** —— 不开 VAD（Silero 只认说话，
    唱段会被整段剪掉）、`-mc 0`（默认上下文窗口会卡住一句连唱 90 秒）；`-l` 由
    `asr.guess_language()` 按歌名 / 文件名猜（T121）：有汉字用 `zh`（`auto` 会把中文歌判成
    拉丁字母），纯拉丁用 `auto`（写死 `zh` 会让英文歌前 2 分钟只吐幻觉）。`-oj` 输出边跑边解析，`on_line` 把句子攒进
    `LyricsJob.lines`；**T120 起不再把半份结果推到界面**（用户要求"到 100% 之后再一次性
    显示"）——`partial` 信号留着备查，但不许再接回主窗口。
    **幻觉要过滤（T118 / T120 / T133）**：whisper 在没人唱的地方会编字幕（「作词作曲 人物A」
    「中文字幕志愿者」「编曲:某人」「吉他:人物C」「制作公司 : 人物D」）。唯一入口是
    `asr._is_credit(start, line)`，四道闸：
    ① `HALLUCINATION_HARD` 硬短语（字幕 / 字幕组 / 志愿者 / 平台名 / 感谢观看 / 未经许可…）；
    ② `HALLUCINATION_PROMO` 推广 / 字幕残留（欢迎订阅 / 公众号 / 微信号 / 翻译: …）只丢短且
    无歌词标点的行；
    ③ `CREDIT_COLON` 与 `_looks_like_credit_line()`：**只认已知职务词** 的 `职务:人名` 或
    「职务 人名」字幕条（含吉他 / 贝斯 / 鼓手 / 键盘 / 钢琴 / 和声 / 制作公司 / 唱片公司 /
    发行公司…），别改成通用冒号 / 关键词判断 ——「她说: 别走」「作曲家的眼泪」「我的专辑」
    「她演唱的歌」「翻译成风」这类真歌词必须保留；
    ④ 开头 `TITLE_LINE_SECONDS`（10 秒）内的「歌名 - 歌手」。
    `filter_lines()` 与界面必须共用这一份，别各写一套。
    **刚写好的歌词必须当场显示、记录绝不许被清掉（T117）**：`_load_lyrics()` 里那条
    `self.lyrics.fresh(path)` 查表**不受 `force` 影响** —— `force` 只跳内存缓存。
    原来的 `if not force and …` 让 `_write_generated_lyrics()` 写完后那次
    `_sync_lyrics(force=True)` 读不到刚写的文件，接着"读不出来就清记录"把刚写进去的那条
    忘掉：歌词目录里有 `.lrc`、屏幕上却永远写着「这首歌还没有歌词」，那份文件成了孤儿
    （用户实测《歌曲A》）。另外清记录前要判镜像文件真的不在 / 是空的，
    文件还在就只让这一屏空着。
    **整行虚词不许写进用户的 `.lrc`（T117）**：`asr.is_noise_text()` 丢掉"只有一个汉字"
    与"整行都是 `的了着过是在啊呀哦嗯吧呢吗嘛啦就还也都`"的行（代词不收：`我们` 可以是歌词），
    并去掉紧邻的重复行 —— 小模型唱段里满屏「的 / 的都的」，用户看到的就是"内容差很多"。
    组件由 `downloader.py` 按需下到 `<程序目录>\extras\whisper`（运行时）与 `models\`（模型）：
    运行时 zip 只解 `RUNTIME_FILES` 那 5 个文件，模型走 `MODEL_URL` 流式下载，
    **`.dl-*.part` + 最后 `os.replace()`**，取消 / 断网把半份删干净，坏 zip 只返回文本不抛，
    **已经装好的那部分不再重下**。
    **组件是「运行时 + 模型」两件、约 1040 MB**（`downloader.COMPONENT_MB`）：
    `downloader.status()` 必须两件都在才 `ready`（模型小于 `MODEL_MIN_BYTES` 当残件，
    界面才会自动补下）；打开开关时组件不在就**直接开始下载**
    （设置页那一行状态已写明 \~1040 MB / 只下一次 / 音频不出本机），不再弹"要不要下"的确认框；
    无头环境一律不下载（任何测试都不许联网）。
    ⑥ **中文简繁设置只管"之后本机生成"的歌词，手动转换是单首手改副本**（T119 / T135）：
    `lyrics_script` 只有 `simplified`（默认）/ `traditional` 两档（配置 v19 → v20：
    旧的 `""` / 认不出的值回简体、`traditional` 保留）；
    **全局时间偏移 `lyrics_delay` 已在配置 v20 → v21 整项删除**（T136，用户确认不需要）：
    设置页没有这一项、`MainWindow._lyrics_offset_for()` / `LyricsPanel.set_offset()` 都已删，
    所有来源一律按歌词原时间轴显示；需要单首微调时用「编辑歌词」里的整首时间偏移
    （保存在手改副本里，绝不改原文件）；
    * **`lyrics_script` 只影响之后本机识别新生成的歌词**：`LyricsJob` 在任务开始时取一次
      （`normalize_setting()`，中途改设置不影响这一首），`_stream()` 逐句 + `done` 定稿
      各转一次。**改设置绝不批量重写已有歌词**（`_convert_generated_scripts()` 与
      `_lyrics_script_applied` 已删，升级迁移也只改配置）：旁挂 `.lrc` / 内嵌 / 参考目录 /
      联网歌词一律按原文保存并显示；
    * **手动「繁简体转换」按钮（T135）**在歌词卡片右下角（第四颗，`btn_convert` →
      `convertRequested` → `MainWindow.convert_lyrics_script()`），有词且不在识别中才可点；
      任何来源都能转，但只写 `<程序目录>\data\lyrics\歌名.edited.lrc`（`write_edit_text()`，
      `edited=True`、原版 `base_rel` 保留、源目录只读）；再点一次在同一份副本上转回去，
      「恢复原来歌词」照旧可用。方向由 `zhconv.auto_target()` 按文字自身判断：含日文假名
      （U+3040–30FF）/ 韩文谚文（U+AC00–D7AF）跳过；没有汉字（纯英文 / 数字）不转；
      有汉字（哪怕混英文）时按简体独有 / 繁体独有字符计数决定方向，数量相同就拒绝并说明。
      正文转换走 `lyrics.convert_lyric_text()`：时间标签（含一行多个）/ `[ti:]` 等元数据 /
      `[offset:]` / 换行 / 增强型词级标签位置一个都不动；
    * **切歌不再叫停上一首（T121）**：识别是多路后台任务（`_lyrics_jobs` / `_lyrics_queue` /
      `_lyrics_progress_by_path`），旧歌继续做到 100%、新歌另开一路，超过 `lyrics_parallel`
      （1\~5，默认 2）才排队，任一路 `finished` 后 `_pump_lyrics_queue()` 接着起；
      后台完成只落盘、不抢当前歌的面板 / 进度 / 状态行（`quiet=not current`）；
      只有同一首点「重新生成」才叫停它自己；
    * **`set_lyrics()` 不许清零 `_pos`**：识别途中每听出一句都会重推整份歌词，清零会让高亮
      闪回第一句再跳回来（只重算 `_anchor`；清成 empty / instrumental 时才归零）；
    * **滚动字幕不许压住来源行 / 进度条（T122 续）**：歌词正文走 `_lyrics_rect()`（底部给
      `SOURCE_H` / `PROGRESS_H` 留行）并在绘制时 `setClipRect()`；来源行与进度条各占底部一行，
      不许再共用同一条底线。设置 →「歌词」与 README「已知限制」同步写明：识别以中英文实测为主，
      日韩等其他语言尚未逐一验证。
    进度由 `_lyrics_progress()` **两处写**（状态行 + 卡片右上角 `set_progress()`，-1 收掉）；
    「文件 → 重新生成歌词（当前歌曲）」`regenerate_lyrics()` 的三条闸门（没在播 / 歌词功能没开 /
    选中的来源或组件不可用）各回一句人话、**不弹错误模态框**（只弹来源选择框，T147 起）；
    用户确认来源后**先清空程序侧旧歌词**（含手改副本）再按所选来源重建（见 ⑱）。
    `symmix/zhconv.py` 是纯函数（无 Qt / 不读配置）：OpenCC 单字表 + 自写多音词表
    （头发 / 干净 / 公里 / 心里 / 干涉 / 干杯…，见 `THIRD-PARTY-NOTICES.zh-CN.md` §4，Apache-2.0），
    **词表命中的那一段先摘出来再逐字翻**，否则「公里」会被二次翻译成「公裏」。
    `tests/test_lyrics_parse.py`（39 项）+ `tests/test_lyrics_store.py`（23 项）+
    `tests/test_lyrics_panel.py`（26 项）+ `tests/test_lyrics_pipeline.py`（71 项）+
    `tests/test_asr.py`（60 项）+ `tests/test_downloader.py`（19 项）+
    `tests/test_zhconv.py`（12 项）+ `tests/test_lyrics_edit.py`（12 项）钉着。

    ⑦ **识别结果到 100% 才显示、进度用进度条、歌词可手改 / 可重生成（T120）**：
    `_lyrics_partial()` 与 `job.partial` 的连接已经去掉 —— 用户明确要求
    “完全解析到 100% 之后再把歌词打出来”，半份歌词会让人以为后面的也做好了；
    面板上的进度是一条细进度条 + 百分比（`LyricsPanel._paint_progress()`），画在说明牌
    下方 / 卡片底部，**不是**右上角一个小角标。`LyricsJob` / `asr.transcribe()` 新增
    `prompt`（歌名 / 演唱者），填进 whisper.cpp 的 `--prompt`，压一压片头字幕幻觉。
    幻觉过滤补了**乐器演奏者 / 制作公司**这两档（`CREDIT_COLON` 里加
    吉他 / 贝斯 / 鼓手 / 键盘 / 钢琴 / 和声 / 制作公司 / 唱片公司 / 发行公司 / 版权…，
    `HALLUCINATION` 同步补）。`lyrics.read_embedded()` 新增 `SYLT` 与“带时间轴的 `TEXT`
    帧”（酷我 / 千千静听把整份 LRC 塞在那里，`repair_mojibake()` 修 Latin-1 声明的 GBK
    乱码）；`regenerate_lyrics()` 先收歌自带的歌词（旁挂 → 内嵌），没有才起识别线程，
    且 `edited=True` 的那份**拒绝覆盖**。面板右下角两颗按钮：`重新生成` /
    `编辑歌词`（`ui/lyrics_edit_dialog.py`，两列表格：时间点只读灰字、歌词可改，
    模态 + 置顶，加行 / 删行，保存只写 `<程序目录>\data\lyrics\` 并置 `edited=True`）。

    ⑧ **按钮状态 / 多路后台识别 / 英文识别与折行（T121）**：
    * `LyricsPanel._update_actions()`：`has_lyrics() and _progress < 0` 才启用「重新生成」
      「编辑歌词」，`set_lyrics()` / `set_progress()` 都刷新，禁用在
      `QToolButton#lyricsAction:disabled`；`edit_lyrics()` 没词 / 识别中拒绝，`regenerate_lyrics()`
      识别中拒绝，都不弹模态框；
    * 识别按 `lyrics_parallel`（1\~5，默认 2；配置 version 12 → 13）多路并行，切歌不叫停旧任务，
      满员才排队；`-t` 线程数按**真正同时运行的路数**摊薄（`batch = min(lyrics_parallel, 正在跑 + 排队 + 1)`，
  扣除已跑任务占用的额度，至少 1 条；`asr.threads() = max(1, min(8, 核数 - 1))`，单路吃满预算，T146）；
  后台结果静默落盘（`quiet`），不抢当前屏；
    * `asr.guess_language()` 有汉字 → `zh`、纯拉丁 → `auto`；英文曲目用英文 `--prompt`；
    * `_split_long()` 中文仍 26 字折行，英文 `MAX_LINE_CHARS_LATIN = 60` 且按词折行
      （`_split_latin()`），绝不劈单词；`tests/test_asr.py` / `test_lyrics_panel.py` /
      `test_lyrics_pipeline.py` / `test_lyrics_edit.py` / `test_settings_ranges.py` 钉着。

    ⑨ **长前奏首句对齐 / 参考歌词目录 / 来源可见 / 重新生成可选 / 手改副本与恢复（T122）**：
    * **首句对齐**：whisper 会把长前奏算进第一段、`.lrc` 起点写成 `0.00`（实测《Song A》
      第一段 stderr 是 `00:00.00 --> 00:23.72`，真正开口在十几秒）。**T153 起正常路径用
      `-ojf` JSON 的 token 时间戳对齐**：`_whisper_args()` 带 `-ojf`，`asr.parse_full_json()`
      取每段第一个真实 token 的 `tokens[*].offsets.from`（跳过 `[_BEG_]` / `[_TT_...]`），
      `_pump()` 优先用这些行；JSON 缺失 / 损坏时才退回 `retime_leading_silence()` 的旧兜底
      （stderr 每段结束时间 − `estimate_speech_seconds(text)`，只动起点 ≤ 0.75 秒的第一行、
      偏移 ≥ `MIN_INTRO_SHIFT = 2.0` 秒才动）。**不许再用“字数 × 0.092 秒”当正常路径**：
      慢歌一句唱 5 秒会被算成 1 秒，《歌曲B》首句从 0.71 被推到 5.36（T153）。
      `tests/test_asr.py` 钉着（`-ojf` 参数、`parse_full_json()`、`_pump()` 优先 token 行）。
    * **两个歌词目录分开**：`lyrics_root` = **程序生成的歌词目录（可选）**（默认空 =
      `<程序目录>\data\lyrics`，所有写入只走这里）；`lyrics_ref_root` = **用户指定的参考歌词目录
      （可选）**（配置 version 13 → 14，默认空，**只读**）。`lyrics.build_reference_index()`
      递归扫 `.lrc/.srt/.txt`，按 `normalized_name` / `track_keys`（歌名、`艺术家 - 歌名`、
      `歌名 - 艺术家`、文件名，含去掉开头曲目编号的变体）建索引；**每个键保留所有候选**
      （`dict[str, list[ReferenceEntry]]`，不是只存一份 —— 同名不同版本 / 不同歌手不能互相
      顶掉，T132）。`lookup_reference_lyrics()` 用文件名 / 父目录里的歌手信息消歧，仍分不清
      就返回空路径 + `ambiguous=N`（**宁可不选**，由主窗口状态行与歌词卡片说明“这次没有自动
      采用”，再走联网 / 本机识别；同分只按 `.lrc` > `.srt` > `.txt` 挑）。结果由
      `LyricsStore.copy_reference()` 原样抄进生成目录并记 `state=reference` +
      `origin=原文件路径`。查找优先级：**镜像 → 旁挂 → 参考目录 → 内嵌**；
      `_apply_lyrics_settings()` 在参考目录变了时清索引和内存缓存。
    * **来源必须让用户看见**：`LyricsPanel.set_source()` 在卡片左下角画一行「来源：…」
      （路径过长中间省略），`LyricsStore` 的 `origin` / `edited` / `state` 供
      `MainWindow._lyrics_source_text()` 拼句子；自动复用旁挂 / 参考 / 内嵌歌词时状态行再写一句
      「已复用…（不需要重新分析；不满意可点「重新生成」再选）」（同一来源不重复刷屏）。
    * **「重新生成」可选来源**：`_available_regenerate_choices()` 只读探测「歌曲自带（旁挂 /
      内嵌）」「参考歌词目录」「程序重新分析」；多于一项且非无头环境时 `_ask_regenerate_choice()`
      弹 `QMessageBox` 让用户选（取消 = 一个字都不改、选择框文案写明会先清空旧歌词含手改副本）；
      无头环境沿用"现成优先、没有才分析"，绝不弹框。T147 起**手改副本在用户确认来源后也一并清空**
      （旧的 `edited` 早退闸门已删）；`regenerate_lyrics()` 先只读校验所选来源 / 组件 / 联网元数据，
      校验不过不动旧词，再 `_reset_lyrics_for_regenerate()` 清记录 / 镜像 / 任务并置
      `_lyrics_regenerating`；`_collect_source_lyrics()` 按 `kind` 可指定来源。
    * **手改副本 + 恢复原版**：`LyricsStore.write_edit()/write_edit_text()` 写
      `歌名.edited.lrc`（`lyrics.edited_rel_path()`），原版留在原 `rel`；记录里 `rel` 指向副本、
      `base_rel` 记原版、`edited=True`。`rename()` 同时搬原版与副本；`forget(delete_file=True)`
      两个文件一起删。`LyricsStore.restore_original()` 把 `rel` 指回 `base_rel`、清 `base_rel`、
      `edited=False`（副本文件留着不删）。`LyricsEditDialog` 左下角「恢复原来歌词」由主窗口按
      `can_restore()` 启用；点了只切换生效文件，不改写任何歌词内容。
    * 配置项 `lyrics_ref_root`（T122）；`tests/test_asr.py` / `test_lyrics_parse.py` /
      `test_lyrics_store.py` / `test_lyrics_pipeline.py` / `test_lyrics_edit.py` /
      `test_lyrics_panel.py` 钉着（歌词链路 422 项 / 十五个文件，含 `test_lyrics_status.py` 11 项；加 T126 的
      `test_hardware_gpu.py` 19 项）。

    ⑩ **排队顺位 / 汇总进度 / 繁体职务幻觉（T124）**：
    * **等待队列按 FIFO 前进，绝不插队、也绝不打断在跑的任务**：并行满员时新歌排到
      `_lyrics_queue` 末尾（当前播放的歌也一样排队，保持真实顺位）；`_lyrics_jobs` 里
      已经在跑的 whisper 进程一个都不叫停（每路约 2.2 GB，重来还会丢掉已算的进度）；
    * 排队提示必须带**位置**：`_lyrics_queue_ahead()` 算“正在跑 + 更早排队”的 N 首
      （3 路在跑 + 2 首更早排队 + 当前 = 第 6 位 → 前面 5 首），面板说明写「前面还有 N 首」；
      队列变化时 `_pump_lyrics_queue()` / `_lyrics_job_finished()` 立刻刷新，前面完成一首
      这个数就减 1；状态行只写「排队 M 首」，不再重复“当前曲目前面还有几首”；
    * **左下角歌词汇总**：`_lyrics_status_summary()` 拼「几首在跑（歌名 + 百分比）+
      排队几首」，`_on_poll()` 每 `LYRICS_STATUS_TICKS`（20 拍 ≈ 2 秒）调
      `_lyrics_status_tick()` 刷新（排队数随之动态变化）；别的操作调 `set_status()` 会临时
      占用状态栏（`_status_kind="message"`），歌词进度不抢；
      临时消息到点后 `_refresh_status()` 自动把汇总接回来，`seconds=0` 的钉住消息不被冲掉，
      没有歌词任务时 `_refresh_status()` 照旧清空并收起整行（不变量 6 仍然成立）；
    * **繁体职务词也属于幻觉**：`asr.HALLUCINATION` 补 `詞曲`（原来只有简体 `词曲`），
      用户实测《01歌曲F》（佛曲、没有唱词）片头被 whisper 编出两行「人物O 詞曲 人物A」，
      整行按已知职务关键词丢弃；这不是读到了别的曲目 —— 识别输入只有这一首歌的 PCM，
      是模型在长前奏 / 非唱段上的训练数据幻觉。`tests/test_asr.py`（+1）与
      `tests/test_lyrics_pipeline.py`（+2）钉着。

    ⑪ **第一窗只吐片头幻觉时重听 10\~40 秒补回开头歌词（T125）**：
    * 整曲识别时 whisper.cpp 的 30 秒窗口可能被「作词 / 制作公司」等片头字幕占满，
      真正的开头歌词被整段跳过（实测《歌曲E》丢了 17\~30 秒，第一条直接从 `30.00` 开始）；
    * 触发条件必须窄：`needs_prefix_retry(raw_rows, rows)` 只在「前 30 秒没有保留下任何歌词，
      但模型在前 30 秒输出过原始行（被 filter 丢掉的幻觉 / 虚词）」时为真；长前奏既无歌词
      也无幻觉 → 不重跑，别让每首歌都多跑一遍；
    * 重跑必须截 **10\~40 秒**（`PREFIX_RETRY_SKIP_SECONDS = 10` / `PREFIX_RETRY_SECONDS = 40`）：
      从 0 秒重听 40 秒仍会偶发先吐同一批字幕，截 45 / 60 秒又会只从 30 秒开始；实测 10\~40
      能稳定拿回 16.97 / 17.98 / 21.02 / 28.68 秒的句子；
    * 重跑结果时间整体 `+10` 秒，只补到整曲结果第一条之前（`merge_prefix_rows()`），30 秒之后
      一律以整曲结果为准；边界若 2.5 秒内重复 / 互相包含（28.68「开头示例歌词」vs 30.00
      「示例歌词」），保留开头那句。进度 100 在重跑结束后由 `transcribe()` 才报，
      `_pump()` 用 `raw_sink` 收集过滤前原始行、用 `finish_progress=False` 暂停提前报 100；
    * 旧 `.lrc` 不会自动重写，用户需在歌词面板点一次「重新生成」。`tests/test_asr.py`（+4）钉着。

    ⑫ **图标配色 / 图例 / 开唱后再自动识别（T125 续）**：
    * **除「失败」保留警示红外，其余六种状态图标都跟着界面强调色走**（`lyrics_status.paint_status()` 把
      `accent` 传进 external / generated / edited / instrumental / analyzing / queued）；别再让某一个
      状态钩回 `theme.MUTED` 或写死琥珀色 —— 换主题 / 换配色时行尾图标必须一起变。
    * **歌词卡片顶部有一行七图标图例**（`LyricsPanel.LEGEND_ITEMS`，短词 + 同一套 `paint_status()`
      画法）：常规高度 `HEIGHT = 128`，对比模式压到 `COMPARE_H = 88` 时自动收起（`LEGEND_MIN_HEIGHT = 104`），
      横向仍然 `sizeHint() == 0` 不顶宽；设置 →「歌词」里另有完整文字说明。
    * **没歌词的歌切过去不立刻识别**：`_sync_lyrics()` 不再直接 `_maybe_auto_lyrics()`，先走
      `_arm_lyrics_wait()` 挂倒计时；等待秒数 `lyrics_start_delay`（10\~30，默认 15，配置 version 14 → 15），
      提示写在歌词卡片的说明牌里（带剩余秒数）。**只累计实际播放时间**：`_on_poll()` 的
      `_tick_lyrics_wait()` 只在 `engine.is_playing` 时加时；暂停冻结、`stop()` 清零、`play_index()` /
      `_clear_now_playing()` 整条作废并从头计；已有歌词 / 纯音乐 / 失败到上限的歌不等；手动
      「重新生成」立即开始（`regenerate_lyrics()` 清掉等待再 `_start_lyrics_job`）。
      到点走 `_fire_lyrics_wait()` → 原 `_maybe_auto_lyrics()`（缺组件就先下，下完 `_arm_lyrics_wait()`
      凭 `_lyrics_wait_consumed_key` 直接接着识别、不再等一轮）；`_apply_lyrics_settings()` 里改了秒数
      当场按新值触发或刷新提示。`tests/test_lyrics_pipeline.py`（+7）/ `test_lyrics_panel.py`（+2）/
      `test_lyrics_status.py`（+1）钉着。
    * **删歌要连歌词任务 / 记录 / 歌词文件一起清（T125 续）**：`delete_track()` 成功或发现文件
      已不在时都走 `_purge_lyrics_for_deleted_track()` —— 正在识别的 `requestInterruption()` 并从
      `_lyrics_jobs` 摘掉，迟到的进度 / `done` 按 `_lyrics_cancelled` 忽略（不能把删掉的歌写回
      `.lrc`）；排队项从 `_lyrics_queue` 摘掉；`_lyrics_wait_key` 倒计时作废；
      `LyricsStore.remove()` 删对照表记录（有词 / 纯音乐 / 失败次数都算）与 `rel` + `base_rel`
      两份文件（程序生成 / 收集的 + 用户 edit 的副本）。`_on_poll()` 每 2 秒的
      `_check_lyrics_files_health()`（正在跑 / 排队 / 倒计时 / 当前曲目）和 `_library_ready()`
      重扫（旧全集里消失的曲目）都会兜底；**只认父目录还在、文件没了**（整个目录连不上 =
      拔盘 / 网络盘掉线，歌词一个字节都不动）。

    ⑬ **歌词识别设备可选 CPU / GPU，默认 CPU，有 NVIDIA 显卡才给 GPU 选项（T126）**：
    * `symmix/hardware.py` 探测本机：CPU 型号 / 物理核 / 线程 / 频率 / 内存；NVIDIA 显卡经
      `nvidia-smi --query-gpu=name,memory.total,driver_version` 拿型号 / 显存 / 驱动，并核对
      `nvcuda.dll` 才认为"可用 CUDA"（核显不进下拉框，也不再单独列在设置页）；
    * 配置 `lyrics_device`（`"cpu"` 默认 / `"gpu"`，配置 v15 → v16 只认这两个值，其余回 CPU）；
      设置 →「歌词」设备下拉框默认 CPU；只有 CPU 的机器下拉框只有 CPU 一项、下面不摆说明
      文字（省高度）；有 NVIDIA 显卡时多一项「GPU（显卡型号）」，下面只留一行说明：
      "可选择 GPU 加快歌词分析（通常约 10 倍，首次下约 423 MB 的 GPU 运行时）；如果系统因
      安全策略等原因无法使用 GPU，将自动切换为 CPU 完成"；CPU 型号 / 核数 / 内存 / 显存 /
      驱动 / 其他显示适配器清单**不再摆出来**；
    * GPU 运行时用官方 `whisper-cublas-12.4.0-bin-x64.zip`，只解 9 个文件（CPU 版 5 个 +
      `ggml-cuda.dll` / `cublas64_12.dll` / `cublasLt64_12.dll` / `cudart64_12.dll`）到
      `extras\\whisper-cuda`；`downloader.install(device="gpu")` 同时补 3.5 MB 的 CPU 运行时，
      这样 GPU 被驱动 / 系统策略（如 Windows 智能应用控制）拦住时还能退回 CPU；
      `downloader.status(device)` / `ready(device)` / `exe_path(device)` / `component_mb(device)`
      都按设备分（默认 CPU，老调用不变；GPU 总下载约 1463 MB = 1040 + 423）；
    * `asr.transcribe(..., device="gpu")` 用 GPU 的 `whisper-cli.exe`；`LyricsJob` 在 GPU
      失败（非取消）时自动用 CPU 再跑一遍，并在 `done` 的 payload 里标 `device="cpu"` /
      `gpu_fallback=True`；主窗口收到 `gpu_fallback` 后走 `_handle_gpu_fallback()`：
      立刻把 `lyrics_device` 写回 `cpu`（立即落盘）并用左半提示条钉住告知用户
      「系统暂时无法使用 GPU 识别，已自动改用 CPU 并切换识别设备」；
      `_lyrics_device()` 在配置写 GPU 但探测不到显卡时回 CPU，
      `_lyrics_ready()` / `_lyrics_component_mb()` 按当前设备判定；
      **退回通知必须当场发**（T126 续）：`LyricsJob.fallback` 在 GPU 失败、开始 CPU 重跑之前
      就 emit，主窗口 `_lyrics_gpu_fallback_now()` 立刻写配置 + 弹提示条，并同步正开着的
      设置窗口下拉框（`SettingsDialog.sync_lyrics_device()`）—— 不能等整首 CPU 跑完的
      `done` 才处理；设置页「已收录 N 首歌词 / 纯音乐」的统计要等 `lyrics_root` 控件建好再读
      （`_lyrics_store()` 控件未建时回配置值），否则构造早期异常被吞，永远显示 0；
      统计放回「歌词」标题后面同一排、用括号括起来（T137，`lyrics_stats`）；
      「中文简繁设置」的适用范围说明单独留在下拉框下面（`lyrics_script_hint`）；
    * 测试：`tests/test_hardware_gpu.py`（19 项：探测 / 迁移 / GPU 目录与文件 / GPU 安装 /
      asr 选对 exe / 后台退回 CPU / 退回时配置切 CPU 并提示 / 设置页中英文与保存 /
      **下拉框带显卡型号、有 GPU 才显示含安全策略自动退回 CPU 的说明、统计跟在歌词标题同一行**）。

    ⑭ **手动「这是纯音乐」+ 识别耗时 / 预计剩余（T128）**：
    * 面板底部那颗 **「这是纯音乐」**（`LyricsPanel.btn_instrumental` → `instrumentalRequested`
      → `MainWindow.mark_instrumental_manual()`）在没词 / 正在识别 / 排队时都可点，已标记后置灰；
      「文件」菜单有同一条「标记为纯音乐（当前歌曲）」。点一下必须同时：叫停本机任务
      （`requestInterruption()` + `_lyrics_cancelled`）、摘出队列、叫停联网查询并清候选 / 已试标记、
      作废开唱后等待倒计时、写 `state=instrumental`（`engine="user"`）、删镜像歌词、刷新行尾 /
      面板 / 状态行；只动 `<程序目录>\data\lyrics`，音乐目录只读；**用户手动点这颗按钮永远立即生效**
      （`mark_instrumental(..., allow_edited=True)`，连手改 `.edited.lrc` 与原版一起清掉，T136 续）；
      只有**自动判定**才继续把手改歌词当保护对象、默认拒绝覆盖；
    * 重启后绝不再自动分析：`_maybe_auto_lyrics()` / `_start_online_lyrics_job()` /
      `_online_job_done()` / `_continue_after_online()` / `_lyrics_job_done()` 都按
      `state == STATE_INSTRUMENTAL` 短路；`_load_lyrics()` 遇到纯音乐直接返回空（旁边的 `.lrc` /
      内嵌歌词也不许重新收进来把结论盖掉）；撤销照旧走 `clear_instrumental_mark()`；
    * `symmix/lyrics_timing.py` 是纯逻辑（不 import Qt / 不读配置）：`ProgressTiming` 采样
      `(时刻, 百分比)`，按**本阶段全程平均速度**算 `(100-p)/rate`（T146 删掉 25 秒短窗口：
      whisper.cpp 按 30 秒窗口成块汇报，短窗口会让 ETA 在十几分钟与几十秒之间乱跳）；进度回退只重置
      本阶段速度起点而 `已用` 继续累计；<5% / 样本不足返回 `None`（界面写「估算中」）；界面只把秒数转成粗粒度
      「N 秒 / N 分钟」，中文句子由 `trf()` 拼；
    * `MainWindow` 每 `LYRICS_TIMING_TICKS`（10 拍 = 1 秒）把「已用 m:ss / 预计还需约 N 分钟」
      推到面板；`LyricsPanel._paint_progress()` 按宽度从「已用 · 预计还需约」降级到
      「还剩约」→ 只有百分比；状态行识别进度与 2 秒汇总也带剩余时间；并行任务按 `path_key`
      各有一份计时器，收起进度一律走 `_show_lyrics_progress(-1, path=...)`（连耗时文案一起清）；
    * **纯音乐声明不是歌词（T129）**：`lyrics.is_instrumental_placeholder()` 只认
      「纯音乐 / 纯音乐请欣赏 / Instrumental」这类完整声明，且其余行只能是空行 / 标题 / 歌手行
      （含 ` - ` 或与 title / artist 对得上）；真歌词里唱到「纯音乐」不误判。
      `_load_lyrics()` 在镜像 / 旁挂 / 参考 / 内嵌任一来源命中就
      `mark_instrumental(engine=<来源状态>)`、删镜像并返回空（面板居中显示固定一句
「此歌曲为没有填词的纯音乐，请您欣赏。」（粗体 + 跟歌词色 / 主题走，T138）、
      行尾换成纯音乐图标）；`_available_regenerate_choices()` / `_collect_source_lyrics()`
      也跳过占位内容，不再把它当"歌曲自带的歌词"选项；
    * **纯音乐只允许重新生成，不许手填歌词（T129 / T168）**：`_update_actions()` 在
      `_state == "instrumental"` 时仍启用「重新生成」，但「编辑歌词」只在
      `has_lyrics() and not recognizing` 时启用 —— 已经认定是纯音乐（本机分析判成 / 手动标记 /
      联网结果 `STATE_INSTRUMENTAL` + `engine=online` 都一样）就等于「这首歌没有歌词」，
      再手写一份和记录自相矛盾（用户实测钢琴曲已标成纯音乐，「编辑歌词」还亮着）；
      `MainWindow.edit_lyrics()` 遇到 `lyrics.state(path) == STATE_INSTRUMENTAL` 直接用状态行
      回一句「这首歌已被认定为纯音乐：不能编辑歌词（想再找一遍请点「重新生成」）」（中英文进
      `i18n_catalog`），不弹框、不改任何记录 / 文件。想再找一遍的出口只有「重新生成」：
      `regenerate_lyrics()` 在用户选定来源后先 `clear_instrumental()` 再走联网 / 本机识别 /
      现成歌词（否则会被 `state=instrumental` 短路、点完没反应）；
    * **识别中「重新生成」「这是纯音乐」不许置灰（T138 续）**：`LyricsPanel._update_actions()`
      在 `_progress >= 0` 时把 `btn_regen` / `btn_instrumental` 保持可点（`btn_edit` /
      `btn_convert` 仍等识别结束）；`regenerate_lyrics()` 不再用“正在识别中：等完成后再重新生成”
      拦住，而是走 `_start_lyrics_job(path, force=True, restart=True)` 叫停这一首旧任务、按
      force 重排；选了现成歌词 / 联网来源时走 `_interrupt_lyrics_for()` 叫停旧任务并撤队列
      （不登记 `_lyrics_cancelled`，否则会把共用 key 的联网结果一起挡掉）；被标纯音乐的歌点
      「重新生成」要**当场撤掉面板那句纯音乐结论**（`set_lyrics(None, instrumental=False)`），
      不能进度走到 19% 还写着纯音乐、两颗按钮全灰。`mark_instrumental_manual()` 在
      `state=instrumental` 但仍有活动任务时也必须继续执行叫停，而不是回一句“已经标记”；
    * 测试：`tests/test_lyrics_timing.py`（7 项）+ `tests/test_lyrics_instrumental_manual.py`（12 项）+
      `tests/test_lyrics_panel.py`（+2 项）+ `tests/test_lyrics_parse.py`（+1 项判据）+
      `tests/test_lyrics_pipeline.py`（71 项，含识别中点重新生成叫停重排 + 单路/多路线程预算 + T158 钢琴幻觉）。

    ⑮ **联网歌词只查 LRCLIB、自动流程见 ⑲（T152 / T154）**：
    * **唯一在线源 = LRCLIB 公开 HTTPS API**（`https://lrclib.net`）：`lyrics_online.DEFAULT_SOURCES`
      / `BUILTIN_SOURCES` / `_FETCHERS` 只有 `lrclib`；旧的 `SOURCE_SITE_A` / `SOURCE_SITE_B`、
      它们的抓取函数和 `SOURCE_URLS` 都删掉，不许再偷偷加网页接口。
    * **绝不自动联网**：`_maybe_auto_lyrics()` 只做本地收录与本机识别；只有用户在「重新生成」里
      明确选择「在线查找歌词（LRCLIB）」才调用 `OnlineLyricsJob`。**空曲目时「重新生成」也必须可点**
      （它是手动在线查找的唯一界面入口）；无头环境永远不联网。
    * **合规客户端**：`USER_AGENT` 写清应用 / 版本 / 项目主页；`_http_get_json()` 每次请求前跑
      `_throttle()`（两次请求至少隔 `MIN_REQUEST_INTERVAL = 0.75` 秒，≈80 次/分钟，低于 LRCLIB
      对已识别客户端约 90 次/分钟的指引）；429 / 503 读 `Retry-After`（秒或 HTTP 日期），
      最多重试 `MAX_HTTP_RETRIES = 2` 次、单次等待封顶 `MAX_RETRY_AFTER = 30` 秒，并在 Retry-After
      基础上加最多 30% 随机抖动（免得大量客户端同一秒一起重试）。**不需要注册，也没有 App-ID 配置项**：
      已识别的 `User-Agent` + 0.75 秒节流（≈80 次/分钟）已经在 LRCLIB 对已识别客户端约 90 次/分钟的
      指引内；服务端密钥类请求头绝不保存、也不发送。
    * **配置 v23 → v24**：`lyrics_online_parallel` 收窄到 **1\~5、默认 2**；旧默认 10 迁到 2，
      手改越界夹进新范围。**v25 → v26** 新增 `playlist_sort`（默认 `default`，认不出的值回默认）
      与 `extended_audio_enabled`（默认 `false`），不改变既有联网行为；**v26 → v27** 主列表排序
      去掉 `directory`、加入 `genre`，旧值迁回 `default`；**v27 → v28** 新增
      `extended_audio_stats_seen`（默认 `false`，统计只自动报告一次）；**v28 → v29** 新增
      `playlist_sort_desc`（默认 `false` = 正序，只认 bool）。设置 →「歌词」显示 LRCLIB
      网址、自动获取等待 / 手动选择说明、0.75 秒节流 / Retry-After 说明；
      `lyrics_online_enabled` / `lyrics_online_sources` 仍是已删除的旧键（v17 → v18 迁移清掉）。
    * **设置页总开关联动**（沿用 T130）：歌词选项中全部收进 `self.lyrics_options` 容器，
      `lyrics_enabled` 关掉时整块 `setEnabled(False)`，**控件里的值原样保留**，保存时照常读取；
      `_sync_lyrics_enabled()` 初始化也调一次。
    * 「程序本地解析的中文简繁设置」下拉框按字长收窄，下面一行说明它只管本机生成歌词、
      其他来源按原文、单首用卡片按钮（T135）；全局「时间偏移」已删除（T136）。
    * **对比模式里歌词卡片的四颗动作按钮保持收起**（面板 88px < `ACTIONS_MIN_H=100`）。
    * 测试：`tests/test_lyrics_online.py`（87 项，含只允许 LRCLIB / 旧源已删、`User-Agent`、
      0.75 秒节流、429 `Retry-After` 重试、v23 → v24 迁移、自动流程边界（T154：等待后联网一次再本机、
      无头不联网，见 ⑲）、设置页置灰与值保留 +
      字形 / 偏移同一行、**多歌手标签拆分 / 合并 / 逐个重试与任一成员匹配**）；
      `tests/test_lyrics_panel.py` 补对比模式 88px 整栏收起、不再有 `btn_sources`、
      空曲目「重新生成」可点。

    ⑯ **多歌手标签必须分开 / 合并都试，不能把「人物P,人物Q,人物R;」当成一个人（T131）**：
    `lyrics_online.split_artists()` 按明确分隔符（`,` `，` `、` `;` `；`、带空格的 `/` `&`、
    `feat.` / `ft.`）拆名、去重、保序（`AC/DC` 这类没有空格的斜杠不拆）；
    `query_variants()` 依次给出 **原样 → 合并空格版 → 逐个歌手**，`search_candidates()`
    只在某个组合没拿到「`MEDIUM_CONFIDENCE` 以上的带时间轴候选」时才试下一个，避免请求数暴涨
    （只有纯文本时继续试，见 ⑰）；
    `metadata_score()` 的艺术家分改为 `_artist_similarity()`：逐个名字按字形 + 拼音比对，
    任一歌手对得上即 `artist_match=True`（顺序不同也算），**评分始终对着本地原始元数据算**
    —— 单个歌手只是检索手段，不能拿它当评分基准。实测多歌手元数据（如
    `人物P,人物Q,人物R;`）在 LRCLIB 返回不同顺序 / 只写部分成员的带时间轴候选时也能匹配（score 1.0）。
    `tests/test_lyrics_online.py` 四项钉着（split / query variants / 多成员评分 / 整串报错后重试命中）。

    ⑰ **联网歌词链路的收尾（T131 续）**：
    * **候选选择不是只看分数**：`lyrics_online.best_candidate()` 在带时间轴候选分数 ≥
      `max(MEDIUM_CONFIDENCE, 最高分 - TIMED_PREFERENCE_MARGIN(0.12))` 时优先选它
      （省掉整首歌本机识别）；`search_candidates()` 只有在拿到「像样**且带时间轴**」的
      变体后才停止歌手重试，并把 best_candidate 排在第一位；`OnlineLyricsJob` 的
      `candidate` 与之同源。
    * **纯文本候选状态 + 空/失败 ASR 不丢联网结果**：`_online_job_done()` 对中等置信度以上
      的纯文本也写状态行（`联网找到纯文本歌词（{provider}）…`）；`_lyrics_job_done()` 在
      `ok=False` 或 `segments` 为空时先走 `_adopt_online_without_asr()`，强匹配在线纯文本
      直接采用，不再落进纯音乐 / 失败分支。
    * **联网搜索并发上限**：配置 `lyrics_online_parallel`（T152 起 **1\~5、默认 2**，配置 v23 → v24，
      `LYRICS_ONLINE_PARALLEL_*`）只作兜底；请求之间另有 0.75 秒串行节流。超出的按 `_online_queue`
      FIFO 排队，`_online_job_finished()` → `_pump_online_queue()` 补位；删除 / 纯音乐 / 关窗口要清队列。
      联网线程只发元数据、内存很小，真正要守的是公共 API 的频率限制。
    * **无时间轴歌词可滚**：`LyricsPanel.wheelEvent()` / `scroll_plain_lines()` 按行滚动、
      边界夹住、换歌词回顶部；`paintEvent` 只画裁剪区内行并画 2px 细滚动条。
    * **`MAX_STALL_SECONDS` 生效**：`asr._pump()` 的后台监视线程在持续 900 秒没有任何输出时
      停掉进程并返回「识别超时」（不是 `cancelled`）；正常在刷进度的长歌不会被误杀。
    * **内存歌词缓存带音频指纹**：`MainWindow._lyrics_cache` 存 `((mtime_ns, size), Lyrics)`，
      命中前比对 `_file_stamp()`，同名音频被替换后立刻作废，不再绕过 `lyrics.fresh()`。
    * **`index.json` 保存失败要说话**：`MainWindow._lyrics_index_save_error()` 在每次写 / 删 /
      改记录后检查 `lyrics.last_error`，非空就红条 + 状态栏 `seconds=0` 钉住。
    * **测试**：`tests/test_lyrics_online.py` 87 项 + `tests/test_lyrics_pipeline.py` 71 项 +
      `tests/test_lyrics_panel.py` 26 项 + `tests/test_asr.py` 60 项 + `tests/test_zhconv.py` 12 项；
      全文当前 **1231 项**。

    ⑱ **「重新生成」先清空再重建（T147）**：
    * 用户确认来源后先 `_reset_lyrics_for_regenerate(path)`：撤掉本机 / 联网 / 排队 / 开唱后倒计时，
      `lyrics.remove(path)` + 兜底 unlink 镜像与 `.edited.lrc` 一起删，清 `_online_candidates / _force`、
      进度与计时，并在内存集合 `_lyrics_regenerating` 记上这一首（**只放内存**，
      写 `index.json` 会在崩溃后永久卡住）；
    * **重建期间禁止自动取词顶回旧旁挂**：`_load_lyrics()` 遇到 `_lyrics_regenerating` 直接返回空
      （不受 `force` 影响），`_arm_lyrics_wait()` 不再给这一首挂倒计时；`_lyrics_empty_hint()` 给
      专用提示（联网查询中 / 正在重新生成，不沿用旧歌词）；
    * **校验先于清空**：取消 / 现成来源读不到了（`_regenerate_source_ready()` 只读复核）/
      重新分析组件没装好 / 联网没有歌名或源，旧歌词一个字都不动；组件装好后
      `_lyrics_download_done()` → `_resume_pending_regeneration()` 自动接着跑，用户不用再点一次；
    * **结果与失败**：`_lyrics_job_done()` / `_write_generated_lyrics()` / `_write_online_merge()` /
      `_mark_instrumental()` 入口 `discard(key)`；失败（`ok=False` 或没听出词且非纯音乐）时也释放，
      恢复正常空歌逻辑（T152 起失败后不自动联网；T154 重新引入一轮 `_online_attempted`，只允许自动流程在等待后查一次，失败重试仍只走本机识别）；
      旧联网任务迟到的 `done` 由 `_online_job_done()` 校验 `sender is _online_jobs[key]` 忽略
      （测试直调 sender 为 None 仍放行）；删歌 / 手动纯音乐 / 换歌词根目录同步 `discard(key)`；
    * **手动选在线查找（LRCLIB）**：`search_candidates(..., force=False)` 与
      `OnlineLyricsJob(..., force=False)` 透传 `force=True`，`_launch_online_job()` 传下去，
      绕过进程内 `_SEARCH_CACHE` 真的重查一次（新结果仍写回缓存）；`tests/test_lyrics_regenerate.py`
      12 项钉着。

    ⑲ **歌词来源优先级与两级选择（T154）**（在 ⑮ 的 LRCLIB-only / 节流 / 合规之上重排自动流程）：
    * **优先级固定**：已有镜像（手改副本 / 已确认选择）永远第一；其后 **内嵌 → 旁边同名文件
      （.lrc/.srt/.txt，可多份）→ 参考目录**。`lyrics.collect_local_lyrics_sources()` 是唯一只读
      探测入口，返回带 `kind/path/name/timed/lines/placeholder/key` 的候选；空文件 / 读不出不列，
      纯音乐声明单列 `placeholder=True`（没有别的可用来源才标纯音乐）。
    * **多份不擅自挑**：`_load_lyrics()` 发现多份且没有有效 `source_choice` 时只记候选
      （内存 `_lyrics_pending_local` + `index.json` 的 `source_candidates` / `source_candidates_sig`）
      并返回空；当前曲目按「自动获取歌词等待」累计实际播放时间后由 `_resolve_pending_local_lyrics()`
      询问一次，选中的写入 `source_choice` / `source_choice_sig`。**后台曲目绝不弹窗**（只记待选择），
      无头环境按固定顺序取第一份。用户确认的选择只要那份还在候选里就永远优先（新出现更高优先级来源
      也不顶掉）；镜像丢了也照 `source_choice` 重建。
    * **自动流程**：本地没有 → 等待到点 → 非无头且总开关开着时**自动查一次 LRCLIB**
      （`_online_attempted` 每首一轮只查一次）→ 强匹配带时间轴直接采用；纯文本 / 无结果 / 失败 →
      `_start_auto_asr()` 本机识别（组件没装照旧自动补下）。**识别失败后恢复等待、重试仍走本机，
      绝不回头再联网**；`_continue_after_online()` 必须直接走本机，不能调回 `_maybe_auto_lyrics()`。
      无头环境自动路径仍然绝不联网。
    * **「重新生成」两级**：`_available_regenerate_choices()` 顶层给 `local`（候选一并带出）/
      `online` / `analyze`；顶层框 `RegenerateChoiceDialog` 本地按钮按 0 / 1 / 多份写
      「本地歌词（没有可用来源，置灰）」/「本地歌词（内嵌歌词）」/「本地歌词（N 份可选）」。
      选中 `local` 时：只有一份直接采用；多份（即使上次选过）一律开 `LocalLyricsChoiceDialog`，
      上次选择只作默认高亮、允许改选。**取消二级选择 = 整次取消**（状态行「已取消重新生成」），
      不落到联网 / 本机、不清旧歌词；顶层取消同样一字不改。`_collect_source_lyrics()` 新增
      `embedded` / `sidecar` / `reference` 单档并兼容旧 `builtin`，写盘成功后 `remember_local_choice()`。
    * **`index.json` 新可选字段**：`source_candidates` / `source_candidates_sig` /
      `source_choice` / `source_choice_sig`；老表没有也能读；`put()` 写入非本地三档（联网 / 生成 /
      纯音乐 / 失败等）时清掉这些字段；`rename()` 原样搬走。候选集合和指纹没变时不重复落盘。
    * **界面/设置文案**：等待项改名「自动获取歌词等待（10\~30 秒）」，说明覆盖联网与本机识别、本地多份
      到点询问；联网并发说明写明 **0.75 秒全局限流不因并发数调大而变快**，以及自动查询 / 手动选择两条路。
      顶栏说明先本地后联网；`lyrics_source_dialog` 的全部文案进 `i18n_catalog`（含英文）。
    * 测试：`tests/test_lyrics_sources.py` 12 项 + `tests/test_lyrics_online.py`（自动流程改等待后
      联网一次 + 设置说明）+ `tests/test_lyrics_pipeline.py`（重生成顶层选项）+ 其它歌词链路回归；
      总数 **1231 项**。

    ⑳ **两轮联网查询 + 文件名元数据修复（T163）** —— 规则与阈值集中在 `symmix/lyrics_online.py` 的模块文档字符串 + 常量区（`TITLE_MATCH_MIN 0.99`、`DURATION_MATCH_TOLERANCE 2.5`、`STRICT_ARTIST_MIN 0.72`、`ALIAS_ARTIST_MIN 0.50`、`TEXT_MATCH_MIN 0.90`、`ASR_TEXT_MIN_SIM 0.35`、`FILENAME_HYPOTHESIS_MAX 4`、`ALBUM_MATCH_MIN 0.85`），这里只列不变量：
    * **元数据组装**（`metadata_hypotheses()`、`filename_tokens()`、`strip_filename_suffixes()`）：标签齐全原样用；缺歌名 / 歌手由文件名补（先剥末尾 `(Live)` / `（伴奏）` / `[HQ]` 等括注；分隔符 `- – — _ | · ~`；纯中文可按空格拆，中英混写只在中文块 ↔ 英文块交界处拆；与原标签字段相同 / 互相包含的 token 不能填缺的那一项；标签标题就是文件名时当它没标题）。多歌手保留原串交给 `query_variants()`；单词文件名只查歌名。
    * **文件名解析（T164 / T167）** —— `filename_token_lists()` 返回全部候选切分（`filename_tokens()` 仍返回第一个，向后兼容）：公共预处理剥末尾括注、没闭合的半截括号（`Song (Live`）、`-1` 去重后缀（最多两位数字，`Band-182` 不剥）、开头曲目编号（`401 - `、`01示例曲目`）与 T162 的专辑前缀（归一化后不足 4 字符的前缀如 `X21-` 不再被吃掉）。中文沿用 T163 规则；纯英文按可信度**只挑一个**边界（T167）：有两侧带空格的连接符 / `| · ~` 时它就是唯一边界（不再试连字符、不再补「整串当歌名」），否则用连字符的**最后一个**（`Artist O-P-Title K`、`Artist Q-777_Artist R-Title L`、`Artist X-Y-Title U`；前面的连字符属于歌手名），连续的一串 `--`（`Title--O`）算标题文字，再否则用第一个 `_`（`Artist N_Piano Sonata…`）。边界左侧的 `_` 表示多个歌手，用 `、` 连接（交给 `query_variants()` 拆着试）；纯英文永远不按空格拆；整串只有一个连字符又没有任何空白（`Self-Control` / `Alpha-Beta`）时整串歌名优先、再试左右互换，`123-456` / `Band-182` 不拆；只认出一个连字符边界时才把整串补在最后当兜底。泛称歌手（`Various Artists` / `Classical Artists` / `群星` / `V.A.`）当「没有歌手」；`_stem_halves()` 认出 `_online_meta()` 按 `" - "` 劈出来的假标签（`示例歌名 - 示例艺术家` 会歌手 / 歌名对调）并把文件名推导的另一种顺序补在后面；「标签标题就是文件名」的判断也比**原始** stem（未打标签的 `示例艺术家-示例歌名乙(Live)`），一个可读字符都没有的标签（`ӭ`、`-`）当缺失，`_NORM_BAD` / `_CJK` 保留假名与谚文。
    * **第一轮**：按每个 `(歌名, 歌手)` 假设查；带时间轴 + 歌名吻合 ≥ `TITLE_MATCH_MIN` + 时长差 ≤ `DURATION_MATCH_TOLERANCE` + 歌手 ≥ `STRICT_ARTIST_MIN` 立即采用。本轮 `meta_score ≥ MEDIUM_CONFIDENCE` 的候选都作为**参照文本**。
    * **第二轮**（第一轮没采用才发）：**只用歌名查**（与第一轮查询串去重）。有参照文本 → 歌词文本相似度 ≥ `TEXT_MATCH_MIN` 采用它的时间轴（`note.kind="text_match"`）；没有 → 歌手 ≥ `ALIAS_ARTIST_MIN` **且**专辑印证（`album_corroborates()`：候选专辑含本机歌手名，或双方专辑名相似；`note.kind="alias_artist"`）。被这样采用的候选置 `alias_adopted=True`，`adopt_timed_candidate()` / `merge_with_asr()` 不再要求 `meta ≥ STRONG_CONFIDENCE`；`OnlineCandidate` 新增 `album` / `alias_adopted` / `note`。
    * **本机识别门槛**：歌手不严格匹配（也不是别名采用）时，在线文本与本机识别文本相似度必须 ≥ `ASR_TEXT_MIN_SIM`，否则不保留在线文本。
    * **字形归一**：`_cmp_text()` / `text_similarity()` 只在比对前繁转简；落盘文件不改写。
    * **结构化说明**：`lyrics_store.put()` / `write_bytes()` 与 `MergeResult` 增加可选 `note` dict（状态不是联网时清掉）；`_lyrics_origin_text()` 的 STATE_ONLINE 追加 `_online_note_text()` 拼出的中英文句子（如「歌手名写法不同（歌乙）· 歌词文本与本机可用的同歌手版本一致 99%」），`_write_online_merge()` 的采用回执也追加同一句。
    * **接线**：`OnlineLyricsJob(..., stem=, album=)` 透传给 `search_candidates(..., stem=, album=)`；主窗口用 `_online_hypotheses()` / `_online_extra_meta()` 算假设，`_online_meta()` 仍是三元组（测试会替换它）。手动选「重新生成 → 本地生成」后把 key 补回 `_online_attempted`，识别失败后的自动流程不再悄悄联网。
    * **无歌手标签采用 / 查询字形变体 / 挑时长最接近的一档（T165）**：**所有**元数据假设都没有歌手（`artist_unknown`）时，第一轮只按「带时间轴 + `_duration_close()` + `title_ratio >= TITLE_MATCH_MIN`」采用；这样采用的候选置 `OnlineCandidate.title_only=True` + `note={"kind": "title_only", "online_artist": …}`（`_is_adopted()` = `alias_adopted or title_only`，`adopt_timed_candidate()` / `merge_with_asr()` / `best_candidate()` / 收尾排序都认，被采用的永远排第一）。只要有一条假设带歌手，歌手严格门槛不变。`_pick_closest_duration()` 把每轮（第一轮、第二轮）**全部**合格候选摆在一起，挑 `|本机时长 - 候选时长|` 最小的一档（并列再比元数据分、分数、文本一致优先、行数），不再“谁先返回用谁”。`is_chinese_meta()`（含汉字、不含假名 / 谚文）+ `title_script_variants()`（简体 → 繁体 → 原样，按字面去重）+ `script_query_variants()`（与歌手名变体配对，`query_variants()` 语义不变）只在查询时用字形变体；某个变体拿到合格候选就停（第二轮同理，简体拿到够像样的带时间轴候选就停）；落盘歌词 / 本机元数据绝不改写。`_online_note_text()` 为 `kind="title_only"` 写出「本机没有歌手标签，按歌名与时长匹配采用（在线歌手：…）」（中英文进 `i18n_catalog`），本机没有歌手时不说「歌手名写法不同」。
    * 测试：`tests/test_lyrics_online.py` 80 项（T163 新增 15 + T164 新增 5 + T165 新增 11 + T166 新增 6 + T167 新增 3 + T169 新增 5 + T170 新增 2 + T171 新增 2）+ `tests/test_lyrics_parse.py` 39 项（T166 新增 1）+ `tests/test_lyrics_regenerate.py` 12 项（新增 1）；全套 **1209 项**。

    * **三段中文文件名 / 联网纯音乐声明 / 去掉「本地生成」提示（T166）**：`_chinese_token_lists()` 三段以上先给 `[第一段, 最后一段]`（`人物G-专辑A09-示例歌名壬` → 歌手 人物G、歌名 示例歌名壬），并保留旧的合并兜底，两段不变。候选内容只有一句纯音乐声明（`lyrics.is_instrumental_placeholder()`，现在也认 `This track is instrumental` / `This is instrumental` / `Instrumental track|version` 与句末句点）时**不是歌词**：只有第一 / 第二轮都没采用到真歌词、歌名吻合 ≥ `TITLE_MATCH_MIN` 且时长差 ≤ `INSTRUMENTAL_DURATION_TOLERANCE`（5 秒）才置 `OnlineCandidate.instrumental=True` + `note={"kind": "instrumental"}` + 分数抬到 `STRONG_CONFIDENCE`；`_is_preferred()`（`_is_adopted()` 或 instrumental）让它在 `best_candidate()` 与收尾排序里排第一，而 `adopt_timed_candidate()` / `merge_with_asr()` 仍不把它当歌词写盘；带时间轴的真歌词永远优先于纯音乐声明。`MainWindow._online_job_done()` → `_mark_online_instrumental()` 写 `state=instrumental`（`engine="online"`）且**绝不启本机识别**（纯钢琴曲上 Whisper 会编出整屏幻觉歌词）；手改歌词仍受保护。`_online_note_text()` 不再追加「如不满意可点「重新生成」→「本地生成」」（词表那条也删了）。测试：`test_lyrics_online.py` 新增 6 项（共 68 项）+ `test_lyrics_parse.py` 新增 1 项（共 39 项）；全套 **1184 项**。

    * **叠了多层副本后缀的文件名要剥干净（T169）**：`_FN_COPY_MARK`（`副本` / `拷贝` / `拷貝` / `Copy`，可带 `(2)` 编号与半截扩展名如 ` - Copy.mp3`；中文允许空格或连字符分隔，英文 `Copy` 必须带 `-` / `_`）在 `strip_filename_suffixes()` 里循环套用；`_LEADING_TRACK_NO` 顺带剥 `\d{1,6}_`（`123456_…`）；`_english_token_lists()` 忽略后面紧跟小写字母的连字符（`A-flat` / `F-sharp`），让下划线边界或整串生效；`metadata_hypotheses()` 在 `_is_copy_marker_text(tag_title)` 与 `_tag_is_filename_split(tag_title, tag_artist, stem)` 同时成立时丢掉假标签（`_online_meta()` 把 ` - 副本` 劈成了「标题」），改由文件名推导干净假设。测试：`test_lyrics_online.py` 新增 5 项（共 76 项）；全套 **1192 项**。

    * **标签标题带末尾括注（`示例歌名癸 (Live)`）时干净歌名也要查一次（T170）**：实测 `示例歌名癸 (Live) - 示例艺术家.flac`（标签标题 `示例歌名癸 (Live)`、歌手 `示例艺术家`）—— `strip_filename_suffixes()` 只在文件名**主干末尾**剥 `(Live)`，真实标签标题走的是 `clean_track_title()`（只剥曲目编号 / 歌手前后缀 / 专辑+编号前缀、**不剥括注**），`(Live)` 又夹在文件名中间，`_stem_halves()` 也查不出假标签。旧逻辑唯一假设是 `(示例歌名癸 (Live), 示例艺术家)`：LRCLIB 对这个标题只有纯文本，带时间轴的 11 条全在干净歌名 `示例歌名癸` 下，采用不了只能回退本机识别（截图停在 6%）。现在 `metadata_hypotheses()` 的 `add()` 把**原样与剥掉括注的干净歌名**都列成假设（原样排前面：真有 Live 版歌词先用它），`(Live)` / `（伴奏）` / `[HQ]` / 半截括号与副本后缀走同一个 `strip_filename_suffixes()`；     只是多一条查询假设，不改写本机元数据与落盘歌词。测试：`test_lyrics_online.py` 新增 2 项（共 80 项）；全套 **1209 项**。

    * **坏标签里夹了英文残片时也要退回文件名（T171）**：转存的 `356首付费绝版歌曲【转存即听】` 那批 WMA 的标题只剩「字节被按错编码解过一遍」的残片（``֥Щ`ɣinstrumental``、`ӭ`、`Ч`、`ө֮`、`11 ףգ`、`ѻ- Ԥı(2012 DJQQ Club M`）—— 原字节已经丢了，`repair_mojibake()` 只管「声明 latin-1、实在 GBK / UTF-8」，修不回来，只能当「没有标签」。判据是 `tags.looks_garbled()`（纯函数，只认正面证据：一串里同时出现两个互不相干的字符块；或希伯来 / 亚美尼亚 / 阿拉伯 / 注音扩展这类罕见字符块与拉丁字母、数字、汉字混写；或整串只剩一截异文字符且不足 3 个字符）；真俄文 / 希腊文标题与「正区西里尔 / 希腊 + 拉丁」的混写（`DJ Клуб`）原样不动（1\~2 字纯俄文 / 希腊文会被当成坏标签，代价写在 docstring 里）。三个调用点：`read_tags()` 把坏标题 / 歌手 / 唱片集 / 流派清空（`_clean_tag()`），`build_tracks()` 把老 `cache.json` 里的坏值一并清掉并写回，`metadata_hypotheses()` 丢掉坏标题 / 歌手、改由文件名给出假设 —— 旧判据「有没有一个可读字符」被 `instrumental` 这个英文词骗过，于是拿整串乱码去查。`てすと歌手-てすと歌名乙.wma` 现在显示文件名主干（日文，不再是「乱码 + instrumental」），联网查询按文件名的 `-` 拆成 `(てすと歌名乙, てすと歌手)` —— LRCLIB 有带时间轴记录（218 s，本机 217.66 s），「重新生成」直接采用、不再跑本机识别。测试：`test_tags.py` 新增 3 项（共 11 项）+ `test_lyrics_online.py` 新增 2 项（共 80 项）；全套 **1209 项**。

    * **联网「纯音乐」：源站声明与核实结论拆成两个字段，接受结论前还要本机 50% 抽样复核（T174 / T175）**：
      实测《示例歌名辛》（示例艺术家，FLAC，239 s）：LRCLIB 返回同名别版（`示例歌名辛 / 人物丁 / 282 s /
      instrumental: true`），播放器直接标成纯音乐、不再识别歌词。规则：
      1. `OnlineCandidate.instrumental_declared` = **源站声明**（`instrumental: true` 或一句
         `This track is instrumental`）；`OnlineCandidate.instrumental` = **已核实结论**。
         `_fetch_lrclib()` 只写声明；`fetch()` 把 `_FETCHERS` 返回的 `instrumental=True` 归到声明；
         只有 `search_candidates()` 的 T166 门槛（两轮都没采用到真歌词 + 歌名吻合 ≥
         `TITLE_MATCH_MIN` + 时长差 ≤ `INSTRUMENTAL_DURATION_TOLERANCE`（5 秒））才置
         `instrumental=True`（同时保留 `instrumental_declared=True`）。`_is_preferred()` 只认已核实
         结论；`adopt_timed_candidate()` / `merge_with_asr()` 对任何声明都不当歌词采用（核实与否都一样）；
         `to_dict()` / `candidate_from_dict()` 两个字段都往返，只有声明的空文本候选合法。主窗口只认
         已核实结论。
      2. **内部策略常量集中在 `symmix/asr.py` 顶部，不进设置界面、不写配置**：
         `ONLINE_INSTRUMENTAL_LOCAL_CHECK = True`、`ONLINE_INSTRUMENTAL_SAMPLE_RATIO = 0.5`、
         `ONLINE_INSTRUMENTAL_SAMPLE_REGION = "spread"`（另有 `"start"` / `"middle"` / `"end"`）、
         `ONLINE_INSTRUMENTAL_SAMPLE_BLOCK_SECONDS = 10.0`、
         `ONLINE_INSTRUMENTAL_SAMPLE_MAX_FRAMES = 80`、
         `ONLINE_INSTRUMENTAL_SAMPLE_VOICE_MIN_RATIO = 0.02`。
      3. 纯函数 `sample_windows()`（10 秒一块、均匀铺开：第一块从 0 秒起、最后一块贴曲尾；短歌只取
         一块；无效时长返回空）、`sampled_voice_ratios()`（每块 `voice_ratio()`，最多 80 帧）、
         `sampled_has_voice()`（**任一块**语音频段占比 ≥ 阈值就算人声；返回
         `{"has_voice", "ratio", "ratios", "windows"}`）。
      4. `ui/lyrics_job.py` 的 `InstrumentalSampleJob`（`ui_threads.track()`、可叫停；只解码 + 算占比，
         不识别、不写盘）。`MainWindow._online_job_done()` 起这条复核而不是直接标纯音乐；
         `_instrumental_sample_done()`：没听到人声 → 才调 `_mark_online_instrumental()`；听到人声 →
         丢掉联网结论（清 `_online_candidates`）、状态行写「联网说这首歌是纯音乐，但本机抽样听到了
         人声：继续本机识别歌词…」（`i18n_catalog`）并继续 `_continue_after_online()`；复核失败（解码
         失败等）→ 不能证明没人唱，保守地同样继续本机识别、绝不标纯音乐；后台曲目静默。删除 / 手动标
         纯音乐 / 重新生成用 `_drop_instrumental_sample()` 叫停线程并清待判定候选；迟到结果按
         `_lyrics_cancelled` 与 `state=instrumental` 忽略；`closeEvent` 一并叫停。
      测试：`test_asr.py` 新增 6 项（共 60 项）+ `test_lyrics_online.py` 新增 5 项（共 85 项）+
      `test_lyrics_pipeline.py` 新增 7 项（共 71 项）；全套 **1227 项**。
    * **同一份歌词文本对应多个时长版本时，去重留下与本机时长对得上的那条（T176）**：LRCLIB 会把同一份 LRC 挂在很多
      专辑 / 压制下（《示例歌名庚》：10 条带时间轴的歌词一字不差、时长 202\~215 秒，本机 211.55 秒）。
      `search_candidates()` 结尾曾按文本去重、**先到先留**（留下 202 秒那条，过不了 2.5 秒时长门槛），
      把第一轮已经用 `_pick_closest_duration()` 挑中的 211 秒那条丢掉，主窗口只剩纯文本、退回本机识别。
      现在按 `_dedup_rank()`（已判优先 → 分数 → 带时间轴 → 时长更接近本机 → 行数多）决定留谁，
      已经判为采用的那条（`cand is adopted`）永不被去重掉。测试：`test_lyrics_online.py` 新增 2 项
      （共 87 项）；全套 **1229 项**。

41. **图片墙滚轮缩放 / 放大拖动 / 自动暂停（T139）**：缩放、平移、细节图都只活在内存里
    （不写文件、不写配置）。五条纪律：
    ① **1× 仍然完全走原来的 `_pixmap / _compose` 路径**（切换动画、预解码、
    缓存上限一律不变）；`zoom > 1` 才单独按需解一张高分辨率细节图 `_zoom_detail`
    （`DETAIL_MAX_SIDE = 4096` 封顶，只留当前这一张，**不进 `_cache / _src`**）；
    ② **滚轮以鼠标位置为锚点**（鼠标下的基准图坐标缩放前后不变），范围 `1× ~ ZOOM_MAX(8×)`，
    `ZOOM_STEP = 1.25`；滚轮真的改变了缩放才自动暂停（1× 继续往下滚不暂停、不改变任何状态）；
    ③ **放大后左键拖动平移**，按 `(base * zoom - widget) / 2` 夹紧，不能把图片拖出可视区；
    1× 拖动无效也不翻页；光标：1× 箭头、放大后 `OpenHandCursor`、拖动中 `ClosedHandCursor`
    （`test_photo_does_not_show_a_hand_cursor` 钉的仍是 1× 那条）；
    ④ **只有轮播缩放和点「↺ / ↻」旋转会自动暂停**（`set_paused(True)`，按钮变「继续图片」）；
    「◀ 上一张 / 下一张 ▶」只是快看，**不动 timer、不改变暂停状态**；当前那张如果本来就暂停着，
    翻页后继续暂停；点「继续图片」恢复轮播但**不强行清掉当前缩放 / 旋转**（换图才恢复原样）；
    ⑤ **换图 / 旋转 / 删除 / 文件丢失 / 切换图片集合时缩放和平移一起清零**；放大期间
    `_schedule_prefetch` / `_prefetch_next` / `_prefetch_prev` 全部跳过（拖动不能被 40 ms 解码卡住），
    回到 1× 再续上预热；说明行由主窗口统一拼「正在查看 N% · 已暂停 · 随机显示全部 N 张」，
    英文词条 `正在查看 {percent}% · {rest}` 同步在 `i18n_catalog.CATALOG`。

42. **图片文字备注是独立用户数据（`data\notes.json`），不是设置（T140）**：`symmix/notes.py`
    把图片路径（`favorites.path_key()` 大小写不敏感）→ 备注文本存在 `config.data_dir()` 下的
    **`data\notes.json`**（原子写、`save()` 返回 bool 且绝不抛、`last_error` 记原因），
    `set(path, "")` 等于清除。六条纪律：
    ① **绝不自动清理**：删图进回收站还能还原，只有用户点「清除备注」或清空保存才删记录；
    ② **500 字上限**（`NOTE_MAX_CHARS`）：编辑框 `0 / 500` 计数器当场截断，`normalize_text()`
    再兜一次底；统一换行并去掉首尾空白；
    ③ **点「备注」先自动暂停**（`set_paused(True)`），保存 / 取消之后**仍保持暂停**，等
    「继续图片」再恢复；无头环境（`headless()`）只暂停不弹模态框；
    ④ **备注展示在图片外面**：`ui/note_bar.SlideNoteBar` 是**三行视口**（`LINES = 3`，
    高度 = 上下留白 + 3 × 正文粗体 `lineSpacing()`，**不写死像素**；正文与歌词共用
    `ui/text_style.body_font()` 的 1.2× 字号）。折行**保留用户自己的换行**；≤3 行静态显示，
    >3 行开头停 `TOP_HOLD_MS`（1.5 秒）后每 `LINE_SCROLL_MS`（4 秒）平滑上滚一行（行间不停，
    否则一行会变成 5.5 秒），到底停 `END_HOLD_MS`（1.5 秒）后跳回第一行（方案 A，不反向滚）。**所有可见行统一加粗 + `_lyrics_color()`**
    （与歌词当前句同一套色链：默认跟强调色 / 随机强调色，亮色主题下同样压暗；其余行用
    `theme.TEXT`）。**轮播暂停时备注照样滚**（暂停只是图片不换，用户明确要求）；换图 / 改备注
    回到第一行；只有**超过三行且看得见**才走表，隐藏 / 全屏 chrome 收起就停表；
    **「备注」按钮在底部按钮排里、紧挨「继续图片」前面**（`_action_buttons` 顺序：打开目录 /
    ♥ / 备注 / 暂停·继续 / 全屏 … 删除图片）——它是针对当前这张图的操作，和上一张 / 下一张 /
    继续图片同一层次（T140 修订，用户点名）；全屏 chrome 用 `_fs_chrome` 记账，收起时备注条
    跟着 footer 一起收，每拍 `_sync_slide_note()` 不许把它自己显示回来；编辑框打开时停
    `_fs_timer`，关掉再 `_wake_photo_chrome()`；
    ⑤ **图片侧三颗筛选互斥：只看备注 / 只看收藏 / 显示全部**（`_caption_row` 右端固定次序，
    固定文字、当前那颗亮整曲波形色（`accentToggle` 实心高亮，T141）、都挂 tooltip，「显示全部」永远贴行尾 T91）；**不存在"收藏且有备注"
    的交集，也没有「取消备注筛选」**（用户明确说不需要这种场景）；点一颗就把另外两种关掉
    （`MainWindow.set_image_filter()`；`SlideshowWidget._fav_only` / `_notes_only` 也互斥），
    只从内存 `_all_images` 重算、**绝不重扫磁盘**；手改配置两个都写 true 时以「只看备注」为准；
    筛空时墙体说明原因、留「显示全部」作退路；写失败要右半红条 + `set_status(..., seconds=0)` 钉住，
    而且**失败之后不许再写成功回执**。
    ⑥ **音乐侧标题行同样拆成两颗固定按钮：只听收藏 / 播放全部**（`PlaylistPanel.btn_favorites` /
    `btn_show_all`，`accentToggle` + `headerToggle` 的 checked 画实心整曲波形色 + 深墨字、不画对勾；点一颗发
    `favoritesToggled(True/False)`），和图片侧三颗左右对齐、每颗只管一件事；别再退回
    "一颗按钮改字来回切"（T90 那套动态改字已删）。
    `tests/test_image_notes.py`（24 项）钉着，总数 **989 项**。T140 修订（三行视口 / 滚动 /
    所有可见行统一配色 / 500 字 / 轮播暂停时照样滚 / 改宽与重套字体及轮询不清零滚动）由其中 8 项新用例钉着。

## 5. 常见改动清单（照着做，别漏步）

### A. 给主界面加控件 / 调整布局
1. 控件本身放 `ui/`，自绘类放 `ui/viz.py`，需要引擎数据的走 `set_engine()` / 显式 setter；
2. 在 `MainWindow._build_ui()` 里装配，顺序由 `left_layout` 的 `addWidget` 决定；
3. 需要新配色 → 加到 `theme.py` 的 QSS（按 `objectName` 选，比如 `QFrame#transportBar`）；
   界面强调色（播放键 / 音量条 / 勾选框 / 列表选中底纹）只能走 `theme.stylesheet(预设名)`
   重新生成整套 QSS（`accent` / `accent_dark` / `accent_hover` / `accent_pressed` 都由预设色派生），
   别在 QSS 里写死某个色号；
   波形 / 按钮颜色都只能往 `theme.WAVE_PRESETS` 里加预设（键 + 中文名 + 词表英文），
   新预设必须过 `tests/test_wave_colors.py` 的亮度 / 饱和度校验 —— 别在这里开自由取色；
4. 主窗口尺寸有限（默认 1200×680）：新控件要有明确的最小高度，**长文本用 Elide 且
   `QSizePolicy.Ignored`**，不能让长路径把窗口撑大；
   一排按钮的总宽超过它所在的栏时，`QHBoxLayout` 会静默压窄（见不变量 18 / T35），
   要么把该栏的最小宽度钉住，要么减字；
   **设置窗口里的提示文字（`objectName=timeLabel`）一律允许折行**：`QLabel` 不折行时
   `minimumSizeHint()` 就是整句宽度，而它常和下拉框 / 数字框挤在同一排 —— 英文那句比中文
   长一倍，一条提示能把整页顶到 1340px（设置窗口就要 1903px 宽，1366 的笔记本屏装不下）。
   折行之后还要给一个**可读下限**（150px 左右），否则窗口收到最窄时它被压成
   "一个字一行"。中文本就在一行内放得下，折行开关不会改变中文的宽度
   （`tests/test_i18n.py` 钉着"英文 ≤ 1200px、中文 ≤ 1000px"）；
   **实在挤不进同一排的提示就单独占一行**：波形配色的色号提示（`color_hint`，
   "动态 #… · 整曲 #…"）原来跟两颗下拉框同排，三颗配色都加上「随机（默认）」之后
   下拉框各自涨到 222px，那一排英文下要 1234px —— 挪到颜色行**下面单独一行**后
   英文 1059px、中文 896px（T85）。判断标准很简单：**这一排的最小宽度 = 各控件
   `minimumSizeHint()` 之和**，加起来超过 1150px 就别硬塞。
   **设置窗口本身是按屏幕可用区域定固定大小的（T144）**：5 个标签页都包在
   `QScrollArea` 里，底部「恢复默认 / 取消 / 保存」留在滚动区外；`settings_dialog_size()`
   把高封在 640、宽取内容最窄宽度与 900 的较大者再按可用区域收窄，`settings_dialog_position()`
   把整窗夹进屏幕四边。改设置页布局后要保证内容宽度仍是中文 ≤1000px / 英文 ≤1200px
   （`tests/test_settings_dialog_size.py` 钉着 1280×680 下按钮在窗口内、歌词页可滚、不横向滚），
   别把某一行重新顶宽到要横向滚；`SettingsDialog._measure_content()` 必须在本地化 + 折行
   之后 `invalidate()/activate()` 再量，否则英文会量到中文旧缓存。
5. 跑 `tests/ui_smoke.py .shots` 看截图，确认 1200×680 下没有挤压/重叠。

### B. 加一个配置项
`config.py` 的 `DEFAULTS` 加默认值 → 设置窗口加控件 → `MainWindow._apply_settings()` 里应用
→ 改动时 `self.cfg.set(...)` + `self._save_config_soon()` → 补 `tests/test_core.py` 的迁移/默认值用例。
数字参数**范围**写在 `config.py` 顶部的 `*_MIN` / `*_MAX` 常量和设置窗口的标签里
（「切换间隔（1\~60 秒）」「内存上限（256\~4096 MB）」），读配置时用 `clamp_number()` 夹一遍 ——
用户手改 `config.json` 也不该把程序推进没意义的区间（T68，`tests/test_settings_ranges.py`）。
控件那一步注意：数字框 / 下拉框用 `ui/arrow_widgets.py` 的 `SpinBox` / `DoubleSpinBox` /
`ComboBox`（裸类会被 QSS 吞掉箭头，T63），配色下拉框用 `ui/color_combo.ColorCombo`（T71），
勾选框用 `ui/check_box.CheckBox`（T34）。

### C. 加 / 改播放模式
`playlist.py` 顶部的 `MODE_*` 常量 + `MODE_ORDER` / `MODE_ICONS` / `MODE_LABELS`，
`next_index()` 与 `peek_next()` 两处都要覆盖到新语义（**两者必须一致**），再补测试。

### D. 修一个 bug
1. 先在 `TROUBLESHOOTING.md` 补一条（症状 → 判断依据 → 根因 → 修法）；
2. 再改代码，注释里写清"为什么必须这样"；
3. 补回归测试，测试 docstring 写清当时的症状（有的还写了量化指标，如单帧耗时）；
4. 最后更新 README 的测试条数与表格。

### E. 加一个主题 / 调主题颜色
1. 色号只往 `theme.PALETTES` 里加（暗 / 亮**两份都要有同名键**，
   `tests/test_theme_mode.py::test_palettes_have_the_same_keys` 会抓漏）；
2. QSS 里用占位符（`{bg}` / `{soft1}` / `{handle}` …），别写死色号 ——
   写死就意味着另一半主题里还是旧色（T37）；
3. 自绘控件里读 `theme.XXX` 模块级常量或 `_c(theme.LINE, alpha)`，别自己判断"现在亮还是暗"；
4. 新增选项：`config.py` 的 `DEFAULTS`（`ui_theme`，默认 `dark`）→ 设置窗口下拉框
   （`THEME_ORDER` / `THEME_LABELS`）→ `MainWindow._apply_theme()` 里生效；
5. 跑 `tests/ui_smoke.py .shots`，**亮色必须看 `16_light.png` / `17_light_compare.png`**：
   浅底上有没有残留白框、波形还看不看得清、图片墙留白是不是浅色。

### F. 打包 / 发一个 exe

1. `.\build_exe.bat`（幂等，1\~3 分钟）→ 产物 `dist\Symmix.exe`（单文件，约 60 MB）；
2. **必须**跑 `dist\Symmix.exe --selftest`，退出码 0 才算打包成功（2 = 依赖缺失）；
3. 只把 `Symmix.exe` 交出去 —— 不需要 `.venv` / `Symmix.bat` / `main.py`；
   `config.json` 等生成在 **exe 同目录**（见不变量 24）；
4. 加了新依赖 → 先看 `symmix.spec` 的 `EXCLUDES` 有没有把它误排掉；只加了纯 Python 模块
   一般无需改 spec（PyInstaller 顺着 import 走）；
5. 本机若开着 Windows 11「智能应用控制」，未签名的 exe **连启动都不允许**
   （`pyi-archive_viewer.exe` 也一样），此时改走源码验证：`python main.py --selftest`
   + 用 `PyInstaller.archive.readers.CArchiveReader` 静态查包（T41）。
6. **exe 属性里的元数据（`assets/version_info.txt`）只许写一张纯英文表**：
   `StringTable(u'040904b0', …)`，所有 `StringStruct` 的值必须是**纯 ASCII**，
   `VarFileInfo` 只登记 `[1033, 1200]`。理由是实测结论（T52）：Windows 属性页只显示
   `VarFileInfo\Translation` 的**第一条**、不按界面语言协商 —— 中文表排第一张毫无变化，
   只有 `Translation` 改成 `[2052,1033]` 才变中文；所以第二张中文表是"永远不会显示的陪跑文案"，
   而中文放第一条会让英文 / 日文 / 德文用户看到方块字。想要中文元数据只能另出一份 exe，
   别在同一个文件里塞两张表假装支持。资源是打包时塞进 PE 的，**改完必须重跑 `build_exe.bat`**，
   由 `test_core.py::test_exe_version_resource_is_english_only` 钉住。

## 6. 验收标准（每次改完自己过一遍，别等用户发现）

1. `.\.venv\Scripts\python.exe -m pytest tests -q` **全绿**（当前 1231 项，新增测试要让这个数变大）—— 再跑 `.\.venv\Scripts\python.exe tools\check_test_counts.py`，让两份 README 表里的逐文件数字永远没法跟真实漂移；
2. 动了界面 → `tests\ui_smoke.py .shots` 跑通，并**实际打开 `01_idle.png` / `02_scope.png` /
   `12_compare_on.png` / `13_compare_off.png` 看布局**：1200×680 下不能有控件被压扁、文字重叠、
   列表被挤成一条；「对比」开 / 关两种状态都要看（开的时候 `compare_rows` 条波形必须都完整可见、一样高；
   2 / 3 / 5 行也各看一眼行高是否真的逐档变大）。
   动了主题 → 再打开 `16_light.png` / `17_light_compare.png`（亮色下没有残留的暗色块、
   波形与白底对比度够、图片墙留白是浅色）。
   动了歌词卡片 / 设置里的「歌词」页 → 再看 `02c_lyrics_empty.png` / `08d_settings_lyrics.png`：
   打开开关却没词时那块说明牌要真的写出来（不是空白框），设置页里那颗「开启歌词功能」、
   说明文字与组件状态行都不许被裁。
   动了图片墙 / 底部按钮 → 打开 `06_slideshow.png` / `06b_rotate.png` / `14_english.png`：
   旋转后的竖图要完整、没被裁；按钮不许被压窄（宽窗口排一排、窄窗口排两排），
   最窄窗口（15_english_narrow.png）也一样。
   动了全屏 → 再看 `18_fullscreen.png`：只剩图片（左列 / 菜单栏 / 状态行都不见了），
   底部按钮和路径行还在（那是刚进去的前 2.6 秒），照片没被拉变形。
3. 动了绘制 → `tests\perf_viz.py` 看单帧耗时（测试卡 40 ms 上限，正常 < 10 ms）；
4. 动了引擎 / 解码 / 设备 → 跑一次 `tests\smoke_engine.py`，确认出声且无 xrun；
5. 动了用户可见文字 → 中文写清"文件现在处于什么状态"，并**同时补 `i18n_catalog.CATALOG` 的英文**；
6. 新增/改动的行为都要有测试；测试 docstring 用中文写清"在防什么"；
   **"无头环境不许弹模态框"这类用例必须自己 `monkeypatch.setattr(main_window_module, "headless", …)`**，
   别靠环境里有 `QT_QPA_PLATFORM=offscreen`：整跑时别的模块设过、单跑这个文件时没有，
   模态框会把测试进程永远钉住（看起来就是"没输出、也不退出"，T86 末尾那条）。
7. README 的「功能一览 / 文件说明 / 测试与验收」三处与代码一致；
8. 动了文案 → `tests/test_i18n_source.py` 必须绿：`tr("…")` / `trf("…")` 的每个中文字面量都在
   `i18n_catalog.CATALOG` 里，且**中英占位符一一对应**（少一个 `{name}` 就是运行期 `KeyError` 或漏内容）；
9. 动了布局 / 尺寸常量 → `tests/test_dpi_layout.py` 必须绿：100% 与 175% 缩放下
   整棵控件树的逻辑几何必须逐项相同（常规 / 对比模式 / 980 窄窗口三种状态）；
10. 动了异常路径 → 手动确认 `symmix_error.log` 里真能读到那段堆栈（`tests/test_crash_log.py` 覆盖机制本身，
    但"某个新回调里的异常会不会被吞"只有人看一眼日志才算验过）。
11. **发版前额外跑两条**（它们量大、不进 pytest）：`tests\perf_playlist.py`（合成 15000 首，
    各项都得在预算内）+ `tests\smoke_big_library.py <音乐目录>`（真实曲库整窗冒烟：启动 → 连切 30 首
    → 搜索 → 对比 / 主题来回，末了报工作集）。动了缓存 / 列表 / 后台线程**一定**看工作集有没有涨。
    日常改动的"水位"回归由 `tests/test_soak.py` 兜（缓存不超上限、栈不涨、行数不叠）。

## 7. 别做的事

* **别为了让测试过而改测试的期望值**（除非确认原期望写错了，并在提交说明里讲清原因）；
* 别在 `ui/` 里 `import` 引擎内部状态、别让控件直接读文件；
* 别把同步阻塞操作（整曲解码、扫描、写文件）放进 `paintEvent` 或主线程循环里；
  需要重活就开线程 + `Signal` 回主线程（参考 `NextUpPanel._load_job`）；
* 别删/改 `engine.py` 里关于线程、抗锯齿、内存解码的注释——那是踩坑史；
* 别把小波形行做成可伸缩（stretch）的：它是定高控件，被压小后振幅会被 `min()` 压掉、
  上下对不齐；对比模式下行高由 `_fit_compare_frame()` **统一算一份**发给所有行，
  多出来的高度按"动态波形 → 播放列表多露几行"的顺序分，别让布局自己去抢；
* 别引入新的第三方依赖、别联网、别改动用户真实音乐目录里的文件（测试都用临时目录）；
* 别用"漂亮的"重构去改随机播放顺序语义、删除/移动的既有行为，这些都有回归测试和用户习惯兜底。

## 8. 当前状态快照（改之前先对齐）

* 版本 v1.2.0，功能完整可用；1231 项自动化测试全绿。作者 Scott Yang，MIT 许可（`LICENSE`，
   中文参考译本 `LICENSE.zh-CN.md` 以英文为准）。
  项目主页 `https://github.com/ScottYangTech/Symmix`（`symmix.PROJECT_URL`）："关于"窗口里
  是一条**能点的**链接（`_about_box()` → `_open_project_page()` → `util.open_url()`），
  有新版本时用户点一下就能去下载（不变量 37）。
* **大曲库实测**（`tests/perf_playlist.py` + `tests/smoke_big_library.py`，15673 首真实曲库）：
  扫目录 0.1\~1.0 s（差值来自系统文件缓存）、冷缓存读标签 10.6 s、启动到可播 6.8\~7.1 s；
  `search("人物N")` 9.5 ms、`index_of` 13.7 ms、`PlaylistPanel.refresh()`（15673 个 row）224 ms、
  列表过滤（重建全表）30\~60 ms；连切 30 次歌平均 55\~57 ms/次；
  整个窗口工作集 82 → 131 → 136 MB（切歌不涨，**没有泄漏**）。
  所以列表**不做虚拟化**：行尾三按钮 / 双击播放 / 选中底纹都挂在 `QListWidgetItem` 上，
  换虚拟列表要重写一遍全部交互，而实测数字离卡顿还很远。
* **切歌不再等整曲解码**（T112）：`engine.prefetch(path)` 在后台线程把**下一首**（答案来自
  `peek_next()`，和「对比」预览同一份）解成 `(path, pcm, peaks, sr)` 放进 `_prefetch`，
  `load()` 先 `_take_prefetch()`（取出即作废，同一份 PCM 不占两次内存）。三条死规矩：
  ① **只留一首**（单个元组，约 50 MB）—— 留多首就是漏内存（T19）；
  ② 预算按 **PCM** 算（`PREFETCH_MAX_BYTES = 256 MB`，320 kbps 的 mp3 解完要涨 20 倍）；
  ③ 失败**一律静默**（超长 / 损坏 / 盘拔了只是"这次没有缓存"，不许写 `engine.error`
  抢在 `_load_job` 前面），`close()` 里 `clear_prefetch()`。
  `tests/test_audio_prefetch.py`（9 项）钉着。
* **收藏（♥）是两个视图 + 一份文件**（T86，不变量 38）：`data\favorites.json`（路径白名单，
  大小写不敏感、原子写、坏文件只丢收藏）在 `config.data_dir()` 下；界面上
  音乐侧标题行两颗固定按钮 **「只听收藏 / 播放全部」**（当前那颗亮底纹；**标题带括注**说明
  现在看的是哪一套：「播放列表（全部）」/「播放列表（收藏）」，T108 / T140 修订）、
  图片侧路径行右端三颗固定互斥筛选 **「只看备注 / 只看收藏 / 显示全部」**、行尾那颗画出来的
  ♥（在「打开目录」左边）、底部那排里的 **一颗 ♥（`ui/heart.HeartButton`，只画心不写字）**，
  以及「文件」菜单的 **「导出收藏的歌曲（M3U / M3U8）…」**
  （只导歌曲、**后缀在保存框里挑**：`.m3u` 默认带 BOM 给 Windows「媒体播放器」、
  `.m3u8` 无 BOM 给 VLC / foobar2000 / iTunes，T89；空清单不写文件、无头环境不开另存框）。
  中文「只听 / 只看」、英文 `Favorites only`，两颗收藏筛选按钮都挂 tooltip；
  图片三颗固定文字（`Notes only` / `Favorites only` / `Show all`）互斥单选，
  没有交集也没有「取消备注筛选」；收藏那颗心和行尾那颗共用 `ui/heart.py` 一份画法（T87）。
  两个视图状态记在 `favorites_only_music` / `favorites_only_image`，切视图**从不重扫磁盘**；
  **切视图时正在播的那首如果不在新集合里，播放必须跟着断（T94）**：`engine.path` 还在、
  `playlist.index_of()` 已经找不到它时，`_rebuild_music_view()` 走 `_drop_orphan_playback()`
  —— 列表里还有别的歌就接着放下一首，一首不剩就 `_clear_now_playing(stash=False)` 停干净。
  别退回去"列表空了、歌还在响、标题写着「未在播放」"那种三种说法打架的状态；
  `stash=False` 也不能省（否则以后某次重扫会把它当成"刚才在听的歌"顶回来，T67）。
  我们自己删 / 移的文件才动收藏记录，拔盘一律不动（`tests/test_favorites.py`，28 项）。
  **把目录移出清单 / 取消勾选时要问一次里面的收藏怎么办（T109）**：默认「移出目录，收藏留着」
  （记录不动、只是暂时不显示、物化也跳过它们），只有亲手点「移出并取消这 N 条收藏」才删记录，
  而且是在所有校验都过、`accept()` 之前；回执先记进 `_status_after_scan`，别被随后那次重扫的
  摘要顶掉（`tests/test_favorite_scope.py`，15 项）。
* **「物化收藏」= 把 ♥ 拷进两个用户自选的目录**（T99，不变量 39）：`symmix/materialize.py` +
  `ui/materialize_job.py`（后台线程）+ `MainWindow.materialize_favorites()`，入口是
  「文件」菜单那条 **「物化收藏（拷贝到收藏目录）…」**，目录在
  **设置 →「收藏目录」**（`FavDirsOptions`，两个可留空的绝对路径框）。
  三条要点：① **只拷贝不移动**（源文件一个字节都不动）；② **同名 + 同大小 + 同 mtime 当作
  "上次拷过"跳过**（`copy2` 保留 mtime，所以重复点是幂等的），内容不同就改名 `名字 (2)` 存；
  ③ 两个收藏目录**不自动进音乐 / 图片目录清单**（T151）：默认只是导出目的地；想在播放列表 /
  图片墙里看到副本，由用户自己在设置里「添加目录…」；
  ④ **一个能用的目录都没有时弹「去设置…」→ 直接停在 设置 →「收藏目录」→ 保存后接着拷**（T100），
  别再只往状态行嘀咕一句（用户点了菜单只闪一下，等于什么都没发生）。
  ⑤ **三轮**（T107 在第一轮前又加了一轮）：先 `SourceDupScan` 扫"收藏**自己**就同名的"
  （`ui/dup_dialog.py`，一组一页 + 卡片折行，逐组定"谁占原名 / 其余取消收藏还是都保留"），
  再 `ConflictScan` 跟收藏目录比（`ui/conflict_dialog.py`），最后 `MaterializeScan` 真拷。
  三条底线：没有决定一律"都保留"、只留一份**只动收藏清单不动文件**、同一个名字在这一批里
  **只能覆盖一次**。用户定过的同名顺序记进 `favorite_dup_order`（T111）：下次直接照记录拷、
  不再重复比对；新收藏进来的同名文件追加在末尾，于是自然拿到 `(4)`… 这样的下一个编号。
  ⑥ **只拷"现在还能看到"的**（T108）：`_scoped_favorites()` / `_in_scope()` 先把已经不在
  当前音乐 / 图片目录（或已被取消勾选）里的收藏排除出这一批 —— 白名单不自动清理，可屏幕上
  的收藏是"白名单 ∩ 清单"，不筛就会"屏幕上 3 张、拷出来 3000 张"。被排除的只写一句
  「N 张收藏的图片不在当前的图片目录里，这次没有拷（把那些目录加回清单再物化就行）」，
  清单一个字都不动。
  `tests/test_materialize.py` 27 项 + `tests/test_conflict_dialog.py` 16 项 + `tests/test_dup_dialog.py`
  23 项钉着；README 的「收藏」一节后面有专门的「物化收藏」小节。
* **歌词（v1.2 第一期 + 本机识别，T113 / T114 / T115 / T116，不变量 40）**：左侧竖向顺序是
  「整曲波形 → 歌词卡片 → 对比面板」。来源优先级固定
  **对照表（`data\lyrics\index.json`）→ 歌曲旁边同名 `.lrc`/`.srt`/`.txt` → 音频内嵌标签**
  （ID3 `USLT` / FLAC `LYRICS` / MP4 `©lyr`）/ **本机识别结果**；读到的第一份抄进
  `<程序目录>\data\lyrics\music\<盘符>\…`（保留原目录结构，UNC 走 `_unc`、超过 240 字符走
  `_long\<sha1[:16]>.lrc`），源目录**只读**。`.txt` / 无时间轴的 `.lrc` 整段静态显示（不是"没有歌词"）；
  纯音乐标记只写记录、不写歌词文件，面板居中显示固定一句「此歌曲为没有填词的纯音乐，请您欣赏。」
（粗体 + 跟歌词色 / 主题走，不做时间轴，T138）——那是**结论**，不是缺数据。
  **歌词功能只有一颗开关**（`lyrics_enabled`，默认关，T114 / T116）：大部分曲库没有 `.lrc`，
  每次启动都摆一个空盒子比不摆更差；打开 = 露面板（**有没有歌词都露**，没词时写一行
  "现在在做什么"）+ 自动收录旁边 / 内嵌歌词 + 没词就在本机自动识别 + 组件不在就自动下载。
  **「文件」菜单里已经没有「本机识别歌词」（T116）**，设置里也没有「下载识别组件…」按钮
  —— 那两处都靠用户自己理解"组件"和"该点哪首"，而他要的就是一个开关。
  常规模式固定 `LyricsPanel.HEIGHT = 112`，对比模式里是 `_fit_compare_frame()`
  **优先级最低**的一笔（凑不满 `LYRICS_MIN_H` 就收起）。
  **本机识别（T115 / T118）**：`symmix/asr.py`（纯逻辑，起 whisper.cpp 的 `whisper-cli.exe`）+
  `ui/lyrics_job.py`（后台线程；**到 100% 才一次性回主线程**，`partial` 不再接到界面，T120）+ `symmix/downloader.py`（组件下载；官方源被拒时自动回退国内镜像 `hf-mirror.com` / `ghproxy.net` / `gh-proxy.com`，错误串点名文件与主机，T145）；
  识别结果折成"一句一行"写成普通可编辑 `.lrc`，**音频一个字节都不上传**，
  "纯音乐"要「识别为空 + 语音频段占比低」两条证据同时成立，
  误判用「文件 → 撤销「纯音乐」标记（当前歌曲）」补救。
  **引擎是 whisper.cpp（`large-v3` q5_0，T118）**：参数 VAD 关 / `-mc 0` 实测定死；`-l` 按曲目猜
  （中文 `zh` / 拉丁 `auto`，T121），幻觉字幕（作词作曲 / 字幕志愿者 / `职务:人名` / 片头「歌名 - 歌手」）由 `asr._is_credit()` 过滤。
  **T121 起多路并行后台识别**（`lyrics_parallel` 1\~5 默认 2，切歌不叫停旧任务、满员排队），
  **识别中「重新生成」「这是纯音乐」保持可点（T138 续；「编辑歌词 / 繁简体转换」仍置灰）**，
  英文行按词折行不劈词、不拆短句。
  **T124 起**：等待队列按 FIFO（不插队、不打断已跑任务），面板写「前面还有 N 首」
  （正在跑 + 更早排队，完成一首减 1）；左下角每 2 秒汇总「N 首在跑（歌名 xx%）+ 排队 N 首」，
  别的操作可临时占用并在到点后自动接回，没任务就收起；`HALLUCINATION` 补繁体 `詞曲` 过滤。
  **T125 起**：整曲第一窗只吐片头字幕幻觉、开头歌词被跳过时，自动跳过前 10 秒重听 10\~40 秒，
  把结果补回主结果第一条之前并去掉边界重复句；旧 `.lrc` 需点一次「重新生成」。
  播放控制条（`QFrame#transportBar`）图标字号 17px、主播放键 22px（约 +20%，T125 同批）。
  播放列表行尾 ♥ 左边固定一个**不可点击**的歌词状态槽（`ui/lyrics_status.py`，宽 18px；
  `action_button_rects()` 只放可点击按钮，状态图标走 `lyric_status_rect()`）：文档 = 外部歌词、
  竖条波形 = 程序本机生成、文档+铅笔 = 手改副本（优先于来源）、音符+斜杠 = 纯音乐、
  圆圈感叹号 = `failed`、开口圆环转圈 = 正在识别、沙漏 = 排队等待；空状态也留槽，保证曲名/时长
  右边界对齐。运行期两种状态由 `MainWindow._lyric_status_map()` / `_lyric_status_for()` 叠在
  落盘状态上（**正在识别 > 排队等待 > 已有状态**，重跑旧歌也要显示转圈）；转圈由
  `PlaylistPanel._spin_timer` 只在有正在识别的行时每 100ms 刷视口（排队 / 失败是静态图标，
  没任务立刻停表，主窗口关闭时也停）。
  `PlaylistPanel.set_lyric_statuses()` / `set_row_lyric_status()` 只改 item 数据不重建 15000 行表
  （T125 同批，`tests/test_lyrics_status.py` 11 项；**除失败外六种图标都跟强调色**，卡片顶部有七图标
  图例，没歌词的歌按 `lyrics_start_delay`（10\~30，默认 15，只累计播放时间）等满再自动识别）。
  **T122 补：长前奏首句对齐**（T153 起正常路径改用 `-ojf` token 时间戳，stderr 估算只做兜底）、**设置里两个目录分开**
  （`lyrics_root` 程序生成 / `lyrics_ref_root` 用户参考、只读递归按名找）、**面板左下角常显
  来源**（自动复用旁挂 / 参考 / 内嵌时状态行提醒"不需要重新分析"）、**「重新生成」可选
  现成来源还是重新分析**、**编辑歌词写 `.edited.lrc` 副本并保留原版**、编辑窗
  **「恢复原来歌词」**（配置 version 13 → 14）。
  **T122 续补**：内嵌 `USLT` 里带时间轴的歌词按 LRC 解析（旧静态镜像自动升级）、
  识别进度状态行带歌名且切歌同步清理上一首残留、「恢复默认」不清空任何目录路径
  （T122 当时的显示偏移已在 T136 随 `lyrics_delay` 一并删除）。
  **组件是「运行时 + 模型」两件、约 1040 MB**：运行时（5 个文件）下到
  `<程序目录>\extras\whisper`、模型 `ggml-large-v3-q5_0.bin` 进 `models\`；
  `.dl-*.part` 下完才 `os.replace()`，取消 / 断网不留半份，`status()` 少一件就判"不完整"、
  界面自动补下。**纯 CPU 约 0.3\~0.5 倍歌曲时长、内存峰值约 2.3 GB**，要写进 UI 与文档。
  设置 →「歌词」= 标题行「歌词」（后面同排括号里已收录统计，T137）+ 一颗「开启歌词功能」
  （后面跟着本机识别 + 手动 LRCLIB 的说明文字）+ **唯一在线源 LRCLIB 与网址、手动触发 / 节流声明** +
  **识别设备下拉框（默认 CPU；只有 CPU 时一项；有 NVIDIA 卡时多一项「GPU（显卡型号）」，
  下面一行说明含安全策略拦截自动退回 CPU，T126）** + 一行组件状态 +
  **程序生成的歌词目录（可选）** +
  **用户指定的参考歌词目录（可选）**
  + **「程序本地解析的中文简繁设置」下拉（简体中文（默认）/ 繁体中文，按字长收窄）**，
    下面一行说明只管本机生成歌词、旁挂 / 内嵌 / 参考 / 联网按原文、
    单首用卡片上的「繁简体转换」（T119 / T130 / T135，见不变量 40⑥）；
    总开关关掉后下面整块置灰、值不变（T130）；
  配置项 `lyrics_enabled`（总开关）/ `lyrics_show`（旧键镜像）/ `lyrics_root` /
  `lyrics_ref_root`（T122 参考歌词目录，只读）/ `lyrics_color`
  （空 = 跟随强调色）/ `lyrics_script`（T135，`simplified` 默认 / `traditional`）/
  `lyrics_parallel`（T121，1\~5 默认 2）/
  `lyrics_device`（T126，`"cpu"` 默认 / `"gpu"`）/
  `lyrics_asr_engine` / `lyrics_analyze_scope` / `lyrics_online_parallel`（T152 起 1\~5 默认 2；
  联网源本身不再有配置项，T130；**全局 `lyrics_delay` 已在 config v21 删除**，T136）。
  `tests/test_lyrics_parse.py`（39）+ `test_lyrics_store.py`（23）+ `test_lyrics_panel.py`（26）+
  `test_lyrics_pipeline.py`（71）+ `test_asr.py`（60）+ `test_downloader.py`（19）+
  `test_zhconv.py`（12）+ `test_lyrics_edit.py`（12）+ `test_hardware_gpu.py`（19）+
  `test_lyrics_online.py`（87）+ `test_lyrics_timing.py`（7）+
  `test_lyrics_instrumental_manual.py`（12）+ `test_lyrics_status.py`（11）+
  `test_lyrics_regenerate.py`（12，T147）+ `test_lyrics_sources.py`（12）钉着。
  **T136 补**：联网查询前 `lyrics_online.clean_track_title()` 先把标签标题里的曲目编号 /
  已知艺术家前缀剥掉（`126.人物F - 歌曲D` → `歌曲D`，`2002年的示例歌曲` / `7 Demo Song`
  这类正常数字标题不动），`metadata_score()` 两边都按归一标题比对；实测 LRCLIB 返回
  同歌手带时间轴 LRC（score 1.0），不再回退到 5\~6 分钟的本机识别。
  **T162 补**：同样的归一还会剥掉粘在标题前的「专辑名 + 曲目编号」前缀
  （`专辑A02-示例歌名丑` → `示例歌名丑`，由 `_ALBUM_TRACK_PREFIX` / `_strip_album_track_prefix()` 完成），
  因为 LRCLIB 的 search 是字面匹配 —— 带脏前缀查到 0 条，自动流程只能整首本机识别；
  `tests/test_lyrics_online.py` 两项钉着（脏标题剥成纯歌名 + 变体清单、
  `search_candidates` 以纯歌名查询并以 `meta_score == 1.0` 采用带时间轴候选）。
  **T163 补**：`search_candidates(..., stem=, album=)` 走两轮 —— 第一轮按元数据假设（标签 + 文件名修复），
  第二轮只用歌名查并以参照文本 / 专辑印证采用（`alias_adopted` 不再受 0.78 门槛限制，`note` dict 让来源行
  与状态行写明「歌手名写法不同」）；`OnlineCandidate` 带 `album / alias_adopted / note`，`lyrics_store.put()`
  落盘 `note`；`_online_hypotheses()` / `_online_extra_meta()` 保持 `_online_meta()` 仍是三元组；
  手动选「本地生成」后把 key 补回 `_online_attempted`；新增 15 + 1 项测试，全套 **1161 项**。
  **T164 补**：纯英文的 `歌手-歌名` 文件名（不带空格；萨克斯 / 小提琴 / 示例艺术家这类标签缺歌手的曲库）现在也拆得开 ——
  对 `D:\Symmix\Music` 全库 5249 个文件做离线评估：未打标签文件能拆出 `(歌名, 歌手)` 的从 1573 → 1946 / 2065
  （94.2%），有标签的文件全部还原出自己的标签；`filename_token_lists()` 当时最多给两个边界候选（T167 已改为只认一个，见下），边界左侧的 `_` 用 `、` 连接多个歌手，泛称歌手当未知，
  `_stem_halves()` 修掉 `_online_meta()` 按 `" - "` 劈出来的对调，「标签标题就是文件名」也比原始 stem
  （修好 T163 没拆的未打标签 `…(Live)` 文件），读不懂的标签回落文件名、归一化保留假名与谚文；新增 5 项测试，
  全套 **1166 项**。
  **T165 补**：只有歌名标签的文件（`示例歌名丑.mp3`，无歌手）第一轮经 `artist_unknown` 放宽直接采用带时间轴的
  LRCLIB 记录（`title_only=True` + `note.kind="title_only"`，与 `alias_adopted` 一样全链路都认）；繁体标题
  （`示例歌名丑.mp3`）按简体 → 繁体 → 原样查询（`is_chinese_meta()` / `title_script_variants()` /
  `script_query_variants()`，按字面去重，简体拿到合格候选就停）；每轮在全部合格候选里挑时长最接近的一档
  （`_pick_closest_duration()`，并列再比元数据分、分数、文本一致、行数）；来源行 / 状态行写出
  「本机没有歌手标签，按歌名与时长匹配采用（在线歌手：…）」；新增 11 项测试，全套 **1177 项**。
  **T166 补**：三段中文文件名（`人物G-专辑A09-示例歌名壬.mp3`）取「第一段当歌手、最后一段当歌名」；
  联网记录只有一句纯音乐声明（LRCLIB 的 `This track is instrumental`）时，没采用到真歌词且歌名吻合 +
  时长差 ≤ 5 秒就标 `instrumental=True` 由主窗口直接记 `state=instrumental`、不再跑本机识别；
  来源行 / 状态行去掉「如不满意可点「重新生成」→「本地生成」」；新增 7 项测试，全套 **1184 项**。
    * **纯英文文件名只认一个边界（T167）**：`_english_token_lists()` 不再一次给两个候选 —— 有两侧带空格的分隔符
      （` - ` / ` | ` / `·` / ` ~ `）时它就是**唯一**边界（不再试连字符，`Band-T - Title Q` 不会把
      `Band-T` 拆开；也不再补整串当歌名，`Artist W - Title T` 少花一次请求），否则用连字符的**最后一个**
      （`Artist O-P-Title K`、`Artist Q-777_Artist R-Title L`、`Artist X-Y-Title U`、`Artist O-P-Title K`；
      前面的连字符属于歌手名），连续的一串 `--`（`Title--O`）算标题文字、绝不作为边界，再否则用
      第一个 `_`（`Artist N_Piano Sonata…`）。边界左侧的 `_` 仍用 `、` 连接多个歌手；整串只有一个连字符又没有
      任何空白（`Self-Control` / `Alpha-Beta`）时仍整串歌名优先、再试左右互换；`123-456` / `Band-182` 不拆；
      只认出一个连字符边界时才把整串补在最后当兜底（`Self-induced Split`）。测试：`test_lyrics_online.py`
      新增 3 项（共 71 项）；全套 **1187 项**。

  标签层 `tags.read_tags()` 新增 `album` / `genre` / `year`，`TagCache` 升到
  `CACHE_SCHEMA = 2`（老缓存自动重读一次），`Track` 带这三个字段，
  `Playlist.search()` 与搜索框占位文字一起支持唱片集 / 流派 / 年份（`歌曲J`、`Blues` 都能搜到）。
  **T136 续**：① 用户手动点「这是纯音乐」永远立即生效（清掉手改副本 + 原版并标纯音乐，
  自动判定仍默认保护手改歌词）；② 设置 →「歌词」总开关说明合并成一句
  （打开后显示面板 / 直接收录旁挂与内嵌 / 否则等待后本机识别到 100% 才显示 / 在线歌词需手动选择 LRCLIB；T152），
  删掉重复的「字形设置」旧段落；③ 搜索框占位改成「搜索标题 / 艺术家 / 唱片集 / 流派 / 年份 / 路径…」。
  **T137**：① 已收录统计（`（已收录 N 首歌词 · M 首判定为纯音乐）`）用括号接在「歌词」标题后面
  同一排（`lyrics_stats`），中文简繁说明单独留在下拉框下面（`lyrics_script_hint`，不再混统计）；
  ② 设置里的「移除所选」改为按**列表高亮选中**的目录删（`_selected_paths()`），不再按勾选
  （`_checked_paths()` 只表示“参与扫描”）；目录列表开 `ExtendedSelection`：单击单选、
  Ctrl / Shift + 单击多选、按住鼠标拖动划选；一个都没选中就提示“先选中”，绝不猜。
  **T138**：① 跟随系统默认时用 Windows 当前默认播放端点 ID 发现 PortAudio 快照没跟上的设备切换
  （外放插耳机几秒内自动切过去；指定设备不受影响）；② 纯音乐的歌词卡片改画固定一句
  「此歌曲为没有填词的纯音乐，请您欣赏。」（居中、粗体、跟当前歌词色 / 主题走、不做时间轴）；
  ③ **识别中「重新生成」「这是纯音乐」保持可点**：重新生成叫停这一首旧任务并重排/改选其他来源，
  纯音乐点击立刻叫停并落标记；「编辑歌词 / 繁简体转换」仍等识别结束；被标纯音乐的歌点重新生成
  要当场撤掉面板那句纯音乐结论。
  **T168**：纯音乐（本机分析 / 手动标记 / 联网结果）保留「重新生成」可点，但「编辑歌词」置灰；
  `edit_lyrics()` 用一句状态行拒绝且不弹编辑框（不改任何记录 / 文件）。
* **列表的两种"顺序"是两件事，别把它们绑在一起**：
  * **列表顺序 = 目录 + 文件名**（`scanner.scan_audio()` 里 `files.sort(key=lambda p: p.lower())`
    显式排一次序，不依赖 `os.walk` 的返回顺序）—— 同目录的歌挨在一起、重启 / 重扫之后位置不变，
    这是"找歌"用的顺序，也是「对比」面板点一下跳播时索引能对得上的前提；
  * **播放顺序**由播放模式决定：顺序播放 / 列表循环走列表下标（与列表一致），
    **默认的随机播放走洗牌队列**（`_order`），所以列表里相邻的「AA / AB」播完会跳到别的目录。
    这是随机的定义（`peek_next()` 的语义也以它为准），**别为了"看起来一致"去改随机语义**
    （§7 明令禁止），也别按洗牌顺序重排列表（搜索 / 删除 / 移动全都按列表下标工作）。
    用户问过"这两个不一致合理吗"（T76 那次），答复写进 README「播放」一节：
    想按列表听就切「列表循环」，想提前看下一首就勾开「对比」。
* **播放列表每行的第二行恒为目录路径**（`Track.subtitle`，T76）：原来写的是
  `artist or dirname(path)`，读到标签的行显示艺术家、没读到的显示目录 —— 同一屏两种长相，
  用户报的就是"有的行有全路径、有的行没有"。艺术家信息本来就读不全，搜索仍然认它
  （`Playlist.search()` 的 `hay`），但这一行只回答"这首歌在哪"。
  `tests/test_playlist.py::test_subtitle_is_always_the_folder_path` 钉着。
* 左侧竖向顺序：左半顶部提示条（`NoticeBar`）→ 标题栏（「对比」勾选框 `chk_compare`、⟳、⚙、回收站、暗 / 亮、中 / EN 一颗按钮）
  → 动态波形（`VizWidget`，常规模式 88\~164px、播放列表收起时不封顶、对比模式 104px）→ 播放控制条（`QFrame#transportBar`，带边框）
  → 整曲波形（`WaveformBar`，68px）
  → 对比面板（`NextUpPanel`，N×`MiniWaveform`：第 1 条是正在播放的，其余 N-1 条待比较）
  → 播放列表（`PlaylistPanel`）。右侧是图片墙（`SlideshowWidget`，顶部一条图片侧提示条，
  图片下面一行 `SlideCaption` 写完整路径 + 「随机显示全部 / 收藏 N 张」）。
* **图片墙切换间隔默认 4 秒**（`config.DEFAULTS["image_interval"]`，范围 1\~60）：
  用户反馈"4 秒换图的感觉很好，8 秒太长"。配置 `version` 升到 5，`_migrate()` 只把
  **还停在老默认 8.0** 的换成 4.0，自己调过（6 / 30 秒）的一律不碰；
  `slideshow._interval` 的兜底值、`settings_dialog` 两处 `cfg.get(..., 4.0)` 必须一致 ——
  留一处 8.0 就会出现"设置里默认是 4 秒、启动却是 8 秒"（`test_core.py` 钉着）。
* **「对比」开关默认关闭**（配置 `compare_mode`）：关着 0 行、动态波形 88px 起、**封顶 164px**
  （`MainWindow.VIZ_NORMAL_MAX_H = 120 + playlist_panel.ROW_HEIGHT`，T149 / T149 续 ——
  不封顶时 `stretch=3` 会把它养到 229/361px；T149 先封 120px，用户二次反馈频谱 / 波纹太小，
  于是再加上一条曲目的高度 44px）、整曲波形 68px、左列行距 10px、标题栏
  `header.setContentsMargins(0,0,0,0)`（去掉 Qt 默认 9px 边距，省 18px，T149）；1200×680
  常规模式下列表可视区约 163px ≈ 3.7 行（1400×900 开歌词约 5.9 行）；用 ☰ 收起播放列表后
  `_sync_normal_viz_cap()` 把上限放到 `WIDGET_MAX_H`，动态波形吃掉腾出来的高度（1200×680
  下 164 → 418px，不留大缝 / 空带），直接 `setVisible` 的路径由 `eventFilter` 同步；
  打开则 **`compare_rows` 条波形同屏**
  （默认 **2** = 1 播 + 1 比，范围 **2\~5**，T155；设成 5 是 1 播 + 4 比），
  动态波形 104px（窗口矮时收到 52px）、
  整曲波形收起、行距 6px、播放列表只露 2 行。条数从 `config.json` 读，
  在 `MainWindow._apply_settings()` 里夹到 2\~5 后交给 `next_panel.set_row_count()`。
  **自适应行高 / 振幅上限（T155）**：2 行最大 96px / 振幅 32px、3 行 76px / 24px、
  4\~5 行回到 52px / 16px；同屏所有行始终等高等幅，1200×680 下 5 行可能因总高度不够
  略收缩（实测 48px）但绝不反向超过 4 行，`NextUpPanel.row_max_height()` / `row_amp_cap()`
  是唯一分档入口。
  **下限是 2 不是 1**（T85）：只留 1 条时屏幕上没有"可比的第二首"，可界面仍是对比模式
  那套较小的行高，看起来像"对比开了却没生效"。
  **实际露几行还要看曲目数**（`next_panel.visible_rows`）：同一首绝不重复排两次，
  4 首歌就是 4 行，高度账也按 4 行算（不变量 29 / T69）。
  要改这几处尺寸，统一走 `MainWindow.VIZ_HEIGHT` / `VIZ_NORMAL_MAX_H` / `_sync_normal_viz_cap()` / `VIZ_COMPARE_*` / `PLAYLIST_COMPARE_ROWS` /
  `viz.WAVE_BAR_HEIGHT` / `NextUpPanel.MIN_ROW_H|ROW_MAX_H_2|ROW_MAX_H_3|ROW_MAX_H_MANY` /
  `NextUpPanel.row_max_height()` / `row_amp_cap()`，别在别处写死数字。
* **对比模式下「正在播放」那条也走 `MiniWaveform`**（`set_current_track`：带播放头、点波形是
  跳转位置而不是跳播）。别再改回用上面的 `WaveformBar` 当第 1 条 —— 两者行高/圆心不同，
  同屏波形的波峰就上下错位了。
* **所有波形是"同一条轨道"**：水平起止点统一走 `viz.wave_span(width, font)`；
  振幅上限按一屏实际露出的行数分档（`NextUpPanel.row_amp_cap()`：2 行 32 / 3 行 24 /
  4\~5 行 16，常规整曲波形仍是 `viz.WAVE_AMP_MAX` 16px），同屏所有行拿同一个值、
  每条再按自己高度 `min()` 封顶，等高则等幅。
  要改其中一条的留白或振幅，就改这些共享量，别给预览单独排一套参数 ——
  否则同一时刻的波峰上下错位，"哪首更响"就看不出来了
  （`tests/test_next_preview.py::test_ten_waveforms_share_the_same_track` 会把它们钉在一起）。
* **配色是"预设色板"而不是调色盘**（`viz_color_wave` / `viz_color_bar` / `ui_accent`）：
  **默认三颗全是「随机（默认）」**（T85，用户点名要的："缺省的话 3 个颜色都是随机变化的，
  这样效果会好一些"）——常量是 `theme.DEFAULT_WAVE_COLOR` / `theme.DEFAULT_BAR_COLOR` /
  `theme.DEFAULT_UI_ACCENT`，三个都等于 `theme.RANDOM_PRESET`；**"认不出名字时的兜底色"
  另有一份 `theme.FALLBACK_PRESET`**（护眼绿），别拿 `DEFAULT_*` 当兜底 —— 它们现在是
  `random`，拿去查 `WAVE_PRESETS` 会 KeyError。
  历史：T70 那轮三颗是三个固定色（绿 / 藕紫 / 杏橙），`config._migrate()` 的 v2 → v3 与
  v5 → v6 各升过一次，只动"还停在老默认"的配置，已经换过别的预设的一律不碰。
  十八个预设见 `theme.WAVE_PRESETS`（按色环排：护眼绿 / 薄荷绿 / 青蓝 / 湖蓝 / 雾蓝 / 靛蓝 /
  雾紫 / 藕紫 / 品红 / 藕粉 / 玫瑰红 / 陶土 / 杏橙 / 琥珀 / 浅黄 / 橄榄绿 / 鼠尾草绿 / 素白；
  亮度 0.45\~0.75、饱和度 ≤ 0.80，防荧光色；黄橙粉紫一律取"浅一档"的柔和版本）。
  **这是 18 种颜色；「随机（默认）」不是第 19 种颜色** —— 它只是哨兵值，到点从这 18 种里
  随机选一种，README 中英都按这个口径写（T143）。
  **三颗配色下拉框（动态波形 / 整曲波形 / 界面强调色）里的次序必须一模一样**（T95，用户点名要的）：
  三处都靠 `settings_dialog.fill_wave_colors()` 按 `theme.WAVE_PRESET_ORDER` 这一份元组填，
  谁也别给某一颗单独排序（`test_wave_colors.py::test_the_three_colour_boxes_share_one_order` 逐项比对）。
  加新预设的三条门槛写在 `tests/test_wave_colors.py`：① 亮度 / 饱和度在区间内；
  ② **任意两个预设色相至少差 10°**（中性灰不参与）—— 挤在一起等于没得选；
  ③ 陶土这种红必须比报错红 `#ff4d4f` 明显更暗更不饱和（波形用鲜红会被读成"这首出错了"）。
  设置窗口下拉框只换预设名；`MainWindow._apply_wave_colors()` 里用
  `theme.wave_preset()` 把名字转成色值（认不出的名字退回护眼绿），
  动态波形走 `viz.set_color()`、整曲波形走 `waveform.set_color()`，
  **「对比」面板那一摞跟整曲波形同色**（`next_panel.set_color()` 统一往下发）。
  别给某一行单独设色：一屏两种静态波形色，同一时刻的波峰换个色就会被读成"另一首更响"。
  `ui_accent` 单独一套：`MainWindow._apply_theme()` 里 `theme.stylesheet(预设名, 主题, 整曲波形预设名)` 整窗重套，
  并把强调色传给 `playlist_panel.set_accent()`（行尾按钮 / 选中底纹 / 播放竖条）；最后一个参数只给
  `accentToggle` 那 6 颗视图 / 筛选按钮用（T141）。
  套 QSS 必须在 `_build_ui()` **之前**（`__init__` 里），否则 QSizeHint 会按"没样式"缓存，
  对比模式的高度账又错（见 TROUBLESHOOTING T32）。
  勾选框走 `ui/check_box.CheckBox`：QSS 只能给 `::indicator:checked` 填色，
  对勾是它在 `paintEvent` 里补画的一笔（T34）。
  **配色下拉框走 `ui/color_combo.ColorCombo`**（T71）：每一项右端一块色、折叠状态也画，
  名字和颜色一眼对得上（用户："文字描述的是一个颜色，看起来可能是另一个颜色"）。
  色值走 `theme.wave_preset(key)`（亮色下是压暗一档的实际值），设置窗口里由
  `_sync_preset_mode()` 按「本窗口选中的主题」重算，`color_hint` 的色号也从
  `chip_color()` 取 —— 三处必须是同一个值，别一处用进程主题、一处用窗口里选的。
  QSS 里 `QComboBox#colorChip { padding-right: 46px }` 是给色块让位的那 20px，
  加长预设名之后要回来看一眼文字有没有压到方块上。
  **弹层里"当前项"那一行的字色一律是主题文字色，底纹由 `theme.popup_select_color()` 算**
  （T96）：那段 QSS 是 `selection-background-color: {popup_select}; selection-color: {TEXT};`
  —— 底纹 = 强调色淡淡兑进面板色、与文字色对比度校到 ≥4.5:1。**别再改回
  `selection-background-color: {accent_dark}` 且只设底纹**：`accent_dark` 落在紫 / 琥珀
  这类中等明度（相对亮度 ≈0.18）上时，"白字还是黑字"正好在分界线上摇摆，暗色主题下那行
  变成黑字（用户："随机对应的栏位字体不是白色，黑色的"）、亮色主题下又变成白字压在浅色条上
  （用户："跟背景一致了，导致它不可见了"）。`_ChipDelegate` 的文字色同理，别再按
  `QPalette.Highlight` 猜（`tests/test_color_combo.py` 四条钉着）。
* **波形配色可以设成「随机」**（T83，用户点名要的「看腻了就自己换一个」）：
  `viz_color_wave` / `viz_color_bar` / `ui_accent` 都可以写 `theme.RANDOM_PRESET`
  （`"random"`）这个**哨兵值**，`viz_random_seconds`（1\~60 秒，默认 8，
  `WAVE_RANDOM_SECONDS/MIN/MAX`）到点从 18 个预设里重抽一个。五条规矩：
  ① **`random` 绝不进 `WAVE_PRESETS`** —— 那张表每一条都得是合法色值
  （亮度 / 饱和度 / 色相间距都有测试逐条验），塞进去会让 `wave_preset("random")` 悄悄退回护眼绿；
  "认不出名字时的兜底色"另有一份 `theme.FALLBACK_PRESET`，别拿 `DEFAULT_*` 当兜底（它们现在等于 `random`）；
  ② 抽到的名字只存在 `MainWindow._random_colors` 里、**不落盘**（存了就不是随机了），
  `_color_name()` 是唯一出口，`_paint_wave_colors()` 是唯一画的地方，`_apply_theme()` 也走它 ——
  否则一点「暗 / 亮」就把随机结果冲回默认绿；③ 每次抽到的必须与上一次不同、也不许和另外两处
  正在用的色相同（同色之后「哪条是实时的」只能靠形状分辨，按钮和波形也会糊在一起）；
  ④ **三处（含强调色）的缺省值都是「随机」**（T85，用户定的）：强调色每换一次都要整窗重套
  QSS（\~4 ms），所以间隔默认放到 8 秒、下限交还给用户（1 秒也能填，会不会眼花由他自己判断）；
  ⑤ 下拉框里那一项由 `ColorCombo.add_random()` 加、**插在第一位**（`insertItem(0, …)`）、
  文字是「随机（默认）」，色块画成四色渐变（`paint_random_chip()`）—— 画成单色会让人以为
  随机结果就是那个色。
  **`closeEvent` 里必须 `_random_timer.stop()`**：关掉的窗口不能再按自己的配置去
  `_apply_theme()`，否则它会用进程级的 `theme.set_mode()` 把"现在是什么主题"改回暗色
  （测试里同时活着十几个窗口时，另一个窗口正切着亮色就被悄悄改回去，见 T85）。
* **默认可视化是 B 频谱**（`viz_mode` 默认 `spectrum`，配置 version 4，T71）：
  这台播放器本来就是"向 Winamp 致敬"，频谱柱才是那个年代一眼认得出的东西（用户点名的）。
  `config._migrate()` 的 v3 → v4 只把**还停在老默认 `scope`** 的配置换成 `spectrum`，
  已经是 v4 的一律不碰。`viz.VizWidget._mode` / `set_mode()` 的兜底值、
  `main_window` 与 `settings_dialog` 里 `cfg.get("viz_mode", …)` 的默认参数**都写 `"spectrum"`**
  —— 留一处 `"scope"` 就会出现"设置里默认是频谱、启动却是示波器"。
* **界面主题两套（`ui_theme`：`dark` 默认 / `light`）**：色表只有 `theme.PALETTES` 一份，
  `theme.set_mode()` 就地改写模块级 `BG / TEXT / MUTED / LINE / VIZ_TOP / VIZ_BOTTOM / IMAGE_BG`，
  自绘控件按常读取即可；`MainWindow._apply_theme()` 把「主题 + 强调色」作为**一次**
  `setStyleSheet()` 落到**主窗口自己**身上（颜色没变就跳过，窗口实例记 `self._applied_theme`
  的 `(主题, 色值)`）。
  **不许改回 `QApplication.setStyleSheet()`（T72）**：整应用重套 QSS 会把进程里所有窗口、
  所有隐藏控件重新 polish 一遍，实测 16\~18 ms，而且这整段 C 调用**不放开 GIL** ——
  音频回调（`engine._callback` 是 Python 函数）抢不到时间片，用户听到的就是
  "点一下「暗 / 亮」音乐吱嘎卡两下"。套在本窗口上只要 \~4 ms，像素一模一样
  （所有对话框都以主窗口为 parent，QSS 沿控件树继承）。
  `tests/test_theme_switch_cost.py` 钉着这两条（`app.styleSheet()` 不许变 +
  窗口作用域必须 < 整应用的 0.7 倍）。
  亮色下波形一律过 `ensure_contrast()` 压暗到与白底 ≥3:1（保持色相），所以预设名在两种主题下
  含义相同、只是浅的会被自动调深。换主题后**烤进像素**的东西要作废：动态波形背景 key 带主题，
  图片墙 `refresh_theme()` 清 `_cache`（合成图）重做，但**解码缓存 `_src` 必须留着** ——
  清掉它等于每点一次「暗 / 亮」都重新解一遍照片（\~40 ms×2，音频随即卡顿，T70）。
  别在自绘里写死白/黑色号（T37、不变量 19）。

* **界面语言是"一颗按钮的两种状态"**（T93）：右上角那颗文字写**现在哪套**
  （中文写「中」、英文写 `EN`），tooltip 写"点了会切到哪边"
  （「界面语言：中文（点击切到英文）」/「界面语言：English（点击切到中文）」），
  点一下走 `toggle_language()` 来回切，并写进 `config.json` 的 `language`。
  **别再拆成「中」「EN」两颗**：已经亮着的那颗点了没反应（用户当场报的"再点它也不响应"），
  和旁边「暗 / 亮」一颗按钮的长相也不一致。它不是勾选框、`objectName` 仍是 `headerToggle`
  （中性色，不跟强调色走）；`i18n.localize()` 之后必须由 `_update_lang_button()` 重写文字与提示
  （动态按钮不重算会被 `_zh_text` 缓存写回旧句子，同 T47）。切语言同时还要重拼存在属性里的
  动态文字 —— 歌词卡片的来源行 / 空歌词说明（T172）与还挂着的状态栏回执（T173，可重拼的
  `tr()` / `trf()` 字符串；`StatusLine` 跳过 `localize()` 的静态文字扫描），钉住的错误必须继续可见。
  `tests/test_i18n.py` 钉着。

* **长音频闸门：能不能放由「内存」决定，不是写死的小时数**（T58）。
  整曲解码进内存 ≈ `采样率 × 4 字节/帧` ≈ **10.6 MB/分钟**（44.1 kHz 立体声），
  所以上限 = `min(max_track_minutes, max_track_memory_mb 换算出的秒数)`（默认 180 分钟 / 2048 MB），
  由 `MainWindow._apply_long_audio_limit()` 算好，用 **`engine.set_max_seconds()`** 写进模块级
  `MAX_SECONDS`（保持变量而非常量：测试要能 monkeypatch，没必要造几 GB 的文件）。
  三条纪律：① 超上限**不许弹模态框**（会把播放卡在那儿）——红字回执 `seconds=0` +
  `_skip_unplayable()` 自动跳下一首，连续跳 `SKIP_STREAK_MAX` 次就停手；
  ② **达到上限一半以上**的曲目在标题旁标「长音频 · N 分钟 · 约占 X MB」（`long_hint`，换歌/停下即隐藏），
  这只是**预警**（`engine.WARN_RATIO`），不阻止播放；③ 回执要**在跳过之后**再写 —— `play_index()` 末尾会
  `_refresh_status()` 把状态栏收空，先写就被它抹掉。
  说明文案必须把两条界限分开写（T67）：「达到上限的一半以上 → 只提示、照常播放」与
  「超过上限 → 不播放、自动跳下一首」。原来那句"超过一半会提示"能被读成"上限之外再多一半"，
  用户当场问的就是这个（`tests/test_dir_health.py::test_limit_hint_separates_warning_from_refusal`）。
* **图片缓存与预解码是"预算"，不是"临时补丁"**（T59）：`image_cache`（4\~24，默认 8）是
  缩放好的位图上限（每张 ≈ 窗口面积 × 4 字节），超上限**只淘汰最老的那一张**，别写回
  `clear()`（那等于"缓存 8 张、实际只用 1 张"）；`image_prefetch`（0/1/2，默认 2）决定
  "要不要提前解码下一张 / 再加上一张"。预热永远是**只读**的（T57 那四条约束照旧）。
* **拖目录进来 = 先扫描、再加音乐/图片目录**（复用 `dirs.plan_add()`，别另写一套判定，T62）：
  落在**左半 = 音乐目录、右半 = 图片目录**（`_drop_side_at()`），拖动时对应半边显示
  「松手：加为…目录」提示框。规矩：① **只接受目录**，拖文件一律忽略（播放列表只认目录）；
  **整个磁盘（`E:/`）不收**（T67）：`dirs.is_drive_root()` 判盘符根，拖过来时提示框直接写
  「不支持整个磁盘：请拖它里面的某个文件夹」，松手只回一句拒绝、**不起扫描线程**；
  ② 已在清单里 / 落在已有目录内部 → 跳过并说明原因；拖来父目录 → **直接合并**
  （拖拽是明确动作，再弹模态确认会把整个拖放流程卡住）；③ **每个目录先扫一遍**
  （`DroppedDirScan` 后台线程，`ui_threads.track()` + `cancel` 回调），
  **一个可播放文件都没有的目录直接跳过、不写进 `config.json`** —— 别让清单攒一串死目录；
  ④ 结果用 `QMessageBox`「扫描结果」说清（每行一个目录），文案走界面层
  `drop_scan_summary()` + `trf()`，别把领域层的中文串直接塞弹窗（不变量 13②）；
  ⑤ 一行回执写**左下角状态栏**（`status_label`），**不占顶部红字** —— 红字只表示
  "删掉了 / 移走了"（不变量 12）；⑥ 加完 `cfg.set_paths` + 重扫，重扫走
  `set_tracks(keep_current=True)`，**正在播的那首不受影响**；⑦ 设置窗口的
  `DropDirList` 与「添加目录…」按钮共用**同一条"先扫再加"的路**（`_begin_scan_add()` →
  `_scan_add_done()` → `add_paths()`，T64）：手工选一个**空目录**和拖进来一个空目录一样，
  都只弹「扫描结果」说明"清单没动"，不许先写 `config.json` 再弹提示。`add_paths()` 只是
  最后落盘那一步，**别在别处绕过它前面的扫描闸门**；
  它那排按钮是「添加目录…」/「全部勾选」/「全部取消」/「移除所选」，最后那颗不可逆，
  永远排在末尾；勾选批量操作只写控件、不落盘，`set_all_checked()`。
* **目录清单里"勾选" ≠ "高亮选中"**（T64 / T137）：勾选（`checkState`）只表示"参与扫描"；
  「移除所选」按**列表高亮选中**的目录删除 —— `_remove()` 一律走 `_selected_paths()`
  （`QListWidget.selectedItems()` 按行号排好），**不许**再用 `currentItem()`（单行"最后碰过的"）
  或 `_checked_paths()`（那样勾选和删谁搅在一起）；列表必须是 `ExtendedSelection`（`DropDirList`
  里设，拖拽排序仍关着），支持单击单选、Ctrl / Shift + 单击、按住鼠标拖动划选。一个都没
  选中时只提示"先选中"，绝不猜用户想删哪一行。确认框按数量给单条 / 多条两种文案。
* **音乐侧"东西不在了"要和图片侧同一个长相**（T65）：播放出错（解码失败 / 文件被移走 /
  盘拔了）走**左半顶部红条**（`show_notice(..., side="music", seconds=0)`）+ 状态栏
  `set_status(..., seconds=0)`，**不许弹 `QMessageBox`** —— 整批歌在拔掉的盘上时自动下一首
  会连着失败，模态框一个接一个把播放流程钉死。重扫完发现"没有正在播放的曲目"时，一律
  走 `_clear_now_playing(hint)`：歌名写回「未在播放」、副标题用 `_nothing_to_play_hint()`
  说清"为什么放不了 / 怎么恢复"、整曲波形与对比面板第 1 条一起清掉 —— 列表都 0 首了
  还挂着上一首的歌名和波形，用户会以为"歌还在、只是没声音"。
* 预览的数据来自 `Playlist.peek_next(行数-1)`（0\~9）；波形由 `NextUpPanel` 后台线程

  `decode_audio()` + `compute_peaks()` 算，按路径缓存（上限 96 首）；第 1 条的峰值直接用
  `engine.peaks`（和大波形同源）。点击第 2 条起 → `jumpRequested(index)` → `MainWindow.play_index(index)`；
  点第 1 条波形 → `seekRequested(秒)` → `engine.seek`。
* 布局高度是笔硬账：`NextUpPanel._relayout()` 把自身高度钉成 `行数 × 行高 + 间距`（min = max），
  行高由 `MainWindow._fit_compare_frame()` 按优先级算：**波形行 → 播放列表 2 行 → 动态波形**，
  三项都 min=max 钉死，`resizeEvent` / `_refresh_preview()` 里重算。别指望 `QVBoxLayout`
  平均分配 —— 空间不够时它会**静默让子项重叠**（见 TROUBLESHOOTING T23）。
  **凡是重新钉过这几条 min/max 的地方（`set_compare_mode()`），必须先把 `_fit_last` 置空**：
  那份缓存是"算出来跟上次一样就别再动控件"，控件刚被改回 `VIZ_COMPARE_H` 时它会把
  104px 当成"已经算好的结果"直接 return，界面就停在临时值上（保存一次设置整列往下缩、
  左下角多一条空白，T51）。
* 刷新时机：`play_index()` 末尾、`_library_ready()` 之后，外加 `_on_poll()` 里的
  `_preview_signature()`（当前曲目 / 曲目数 / 播放模式）变化兜底；播放头靠 `_on_poll()`
  里的 `next_panel.update_position()` 推进（只刷第 1 条）。
* **图片墙交互（别改回去）**：**左键点图片什么都不做**（T45）—— 翻页只走下面
  「◀ 上一张 / 下一张 ▶」两颗按钮，点图再翻页会让人不敢点（想仔细看时手一抖图就跳走）；
  **退回之后「下一张」先沿原路走回去**（A→B→C 退回 B，下一张回到 C，`_forward` 回路栈，
  和音乐一致，T53），这条路走完才抽新图；
  暂停 / 继续只在右下角「暂停图片」按钮上。点击仅 `setFocus()` 拿到键盘焦点；
  1× 时光标显式钉成 `Qt.ArrowCursor`（不再 `setCursor(Qt.PointingHandCursor)` ——
  小手等于骗用户"这里能点"），**滚轮放大后（T139）才换成张开的小手、拖动时握紧**；
  `Delete` **只**在焦点位于图片墙上时删当前图，焦点在别处（含播放列表）谁也不删。
  **滚轮缩放 + 放大后拖动 + 自动暂停（T139）**：1× → 8× 以鼠标为锚点，1× 走原来的
  `_pixmap / _compose`，放大时单独解码细节图（不进轮播缓存）；放大后左键拖动平移并夹紧，
  1× 拖动无效；**滚轮真的改变缩放 / 点旋转按钮会自动暂停**，「下一张 / 上一张」不影响 timer；
  换图 / 旋转 / 删除 / 文件丢失 / 切换集合时缩放清零；说明行显示
  「正在查看 N% · 已暂停 · 随机显示全部 N 张」。
  曲目一律靠每行「删除」按钮（`Delete` 删的是"当前选中项"，太容易误删，见 T31）。
  底部按钮**排一排还是两排由宽度决定**（`SlideFooterBar`，都**不带 emoji**、字号小一号：
  QSS `QToolButton#slideFooter` 12px）：放得下就一排
  `◀ 上一张` / `下一张 ▶` / `↺ 逆时针` / `↻ 顺时针` / `打开目录` / `暂停图片` / `全屏` ……. `删除图片`
  （删除永远靠右，不可逆操作不和常规操作挤在一起）；放不下才退回两排
  （第 1 行翻页 + 旋转、第 2 行打开目录 / 暂停 / 全屏 + 删除）。任何排法下旋转两颗都紧跟「下一张」
  （用户点名的位置）。`MainWindow._fit_slide_footer()` 按"窄排法里最宽那一行 sizeHint 之和
  + 真实间距"抬右侧栏最小宽度 —— 不这么做布局会静默把它们压窄、文字被裁成"打开目…"；
  八颗挤成一行在 980 窗口的右半栏（469px）里必然被压窄（T35 / T39 / T42）。中文别把
  「打开目录」简化成「目录」：光写名词
  读不出动作。点它走 `util.reveal_in_explorer()`（无头环境直接返回 False，绝不弹资源管理器）；
  它内部把命令拼成 `explorer /select,"<path>"` 传字符串，引号只包路径（T33）。
  英文那六个是 `◀ Prev` / `Next ▶` / `↺ 90°` / `↻ 90°` / `Open folder` /
  `Pause`·`Resume` / `Fullscreen`·`Exit fullscreen` / `Delete`：不留 `Pause photos`，
  免得和删除按钮的单复数并排（T35）；旋转与删除用短标签后英文一排门槛（680px）不超过中文（697px），
  同一窗口不会中文一排、英文两排。旋转把眼前这张图原地转 90°，**只对当前这张生效**、
  换图即恢复原样（不写文件、不写配置），并且**点旋转会自动暂停轮播**（T139：表示用户在仔细看；
  「上一张 / 下一张」只是快看不暂停）。
  图片墙上**不再画**任何字幕：完整路径 + 「随机显示全部 / 收藏 N 张」在图片下面单独一行
  （`SlideCaption`，`theme.MUTED` 画在主题背景上），由 `_sync_slide_caption()` 推进去（T39），
  这一行**不挂 tooltip**（路径已经整行显示，再弹同内容悬浮框只是打扰，T45）。
  删除**一律进系统回收站**（`recycle.remove_file()`，`SYMMIX_TRASH=0` 可关），提示走右半那条。
  删完 `SlideshowWidget.drop_current()` 把路径从 `_images` / `_pool` / `_history` / 缓存里一起摘掉并立刻显示
  下一张（暂停状态保持），主窗口同时把 `config.json` 的 `last_image` 挪到新的一张 ——
  这三件事漏一件，用户就会看到"空白墙"或"启动时恢复了一张已经删掉的图"
  （`tests/test_image_actions.py` 会抓）。
  **切换动画一共 18 种真实切换（下拉框含「随机」共 19 项；T95 一次补了 9 种、后补「上下翻页」，
  T143 删掉不算一次性切换的 Ken Burns 并补「矩形展开 / 菱形展开」）**：
  清单只有 `ui/slideshow.py` 的 `TRANSITIONS` 一份（中文名也在这里），「随机（默认）」**不是
  第 19 种切换**，它每次按 `RANDOM_POOL` 从这 18 种里抽一种 —— **每一种真实切换都必须登记进去**，
  漏登记就等于"用户选了它、「随机」永远抽不到"。实现一律只许用**位移 / 剪裁 / 透明度 +
  平移缩放旋转矩阵**（`_paint_transition` 里按名字分支）：换图是主线程同步解码，40 ms 预算里
  塞不下降采样再升采样（像素化）或每帧生成噪点 / 径向蒙版（溶解 / 涟漪）那种活。
  新增一种要同时改四处：`TRANSITIONS` + `RANDOM_POOL` + `i18n_catalog` 的英文 +
  `_paint_transition` 分支；`tests/test_render.py::test_every_transition_paints_and_is_translated`
  会对每个名字在 t=0/0.35/0.6/1 各 grab 一帧，并核对"除「随机」之外全在随机池里、
  每个中文名都有英文"。
* **「全屏」= 只留图片那一块屏（T55）**：`MainWindow.enter_photo_fullscreen()` 收掉左列
  （`_left_widget`）、菜单栏、左下角回执行，把 `_outer_layout` 的留白临时改成 0 再
  `showFullScreen()`；**音乐不停**（引擎 / 播放列表 / `_poll` 一个都不动）。底部按钮和路径行
  先露 `PHOTO_FULL_IDLE_MS`（2.6 秒），之后由 `_fs_timer` 收起来，鼠标一动 / 点一下
  （`eventFilter` 里的 MouseMove / MouseButtonPress）立刻回来 —— 否则全屏里既翻不了页、
  也找不到「退出全屏」。退出走 Esc（`_handle_key` 里第一件事）或再点那颗按钮，
  按 `_fs_restore` 还原窗口大小 / 是否最大化 / 播放列表与菜单栏的显隐。
  全屏期间 `_fit_compare_frame()` 直接 return（左列没了，没有高度账可算），
  退出来再 `_schedule_fit()` 重算一次。状态不写配置：重开程序回到普通窗口。
  **全屏期间左列的数据照常推进、但一个像素都不画**（实测：隐藏时 `viz.update()` 叫 20 次、
  `paintEvent` 0 次；`_poll` 仍是 10Hz，位置 / 峰值 / 播放头都在内存里同步更新）。
  这是**故意的**，不是浪费：① 用户按 Esc 时第一帧就是"现在"的画面，不会看到一秒钟的旧波形
  再慢慢追上；② 自动下一首、自动换图、`status_seconds` 计时全靠这条轮询；
  ③ Qt 对隐藏控件本来就不排绘制，多留几个空转的 `update()` 成本约等于 0。
  **别为了"省 CPU"去 stop `VizWidget._timer` / `WaveformBar._timer`** —— 省不到什么，
  却很容易忘了在退出全屏时重启，波形就再也不动了。
  `tests/test_image_fullscreen.py` 钉着位置、全屏后的显隐、Esc 还原、静止收起 / 鼠标唤醒。
* **图片清单是"扫目录那一刻的快照"，运行期只认 `isfile` 一次（T50）**：目录被改名 / 移动 /
  盘拔掉之后，程序不许继续演旧照片、也不许在说明行里写一条已经不存在的路径。
  规矩：① `SlideshowWidget._drop_gone(path)` 是唯一出口 —— 文件不在硬盘上就把它从
  `_images` / `_pool` / `_history` / `_cache` 里一起摘掉，正是眼前这张时连 `_cur` /
  `_cur_path` 一起清空；② `_take_path()` 交出一张图之前、`_pixmap()` 解码失败之后都走它
  （前者管"要换图"，后者管 resize / 换主题这种"重新回磁盘"）；③ 上报走
  `imageMissing` 信号，**按目录去重**（`_noticed_dirs`），主窗口 `_on_image_missing()`
  只在**右半**提示条说一句并用 `seconds=0` 钉住，重扫成功（`_library_ready()` 按原文比对）
  再撤掉；④ 空墙文案分三种（`_gone_hint` / 清单空 / 读失败），别一律写「还没有图片」；
  ⑤ 遍历池子 / 历史栈只许用**循环**，不许递归（整目录失效时递归深度 = 图片张数）。
  `tests/test_image_missing.py` 钉着这五条。
* **「下一张」的解码在静下来的时候先做好（T57）**：换图是**主线程同步解码**
  （`next_image()` → `_begin_transition()` → `_pixmap()` → `_load_scaled()`，一张 1200 万像素
  手机照实测 41 ms），以前这笔钱全落在按下按钮的那一瞬间。现在每张显示好、静
  `SlideshowWidget.PREFETCH_DELAY_MS`（120 ms）之后，`_prefetch_next()` 先把下一张解码进
  `_cache`，真按下去只剩查表（实测 41 ms → 0.0x ms）。四条红线：
  ① 预热**只写缓存**：不许 pop 池子、不许动 `_history` / `_forward` / `_cur_path`
  （`_prefetch_candidate()` 是纯读的，候选顺序必须和 `_begin_transition()` 一致 ——
  回路栈优先（T53），否则取池子**末尾**那张）；
  ② **切换动画进行中不预热**（那 40 ms 会把 0.8 秒的动画卡成幻灯片），
  `_on_tick` 在动画结束时重新安排；
  ③ 先 `os.path.isfile()` 再解码：文件被删 / 目录被改名时**不在这里**走 `_drop_gone`、
  不许抢在 T50 前面弹「文件不见了」；
  ④ 凡是 `_cache.clear()` 的地方（`set_images` / `resizeEvent` / `set_fit` / `refresh_theme`）
  和每张图刚就位时都要 `_schedule_prefetch()`，否则新尺寸 / 新主题下第一张又是裸的。
  `tests/test_image_prefetch.py` 钉着这六条。
* **左下角那行回执（`status_label`）默认是收起的**（T48）：`set_status("")` 会把整行
  `hide()` 掉，那 13px（折成两行时是两倍行高）还给界面；有扫描进度 / 出错 / 删除回执时才 `show()`。
  `PlaylistPanel` 不再有常驻操作说明行（T148，`HINT_GAP` 也一并删掉），所以列表底部直接
  和右侧图片墙的按钮排在同一水平线上，对比模式的 `compact_height()` 里也不再有说明行那笔。
  视图切换（A/B / 播放模式 / 主题 / 显隐列表）**不写**这行 —— 屏幕上已经当场变了。
  回执**停留多久可配**（`status_seconds`，默认 10 秒，可选 6\~60 秒，设置窗口「播放与显示 →
  状态栏提示停留时间」，T49）：到点自己收起；删除 / 移动这类**文件安全**回执用
  `seconds=0` 钉住不动（播放出错例外，见不变量 6）。
  **长回执折成最多两行**（`StatusLine`，T110）：一行装不下就折行、超过两行补「…」，
  行数变了要 `_schedule_fit()` 重算对比模式的高度账；到点整行 `hide()`，两行高度一起还回去。
  **保存设置只有目录清单变了才重扫**（`_dir_signature()`），别再把"改移动目录"也变成
  一次整库扫描 + 一条「音乐 N 首 · 图片 N 张 · 已跳过 N 个…」的状态栏报告。
* **目录体检只报告、绝不自动删条目**：`_missing_dirs()` 只找"勾着但 `os.path.isdir()` 为假"的目录，
  `_dir_health_text()` 把它们拼成「目录连不上：…（清单已保留，连上后按 F5 重扫）」写进状态栏；
  **不许**再把它们从 `config.json` 里摘掉（移动硬盘拔着 / NAS 没开机 / 刚改名都会一时连不上，
  真删了用户就得重新一个个添加）。取消勾选的目录不参与体检。
  `tests/test_session.py::test_rescan_picks_up_new_files_and_reports_missing_dirs` 会抓。
  **但"清单不删"不等于"列表可以留着按不动的歌"（T66）**：`_on_poll()` 每
  `HEALTH_CHECK_TICKS`（20 次 = 2 秒）走一遍 `_check_dir_health()` —— 只算"哪些目录连不上"的
  指纹（`_health_signature()`），**真的变了**才置 `_health_pending`；`_maybe_health_rescan()`
  在没有扫描在跑、且距上次自动重扫超过 `HEALTH_RESCAN_GAP`（5 秒）时才 `reload_library()`。
  拔盘 → 列表自己清空并清掉"正在播放"那一路状态（`_clear_now_playing()`）、插回 → 列表自己回填。
  体检自动起的重扫带 `_auto_rescan` 标记，`_library_ready()` 据此保住用户正在看的那张图。
  **插回盘还要接着放**（T67）：`_maybe_health_rescan()` 触发前 `_stash_playback()`
  记下 `{path, position, playing}`（`_clear_now_playing()` 里也补记一次），重扫扫到那首、
  且当前什么都没载入时由 `_resume_after_replug()` 用 `play_index(position=…)` 接回去，
  并在状态栏写「已接着上次的位置继续播放：曲名（3:42）」。用户自己点歌
  （`play_index(manual=True)`）会清掉这条记录 —— 绝不把用户刚换掉的歌顶回来。
  `tests/test_dir_health.py` 钉着"自动清空 / 自动回填 / 节流 / 没勾的目录不参与 / 插回接着放"。
* **没有曲目在放时动态波形是"空状态"，不是最后一帧（T66）**：`VizWidget.paintEvent` 先看
  `is_idle()`（`engine.path` 为空）→ 只画背景 + 「等待播放」，一个数据像素都不画；
  `_clear_now_playing()` 调 `viz.reset_data()` 清柱子 / 峰值 / 增益，`engine._reset()` 顺手清
  `_viz_buf`（那一小段采样留着，停止后频谱就把上一首冻在屏幕上 —— 用户："没有歌播放的话，
  应该没有这个竖条吧？"）。`is_idle()` 对**没有 `path` 属性的假引擎**返回 False，
  别把 `test_render.py` / `perf_viz.py` 一起判成空闲。
* **「添加目录…」可以多选，但闸门不变（T66）**：`DirListEditor._pick_dirs()` 自建
  `QFileDialog`（`Directory` + `DontUseNativeDialog` + `ShowDirsOnly`）并把内部的
  `QListView` / `QTreeView` 改成 `ExtendedSelection`（Windows 原生选文件夹框只能选一个）；
  `_add()` 只留目录，仍然走 `_candidates()` → `_begin_scan_add()` 的"先扫再加"，
  全都在清单里时回一句"没有可以添加的"，**不许**绕过扫描闸门直接 `add_paths()`。
  **选中项必须一眼看得出**（T67）：那个对话框里的列表 / 树不在主窗口 QSS 的覆盖范围里，
  暗色主题下系统默认的选中底纹几乎看不见（用户："能选中，但没有标亮的感觉"）。
  `_picker_qss()` 给选中项加**主题前景色描边**（暗色白框、亮色近黑框）+ 18% 底纹，
  颜色一律取 `theme.TEXT` / `theme.rgba()`，不许写死白 / 黑。
  **整个磁盘不许进清单**（T67）：`dirs.is_drive_root()` + `ACTION_DRIVE_ROOT`，
  `_candidates()` 先滤掉、`plan_add()` 也拒绝 —— 一个字节都不扫，提示语走
  `_drive_root_text()`（`trf`，不变量 13②）。
  **那个框只许"挑目录"，不许改磁盘**（T75）：非原生 `QFileDialog` 的视图默认
  `InternalMove` + 可拖可放，而 `QFileSystemModel` 真的执行移动 —— 用户把一行拖到另一个
  目录上，磁盘上的文件夹就被搬走了；右上角还有一颗「新建文件夹」能在真实磁盘上建空目录。
  统一走 `_lock_picker_views(dialog)`：所有 `QListView` / `QTreeView` 保留
  `ExtendedSelection`（多选是 T66 的成果，别一起关掉），但 `setDragEnabled(False)` /
  `setAcceptDrops(False)` / `setDropIndicatorShown(False)` / `setDragDropMode(NoDragDrop)`；
  再加 `QFileDialog.ReadOnly`（模型层面兜底）和隐藏 `newFolderButton`
  （`objectName` 是 `newFolderButton`，Qt6 实测；认名字时 objectName / 文字 / toolTip 一起看）。
  这些控件在 `exec()` **之前**就已创建好，不必等 `showEvent`。
  `tests/test_dir_health.py::test_picker_is_not_a_file_manager` 拿真的 `QFileDialog` 钉着。
* **强调色只管"当前值"，不管"勾没勾"**（T67）：`theme._QSS` 里不许再有全局的
  `QToolButton:checked { color: accent }` —— 那会让右上角「暗 / 亮」跟着强调色变色（语言那颗从 T93 起不再是勾选框）
  （用户换了藕紫之后问"这几个勾选的都不应该变吧"）。三颗开关统一 `objectName("headerToggle")`，
  `:checked` 只用 `soft2` 底纹 + 加粗；**只有带 `accentToggle` 标记的视图按钮**（只听收藏 / 播放全部 /
  播放歌单 / 图片三颗筛选）才用**整曲波形色 `viz_color_bar` + `ink`** 实心高亮（T141，不是强调色 /
  歌词色），整曲波形随机换色时一起动（`theme.stylesheet(accent, mode, bar)` 的 `bar` 参数）。
  强调色留给：播放键、`QPushButton#accent`（保存）、勾选框打勾、列表选中行、滑杆已播部分、
  以及这几类「当前视图 / 当前筛选」按钮。
* **移动文件要连歌词和封面一起搬**：挑谁搬由 `mover.companion_files()` 决定（纯函数，可单测）：
  同主名、**先歌词后封面**、封面只在"同名"或 `cover` / `folder` / `front` 里取，
  绝不带走别的曲子的封面；目标目录已有同名附属文件就记进 `skipped` 并在提示里点名，
  **主文件失败时附属文件一个都不许动**。回执由 `MainWindow._companion_text()` 拼。
* **F1 的表就是代码**：`ui/shortcuts_dialog.SHORTCUT_ROWS` 是唯一一份，`show_shortcuts()`
  先 `headless()` 短路再 `exec()`。新增快捷键必须同时改表 —— `tests/test_shortcuts.py`
  双向比对（表里的键都有人接 / 程序认的键都在表里，`CODE_KEYS` 少写一项就红）。
* **「恢复默认」只改选项、不碰任何目录路径，也不落盘**：`SettingsDialog.reset_to_defaults()`
  只写控件（`confirm=False` 是给测试用的短路）；**音乐 / 图片目录清单、移动目录、
  收藏音乐 / 图片目录、歌词目录、参考歌词目录**都是用户选过的资料，一键清空是没人敢再点的
  按钮；只恢复数字 / 颜色 / 开关这类选项（T122 续）。`tests/test_settings_reset.py` 钉着这几条。
* **恢复上次进度时离结尾不到 `RESTORE_TAIL_GUARD`（3 秒）就从 0 开始**：否则一按播放立刻
  跳下一首，看着像"程序自己换了一首歌"；状态栏要写明是从头开始的。
* **重开程序就自动接着放（T68）**：`_restore_last_track()` 用 `autoplay=True` —— 图片墙启动
  就自己轮播，音乐不能反过来等用户按 ▶。有断点接断点，断点记不住就从**这首的头部**放，
  回执分三句「已接着上次的位置继续播放：曲名（3:42）」/「已从上次播放的曲目开头继续播放：曲名」/
  「上次这首已经放到结尾，这次从头播放：曲名」说清是哪种。用户自己点歌会清掉那条记录。
* **空播放列表必须说清"为什么空、下一步点哪儿"**（`_empty_hint_text()` 四种原因，
  画在列表上不额外加控件、`compact_height()` 不变），见 `tests/test_empty_hint.py`。

43. **自建歌单是独立用户数据，视图三选一且不重扫盘**：`symmix/user_playlists.py` 把歌单存在
    `data\playlists.json`（原子写、`save()` 回 bool 不抛、坏文件当空表继续跑、不自动删记录）；
    音乐侧三种视图（全部 / 收藏 / 某张歌单）互斥，配置 `active_playlist_id` 与
    `favorites_only_music` 同步写、切歌单必须关收藏、切收藏 / 播放全部必须退出歌单视图；
    切换只从内存全集 `_all_tracks` 按歌单顺序重算，绝不重扫磁盘；正在播的歌不在新集合里时
    走 `_drop_orphan_playback()`（T94 同一套语义，提示语按视图说「歌单 / 收藏」）。
    名字校验（1\~20 个字符、按字符数计、非法字符、内置视图名、大小写不敏感重名）与去重（`favorites.path_key()`）
    都在领域层，界面只翻错误码；右键菜单「加入已有歌单 ▸ / 创建新歌单…」只在主窗口拼，
    多选取 `PlaylistPanel.selected_indices()`（只认看得见的行）；维护窗口改内存副本、保存才
    `replace_all()`；程序自己删除 / 移动文件时 `remove_track_everywhere()` / `rename_track()`
    联动，拔盘 / 暂时连不上一个字都不动；写盘失败红条 + 状态栏 `seconds=0` 钉住，且后续
    成功回执不许覆盖它。
    **歌单只放「当前曲库能对上」的曲目（T156）**：`_playlist_tracks_in_library()` 只取
    `_all_tracks`（启用音乐目录扫描结果）与歌单原始路径的交集，**不许再用 `os.path.isfile()`
    把目录外的原始路径塞回列表**；否则目录被移出 / 取消勾选 / 全部清空后，硬盘上还在的文件
    仍会显示并继续播放，与「全部 / 收藏」视图的「白名单 ∩ 当前目录」口径不一致。
    歌单原始记录仍留在 `data\playlists.json`（不自动删除用户数据），把目录加回并重扫后按原顺序
    恢复；「播放歌单 ▾」首数只数当前能播的（`_push_playlists()` 传 `tracks` 与 `total_count`），
    原目录移出后该行显示「当前没有可播的歌曲」并按主题 `MUTED` 灰色置灰（`QMenu::item:disabled`
    / `:disabled:selected`，鼠标划过不亮强调底纹），`_library_ready()` 重扫后必须调
    `_push_playlists()` 刷新；空歌单视图分两句：真没加过歌 → 右键加入，记录还在但都不在当前
    音乐目录 → 把原目录加回「音乐目录」。`tests/test_user_playlist_ui.py` 里 T156 两条钉着
    （清空全部目录后列表为空但记录保留 / 只移除一个目录只隐藏它的歌 / 加回目录恢复顺序）。

44. **右键「固定对比」是临时会话，绝不写配置**（T155）：`NextUpPanel.set_fixed_paths()` 只画给定的一组
    （不补行、不读 `peek_next`），组顺序由主窗口维护（第 1 条永远当前播放）。五条规矩：
    ① 菜单只列出**当前合法且不重复**的同级动作「跟当前播放音乐比对」/「对比这 N 个音乐」：
    `_compare_selection_state()` 决定哪几条出现，不合法的整条不加入菜单（**不置灰**），
    两条都不合法时连分隔线也不加。当前不在选中组时前者选中 1\~4 首、后者选中 2\~5 首；
    当前已在选中组里只显示「对比这 N 个」（前者会重复，不显示）——选 1 首不会出现
    「对比这 1 个音乐」，选满 5 首不会出现超上限的「跟当前播放」灰项；
    ② `compare_selected()` 当前不在选中组里时先 `play_index(first, autoplay=True, manual=True)`
    播列表里最靠前那首，当前已在组里则不重新起播、只把当前排第 1；
    ③ 会话状态只在内存 `_fixed_compare_paths` / `_fixed_compare_prev_on`：进来时对比关着就
    `set_compare_mode(True, save=False)`，退出时整块关掉；本来开着则退出回到普通自动对比并用保存的
    `compare_rows`；
    ④ **任何路径都不许写 `compare_rows`**，也不许把临时打开写进 `compare_mode`；会话进行中保存设置
    不能把它打断（`_apply_settings()` 只在没有固定组时才按配置下推模式 / 条数）；
    ⑤ 退出条件：播放离开这一组 / 列表只剩不到 2 首 / 当前曲目没了 / 重扫后成员消失，统一由
    `_refresh_preview()` 里的 `_validate_fixed_compare()` 判定，退出后恢复原样；用户亲手关掉
    「对比」勾选框也会结束会话。`tests/test_fixed_compare.py` 12 项钉着。

45. **右键多选的批量删除 / 批量标记纯音乐只在选中 ≥2 首时出现，确认框默认「否」**（T157）：
    ① 两条入口都由 `MainWindow.track_context_menu()` 拼：选中 2 首及以上才加「将所选 N 首
    标记为纯音乐…」（仅在歌词功能 `_lyrics_show()` 开着时）和「删除所选 N 首…」（永远排在菜单
    最末）；不合法的整条不加入（不置灰）。单首仍走行尾「删除」按钮与歌词卡片「这是纯音乐」，
    **不新增快捷键，`Delete` 键照旧什么都不删**；
    ② 两个动作的确认框都用 `QMessageBox.Yes | No`、默认 `No`，无头环境不弹模态框直接按确认执行
    （测试用 `confirm=False` 短路）；取消时一个字节都不动；
    ③ `MainWindow.delete_tracks(indices, confirm=True)` **绝不循环调用 `delete_track()`**：先收齐
    合法索引 → 路径，再删非当前曲目、**正在播的那首最后删**（这样 `_next_path_after()` 看到的是
    已去掉其他选中项的列表，不会把下一首选成另一首也要删的歌）；本来就不在硬盘上的文件只从列表
    移除并计数，删除失败的文件留在列表里并红条 + 状态栏 `seconds=0` 钉住（点名文件与原因）；
    最后只重建一次列表 / 写一次配置 / 发一条回执，收藏、自建歌单、歌词任务与镜像用
    `_forget_removed_tracks()` + `_purge_lyrics_for_deleted_track()` 对**真正移除的**曲目一起清；
    ④ `MainWindow.mark_selected_instrumental(indices, confirm=True)` 与单首共用
    `_cancel_lyrics_work_for()`（停本机 / 联网 / 排队 / 等待倒计时、迟到结果按 `_lyrics_cancelled`
    忽略）；已标记且无活动任务的跳过并计数；其余用 `LyricsStore.mark_instrumental_many()` 一次
    写盘（`forget(..., save=False)` + `put(..., save=False)` + 最后 `save()`），再统一刷一次行尾
    图标；当前播放的那首在选中里时同步撤掉歌词面板 / 进度；确认框写明**程序歌词文件（含手改
    副本）会被删除**、音频与旁边 `.lrc` 不动，标错可逐首用歌词卡片「重新生成 / 编辑歌词」改回；
    只动 `<程序目录>\data\lyrics`；
    ⑤ 回归：`tests/test_delete.py` 6 项新用例（菜单只在多选出现、取消零改动、当前 + 下一首都在
    所选时接上存活曲目、部分失败留文件并钉住、已缺失文件移除计数、收藏 / 歌单 / 歌词清理）+
    `tests/test_lyrics_instrumental_manual.py` 3 项（菜单开关、跳过已标记 + 清手改副本而音频 /
    旁挂不动 + 落盘、确认框默认否且无头不弹框），总数 **1143 项**。

46. **统一导出 / 歌单维护合并收藏 / 主列表排序 / 批量移动 / 可选 FFmpeg 扩展解码**：
    * 文件菜单「导出播放列表（M3U / M3U8）…」先选「我的收藏」或某张自建歌单，再另存为；
      `.m3u` UTF-8 带 BOM、`.m3u8` 无 BOM、空列表不写文件；`export_favorites_m3u()` 保留为兼容入口。
      歌单维护窗口的「导出」在单选时导出右侧当前看到的顺序（含未保存编辑，不改记录）；左栏歌单
      支持 Ctrl / Shift 多选，多选导出只弹一次目录选择框，每张选中歌单各写一个 `.m3u`（空歌单跳过
      并在回执里说明，批内同名自动加 ` (2)`，WYSIWYG 当前那张仍按右侧顺序，不改任何记录）。
      **「导出」按钮的 clicked(bool) 不能直接接 `_on_export(ids=None)`**（False 会被当成选中列表，
      点了没反应）；另存框 / 选目录框必须挂在维护窗口下（`parent` 参数），否则会被模态窗口挡住。
      多选删除只删自建歌单、**「我的收藏」可选中可导出但删除时永远跳过**；左栏右键菜单**只选中一项
      （包括只选收藏）时为空**，选中 ≥2 项才有「导出所选…」，**只有至少两张自建歌单才出现删除项**
      （收藏 + 一张歌单没有删除；收藏 + 两张歌单只删两张），确认框写明收藏不会被删除。主窗口新方法
      `export_paths_m3u_many()` 负责选目录与写盘。
    * 歌单维护窗口默认 1200×640（最小 1200×560），左栏最小 460px（20 个汉字的最长歌单名能完整显示），
      左右两块各自放在 `objectName=panel` 的 `QFrame` 里；左侧按钮行是 新建 / 重命名 / 导出 / 删除
      （不带末尾省略号，导出在删除前），右侧**五颗曲目按钮在同一排**（排序四颗英文用 Up / Down /
      Top / Bottom 短词 + tooltip，`Remove from playlist / Favorites` 靠右），按钮最小宽度随文案锁住，
      英文下不被裁；底部说明写「上方左右两个列表里的任何修改，点右下角的「保存」才会生效…」。
      最上面是固定的「我的收藏」（不能重命名 / 删除），可批量移除、右键添加 / 取消收藏；
      修改只在窗口内，主窗口 `apply_favorite_tracks()` 才写 `favorites.json`（图片收藏不动），
      取消一个字节都不动。`favorites.json` 与 `playlists.json` 仍是两份独立用户数据。
    * **收藏是缺省的隐含歌单**：主列表右键「加入已有歌单」子菜单最上面是「收藏」（单首 / 多首都可），
      多选 ≥2 时主菜单还有「将所选 N 首加入收藏」；「播放歌单 ▾」菜单最上面也是「我的收藏」。
      批量收藏走 `MainWindow.add_tracks_to_favorites()`：已在收藏里的保持原位，不在的按选中顺序
      追加到末尾；写入失败要保留钉住回执，成功后用 `sync_favorite_flags()` 刷行尾红心。
    * `playlist_sort` 只改主列表显示顺序（默认目录 + 文件名，其余标题 / 艺术家 / 时长 / 唱片集 /
      流派 / 年份）；**不再有「按目录」**（默认顺序已经是目录 + 文件名），**新增「按流派」**；
      自建歌单保持手动顺序，歌单视图里排序下拉框禁用。配置 v26 → v27 把旧值 `directory` 迁回 `default`。
    * **排序方向（T161）**：`playlist.py` 的 `sort_choices()` 给每个模式两项、`sort_label()`
      在名字后写 `↑` / `↓`（下拉框 itemData 用 `sort_choice_key()`：正序就是 `mode` 本身，倒序
      才加 `:desc`，配置兼容）；`sort_tracks(..., descending=True)` 只反转有值的条目，
      缺艺术家 / 时长 0 / 空年份等**空值在正反两序都留在最后**；`playlist_sort_desc`（默认
      `false`，配置 v28 → v29）单独记方向，`set_playlist_sort(mode, descending=False)` 写配置并重排。
      自建歌单仍不经过排序，歌单视图里排序框禁用。
    * 右键多选 ≥2 时，只有「移动文件」开启且目标目录可用才出现「移动所选 N 首…」；先 `plan_target`
      预检冲突，确认默认否，逐首复用 `move_track()`，绝不覆盖，失败原文件留在原处并钉住回执。
    * `extended_audio_enabled` 默认关：打开且 FFmpeg 不在时自动下载（非无头环境）、
      `extras\\ffmpeg\\ffmpeg.exe` 原子安装，`.dl-*.part` 取消即删；只有开关打开且组件就绪时才把
      `m4a / aac / wma / ape` 等扩展名纳入扫描 / 解码。扫描摘要对跳过的扩展格式提示去设置里打开；
      **非无头环境弹一次友好提醒**（`_extended_audio_tip()`，同一次运行只提醒一次）。
      **安装完成 / 打开开关后的重扫必须报统计**：`_extended_audio_stats_pending` 由
      `_ffmpeg_install_done()`、`open_settings()` 与「升级前已开着开关且 `extended_audio_stats_seen`
      为假」置上，`_library_ready()` 用 `ffmpeg_support.extended_counts()` 算出
      「现在支持 N 个之前无法识别的扩展格式音频（M4A X、AAC Y…）」，摆到状态摘要最前面并在
      非无头环境弹一次结果框；一个都没有也要说清；报告后写 `extended_audio_stats_seen=true`
      （配置 v27 → v28，升级用户第一次重扫也会看到一次，之后不重复弹）。
      **下载必须双重校验后原子替换**：`ffmpeg_support.release_metadata()` 先从官方源 / 镜像取上游
      `.sha256` 与 `.ver`（带时间戳防缓存），全部失败才退回钉住的 `FFMPEG_RELEASE_SHA256` /
      `FFMPEG_RELEASE_VERSION`，绝不跳过校验；`install(..., metadata=..., force=False)` 先核对下载包
      SHA-256，不符就换下一个镜像；解包后 `probe_exe_version()` 核对主版本号（允许 `9.1-full_build…`
      这类后缀），不符同样拒装；任何一步失败现有 `extras\ffmpeg\ffmpeg.exe` 一个字节都不动，半份归档 /
      `.part` / 临时目录清干净；通过后 `.ffmpeg-old-*` 备份 + 原子替换；已经就绪且 `force=False` 不重下。
      `force=True` 走设置页「重新下载 / 更新 FFmpeg…」（无头环境不弹确认框，下载中按钮变「取消下载」，
      状态文案与失败原因由 `set_ffmpeg_running()` 推到开着的对话框；失败回执说明旧组件仍可用、可再点重试）。
      测试里本机有 `ffmpeg.exe` 时现场生成真实 m4a / aac / wma 走两条解码链路（程序自身不生成媒体）。
      `tests/test_unified_playlists.py`（24）与 `tests/test_extended_audio.py`（20）钉着。

## 9. 提交规范（commit message）

仓库是「作者本人维护的本地项目」，提交信息**用中文**，目标是让人翻 `git log` 时一眼看出改了什么、
为什么改，而不是看一堆 "update files"。

### 9.1 格式

```
<动词><对象>：<做了什么>（可选：<规模，如 300 tests>）
```

* 首行一句话，**全角冒号「：」**分隔，不超过 60 个汉字，不换行、不加句末句号；
* 首行只写「改了什么 + 用户能感知到什么」，不写过程话（"我修改了…"）、不贴代码；
* 需要解释**为什么**时，空一行写正文，每行一句，可用 `*` 开头；正文只写原因与验证方式；
* **一个提交只做一件事**：改名 / 修 bug / 加功能 / 只改文档不要混在同一个提交里；
* 引用了 `TROUBLESHOOTING.md` 的坑时，末尾带上编号，如 `（T42）`。

### 9.2 本项目的既定写法（照这几个例子套）

| 场景 | 提交信息 |
|---|---|
| 版本基线（历史第一个提交） | `Symmix v0.1.0：本地音乐播放器 + 实时图片墙（291 tests）` |
| 修 bug | `修复退出时后台线程未停导致的 0xC0000409 崩溃（T44）` |
| 加功能 | `图片墙底部按钮按宽度自动排一排或两排（T42）` |
| 改界面 / 交互 | `图片墙去掉自解释按钮的悬浮提示，只留旋转/删除/播放（T45）` |
| 只改文档 | `文档：补充 T45 无提示条策略与验收清单` |
| 打包 / 构建 | `打包：改用 assets/symmix.ico，selftest 退出码 0` |
| 依赖变更 | `构建：requirements-build.txt 锁定 PyInstaller 版本` |

### 9.3 硬规则

1. **提交前测试必须全绿**：`.\.venv\Scripts\python.exe -m pytest tests -q`（当前 1231 项）；
   测试条数变了就把新数字写进首行，别让 `git log` 和 README 对不上。
2. **作者邮箱只能用 GitHub 的 noreply 地址**：
   `git -c user.name="Scott Yang" -c user.email="259851008+ScottYangTech@users.noreply.github.com" commit …`
   —— GitHub 开了「Block command line pushes that expose my email」，用真实邮箱写的提交推送时会被
   `GH007` 拒掉。（仓库 `.git/config` 已配好同一地址，正常 `git commit` 即是此身份，别去改它。）
3. **不加任何尾注**：不要 `Co-authored-by`、`Generated with …`、"AI 生成"之类；不加 emoji。
4. **不碰远程**：不加 / 不改 `remote`、不 `git push`、不建 tag —— 推送到 GitHub 由作者本人决定时机。
5. **不改写已有历史**：已推送的提交不做 `amend` / `rebase` / `filter-branch`；本地还没推送时允许
   `commit --amend` 修正（改完告知作者）。
6. **不绕过检查**：禁用 `git commit --no-verify`（见 §2）。
7. **提交前看一眼 `git status`**：确认纳入的只有源码 / 测试 / 文档 / `assets/` / `tools/`；
   `.venv*` `build/` `dist/` `.shots/` `*.log` `config.json` `cache.json` `data/` 一律由
   `.gitignore` 挡住。**发现要提交二进制或运行期配置，先停下问作者。**

