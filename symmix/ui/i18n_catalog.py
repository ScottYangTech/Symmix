"""中英文词表：中文原文 → 英文。加新文案时往这里补一行英文即可。

为什么要单独一个文件：这是**唯一**需要双语维护的地方，改文案的人一眼能看出
少了哪一句；`i18n.localize()` 只负责搬运，不负责翻译。

约定：
* key 必须和代码里的中文字面量**一个字都不差**（包括空格、全角标点、emoji）；
* 带参数的句子用 `{name}` 这种占位符，配合 `i18n.trf()` 使用；
* 英文一律用简洁的 sentence case（按钮 / 菜单首字母大写），不要全大写。
"""
from __future__ import annotations

CATALOG: dict[str, str] = {
    # ---------------------------------------------------------------- 主窗口 · 标题与提示
    "Symmix · 本地音乐 + 图片墙": "Symmix · Local Music + Photo Wall",
    "未在播放": "Nothing playing",
    "在「设置」里添加音乐目录后开始": "Add a music folder in Settings to get started",
    "正在载入…": "Loading…",
    "重新扫描音乐 + 图片目录（连不上的目录只提示、不会从清单里删掉）（F5）":
        "Rescan music + photo folders (unreachable ones are only reported, "
        "never dropped from the list) (F5)",
    "设置（Ctrl+,）": "Settings (Ctrl+,)",
    "对比": "Compare",
    "开关打开后：{rows} 条波形同屏（第 1 条正在播放，其余是接下来要播的）。":
        "When on, {rows} waveforms share one screen (the first is playing, "
        "the rest are queued up next).",
    "点第 1 条波形＝跳到那个位置；点其余几条＝直接播那一首。关闭则只留当前曲目的整曲波形。":
        "Click the first waveform to seek; click any other row to play that track. "
        "When off, only the current track's whole-song waveform is shown.",
    "曲目不够时按实际首数显示，不会把同一首重复排进来。":
        "When there are fewer tracks than rows, only the real ones are shown — "
        "no track is listed twice.",
    "目录里只有 {total} 首歌：同屏 {rows} 条波形（设置里是 {want} 条）":
        "Only {total} tracks in the library: {rows} waveforms on screen "
        "({want} rows configured).",
    "「我的收藏」里只有 {total} 首歌：同屏 {rows} 条波形（设置里是 {want} 条）":
        "Only {total} favorites here: {rows} waveforms on screen "
        "({want} rows configured).",
    # 传输控件 / 图片墙按钮
    "上一首": "Previous",
    "下一首": "Next",
    "停止": "Stop",
    "静音 / 恢复": "Mute / Unmute",
    # 图片墙底部按钮：中文留动词（"打开目录"是动宾结构），英文一律短词 ——
    # 这排按钮挤在右半栏里，英文过去写 "Open folder / Pause photos / Delete photo"，
    # 既比中文长一截（被裁掉），又"photo / photos"单复数混着用（见 T35）。
    "暂停图片": "Pause",
    "继续图片": "Resume",
    # 全屏欣赏：只留图片、音乐照放；按钮文字自己会在「全屏 / 退出全屏」之间切
    # （`_sync_image_controls()` 写），两句都要有英文。
    "全屏": "Fullscreen",
    "退出全屏": "Exit fullscreen",
    "删除图片": "Delete",
    "删除正在显示的图片（移入系统回收站，可从回收站还原）":
        "Delete the photo on screen (moved to the Recycle Bin, restorable)",
    "删除正在显示的图片：{name}（移入系统回收站，可从回收站还原）":
        "Delete the photo on screen: {name} (moved to the Recycle Bin, restorable)",
    "图片墙上没有正在显示的图片，没有可删的":
        "There is no photo on the wall right now",
    "图片墙上没有正在显示的图片，没有可打开的目录":
        "There is no photo on the wall, so there is no folder to open",
    "打开目录": "Open folder",
    "已在资源管理器里打开：{folder}": "Opened in Explorer: {folder}",
    "打不开目录：{folder}（文件可能已经被移走或删掉了）":
        "Cannot open the folder: {folder} (the file may have been moved or deleted)",
    "打不开图片所在目录：{folder}": "Cannot open the photo's folder: {folder}",
    "◀ 上一张": "◀ Prev",
    "下一张 ▶": "Next ▶",
    # 旋转（只对当前这张生效）：↺ / ↻ 是方向符号，英文用 90° 标出幅度，
    # 这样整排英文按钮才能和中文同一宽度阈值收成一排（别写回 Rotate left/right）。
    "↺ 逆时针": "↺ 90°",
    "↻ 顺时针": "↻ 90°",
    "逆时针旋转这张图片 90°（只对当前这张生效，换图后恢复原样）":
        "Rotate this photo 90° counter-clockwise (this photo only — switching photo restores it)",
    "顺时针旋转这张图片 90°（只对当前这张生效，换图后恢复原样）":
        "Rotate this photo 90° clockwise (this photo only — switching photo restores it)",
    "已逆时针旋转 90°：只对当前这张图片生效，换图后恢复原样":
        "Rotated 90° counter-clockwise — this photo only; switching photo restores it",
    "已顺时针旋转 90°：只对当前这张图片生效，换图后恢复原样":
        "Rotated 90° clockwise — this photo only; switching photo restores it",
    "图片墙上没有正在显示的图片，没有可旋转的": "There is no photo on the wall to rotate",
    "正在切换图片，等这一张显示出来再转":
        "The next photo is still fading in — wait until it settles, then rotate",
    # 语言按钮
    "中文": "中文",
    "English": "English",
    "界面语言：中文（点击切到英文）": "Interface language: 中文 (click for English)",
    "界面语言：English（点击切到中文）": "Interface language: English (click for 中文)",
    # ---------------------------------------------------------------- 播放模式
    "随机播放": "Shuffle",
    "顺序播放": "Sequential",
    "列表循环": "Repeat all",
    "单曲循环": "Repeat one",
    "单曲播放": "Play single",
    "播放模式：{label}（点击切换）": "Play mode: {label} (click to change)",
    "播放模式：{label}": "Play mode: {label}",
    # A/B 按钮上直接写"现在看的是哪种可视化"（不写状态栏）；提示只补一句
    # "点了会换成哪一种" —— 光看「A 波形」读不出点下去会变什么（T54）。
    "A 波形": "A Wave",
    "B 频谱": "B Spectrum",
    "点击切换到频谱": "Click to switch to spectrum",
    "点击切换到波形": "Click to switch to waveform",
    # ---------------------------------------------------------------- 菜单
    "文件": "File",
    "播放": "Playback",
    "帮助": "Help",
    "设置…": "Settings…",
    "重新扫描目录（音乐 + 图片）": "Rescan folders (music + photos)",
    "重新扫描全部目录：文件增减会同步；连不上的目录只提示、不会从清单里删掉":
        "Rescan every folder: added/removed files sync; unreachable folders are only "
        "reported and stay in the list",
    "快捷键一览（F1）": "Keyboard shortcuts (F1)",
    "这个程序认哪些键：一张表看全（F1）":
        "Every key this app responds to, on one page (F1)",
    "修复中文乱码标签…": "Fix garbled Chinese-tag metadata…",
    "扫描全部曲目，把声明成西文、实际是中文的 ID3 元数据标签真正写回文件（可预览、可回退）":
        "Scan every track and rewrite ID3 metadata tags that claim to be Latin-1 but really hold "
        "Chinese text (previewable, revertible)",
    "退出": "Quit",
    "切换播放模式": "Cycle play mode",
    "切换可视化 A/B": "Switch visualisation A/B",
    "关于 Symmix": "About Symmix",
    "播放 / 暂停（空格）": "Play / pause (Space)",
    # ---------------------------------------------------------------- 通用对话框
    "提示": "Notice",
    "没有曲目": "No tracks",
    "播放列表是空的，先添加音乐目录吧。": "The playlist is empty — add a music folder first.",
    "目录已被删除": "Folders removed",
    "播放出错了": "Playback error",
    "确定": "OK",
    "取消": "Cancel",
    "保存": "Save",
    # ---------------------------------------------------------------- 扫描 / 状态栏
    "上一次扫描还在进行中…": "The previous scan is still running…",
    "正在检查目录并重新扫描…": "Checking folders and rescanning…",
    "正在扫描音乐目录…": "Scanning music folders…",
    "正在扫描图片目录…": "Scanning photo folders…",
    "正在读取 {count} 首曲目的标签…": "Reading tags of {count} tracks…",
    "扫描出错：{error}": "Scan failed: {error}",
    # 配置写不进去（exe 放在 Program Files / 只读盘 / 磁盘满，T73）
    "设置没能保存到 {path}（{reason}）· 这台窗口里的改动不会被记住":
        "Settings could not be saved to {path} ({reason}) · changes are not remembered",
    "音乐 {count} 首": "{count} tracks",
    "图片 {count} 张": "{count} photos",
    "没有找到可播放的音乐": "No playable music found",
    "还没有添加目录：点右上角 ⚙ 打开设置": "No folders yet — open Settings (⚙) to add some",
    "目录都被取消勾选了，去设置里勾上要用的目录":
        "Every folder is unchecked — tick the ones you want in Settings",
    "已移除 {count} 个失效目录": "Removed {count} stale folders",
    "上次 {tracks} 首 / {images} 张": "Previously {tracks} tracks / {images} photos",
    "已跳过 {count} 个不支持的音频（{summary}）":
        "Skipped {count} unsupported audio files ({summary})",
    "已跳过 {count} 个不支持的图片": "Skipped {count} unsupported images",
    "「移动文件」的目标目录不可用，移动按钮已停用":
        "The “move file” target folder is unavailable — move buttons disabled",
    "上次播放的曲目已经不在了": "The previously played track is gone",
    # 启动即续播（T68）：有断点接断点，断点记不住就从这首开头放
    "已从上次播放的曲目开头继续播放：{title}":
        "Playing the last track from the start: {title}",
    "上次这首已经放到结尾，这次从头播放：{title}":
        "The last track had reached its end, so it starts over: {title}",
    "播放列表是空的：先添加音乐目录": "The playlist is empty — add a music folder first",
    "播放列表播放完毕": "End of the playlist",
    "当前曲目已从硬盘删除": "The current track was deleted from disk",
    # ---------------------------------------------------------------- 删除 / 移动提示（左半顶部的红字）
    "已移入系统回收站：{name}（需要时可以从回收站还原）\n{path}":
        "Moved to the Recycle Bin: {name} (restore it from the Recycle Bin if needed)\n{path}",
    "已从硬盘物理删除：{name}\n{path}": "Permanently deleted from disk: {name}\n{path}",
    "文件已经不在了，已从播放列表移除：{name}":
        "The file was already gone — removed from the playlist: {name}",
    "删除失败：{name}（{reason}）· 文件还在硬盘上":
        "Delete failed: {name} ({reason}) · the file is still on disk",
    "（已被移走，接着播放：{title}）":
        "(Removed; continuing with: {title})",
    "（已被移走，列表里没有下一首了）":
        "(Removed; nothing left to play)",
    "已从硬盘删除 {name} · 列表剩余 {left} 首":
        "Deleted {name} from disk · {left} tracks left",
    "已从硬盘删除 {name} · 播放列表已经空了": "Deleted {name} from disk · the playlist is empty",
    "已移入回收站 {name} · 列表剩余 {left} 首":
        "Moved {name} to the Recycle Bin · {left} tracks left",
    "已移入回收站 {name} · 播放列表已经空了":
        "Moved {name} to the Recycle Bin · the playlist is empty",
    "已从硬盘删除 {name} · 接着播放 {title}": "Deleted {name} from disk · now playing {title}",
    "已移入回收站 {name} · 接着播放 {title}":
        "Moved {name} to the Recycle Bin · now playing {title}",
    "已从硬盘删除 {name} · 后面没有曲目了，播放已停止":
        "Deleted {name} from disk · nothing left to play, playback stopped",
    "已移入回收站 {name} · 后面没有曲目了，播放已停止":
        "Moved {name} to the Recycle Bin · nothing left to play, playback stopped",
    # ---------------------------------------------------------------- 批量删除（右键多选）
    "删除所选 {count} 首…": "Delete {count} selected songs…",
    "删除所选歌曲": "Delete selected songs",
    "确定要删除所选的 {count} 首歌曲吗？\n文件会移入系统回收站（需要时可以从回收站还原）；只有回收站不可用时会从硬盘物理删除。":
        "Delete the {count} selected songs?\n"
        "They will be moved to the Recycle Bin (restore them from there if needed); "
        "they are permanently deleted only when the Recycle Bin is unavailable.",
    "已把所选的 {count} 首歌曲移入系统回收站（需要时可以从回收站还原）":
        "Moved the {count} selected songs to the Recycle Bin (restorable if needed)",
    "已从硬盘物理删除所选的 {count} 首歌曲":
        "Permanently deleted the {count} selected songs from disk",
    "已删除所选的 {count} 首歌曲（{trash} 首移入回收站，{physical} 首从硬盘物理删除）":
        "Deleted the {count} selected songs ({trash} moved to the Recycle Bin, "
        "{physical} permanently deleted from disk)",
    "{count} 个文件本来就不在了，已从播放列表移除":
        "{count} files were already gone and removed from the playlist",
    "{name}（{reason}）": "{name} ({reason})",
    "批量删除：{ok}；但有 {failed} 首没删成：{detail} · 没删成的文件还在硬盘上":
        "Bulk delete: {ok}; but {failed} could not be deleted: {detail} · "
        "the files that failed are still on disk",
    "删除失败：{detail} · 文件还在硬盘上":
        "Delete failed: {detail} · the files are still on disk",
    " · 接着播放 {title}": " · now playing {title}",
    " · 播放列表已经空了": " · the playlist is now empty",
    " · 后面没有曲目了，播放已停止": " · nothing left to play, playback stopped",
    # 状态栏句子的“动词 + 尾巴”组合（两种结局措辞必须分开，所以动词单独进词表）
    "已从硬盘删除": "Deleted from disk",
    "已移入回收站": "Moved to the Recycle Bin",
    "{verb} {name} · 列表剩余 {left} 首": "{verb}: {name} · {left} tracks left",
    "{verb} {name} · 播放列表已经空了": "{verb}: {name} · the playlist is empty",
    "{verb} {name} · 接着播放 {title}": "{verb}: {name} · now playing {title}",
    "{verb} {name} · 后面没有曲目了，播放已停止": "{verb}: {name} · nothing left to play, playback stopped",
    "移动失败：还没设置可用的目标目录（设置 → 音乐目录 → 移动文件）":
        "Move failed: no usable target folder (Settings → Music folders → Move file)",
    "正在载入 {name}，等它开始播放后再移动":
        "Still loading {name} — move it once playback starts",
    "移动失败：{name}（{error}）· 文件还在原处":
        "Move failed: {name} ({error}) · the file is still in place",
    "已移动到：{path}": "Moved to: {path}",
    "已移动 {name} · 目标目录还在音乐目录里，列表保留":
        "Moved {name} · the target folder is inside your music library, so the row is kept",
    "（已从播放列表移除，接着播放：{title}）":
        "\n(Removed from the playlist; continuing with: {title})",
    "（已从播放列表移除，列表里没有下一首了）":
        "\n(Removed from the playlist; nothing left to play)",
    "（目标目录不在音乐目录里，已从播放列表移除）":
        "\n(The target folder is outside the music library, so it was removed from the playlist)",
    "已移动：{name}\n{new_path}{extra}": "Moved: {name}\n{new_path}{extra}",
    "已移出 {name} · 已从列表移除，剩余 {left} 首":
        "Moved {name} out · removed from the playlist, {left} left",
    "已移出 {name} · 播放列表已经空了": "Moved {name} out · the playlist is empty",
    "已移出 {name} · 接着播放 {title}": "Moved {name} out · now playing {title}",
    "已移出 {name} · 后面没有曲目了，播放已停止":
        "Moved {name} out · nothing left to play, playback stopped",
    "已移入系统回收站图片：{name}（需要时可以从回收站还原）\n{path}":
        "Moved photo to the Recycle Bin: {name} (restorable)\n{path}",
    "已从硬盘物理删除图片：{name}\n{path}": "Permanently deleted photo: {name}\n{path}",
    "删除失败：{name}（{reason}）· 图片还在硬盘上":
        "Delete failed: {name} ({reason}) · the photo is still on disk",
    "图片已经不在了，已从图片墙移除：{name}":
        "The photo was already gone — removed from the wall: {name}",
    "图片已不在硬盘上 {name} · 图片墙还剩 {left} 张":
        "The photo was already gone: {name} · {left} photos left",
    "图片已不在硬盘上 {name} · 图片墙已经空了":
        "The photo was already gone: {name} · the wall is empty",
    "已从硬盘删除图片 {name} · 图片墙还剩 {left} 张":
        "Deleted photo {name} from disk · {left} photos left",
    "已从硬盘删除图片 {name} · 图片墙已经空了":
        "Deleted photo {name} from disk · the wall is empty",
    "已移入回收站图片 {name} · 图片墙还剩 {left} 张":
        "Moved photo {name} to the Recycle Bin · {left} photos left",
    "已移入回收站图片 {name} · 图片墙已经空了":
        "Moved photo {name} to the Recycle Bin · the wall is empty",
    # ---------------------------------------------------------------- 播放列表
    "播放列表": "Playlist",
    "播放列表（全部）": "Playlist (All)",
    "播放列表（收藏）": "Playlist (Favorites)",
    "{count} 首": "{count} tracks",
    "0 首": "0 tracks",
    "{count} 首 · {span}": "{count} tracks · {span}",
    "{hours} 小时 {minutes} 分": "{hours} h {minutes} min",
    "{minutes} 分": "{minutes} min",
    "搜索标题 / 艺术家 / 唱片集 / 流派 / 年份 / 路径…":
        "Search title / artist / album / genre / year / path…",
    "打开目录": "Open folder",
    "移动": "Move",
    "删除": "Delete",
    "点行尾「打开目录」在资源管理器里找到这一首　·　「删除」删掉这一首（进回收站，可还原）":
        "“Open folder” at the row end reveals that track in Explorer · "
        "“Delete” removes it (Recycle Bin, restorable)",
    "　·　「移动」移到 {target}": "  ·  “Move” moves it to {target}",
    # ---------------------------------------------------------------- 图片墙绘制
    "还没有图片\n\n在「设置 → 图片目录」里添加文件夹":
        "No photos yet\n\nAdd a folder in Settings → Photo folders",
    "图片已不在硬盘上\n\n目录可能被改名、移动或删除，按 F5 重新扫描":
        "The files are no longer on disk\n\n"
        "The folder may have been renamed, moved or deleted — press F5 to rescan",
    # 图片墙发现某张图已经不在硬盘上：右半提示条说一次（按目录去重，见 T50）
    "图片已经不在硬盘上了：{path}\n目录可能被改名、移动或删除，按 F5 重新扫描。":
        "The photos are no longer on disk: {path}\n"
        "The folder may have been renamed, moved or deleted — press F5 to rescan.",

    "图片加载失败": "Failed to load the photo",
    "随机显示全部 {count} 张": "Random order · all {count} photos",
    "随机显示收藏 {count} 张": "Random order · {count} favorite photos",
    "随机显示有备注 {count} 张": "Random order · {count} noted photos",
    "已暂停 · ": "Paused · ",
    "正在查看 {percent}% · {rest}": "Viewing {percent}% · {rest}",
    # ---------------------------------------------------------------- 设置：通用
    "Symmix 设置": "Symmix Settings",
    "音乐目录": "Music folders",
    "图片目录": "Photo folders",
    "播放与显示": "Playback and display",
    # ---------------------------------------------------------------- 设置：移动文件
    "移动文件": "Move file",
    "启用「移动文件」按钮（播放列表每行右侧出现「移动」按钮）":
        "Enable “Move file” (adds a “Move” button to each row)",
    "打开后：播放时点行尾的「移动」就能把这个文件移到下面指定的目录":
        "When on, click “Move” at the end of a row to move that file to the folder below",
    "目标目录": "Target folder",
    "开关打开时必须选一个目录，例如 D:\\Music\\收藏":
        "Required when the switch is on, e.g. D:\\Music\\Favourites",
    "选择目录…": "Choose folder…",
    "选择…": "Choose…",
    "选择「移动文件」的目标目录": "Choose the move target folder",
    "目标目录不可用": "Target folder unavailable",
    "还没选目录：选一个有效目录后才能保存。":
        "No folder yet: pick a valid folder before saving.",
    # ---------------------------------------------------------------- 设置：音频输出
    "音频输出": "Audio output",
    "刷新设备": "Refresh devices",
    "蓝牙音箱刚连上时，先在 Windows 里连接好，再点这里重新枚举":
        "Just connected a Bluetooth speaker? Pair it in Windows first, then refresh here",
    "跟随系统默认（推荐）": "Follow system default (recommended)",
    "{label}（当前未连接）": "{label} (not connected)",
    "没有枚举到可播放的设备（可能没装 sounddevice，或声卡驱动异常）。保存后会使用系统默认设备。":
        "No output devices found (sounddevice missing or a broken driver?). "
        "The system default is used after saving.",
    "固定使用：{label}。设备断开时会自动退回系统默认设备。":
        "Pinned to: {label}. Falls back to the system default when it disconnects.",
    "跟随系统默认：Windows 里换输出设备（比如接上蓝牙音箱）后，正在放的音乐会自动跟着切过去。"
    "如果列表里还没有蓝牙音箱，先在 Windows 里连接好，再点「刷新设备」。":
        "Follow the system default: switching output in Windows (e.g. plugging in a Bluetooth "
        "speaker) moves playback along automatically. If your speaker is missing, pair it in "
        "Windows first, then press Refresh devices.",
    # ---------------------------------------------------------------- 设置：目录编辑
    "添加目录…": "Add folder…",
    "移除所选": "Remove selected",
    "选择目录": "Choose folder",
    "确认合并": "Merge folders",
    "移除目录": "Remove folder",
    "确定要移除这个目录吗？\n{path}": "Remove this folder?\n{path}",
    "扫描结果": "Scan result",
    # 添加目录后的扫描统计：模板里的 {kind} 已经由调用方翻好（music / photo），
    # 英文一律写成 "{kind} files"，单数复数都不会别扭（T43）
    "可播放{kind} {count} 个。": "Playable {kind} files: {count}.",
    "可播放{kind} {count} 个；\n发现 {bad} 个不支持的文件（{exts}），已自动排除。":
        "Playable {kind} files: {count}.\n"
        "Skipped {bad} unsupported file(s): {exts}.",
    "该目录下没有可播放的{kind}。\n发现 {bad} 个不支持的文件（{exts}）。":
        "No playable {kind} files in this folder.\n"
        "Found {bad} unsupported file(s): {exts}.",
    "该目录下没有找到任何{kind}文件。": "No {kind} files found in this folder.",
    "(无扩展名)": "(no extension)",
    " 等 {n} 种": ", {n} types in total",
    "、": ", ",
    "支持格式（本机实际可解码）：{exts}\n其他格式的{kind}文件会被自动跳过，并在添加目录时给出提示。":
        "Supported formats (decodable on this machine): {exts}\nOther {kind} files are skipped "
        "automatically and reported when you add a folder.",
    "音乐": "music",
    "图片": "photo",
    "⚠ 有 {count} 个目录已经不存在，保存后会被自动移除。":
        "⚠ {count} folders no longer exist and will be removed when you save.",
    "⚠ {path}（目录不存在）": "⚠ {path} (folder missing)",
    # ---------------------------------------------------------------- 设置：图片 / 播放
    "切换间隔（1~60 秒）": "Interval (1–60 s)",
    " 秒": " s",
    "切换模式": "Transition",
    "图片显示": "Photo display",
    "适应窗口（完整显示整张图）": "Fit window (whole photo visible)",
    "填充窗口（铺满，多余裁切）": "Fill window (crop the overflow)",
    "「适应」完整显示整张图（两侧留深色底，不裁切）":
        "“Fit” shows the whole photo (dark bars, no cropping)",
    "对比波形条数（2~5）": "Compare waveform rows (2–5)",
    "只有打开「对比」时才有用：2 条＝正在播放 + 1 首待比较，5 条＝正在播放 + 4 首待比较。":
        "Only used when Compare is on: 2 rows show the current track plus 1 queued track, "
        "5 rows show it plus 4 queued tracks.",
    "播放模式": "Play mode",
    "可视化": "Visualisation",
    # 下拉框里"这就是默认值"那一项带后缀（T94，settings_dialog.DEFAULT_SUFFIX）
    "随机播放（默认）": "Shuffle (default)",
    # 左下角状态栏回执的停留时间（6~60 秒，**不再有 0 = 常驻**，T68）
    "状态栏提示停留时间（6~60 秒）": "Status message stays for (6–60 s)",
    "扫描结果 / 删除 / 移动这类回执到点自动收起；出错提示不受这个值影响":
        "Scan results, delete and move receipts clear themselves when the time is up. "
        "Error messages always stay.",
    "A · 实时波形（示波器）": "A · Live waveform (scope)",
    "B · 频谱柱（Winamp，默认）": "B · Spectrum bars (Winamp, default)",
    "提示：主界面底部的模式按钮可以随时切换 随机 / 顺序 / 列表循环 / 单曲循环 / 单曲播放；\n"
    "可视化右上角的小按钮可以在 A（波形）和 B（频谱）之间切换。":
        "Tip: the mode button at the bottom cycles Shuffle / Sequential / Repeat all / "
        "Repeat one / Play single;\nthe A/B button switches between waveform and spectrum.",
    "还没选好移动目录": "No move target yet",
    "请先选一个有效的目标目录，或者把「移动文件」开关关掉。":
        "Pick a valid target folder first, or turn the “move file” switch off.",
    "以下目录已经不存在（可能被删除、改名，或所在磁盘/网络位置暂时没连上），"
    "已自动从清单里移除：\n\n":
        "These folders no longer exist (deleted, renamed, or their drive/share is offline) and were "
        "removed from the list:\n\n",
    "如果只是磁盘没插好，重新连上后点「添加目录…」再加回来即可。":
        "If a drive was simply unplugged, reconnect it and add the folder back with “Add folder…”.",
    # ---------------------------------------------------------------- 图片切换动画
    # 19 项（随机 + 18 种真实切换；T95 补了 9 种、后补「上下翻页」，T143 删掉 Ken Burns 并补两种）。
    # 文案写"看起来是什么样"，不是写实现（`vblinds` 要写「竖向百叶」，不要写「竖向的百叶窗实现」）。
    "随机切换（默认）": "Random (default)",
    "淡入淡出": "Fade",
    "左右滑动": "Slide",
    "上下滑动": "Slide up",
    "推入推移": "Push",
    "缩放推近": "Zoom in",
    "缩放交叉": "Cross zoom",
    "圆形扩散": "Circle reveal",
    "旋转切入": "Spin in",
    "横向百叶": "Horizontal blinds",
    "竖向百叶": "Vertical blinds",
    "棋盘格": "Checkerboard",
    "对角擦除": "Diagonal wipe",
    "幕布": "Curtain",
    "闪白": "Flash",
    "翻页": "Flip",
    "上下翻页": "Vertical flip",
    "矩形展开": "Box reveal",
    "菱形展开": "Diamond reveal",
    # ---------------------------------------------------------------- 波形面板（viz）
    "正在播放：点波形可以跳到那个位置": "Playing now: click the waveform to seek",
    "读不出波形": "No waveform",
    # 同名冲突比对框（T104）：预览读不出来时画在空框里的那句话
    "读不出图片": "No preview",
    "计算中…": "Analysing…",
    "载入中…": "Loading…",
    "等待播放": "Waiting for playback",
    "A · 波形": "A · Waveform",
    "B · 频谱": "B · Spectrum",
    "点击或拖动波形可跳转到对应位置": "Click or drag the waveform to seek",
    "点击左侧列表开始播放": "Pick a track from the list to start",
    # ---------------------------------------------------------------- 关于 / 图片墙提示 / 目录清理
    "本地音乐播放器 + 动态图片墙": "a local music player with a live photo wall",
    "作者：Scott Yang": "Author: Scott Yang",
    "项目主页（有新版本时从这里下载）：": "Project page (download new versions here):",
    "没能打开浏览器：请手动访问 {url}":
        "Could not open a browser — please visit {url} manually",
    "打开系统回收站（删掉的音乐 / 图片都能在那里还原）":
        "Open the Recycle Bin (deleted music and photos can be restored there)",
    "打不开系统回收站：可以用资源管理器左侧的「回收站」":
        "Could not open the Recycle Bin — use the Recycle Bin entry in File Explorer",
    "许可：MIT License（可自由下载、使用、修改和再发布）":
        "License: MIT — free to download, use, modify and redistribute",
    "它能做什么": "What it does",
    "把散在各个文件夹里的音乐和图片汇总到一个窗口里，一起欣赏：左边听音乐，右边看图片。":
        "Gathers your music and photos into one window: music left, photos right.",
    "像个老式播放器那样播音乐：实时波形 / 频谱 + 整曲波形进度条（向 Winamp 致敬）。":
        "Plays music like a classic player: live waveform / spectrum plus a whole-track waveform "
        "seek bar (a tribute to Winamp).",
    "并排对比 2~5 条整曲静态波形：从起伏和响度上大致比一比两段音乐像不像"
    "（同一份录音的复制品会很接近；只是粗略参考，不是音频指纹）。":
        "Stacks 2–5 whole-track waveforms side by side to compare two tracks by shape and loudness "
        "(a copy of the same recording looks very close; a rough hint, not an audio fingerprint).",
    "听到 / 看到不想要的就地删掉：正在播放的音乐、正在显示的图片都能单独删除"
    "（送进系统回收站，随时可以还原），顺手清理磁盘空间。":
        "Delete what you don't want right where it is — the playing track or the photo on screen "
        "goes to the Recycle Bin (restorable), freeing disk space.",
    # 两个"不看说明就发现不了"的功能：移动文件 / 拖目录进来（T82）
    # 「连歌词和封面一起搬」这件事不写在这一句里：这一句只回答"这个按钮干什么"，
    # 附属文件是实现在 `mover.companion_files()` 里的细节（README 里另有说明）。
    "听到想收藏的可以搬走：勾上「移动文件」后，播放列表每行多一个「移动」按钮，"
    "一键把这一首搬到指定目录。":
        "Keep what's worth collecting: with “Move files” on, each playlist row gets a “Move” "
        "button that takes the track to your chosen folder.",
    "文件夹可以直接拖进窗口：拖到左半是音乐目录、右半是图片目录，"
    "先扫一遍再加进来，扫不出音乐的目录不会加。":
        "Drag folders straight into the window: the left half adds music folders, the right half "
        "photos; each is scanned before it joins the list.",
    # 收藏（T86）也算"不写出来就发现不了"的功能：两颗 ♥ 藏在行尾和图片墙底部，
    # 一颗在列表标题行、一颗在图片说明行右端（T92）。
    "喜欢的音乐和图片都能点一下 ♥ 收藏：音乐的心在播放列表每一行行尾，"
    "图片的心在图片墙底部；之后用标题行的「只听收藏」、"
    "图片说明行右端的「只看备注 / 只看收藏 / 显示全部」就只翻这些。":
        "Heart what you like: the ♥ at the end of a playlist row saves a track, the ♥ under the "
        "photo wall saves the photo — “Favorites only” shows just those.",
    # 自建歌单 / 图片备注（「关于」里两句话讲清入口与结果；详见 README 的功能一览）。
    "音乐可以自建歌单：选中曲目后右键加入已有歌单或新建歌单；"
    "搜索框右侧的「播放歌单 ▾」用来切换、新建和维护歌单。":
        "Build your own playlists: right-click selected tracks to add them to a playlist or create "
        "a new one; “Playlists ▾” switches and manages them.",
    "图片可以写文字备注：图片墙底部的「备注」能给当前照片写最多 500 字，"
    "显示在图片外的固定三行里；配合「只看备注」只看有备注的图片。":
        "Add text notes to photos: “Note” writes up to 500 characters shown outside the picture "
        "on three lines; “Notes only” filters to noted photos.",
    # 导出清单（T97）：**只说"本机的播放器"**，不许出现手机 —— 清单里存的是本机
    # 绝对路径（E:\Music\…），拷到手机上一首也放不出来，写上去就是误导。
    "收藏的歌曲能导出成曲目清单给别的播放器用：「文件」菜单 → "
    "「导出收藏的歌曲（M3U / M3U8）…」，双击就能用 Windows 媒体播放器 / "
    "VLC 打开。":
        "Favorite tracks can be exported as a track list for other players: File → “Export "
        "favorite tracks (M3U / M3U8)…”, then double-click it to open in Windows Media Player "
        "or VLC.",
    # 物化收藏（T111 之后补进「关于」）：它藏在「文件」菜单里，不说用户发现不了。
    # 英文里也别写 covers / lyrics —— 这一句只说明"拷贝"这件事。
    "收藏还能「物化」成普通文件：「文件」菜单 → 「物化收藏（拷贝到收藏目录）…」，"
    "把收藏的音乐和图片拷贝到你指定的两个目录里，源文件原地不动；"
    "同名文件不会被覆盖，内容不同就另存一份。":
        "File → “Materialise favorites…” copies favorited tracks and photos into two folders you "
        "pick; originals stay put, same-name files are never overwritten.",
    "歌词按固定顺序自动准备：先找歌曲旁的歌词文件、内嵌标签或参考目录，"
    "没有再自动在线检索 LRCLIB，仍没有才由本机程序识别生成；并支持中文简繁体转换。":
        "Lyrics are prepared automatically in a fixed order: a lyrics file beside the song, "
        "embedded tags or a reference folder first; otherwise LRCLIB is searched online once, "
        "and only then are lyrics recognised on this PC; Simplified ⇄ Traditional conversion is supported.",
    "对当前歌词不满意可点「重新生成」自行选择来源"
    "（「本地歌词 / 联网（LRCLIB）/ 本地生成」），本地有多份歌词时会先列出让你挑；"
    "联网只查 LRCLIB 公开 API，仅按歌名 / 艺术家 / 时长查找，不上传音频，并遵守"
    "其请求频率限制；获取到的歌词仅供个人学习与本地欣赏使用，不得用于商业用途。":
        "Not happy with the current lyrics? “Regenerate” lets you pick the source yourself "
        "(“local lyrics / online (LRCLIB) / generate on this PC”); multiple local copies are listed "
        "for you to choose. Online search only uses LRCLIB’s public API with title / artist / "
        "duration (never audio), is rate-limited, and must not be used commercially.",
    "解码：miniaudio / libsndfile　输出：PortAudio　界面：PySide6　图片：Qt / Pillow":
        "Decoding: miniaudio / libsndfile　Output: PortAudio　UI: PySide6　Photos: Qt / Pillow",
    "图片墙可用滚轮放大 1~8 倍、放大后左键拖动平移；「全屏」只看图片时音乐继续播放。":
        "Zoom the photo wall with the mouse wheel (1×–8×) and drag to pan while zoomed; fullscreen "
        "shows the photos while the music keeps playing.",
    "还可按需支持更多音频格式（m4a / aac / wma / ape）："
    "在设置 →「播放与显示」里打开并按需下载 FFmpeg，默认关闭。":
        "Optional extended audio formats (m4a / aac / wma / ape): enable in Settings → Playback & "
        "display; FFmpeg installs on demand, off by default.",
    "选中多首后右键可批量操作：加入歌单、并排对比波形、"
    "批量移动或删除、批量标记为纯音乐。":
        "Right-click a multi-track selection to batch-add to playlists, compare waveforms, move or "
        "delete, or mark as instrumental.",
    "快捷键：空格 播放/暂停，←→ 快退/快进 5 秒，Ctrl+←/→ 上/下一首":
        "Shortcuts: Space play/pause, ←→ seek ±5 s, Ctrl+←/→ previous/next track",
    "左键点一下＝立即换下一张（不停轮播）；暂停 / 继续用下面的按钮；"
    "删掉眼前这张用「删除图片」；转方向用「↺ 逆时针 / ↻ 顺时针」（只对当前这张生效）":
        "Left click = jump to the next photo (the slideshow keeps running); pause/resume with "
        "the buttons below; delete the current photo with “Delete photo”; turn it with "
        "“↺ Rotate left / ↻ Rotate right” (this photo only)",
    "设置里指定的目录": "the folder set in Settings",
    "音乐目录：\n": "Music folders:\n",
    "图片目录：\n": "Photo folders:\n",
    "以下目录已经不存在（可能被删除、改名，或所在磁盘/网络位置暂时没连上），"
    "已自动从设置里移除：\n\n":
        "These folders no longer exist (deleted, renamed, or their drive/share is offline) and "
        "were removed from Settings:\n\n",
    "如果只是磁盘没插好，重新连上后到「设置」里再加回来即可。":
        "If a drive was simply unplugged, reconnect it and add the folder back in Settings.",
    # 波形配色（预设色板的名字与设置项）
    # 预设名不标"（默认）"：默认值是「随机（默认）」那一项，18 个固定色都不是默认值（T83 / T95）。
    "护眼绿": "Calm green",
    "薄荷绿": "Mint",
    "青蓝": "Cyan blue",
    "湖蓝": "Lake blue",
    "雾蓝": "Misty blue",
    "靛蓝": "Indigo",
    "雾紫": "Soft violet",
    "藕紫": "Lilac",
    "品红": "Magenta",
    "藕粉": "Dusty pink",
    "玫瑰红": "Rose",
    "陶土": "Terracotta",
    "杏橙": "Apricot orange",
    "琥珀": "Amber",
    "浅黄": "Pale yellow",
    "橄榄绿": "Olive",
    "鼠尾草绿": "Sage",
    "素白": "Soft white",
    # 「随机」= 每隔一会儿从上面 18 个预设里换一个（T83）。三处配色现在都默认选它，
    # 所以下拉框里那一项写成「随机（默认）」并排在最前面。
    "随机": "Random",
    "随机（默认）": "Random (default)",
    "随机换色间隔（1~60 秒）": "Random colour interval (1–60 s)",
    "选了「随机」才生效：到点自动换一个预设，抽到哪个不记进配置":
        "Only applies to “Random”: a new preset is picked on schedule and not saved",
    "动态波形颜色": "Live waveform colour",
    "整曲波形颜色": "Track waveform colour",
    "界面强调色（播放键 / 音量条）": "Accent colour (play button / volume bar)",
    "动态 {wave} · 整曲 {bar}": "Live {wave} · track {bar}",
    "界面 {accent}": "Accent {accent}",
    # 界面主题（暗 / 亮）
    "界面主题": "Theme",
    "暗色（默认）": "Dark (default)",
    "亮色": "Light",
    "亮色适合白天或投屏；波形会自动加深，保证看得清":
        "Light is easier in daylight or on a projector; waveforms are darkened automatically to stay readable",
    # 标题栏那颗一键切换按钮（文字写"现在哪套"，勾上 = 现在就是亮色）
    "亮": "Light",
    "暗": "Dark",
    "界面主题：亮色（白底黑字）。点击切换到暗色":
        "Theme: light (dark text on white). Click to switch to dark",
    "界面主题：暗色。点击切换到亮色（白底黑字）":
        "Theme: dark. Click to switch to light (dark text on white)",
    "版本：v{version}": "Version: v{version}",
    "已在 Windows 11 / Windows Server 2019（均为 64 位）+ Python 3.12 上实测":
        "Tested on Windows 11 and Windows Server 2019 (both 64-bit) with Python 3.12",

    # ---------------------------------------------------------------- 长音频闸门
    # 整曲解码进内存，所以"能放多长"由内存决定（约 10.6 MB/分钟，44.1 kHz 立体声）
    "长音频 · {n} 分钟 · 约占 {mb} MB": "Long track · {n} min · ~{mb} MB in RAM",
    "这首歌 {dur} 分钟，超过单曲上限 {lim} 分钟（约占内存 {mb} MB），已跳到下一首；"
    "上限可在「设置 → 播放与显示」里调大":
        "This track is {dur} min long — over the {lim} min limit (~{mb} MB in RAM), so it was "
        "skipped; you can raise the limit in Settings → Playback and display.",
    " 分钟": " min",
    "单曲时长上限（60~600 分钟）": "Max track length (60–600 min)",
    "内存上限（256~4096 MB）": "RAM limit (256–4096 MB)",
    "两个上限取小者；达到上限的一半以上就在标题旁提示占用（只提示，照常播放），"
    "超过上限则不播放、自动跳下一首":
        "The stricter limit wins; at or past half of it a RAM hint appears next to the title "
        "(hint only, playback continues), past the limit the track is not played and skipped",
    # ---------------------------------------------------------------- 图片缓存 / 预解码
    "图片缓存张数（4~24 张）": "Cached photos (4–24)",
    "最多记住多少张已缩放好的图；每张约占 2~3 MB 内存":
        "How many scaled photos to keep; each one takes roughly 2–3 MB of RAM",
    "提前解码": "Pre-decode",
    "下一张": "Next photo",
    "下一张 + 上一张": "Next + previous",
    "每张显示好、静下来之后先把下一张（可选上一张）解码进缓存：按下按钮就是查表":
        "After a photo settles, decode the next (and optionally the previous) one into the cache, "
        "so pressing the buttons is just a lookup",
    "缓存越多翻页越顺，内存也越多；「提前解码」开着时翻页几乎无延迟":
        "More cached photos means smoother paging and more RAM; with pre-decoding, paging is "
        "almost instant",
    # ---------------------------------------------------------------- 拖目录进来
    "松手：加为音乐目录": "Drop to add as a music folder",
    "松手：加为图片目录": "Drop to add as a photo folder",
    "{n} 个已在清单里（跳过）": "{n} already in the list (skipped)",
    "{n} 个已被上级目录包含（跳过）": "{n} already covered by a parent folder (skipped)",
    # 整个磁盘（E:\）不当目录用：扫一整块盘既慢又没意义，两条路（拖放 / 添加）都拦（T67）
    "不支持整个磁盘：请拖它里面的某个文件夹":
        "Whole drive not supported — drop a folder inside it instead",
    "不支持整个磁盘：{paths}（请拖它里面的某个文件夹）":
        "Whole drive not supported: {paths} (drop a folder inside it instead)",
    "不支持直接添加整个磁盘：{paths}\n"
    "请选择里面的某个文件夹（例如它的「音乐」「图片」子目录）。":
        "Adding a whole drive is not supported: {paths}\n"
        "Pick a folder inside it instead (its “Music” / “Photos” subfolder, for example).",
    # 拖入即扫描：先在后台数一遍，空的目录不加，扫完用「扫描结果」对话框说清楚（T62）
    "正在检查 {n} 个{label}的内容…": "Checking what's inside {n} {label}(s)…",
    "上一次检查还在进行中，等它扫完再拖…":
        "The previous check is still running — drop it in after that finishes…",
    "已加入 {n} 个{label}（共 {count} 个{kind}），正在刷新…":
        "Added {n} {label}(s) ({count} {kind} in total), refreshing…",
    "这些目录里没有可播放的{kind}，一个都没加（清单没动）":
        "No playable {kind} in these folders, so nothing was added (the list is unchanged)",
    "扫描了 {total} 个目录：可以加入 {keep} 个，跳过 {skip} 个。":
        "Scanned {total} folder(s): {keep} can be added, {skip} skipped.",
    "{name}：可播放{kind} {count} 个": "{name}: {count} playable {kind} file(s)",
    "{name}：可播放{kind} {count} 个（另有 {bad} 个不支持的文件，已排除）":
        "{name}: {count} playable {kind} file(s) ({bad} unsupported file(s) excluded)",
    "{name}：没有可播放的{kind}（{bad} 个文件格式不支持），已跳过":
        "{name}: no playable {kind} ({bad} unsupported file(s)), skipped",
    "{name}：没有找到{kind}文件，已跳过": "{name}: no {kind} files found, skipped",
    "{name}：读不了这个目录，已跳过": "{name}: this folder could not be read, skipped",
    # 目录清单的批量勾选（目录一多，一个个点太烦）
    "全部勾选": "Check all",
    "全部取消": "Uncheck all",
    # ---------------------------------------------------------------- 空列表引导
    # 播放列表一条都没有时，直接在列表中央画一段话告诉用户下一步做什么。
    # 四种原因各说各的：没加目录 / 目录全没勾 / 扫过但没音乐 / 搜索没命中。
    "还没有音乐目录：把音乐文件夹拖到窗口左半边，或点右上角 ⚙ →「音乐目录」→「添加目录…」":
        "No music folder yet: drop a folder on the left half of the window, or click ⚙ → "
        "“Music folders” → “Add folder…”",
    "音乐目录都被取消勾选了：点右上角 ⚙ 把要用的目录勾上":
        "Every music folder is unchecked: click ⚙ and tick the ones you want",
    "这些音乐目录里还没扫到可播放的音乐（支持 {exts}）":
        "No playable music found in these folders yet (supports {exts})",
    "没有匹配的曲目：换个关键词，或点搜索框右边的 × 清空":
        "No matching track: try another keyword, or clear the search with ×",
    "把音乐文件夹拖到窗口左半边，或点右上角 ⚙ 添加音乐目录":
        "Drop a music folder on the left half of the window, or click ⚙ to add one",
    # ---------------------------------------------------------------- 目录连不上
    # 目录没了只报告、不替用户删清单（盘拔掉再插回来不该丢配置，T60）
    "目录连不上：{names}（清单已保留，连上后按 F5 重扫）":
        "Folder unreachable: {names} (it stays in the list — press F5 after reconnecting)",
    # 盘插回来：刚才在听的那首接着放（图片侧早就会自己回来，音乐侧也得一致，T67）
    "已接着上次的位置继续播放：{title}（{time}）":
        "Resumed where you left off: {title} ({time})",
    "⚠ 有 {count} 个目录现在连不上（已删除 / 改名 / 盘没插）：清单先保留，不要了可以选中后点「移除所选」。":
        "⚠ {count} folder(s) are unreachable right now (deleted, renamed, or their drive is "
        "unplugged). They stay in the list; select them and click “Remove selected” if you "
        "really don't want them.",
    # ---------------------------------------------------------------- 目录清单：勾选 / 移除（T64 / T137）
    "勾上的目录会参与扫描；「移除所选」移除的是列表里选中的目录"
    "（点选，按住 Ctrl / Shift 可多选，也可以拖动多选）。":
        "Ticked folders are scanned; “Remove selected” removes the folders selected in the "
        "list (click one, Ctrl / Shift + click or drag to select several).",
    "列表里还没有选中任何目录。\n先点一下要移除的目录"
    "（按住 Ctrl / Shift 可多选，也可以拖动多选），再点「移除所选」。":
        "No folder is selected in the list.\nClick the one you want to remove (hold Ctrl / "
        "Shift or drag to select several), then click “Remove selected”.",
    "确定要移除这 {count} 个目录吗？\n{paths}": "Remove these {count} folders?\n{paths}",
    "其中 {n} 个已在清单里，没有重复添加。":
        "{n} of them were already in the list and were not added twice.",
    # ---------------------------------------------------------------- 多选目录（T66）
    "选择目录（可按住 Ctrl / Shift 多选）":
        "Choose folders (hold Ctrl / Shift to pick several)",
    "选中的目录都已经在清单里了，没有可以添加的目录。":
        "All the folders you picked are already in the list — nothing to add.",
    "上一次扫描还没结束，稍等一下再试。": "The previous scan has not finished yet — try again shortly.",
    # ---------------------------------------------------------------- 音乐侧"东西不在了"
    "音乐目录现在连不上：插回盘 / 连上网络盘后按 F5 重扫":
        "The music folder is unreachable: plug the drive back in or reconnect the network "
        "share, then press F5 to rescan",
    "这些音乐目录里已经没有可播放的曲目了：按 F5 重扫或检查目录":
        "No playable track is left in these music folders: press F5 to rescan, or check the folders",
    "还没有添加音乐目录：把音乐文件夹拖到窗口左半边，或点右上角 ⚙ 添加":
        "No music folder yet: drop a music folder on the left half of the window, or click ⚙ to add one",
    "刚才那首已经不在了：在播放列表里点一首继续播放":
        "The track that was playing is gone: click one in the playlist to keep listening",
    # ---------------------------------------------------------------- 移动文件 · 同名附件
    # 中文用「、」分隔，英文换逗号；末尾的「等 N 个 / 还有 N 个」是给太长的清单收尾
    " 等 {count} 个": " and {count} more",
    "连同 {names} 一起搬走": "moved {names} along with it",
    "{names} 没搬（目标目录里已有同名文件），还留在原目录":
        "{names} stayed in the old folder (a file with the same name already exists in the "
        "target folder)",
    "已移动到：{path}{side}": "Moved to: {path}{side}",
    "已移动：{name}\n{new_path}{side}{extra}": "Moved: {name}\n{new_path}{side}{extra}",
    # ---------------------------------------------------------------- 恢复默认设置
    "恢复默认": "Reset to defaults",
    "把所有选项恢复为默认值；所有目录路径不受影响（点「保存」后生效）":
        "Restore every option to its default value; every folder path is left alone "
        "(applies when you click Save)",
    "恢复默认设置": "Reset to defaults",
    "把所有选项恢复为默认值？\n\n所有目录路径（音乐 / 图片清单、移动目录、收藏目录、歌词目录）不受影响。\n点「保存」后才会生效。":
        "Restore every option to its default value?\n\nEvery folder path (music / photo "
        "lists, move folder, favourites folders, lyrics folders) is left alone.\n"
        "Nothing changes until you click Save.",
    "已恢复为默认值 —— 点「保存」后生效；目录路径没动":
        "Defaults restored — click Save to apply; the folder paths were left alone",
    # ---------------------------------------------------------------- 快捷键一览（F1）
    "快捷键一览": "Keyboard shortcuts",
    "键盘能做的事": "What the keyboard can do",
    "空格": "Space",
    "← / →": "← / →",
    "Ctrl+← / Ctrl+→": "Ctrl+← / Ctrl+→",
    "播放 / 暂停": "Play / pause",
    "快退 / 快进 5 秒": "Seek back / forward 5 s",
    "上一首 / 下一首": "Previous / next track",
    "切换播放模式": "Switch play mode",
    "切换可视化 A / B": "Switch visualisation A / B",
    "重新扫描音乐 + 图片目录": "Rescan music + photo folders",
    "打开设置": "Open Settings",
    "打开这个快捷键一览": "Open this shortcut list",
    "退出全屏看图 / 取消当前焦点": "Leave full-screen photos / drop the current focus",
    "退出程序": "Quit",
    "图片墙的「上一张 / 下一张 / 旋转 / 删除图片」都用图片下面那排按钮，"
    "没有快捷键 —— 那些操作只看一眼按钮上的字就够，不必记两个地方。":
        "Paging, rotating and deleting photos all use the row of buttons under the photo — "
        "no shortcut keys there, because reading the button once is enough; there is no "
        "need to remember the same action twice.",
    "知道了": "Got it",
    # ---------------------------------------------------------------- 收藏（T86）
    # 两处「只……收藏」的说法要对得上（T87）：中文分别写「只听 / 只看」，
    # 英文**两边都是 Favorites only** —— 用户点名要的一致。
    # T140 修订：音乐侧拆成「只听收藏 / 播放全部」两颗固定按钮，图片侧拆成
    # 「只看备注 / 只看收藏 / 显示全部」三颗固定按钮，各自只管一件事、当前那颗亮底纹。
    "我的收藏": "My favorites",
    "只听收藏": "Favorites only",
    "只看收藏": "Favorites only",
    "播放全部": "Play all",
    "显示全部": "Show all",
    "点这里只播放收藏里的歌曲": "Click to play only favorite tracks",
    "点这里播放全部歌曲": "Click to play every track",
    "点这里只显示收藏的图片": "Click to show only favorite photos",
    "点这里显示全部图片": "Click to show all photos",
    "把这张图片加进收藏": "Add this photo to favorites",
    "已收藏：点一下把它移出收藏": "In favorites — click to remove it",
    "　·　点「♥」收藏 / 取消收藏": " — click ♥ to add or remove",
    "还没有收藏的歌曲：点列表行尾那颗「♥」把喜欢的收进来":
        "No favorites yet — click the ♥ at the end of a row to save a track",
    "还没有收藏的歌曲：一首先都没收藏，「收藏」视图里当然是空的":
        "No favorites yet — nothing has been saved, so this view is empty",
    "收藏没有保存成功（{error}）：这次点击只在本次运行里有效":
        "Could not save your favorites ({error}) — this click only lasts until you quit",
    "磁盘写入失败": "the disk write failed",
    "上次播放的曲目不在收藏里：点「播放全部」就能看到它":
        "The track you last played is not a favorite — click Play all to see it",
    # ---------------------------------------------------------------- 取消收藏正在播的那首（T94）
    # 列表里没有的歌不许继续放：一首不剩就停干净，还有别的就接着放下一首。
    "这首歌已经不在「我的收藏」里了：点「播放全部」回到完整列表，或者播放别的收藏":
        "This track is no longer a favorite — click Play all to go back to the full list, "
        "or play another favorite",
    "已取消收藏正在播放的这首歌：{name} 不在列表里了，播放已停止":
        "Removed the playing track from favorites: {name} is no longer in the list, playback stopped",
    "已取消收藏正在播放的这首歌：接着播放 {title}":
        "Removed the playing track from favorites — now playing {title}",
    "已取消收藏：{name} 已不在列表里，换成了 {title}":
        "Removed from favorites: {name} left the list, switched to {title}",
    "图片墙上没有正在显示的图片，没有可收藏的":
        "No photo is showing, so there is nothing to favorite",
    "还没有收藏的图片：点下面那颗 ♥ 把眼前这张加进来":
        "No favorite photos yet — click the ♥ below to add the one on screen",
    # ---------------------------------------------------------------- 图片备注（T140）
    "备注": "Note",
    "图片备注": "Photo note",
    "只看备注": "Notes only",
    "清除备注": "Clear note",
    "给这张图片写备注（最多 {limit} 字）：":
        "Write a note for this photo (up to {limit} characters):",
    "查看或修改这张图片的备注（最多 {limit} 字）":
        "View or edit this photo's note (up to {limit} characters)",
    "点这里只显示有文字备注的图片":
        "Click to show only photos with notes",
    "还没有备注的图片\n\n点「备注」给眼前这张写一条":
        "No noted photos yet\n\nClick “Note” to write one for the photo on screen",
    "还没有备注的图片：点「备注」给眼前这张写一条":
        "No noted photos yet — click “Note” to write one for the photo on screen",
    "图片墙上没有正在显示的图片，没有可写备注的":
        "No photo is showing, so there is no note to write",
    "备注没有保存成功（{error}）：这次修改只在本次运行里有效":
        "Could not save the note ({error}) — this change only lasts until you quit",
    "已保存这张图片的备注": "Saved the note for this photo",
    "已清除这张图片的备注": "Cleared the note for this photo",
    "还没有收藏的图片\n\n点下面那颗 ♥ 把眼前这张加进来":
        "No favorite photos yet\n\nClick the ♥ below to add the one on screen",
    "还没有收藏的歌曲：先在播放列表行尾点 ♥ 收藏，再来导出":
        "No favorite tracks yet — click ♥ at the end of a row first, then export",
    "导出收藏的歌曲（M3U / M3U8）…": "Export favorite tracks (M3U / M3U8)…",
    "把收藏的歌曲写成一份曲目清单（只含歌曲，不含图片）："
    ".m3u 给 Windows 媒体播放器，.m3u8 给 VLC / foobar2000 / iTunes":
        "Write your favorite tracks to a track list (tracks only, no photos): "
        ".m3u for Windows Media Player, .m3u8 for VLC / foobar2000 / iTunes",
    "导出收藏的歌曲": "Export favorite tracks",
    "M3U 播放清单（Windows 媒体播放器）(*.m3u)": "M3U playlist (Windows Media Player) (*.m3u)",
    "M3U8 播放清单（UTF-8 无 BOM，VLC / foobar2000 / iTunes）(*.m3u8)":
        "M3U8 playlist (UTF-8 without BOM, VLC / foobar2000 / iTunes) (*.m3u8)",
    "导出失败：{error}": "Export failed: {error}",
    "已导出 {count} 首收藏到：{path}": "Exported {count} favorites to: {path}",
    # ---------------------------------------------------------------- 物化收藏（T99）
    # 「物化」= 把收藏的歌曲 / 图片**拷一份**到用户自己挑的两个目录（原文件不动）。
    # 文案分两半：设置页里的说明（静态，走 localize()）与回执（`trf()` 现拼）。
    "物化收藏（拷贝到收藏目录）…": "Materialize favorites (copy to favorite folders)…",
    "把收藏的歌曲 / 图片再拷贝一份到「设置 → 收藏目录」里指定的两个目录："
    "原文件不动，目标目录里已有同名文件不会被覆盖":
        "Copy your favorite tracks / photos into the two folders set under "
        "Settings → Favorite folders: originals stay untouched and files with the "
        "same name in the target are never overwritten",
    "收藏目录": "Favorite folders",
    "收藏音乐目录": "Favorite music folder",
    "收藏图片目录": "Favorite photo folder",
    "选择收藏音乐目录": "Choose the favorite music folder",
    "选择收藏图片目录": "Choose the favorite photo folder",
    "选择目录…": "Choose folder…",
    "点右边「选择目录…」挑一个文件夹": "Click “Choose folder…” on the right to pick one",
    "「物化收藏」= 把收藏的歌曲 / 图片再拷贝一份到下面这两个目录里："
    "原文件一个字节都不动，所以删错了、拷坏了都不会伤到源头。":
        "“Materialize favorites” copies your favorite tracks / photos into the two "
        "folders below: the originals are never touched, so a bad copy can never "
        "damage your library.",
    "配了哪个目录就物化哪一类：只配了收藏音乐目录就只拷收藏的歌曲，"
    "图片一张都不动；没配的那一类不物化。":
        "Whichever folder is set decides what gets copied: with only the favorite music "
        "folder set, just your favorite tracks are copied and no photo is touched — "
        "the other kind is left alone.",
    "已经物化过的文件再点一次不会重复拷贝。":
        "Files that were already copied are not copied a second time.",
    "物化只是再放一份副本：源文件、收藏清单都不动。这两个目录只是导出目的地，"
    "不会自动加入上面的音乐 / 图片目录；想在播放列表和图片墙里看到，"
    "请到对应目录页自己添加。":
        "Materializing only drops a second copy: the originals and the favorites list "
        "stay as they are. These folders are export destinations only — they are not "
        "added to the music / photo folders above automatically. If you want to see "
        "the copies in the playlist or on the photo wall, add the folder yourself "
        "on the matching folder page.",
    "目录还不存在不要紧：第一次物化时会自动建出来。":
        "The folders do not have to exist yet — they are created on the first run.",
    "⚠ {label}：请填完整的绝对路径（例如 D:\\Music\\收藏）":
        "⚠ {label}: enter a full absolute path (for example D:\\Music\\Favorites)",
    "⚠ {label}：这个路径被一个文件占用了，请换一个文件夹":
        "⚠ {label}: a file already uses that path — please pick another folder",
    "⚠ {label}：没有写入权限，换一个能写的位置":
        "⚠ {label}: no write permission — pick a folder you can write to",
    "收藏目录不可用": "Favorite folder is not usable",
    "请换成完整的绝对路径（例如 D:\\Music\\收藏），或者先留空。":
        "Use a full absolute path (for example D:\\Music\\Favorites), or leave it empty.",
    "还没有配{label}：点右上角 ⚙ →「收藏目录」挑一个文件夹":
        "{label} is not set yet — click ⚙ in the top right corner → Favorite folders "
        "and pick one",
    "{label}不是完整路径：去设置 →「收藏目录」重新选一次":
        "{label} is not a full path — pick it again under Settings → Favorite folders",
    "{label}被一个文件占用了：去设置 →「收藏目录」换一个":
        "{label} is taken by a file — choose another one under Settings → Favorite folders",
    "{label}没有写入权限：去设置 →「收藏目录」换一个能写的位置":
        "{label} is not writable — pick a writable location under Settings → Favorite folders",
    "{label}不可用：{error}": "{label} is not usable: {error}",
    "上一次拷贝还没结束，等它跑完再点…":
        "The previous copy is still running — please wait for it to finish",
    # 「一个收藏目录都没配」时的当面提示 + 一键跳设置（T100）
    "还没有配置收藏目录": "No favorite folder is set up yet",
    "「物化收藏」要先有一个自己挑的目录放副本，可现在一个都还没配。":
        "“Materialize favorites” needs a folder of your own to put the copies in, "
        "and neither folder is set up yet.",
    "点「去设置」会直接打开 设置 →「收藏目录」：挑一个文件夹（可以还不存在），"
    "保存后这次物化会接着做，不用再点一次菜单。":
        "Click “Open settings” to jump straight to Settings → Favorite folders: pick a "
        "folder (it does not have to exist yet). After you save, this copy job continues "
        "on its own — there is no need to pick the menu item again.",
    "去设置…": "Open settings…",

    "还没有收藏的歌曲或图片：先在播放列表行尾 / 图片墙底部点 ♥ 收藏，再来物化":
        "No favorites yet — click ♥ at the end of a playlist row / at the bottom of the "
        "photo wall first, then materialize",
    "正在把收藏拷贝到收藏目录…": "Copying favorites into the favorite folders…",
    "收藏歌曲": "favorite tracks",
    "收藏图片": "favorite photos",
    "{label}拷贝失败：{error}": "{label}: copy failed: {error}",
    "{label}一个都没拷成：{target}": "None of the {label} could be copied: {target}",
    "{label}都还在收藏目录里（{n} 个，没有重复拷贝）：{target}":
        "All {n} {label} are already in the favorite folder (nothing copied twice): {target}",
    "{label}的源文件都不在硬盘上了（{n} 个）：{target}":
        "The source files of the {label} are gone from disk ({n}): {target}",
    "已拷贝 {n} 首{label}到：{target}": "Copied {n} {label} to: {target}",
    "已拷贝 {n} 张{label}到：{target}": "Copied {n} {label} to: {target}",
    "含 {n} 个歌词 / 封面": "including {n} lyrics / cover files",
    "{n} 个同名文件另存了一份":
        "{n} files with a matching name were saved under a new name instead of being overwritten",
    "{n} 个已经在收藏目录里": "{n} already in the favorite folder",
    "{n} 个源文件不在硬盘上了": "{n} source files are gone from disk",
    "{n} 个拷不进去": "{n} could not be copied",
    "拷贝出错：{error}": "Copy failed: {error}",
    "（这次拷贝提前停了：已经拷好的文件都留着）":
        " (the copy stopped early — files already copied are kept)",
    "{count} 首歌曲没有拷：{problem}": "{count} tracks were not copied: {problem}",
    "{count} 张图片没有拷：{problem}": "{count} photos were not copied: {problem}",
    # 收藏还在白名单里，但它所在的目录已经被取消勾选 / 移除（T108）：
    # 屏幕上已经看不到这些收藏了，物化也就不拷它们。句子要说清"怎么让它们回来"。
    "{count} 首收藏的歌曲不在当前的音乐目录里，这次没有拷（把那些目录加回清单再物化就行）":
        "{count} favorite tracks are outside the current music folders, so they were not "
        "copied — add those folders back and materialize again",
    "{count} 张收藏的图片不在当前的图片目录里，这次没有拷（把那些目录加回清单再物化就行）":
        "{count} favorite photos are outside the current photo folders, so they were not "
        "copied — add those folders back and materialize again",

    # ---------------------------------------------------------------- 同名冲突比对（T104）
    # 物化时收藏目录里已有同名、内容却不同：左边是这次要拷进去的，右边是现有的，
    # 用户逐个选「覆盖」还是「两个都留着」。
    "正在检查收藏目录里有没有同名文件…":
        "Checking the favorite folders for files with the same name…",
    "同名文件：覆盖还是都留着": "Same file name: overwrite or keep both",
    "有 {n} 个同名文件跟收藏目录里的内容不一样":
        "{n} files have the same name as something in the favorite folder but different content",
    "左边是这次要拷进去的，右边是收藏目录里现有的。"
    "「覆盖」= 用左边替换右边；「不覆盖」= 右边不动、左边改个名再放进去，"
    "两个都留着。":
        "The left side is what would be copied in now; the right side is what is already in "
        "the favorite folder. “Overwrite” replaces the right one with the left one; "
        "“Keep both” leaves the right one untouched and saves the left one under a new name.",
    "这次要拷进去的": "COPIED IN NOW",
    "收藏目录里现有的": "ALREADY IN THE FOLDER",
    "文件大小": "Size",
    "修改日期": "Modified",
    "时长": "Length",
    "分辨率": "Resolution",
    "动图帧数": "Frames (animated)",
    "读不出来": "(cannot read)",
    "{n} 帧": "{n} frames",
    "覆盖": "Overwrite",
    "不覆盖（两个都留着）": "Keep both",
    "用左边这份替换收藏目录里右边那份":
        "Replace the file already in the favorite folder with the left one",
    "右边那份不动，这份改名为 {name} 再放进去":
        "The right one stays as it is; this one is saved as {name}",
    "全部覆盖": "Overwrite all",
    "剩下的都用左边这份替换右边那份":
        "Overwrite every remaining file with the left-hand version",
    "全部不覆盖（都留着）": "Keep all",
    "剩下的都改个名再放进去，收藏目录里的一份都不动":
        "Save every remaining file under a new name; nothing in the favorite folder is touched",
    "取消这次物化": "Cancel this copy",
    "一个文件都不拷，收藏目录保持原样":
        "Nothing is copied; the favorite folder stays exactly as it is",
    "还有 {n} 个待决定": "{n} still to decide",
    "已取消这次物化：收藏目录里的文件一个都没动":
        "Canceled this copy: nothing in the favorite folders was touched",
    "{n} 个同名文件按你的选择覆盖了原来那份":
        "{n} files with a matching name were overwritten with the new version, as you chose",
    # ------------------------------------------------ 收藏内部的同名（T107，第一轮）
    "收藏里有同名文件": "Duplicate names in your favorites",
    "收藏里有 {n} 组同名文件": "{n} groups of files share a name in your favorites",
    "收藏目录是一个平铺的文件夹：名字一样的两份文件放进去，只能有一份用原名，"
    "其余的会变成 名字 (2)、名字 (3)…。所以先把这些名字定下来。":
        "The favorite folder is a single flat folder, so only one copy can keep the original "
        "name — the others become name (2), name (3)…. Decide those names first.",
    "{n} 份文件都叫这个名字": "{n} files all carry this name",
    "用这一份": "Use this one",
    "✓ 用这一份": "✓ Using this one",
    "这一份保持原来的文件名，其余的按下面的选择处理":
        "This one keeps the original file name; the rest follow the choice below",
    "剩下的都按「都保留」": "Keep all the rest",
    "剩下的每一组都让第一份用原名，其余拷成 名字 (2)…，收藏里一个都不少":
        "For every remaining group the first file keeps the original name and the rest are "
        "saved as name (2)…; nothing leaves your favorites",
    "保留这一份，其余取消收藏": "Keep only this one",
    "其余那几份从收藏里去掉（硬盘上的文件不动，只是不再收藏），也不拷进收藏目录":
        "The other copies leave your favorites (the files on disk stay where they are) and "
        "are not copied in",
    "这一份用原名，其余都留着": "Keep this name, keep all",
    "这一份保持原名，其余拷过去时改名为 名字 (2)…，收藏里一个都不少":
        "This one keeps the original name; the others are saved as name (2)… and stay in "
        "your favorites",
    "一个文件都不拷，收藏清单也保持原样":
        "Nothing is copied and the favorites list stays exactly as it is",
    "第 {index} 组 / 共 {total} 组（还有 {left} 组待决定）":
        "Group {index} of {total} ({left} still to decide)",
    "正在检查收藏里有没有同名文件…": "Checking your favorites for duplicate names…",
    "已取消这次物化：收藏和收藏目录里的文件一个都没动":
        "Canceled this copy: neither your favorites nor the favorite folders were touched",
    "没有要拷的文件了：同名的都按「只留一份」处理完了":
        "Nothing left to copy: every duplicate was resolved with “keep only this one”",
    "已从收藏里去掉 {n} 个同名文件（硬盘上的文件都还在原处）":
        "Removed {n} duplicate files from your favorites (the files on disk are untouched)",
    # ------------------------------------------------ 目录移出清单时的收藏（T109）
    "{count} 首歌": "{count} tracks",
    "{count} 张图": "{count} photos",
    "其中 {count} 首已经收藏：移出后它们会暂时不显示（收藏记录保留，点「保存」时还可以选择一起取消）。":
        "{count} of them are already in your favorites: they will stop being shown "
        "(the favorites themselves are kept — you can still drop them when you click Save).",
    "其中 {count} 张已经收藏：移出后它们会暂时不显示（收藏记录保留，点「保存」时还可以选择一起取消）。":
        "{count} of them are already in your favorites: they will stop being shown "
        "(the favorites themselves are kept — you can still drop them when you click Save).",
    "这些收藏怎么办": "What about these favorites?",
    "{dirs} 个目录这次不参与扫描了：其中 {body} 已经收藏。":
        "{dirs} folders will no longer be scanned: {body} in them are in your favorites.",
    "「移出目录，收藏留着」（默认）：收藏记录不动，把目录加回清单它们就回来；物化也不会拷它们。":
        "“Remove the folder, keep the favorites” (default): the favorites stay as they are, "
        "they come back as soon as you add the folder again, and “copy favorites” skips them.",
    "「移出并取消这些收藏」：现在就从收藏里去掉，硬盘上的文件都还在原处。":
        "“Remove the folders and drop these favorites”: they leave your favorites right away; "
        "the files on disk stay exactly where they are.",
    "移出目录，收藏留着": "Remove the folder, keep the favorites",
    "移出并取消这 {count} 条收藏": "Remove the folders and drop these {count} favorites",
    "取消这次保存": "Cancel this save",
    "{dirs} 个目录已移出清单：其中 {body} 收藏暂时不显示（收藏记录保留，把目录加回清单就回来）":
        "{dirs} folders left the list: {body} in them are hidden for now "
        "(the favorites are kept — add the folders back and they return)",
    "已从收藏里去掉 {body}（硬盘上的文件都还在原处）":
        "Removed {body} from your favorites (the files on disk are untouched)",
    "收藏清单写不进去：{error}（硬盘上的文件都还在，这次的收藏改动没能保存）":
        "Could not save the favorites list: {error} (the files on disk are fine, "
        "but this favorites change was not saved)",

    # ---------------------------------------------------------------- 歌词（T113）
    "歌词": "Lyrics",
    "开启歌词功能": "Turn on lyrics",
    "打开后显示歌词面板：歌曲旁边有同名 .lrc / .srt / .txt 或内嵌歌词就直接收录；"
    "没有的按设定等待后本机识别，到 100% 后一次性显示。需要在线歌词时，"
    "请在歌词卡片点「重新生成」并手动选择「在线查找歌词（LRCLIB）」。":
        "When on, the lyrics panel is shown. A matching .lrc / .srt / .txt next to the song "
        "(or embedded lyrics) is collected directly; otherwise on-PC recognition starts after "
        "the configured wait and shows the result all at once at 100%. For online lyrics, "
        "click “Regenerate” on the lyrics card and explicitly choose “Look up lyrics online "
        "(LRCLIB)”.",
    "（已收录 {n} 首歌词 · {m} 首判定为纯音乐）":
        "({n} lyrics collected · {m} marked instrumental)",
    "中文简繁设置只影响本程序本机解析生成的中文歌词；旁挂 .lrc、内嵌标签、"
    "参考目录和联网歌词按原文显示，不会被改写。单首需要转换时，点歌词卡片上的"
    "「繁简体转换」（保存为手改副本，原版保留）。":
        "The Chinese script setting only affects Chinese lyrics generated by local analysis "
        "on this PC; sidecar .lrc files, embedded tags, reference-folder lyrics and online "
        "lyrics keep their original text and are never rewritten. To convert one song, click "
        "“Convert script” on the lyrics card (saved as a hand-edited copy; the original is kept).",
    "语言说明：本机识别以中文、英文实测为主；日文、韩文等其他语言由模型自行判断，"
    "尚未逐一验证。":
        "Language note: local recognition has mainly been tested with Chinese and English; "
        "other languages such as Japanese and Korean are detected by the model itself and "
        "have not been individually verified.",
    "歌词目录": "Lyrics folder",
    "留空 = 程序目录下 data/lyrics": "Leave empty for data/lyrics under the program folder",
    "选择歌词存放目录": "Choose where lyrics are stored",
    "歌词只写进这个目录；音乐 / 图片目录始终保持只读。"
    "歌曲旁边有同名 .lrc / .srt / .txt，或者音频里带内嵌歌词，都会自动收录一份。":
        "Lyrics are only ever written into this folder; your music and photo folders "
        "stay read-only. A matching .lrc / .srt / .txt next to the song, or lyrics "
        "embedded in the audio file, is picked up automatically.",
    "暂无歌词": "No lyrics yet",
    "此歌曲为没有填词的纯音乐，请您欣赏。":
        "This song is an instrumental with no lyrics. Enjoy.",
    "重新生成歌词（当前歌曲）": "Regenerate lyrics (current song)",

    # -------------------------------------------- 歌词字形 / 时间偏移（T119 / T120）
    "歌词字形": "Script",
    "不转换（按歌词原文）": "No conversion (keep source text)",
    "不转换": "No conversion",
    "统一成简体": "Always simplified",
    "统一成繁体": "Always traditional",
    "简体中文": "Simplified Chinese",
    "繁体中文": "Traditional Chinese",
    "保持原样": "Keep as recognized",
    "已把 {n} 份本机生成的歌词换成「{script}」":
        "Converted {n} lyrics generated on this PC to {script}",
    # -------------------------------------------- 本机生成字形范围 / 单首手转（T135）
    "程序本地解析的中文简繁设置":
        "Script for locally generated lyrics",
    "简体中文（默认）": "Simplified (default)",
    # -------------------------------------------- 歌词面板动作 / 编辑窗口（T120）
    "重新生成": "Regenerate",
    "编辑歌词": "Edit lyrics",
    "繁简体转换": "Convert Chinese",
    "这是纯音乐": "This is instrumental",
    "没有正在播放的歌曲：先点一首，再转换简繁":
        "Nothing is playing: pick a song first, then convert its script",
    "先在「设置 → 歌词」里打开「开启歌词功能」，才能转换歌词":
        "Turn on \"Enable lyrics\" in Settings → Lyrics first, then convert lyrics",
    "这首歌的歌词正在识别中：等完成后再转换简繁":
        "This song's lyrics are still being recognized: wait until it finishes before converting",
    "这首歌还没有歌词：先等识别完成，再转换简繁":
        "This song has no lyrics yet: wait for recognition to finish before converting",
    "这份歌词包含日文假名或韩文，自动繁简转换会跳过它":
        "These lyrics contain Japanese kana or Korean Hangul; automatic script conversion skips them",
    "这份歌词里没有中文，不需要转换":
        "These lyrics contain no Chinese; no conversion is needed",
    "无法判断这份歌词该转简体还是繁体（简繁特征一样多），没有转换":
        "Cannot tell whether to convert to simplified or traditional Chinese "
        "(equal simplified/traditional markers); nothing was changed",
    "已转换为{script}并保存为手改副本（原版保留）：{name}":
        "Converted to {script} and saved as a hand-edited copy (original kept): {name}",
    "标记为纯音乐（当前歌曲）": "Mark as instrumental (current song)",
    "这首是纯音乐 / 没有人唱：立刻停止识别、标成纯音乐，以后不再自动分析"
    "（标错了可在下面一条撤销）":
        "This song is instrumental / has no vocals: stop recognizing it now, mark it as "
        "instrumental and never analyze it automatically again (undo with the next item)",
    "没有正在播放的歌曲：先点一首，再标记为纯音乐":
        "Nothing is playing: pick a song first, then mark it as instrumental",
    "这首歌已经标记为纯音乐了（可在「文件」菜单撤销）":
        "This song is already marked as instrumental (clear it from the File menu)",
    "这首歌已经标记为纯音乐了": "This song is already marked as instrumental",
    "已标记为纯音乐，不再识别": "Marked as instrumental; it will not be analyzed",
    "没有改成「纯音乐」标记": "Could not mark this song as instrumental",
    "已标记为纯音乐，不再识别（可在「文件」菜单撤销）":
        "Marked as instrumental; it will not be recognized (clear it from the File menu to undo)",
    # -------------------------------------------- 右键批量标记为纯音乐
    "将所选 {count} 首标记为纯音乐…": "Mark {count} selected songs as instrumental…",
    "将所选歌曲标记为纯音乐": "Mark selected songs as instrumental",
    "确定要把所选的 {count} 首歌曲标记为纯音乐吗？\n"
    "这些歌曲已有的程序歌词文件（包括手动改过的副本）会被删除，以后也不再自动识别；"
    "音乐文件本身和音乐目录里旁边的 .lrc 不会动。如果标错了，可以逐首在歌词卡片上点"
    "「重新生成」或用「编辑歌词」改回来。":
        "Mark the {count} selected songs as instrumental?\n"
        "Their existing program lyric files (including hand-edited copies) will be deleted, "
        "and they will no longer be analyzed automatically. The audio files themselves and "
        "any .lrc files next to them in the music folders are not touched. If you change your "
        "mind, use “Regenerate” or “Edit lyrics” on that song's lyrics card to bring them back.",
    "其中 {skipped} 首已经标记为纯音乐，会自动跳过。":
        "{skipped} of them are already marked as instrumental and will be skipped.",
    "所选的歌曲都已经标记为纯音乐了":
        "All selected songs are already marked as instrumental",
    "已将所选的 {count} 首歌曲标记为纯音乐":
        "Marked the {count} selected songs as instrumental",
    "已将 {count} 首歌曲标记为纯音乐（另有 {skipped} 首原来就是，已跳过）":
        "Marked {count} songs as instrumental ({skipped} were already marked and skipped)",
    "{seconds} 秒": "{seconds} s",
    "{minutes} 分钟": "{minutes} min",
    "已用 {elapsed} · 预计还需约 {remaining}":
        "Elapsed {elapsed} · about {remaining} left",
    "已用 {elapsed} · 估算中": "Elapsed {elapsed} · estimating",
    "已用 {elapsed}": "Elapsed {elapsed}",
    "还剩约 {remaining}": "about {remaining} left",
    " · 剩约 {remaining}": " · about {remaining} left",
    "左边的时间点只供查看；改右边一列，保存后立即生效（只改本程序的歌词副本）。":
        "The time column is read-only. Edit the right column; changes take effect when you "
        "save (only this program's copy of the lyrics is changed).",
    "时间点（只读）": "Time (read-only)",
    "歌词内容": "Lyric text",
    "加一行": "Add row",
    "删除选中行": "Delete selected rows",
    "第 {row} 行的时间格式不对：写成 03:25.40 这样（分钟:秒.百分秒）":
        "Row {row} has an invalid time: write it like 03:25.40 (minutes:seconds.fraction)",
    "这份歌词你手改过：重新生成不会覆盖它（要重做请用「编辑歌词」）":
        "You edited these lyrics by hand, so regenerating will not overwrite them "
        "(use \"Edit lyrics\" if you want to redo them)",
    "没有正在播放的歌曲：先点一首，再编辑歌词":
        "Nothing is playing: start a song first, then edit its lyrics",
    "先在「设置 → 歌词」里打开「开启歌词功能」，才能编辑歌词":
        "Turn on \"Enable lyrics\" under Settings → Lyrics before editing lyrics",
    "已保存你修改的歌词（{n} 行）：{name}":
        "Saved your {n} lyric lines: {name}",
    "已重新收集到这首歌自带的歌词（{n} 行）：旁边 .lrc / 内嵌标签优先，没有重新识别":
        "Collected the lyrics bundled with this song ({n} lines): a matching .lrc or "
        "embedded lyrics win, so no recognition was run",
    "正在本机识别这首歌的歌词…（完成到 100% 后一次性显示）":
        "Recognizing the lyrics on this PC… (shown all at once when it reaches 100%)",
    "这首歌还没有歌词：本机会在后台自动识别一份（离线运行，音频不会上传；识别完成后再显示）":
        "No lyrics yet: they will be recognized on this PC in the background "
        "(offline; the audio never leaves this machine; shown when recognition is done)",
    "正在切到「{title}」的歌词识别…":
        "Switching to recognizing the lyrics of \"{title}\"…",
    "正在重新生成「{title}」的歌词：几分钟，全部在本机离线运行":
        "Regenerating the lyrics of \"{title}\": a few minutes, entirely offline on this PC",
    "没有正在播放的歌曲：先点一首，再生成歌词":
        "Nothing is playing: pick a song first, then generate its lyrics",
    "先在「设置 → 歌词」里打开「开启歌词功能」，才能生成歌词":
        "Turn on lyrics in Settings → Lyrics before generating lyrics",
    "识别组件还没装好：正在自动下载（约 {mb} MB，只下一次），装好之后重新点一次":
        "The recognition components are not ready yet: downloading them automatically "
        "(~{mb} MB, one time only). Click again once they are installed",

    # ------------------------------------------- 歌词本机识别 / 组件下载（T114 / T115 / T116）
    "本机识别组件：已安装（whisper.cpp {ver} + {model}，约 {mb} MB）。"
    "程序在 {exe}，模型在 {models}。纯 CPU 运行：一首 4 分钟的歌约 1~2 分钟，"
    "内存峰值约 2.3 GB；音频不会上传。":
        "Recognition components: installed (whisper.cpp {ver} + {model}, ~{mb} MB). "
        "The program is in {exe}, the model in {models}. It runs on the CPU alone: a "
        "four-minute song takes about 1–2 minutes with a peak of roughly 2.3 GB of "
        "memory; audio is never uploaded.",
    "识别组件": "recognition runtime",
    "识别模型": "recognition model",
    "本机识别组件：不完整（缺 {what}），打开「开启歌词功能」时会自动补齐"
    "（合计约 {mb} MB：whisper.cpp {ver} + {model}，装在 {exe}）。":
        "Recognition components: incomplete (missing the {what}). Turning lyrics on fills "
        "them in automatically (~{mb} MB in total: whisper.cpp {ver} + {model}, installed "
        "in {exe}).",
    "本机识别组件：还没下载。打开「开启歌词功能」时会自动下载（约 {mb} MB，只下一次："
    "whisper.cpp {ver} + {model}，装在 {exe} 与 {models}），"
    "之后完全在本机运行、纯 CPU 识别，音频不会上传。":
        "Recognition components: not downloaded yet. Turning lyrics on downloads them "
        "automatically (~{mb} MB, one time only: whisper.cpp {ver} + {model}, into {exe} "
        "and {models}). Everything then runs on this PC on the CPU alone, and audio is "
        "never uploaded.",
    "撤销「纯音乐」标记（当前歌曲）": "Clear the \"instrumental\" mark (current song)",
    "没有正在播放的歌曲：先点一首，再撤销标记":
        "Nothing is playing: pick a song first, then clear the mark",
    "正在识别这首歌的歌词，请稍等…": "Recognizing this song's lyrics, please wait…",
    "正在下载识别组件（约 {mb} MB，只下一次）…":
        "Downloading the recognition components (~{mb} MB, one time only)…",
    "正在下载{what}：{done} / {total} MB": "Downloading the {what}: {done} / {total} MB",
    "识别组件没下载成功：{error}（联网之后把「开启歌词功能」关掉再打开一次，就会重新下载）":
        "The recognition components could not be downloaded: {error} (once you are online, "
        "turn lyrics off and on again to retry the download)",
    "识别组件已装好（约 {mb} MB）：以后可以离线识别，音频不会上传":
        "The recognition components are installed (~{mb} MB): lyrics can now be recognized "
        "offline and audio is never uploaded",
    "正在本机识别「{title}」的歌词…（可以一边听一边等）":
        "Recognizing the lyrics of \"{title}\" on this PC… (you can keep listening)",
    "正在本机识别歌词：{percent}%（{title}）": "Recognizing lyrics on this PC: {percent}% ({title})",
    "当前歌曲": "current song",
    "这首歌的歌词没能生成：{error}（第 {n} 次尝试）":
        "Could not create lyrics for this song: {error} (attempt {n})",
    "没能从这首歌里听出歌词（第 {n} 次尝试，可以换一首词清楚的再试）":
        "No lyrics could be heard in this song (attempt {n}; try a song with clearer words)",
    "歌词没能写进歌词目录（检查那个目录的写权限 / 磁盘空间）":
        "The lyrics could not be written into the lyrics folder "
        "(check its write permission and the free disk space)",
    "已生成 {n} 行歌词（本机识别，可能不准，可以自己改）：{name}":
        "Created {n} lines of lyrics (recognized on this PC, may be inaccurate and can be "
        "edited by hand): {name}",
    "这首歌的歌词你改过，所以没有改成「纯音乐」标记":
        "You edited this song's lyrics, so it was not marked as instrumental",
    "没听出人声，已标记为纯音乐：以后不再重复识别":
        "No vocals were detected, so it is marked as instrumental and will not be "
        "recognized again",
    "没听出人声，已标记为纯音乐：以后不再重复识别（可在「文件」菜单里撤销）":
        "No vocals were detected, so it is marked as instrumental and will not be "
        "recognized again (File → clear the mark to undo)",
    "这首歌没有「纯音乐」标记": "This song has no \"instrumental\" mark",
    "已撤销「纯音乐」标记：下次识别会重新分析这首歌":
        "The \"instrumental\" mark is cleared: this song will be analyzed again next time",
    "正在下载识别组件（约 {mb} MB，只下一次）：装好之后会自动识别这首歌":
        "Downloading the recognition components (~{mb} MB, one time only): this song will be "
        "recognized as soon as they are ready",
    "识别组件还没装好：开关打开时会自动下载（约 {mb} MB，只下一次）":
        "The recognition components are not ready yet: turning lyrics on downloads them "
        "automatically (~{mb} MB, one time only)",
    "正在本机识别这首歌的歌词…（边听边等就行）":
        "Recognizing this song's lyrics on this PC… (just keep listening)",
    "这首歌还没有歌词：本机会在后台自动识别一份（离线运行，音频不会上传）":
        "No lyrics for this song yet: they are recognized on this PC in the background "
        "(offline, audio is never uploaded)",
    "识别组件还没装好（{error}）：正在自动补下，装好之后会重新识别这首歌":
        "The recognition components are not ready ({error}): filling them in automatically, "
        "and this song will be recognized afterwards",
    "未知原因": "unknown reason",
    # -------------------------------------------- 歌词链路 T121（并行 / 禁用 / 英文识别）
    "并行识别进程（1~5）": "Parallel recognition processes (1~5)",
    "同时最多识别几首（默认 2）：切歌后未完成的那首会在后台继续识别；每路约 2.3 GB 内存，机器内存不大就设 1（新歌排队等前面做完）。":
        "How many songs may be recognized at once (default 2): a song that was still "
        "being recognized keeps running in the background after you switch tracks; "
        "each run peaks at about 2.3 GB of RAM, so pick 1 on small machines "
        "(new songs wait in line until the current one finishes).",
    "排队等待本机识别歌词…（前面的识别完成后会自动开始，可以继续干别的）":
        "Waiting in line for on-PC lyric recognition… (it starts automatically when an "
        "earlier run finishes; you can keep doing other things)",
    "排队等待本机识别歌词…（前面还有 {ahead} 首，前面的识别完成后会自动开始，可以继续干别的）":
        "Waiting in line for on-PC lyric recognition… ({ahead} songs ahead; it starts "
        "automatically when an earlier run finishes; you can keep doing other things)",
    "{title} {percent}%": "{title} {percent}%",
    "歌词识别进行中：{count} 首（{items}）":
        "Lyric recognition in progress: {count} song(s) ({items})",
    " · 排队 {count} 首": " · {count} queued",
    "正在重新开始「{title}」的歌词识别…":
        "Restarting lyric recognition for \"{title}\"…",
    "这首歌的歌词正在识别中：等完成后再重新生成":
        "This song's lyrics are still being recognized: wait until it finishes before regenerating",
    "这首歌的歌词正在识别中：等完成后再编辑":
        "This song's lyrics are still being recognized: wait until it finishes before editing",
    "这首歌还没有歌词：先等识别完成，再编辑歌词":
        "This song has no lyrics yet: wait for recognition to finish before editing",
    "这首歌已被认定为纯音乐：不能编辑歌词（想再找一遍请点「重新生成」）":
        "This song has been marked as instrumental: lyrics cannot be edited "
        "(click \"Regenerate\" to search again)",

    # -------------------------------------------- 参考歌词目录 / 手改副本（T121 续）
    "程序生成的歌词目录（可选）": "Generated lyrics folder (optional)",
    "用户指定的参考歌词目录（可选）": "Your reference lyrics folder (optional)",
    "留空 = 不查找参考歌词": "Leave empty to skip reference lyrics",
    "选择参考歌词目录": "Choose the reference lyrics folder",
    "程序生成的歌词只写进上面那个目录；音乐 / 图片目录始终保持只读。"
    "歌曲旁边有同名 .lrc / .srt / .txt，或者音频里带内嵌歌词，都会自动收录一份。"
    "下面的参考歌词目录只读：程序按歌名 / 文件名去里面找 .lrc / .srt / .txt（含子目录）。":
        "Generated lyrics are only written into the folder above; your music and photo "
        "folders stay read-only. A matching .lrc / .srt / .txt next to the song, or lyrics "
        "embedded in the audio file, is collected automatically. The reference folder "
        "below is read-only: the program looks there by song / file name for "
        ".lrc / .srt / .txt files (including subfolders).",
    "左边的时间点只供查看；改右边一列，保存后另存为副本并立即生效（原歌词保留，可点「恢复原来歌词」回去）。"
    "整首歌词偏早 / 偏晚时，可用下面的时间按钮只给这首歌整体挪动时间轴。":
        "The time column is read-only. Edit the right column; saving writes a copy that "
        "takes effect immediately (the original is kept — click \"Restore original lyrics\" "
        "to go back). If the whole song's lyrics are early or late, use the time buttons "
        "below to shift only this song's timeline.",
    "整首时间偏移（只影响这首歌）：": "Whole-song time shift (this song only):",
    "提前 1 秒": "Early 1s",
    "提前 0.5 秒": "Early 0.5s",
    "提前 0.1 秒": "Early 0.1s",
    "推后 0.1 秒": "Later 0.1s",
    "推后 0.5 秒": "Later 0.5s",
    "推后 1 秒": "Later 1s",
    "重置时间": "Reset times",
    "当前偏移：{value} 秒": "Current shift: {value} s",
    "纯文本歌词没有时间轴可调": "Plain-text lyrics have no timeline to adjust",
    "恢复原来歌词": "Restore original lyrics",
    "来源：你修改的副本（原歌词已保留，可点「恢复原来歌词」回去）":
        "Source: your edited copy (the original is kept; use \"Restore original lyrics\" to go back)",
    "来源：你修改的副本（改自 {origin}；原歌词已保留，可点「恢复原来歌词」回去）":
        "Source: your edited copy (edited from {origin}; the original is kept, use "
        "\"Restore original lyrics\" to go back)",
    "来源：{origin}": "Source: {origin}",
    "歌曲旁边的歌词文件：{path}": "lyrics file next to the song: {path}",
    "参考歌词目录：{path}": "reference lyrics folder: {path}",
    "歌曲内嵌歌词：{path}": "lyrics embedded in the song: {path}",
    "程序本机识别生成（whisper.cpp）：{name}":
        "recognized on this PC (whisper.cpp): {name}",
    "导入的歌词：{path}": "imported lyrics: {path}",
    "联网歌词（{provider}）· {timing}": "online lyrics ({provider}) · {timing}",
    # T163：第二轮（别名 / 参照文本）采用的来源说明。
    "联网歌词（{provider}）· {timing} · {note}":
        "online lyrics ({provider}) · {timing} · {note}",
    "歌手名写法不同（{artist}）": "artist name spelled differently ({artist})",
    # T165：本机没有歌手标签，按歌名 + 时长匹配采用。
    "本机没有歌手标签，按歌名与时长匹配采用（在线歌手：{artist}）":
        "no artist tag on this PC; adopted by matching title and duration (online artist: {artist})",
    "本机没有歌手标签，按歌名与时长匹配采用":
        "no artist tag on this PC; adopted by matching title and duration",
    "歌词文本与本机可用的同歌手版本一致 {pct}%":
        "lyric text matches a version by this artist available on this PC ({pct}%)",
    "候选专辑信息相互印证（{album}）":
        "corroborated by the candidate's album info ({album})",
    # T166：联网结果明确写着纯音乐（This track is instrumental）。
    "联网歌词（{provider}）写着这首歌是纯音乐，已标记为纯音乐：以后不再重复识别":
        "online lyrics ({provider}) say this track is instrumental; marked as instrumental "
        "so it will not be analyzed again",
    # T175：源站声明纯音乐后，本机抽样复核听到了人声（《示例歌名辛》同名别版误判）。
    "联网说这首歌是纯音乐，但本机抽样听到了人声：继续本机识别歌词…":
        "Online lyrics say this track is instrumental, but the local sample check heard "
        "singing: continuing on-device recognition…",
    "来源：歌曲旁边的歌词文件：{path}": "Source: lyrics file next to the song: {path}",
    "来源：参考歌词目录：{path}": "Source: reference lyrics folder: {path}",
    "来源：歌曲内嵌歌词：{path}": "Source: lyrics embedded in the song: {path}",
    "来源：程序本机识别生成（whisper.cpp）：{name}":
        "Source: recognized on this PC (whisper.cpp): {name}",
    "来源：导入的歌词：{path}": "Source: imported lyrics: {path}",
    "已复用歌曲旁边的歌词：{name}（不需要重新分析；不满意可点「重新生成」再选）":
        "Reused the lyrics next to the song: {name} (no need to analyze again; click "
        "\"Regenerate\" to choose another source if you are not satisfied)",
    "已复用参考歌词目录里的：{name}（不需要重新分析；不满意可点「重新生成」再选）":
        "Reused the lyrics from your reference folder: {name} (no need to analyze again; "
        "click \"Regenerate\" to choose another source if you are not satisfied)",
    "已复用歌曲自带的歌词（内嵌）：{name}（不需要重新分析；不满意可点「重新生成」再选）":
        "Reused the lyrics embedded in the song: {name} (no need to analyze again; click "
        "\"Regenerate\" to choose another source if you are not satisfied)",
    "重新生成歌词": "Regenerate lyrics",
    "请选择这次使用哪一份歌词：": "Choose which lyrics to use this time:",
    "歌曲自带或有现成歌词时不需要重新分析；原歌词会保留，改过的版本另存副本。":
        "Lyrics bundled with the song or found in a folder do not need to be analyzed "
        "again; the original is kept and edited versions are saved as a copy.",
    "确认后会先清空程序里这首歌的旧歌词（包括你手改过的副本），再按所选来源重建；"
    "音乐目录里的文件不会动。":
        "Once confirmed, the old lyrics for this song in the program (including your "
        "hand-edited copy) are cleared first and then rebuilt from the chosen source; "
        "files in your music folders are never touched.",
    "正在联网查找歌词…（只发歌名 / 艺术家 / 时长，找到后自动显示）":
        "Looking up lyrics online… (only title / artist / duration are sent; shown once found)",
    "正在重新生成这首歌的歌词：完成后会自动显示新结果（不会沿用旧歌词）":
        "Regenerating this song's lyrics: the new result will show once finished "
        "(old lyrics will not be reused)",
    "这次选中的现成歌词已经读不到了：当前歌词没有变化":
        "The chosen existing lyrics can no longer be read: the current lyrics were not changed",
    "使用歌曲旁边的歌词：{name}": "Use the lyrics next to the song: {name}",
    "使用歌曲里内嵌的歌词": "Use the lyrics embedded in the song",
    "使用参考歌词目录里的：{name}": "Use the lyrics in the reference folder: {name}",
    "让程序重新分析（本机识别，几分钟）":
        "Let the program analyze it again (on-PC recognition, a few minutes)",
    "已取消重新生成：当前歌词没有变化":
        "Regeneration cancelled: the current lyrics were not changed",
    "已重新收集到参考歌词目录里的歌词（{n} 行）：{name}，没有重新识别":
        "Collected the lyrics from the reference folder ({n} lines): {name}; no recognition was run",
    "参考歌词目录里有 {n} 份同名候选，无法确认哪一份对应这首歌："
    "这次没有自动采用（不会随便挑一份）；可以整理参考目录，或点「重新生成」选择其他来源":
        "The reference lyrics folder has {n} candidates with the same name, so it is "
        "unclear which one belongs to this song: none was used automatically (no random pick). "
        "Tidy the reference folder, or click \"Regenerate\" to choose another source",
    "参考歌词目录里有 {n} 份同名候选，无法确认哪一份对应这首歌：这次没有自动采用"
    "（不会随便挑一份）；稍后仍会自动识别这首歌，也可以点「重新生成」选择其他来源":
        "The reference lyrics folder has {n} candidates with the same name, so it is "
        "unclear which one belongs to this song: none was used automatically (no random pick). "
        "On-PC recognition will still run later, or click \"Regenerate\" to choose another source",
    "这首歌词没有可恢复的原版（可能原文件已经不在硬盘上了）":
        "There is no original version to restore for this song (the original file may be gone)",
    "已恢复原来的歌词（手改副本还留在歌词目录里）":
        "Restored the original lyrics (the edited copy is still in the lyrics folder)",

    # -------------------------------------------- 歌词状态图例 / 开唱后再自动识别
    "外部": "External",
    "本机": "On-PC",
    "手改": "Edited",
    "纯音乐": "Instr.",
    "失败": "Failed",
    "识别中": "Recognizing",
    "排队": "Queued",
    "自动识别等待（10~30 秒）": "Wait before auto-recognizing (10–30 s)",
    "没歌词的歌不会切过去就立刻识别：按实际播放时间累计满这个秒数才开始"
    "（暂停冻结、切歌或停止重新计时）。已经有歌词、纯音乐、失败到上限的歌不用等；"
    "手动点「重新生成」立即开始。":
        "Songs without lyrics are not recognized the moment you switch to them: "
        "recognition starts only after this many seconds of actual playback "
        "(paused time does not count; switching tracks or stopping restarts the wait). "
        "Songs that already have lyrics, are marked instrumental, or have reached the "
        "attempt limit skip the wait; clicking \"Regenerate\" starts immediately.",
    "播放列表行尾歌词状态图标的含义：文档 = 外部歌词（旁边 .lrc / 参考目录 / 内嵌）；"
    "竖条波形 = 程序本机识别生成；文档+铅笔 = 你手改过的副本；"
    "音符加斜杠 = 纯音乐；圆圈感叹号 = 识别失败；开口圆环 = 正在识别；沙漏 = 排队等待。":
        "What the lyric-status icons at the end of each playlist row mean: a document = "
        "external lyrics (a matching .lrc / reference folder / embedded); vertical bars = "
        "recognized on this PC; a document with a pencil = your hand-edited copy; a note "
        "with a slash = instrumental; a circled exclamation mark = recognition failed; "
        "an open ring = recognizing; an hourglass = waiting in line.",
    "这首歌还没有歌词：再播放 {seconds} 秒后会自动开始本机识别"
    "（离线运行，音频不会上传；识别完成后再显示）":
        "No lyrics for this song yet: on-PC recognition starts after {seconds} more "
        "seconds of playback (offline; the audio is never uploaded; shown when "
        "recognition is done)",

    # -------------------------------------------- 歌词识别设备（CPU / GPU，T126）
    "歌词识别设备": "Lyrics recognition device",
    "CPU（默认）": "CPU (default)",
    "GPU（CUDA，约 10 倍速）": "GPU (CUDA, ~10× faster)",
    "GPU（{name}）": "GPU ({name})",
    "NVIDIA GPU": "NVIDIA GPU",
    "当前使用 GPU（{name}）：处理歌词通常比 CPU 快约 10 倍；"
    "如果系统因安全策略等原因无法使用 GPU，将自动切换为 CPU 完成。":
        "Currently using the GPU ({name}): lyric recognition is usually about 10× faster "
        "than the CPU; if the system cannot use the GPU for security-policy or other "
        "reasons, the program automatically switches to the CPU.",
    "检测到 {name}：可选择「GPU」加快歌词分析（通常比 CPU 快约 10 倍；"
    "首次会下载约 423 MB 的 GPU 运行时）；"
    "如果系统因安全策略等原因无法使用 GPU，将自动切换为 CPU 完成。":
        "Detected {name}: choose \"GPU\" to speed up lyric analysis (usually about 10× "
        "faster than the CPU; the first use downloads a ~423 MB GPU runtime); if the "
        "system cannot use the GPU for security-policy or other reasons, the program "
        "automatically switches to the CPU.",
    "未知": "Unknown",
    "{physical} 核 / {logical} 线程": "{physical} cores / {logical} threads",
    "内存 {gb} GB": "{gb} GB RAM",
    "显存约 {gb} GB": "~{gb} GB VRAM",
    "驱动 {driver}": "driver {driver}",
    "支持 CUDA 加速": "CUDA acceleration available",
    "CPU：{name}": "CPU: {name}",
    "CPU：{name}（{detail}）": "CPU: {name} ({detail})",
    "GPU：{name}（{detail}）": "GPU: {name} ({detail})",
    "GPU：未检测到可用的 NVIDIA 显卡（将使用 CPU 识别）":
        "GPU: no usable NVIDIA graphics card detected (lyrics will use the CPU)",
    "其他显示适配器：{names}": "Other display adapters: {names}",
    "当前使用 GPU 识别（CUDA）：处理歌词通常比 CPU 快约 10 倍；"
    "如果显卡驱动不可用，程序会自动改用 CPU 完成。":
        "Currently using the GPU (CUDA): lyric recognition is usually about 10× faster "
        "than on the CPU; if the graphics driver is unavailable, the program falls back "
        "to the CPU automatically.",
    "检测到可用的 NVIDIA GPU：可选择「GPU」加快歌词分析"
    "（通常比 CPU 快约 10 倍；首次会下载约 423 MB 的 GPU 运行时）。":
        "A usable NVIDIA GPU was detected: choose \"GPU\" to speed up lyric analysis "
        "(usually about 10× faster than the CPU; the first use downloads a ~423 MB GPU "
        "runtime).",
    "未检测到支持 CUDA 的 NVIDIA GPU：将使用 CPU 识别"
    "（一首 4 分钟的歌约 1~2 分钟）。":
        "No CUDA-capable NVIDIA GPU was detected: lyrics will use the CPU "
        "(a four-minute song takes about 1–2 minutes).",
    "GPU 识别运行时": "GPU recognition runtime",
    "本机识别组件：已安装（GPU 加速 · whisper.cpp {ver} + {model}，约 {mb} MB）。"
    "程序在 {exe}，模型在 {models}。GPU 处理歌词通常比 CPU 快约 10 倍，"
    "内存峰值仍约 2.3 GB；音频不会上传。":
        "Recognition components: installed (GPU accelerated · whisper.cpp {ver} + {model}, "
        "~{mb} MB). The program is in {exe}, the model in {models}. GPU lyric recognition "
        "is usually about 10× faster than the CPU, while the peak memory is still about "
        "2.3 GB; audio is never uploaded.",
    "本机识别组件：还没下载。打开「开启歌词功能」时会自动下载（约 {mb} MB，只下一次："
    "whisper.cpp {ver} + GPU 运行时 + {model}，装在 {exe} 与 {models}），"
    "之后完全在本机运行、GPU 加速，音频不会上传。":
        "Recognition components: not downloaded yet. Turning lyrics on downloads them "
        "automatically (~{mb} MB, one time only: whisper.cpp {ver} + GPU runtime + "
        "{model}, into {exe} and {models}). Everything then runs on this PC with GPU "
        "acceleration, and audio is never uploaded.",
    "系统暂时无法使用 GPU 识别（CUDA 运行时被系统安全策略拦截或显卡不可用）："
    "已自动改用 CPU 完成这首歌，并把识别设备切换为 CPU。":
        "The system currently cannot use GPU recognition (the CUDA runtime was blocked "
        "by a security policy or the graphics card is unavailable): this song was "
        "processed on the CPU, and the recognition device was switched to CPU.",

    # -------------------------------------------- 联网歌词（v17 / v24 手动 LRCLIB）
    "在线歌词源": "Online lyric source",
    "已按本机识别校准偏移 {offset} 秒":
        "timing calibrated by on-PC recognition (offset {offset} s)",
    "时间轴按本机识别锚点重建": "timing rebuilt from on-PC recognition anchors",
    "时间轴按本机识别范围铺开": "timing spread across the on-PC recognition range",
    "纯文本（无时间轴）": "plain text (no timing)",
    "沿用在线时间轴": "online timing kept",
    "正在联网查找「{title}」的歌词（只发歌名 / 艺术家 / 时长）…":
        "Looking up lyrics online for \"{title}\" (only title / artist / duration are sent)…",
    "联网找到歌词（{provider}），正在用本机识别时间轴校准…":
        "Found lyrics online ({provider}); calibrating timing with on-PC recognition…",
    "已采用联网歌词（{provider}，{n} 行，{timing}）：{name}":
        "Used online lyrics ({provider}, {n} lines, {timing}): {name}",
    "已采用联网歌词（{provider}，{n} 行，{timing}）：{name}；{note}":
        "Used online lyrics ({provider}, {n} lines, {timing}): {name}; {note}",
    "来源：联网歌词（{provider}）· {timing}":
        "Source: online lyrics ({provider}) · {timing}",
    "联网查找歌词（只发歌名 / 艺术家 / 时长）":
        "Look up lyrics online (only title / artist / duration are sent)",
    "没有可用的联网歌词源：请点「联网源…」添加，或先在设置里打开联网开关":
        "No online lyric sources are available: click \"Online sources…\" to add one, "
        "or turn on the online switch in Settings first",
    "这首歌还没有歌词：到点会自动本机识别（离线运行，音频不会上传；识别完成后再显示）；"
    "想现在就查在线歌词，点「重新生成」选择「在线查找歌词（LRCLIB）」（手动触发，只发歌名 / 艺术家 / 时长）":
        "No lyrics for this song yet: on-PC recognition starts after the wait (offline; audio "
        "is never uploaded; the result appears when done). To look up online lyrics now, click "
        "“Regenerate” and choose “Look up lyrics online (LRCLIB)” (manual; sends only title / "
        "artist / duration).",
    # ---------------------------------------------------------------- 歌词设置页（T152）
    "在线歌词源（程序内置，手动触发）：{names}":
        "Online lyric source (built in, manual trigger): {names}",
    "在线歌词只查 LRCLIB 的公开 HTTPS API：仅在用户手动选择「在线查找歌词（LRCLIB）」时"
    "发出请求，仅按歌名 / 艺术家 / 时长查找，不上传音频；客户端会限制请求频率并在 "
    "429 / 503 时按 Retry-After 退避。获取到的歌词仅供个人学习与本地欣赏使用，"
    "不得用于商业用途。":
        "Online lyrics query only LRCLIB's public HTTPS API: requests are sent only when the "
        "user explicitly chooses “Look up lyrics online (LRCLIB)”, carrying just title / artist / "
        "duration and never audio; the client rate-limits requests and backs off according to "
        "Retry-After on 429 / 503. Fetched lyrics are for personal study and local listening "
        "only and must not be used commercially.",
    "；公开站点歌词，仅供个人学习，不得商用":
        "; lyrics from a public site — personal study only, not for commercial use",
    "在线查找歌词（LRCLIB 公开 API，只发歌名 / 艺术家 / 时长）":
        "Look up lyrics online (LRCLIB public API; sends only title / artist / duration)",
    "联网查找歌词没有启动：请确认这首歌有歌名信息，或稍后再试":
        "Online lyric lookup did not start: check that this song has a title, or try again later",
    # -------------------------------------------- 联网候选提示 / 并发上限 / 对照表写失败（T131）
    "联网找到纯文本歌词（{provider}），正在用本机识别时间轴校准…":
        "Found plain-text lyrics online ({provider}); calibrating timing with on-PC recognition…",
    "联网查找排队中「{title}」…（同时最多 {n} 首，前面的查完会自动开始）":
        "Waiting in line for online lyric lookup for \"{title}\"… (at most {n} at once; "
        "it starts automatically when an earlier lookup finishes)",
    "同时联网查找歌曲数（1~5）": "Concurrent online lyric searches (1–5)",
    "同时最多联网查几首（默认 2）：联网只查 LRCLIB 公开 API、只在手动选择时发出，"
    "每次请求之间会自动间隔约 0.75 秒；遇到 429 / 503 会按 Retry-After 退避重试。"
    "不要把这个数调大 —— 公共 API 的频率限制要由客户端自己守。":
        "How many songs may be looked up online at once (default 2): online lookup queries only "
        "LRCLIB's public API and runs only when chosen manually; requests are spaced about 0.75 s "
        "apart, and 429 / 503 responses back off according to Retry-After. Keep this low — "
        "the client itself must respect the public API's rate limits.",
    "歌词文件已写好，但歌词对照表 index.json 没能保存：{reason}"
    "（重启后可能认不出这份歌词；检查歌词目录的写权限 / 磁盘空间）":
        "The lyrics file was written, but the lyrics index (index.json) could not be saved: "
        "{reason} (this lyrics may not be recognized after a restart; check the write "
        "permission and free space of the lyrics folder)",
    # -------------------------------------------- 歌词设置页文案（T154 自动获取流程）
    "打开后显示歌词面板：先找本地歌词（内嵌 → 歌曲旁边同名 .lrc / .srt / .txt → 参考目录），"
    "有多份会先让你选并记住；本地没有时，按设定等待后自动联网查 LRCLIB，"
    "再没有才本机识别（到 100% 后一次性显示）。也可以在歌词卡片点「重新生成」手动选择来源。":
        "When enabled the lyrics panel is shown: local lyrics are checked first (embedded → "
        "same-name .lrc / .srt / .txt next to the song → reference folder), and if there are "
        "several you choose one and it is remembered. Without local lyrics, Symmix waits the "
        "configured time, then queries LRCLIB online, and only then runs on-PC recognition "
        "(shown once it reaches 100%). You can also click “Regenerate” on the lyrics card to "
        "choose a source manually.",
    "同时最多联网查几首（默认 2）：联网只查 LRCLIB 公开 API，本地没有歌词时在自动获取等待后"
    "自动查询，也可以在「重新生成」里手动选择；每次请求之间会自动间隔约 0.75 秒"
    "（全局限流，不因并发数调大而变快），遇到 429 / 503 会按 Retry-After 退避重试。"
    "不要把这个数调大 —— 公共 API 的频率限制要由客户端自己守。":
        "How many songs may be looked up online at once (default 2): online lookup queries only "
        "LRCLIB's public API; it runs automatically after the wait when no local lyrics exist, "
        "or manually from “Regenerate”. Requests are globally spaced about 0.75 s apart (the "
        "global limit does not get faster when this number is raised), and 429 / 503 responses "
        "back off according to Retry-After. Keep this low — the client itself must respect the "
        "public API's rate limits.",
    "自动获取歌词等待（10~30 秒）": "Wait before automatic lyrics lookup (10–30 s)",
    "没歌词的歌不会切过去就立刻联网或识别：按实际播放时间累计满这个秒数后才开始"
    "（暂停冻结、切歌或停止重新计时）。本地没有歌词时先自动联网查 LRCLIB，"
    "没有结果再本机识别；本地有多份时到点让你选择用哪一份（不会自动挑）。"
    "已经有歌词、纯音乐、失败到上限的歌不用等；手动点「重新生成」立即开始。":
        "Songs without lyrics are not looked up or recognized the moment you switch to them: "
        "the wait counts actual playback time (paused time freezes it; switching tracks or "
        "stopping resets it). With no local lyrics it queries LRCLIB online first, then falls "
        "back to on-PC recognition; with several local sources it asks you which one to use "
        "after the wait (nothing is picked automatically). Songs that already have lyrics, "
        "are marked instrumental, or reached the retry limit skip the wait; “Regenerate” "
        "starts immediately.",
    # -------------------------------------------- 本地来源优先级 / 两级选择（T154）
    "本地歌词": "Local lyrics",
    "内嵌歌词": "Embedded lyrics",
    "歌曲旁边的文件": "File next to the song",
    "参考歌词目录": "Reference lyrics folder",
    "带时间轴": "Timed",
    "纯文本（无时间轴）": "Plain text (untimed)",
    "{n} 行": "{n} lines",
    "选择本地歌词": "Choose local lyrics",
    "这首歌有多份本地歌词，请选择这次使用哪一份：":
        "This song has several local lyrics sources — choose which one to use:",
    "选好以后程序只把这一份抄进歌词目录；音乐目录里的文件不会被改动。":
        "Only the chosen copy is written into the lyrics folder; files in your music folders are never modified.",
    "使用这一份": "Use this one",
    "本地歌词（没有可用来源）": "Local lyrics (no source available)",
    "本地歌词（{kind}）": "Local lyrics ({kind})",
    "本地歌词（{n} 份可选）": "Local lyrics ({n} available)",
    "联网（LRCLIB）": "Online (LRCLIB)",
    "本地生成": "Generate on this PC",
    "发现 {n} 份本地歌词：再播放 {seconds} 秒后让你选择用哪一份（不会自动挑）":
        "Found {n} local lyrics sources: choose one after {seconds} more seconds of playback "
        "(nothing is picked automatically)",
    "这首歌还没有歌词：再播放 {seconds} 秒后会自动查找歌词"
    "（本地没有时先联网查 LRCLIB，再本机识别；识别完成后再显示）":
        "No lyrics for this song yet: lyrics will be looked up automatically after {seconds} "
        "more seconds of playback (online LRCLIB first, then on-PC recognition if nothing is "
        "found; the result appears when done)",
    "发现 {n} 份本地歌词，还没选定来源：点「重新生成」选择用哪一份（不会自动挑）":
        "Found {n} local lyrics sources, none selected yet: click “Regenerate” to choose one "
        "(nothing is picked automatically)",
    "正在联网查找「{title}」的歌词…（只发歌名 / 艺术家 / 时长，找到后自动显示）":
        "Looking up “{title}” online… (sends only title / artist / duration; shown automatically "
        "when found)",
    "这首歌还没有歌词：到点后会先联网查 LRCLIB，没有结果再本机识别"
    "（音频不会上传；识别完成后再显示）；也可以点「重新生成」手动选择来源":
        "No lyrics for this song yet: after the wait it checks LRCLIB online first, then falls "
        "back to on-PC recognition (audio is never uploaded; the result appears when done). "
        "You can also click “Regenerate” to choose a source manually.",
    "已取消选择本地歌词：这首歌暂时不上屏，可随时点「重新生成」再选":
        "Local lyrics selection cancelled: nothing is shown for this song; click “Regenerate” "
        "any time to choose again",
    "这次没有可用的本地歌词：当前歌词没有变化":
        "No local lyrics are available this time: the current lyrics are unchanged",
    "已重新收集到这首歌自带的歌词（{n} 行）：{kind} · {name}，没有重新识别":
        "Collected this song's own lyrics again ({n} lines): {kind} · {name}; no recognition "
        "was run",
    "在线歌词源（程序内置）：{names}": "Online lyric source (built in): {names}",
    "在线歌词只查 LRCLIB 的公开 HTTPS API：本地没有歌词时在自动获取等待后自动查询，"
    "也可以在「重新生成」里手动选择；只按歌名 / 艺术家 / 时长查找，不上传音频；"
    "请求之间全局串行间隔约 0.75 秒，并在 429 / 503 时按 Retry-After 退避。"
    "获取到的歌词仅供个人学习与本地欣赏使用，不得用于商业用途。":
        "Online lyrics query only LRCLIB's public HTTPS API: when a song has no local lyrics "
        "it is queried automatically after the wait, or manually from “Regenerate”; only "
        "title / artist / duration are sent and audio is never uploaded; requests are globally "
        "spaced about 0.75 s apart and 429 / 503 responses back off according to Retry-After. "
        "Fetched lyrics are for personal study and local listening only and must not be used "
        "commercially.",
    # ---------------------------------------------------------------- 自建歌单
    "「全部」": "\"All\"",
    "「我的收藏」": "\"Favorites\"",
    "歌单「{name}」": "Playlist \"{name}\"",
    "歌单「{name}」里只有 {total} 首歌：同屏 {rows} 条波形（设置里是 {want} 条）":
        "Only {total} tracks in playlist \"{name}\": {rows} waveforms on screen "
        "({want} rows configured).",
    "歌单没有保存成功（{error}）：这次改动只在本次运行里有效":
        "Playlists could not be saved ({error}): these changes only last for this run",
    "这张歌单里还没有歌曲：在列表里选中歌曲后右键「加入已有歌单」，或点「维护歌单…」管理歌单":
        "This playlist is empty: select songs in the list and right-click \"Add to playlist\", "
        "or click \"Manage playlists…\" to edit it",
    "这张歌单里的歌曲都不在当前音乐目录里：把原目录加回设置 →「音乐目录」，歌单记录还在，扫到文件后会重新出现":
        "None of the songs in this playlist are in the current music folders: add the original "
        "folder back under Settings → \"Music folders\". The playlist records are kept and will "
        "reappear once the files are scanned again",
    "歌单「{name}」里的 {count} 首歌曲都不在当前音乐目录里：把原目录加回设置 →「音乐目录」就会重新出现":
        "All {count} songs in playlist \"{name}\" are outside the current music folders: add the "
        "original folder back under Settings → \"Music folders\" and they will reappear",
    "{name}（当前没有可播的歌曲）": "{name} (no playable songs right now)",
    "已加入歌单「{name}」：{added} 首（{skipped} 首已经在歌单里，自动跳过）":
        "Added {added} songs to playlist \"{name}\" ({skipped} already in it, skipped)",
    "已加入歌单「{name}」：{added} 首": "Added {added} songs to playlist \"{name}\"",
    "这些歌曲都已经在歌单「{name}」里了":
        "These songs are already in playlist \"{name}\"",
    "加入已有歌单": "Add to playlist",
    "收藏": "Favorites",
    "这些歌曲都已经在收藏里了": "These songs are already in Favorites",
    "已收藏 {added} 首（{skipped} 首已经在收藏里，自动跳过）":
        "Added {added} songs to Favorites ({skipped} already in Favorites, skipped)",
    "已收藏 {added} 首": "Added {added} songs to Favorites",
    "将所选 {count} 首加入收藏": "Add {count} selected songs to Favorites",
    "跟当前播放音乐比对": "Compare with current track",
    "对比这 {count} 个音乐": "Compare these {count} tracks",
    "创建新歌单…": "New playlist…",
    "新建歌单…": "New playlist…",
    "维护歌单…": "Manage playlists…",
    "还没有歌单": "No playlists yet",
    "这首歌已经不在{label}里了：点「播放全部」回到完整列表，或者播放别的歌曲":
        "This song is no longer in {label}: click \"Play all\" to go back to the full list, "
        "or play something else",
    "歌单「{name}」还是空的：右键点击歌曲把它加进来":
        "Playlist \"{name}\" is empty: right-click a song to add it",
    "已创建歌单「{name}」并加入 {count} 首歌曲":
        "Created playlist \"{name}\" with {count} songs",
    "已创建歌单「{name}」": "Created playlist \"{name}\"",
    "已创建歌单「{name}」：右键点击歌曲把它加进来":
        "Created playlist \"{name}\": right-click songs to add them",
    "新建歌单": "New playlist",
    "上次播放的曲目不在歌单「{name}」里：点「播放全部」就能看到它":
        "The last played track is not in playlist \"{name}\": click \"Play all\" to see it",
    "已切换{label}：{name} 不在列表里了，播放已停止":
        "Switched to {label}: {name} is no longer in the list, playback stopped",
    "已切换{label}：接着播放 {title}": "Switched to {label}: now playing {title}",
    "已切换{label}：{name} 已不在列表里，换成了 {title}":
        "Switched to {label}: {name} is no longer in the list, switched to {title}",
    "维护歌单": "Manage playlists",
    "新建": "New",
    "重命名": "Rename",
    "导出": "Export",
    "新建…": "New…",
    "重命名…": "Rename…",
    "删除…": "Delete…",
    "歌单": "Playlist",
    "歌单里的歌曲（可拖动排序）": "Songs in this playlist (drag to reorder)",
    "上移": "Up",
    "下移": "Down",
    "置顶": "Top",
    "置底": "Bottom",
    "把选中的歌曲上移一行": "Move the selected songs up one row",
    "把选中的歌曲下移一行": "Move the selected songs down one row",
    "把选中的歌曲移到最前面": "Move the selected songs to the top",
    "把选中的歌曲移到最后面": "Move the selected songs to the bottom",
    "从歌单移除": "Remove from playlist",
    "上方左右两个列表里的任何修改，点右下角的「保存」才会生效；歌单里的歌曲和硬盘上的文件互不影响。":
        "Any change in the two lists above takes effect only when you click Save at the "
        "bottom right; songs in playlists and the files on disk do not affect each other.",
    "{name}（{count} 首）": "{name} ({count} songs)",
    "删除歌单": "Delete playlist",
    "删除歌单「{name}」？歌单里的歌曲和硬盘上的文件都不会被删除。":
        "Delete playlist \"{name}\"? Songs in it and the files on disk will not be deleted.",
    "重命名歌单": "Rename playlist",
    "{name}（文件不存在）": "{name} (file missing)",
    "歌单名称不可用，请换一个": "This playlist name is unavailable; choose another",
    "歌单名称不能为空": "Playlist name cannot be empty",
    "歌单名称最多 {n} 个字符": "Playlist name can be at most {n} characters",
    "歌单名称不能包含 \\ / : * ? \" < > | 或控制字符":
        "Playlist name cannot contain \\ / : * ? \" < > | or control characters",
    "「全部」和「收藏」是内置视图的名字，请换一个":
        "\"All\" and \"Favorites\" are built-in view names; choose another",
    "已经有同名的歌单了，请换一个名字":
        "A playlist with this name already exists; choose another name",
    "这个歌单已经不在了": "This playlist no longer exists",
    "歌单名称：": "Playlist name:",
    "给歌单起个名字（最多 {n} 个字符）":
        "Give the playlist a name (up to {n} characters)",
    "播放歌单 ▾": "Playlists ▾",
    "打开歌单菜单：播放一张歌单，或新建 / 维护歌单":
        "Open the playlist menu: play a playlist, or create / manage playlists",
    "播放列表（{name}）": "Playlist ({name})",
    "{name}（空）": "{name} (empty)",
    # -------------------------------------------- 统一导出 / 歌单维护收藏 / 排序 / 扩展音频
    "导出播放列表": "Export playlist",
    "导出播放列表（M3U / M3U8）…": "Export playlist (M3U / M3U8)…",
    "导出…": "Export…",
    "选择要导出的播放列表：": "Choose a playlist to export:",
    "我的收藏（{count} 首）": "Favorites ({count} songs)",
    "歌单「{name}」里还没有可导出的歌曲": "Playlist \"{name}\" has no songs to export yet",
    "当前列表里还没有可导出的歌曲": "The current list has no songs to export yet",
    "已导出 {count} 首（{name}）到：{path}": "Exported {count} songs ({name}) to: {path}",
    "已导出 {count} 首到：{path}": "Exported {count} songs to: {path}",
    "收藏和自建歌单都能导出成曲目清单给这台电脑上的别的播放器用：「文件」菜单 → 「导出播放列表（M3U / M3U8）…」，双击就能用 Windows 媒体播放器 / VLC 打开。":
        "Favorites and playlists export as track lists for other players on this PC: File → "
        "“Export playlist (M3U / M3U8)…”, opens in Windows Media Player / VLC.",
    "把右侧当前看到的列表导出成 M3U / M3U8（不会改动已保存的歌单）":
        "Export the list currently shown on the right as M3U / M3U8 (saved playlists are not changed)",
    "导出所选歌单：一张时另存为一个 M3U / M3U8；多选时选一个目录，每张各写一个 .m3u（不会改动已保存的歌单）":
        "Export selected playlists: one playlist saves as a single M3U / M3U8; multiple playlists "
        "choose one folder and write one .m3u per playlist (saved playlists are not changed)",
    "删除所选歌单（「我的收藏」不会被删除）":
        "Delete selected playlists (Favorites itself is never deleted)",
    "选择导出目录": "Choose export folder",
    "导出所选…": "Export selected…",
    "删除歌单…": "Delete playlist…",
    "删除所选 {count} 张歌单…": "Delete {count} selected playlists…",
    "删除歌单「{name}」？「我的收藏」不会被删除；歌单里的歌曲和硬盘上的文件都不会被删除。":
        "Delete playlist \"{name}\"? Favorites itself will not be deleted; songs in the playlist "
        "and the files on disk will not be deleted.",
    "删除所选 {count} 张歌单？「我的收藏」不会被删除；歌单里的歌曲和硬盘上的文件都不会被删除。":
        "Delete {count} selected playlists? Favorites itself will not be deleted; songs in the "
        "playlists and the files on disk will not be deleted.",
    "删除所选 {count} 张歌单？歌单里的歌曲和硬盘上的文件都不会被删除。":
        "Delete {count} selected playlists? Songs in the playlists and the files on disk will not be deleted.",
    "已导出 {count} 张歌单（共 {songs} 首）到：{path}":
        "Exported {count} playlists ({songs} songs) to: {path}",
    "已导出 {count} 张歌单（共 {songs} 首）到：{path}（跳过 {skipped} 张空歌单）":
        "Exported {count} playlists ({songs} songs) to: {path} (skipped {skipped} empty playlists)",
    "导出失败：{count} 张歌单没有写成（{error}）":
        "Export failed: {count} playlists could not be written ({error})",
    "Symmix 收藏": "Symmix Favorites",
    "我的收藏里的歌曲（可拖动排序）": "Songs in Favorites (drag to reorder)",
    "从收藏移除": "Remove from Favorites",
    "添加到收藏": "Add to Favorites",
    "取消收藏": "Remove from Favorites",
    "主列表排序（↑ 正序 / ↓ 倒序）：只改变列表显示顺序，不改文件，也不改自建歌单的自定义顺序":
        "Playlist sort (↑ ascending / ↓ descending): changes the display order only; "
        "it does not touch files or custom playlist order",
    "主列表排序：只改变列表显示顺序，不改文件，也不改自建歌单的自定义顺序":
        "Playlist sort: changes the display order only; it does not touch files or custom playlist order",
    "默认顺序（目录 + 文件名）": "Default (folder + filename)",
    "默认顺序（目录 + 文件名） ↑": "Default (folder + filename) ↑",
    "默认顺序（目录 + 文件名） ↓": "Default (folder + filename) ↓",
    "按标题": "By title",
    "按标题 ↑": "By title ↑",
    "按标题 ↓": "By title ↓",
    "按艺术家": "By artist",
    "按艺术家 ↑": "By artist ↑",
    "按艺术家 ↓": "By artist ↓",
    "按时长": "By duration",
    "按时长 ↑": "By duration ↑",
    "按时长 ↓": "By duration ↓",
    "按目录": "By folder",
    "按唱片集": "By album",
    "按唱片集 ↑": "By album ↑",
    "按唱片集 ↓": "By album ↓",
    "按流派": "By genre",
    "按流派 ↑": "By genre ↑",
    "按流派 ↓": "By genre ↓",
    "按年份": "By year",
    "按年份 ↑": "By year ↑",
    "按年份 ↓": "By year ↓",
    "移动所选 {count} 首…": "Move {count} selected songs…",
    "移动所选歌曲": "Move selected songs",
    "确定要把所选的 {count} 首歌曲移动到：{dest} 吗？\n"
    "目标目录里已有同名文件或正在载入的不会移动，原文件会保留在原处。":
        "Move {count} selected songs to: {dest}?\n"
        "Files with the same name in the destination or still loading will be skipped; "
        "original files stay where they are.",
    "有 {count} 首预检未通过，这次会跳过。":
        "{count} songs failed the pre-check and will be skipped this time.",
    " 等 {count} 首": " and {count} more",
    "没有可以移动的歌曲：{detail}": "No songs can be moved: {detail}",
    "正在载入，等它开始播放后再移动": "Still loading; wait until it starts playing before moving",
    "已经不在当前列表里": "No longer in the current list",
    "移动失败（详情见上一条提示）": "Move failed (see the previous message)",
    "已移动 {moved} 首到 {dest}；{failed} 首没有移动（原文件仍在原处）：{detail}":
        "Moved {moved} songs to {dest}; {failed} did not move (originals are still in place): {detail}",
    "已移动所选的 {count} 首歌曲到：{dest}": "Moved {count} selected songs to: {dest}",
    "启用扩展音频格式（m4a / aac / wma / ape 等，需下载 FFmpeg）":
        "Enable extended audio formats (m4a/aac/wma/ape; downloads FFmpeg)",
    "扩展音频格式": "Extended audio formats",
    "扩展音频格式已启用：当前音乐目录里没有 m4a / aac / wma 等扩展格式的文件":
        "Extended audio formats are enabled, but the current music folders contain no "
        "m4a / aac / wma or similar extended-format files",
    "扩展音频格式已启用：现在支持 {total} 个之前无法识别的扩展格式音频（{detail}）":
        "Extended audio formats are enabled: {total} audio files that were not recognized "
        "before are now supported ({detail})",
    "FFmpeg 已就绪：m4a / aac / wma / ape 等格式可以扫描并播放；关闭后这些文件照旧跳过。":
        "FFmpeg is ready: m4a / aac / wma / ape and similar formats can be scanned and played; "
        "turning this off skips them again.",
    "首次打开会自动下载 FFmpeg（约 {mb} MB）到 {path}，下载完成后重新扫描即可播放 m4a / aac / wma / ape 等格式。音频只在本机解码，不会上传。":
        "The first time you enable this, FFmpeg (~{mb} MB) is downloaded to {path}; after it "
        "finishes and the library is re-scanned, m4a / aac / wma / ape and similar formats can "
        "be played. Audio is decoded locally and never uploaded.",
    "正在下载 FFmpeg（扩展音频格式）…": "Downloading FFmpeg (extended audio formats)…",
    "正在下载 FFmpeg（扩展音频格式）：{pct}%":
        "Downloading FFmpeg (extended audio formats): {pct}%",
    "正在下载 FFmpeg（扩展音频格式）：{mb:.0f} MB":
        "Downloading FFmpeg (extended audio formats): {mb:.0f} MB",
    "FFmpeg 已安装：现在可以扫描并播放 m4a / aac / wma / ape 等格式，正在重新扫描…":
        "FFmpeg installed: m4a / aac / wma / ape and similar formats are now supported; re-scanning the library…",
    "已取消下载 FFmpeg（扩展音频格式）": "Cancelled downloading FFmpeg (extended audio formats)",
    "FFmpeg 下载或安装失败：{error} · 扩展音频格式暂时不可用；下次保存设置时会再试一次":
        "FFmpeg download or installation failed: {error} · Extended audio formats are unavailable "
        "for now; it will retry next time you save settings",
    "未知错误": "unknown error",
    "扩展音频格式已开启，FFmpeg 还在准备 / 下载；装好后会自动重新扫描":
        "Extended audio formats are enabled; FFmpeg is still being prepared / downloaded and "
        "the library will be re-scanned automatically once it is ready",
    "其中 m4a / aac / wma / ape 等可在设置 →「播放与显示」打开「启用扩展音频格式」：首次会自动下载 FFmpeg，之后就能扫描并播放":
        "m4a / aac / wma / ape and similar formats can be enabled in Settings → Playback & Display "
        "with \"Enable extended audio formats\": FFmpeg is downloaded automatically the first time, "
        "after which these files can be scanned and played",
    "重新下载 / 更新 FFmpeg…": "Re-download / update FFmpeg…",
    "重新下载并校验 FFmpeg（SHA-256 与版本号）；校验通过后才替换现有组件":
        "Re-download and verify FFmpeg (SHA-256 and version); the current component is only "
        "replaced after verification succeeds",
    "FFmpeg 正在下载并校验（SHA-256 与版本号）；校验通过后才会替换现有组件，完成后自动重新扫描。":
        "FFmpeg is downloading and being verified (SHA-256 and version); the current component is "
        "only replaced after verification succeeds, then the library is re-scanned automatically.",
    "FFmpeg 已就绪（下载包按 SHA-256 与版本号校验通过）：m4a / aac / wma / ape 等格式可以扫描并播放；关闭后这些文件照旧跳过。":
        "FFmpeg is ready (download verified by SHA-256 and version): m4a / aac / wma / ape and "
        "similar formats can be scanned and played; turning this off skips them again.",
    "首次打开会自动下载 FFmpeg（约 {mb} MB）到 {path}，下载完成后核对 SHA-256 与版本号，通过后重新扫描即可播放 m4a / aac / wma / ape 等格式。音频只在本机解码，不会上传。":
        "The first time you enable this, FFmpeg (~{mb} MB) is downloaded to {path}; its SHA-256 "
        "and version are verified before the library is re-scanned and m4a / aac / wma / ape and "
        "similar formats can be played. Audio is decoded locally and never uploaded.",
    "取消下载": "Cancel download",
    "正在下载并校验 FFmpeg…": "Downloading and verifying FFmpeg…",
    "重新下载 FFmpeg": "Re-download FFmpeg",
    "将重新下载 FFmpeg，并用 SHA-256 与版本号校验；只有校验通过才会替换现有组件。如果下载或校验失败，现在这份仍然可用。继续吗？":
        "FFmpeg will be re-downloaded and verified by SHA-256 and version; the current component "
        "is only replaced after verification succeeds. If the download or verification fails, the "
        "existing one still works. Continue?",
    "正在重新下载并校验 FFmpeg…": "Re-downloading and verifying FFmpeg…",
    "正在取消下载 FFmpeg…": "Cancelling the FFmpeg download…",
    "正在下载 FFmpeg（扩展音频格式）并校验：{pct}%":
        "Downloading and verifying FFmpeg (extended audio formats): {pct}%",
    "正在下载 FFmpeg（扩展音频格式）并校验：{mb:.0f} MB":
        "Downloading and verifying FFmpeg (extended audio formats): {mb:.0f} MB",
    "FFmpeg 已就绪（SHA-256 与版本号校验通过）":
        "FFmpeg is ready (SHA-256 and version verification passed)",
    "FFmpeg 已更新并通过校验：现在可以扫描并播放 m4a / aac / wma / ape 等格式，正在重新扫描…":
        "FFmpeg updated and verified: m4a / aac / wma / ape and similar formats are now supported; "
        "re-scanning the library…",
    "FFmpeg 下载 / 校验 / 安装失败：{error} · 如果之前已装好，现有组件保持不变；可在 设置 →「播放与显示」点「重新下载 / 更新 FFmpeg…」重试（保存设置时也会再试一次）":
        "FFmpeg download / verification / installation failed: {error} · If a working copy was "
        "already installed it remains untouched; retry from Settings → Playback & Display via "
        "\"Re-download / update FFmpeg…\" (saving settings also tries again)",
}


