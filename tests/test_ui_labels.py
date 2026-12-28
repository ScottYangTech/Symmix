"""左上角副标题 + 列表提示 + 左下角状态栏（三条 UI 调整的回归测试）。

1. 歌名下面那一行要显示**完整文件路径**：中文曲库里一堆同名文件（「示例标题C」就有 4 个），
   光看歌名分不清是哪一份；路径太长就省略中间，盘符和文件名必须留着；
2. 列表上原来还挂着一份 tooltip（"行尾 →：把这个文件移动到…；按 Delete…"），
   鼠标扫过每行都弹一遍，和左下角常驻的那行说明完全重复 —— 已去掉；
   连左下角那行说明自己也**不再挂 tooltip**（文字已经整行写在那一行里了，T46）；
3. 左下角状态栏不再重复左上角已经写着的曲名（"正在播放 X / 已暂停 X"），
   它只留"用户刚做完一件事"的回执，说完就收回空（T46）。
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from symmix.config import Config  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

SR = 8000
NAME = "示例艺术家-示例专辑-示例标题C.mp3"


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 10.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture()
def window(app, tmp_path):
    music = tmp_path / "示例目录" / "示例音乐备份"
    music.mkdir(parents=True)
    t = np.arange(SR * 2) / SR
    sig = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
    sf.write(str(music / NAME), np.stack([sig, sig], axis=1), SR)

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(tmp_path / "示例目录"), "enabled": True}])
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    assert len(win.playlist.tracks) == 1
    yield win
    win.close()


def test_subtitle_shows_full_path(app, window):
    track = window.playlist.tracks[0]
    window.play_index(0, autoplay=False)
    pump(app, 0.3)

    assert window._sub_full == track.path
    shown = window.sub_label.text()
    if shown == track.path:            # 空间够：原样显示，不用再弹提示
        assert window.sub_label.toolTip() == ""
    else:                              # 被省略：提示里要能看到全文
        assert window.sub_label.toolTip() == track.path
    assert shown[0].isalpha() and shown[1] == ":"    # 盘符还在
    assert shown.endswith("示例标题C.mp3")                 # 文件名主干还在


def test_subtitle_reelides_and_follows_window_width(app, window):
    """窄窗口要省略，宽窗口要显示得更多；两种情况下文件名都不能被截掉。"""
    window.play_index(0, autoplay=False)
    pump(app, 0.3)

    window.resize(1900, 680)
    pump(app, 0.3)
    wide = window.sub_label.text()

    window.resize(980, 680)
    pump(app, 0.3)
    narrow = window.sub_label.text()

    assert len(narrow) < len(wide)
    assert wide.endswith("示例标题C.mp3")
    assert narrow.endswith(".mp3")      # 实在挤不下时，扩展名也要留着


def test_long_track_title_elides_instead_of_squeezing_the_photo_wall(app, window):
    """长曲名不许把左半栏撑宽、把图片墙挤成一条（T87 的真实事故）。

    症状（用户报的）：屏保放着放着，左边的音乐区忽然比右边的图片墙宽一大截，
    过一会儿自己又变回等宽 —— "我不知道是什么原因导致的"。
    根因：`title_label` 是 QLabel，不省略时 `minimumSizeHint()` 就是整句宽度。
    随机播放撞上一首长标题（"艺术家-曲名(Transcr. …)"那种文件名）时，左半栏的
    **最小宽度**被顶到 1700px 以上，`QHBoxLayout` 只能把右半栏压到它的最小值；
    切到下一首、标题变短，两栏又自己回到 5:5 —— 所以看起来像"时好时坏"。
    """
    win = window
    win.resize(1400, 680)
    win.play_index(0, autoplay=False)
    pump(app, 0.3)
    left0 = win._left_widget.width()
    right0 = win.slideshow.parentWidget().width()

    long_name = "Performer B-Suite in D minor, Op. 47 - Piece B(Transcr. Composer B) " * 3
    win._set_title(long_name)
    pump(app, 0.3)

    shown = win.title_label.text()
    assert shown != long_name, "长曲名必须省略，不能原样塞进标题"
    assert shown.endswith("…")
    assert win.title_label.toolTip() == long_name, "省略之后全文还得能读到"

    left = win._left_widget.width()
    right = win.slideshow.parentWidget().width()
    assert (left, right) == (left0, right0), f"长曲名把两栏挤歪了：{left0}/{right0} → {left}/{right}"
    assert abs(left - right) <= 8, "左右两栏应该仍然是等宽的"


def test_playlist_has_no_duplicate_tooltip(app, window):
    """播放列表不挂悬停提示，左下角那行常驻操作说明也已整行移除。

    说明行原来和列表 tooltip 互相重复，而且长期占一行高度；用户反馈按钮文字
    已经写明「打开目录 / 移动 / 删除」，这行说明不用常驻显示。这里钉住：
    面板里不再有 `_hint` 控件，打开「移动文件」后列表也不许冒出 tooltip。
    """
    panel = window.playlist_panel
    assert panel._list.toolTip() == ""
    assert not hasattr(panel, "_hint"), "左下角常驻说明行应该已经移除"

    panel.set_move_enabled(True, "D:/目标目录")       # 打开「移动文件」后也不许再挂
    assert panel._list.toolTip() == ""
    assert not hasattr(panel, "_hint")


def test_status_bar_does_not_repeat_the_track_name(app, window):
    """左下角状态栏只放"操作回执"，不再重复左上角已经写着的曲名（T46）。

    症状：正在播放时左下角常驻「正在播放 月亮妈妈」，而窗口左上角本来就写着
    「月亮妈妈」+ 完整路径 —— 同一句话一屏出现两遍，还白占一行、和删除 / 扫描
    提示抢位置（用户原话：「左下角的这个正在播放可以不要，因为左上角已经显示了
    该音频的名字了」）。现在播放状态不写进状态栏，播放中它应该是空的。
    """
    window.play_index(0, autoplay=False)
    pump(app, 0.3)

    track = window.playlist.tracks[0]
    # 曲名太长时标题会省略（T87：不能让它撑宽左半栏），但开头必须留着、tooltip 里有全文
    shown = window.title_label.text()
    assert track.title.startswith(shown.rstrip("…")), "曲名还是要在左上角标题上"
    if shown != track.title:
        assert window.title_label.toolTip() == track.title
    assert "正在播放" not in window.status_label.text()
    assert track.title not in window.status_label.text()
    assert window.status_label.text() == "", "播放中状态栏应该是空的"

    # 操作回执照旧能写进来，到点自己收回空（不是变回"正在播放 X"）
    window.set_status("测试回执", seconds=0.2)
    assert window.status_label.text() == "测试回执"
    assert wait_until(app, lambda: window.status_label.text() == "", timeout=3.0), \
        "临时消息到点后状态栏该收回空"


def test_self_explanatory_buttons_have_no_tooltip(app, window):
    """「一看名字就知道干什么」的按钮不许挂 tooltip（T45 / T48）。

    症状：鼠标在「◀ 上一张 / 下一张 ▶ / 打开目录 / 暂停图片」、播放条的
    ⏮ ▶ ⏭ ⏹、或者图片墙的「↺ 逆时针 / ↻ 顺时针」上停两秒，就会弹一个和
    按钮文字一模一样的框 —— 挡住画面、还得按 Esc 才消失
    （用户原话"时不时弹出来晃眼睛"）。
    这里逐颗钉成 `== ""`，防止有人照着旧代码把提示加回来 ——
    **一整排里有的弹有的不弹**正是用户提的那个"不合理"（T48）。

    留几条反向断言：真正"光看按钮读不出后果"的还要保留提示 ——
    播放模式（图标只画当前模式、读不出点了会换成哪一种）、删除图片（进回收站可还原）、
    A/B（文字只写"现在看的是哪种"，读不出点一下会变成哪一种，用户点名要，见 T54）、
    图片墙那颗收藏（只有一颗心，读不出点下去是"加"还是"取消"，T87）。
    """
    for btn in (window.btn_img_prev, window.btn_img_next, window.btn_img_dir,
                window.btn_slide, window.btn_full, window.btn_prev, window.btn_play,
                window.btn_next, window.btn_stop, window.btn_list,
                window.btn_rot_ccw, window.btn_rot_cw):
        assert btn.toolTip() == "", f"「{btn.text()}」不该再挂 tooltip"
    # 整块图片墙也不再弹那段多行操作说明
    assert window.slideshow.toolTip() == ""

    assert "播放模式" in window.btn_mode.toolTip()
    assert "回收站" in window.btn_del_image.toolTip()
    assert window.btn_viz.toolTip() != "", "A/B 要说明点一下会换成哪一种（T54）"
    assert "收藏" in window.btn_img_fav.toolTip(), \
        "只有一颗心，读不出点下去是加还是取消（T87）"


def test_viz_button_states_what_it_shows(app, window):
    """A/B 按钮：文字写"现在看的是哪种"，tooltip 写"点了会换成哪一种"（T48 / T54）。

    以前按钮只有「A/B」两个字母 + 一个 tooltip（说的是**当前**是什么），光看字母
    不知道意思；改成写「A 波形 / B 频谱」之后又冒出新问题 —— 用户原话
    "当显示为 A 时，Tooltip 是「点击切换到频谱」类似的话"：光看当前状态，
    读不出点一下会变成什么。所以两句话分工：文字说当前，tooltip 说点了之后。
    中英文都要跟着变。

    默认可视化是 **B 频谱**（向 Winamp 致敬，T71），所以打开窗口第一眼看到的是「B 频谱」；
    这里先显式置成 A 再验两边的文字 / 提示，不看默认值。
    """
    window.viz.set_mode("spectrum")
    window._update_viz_button()
    assert window.btn_viz.text() == "B 频谱"
    assert "波形" in window.btn_viz.toolTip()
    assert "频谱" not in window.btn_viz.toolTip(), "提示说的是点了之后，不是现在"
    window.toggle_viz()
    pump(app, 0.1)
    assert window.btn_viz.text() == "A 波形"
    assert "频谱" in window.btn_viz.toolTip()
    window.toggle_viz()
    pump(app, 0.1)
    assert window.btn_viz.text() == "B 频谱"
    assert "波形" in window.btn_viz.toolTip()

    window.viz.set_mode("scope")
    window._update_viz_button()
    window.set_language("en")
    pump(app, 0.1)
    try:
        assert window.btn_viz.text() == "A Wave"
        assert window.btn_viz.toolTip() == "Click to switch to spectrum"
        window.toggle_viz()
        pump(app, 0.1)
        assert window.btn_viz.text() == "B Spectrum"
        assert window.btn_viz.toolTip() == "Click to switch to waveform"
    finally:
        window.set_language("zh")
        pump(app, 0.1)


def test_view_toggles_do_not_write_the_status_bar(app, window):
    """视图切换（A/B、播放模式、主题、显隐列表）不写左下角那行，且空行整行收起（T48）。

    症状：点 A/B 和它旁边的按钮，左下角就冒一句「可视化：A 实时波形」之类的回执，
    可屏幕上已经当场变了，那行字没人看、还白占一行（用户原话"意义不大"）。
    现在这些动作一个字都不写；状态栏没有消息时连那一行高度一起收起来。
    """
    window._refresh_status()        # 清掉启动时那条「音乐 N 首 / 图片 N 张」
    assert window.status_label.isHidden(), "没有消息时状态栏不该占位"

    window.toggle_viz()
    window.cycle_mode()
    window.toggle_playlist_panel()
    window.toggle_playlist_panel()
    window.toggle_theme(True)       # 亮色
    window.toggle_theme(False)      # 换回暗色
    pump(app, 0.2)
    assert window.status_label.text() == "", "视图切换不该往状态栏里写东西"
    assert window.status_label.isHidden()

    # 真有回执时那一行才冒出来，说完再自己收回去
    window.set_status("测试回执", seconds=0.2)
    assert not window.status_label.isHidden()
    assert wait_until(app, lambda: window.status_label.text() == "", timeout=3.0)
    assert window.status_label.isHidden(), "回执到点后整行该收回（不是留一行空白）"


def test_image_caption_shows_full_path(app, tmp_path):
    """图片墙左下角显示**完整路径**（不只是文件名）：同名照片要靠目录才分得清。"""
    from PySide6.QtGui import QColor, QPixmap

    from symmix.ui.slideshow import SlideshowWidget

    folder = tmp_path / "相册" / "示例日期"
    folder.mkdir(parents=True)
    path = str(folder / "IMG_0001.JPG")
    pm = QPixmap(120, 80)
    pm.fill(QColor("#3366cc"))
    pm.save(path)

    sh = SlideshowWidget()
    sh.resize(640, 420)
    try:
        sh.set_images([path], randomize=False)
        assert sh.current_path == path
        assert sh.caption_text() == path, "字幕只给了文件名，看不出这张图在哪个目录"
        assert not sh.grab().isNull()
    finally:
        sh.close()
