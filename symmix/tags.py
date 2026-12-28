"""读取音频标签（标题/艺术家/专辑/时长），失败时优雅降级。"""
from __future__ import annotations

import os
import re

try:
    from mutagen import File as _MutagenFile
except Exception:  # pragma: no cover
    _MutagenFile = None


# ---------------------------------------------------------------- 乱码修复
# 真实踩过的坑（见 TROUBLESHOOTING T21）：中文 MP3 里很常见的一类文件，ID3v2 文本帧
# 的编码字节写着 0（= ISO-8859-1），实际塞进去的却是 **GBK** 字节（旧手机、各种
# 老转换工具、网上批量下的曲子都这么干）。mutagen 严格按声明用 latin-1 解码，于是
# 「示例艺术家-示例标题A」变成了「Ê¾ÀýÒÕÊõ¼Ò-Ê¾Àý±êÌâA」这种乱码。
# 好消息：latin-1 是一一映射，encode("latin-1") 能把原始字节**无损**拿回来，
# 再按 GBK / UTF-8 / Big5 重新解码就能还原成真正的中文。
_DECODE_ORDER = ("utf-8", "gb18030", "big5", "cp932")

# 判断「这是不是 latin-1 误解码」不看汉字比例（「005.Artist E - 示例标题」这种
# 编号 + 英文 + 中文的标题汉字占比很低会被漏掉），而是看**字节结构**：
# GBK 每个汉字是 2 个连续高位字节，一个中文标题里必然出现「连续 >= 2 个高位字节」；
# 反过来，真正写在 latin-1 里的西文（Björk / Mötley Crüe / Ångström）高位字节
# 永远是孤零零一个夹在 ASCII 字母中间 —— 这就是最可靠的分界线。
_LEFT_HIGH = "\u00ad\u00a0"      # 软连字符 / 不换行空格：GBK 汉字第二字节可能落在这里


def _is_cjk(ch: str) -> bool:
    code = ord(ch)
    return (
        0x4E00 <= code <= 0x9FFF        # 基本汉字
        or 0x3400 <= code <= 0x4DBF     # 汉字扩展 A
        or 0x3000 <= code <= 0x303F     # 中文标点
        or 0xFF00 <= code <= 0xFFEF     # 全角
        or 0x3040 <= code <= 0x30FF     # 日文假名
        or 0xAC00 <= code <= 0xD7AF     # 韩文
    )


def _longest_high_run(raw: bytes) -> int:
    best = run = 0
    for byte in raw:
        if byte >= 0x80:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return best


def _high_left(text: str) -> bool:
    return any(0x80 <= ord(ch) <= 0xFF and ch not in _LEFT_HIGH for ch in text)


def repair_mojibake(text: str) -> str:
    """把「声明 latin-1、实际是 GBK/UTF-8 字节」的标签修回中文。

    只在**确实像** latin-1 误解码时才动手：整串都在 U+00FF 以内、且存在连续两个
    以上的高位字节。正常的英文 / 带重音的西文 / 已经是中文的标签都原样返回。
    """
    if not text:
        return text
    try:
        raw = text.encode("latin-1")     # 已经是真正的中文 / 非 latin-1 字符 → 直接放弃
    except UnicodeEncodeError:
        return text
    if _longest_high_run(raw) < 2:
        return text
    for encoding in _DECODE_ORDER:
        try:
            fixed = raw.decode(encoding)
        except UnicodeDecodeError:
            continue
        if _high_left(fixed):
            # 解完还剩一堆 `²»Ô` 这类字符：说明猜错了编码，别乱改
            continue
        if not any(_is_cjk(ch) for ch in fixed):
            continue
        return fixed
    return text


# ---------------------------------------------------------------- 坏标签（T171）
# 第三方转存工具写进 WMA 的标题，经常只剩一截「字节被按错编码解过一遍」的残片：
# `֥Щ`ɣinstrumental`、`֥Щ``、`ӭ`、`Ч`、`ө֮`、`11 ףգ`、`ѻ- Ԥı(2012 DJQQ Club M`
# （实测自 D:\...\356首付费绝版歌曲【转存即听】 里的一批 .wma）。原字节已经丢了，
# 重编码修不回来 —— `repair_mojibake()` 只管「声明 latin-1、内容其实是 GBK / UTF-8」。
# 这些残片的共同点是**文字系统不搭**：西里尔 / 希伯来 / 亚美尼亚 / 希腊 / 阿拉伯 /
# 注音扩展这些块，真实歌名几乎不会和拉丁字母、汉字混写在同一个标题里，更不会两个
# 互不相干的文字块同时出现。命中就当「没有标签」处理：界面与联网查询都退回文件名。
#
# 正常歌名里会出现的「字母 / 数字」类字符（用来判断「有没有和正常文字混在一起」）。
_OK_SCRIPT = re.compile(
    r"[0-9A-Za-z"
    r"\u00c0-\u024f"                              # 拉丁补充 / 扩展 A/B（Café、Łódź、Ångström）
    r"\u1100-\u11ff\u3130-\u318f"                 # 谚文字母
    r"\u3040-\u30ff\u31f0-\u31ff"                 # 假名
    r"\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"    # 汉字
    r"\uac00-\ud7af"                              # 谚文音节
    r"\uff10-\uff19\uff21-\uff3a\uff41-\uff5a"    # 全角字母数字
    r"]"
)
# 坏标签里真正的「证据」：正常歌名不会用、或不会跟别的文字混写的那些字符块。
_ODD_SCRIPT = re.compile(
    r"[\u0250-\u036f"        # 注音扩展 / 修饰符 / 组合变音符（`ɣ`）
    r"\u0370-\u052f"         # 希腊 / 西里尔（`Щ` `ӭ` `Ч` `ө` `ѻ` `Ԥ` `ԭ`）
    r"\u0530-\u05ff"         # 亚美尼亚 / 希伯来（`֥` `֮` `ֽ` `ף` `գ`）
    r"\u0600-\u08ff"         # 阿拉伯 / 叙利亚 / 它拿 / 恩科
    r"\u0900-\u0dff"         # 印度诸文字
    r"\u0e00-\u0fff"         # 泰文 / 老挝 / 藏文 / 缅甸 / 格鲁吉亚 / 埃塞俄比亚
    r"\u10a0-\u10ff\u1200-\u139f"   # 格鲁吉亚 / 埃塞俄比亚 / 切罗基
    r"]"
)
# 「同一个文字系统」的粗略分组：命中 ≥2 组 = 两个互不相干的文字块凑在一串里（一定是坏字节）。
# 第三项 True 表示「真语言里会单独出现的块」（希腊 / 西里尔正区）——它们跟拉丁字母混写不算
# 证据（`DJ Клуб` 这种真歌名不能误伤）；希伯来 / 亚美尼亚 / 阿拉伯 / 注音扩展这些块才当证据。
_ODD_GROUPS = (
    (0x0250, 0x036F, False),   # 注音扩展 / 修饰符 / 组合变音符（`ɣ`）
    (0x0370, 0x03FF, True),    # 希腊
    (0x0400, 0x04FF, True),    # 西里尔（`Щ` `ӭ` `Ч` `ө` `ѻ`）
    (0x0500, 0x052F, False),   # 西里尔补充（`Ԥ` `ԭ`）
    (0x0530, 0x058F, False),   # 亚美尼亚（`գ`）
    (0x0590, 0x05FF, False),   # 希伯来（`֥` `֮` `ֽ` `ף`）
    (0x0600, 0x06FF, False),   # 阿拉伯
    (0x0700, 0x08FF, False),   # 叙利亚 / 它拿 / 恩科
    (0x0900, 0x0DFF, False),   # 印度诸文字
    (0x0E00, 0x0FFF, False),   # 泰文 / 老挝 / 藏文 / 缅甸 / 格鲁吉亚 / 埃塞俄比亚
    (0x10A0, 0x10FF, False),   # 格鲁吉亚
    (0x1200, 0x139F, False),   # 埃塞俄比亚 / 切罗基
)
_MAIN_GROUPS = frozenset(i for i, (_, _, main) in enumerate(_ODD_GROUPS) if main)


def _odd_group(ch: str) -> int:
    """字符属于哪一个「异文字块」（不在表里返回 -1）。"""
    code = ord(ch)
    for index, (low, high, _main) in enumerate(_ODD_GROUPS):
        if low <= code <= high:
            return index
    return -1


def looks_garbled(text: str) -> bool:
    """这串标签是不是「坏字节被按错编码解了一遍」的残留（T171，纯函数）。

    只在有**正面证据**时才判坏，正常歌名一个都不动：

    * 同时命中**两个互不相干的字符块**：`֥Щ`` 是希伯来 + 西里尔、`11 ףգ` 是希伯来 + 亚美尼亚、
      `ѻ- Ԥı(2012 DJQQ Club M` 是西里尔正区 + 补充区；
    * 或者罕见的字符块（希伯来 / 亚美尼亚 / 阿拉伯 / 注音扩展…）与拉丁字母、数字、汉字
      混写在同一个标题里：`֥Щ`ɣinstrumental`、`ֽ ku`；
    * 或者整串只剩一截异文字符、短到 2 个字符以内（`ӭ`、`Ч`）——真实歌名不会只有一个异文字符。

    诚实的代价：纯俄文 / 希腊文的 1~2 字歌名（`Я`、`Да`）也会被当成坏标签，界面退回显示
    文件名；真俄文 / 希腊文标题（`Кино`、`Ελλάδα`）与「正区西里尔 / 希腊 + 拉丁」的混写
    （`DJ Клуб`）都不受影响，仍原样使用。
    """
    raw = str(text or "").strip()
    if not raw:
        return False
    odd = _ODD_SCRIPT.findall(raw)
    if not odd:
        return False
    groups = {_odd_group(ch) for ch in odd}
    if len(groups) >= 2:
        return True
    has_ok = bool(_OK_SCRIPT.search(raw))
    if has_ok and not (groups & _MAIN_GROUPS):
        return True
    return not has_ok and len(raw) <= 2


def _clean_tag(value: str) -> str:
    """修完乱码再挡一道坏标签（T171）：读不懂的值当「没有标签」，交给文件名兜底。"""
    fixed = repair_mojibake(value)
    return "" if looks_garbled(fixed) else fixed


def read_tags(path: str) -> dict:
    """返回 {"title","artist","album","genre","year","duration"}；缺失字段为空。"""
    info = {
        "title": "", "artist": "", "album": "", "genre": "", "year": "",
        "duration": 0.0,
    }
    if _MutagenFile is not None:
        try:
            f = _MutagenFile(path, easy=True)
        except Exception:
            f = None
        if f is not None:
            try:
                if f.tags:
                    def first(name):
                        val = f.tags.get(name)
                        if not val:
                            return ""
                        if isinstance(val, (list, tuple)):
                            return str(val[0]).strip()
                        return str(val).strip()

                    info["title"] = _clean_tag(first("title"))
                    info["artist"] = _clean_tag(first("artist") or first("albumartist"))
                    info["album"] = _clean_tag(first("album"))
                    info["genre"] = _clean_tag(first("genre"))
                    raw_year = repair_mojibake(first("date") or first("year"))
                    match = re.search(r"\d{4}", raw_year)
                    info["year"] = match.group(0) if match else ""
                if f.info is not None:
                    info["duration"] = float(getattr(f.info, "length", 0.0) or 0.0)
            except Exception:
                pass
    if not info["title"]:
        info["title"] = os.path.splitext(os.path.basename(path))[0]
    return info
