"""简 ⇄ 繁字形转换（`symmix/zhconv.py`，T119）的纯逻辑测试。

在防什么：字符级对照表对"一简对多繁"是无解的 —— `发` 既可能是 `發`（发现），
也可能是 `髮`（头发）；`里` 既可能是 `裏`（心里），也可能是 `里`（公里）。
只按单字映射，用户切到繁体后看到的是一堆「頭發」「公裏」「幹淨」，比不转还难看。
所以这里逐条钉住那张**多音词表**真的被用上了，以及"保持原样"时一个字节都不动。

这一层是纯领域逻辑：不 import Qt、不读配置、不联网。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix import zhconv  # noqa: E402


def test_script_aliases_are_normalized():
    """配置里手写的值 / 界面传进来的值都得认，认不出的一律"保持原样"（绝不抛异常）。"""
    assert zhconv.normalize("") == ""
    assert zhconv.normalize(None) == ""
    assert zhconv.normalize("simplified") == "simplified"
    assert zhconv.normalize("  T  ") == "traditional"
    assert zhconv.normalize("繁体") == "traditional"
    assert zhconv.normalize("簡體") == "simplified"
    assert zhconv.normalize("bogus") == ""          # 手改配置文件写错了也不许炸
    assert set(zhconv.SCRIPTS) == {"", "simplified", "traditional"}


def test_keep_original_changes_nothing():
    """"保持原样"= 一个字符都不动（这是默认值，绝大多数用户停在这一档）。"""
    text = "头发 公里 干净 ABC-123 ，。！"
    assert zhconv.convert(text, "") == text
    assert zhconv.convert(text, "keep") == text
    assert zhconv.convert(text, "认不出的值") == text


def test_phrases_beat_the_per_character_table():
    """词表优先级：`头发` → `頭髮`（不是 `頭發`）、`干净` → `乾淨`、`公里` 保持不变。"""
    assert zhconv.to_traditional("头发") == "頭髮"
    assert zhconv.to_traditional("干净") == "乾淨"
    assert zhconv.to_traditional("公里") == "公里"
    assert zhconv.to_traditional("干涉") == "干涉"
    assert zhconv.to_traditional("心里") == "心裏"
    assert zhconv.to_traditional("发现") == "發現"      # 没有词表条目时走单字表
    assert zhconv.to_traditional("干杯") == "乾杯"


def test_phrase_hold_does_not_get_translated_twice():
    """词表命中的那一段要先摘出来再逐字翻：`公里` 里的 `里` 不能被改成 `裏`。

    这条曾经真的错过：先替换、再 `translate`，词表写了「公里 → 公里」结果出来
    还是「公裏」—— 词表白写，而且没人能一眼看出原因。
    """
    assert zhconv.to_traditional("我们走了十公里") == "我們走了十公里"
    assert zhconv.to_traditional("世界里的头发") == "世界裏的頭髮"


def test_simplified_is_one_to_many_but_stable():
    """繁 → 简 是"多对一"（臺/檯/颱 都收成 `台`），这是我们要的方向，不是 bug。"""
    assert zhconv.to_simplified("臺北") == "台北"
    assert zhconv.to_simplified("檯燈") == "台灯"
    assert zhconv.to_simplified("頭髮") == "头发"
    assert zhconv.to_simplified("世界裏") == "世界里"


def test_round_trip_keeps_the_common_words_readable():
    """常用词转过去再转回来必须回到原文（否则用户切一次字形就丢了原字）。"""
    for word in ("头发", "干净", "心里", "台北", "面条", "发现", "我们"):
        assert zhconv.to_simplified(zhconv.to_traditional(word)) == word


def test_ascii_and_punctuation_are_untouched():
    """ASCII、数字、标点、非汉字原样返回：歌词里混着英文和 00:12.34 这种时间戳。"""
    text = "Baby 别走 2026-12-14 100% (ok)！"
    assert zhconv.to_traditional(text) == "Baby 別走 2026-12-14 100% (ok)！"
    assert zhconv.to_simplified(text) == text


def test_empty_and_none_are_safe():
    """空串 / None 一律返回空串（写盘路径上不许因为一句空词抛异常）。"""
    assert zhconv.convert("", "traditional") == ""
    assert zhconv.convert(None, "traditional") == ""
    assert zhconv.to_traditional(None) == ""
    assert zhconv.to_simplified(None) == ""


def test_setting_normalization_defaults_to_simplified():
    """T135：新设置口径只有简体 / 繁体，空值 / 认不出的值一律回默认简体。"""
    assert zhconv.normalize_setting("") == "simplified"
    assert zhconv.normalize_setting(None) == "simplified"
    assert zhconv.normalize_setting("bogus") == "simplified"
    assert zhconv.normalize_setting("traditional") == "traditional"
    assert zhconv.normalize_setting("繁体") == "traditional"
    assert zhconv.SCRIPT_DEFAULT == "simplified"
    assert set(zhconv.SCRIPT_CHOICES) == {"simplified", "traditional"}


def test_auto_target_detects_direction_and_skips_non_chinese():
    """T135：按简 / 繁独有字计数决定方向；纯英文、假名 / 谚文、打平都不转。"""
    assert zhconv.auto_target("这里的头发很干净") == "traditional"
    assert zhconv.auto_target("這裏的頭髮很乾淨") == "simplified"
    # 混着大量英文，只要有汉字且简体特征多就转（别把歌词当纯英文跳过）
    assert zhconv.auto_target("Baby 这里的头发 2026 (ok)") == "traditional"
    assert zhconv.auto_target("Baby don't go 2026 (ok)") == ""
    assert zhconv.auto_target("12345 !!! [00:01.00]") == ""
    # 有汉字但混着假名 / 谚文：跳过，不能把日文汉字当繁体歌词转
    assert zhconv.auto_target("こんにちは 世界") == ""
    assert zhconv.auto_target("안녕하세요 世界") == ""
    assert zhconv.is_kana_or_hangul("こんにちは") is True
    assert zhconv.is_kana_or_hangul("안녕하세요") is True
    assert zhconv.is_kana_or_hangul("这里的头发") is False
    # 简繁特征打平：无法判断，返回空串而不是瞎猜
    assert zhconv.script_counts("发 發") == (1, 1)
    assert zhconv.auto_target("发 發") == ""


def test_auto_convert_returns_target_and_keeps_unconvertible_text():
    value, target = zhconv.auto_convert("这里的头发很干净")
    assert target == "traditional"
    assert value == "這裏的頭髮很乾淨"

    value, target = zhconv.auto_convert("這裏的頭髮很乾淨")
    assert target == "simplified"
    assert value == "这里的头发很干净"

    original = "Baby don't go 2026"
    assert zhconv.auto_convert(original) == (original, "")


def test_chinese_characters_are_single_width_pairs():
    """两张表的码点必须成对：奇数长度说明抄表时漏了一个字，`maketrans` 会整体错位。"""
    assert len(zhconv._ST_PAIRS) % 2 == 0
    assert len(zhconv._TS_PAIRS) % 2 == 0
