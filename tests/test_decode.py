"""解码路径的回归测试（「示例标题D / 示例标题C 无法解码」）。

两个踩过的坑：
1. `miniaudio.decode_file(path)` 在 Windows 上把路径按 UTF-8 交给 ANSI 文件接口，
   路径里只要带中文就返回 -1 —— 中文曲库等于永远走不到 miniaudio 快路径；
2. 有些 mp3 尾部带垃圾（多余 ID3v1、0xAA 填充、最后一帧被截断），libsndfile 会直接
   抛 `Unspecified internal error.`，而这些文件 mpg123 能正常解出完整时长。

所以 decode_audio 必须：自己读字节走 miniaudio 内存解码；两个解码器都挂了才报错，
并且把两边的错误一起写进提示里。
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402

from symmix import engine as engine_mod  # noqa: E402

pytest.importorskip("miniaudio")


def make_mp3(path: str, seconds: float = 1.0, sr: int = 44100) -> None:
    t = np.arange(int(sr * seconds)) / float(sr)
    sig = (np.sin(2 * np.pi * 440.0 * t) * 0.3).astype(np.float32)
    sf.write(path, np.stack([sig, sig], axis=1), sr, format="MP3")


class BrokenSoundfile:
    """假 libsndfile：任何读取都抛真实的那句错。"""

    LibsndfileError = RuntimeError

    def read(self, *args, **kwargs):
        raise RuntimeError("Unspecified internal error.")


def test_decode_works_on_chinese_path_even_if_libsndfile_fails(tmp_path, monkeypatch):
    """核心回归：中文路径 + libsndfile 报错时，仍然要能解出音频。

    旧代码用 `miniaudio.decode_file(path)`，中文路径必失败 -> 退回 libsndfile ->
    用户看到「无法解码：Unspecified internal error.」。
    """
    path = str(tmp_path / "示例艺术家-示例标题D 128kbps.mp3")
    make_mp3(path, 1.0)
    monkeypatch.setattr(engine_mod, "sf", BrokenSoundfile())

    pcm, sr = engine_mod.decode_audio(path)

    assert sr == 44100
    assert pcm.dtype == np.int16 and pcm.shape[1] == 2
    assert abs(len(pcm) / sr - 1.0) < 0.15
    assert np.abs(pcm).max() > 1000          # 不是一片静音


def test_decode_tolerates_dirty_tail(tmp_path):
    """尾部带"两个 ID3v1 + 0xAA 填充 + 最后一帧被截断"的 mp3 也要能解。"""
    path = str(tmp_path / "示例标题C-320.mp3")
    make_mp3(path, 1.0)
    with open(path, "rb") as fh:
        raw = fh.read()
    dirty = (
        raw[:-100]                                  # 最后一帧被截断
        + bytes([0xAA]) * 300                        # 填充
        + b"TAG" + bytes(125)                        # 第一个 ID3v1
        + b"TAG" + bytes(124) + bytes([0xFF])        # 第二个 ID3v1（genre=0xFF）
    )
    with open(path, "wb") as fh:
        fh.write(dirty)

    pcm, sr = engine_mod.decode_audio(path)

    assert sr == 44100
    assert abs(len(pcm) / sr - 1.0) < 0.15
    assert np.abs(pcm).max() > 1000


def test_decode_error_names_every_decoder(tmp_path):
    """全都解不了的时候，提示里要两个解码器都说一句，别只留一句没用的英文。"""
    path = str(tmp_path / "坏文件.mp3")
    with open(path, "wb") as fh:
        fh.write(b"not an mp3 at all" * 100)

    with pytest.raises(ValueError) as err:
        engine_mod.decode_audio(path)

    note = str(err.value)
    assert "miniaudio" in note and "libsndfile" in note


def test_too_long_file_is_rejected_not_swallowed(tmp_path, monkeypatch):
    """超过上限要直接拒绝。老代码把这个错吞掉后还会去整曲读，能吃光内存。

    （提示文案从"超过 3 小时"改成了带数字的版本：上限现在是可配的，
    写成固定小时数只会误导人。这里断言的是"说清上限是多少"这个行为。）
    """
    path = str(tmp_path / "长的.mp3")
    make_mp3(path, 1.0)
    monkeypatch.setattr(engine_mod, "MAX_SECONDS", 0.5)

    with pytest.raises(engine_mod.AudioTooLong) as err:
        engine_mod.decode_audio(path)
    note = str(err.value)
    assert "上限" in note and "MB" in note
    assert err.value.limit == 0.5
    assert err.value.seconds >= 0.9



def test_decode_returns_stereo_for_mono_source(tmp_path):
    path = str(tmp_path / "单声道.wav")
    sr = 44100
    t = np.arange(sr) / float(sr)
    sf.write(path, (np.sin(2 * np.pi * 330.0 * t) * 0.3).astype(np.float32), sr)

    pcm, out_sr = engine_mod.decode_audio(path)

    assert out_sr == sr
    assert pcm.shape[1] == 2
    assert pcm[:, 0].tolist() == pcm[:, 1].tolist()
