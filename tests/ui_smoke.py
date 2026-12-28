"""界面冒烟测试：离屏渲染 -> 截图，便于检查布局与绘制是否正常。

用法：python tests/ui_smoke.py [输出目录]
"""
from __future__ import annotations

import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# 冒烟脚本也会删临时文件：别把它们塞进用户真实回收站（见 symmix/recycle.py）
os.environ.setdefault("SYMMIX_TRASH", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix import theme  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402


def make_assets(root: str) -> tuple[str, str]:
    music = os.path.join(root, "music")
    images = os.path.join(root, "images")
    os.makedirs(music, exist_ok=True)
    os.makedirs(images, exist_ok=True)

    sr = 44100
    seconds = 40
    t = np.arange(sr * seconds) / sr
    for i, freq in enumerate((110, 165, 220, 275, 330, 440, 550, 660, 770, 880, 990)):
        env = 0.35 + 0.35 * np.sin(2 * np.pi * (0.25 + 0.1 * i) * t)
        sig = (np.sin(2 * np.pi * freq * t) * env * 0.6).astype(np.float32)
        sf.write(os.path.join(music, f"track{i + 1}_{freq}hz.wav"),
                 np.stack([sig, sig * 0.9], axis=1), sr)
    with open(os.path.join(music, "unsupported.m4a"), "wb") as fh:
        fh.write(b"x" * 64)

    colors = ("#1f6feb", "#2ecc71", "#e91e63", "#ff9800")
    for i, color in enumerate(colors):
        pm = QPixmap(1600, 1000)
        grad = QLinearGradient(0, 0, 1600, 1000)
        grad.setColorAt(0.0, QColor(color))
        grad.setColorAt(1.0, QColor("#0b0d10"))
        painter = QPainter(pm)
        painter.fillRect(0, 0, 1600, 1000, grad)
        painter.setPen(QColor("#ffffff"))
        font = QFont()
        font.setPointSize(96)
        painter.setFont(font)
        painter.drawText(pm.rect(), Qt.AlignCenter, f"PIC {i + 1}")
        painter.end()
        pm.save(os.path.join(images, f"pic{i + 1}.png"))
    return music, images


def main() -> int:
    out_dir = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="symmix-shots-")
    os.makedirs(out_dir, exist_ok=True)

    app = QApplication(sys.argv[:1])
    app.setStyleSheet(theme.QSS)

    root = tempfile.mkdtemp(prefix="symmix-ui-")
    music, images = make_assets(root)

    cfg_path = os.path.join(root, "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": music, "enabled": True}])
    cfg.set("image_dirs", [{"path": images, "enabled": True}])
    cfg.set("image_interval", 3.0)
    cfg.save()

    cfg2 = Config(cfg_path)
    window = MainWindow(cfg2)
    window.resize(1200, 680)
    window.show()

    def pump(seconds: float) -> None:
        end = time.time() + seconds
        while time.time() < end:
            app.processEvents()
            time.sleep(0.01)

    def shot(name: str) -> None:
        path = os.path.join(out_dir, name)
        window.grab().save(path)
        print("  saved", path, os.path.getsize(path), "bytes")

    pump(2.0)
    print("tracks:", len(window.playlist.tracks), "images:", window.slideshow.image_count)
    print("status:", window.status_label.text())
    shot("01_idle.png")

    window.play_index(0)
    pump(2.5)
    print("position after 2.5s:", round(window.engine.position, 2),
          "playing:", window.engine.is_playing, "peaks:", window.engine.peaks_ready)
    shot("02_scope.png")

    # 歌词（T113）：歌曲旁边放一份 .lrc，面板应该出现在整曲波形与「对比」面板之间。
    # 这一张要看的是：面板没有把动态波形 / 列表挤扁，当前句高亮、上下句渐隐。
    # 面板默认关（T113），截图这里先勾上 —— 顺便验证勾了之后真的会露（T114）。
    # 组件在开发机上可能已装好（`extras\whisper` 与 `models\`），那样打开开关会真起一条识别线程；
    # 冒烟脚本只验布局，所以统一按"组件没装"走（无头环境本来也不会联网下载）。
    import symmix.ui.main_window as _mw

    _mw.asr.ready = lambda: False
    window.set_lyrics_enabled(True, save=False)
    lrc_path = os.path.splitext(window.playlist.tracks[0].path)[0] + ".lrc"
    with open(lrc_path, "w", encoding="utf-8") as fh:
        for i in range(1, 40):
            fh.write(f"[00:{i * 0.2:05.2f}]第 {i} 句歌词 · Symmix\n")
    window._sync_lyrics(force=True)
    pump(0.8)
    print("lyrics panel:", window.lyrics_panel.isVisible(),
          "state:", window.lyrics_panel.state(),
          "line:", window.lyrics_panel.current_line())
    shot("02b_lyrics.png")

    # 没歌词时的"说明牌"（T114）：勾了面板却没词，必须写清去哪儿拿歌词，
    # 而不是一块空白。这一张只看布局与折行（离屏没中文字体，文字是方框）。
    os.remove(lrc_path)
    mirror = window.lyrics.lrc_path(window.playlist.tracks[0].path)
    if os.path.isfile(mirror):
        os.remove(mirror)                     # 汇总目录里抄的那一份也清掉
    window.lyrics.forget(window.playlist.tracks[0].path)
    window._sync_lyrics(force=True)
    pump(0.5)
    print("lyrics empty hint:", window.lyrics_panel.state(),
          "|", window.lyrics_panel.hint()[:20], "...")
    shot("02c_lyrics_empty.png")

    # 纯音乐（T138）：居中一句固定的「此歌曲为没有填词的纯音乐，请您欣赏。」（粗体 + 歌词色），
    # 不再是一行灰色细字；这一张看的是它居中、没有压到右侧按钮 / 顶部图例。
    window.lyrics.mark_instrumental(
        window.playlist.tracks[0].path, engine="user", allow_edited=True
    )
    window._sync_lyrics(force=True)
    pump(0.5)
    print("lyrics instrumental:", window.lyrics_panel.state())
    shot("02d_lyrics_instrumental.png")
    window.set_lyrics_enabled(False, save=False)

    window.toggle_viz()
    pump(1.2)
    shot("03_spectrum.png")

    window.toggle_viz()
    window.engine.seek(window.engine.duration * 0.62)
    pump(0.8)
    shot("04_scope_seek.png")

    window.next_track()
    pump(2.0)
    print("after next:", window.title_label.text(), round(window.engine.position, 2))
    shot("05_next_track.png")

    window.cycle_mode()
    print("mode:", window.playlist.mode)
    window.cycle_mode()
    print("mode:", window.playlist.mode)

    window.slideshow.next_image()
    pump(1.2)
    shot("06_slideshow.png")

    # 旋转：只对眼前这张生效（换图后自动恢复），看一眼竖过来的图和按钮行不挤
    window.rotate_image_cw()
    pump(0.5)
    print("rotation:", window.slideshow.rotation)
    shot("06b_rotate.png")
    window.rotate_image_ccw()
    pump(0.3)

    # 全屏欣赏图片：左半（音乐界面）/ 菜单栏 / 状态行全收起来，只剩图片 + 底部按钮
    window.enter_photo_fullscreen()
    pump(1.0)
    shot("18_fullscreen.png")
    window.exit_photo_fullscreen()
    pump(0.6)

    window.playlist_panel.setVisible(False)
    pump(0.4)
    shot("07_no_playlist.png")
    window.playlist_panel.setVisible(True)

    # 「对比」开关：打开 -> 按配置条数同屏（默认 2 = 1 播 + 1 条"接下来要播"，一模一样高）
    window.play_index(0, autoplay=False)
    window.chk_compare.setChecked(True)
    pump(5.0)
    print("compare rows:", window.next_panel.row_count,
          "targets:", window.next_panel.targets[:4], "...",
          "row h:", window.next_panel.rows()[0].height(),
          "bar h:", window.waveform.height(), "viz h:", window.viz.height(),
          "playlist h:", window.playlist_panel.height())
    shot("12_compare_on.png")

    # 关掉 -> 回到默认的宽松布局（只有正在播放的整曲波形）
    window.chk_compare.setChecked(False)
    pump(0.6)
    print("idle bar h:", window.waveform.height(), "viz h:", window.viz.height())
    shot("13_compare_off.png")

    # 英文界面：同一套布局换文案（英文更长，最容易把按钮挤爆/撑大窗口，必须看一眼）
    window.set_language("en")
    pump(0.6)
    shot("14_english.png")
    # 最小窗口（980×600）也过一遍：英文按钮更长，右下角那排最容易溢出
    window.resize(980, 600)
    pump(0.6)
    shot("15_english_narrow.png")
    window.resize(1200, 680)
    window.set_language("zh")
    pump(0.6)

    from symmix.ui.settings_dialog import SettingsDialog

    dialog = SettingsDialog(cfg2, window)
    dialog.show()
    pump(0.6)
    dialog.grab().save(os.path.join(out_dir, "08_settings.png"))
    print("  saved settings dialog")
    # 第二页「播放与显示」：配色三行（动态波形 / 整曲波形 / 界面强调色）要看得到，
    # 所以切过去再存一张 —— 一眼确认下拉框和色值提示没把这一行挤爆
    from PySide6.QtWidgets import QTabWidget

    tabs = dialog.findChild(QTabWidget)
    if tabs is not None and tabs.count() > 1:
        # 最后一页就是「播放与显示」（音乐目录 / 图片目录 / 播放与显示）
        tabs.setCurrentIndex(tabs.count() - 1)
        pump(0.4)
        dialog.grab().save(os.path.join(out_dir, "08c_settings_colors.png"))
        print("  saved settings playback page")
        # 「歌词」页（T113）：显示开关 / 歌词目录 / 已收录统计
        for i in range(tabs.count()):
            if tabs.tabText(i) in ("歌词", "Lyrics"):
                tabs.setCurrentIndex(i)
                pump(0.3)
                dialog.grab().save(os.path.join(out_dir, "08d_settings_lyrics.png"))
                print("  saved settings lyrics page")
                break
    dialog.reject()
    pump(0.2)

    from symmix.ui.tagfix_dialog import TagFixDialog

    tagfix_dialog = TagFixDialog([track.path for track in window.playlist.tracks], window)
    tagfix_dialog.show()
    pump(0.8)
    tagfix_dialog.grab().save(os.path.join(out_dir, "08b_tagfix.png"))
    print("  saved tagfix dialog | rows:", tagfix_dialog.table.rowCount())
    tagfix_dialog.reject()
    pump(0.2)

    # 列表里按 Delete 物理删除 -> 顶部红色横幅提示，列表同步刷新
    removed = window.playlist.tracks[0]
    window.delete_track(0)
    pump(0.4)
    print("deleted:", os.path.basename(removed.path),
          "-> exists:", os.path.exists(removed.path),
          "| tracks left:", len(window.playlist.tracks),
          "| notice:", window.notice_text.text().splitlines()[0])
    shot("09_delete_notice.png")

    # 打开「移动文件」：列表每行右侧出现 → 按钮，点一下把文件移走（不删除）
    dest = os.path.join(music, "收藏")
    os.makedirs(dest, exist_ok=True)
    cfg2.set("move_enabled", True)
    cfg2.set("move_dir", dest)
    window._apply_settings()
    pump(0.4)
    print("move button visible:", window.playlist_panel.move_enabled())
    shot("10_move_buttons.png")

    if window.playlist.tracks:
        target = window.playlist.tracks[0]
        window.move_track(0)
        pump(0.4)
        print("moved:", os.path.basename(target.path),
              "->", target.path,
              "| still on disk:", os.path.exists(target.path),
              "| tracks:", len(window.playlist.tracks),
              "| notice:", window.notice_text.text().splitlines()[0])
        shot("11_after_move.png")

    # 亮色主题：同一套布局换一套色表。必须看两张 —— 常规 + 对比模式（默认 2 条波形）。
    # 亮色下波形会被自动压暗（theme.wave_preset 按对比度 ≥3:1 调整），要看是否还看得清、
    # 以及浅底上有没有哪块控件忘了跟着换色（比如图片墙留白、列表悬停底纹）。
    cfg2.set("ui_theme", "light")
    window._apply_settings()
    pump(0.8)
    shot("16_light.png")
    window.chk_compare.setChecked(True)
    pump(3.0)
    shot("17_light_compare.png")
    window.chk_compare.setChecked(False)
    cfg2.set("ui_theme", "dark")
    window._apply_settings()
    pump(0.4)

    # 同名冲突比对框（T104）：左边这次要拷进去的、右边收藏目录里现有的。
    # 用**真文件**造两条冲突（一首歌 + 一张图）：这样上面那两幅预览是后台真解出来的
    # 波形 / 缩略图，截图看到的就是用户看到的东西 —— 波形长短不一样、照片横竖不一样，
    # 一眼就知道该看哪儿。两列的值要上下对齐、`≠` 不许把中间挤歪、按钮不许被压窄。
    from symmix import materialize
    from symmix.ui.conflict_dialog import ConflictDialog
    from symmix.ui.materialize_job import conflict_preview

    fav = os.path.join(root, "收藏")
    os.makedirs(fav, exist_ok=True)
    track = window.playlist.tracks[0].path
    sr = 44100
    span = np.arange(int(sr * 20)) / sr
    env = 0.2 + 0.6 * np.abs(np.sin(2 * np.pi * 0.4 * span))
    sig = (np.sin(2 * np.pi * 330 * span) * env * 0.6).astype(np.float32)
    sf.write(os.path.join(fav, os.path.basename(track)),
             np.stack([sig, sig * 0.8], axis=1), sr)
    photo = os.path.join(images, "pic1.png")
    pm = QPixmap(1200, 1600)                     # 竖图：和原图（横图）一眼分得开
    grad = QLinearGradient(0, 0, 1200, 1600)
    grad.setColorAt(0.0, QColor("#ffb300"))
    grad.setColorAt(1.0, QColor("#3b1e08"))
    painter = QPainter(pm)
    painter.fillRect(0, 0, 1200, 1600, grad)
    painter.end()
    pm.save(os.path.join(fav, "pic1.png"))

    conflicts = materialize.find_conflicts([track], fav, materialize.KIND_MUSIC)
    conflicts += materialize.find_conflicts([photo], fav, materialize.KIND_IMAGE)
    previews = [conflict_preview(one) for one in conflicts]
    conflict_dialog = ConflictDialog(
        conflicts, window,
        previews=previews,
        wave_color=theme.wave_preset(window._color_name("bar")),
    )
    conflict_dialog.show()
    pump(0.6)
    conflict_dialog.grab().save(os.path.join(out_dir, "19_conflict.png"))
    print("  saved conflict dialog | pending:", len(conflict_dialog.pending()),
          "| previews:", [sorted(p["left"]) for p in previews])
    conflict_dialog.reject()
    pump(0.2)

    # 英文界面下再看一遍：英文那句提示比中文长一倍，最容易把框顶宽 / 把按钮挤窄
    window.set_language("en")
    pump(0.4)
    conflict_dialog_en = ConflictDialog(
        conflicts, window,
        previews=previews,
        wave_color=theme.wave_preset(window._color_name("bar")),
    )
    conflict_dialog_en.show()
    pump(0.5)
    conflict_dialog_en.grab().save(os.path.join(out_dir, "20_conflict_en.png"))
    print("  saved conflict dialog (en) | width:", conflict_dialog_en.width(),
          "min:", conflict_dialog_en.minimumSizeHint().width())
    conflict_dialog_en.reject()
    window.set_language("zh")
    pump(0.4)

    # 第一轮：收藏里自己就同名的那些（T107）。四份同名的歌 → 卡片 3 + 1 折行下移，
    # 一组一页；截图里要看得见"哪一份占原名"（选中卡片描边 + ✓）和底部的进度提示，
    # 也要确认四张卡片没把框横向顶宽、按钮没被压窄。
    from symmix.ui.dup_dialog import SourceDupDialog
    from symmix.ui.materialize_job import dup_previews

    sources = []
    for index in range(4):
        folder = os.path.join(root, f"dupsrc{index + 1}")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "同一首歌.wav")
        span = np.arange(int(sr * (8 + index * 6))) / sr
        # 每份给一条**形状不一样**的包络：截图里一眼看得出"这几份不是同一份录音"
        env = 0.15 + 0.75 * np.abs(np.sin(2 * np.pi * (0.25 + index * 0.2) * span))
        wave = (np.sin(2 * np.pi * (220 + index * 40) * span) * env * 0.7).astype(np.float32)
        sf.write(path, np.stack([wave, wave * 0.7], axis=1), sr)
        sources.append(path)
    dups = materialize.find_source_duplicates(sources, materialize.KIND_MUSIC)
    dup_shots = [dup_previews(one) for one in dups]
    dup_dialog = SourceDupDialog(
        dups, window,
        previews=dup_shots,
        wave_color=theme.wave_preset(window._color_name("bar")),
    )
    dup_dialog.show()
    pump(0.6)
    dup_dialog.grab().save(os.path.join(out_dir, "21_dup.png"))
    print("  saved source-dup dialog | groups:", len(dups),
          "| cards:", [len(one.items) for one in dups])
    dup_dialog.reject()
    pump(0.2)

    window.set_language("en")
    pump(0.4)
    dup_dialog_en = SourceDupDialog(
        dups, window,
        previews=dup_shots,
        wave_color=theme.wave_preset(window._color_name("bar")),
    )
    dup_dialog_en.show()
    pump(0.5)
    dup_dialog_en.grab().save(os.path.join(out_dir, "22_dup_en.png"))
    print("  saved source-dup dialog (en) | width:", dup_dialog_en.width(),
          "min:", dup_dialog_en.minimumSizeHint().width())
    dup_dialog_en.reject()
    window.set_language("zh")
    pump(0.4)

    window.close()
    print("done ->", out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
