"""配置 / 扫描 / 曲库的单元测试。"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

from symmix import scanner  # noqa: E402
from symmix.config import DEFAULTS, Config  # noqa: E402
from symmix.library import TagCache, build_tracks  # noqa: E402

VERSION = int(DEFAULTS["version"])          # 跟着 `config.py` 走，免得每升一次版本改三处断言


# ---------------------------------------------------------------- 配置
def test_config_defaults_and_roundtrip():
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "config.json")
    cfg = Config(path)
    assert cfg.get("play_mode") == "shuffle"
    assert cfg.paths("music") == []

    cfg.set("music_dirs", [{"path": r"D:\m", "enabled": True},
                           {"path": r"D:\n", "enabled": False}])
    cfg.set("volume", 0.5)
    cfg.save()

    again = Config(path)
    assert again.paths("music") == [r"D:\m", r"D:\n"]
    assert again.paths("music", enabled_only=True) == [r"D:\m"]
    assert abs(again.get("volume") - 0.5) < 1e-6


def test_config_tolerates_broken_file():
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "config.json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("{ this is not json")
    cfg = Config(path)
    assert cfg.get("play_mode") == "shuffle"


def test_config_ignores_wrong_types():
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "config.json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write('{"volume": "loud", "image_interval": 5, "play_mode": 3}')
    cfg = Config(path)
    assert cfg.get("volume") == 0.85
    assert cfg.get("image_interval") == 5
    assert cfg.get("play_mode") == "shuffle"


def test_set_enabled():
    tmp = tempfile.mkdtemp()
    cfg = Config(os.path.join(tmp, "c.json"))
    cfg.set_paths("image", [r"D:\a", r"D:\b"])
    cfg.set_enabled("image", r"D:\a", False)
    assert cfg.paths("image", enabled_only=True) == [r"D:\b"]


def test_remove_paths_and_prune_missing():
    tmp = tempfile.mkdtemp()
    alive = os.path.join(tmp, "alive")
    os.makedirs(alive)
    gone = os.path.join(tmp, "gone")

    cfg = Config(os.path.join(tmp, "c.json"))
    cfg.set_paths("music", [alive, gone])
    cfg.set_paths("image", [gone])

    assert cfg.prune_missing() == {"music": [gone], "image": [gone]}
    assert cfg.paths("music") == [alive]
    assert cfg.paths("image") == []
    # 再跑一次没有变化
    assert cfg.prune_missing() == {"music": [], "image": []}

    cfg.set_paths("image", [alive, gone])
    assert cfg.remove_paths("image", [os.path.join(tmp, "不存在")]) == []
    assert len(cfg.entries("image")) == 2
    assert cfg.remove_paths("image", [gone.upper()]) == [gone]


def test_config_default_session_keys():
    cfg = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
    assert cfg.get("last_track") == ""
    assert cfg.get("last_position") == 0.0
    assert cfg.get("last_image") == ""
    assert cfg.get("image_transition") == "random"


def test_config_migrates_v1_transition_to_random():
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "config.json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write('{"version": 1, "image_transition": "fade", "volume": 0.4}')
    cfg = Config(path)
    assert cfg.get("image_transition") == "random"
    assert cfg.get("version") == VERSION
    assert abs(cfg.get("volume") - 0.4) < 1e-6
    # 从 v1 直接升上来的配色也是「随机」（v5 -> v6 那一步）
    assert cfg.get("viz_color_wave") == cfg.get("viz_color_bar") == cfg.get("ui_accent") == "random"
    # 已经升级过的配置不再被改写
    cfg.set("image_transition", "blinds")
    cfg.save()
    again = Config(path)
    assert again.get("image_transition") == "blinds"


def test_config_migrates_v22_kenburns_to_fade():
    """v22 → v23：Ken Burns 已删除（T143），旧配置里选着它的一律迁到淡入淡出。

    其它切换模式（blinds / random）原样保留；升级过的配置不再被改写。
    """
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "config.json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write('{"version": 22, "image_transition": "kenburns"}')
    cfg = Config(path)
    assert cfg.get("image_transition") == "fade"
    assert cfg.get("version") == VERSION

    cfg.set("image_transition", "blinds")
    cfg.save()
    again = Config(path)
    assert again.get("image_transition") == "blinds"

    kept = os.path.join(tmp, "kept.json")
    with open(kept, "w", encoding="utf-8") as fh:
        fh.write('{"version": 22, "image_transition": "random"}')
    assert Config(kept).get("image_transition") == "random"


def test_config_migrates_v3_scope_to_spectrum():
    """默认可视化从 A（示波器）换成 B（频谱，向 Winamp 致敬，T71）。

    规则和老配色那条一致：只动**还停在老默认值 `scope`** 的配置 —— 特意选了 A 的
    用户程序分不出来，按产品默认走（随时能在设置窗口改回 A）；写坏的值也顺手夹回来。
    """
    tmp = tempfile.mkdtemp()

    default = Config(os.path.join(tmp, "default.json"))
    assert default.get("viz_mode") == "spectrum", "出厂默认必须是 B 频谱"

    path = os.path.join(tmp, "v3.json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write('{"version": 3, "viz_mode": "scope"}')
    cfg = Config(path)
    assert cfg.get("viz_mode") == "spectrum"
    assert cfg.get("version") == VERSION

    # 已经是 v4 的配置：用户自己挑的 A 不许再被改掉
    path2 = os.path.join(tmp, "v4.json")
    with open(path2, "w", encoding="utf-8") as fh:
        fh.write('{"version": 4, "viz_mode": "scope"}')
    assert Config(path2).get("viz_mode") == "scope"


def test_config_migrates_v4_interval_to_four_seconds():
    """图片切换间隔的默认值 8 秒 → 4 秒（用户："4 秒换图的感觉很好，8 秒太长"）。

    规则和前面几次改默认值一致：只动**还停在老默认值 8.0** 的配置。
    自己调过 6 / 30 秒的用户程序分不出来，按产品默认走（随时能在设置窗口改回去）；
    而已经调到别的值的，那是用户的选择，一个字都不许碰。
    """
    tmp = tempfile.mkdtemp()

    fresh = Config(os.path.join(tmp, "fresh.json"))
    assert fresh.get("image_interval") == 4.0, "出厂默认必须是 4 秒一张"

    path = os.path.join(tmp, "v4_default.json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write('{"version": 4, "image_interval": 8.0}')
    cfg = Config(path)
    assert cfg.get("image_interval") == 4.0
    assert cfg.get("version") == VERSION

    # 自己调过的间隔（这里 30 秒）一律保留
    path2 = os.path.join(tmp, "v4_custom.json")
    with open(path2, "w", encoding="utf-8") as fh:
        fh.write('{"version": 4, "image_interval": 30.0}')
    assert Config(path2).get("image_interval") == 30.0

    # 已经在 v5 上、用户又改回 8 秒的：不许再被"迁移"成 4 秒
    path3 = os.path.join(tmp, "v5.json")
    with open(path3, "w", encoding="utf-8") as fh:
        fh.write('{"version": 5, "image_interval": 8.0}')
    assert Config(path3).get("image_interval") == 8.0


def test_config_migrates_v11_to_lyrics_script_and_drops_global_delay():
    """v11 → v12 的字形键 + v19 → v20 收窄 + v20 → v21 删掉全局时间偏移（T119/T135/T136）。

    字形只管本机生成的歌词，默认简体；旧配置里的空值 / 坏值一律回简体，
    用户已经选过的 "traditional" 原样保留 —— 迁移只改配置，绝不批量重写歌词文件。
    全局时间偏移 `lyrics_delay` 已整项删除：旧配置里的值直接丢掉，留着也没人读。
    """
    tmp = tempfile.mkdtemp()

    fresh = Config(os.path.join(tmp, "fresh.json"))
    assert fresh.get("lyrics_script") == "simplified"
    assert "lyrics_delay" not in DEFAULTS
    assert fresh.get("lyrics_delay") is None
    assert fresh.get("version") == VERSION

    path = os.path.join(tmp, "v11.json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write('{"version": 11, "lyrics_delay": 30}')
    cfg = Config(path)
    assert cfg.get("lyrics_delay") is None          # 旧键被迁移删掉
    assert "lyrics_delay" not in cfg.data
    assert cfg.get("lyrics_script") == "simplified"
    assert cfg.get("version") == VERSION

    # v12 里用户自己调的偏移 / 繁体：偏移删掉，繁体保留
    path2 = os.path.join(tmp, "v12.json")
    with open(path2, "w", encoding="utf-8") as fh:
        fh.write('{"version": 12, "lyrics_delay": 2.5, "lyrics_script": "traditional"}')
    again = Config(path2)
    assert again.get("lyrics_delay") is None
    assert again.get("lyrics_script") == "traditional"

    # 写坏的偏移 / 字形：偏移删掉，字形退回默认简体
    path3 = os.path.join(tmp, "v11_bad.json")
    with open(path3, "w", encoding="utf-8") as fh:
        fh.write('{"version": 11, "lyrics_delay": "oops", "lyrics_script": 42}')
    broken = Config(path3)
    assert broken.get("lyrics_delay") is None
    assert broken.get("lyrics_script") == "simplified"

    # v19 → v20：旧的「保持原样」空值 / 认不出的值回简体；繁体保留
    path4 = os.path.join(tmp, "v19_empty.json")
    with open(path4, "w", encoding="utf-8") as fh:
        fh.write('{"version": 19, "lyrics_script": ""}')
    assert Config(path4).get("lyrics_script") == "simplified"

    path5 = os.path.join(tmp, "v19_trad.json")
    with open(path5, "w", encoding="utf-8") as fh:
        fh.write('{"version": 19, "lyrics_script": "traditional"}')
    assert Config(path5).get("lyrics_script") == "traditional"

    path6 = os.path.join(tmp, "v19_bad.json")
    with open(path6, "w", encoding="utf-8") as fh:
        fh.write('{"version": 19, "lyrics_script": "bogus"}')
    assert Config(path6).get("lyrics_script") == "simplified"

    # 已经是 v20 的配置：旧键也在升到 v21 时清掉
    path7 = os.path.join(tmp, "v20_delay.json")
    with open(path7, "w", encoding="utf-8") as fh:
        fh.write('{"version": 20, "lyrics_delay": 1.5, "lyrics_script": "traditional"}')
    upgraded = Config(path7)
    assert upgraded.get("version") == VERSION
    assert "lyrics_delay" not in upgraded.data
    assert upgraded.get("lyrics_script") == "traditional"


# ---------------------------------------------------------------- 扫描
def _touch(path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(b"0" * 16)


def test_supported_extensions_detected():
    assert ".mp3" in scanner.SUPPORTED_AUDIO_EXTS
    assert ".flac" in scanner.SUPPORTED_AUDIO_EXTS
    assert ".wav" in scanner.SUPPORTED_AUDIO_EXTS
    assert ".m4a" not in scanner.SUPPORTED_AUDIO_EXTS
    assert ".jpg" in scanner.SUPPORTED_IMAGE_EXTS
    assert ".heic" not in scanner.SUPPORTED_IMAGE_EXTS


def test_scan_audio_filters_and_counts_unsupported():
    root = tempfile.mkdtemp()
    _touch(os.path.join(root, "a.mp3"))
    _touch(os.path.join(root, "b.FLAC"))
    _touch(os.path.join(root, "cover.jpg"))
    _touch(os.path.join(root, "sub", "c.wav"))
    _touch(os.path.join(root, "sub", "bad.m4a"))
    _touch(os.path.join(root, "bad2.wma"))

    result = scanner.scan_audio(root)
    names = sorted(os.path.basename(p) for p in result.files)
    assert names == ["a.mp3", "b.FLAC", "c.wav"]
    assert len(result.unsupported) == 2
    msg = result.message("音乐")
    assert "可播放音乐 3 个" in msg
    assert "不支持" in msg
    assert ".m4a" in msg or ".wma" in msg


def test_scan_images_filters():
    root = tempfile.mkdtemp()
    _touch(os.path.join(root, "1.jpg"))
    _touch(os.path.join(root, "2.PNG"))
    _touch(os.path.join(root, "3.heic"))
    _touch(os.path.join(root, "4.txt"))
    result = scanner.scan_images(root)
    assert sorted(os.path.basename(p) for p in result.files) == ["1.jpg", "2.PNG"]
    assert [os.path.basename(p) for p in result.unsupported] == ["3.heic"]


def test_scan_many_dedupes():
    a = tempfile.mkdtemp()
    b = tempfile.mkdtemp()
    _touch(os.path.join(a, "x.mp3"))
    _touch(os.path.join(b, "y.mp3"))
    merged = scanner.scan_many([a, b, a], "music")
    assert len(merged.files) == 2


# ---------------------------------------------------------------- 曲库
def test_build_tracks_and_cache():
    root = tempfile.mkdtemp()
    music = os.path.join(root, "m")
    os.makedirs(music)
    sr = 22050
    data = (np.sin(np.arange(sr) / 20.0) * 0.3).astype(np.float32)
    wav = os.path.join(music, "hello world.wav")
    sf.write(wav, np.stack([data, data], axis=1), sr)

    cache = TagCache(os.path.join(root, "cache.json"))
    tracks = build_tracks([wav], cache)
    assert len(tracks) == 1
    assert tracks[0].title == "hello world"
    assert tracks[0].duration > 0.5

    # 第二次走缓存
    cache2 = TagCache(os.path.join(root, "cache.json"))
    tracks2 = build_tracks([wav], cache2)
    assert tracks2[0].title == tracks[0].title


def test_tag_cache_save_failure_leaves_no_tmp_file():
    """保存失败（同名目录 / 被占用）时不能在程序目录里留下 .cache-*.tmp。

    这种临时文件曾经真的漏进过仓库根目录（`git status` 里凭空多一个 .cache-xxxx.tmp）。
    """
    root = tempfile.mkdtemp()
    target = os.path.join(root, "cache.json")
    os.makedirs(target)                       # 占位成目录：os.replace 必然失败
    cache = TagCache(target)
    cache.data["x"] = {"mtime": 1, "size": 1, "title": "t"}
    cache._dirty = True
    cache.save()
    assert os.listdir(root) == ["cache.json"], "写入失败时应该顺手删掉临时文件"


def test_scan_skips_hidden_dirs():
    root = tempfile.mkdtemp()
    _touch(os.path.join(root, ".hidden", "x.mp3"))
    _touch(os.path.join(root, "__pycache__", "y.mp3"))
    _touch(os.path.join(root, "ok.mp3"))
    result = scanner.scan_audio(root)
    assert [os.path.basename(p) for p in result.files] == ["ok.mp3"]


# ---------------------------------------------------------------- 打包成 exe
def test_app_dir_points_at_the_exe_when_frozen():
    """打包成 exe 后，配置必须写在**exe 旁边**。

    防的是这个坑：PyInstaller 单文件模式把代码解压到 %TEMP%\\_MEIxxxx 再运行，
    `__file__` 指着那个临时目录 —— 照着它写 config.json，每次启动都从零开始
    （目录清单、音量、主题全丢），用户看到的是"设置永远保存不上"（T41）。
    """
    from symmix import config as config_mod

    had_frozen = hasattr(sys, "frozen")
    old_frozen = getattr(sys, "frozen", None)
    old_exe = sys.executable
    try:
        sys.frozen = True
        sys.executable = os.path.join("D:" + os.sep, "Apps", "Symmix", "Symmix.exe")
        assert config_mod.app_dir() == os.path.join("D:" + os.sep, "Apps", "Symmix")
    finally:
        sys.executable = old_exe
        if had_frozen:
            sys.frozen = old_frozen
        else:
            del sys.frozen


def test_app_dir_is_the_project_root_in_source_mode():
    """源码运行时仍然是项目根（`config.json` 就在 main.py 旁边，便携）。"""
    from symmix import config as config_mod

    assert config_mod.APP_DIR == config_mod.app_dir()
    assert os.path.isdir(os.path.join(config_mod.app_dir(), "symmix"))


def test_user_data_defaults_live_under_data_dir(tmp_path):
    """用户交互数据（备注 / 收藏 / 歌词 / 标签备份）默认都在 `<程序目录>\\data\\` 下。"""
    from symmix import config as config_mod
    from symmix import favorites as fav_mod
    from symmix import lyrics_store as lyr_mod
    from symmix import notes as notes_mod
    from symmix import tagfix as tagfix_mod

    assert config_mod.data_dir() == os.path.join(config_mod.app_dir(), "data")
    assert config_mod.data_dir(str(tmp_path)) == os.path.join(str(tmp_path), "data")
    assert notes_mod.Notes().path == os.path.join(config_mod.data_dir(), "notes.json")
    assert fav_mod.Favorites().path == os.path.join(config_mod.data_dir(), "favorites.json")
    assert lyr_mod.LyricsStore().root == os.path.abspath(
        os.path.join(config_mod.data_dir(), "lyrics")
    )
    assert tagfix_mod.BACKUP_DIR == os.path.join(config_mod.data_dir(), "tagfix_backup")


def test_selftest_flag_is_only_read_from_the_command_line():
    """`Symmix.exe --selftest` 是打包后的自检开关，别被随便一个参数误触发。"""
    import main as entry

    assert entry._selftest_requested(["--selftest"]) is True
    assert entry._selftest_requested([]) is False
    assert entry._selftest_requested(["--selftest=1"]) is False


def test_exe_version_resource_matches_app_version():
    """exe 的版本资源（右键属性里看到的）必须和 `symmix.__version__` 一致。

    两处各写一份版本号，改一处忘另一处，用户看到的 exe 属性就会永远停在旧版本，
    报 bug 时也没法确认他手上是哪一版。这里直接比对三个数字。
    """
    import re

    from symmix import __version__

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "assets", "version_info.txt"), encoding="utf-8") as fh:
        text = fh.read()
    nums = re.search(
        r"filevers=\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)", text
    )
    assert nums, "version_info.txt 里找不到 filevers=(...)"
    packed = "%s.%s.%s" % nums.groups()[:3]
    assert packed == __version__, (packed, __version__)


def test_exe_version_resource_is_english_only():
    """exe 属性里的元数据只许有一张**纯英文**语言表。

    症状（T52）：属性页里的「文件说明」永远是英文
    `Symmix - local music player + photo wall`，中文那句明明写进了资源却怎么都不显示。
    实测发现 Windows 只读 `VarFileInfo\\Translation` 的**第一条**、不按界面语言协商
    （同一份 exe 换成 `[2052,1033]` 才变中文，换表格排列顺序毫无影响），
    所以"英文在前兜底、中文在后"= 全世界都显示英文，中文表是陪跑；
    而把中文放第一条，英文 / 日文 / 德文系统又会变成一串方块。
    于是只留一张 en-US 表：谁打开都读到同一句 ASCII，既看得懂又不会出现方块，
    「语言」那行也只写「英语(美国)」，不再假装支持中文。
    """
    import re

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "assets", "version_info.txt"), encoding="utf-8") as fh:
        text = fh.read()

    tables = re.findall(r"StringTable\(\s*u'([0-9a-fA-F]{8})'", text)
    assert tables == ["040904b0"], tables  # 只许一张 en-US 表

    descs = re.findall(r"FileDescription',\s*u'([^']*)'", text)
    assert len(descs) == 1, descs  # 多写一条就是"永远不会显示"的死文案
    assert descs[0].isascii(), descs[0]
    assert descs[0].lower().startswith("symmix"), descs[0]

    # 所有字符串值都得纯 ASCII：夹一个全角标点 / 中文，没字体的系统上就是方块
    values = re.findall(r"StringStruct\(\s*u'[^']*',\s*u'([^']*)'\)", text)
    assert values, "找不到任何 StringStruct"
    bad = [v for v in values if not v.isascii()]
    assert not bad, bad

    # Translation 只登记 en-US / Unicode，和唯一那张表一致
    trans = re.search(r"VarStruct\(u'Translation',\s*\[([^\]]*)\]", text)
    assert trans, "找不到 Translation 列表"
    ids = [int(x) for x in re.findall(r"\d+", trans.group(1))]
    assert ids == [1033, 1200], ids

