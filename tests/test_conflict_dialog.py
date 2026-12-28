"""同名冲突比对框（T104）：左边这次要拷进去的、右边收藏目录里现有的，逐个选覆盖 / 都留着。

在防什么：

* **默认仍然是"绝不覆盖"**：不点「覆盖」就一定是两个都留着（改名为 `名字 (2)`）。
  这个框只是把"两份差在哪儿"摊开，不是给程序一个悄悄覆盖的机会；
* **只列真的不一样的项**：大小 / 修改日期是通用的，音乐再看时长，图片再看分辨率 /
  动图帧数。某一侧读不出来（标签坏 / 不是图）就不摆那一行，别让用户以为文件坏了；
* **逐文件生效**：`decisions` 按**文件名**（小写）记，一个文件选覆盖不能连带另一个；
* **无头环境绝不开模态框**（不变量 8）：那条路按默认"都留着"走，行为和以前一样；
* **关掉框 = 这次别拷**：收藏目录里的文件一个都不许动。
"""
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")

from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QPushButton  # noqa: E402

from symmix import materialize  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui.conflict_dialog import (  # noqa: E402
    ConflictDialog,
    ThumbPreview,
    field_rows,
)
from symmix.ui.i18n import tr  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402
from symmix.ui.materialize_job import PREVIEW_THUMB, load_preview  # noqa: E402
from symmix.ui.viz import PeakPreview  # noqa: E402

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

SR = 8000


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication(sys.argv[:1])
    yield inst


def make_wav(path: str, secs: float = 0.5, freq: float = 440.0) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t = np.arange(int(SR * secs)) / SR
    sig = (np.sin(2 * np.pi * freq * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), SR)


def make_png(path: str, size=(60, 40)) -> None:
    from PIL import Image

    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.new("RGB", size, (60, 120, 200)).save(path)


def pump(app, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_until(app, cond, timeout: float = 8.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def settled(app, win) -> bool:
    """等物化彻底跑完（查收藏内部同名 + 查冲突 + 真拷三趟，T104 / T107）。"""
    return wait_until(
        app,
        lambda: (
            win._materialize_thread is None
            and win._conflict_thread is None
            and win._dup_thread is None
        ),
    )


def conflict(name="a.wav", **kw):
    """一条冲突：默认"大小 / 修改日期 / 时长都不一样"。"""
    base = dict(
        name=name,
        source=os.path.join("C:/src", name),
        existing=os.path.join("C:/fav", name),
        source_size=100,
        source_mtime=1000.0,
        existing_size=200,
        existing_mtime=2000.0,
        kind=materialize.KIND_MUSIC,
        source_seconds=12.0,
        existing_seconds=30.0,
    )
    base.update(kw)
    return materialize.Conflict(**base)


# ---------------------------------------------------------------- 领域层
def test_field_rows_reports_only_the_fields_that_differ():
    """只列真的不一样的项，而且顺序固定（大小 → 修改日期 → 时长）。"""
    rows = field_rows(conflict())
    assert [row[0] for row in rows] == [tr("文件大小"), tr("修改日期"), tr("时长")]
    # 左边是这次要拷进去的（小、短），右边是收藏目录里现有的（大、长）
    assert rows[0][1] != rows[0][2]
    assert "12" in rows[2][1] or "0:12" in rows[2][1]
    assert "0:30" in rows[2][2]

    only_mtime = field_rows(
        conflict(source_size=200, existing_size=200, source_seconds=30.0)
    )
    assert [row[0] for row in only_mtime] == [tr("修改日期")]


def test_field_rows_for_images_reports_resolution_and_animated_frames():
    """图片看分辨率；动图再看帧数；静图（帧数都是 1）不摆"帧数"那一行。"""
    rows = field_rows(
        conflict(
            name="p.png",
            kind=materialize.KIND_IMAGE,
            source_size=200,
            existing_size=200,
            source_mtime=2000.0,
            source_seconds=0.0,
            existing_seconds=0.0,
            source_pixels=(800, 600),
            existing_pixels=(1920, 1080),
        )
    )
    assert [row[0] for row in rows] == [tr("分辨率")]
    assert "800×600" in rows[0][1] and "1920×1080" in rows[0][2]

    animated = field_rows(
        conflict(
            name="g.gif",
            kind=materialize.KIND_IMAGE,
            source_size=200,
            existing_size=200,
            source_mtime=2000.0,
            source_seconds=0.0,
            existing_seconds=0.0,
            source_pixels=(64, 64),
            existing_pixels=(64, 64),
            source_frames=3,
            existing_frames=10,
        )
    )
    assert [row[0] for row in animated] == [tr("动图帧数")]


def test_media_facts_reads_duration_and_animation_frames(tmp_path):
    """时长走 mutagen、分辨率 / 帧数走 Pillow；读不出来只返回空字典，绝不抛。"""
    wav = str(tmp_path / "a.wav")
    make_wav(wav, secs=0.5)
    facts = materialize.media_facts(wav, materialize.KIND_MUSIC)
    assert 0.3 < facts["seconds"] < 0.8

    from PIL import Image

    gif = str(tmp_path / "g.gif")
    frames = [Image.new("RGB", (8, 8), (index * 40, 10, 10)) for index in range(3)]
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=100)
    facts = materialize.media_facts(gif, materialize.KIND_IMAGE)
    assert facts["pixels"] == (8, 8)
    assert facts["frames"] == 3

    png = str(tmp_path / "p.png")
    make_png(png, (32, 24))
    assert materialize.media_facts(png, materialize.KIND_IMAGE) == {"pixels": (32, 24)}
    assert materialize.media_facts(str(tmp_path / "坏.mp3"), materialize.KIND_MUSIC) == {}


def test_find_conflicts_fills_in_the_comparison_facts(tmp_path):
    """`find_conflicts()` 直接把比对要用的时长取好，界面层不用再开一遍文件。"""
    src = str(tmp_path / "src" / "a.wav")
    make_wav(src, secs=0.5)
    dst = tmp_path / "fav"
    os.makedirs(dst)
    make_wav(str(dst / "a.wav"), secs=1.2)

    found = materialize.find_conflicts([src], str(dst), materialize.KIND_MUSIC)

    assert len(found) == 1
    one = found[0]
    assert one.kind == materialize.KIND_MUSIC
    assert 0.3 < one.source_seconds < 0.8
    assert 1.0 < one.existing_seconds < 1.5
    assert one.source_size != one.existing_size


def test_decisions_override_the_policy_per_file(tmp_path):
    """逐个挑：选了覆盖的那份被替换，没选的那份仍旧改名为 `名字 (2)` 存两份。"""
    src = tmp_path / "src"
    dst = tmp_path / "fav"
    make_wav(str(src / "a.wav"), secs=0.5)
    make_wav(str(src / "b.wav"), secs=0.5, freq=520.0)
    os.makedirs(dst)
    make_wav(str(dst / "a.wav"), secs=1.2)
    make_wav(str(dst / "b.wav"), secs=1.2, freq=520.0)
    a_size, b_size = os.path.getsize(dst / "a.wav"), os.path.getsize(dst / "b.wav")

    res = materialize.materialize(
        [str(src / "a.wav"), str(src / "b.wav")],
        str(dst),
        materialize.KIND_MUSIC,
        decisions={"A.WAV": materialize.CONFLICT_OVERWRITE},
    )

    assert res.ok
    assert os.path.getsize(dst / "a.wav") != a_size, "选覆盖的那份该被换成新的"
    assert os.path.getsize(dst / "b.wav") == b_size, "没选覆盖的那份一个字节都不许动"
    assert os.path.isfile(dst / "b (2).wav"), "没选覆盖就该改名存两份"
    assert [os.path.basename(p) for p in res.overwritten] == ["a.wav"]
    assert len(res.renamed) == 1


def test_unknown_decision_values_fall_back_to_keeping_both(tmp_path):
    """`decisions` 里混进认不出的值时按"都留着"走 —— 覆盖只能来自用户点的那一下。"""
    src = str(tmp_path / "src" / "a.wav")
    make_wav(src, secs=0.5)
    dst = tmp_path / "fav"
    os.makedirs(dst)
    make_wav(str(dst / "a.wav"), secs=1.2)
    before = os.path.getsize(dst / "a.wav")

    res = materialize.materialize(
        [src], str(dst), materialize.KIND_MUSIC, decisions={"a.wav": "yes-please"}
    )

    assert os.path.getsize(dst / "a.wav") == before
    assert res.overwritten == [] and len(res.renamed) == 1


# ---------------------------------------------------------------- 比对框
def _button(card, text: str) -> QPushButton:
    for button in card.findChildren(QPushButton):
        if button.text() == text:
            return button
    raise AssertionError(f"这条里没有「{text}」按钮")


def test_each_choice_is_recorded_and_the_dialog_closes_when_all_are_decided(app):
    """逐个点：第一条选覆盖、第二条选都留着 → 两个决定都记下，全部决定完自动关窗。"""
    first, second = conflict("a.wav"), conflict("b.mp3")
    dialog = ConflictDialog([first, second])
    dialog.show()
    pump(app, 0.05)
    assert len(dialog.pending()) == 2
    assert tr("还有 {n} 个待决定").format(n=2) == dialog.count_label.text()

    _button(dialog._cards[0], tr("覆盖")).click()
    pump(app, 0.05)
    assert dialog.decisions == {"a.wav": materialize.CONFLICT_OVERWRITE}
    assert dialog.result() != QDialog.Accepted, "还有一条没决定，不该关窗"
    assert tr("还有 {n} 个待决定").format(n=1) == dialog.count_label.text()

    _button(dialog._cards[0], tr("不覆盖（两个都留着）")).click()
    pump(app, 0.05)
    assert dialog.decisions["b.mp3"] == materialize.CONFLICT_RENAME
    assert dialog.result() == QDialog.Accepted
    assert dialog.cancelled is False
    dialog.deleteLater()


def test_decide_all_and_cancel(app):
    """「全部覆盖」一次处理剩下的；「取消这次物化」= 这次一个文件都不拷。"""
    dialog = ConflictDialog([conflict("a.wav"), conflict("b.mp3")])
    dialog.show()
    pump(app, 0.05)
    dialog.decide_all(materialize.CONFLICT_OVERWRITE)
    assert dialog.decisions == {
        "a.wav": materialize.CONFLICT_OVERWRITE,
        "b.mp3": materialize.CONFLICT_OVERWRITE,
    }
    assert dialog.result() == QDialog.Accepted

    cancelled = ConflictDialog([conflict("c.wav")])
    cancelled.show()
    pump(app, 0.05)
    _button(cancelled, tr("取消这次物化")).click()
    pump(app, 0.05)
    assert cancelled.cancelled is True
    assert cancelled.decisions == {}, "取消了就没有任何『按这个覆盖』的决定"
    assert cancelled.result() == QDialog.Rejected
    dialog.deleteLater()
    cancelled.deleteLater()


def test_renamed_name_preview_matches_the_materialize_suffix(app):
    """「都留着」按钮上的提示写的就是落盘时真正的名字：`名字 (2).扩展名`。"""
    dialog = ConflictDialog([conflict("歌曲I.mp3")])
    assert dialog.renamed_name(conflict("歌曲I.mp3")) == "歌曲I (2).mp3"
    assert _button(dialog._cards[0], tr("不覆盖（两个都留着）")).toolTip()
    dialog.deleteLater()


# ---------------------------------------------------------------- 预览（T104）
def test_each_side_gets_a_static_waveform(app):
    """音乐冲突先给两幅整曲波形：光看"31 MB vs 28 MB"判断不了两份哪份是哪份。

    两条必须**一样高、同一个色**（振幅一样形状才可比，颜色一样才不会以为是另一首）。
    """
    peaks = np.zeros((1200, 2), dtype=np.float32)
    peaks[:, 0] = -0.35
    peaks[:, 1] = 0.35
    quieter = peaks * 0.4
    dialog = ConflictDialog(
        [conflict("a.wav")],
        previews=[{"left": {"peaks": peaks}, "right": {"peaks": quieter}}],
        wave_color="#22ced2",
    )
    dialog.show()
    pump(app, 0.1)

    boxes = dialog._cards[0].findChildren(PeakPreview)
    assert len(boxes) == 2, "左右两边都要有波形"
    assert boxes[0]._peaks is peaks and boxes[1]._peaks is quieter
    assert boxes[0]._wave_color.name() == QColor("#22ced2").name()
    assert boxes[0].height() == boxes[1].height(), "一高一矮振幅就不一样了，没法比"
    assert not dialog.grab().isNull(), "两幅波形要真的画得出来"
    dialog.deleteLater()


def test_image_conflicts_show_downscaled_thumbnails(app, tmp_path):
    """图片冲突给两张缩略图；解码时就要降采样（整张 1200 万像素解出来是白等 40 ms）。"""
    left = str(tmp_path / "src" / "a.png")
    right = str(tmp_path / "fav" / "a.png")
    make_png(left, (600, 400))
    make_png(right, (200, 300))

    left_preview = load_preview(left, materialize.KIND_IMAGE)
    right_preview = load_preview(right, materialize.KIND_IMAGE)
    assert left_preview["image"] is not None and right_preview["image"] is not None
    assert left_preview["image"].width() <= PREVIEW_THUMB[0]
    assert left_preview["image"].height() <= PREVIEW_THUMB[1]

    dialog = ConflictDialog(
        [
            conflict(
                name="a.png",
                kind=materialize.KIND_IMAGE,
                source_seconds=0.0,
                existing_seconds=0.0,
                source_pixels=(600, 400),
                existing_pixels=(200, 300),
            )
        ],
        previews=[{"left": left_preview, "right": right_preview}],
    )
    dialog.show()
    pump(app, 0.1)
    boxes = dialog._cards[0].findChildren(ThumbPreview)
    assert [box.has_image for box in boxes] == [True, True]
    assert boxes[0].height() == boxes[1].height()
    assert not dialog.grab().isNull()
    dialog.deleteLater()


def test_broken_previews_fall_back_to_the_numbers_only(app, tmp_path):
    """某一侧读不出来（标签坏 / 不是图）：卡片退回纯文字比对，框仍然能用。

    "不能因为一首歌解码失败就让人做不了决定"—— 那种时候连框都不弹才是最糟的。
    """
    missing = str(tmp_path / "没有这个文件.wav")
    assert load_preview(missing, materialize.KIND_MUSIC) == {"peaks": None}
    assert load_preview(missing, materialize.KIND_IMAGE) == {"image": None}

    dialog = ConflictDialog(
        [conflict("a.wav")],
        previews=[{"left": {"peaks": None}, "right": {"peaks": None}}],
    )
    dialog.show()
    pump(app, 0.1)
    card = dialog._cards[0]
    assert card.findChildren(PeakPreview) == [], "没数据就别摆一条空轨道（会被读成静音）"
    assert _button(card, tr("覆盖"))    # 按钮还在，决定照样能下
    assert field_rows(card.conflict)    # 数字也还在
    dialog.deleteLater()


# ---------------------------------------------------------------- 主窗口接线
@pytest.fixture()
def window(app, tmp_path):
    """一个真窗口：两首歌 + 一张图，配置与 favorites.json 都在临时目录里。"""
    i18n.set_language(i18n.ZH)
    music = tmp_path / "music"
    images = tmp_path / "img"
    make_wav(str(music / "a.wav"), secs=0.5)
    make_wav(str(music / "b.wav"), secs=0.5, freq=520.0)
    make_png(str(images / "p1.png"))

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("image_dirs", [{"path": str(images), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    pump(app, 0.2)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    yield win, music, images
    win.close()
    pump(app, 0.1)
    i18n.set_language(i18n.ZH)


def _prepare_conflict(win, tmp_path, secs=1.2):
    """把正在列表里那首收藏起来，收藏目录里先放一份**同名但内容不同**的。"""
    fav = tmp_path / "fav_music"
    track = win.playlist.tracks[0].path
    os.makedirs(fav, exist_ok=True)
    make_wav(str(fav / os.path.basename(track)), secs=secs)
    win.cfg.set("favorites_music_dir", str(fav))
    win.favorites.toggle_track(track)
    return fav, track


def _fake_dialog(decisions=None, cancelled=False):
    """`ConflictDialog` 的替身：不 exec 模态框，直接给出"用户的选择"。"""

    class _Fake:
        made = []

        def __init__(self, conflicts, parent=None, previews=None, wave_color=None):
            self.conflicts = list(conflicts)
            self.previews = list(previews or [])
            self.wave_color = wave_color
            self.decisions = dict(decisions or {})
            self.cancelled = cancelled
            _Fake.made.append(self)

        def exec(self):
            return 0

    return _Fake


def test_headless_never_opens_the_conflict_dialog(app, window, tmp_path, monkeypatch):
    """无头环境不弹框（不变量 8）：按默认"都留着"拷，目标里那份一个字节都不动。"""
    win, _music, _images = window
    fav, track = _prepare_conflict(win, tmp_path)
    before = os.path.getsize(fav / os.path.basename(track))

    import symmix.ui.main_window as mw

    monkeypatch.setattr(mw, "headless", lambda: True)
    monkeypatch.setattr(
        mw, "ConflictDialog", lambda *a, **k: pytest.fail("无头环境不许建比对框")
    )

    assert win.materialize_favorites() is True
    assert settled(app, win)

    assert os.path.getsize(fav / os.path.basename(track)) == before
    assert os.path.isfile(fav / (os.path.splitext(os.path.basename(track))[0] + " (2).wav"))


def test_choosing_overwrite_in_the_dialog_replaces_the_file(app, window, tmp_path, monkeypatch):
    """用户在框里点了「覆盖」：收藏目录里那份换成这次的版本，回执里也要说这一句。"""
    win, _music, _images = window
    fav, track = _prepare_conflict(win, tmp_path)
    name = os.path.basename(track)
    before = os.path.getsize(fav / name)

    import symmix.ui.main_window as mw

    fake = _fake_dialog({name.lower(): materialize.CONFLICT_OVERWRITE})
    monkeypatch.setattr(mw, "headless", lambda: False)
    monkeypatch.setattr(mw, "ConflictDialog", fake)

    assert win.materialize_favorites() is True
    assert settled(app, win)
    assert wait_until(app, lambda: win._scan_thread is None)
    pump(app, 0.2)

    assert fake.made, "有冲突就该弹框问一次"
    assert fake.made[0].conflicts[0].name == name
    # 框里那两幅波形是后台线程算好递进来的（主线程里整曲解码要几百毫秒）
    assert fake.made[0].previews[0]["left"]["peaks"] is not None
    assert fake.made[0].previews[0]["right"]["peaks"] is not None
    assert fake.made[0].wave_color.startswith("#"), "预览波形要用主界面那个波形色"
    assert os.path.getsize(fav / name) == os.path.getsize(track)
    assert os.path.getsize(fav / name) != before, "选了覆盖，旧的那份该被换掉"
    assert not os.path.isfile(fav / (os.path.splitext(name)[0] + " (2).wav"))
    assert "覆盖" in win.status_label.text(), f"回执要说清覆盖了几个：{win.status_label.text()!r}"


def test_cancelling_the_dialog_copies_nothing(app, window, tmp_path, monkeypatch):
    """关掉框 = 这次别拷：收藏目录原样不动，状态行说清"一个都没动"，也不起重扫。"""
    win, _music, _images = window
    fav, track = _prepare_conflict(win, tmp_path)
    name = os.path.basename(track)
    before = os.path.getsize(fav / name)

    import symmix.ui.main_window as mw

    monkeypatch.setattr(mw, "headless", lambda: False)
    monkeypatch.setattr(mw, "ConflictDialog", _fake_dialog(cancelled=True))

    assert win.materialize_favorites() is True
    assert settled(app, win)
    pump(app, 0.1)

    assert os.path.getsize(fav / name) == before
    assert not os.path.isfile(fav / (os.path.splitext(name)[0] + " (2).wav"))
    assert "取消" in win.status_label.text()
    assert win._scan_thread is None, "取消了就不该再去重扫曲库"


def test_no_conflict_means_no_dialog_at_all(app, window, tmp_path, monkeypatch):
    """收藏目录里没有同名文件：连框都不该建，直接拷。"""
    win, music, _images = window
    fav = tmp_path / "fav_music"
    win.cfg.set("favorites_music_dir", str(fav))
    win.favorites.toggle_track(win.playlist.tracks[0].path)

    import symmix.ui.main_window as mw

    monkeypatch.setattr(mw, "headless", lambda: False)
    monkeypatch.setattr(
        mw, "ConflictDialog", lambda *a, **k: pytest.fail("没有冲突就别弹框")
    )

    assert win.materialize_favorites() is True
    assert settled(app, win)

    assert os.path.isfile(fav / os.path.basename(win.playlist.tracks[0].path))


