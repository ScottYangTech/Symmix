"""第一轮：收藏里**自己**就同名的那些（T107）。

在防什么：

* **两份同名只能有一份用原名**：收藏目录是扁平的一个文件夹，`D:\\a\\歌.mp3` 和
  `E:\\b\\歌.mp3` 都收藏了以后，谁在前谁占原名、另一份悄悄变成 `歌 (2)` —— 用户既不
  知道收藏里藏着一对同名文件，也没机会说"这两个我只留一份"（他报的就是这件事）；
* **默认什么都不动**：没有决定（无头环境 / 关掉扫描）时一律"都保留"，
  **绝不替用户取消收藏**（收藏是一份白名单，见不变量 38）；
* **"只留一份"只动收藏清单**：硬盘上的源文件一个字节都不动，也不拷进收藏目录；
* **同一个名字在同一批里只能覆盖一次**：否则第二份的"覆盖"顶掉的是第一份刚拷进去的
  副本，两份收藏最后只剩一份 —— 那是程序偷偷替用户做了决定；
* **一组一页、定完就翻页**：N 份同名时对话框不能长到屏幕外面去；
* **无头环境绝不开模态框**（不变量 8）。
"""
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SYMMIX_TRASH", "0")

from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

from symmix import materialize  # noqa: E402
from symmix.config import Config  # noqa: E402
from symmix.ui import i18n  # noqa: E402
from symmix.ui.dup_dialog import SourceDupDialog, item_facts  # noqa: E402
from symmix.ui.i18n import tr  # noqa: E402
from symmix.ui.main_window import MainWindow  # noqa: E402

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
    """等三趟都跑完：查收藏内部同名（T107）→ 查冲突（T104）→ 真拷。"""
    return wait_until(
        app,
        lambda: all(
            t is None for t in (win._dup_thread, win._conflict_thread, win._materialize_thread)
        ),
    )


def dup(name: str, paths, kind: str = materialize.KIND_MUSIC):
    """拿一份数据组出 `SourceDup`（对话框只读它，不碰硬盘）。"""
    items = [
        materialize.SourceItem(
            path=str(path),
            size=100 + index,
            mtime=1000.0 + index,
            seconds=12.0 + index,
        )
        for index, path in enumerate(paths)
    ]
    return materialize.SourceDup(name=name, kind=kind, items=items)


# ---------------------------------------------------------------- 领域层
def test_find_source_duplicates_groups_by_name_case_insensitively(tmp_path):
    """文件名大小写不同也算同名（Windows 口径），组里带着比对要用的数字。"""
    first = str(tmp_path / "one" / "a.wav")
    second = str(tmp_path / "two" / "A.WAV")
    make_wav(first, secs=0.4)
    make_wav(second, secs=0.9)
    unique = str(tmp_path / "two" / "b.wav")
    make_wav(unique, secs=0.3)

    found = materialize.find_source_duplicates([first, unique, second], materialize.KIND_MUSIC)

    assert len(found) == 1, "只有 a.wav 这一组同名，b.wav 不算"
    one = found[0]
    assert [item.path for item in one.items] == [first, second], "组内顺序 = 收藏清单里的顺序"
    assert one.name.lower() == "a.wav"
    assert one.items[0].size != one.items[1].size
    assert 0.3 < one.items[0].seconds < 1.0


def test_find_source_duplicates_ignores_missing_files_and_repeats(tmp_path):
    """源文件不在了就不算一组；同一份文件被收藏两次也不算"两个同名文件"。"""
    song = str(tmp_path / "one" / "a.wav")
    make_wav(song)
    assert materialize.find_source_duplicates([song, song]) == []
    assert materialize.find_source_duplicates([song, str(tmp_path / "gone" / "a.wav")]) == []


def test_plan_sources_defaults_to_keeping_everything(tmp_path):
    """没有决定 / 认不出的决定：顺序原样、一份都不取消收藏（绝不自作主张）。"""
    first = str(tmp_path / "one" / "a.wav")
    second = str(tmp_path / "two" / "a.wav")
    other = str(tmp_path / "one" / "b.wav")

    plan = materialize.plan_sources([first, other, second])
    assert plan.ordered == [first, second, other], "同名的那两份挨在一起，其余顺序不变"
    assert plan.dropped == []

    weird = materialize.plan_sources(
        [first, other, second], {"A.WAV": {"which": second, "how": "whatever"}}
    )
    assert weird.dropped == [], "认不出的处理方式一律当「都保留」"
    assert weird.ordered == [second, first, other], "选中的那份排到同组最前（它用原名）"


def test_plan_sources_keep_one_drops_the_rest(tmp_path):
    """「只留这一份」：选中的占原名并保留收藏，其余的进 `dropped`（调用方去取消收藏）。"""
    first = str(tmp_path / "one" / "a.wav")
    second = str(tmp_path / "two" / "a.wav")

    plan = materialize.plan_sources(
        [first, second], {"a.wav": {"which": second, "how": materialize.DUP_KEEP_ONE}}
    )

    assert plan.ordered == [second]
    assert plan.dropped == [first]


def test_plan_sources_falls_back_when_the_chosen_path_is_unknown(tmp_path):
    """`which` 指的不是这一组里的文件（外部传了脏数据）：退回第一份，不抛异常。"""
    first = str(tmp_path / "one" / "a.wav")
    second = str(tmp_path / "two" / "a.wav")
    plan = materialize.plan_sources(
        [first, second],
        {"a.wav": {"which": str(tmp_path / "nope" / "a.wav"), "how": materialize.DUP_KEEP_ONE}},
    )
    assert plan.ordered == [first] and plan.dropped == [second]


def test_duplicate_sources_are_copied_under_numbered_names(tmp_path):
    """「都保留」：先到的占原名，后来的自动变成 `名字 (2)` —— 两份都在收藏目录里。"""
    first = str(tmp_path / "one" / "a.wav")
    second = str(tmp_path / "two" / "a.wav")
    make_wav(first, secs=0.4)
    make_wav(second, secs=0.9)
    target = tmp_path / "fav"

    plan = materialize.plan_sources(
        [first, second], {"a.wav": {"which": first, "how": materialize.DUP_KEEP_ALL}}
    )
    res = materialize.materialize(plan.ordered, str(target), materialize.KIND_MUSIC)

    assert res.ok
    assert os.path.isfile(target / "a.wav")
    assert os.path.isfile(target / "a (2).wav")
    assert [os.path.basename(new) for new, _orig in res.renamed] == ["a (2).wav"]


def test_overwrite_only_applies_to_the_first_copy_of_a_name(tmp_path):
    """收藏里两份同名的、用户又选了覆盖：只有第一份能覆盖目标，第二份必须改名。

    否则第二份的「覆盖」顶掉的是第一份刚拷进去的副本 —— 两份收藏最后只剩一份。
    """
    first = str(tmp_path / "one" / "a.wav")
    second = str(tmp_path / "two" / "a.wav")
    make_wav(first, secs=0.4)
    make_wav(second, secs=0.9)
    target = tmp_path / "fav"
    os.makedirs(target)
    make_wav(str(target / "a.wav"), secs=1.5)

    res = materialize.materialize(
        [first, second],
        str(target),
        materialize.KIND_MUSIC,
        decisions={"a.wav": materialize.CONFLICT_OVERWRITE},
    )

    assert res.ok
    assert [os.path.basename(p) for p in res.overwritten] == ["a.wav"]
    assert os.path.isfile(target / "a (2).wav"), "第二份要改名留下，不能被自己的前半批顶掉"


def test_find_conflicts_reports_a_shared_name_only_once(tmp_path):
    """两份同名源 vs 收藏目录里那份：只报一条 —— 决定按名字生效，摆两行会自相矛盾。"""
    first = str(tmp_path / "one" / "a.wav")
    second = str(tmp_path / "two" / "a.wav")
    make_wav(first, secs=0.4)
    make_wav(second, secs=0.9)
    target = tmp_path / "fav"
    os.makedirs(target)
    make_wav(str(target / "a.wav"), secs=1.5)

    found = materialize.find_conflicts([first, second], str(target), materialize.KIND_MUSIC)

    assert len(found) == 1
    assert found[0].name.lower() == "a.wav"


def test_find_source_duplicates_skips_names_decided_before(tmp_path):
    """上次已经定过顺序的名字不再重复问（T111）：每次物化都重解一遍预览是纯浪费。

    `known` 就是配置里的 `favorite_dup_order`（`{小写名字: [路径…]}`）。
    """
    first = str(tmp_path / "one" / "a.wav")
    second = str(tmp_path / "two" / "a.wav")
    make_wav(first, secs=0.4)
    make_wav(second, secs=0.9)

    assert materialize.find_source_duplicates([first, second]) != [], "没记录就该问一次"
    known = {"a.wav": [first, second]}
    assert materialize.find_source_duplicates([first, second], known=known) == []


def test_plan_sources_follows_the_remembered_order_and_appends_new_files(tmp_path):
    """记下的顺序优先；这次新收藏进来的同名文件接在末尾 -> 它自然拿到下一个编号。"""
    first = str(tmp_path / "one" / "a.wav")
    second = str(tmp_path / "two" / "a.wav")
    third = str(tmp_path / "three" / "a.wav")

    plan = materialize.plan_sources(
        [first, second, third], None, {"a.wav": [second, first]}
    )

    assert plan.ordered == [second, first, third], "第二份占原名，新来的排第三"
    assert plan.dropped == [], "照记录排序绝不动收藏清单"
    assert plan.order["a.wav"] == [second, first, third], "新来的要补进记录里"


def test_merge_dup_order_keeps_history_and_appends_newcomers(tmp_path):
    """合并记录：已有顺序原样保留（包括这一批没出现的路径），新路径追加在末尾。"""
    first = str(tmp_path / "one" / "a.wav")
    second = str(tmp_path / "two" / "a.wav")
    third = str(tmp_path / "three" / "a.wav")
    entries = [{"name": "a.wav", "paths": [second, first]}]

    merged = materialize.merge_dup_order(entries, {"a.wav": [second, first, third]})
    assert merged == [{"name": "a.wav", "paths": [second, first, third]}]

    # 这一批里只剩一份（别的那份暂时取消收藏了）：记录一个字都不许丢
    keep = materialize.merge_dup_order(entries, {"a.wav": [first]})
    assert keep[0]["paths"] == [second, first]
    # 脏数据不炸：整条丢掉就行
    assert materialize.merge_dup_order([{"name": "", "paths": []}, 7], {}) == []


def test_same_name_duplicates_do_not_fake_a_conflict(tmp_path):
    """收藏里两份同名的、收藏目录里已经是第一份的副本：**没有冲突**，别再问一次。

    改名只对**用原名的那一份**说话（`find_conflicts()` 同一个名字只看第一份）：
    别的同名的本来就要变成 `名字 (2)`，不需要用户为它选「覆盖 / 都留着」（T111）。
    """
    first = str(tmp_path / "one" / "a.wav")
    second = str(tmp_path / "two" / "a.wav")
    make_wav(first, secs=0.4)
    make_wav(second, secs=0.9)
    target = tmp_path / "fav"
    os.makedirs(target)
    materialize.materialize([first], str(target), materialize.KIND_MUSIC)

    assert materialize.find_conflicts(
        [first, second], str(target), materialize.KIND_MUSIC
    ) == []


# ---------------------------------------------------------------- 对话框
def _previews(counts):
    return [{"items": [{"peaks": None} for _ in range(n)]} for n in counts]


def test_dialog_pages_through_groups_and_records_decisions(app):
    """一组一页：定完第一组就翻到第二组，全部定完自动关窗，决定按小写名字记。"""
    first = dup("a.wav", [r"C:\one\a.wav", r"C:\two\a.wav"])
    second = dup("b.mp3", [r"C:\one\b.mp3", r"C:\two\b.mp3"])
    dialog = SourceDupDialog([first, second], previews=_previews([2, 2]))
    dialog.show()
    pump(app, 0.05)

    assert dialog.stack.count() == 2, "两组就该两页"
    assert dialog.count_label.text() == tr(
        "第 {index} 组 / 共 {total} 组（还有 {left} 组待决定）"
    ).format(index=1, total=2, left=2)

    page = dialog.current_page()
    assert page.selected == first.paths[0], "默认选收藏清单里的第一份"
    page.cards[1].button.click()
    pump(app, 0.05)
    assert page.selected == first.paths[1]
    assert page.cards[1].selected is True and page.cards[0].selected is False

    dialog.keep_one_button.click()
    pump(app, 0.05)
    assert dialog.decisions["a.wav"] == {
        "which": first.paths[1],
        "how": materialize.DUP_KEEP_ONE,
    }
    assert dialog.result() != QDialog.Accepted, "还有一组没定，不该关窗"
    assert dialog.current_page().dup is second
    assert dialog.count_label.text() == tr(
        "第 {index} 组 / 共 {total} 组（还有 {left} 组待决定）"
    ).format(index=2, total=2, left=1)

    dialog.keep_all_button.click()
    pump(app, 0.05)
    assert dialog.decisions["b.mp3"]["how"] == materialize.DUP_KEEP_ALL
    assert dialog.result() == QDialog.Accepted
    assert dialog.cancelled is False
    dialog.deleteLater()


def test_four_cards_wrap_onto_a_second_row(app):
    """一份名字有 4 份文件时卡片折行下移（框不会横向长到屏幕外面去）。"""
    group = dup("a.wav", [rf"C:\{index}\a.wav" for index in range(4)])
    dialog = SourceDupDialog([group], previews=_previews([4]))
    dialog.show()
    pump(app, 0.1)

    cards = dialog.current_page().cards
    assert len(cards) == 4
    assert cards[0].y() == cards[1].y() == cards[2].y(), "前三张一排"
    assert cards[3].y() > cards[0].y(), "第四张要折到下一排"
    dialog.deleteLater()


def test_keep_all_rest_finishes_the_queue_without_touching_favorites(app):
    """「剩下的都按『都保留』」一次处理完剩下的组，每组都取第一份占原名。"""
    groups = [dup("a.wav", [r"C:\one\a.wav", r"C:\two\a.wav"]),
              dup("b.wav", [r"C:\one\b.wav", r"C:\two\b.wav"]),
              dup("c.wav", [r"C:\one\c.wav", r"C:\two\c.wav"])]
    dialog = SourceDupDialog(groups, previews=_previews([2, 2, 2]))
    dialog.show()
    pump(app, 0.05)

    dialog.keep_all_rest()

    assert sorted(dialog.decisions) == ["a.wav", "b.wav", "c.wav"]
    assert all(one["how"] == materialize.DUP_KEEP_ALL for one in dialog.decisions.values())
    assert dialog.decisions["b.wav"]["which"] == groups[1].paths[0]
    assert dialog.result() == QDialog.Accepted
    dialog.deleteLater()


def test_cancel_records_nothing(app):
    """关掉框 = 这次别拷：没有任何决定被记下，`cancelled` 为真。"""
    dialog = SourceDupDialog([dup("a.wav", [r"C:\one\a.wav", r"C:\two\a.wav"])])
    dialog.show()
    pump(app, 0.05)
    _button(dialog, tr("取消这次物化")).click()
    pump(app, 0.05)

    assert dialog.cancelled is True
    assert dialog.decisions == {}
    assert dialog.result() == QDialog.Rejected
    dialog.deleteLater()


def _button(parent, text: str):
    from PySide6.QtWidgets import QPushButton

    for button in parent.findChildren(QPushButton):
        if button.text() == text:
            return button
    raise AssertionError(f"这个框里没有「{text}」按钮")


def test_english_dialog_is_wide_enough_for_its_button_row(app):
    """英文那排按钮比中文宽一倍：框的最小宽度必须够它，最右边那颗不许被裁掉。

    用户看到的就是"Cancel thi…"——一排控件放不下时 `QHBoxLayout` 会静默压窄（§5-A），
    所以最小宽度按 `minimumSizeHint()` 抬上去，而不是只写死 900。
    """
    i18n.set_language(i18n.EN)
    dialog = SourceDupDialog([dup("a.wav", [r"C:\one\a.wav", r"C:\two\a.wav"])])
    try:
        dialog.show()
        pump(app, 0.05)
        assert dialog.minimumWidth() >= dialog.minimumSizeHint().width()
        assert dialog.width() >= dialog.minimumSizeHint().width(), "框本身也得够宽"
    finally:
        dialog.deleteLater()
        i18n.set_language(i18n.ZH)


def test_item_facts_uses_the_same_fields_as_the_conflict_dialog(app):
    """音乐看时长、图片看分辨率 / 动图帧数；读不出来的项不摆（别写一行"未知"）。"""
    song = materialize.SourceItem(path=r"C:\a.wav", size=2048, mtime=1000.0, seconds=12.5)
    rows = item_facts(song, materialize.KIND_MUSIC)
    assert [row[0] for row in rows] == [tr("文件大小"), tr("修改日期"), tr("时长")]

    silent = materialize.SourceItem(path=r"C:\a.wav", size=2048, mtime=1000.0, seconds=0.0)
    assert tr("时长") not in [row[0] for row in item_facts(silent, materialize.KIND_MUSIC)]

    pic = materialize.SourceItem(
        path=r"C:\a.gif", size=4096, mtime=1000.0, pixels=(640, 480), frames=12
    )
    names = [row[0] for row in item_facts(pic, materialize.KIND_IMAGE)]
    assert names == [tr("文件大小"), tr("修改日期"), tr("分辨率"), tr("动图帧数")]


# ---------------------------------------------------------------- 主窗口接线
@pytest.fixture()
def window(app, tmp_path):
    """一个真窗口：两首歌，配置与 favorites.json 都在临时目录里。"""
    i18n.set_language(i18n.ZH)
    music = tmp_path / "music"
    make_wav(str(music / "a.wav"), secs=0.4)
    make_wav(str(music / "b.wav"), secs=0.4, freq=520.0)

    cfg_path = str(tmp_path / "config.json")
    cfg = Config(cfg_path)
    cfg.set("music_dirs", [{"path": str(music), "enabled": True}])
    cfg.set("volume", 0.0)
    cfg.save()

    win = MainWindow(Config(cfg_path))
    win.resize(1200, 680)
    win.show()
    pump(app, 0.2)
    assert wait_until(app, lambda: win._scan_thread is None and win._last_counts is not None)
    yield win, tmp_path
    win.close()
    pump(app, 0.1)
    i18n.set_language(i18n.ZH)


def _two_same_names(win, tmp_path):
    """两首同名歌（不同目录、内容不同）都收藏起来，返回 `([两份路径], 收藏目录)`。

    两份都放在**已配置的音乐目录里面**（`music/lib1`、`music/lib2`）：物化只拷
    "现在还能看到"的收藏（T108），把文件放在目录清单外就等于它们已经不在
    「我的收藏」里了 —— 那是另一条用例在验的事。
    """
    one = str(tmp_path / "music" / "lib1" / "歌.wav")
    two = str(tmp_path / "music" / "lib2" / "歌.wav")
    make_wav(one, secs=0.4)
    make_wav(two, secs=1.0)
    fav = tmp_path / "fav_music"
    win.cfg.set("favorites_music_dir", str(fav))
    win.favorites.toggle_track(one)
    win.favorites.toggle_track(two)
    return [one, two], fav


def _fake_dup_dialog(decisions=None, cancelled=False):
    """`SourceDupDialog` 的替身：不 exec 模态框，直接给出"用户的选择"。"""

    class _Fake:
        made = []

        def __init__(self, dups, parent=None, previews=None, wave_color=None):
            self.dups = list(dups)
            self.previews = list(previews or [])
            self.wave_color = wave_color
            self.decisions = dict(decisions or {})
            self.cancelled = cancelled
            _Fake.made.append(self)

        def exec(self):
            return 0

    return _Fake


def test_headless_keeps_both_copies_and_numbers_the_second(app, window, tmp_path, monkeypatch):
    """无头环境不弹框（不变量 8）：两份都留着，第二份拷成 `歌 (2).wav`，收藏一条不动。"""
    win, _tmp = window
    paths, fav = _two_same_names(win, tmp_path)

    import symmix.ui.main_window as mw

    monkeypatch.setattr(mw, "headless", lambda: True)
    monkeypatch.setattr(
        mw, "SourceDupDialog", lambda *a, **k: pytest.fail("无头环境不许建第一轮的框")
    )

    assert win.materialize_favorites() is True
    assert settled(app, win)

    assert sorted(p.name for p in fav.iterdir()) == ["歌 (2).wav", "歌.wav"]
    assert len(win.favorites.track_paths()) == 2, "没问过用户，一份都不许取消收藏"
    assert all(os.path.isfile(path) for path in paths)


def test_choosing_keep_one_unfavorites_the_other_copy(app, window, tmp_path, monkeypatch):
    """「保留这一份，其余取消收藏」：只拷选中的那份，另一份退出收藏、文件原样不动。"""
    win, _tmp = window
    (one, two), fav = _two_same_names(win, tmp_path)

    import symmix.ui.main_window as mw

    fake = _fake_dup_dialog({"歌.wav": {"which": two, "how": materialize.DUP_KEEP_ONE}})
    monkeypatch.setattr(mw, "headless", lambda: False)
    monkeypatch.setattr(mw, "SourceDupDialog", fake)

    assert win.materialize_favorites() is True
    assert settled(app, win)
    assert wait_until(app, lambda: win._scan_thread is None)
    pump(app, 0.2)

    assert fake.made, "收藏里有同名就该弹一次框"
    assert fake.made[0].dups[0].name.lower() == "歌.wav"
    assert fake.made[0].previews and fake.made[0].previews[0]["items"], "每一份都要有预览"
    assert fake.made[0].wave_color.startswith("#"), "预览波形用主界面那个波形色"

    assert win.favorites.track_paths() == [two], "只留一份：另一份要从收藏里去掉"
    assert os.path.isfile(fav / "歌.wav")
    assert not os.path.isfile(fav / "歌 (2).wav"), "取消收藏的那份不该被拷进去"
    assert os.path.getsize(fav / "歌.wav") == os.path.getsize(two)
    assert os.path.isfile(one), "硬盘上的源文件一个字节都不许动"
    assert "去掉" in win.status_label.text(), f"回执要说清取消了收藏：{win.status_label.text()!r}"


def test_cancelling_the_first_round_copies_nothing(app, window, tmp_path, monkeypatch):
    """关掉第一轮的框 = 这次别拷：收藏清单与收藏目录都原样不动。"""
    win, _tmp = window
    _paths, fav = _two_same_names(win, tmp_path)

    import symmix.ui.main_window as mw

    monkeypatch.setattr(mw, "headless", lambda: False)
    monkeypatch.setattr(mw, "SourceDupDialog", _fake_dup_dialog(cancelled=True))

    assert win.materialize_favorites() is True
    assert settled(app, win)
    pump(app, 0.1)

    assert not fav.exists() or not any(fav.iterdir()), "取消了就一个文件都不该拷"
    assert len(win.favorites.track_paths()) == 2
    assert "取消" in win.status_label.text()
    assert win._scan_thread is None, "取消了就不该再去重扫曲库"


def test_no_duplicates_never_opens_the_first_round(app, window, tmp_path, monkeypatch):
    """收藏里没有同名的：连第一轮的框都不该建，直接进第二轮 / 拷贝。"""
    win, tmp_path = window
    fav = tmp_path / "fav_music"
    win.cfg.set("favorites_music_dir", str(fav))
    for track in win.playlist.tracks:
        win.favorites.toggle_track(track.path)

    import symmix.ui.main_window as mw

    monkeypatch.setattr(mw, "headless", lambda: False)
    monkeypatch.setattr(
        mw, "SourceDupDialog", lambda *a, **k: pytest.fail("没有同名就别弹框")
    )

    assert win.materialize_favorites() is True
    assert settled(app, win)

    assert len(list(fav.iterdir())) == len(win.playlist.tracks)


def test_second_materialize_reuses_the_remembered_order(app, window, tmp_path, monkeypatch):
    """第一次定过的同名顺序记进配置，第二次物化不再弹框；新来的同名文件接在后面（T111）。

    用户报的：收藏里 3 份同名文件，第一次比对完选了「都保留」，**下次物化还会再比一次**
    —— 这次要解 3 幅波形，下次再解 3 幅，纯属浪费。现在第一次定完就把顺序记进
    `favorite_dup_order`，之后照记录拷；后来又收藏进一个同名的，直接排到末尾
    （目标目录里已有的 `歌.wav` / `歌 (2).wav` 不动，它自然变成 `歌 (3).wav`）。
    """
    win, _tmp = window
    (one, two), fav = _two_same_names(win, tmp_path)

    import symmix.ui.main_window as mw

    monkeypatch.setattr(mw, "headless", lambda: True)
    assert win.materialize_favorites() is True
    assert settled(app, win)

    stored = {entry["name"]: entry["paths"] for entry in win.cfg.get("favorite_dup_order")}
    assert stored["歌.wav"] == [one, two], "第一次物化要把定下的顺序记进配置"
    assert sorted(p.name for p in fav.iterdir()) == ["歌 (2).wav", "歌.wav"]

    # 再收藏进一个同名文件：记录里有这个名字，不该再问，直接排在末尾拿 (3)
    three = str(tmp_path / "music" / "lib3" / "歌.wav")
    make_wav(three, secs=1.4)
    win.favorites.toggle_track(three)
    monkeypatch.setattr(mw, "headless", lambda: False)
    monkeypatch.setattr(
        mw, "SourceDupDialog", lambda *a, **k: pytest.fail("定过的同名顺序不该再问")
    )
    monkeypatch.setattr(
        mw, "ConflictDialog", lambda *a, **k: pytest.fail("同一份副本不该算冲突")
    )

    assert win.materialize_favorites() is True
    assert settled(app, win)

    assert sorted(p.name for p in fav.iterdir()) == [
        "歌 (2).wav",
        "歌 (3).wav",
        "歌.wav",
    ], "第三份要接成 (3)，不是重新从 (2) 开始"
    stored = {entry["name"]: entry["paths"] for entry in win.cfg.get("favorite_dup_order")}
    assert stored["歌.wav"] == [one, two, three]
    assert len(win.favorites.track_paths()) == 3, "照记录排序绝不动收藏清单"

