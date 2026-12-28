"""英文界面的两道静态守卫（不跑界面，直接读源码 / 词表）。

背景：这个项目的文案是"中文原文当 key"的手写词表（`i18n_catalog.CATALOG`，
见 `symmix/ui/i18n.py` 顶部说明）。手写就有两个必漏的地方：

1. **新加的一句 `tr("…")` / `trf("…")` 忘了补英文** —— 英文界面里它保持中文，
   不崩、不报错，用户看到的是半中半英的界面；
2. **占位符对不上** —— 中文 `"已删除 {name}"`、英文写成 `"Deleted"`（漏了 `{name}`）
   或写成 `"Deleted {filename}"`（拼错字段名），运行期 `trf().format(**kwargs)`
   会直接抛 `KeyError`：一个"德文没翻"的小疏忽能变成"删除按钮点一下就崩"。

两条都在这里用 AST / 正则静态比对，加新文案时第一时间变红，不用等人工切换语言去发现。
"""
from __future__ import annotations

import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from symmix.ui.i18n_catalog import CATALOG  # noqa: E402

UI_DIR = os.path.join(ROOT, "symmix")
# 词表自身与 i18n 实现里当然也有中文字面量（那不是"待翻译的文案"）
SKIP_FILES = {"i18n_catalog.py", "i18n.py"}
CJK = re.compile(r"[\u4e00-\u9fff]")
FIELD = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def source_files() -> list[str]:
    out = []
    for base, _dirs, names in os.walk(UI_DIR):
        for name in names:
            if name.endswith(".py") and name not in SKIP_FILES:
                out.append(os.path.join(base, name))
    return sorted(out)


def translate_calls() -> list[tuple[str, str, int]]:
    """扫出所有 `tr("中文…")` / `trf("中文…")` 的字面量实参。"""
    found = []
    for path in source_files():
        with open(path, "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=path)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = getattr(func, "id", None) or getattr(func, "attr", None)
            if name not in ("tr", "trf") or not node.args:
                continue
            arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                if CJK.search(arg.value):
                    found.append(
                        (
                            os.path.relpath(path, ROOT),
                            arg.value,
                            getattr(node, "lineno", 0),
                        )
                    )
    return found


def test_every_tr_literal_is_in_the_catalog():
    """代码里 `tr(...)` / `trf(...)` 用到的每一句中文都必须有英文译文。"""
    missing = [
        "%s:%d  %s" % (path, line, text)
        for path, text, line in translate_calls()
        if text not in CATALOG
    ]
    assert not missing, "这些文案没有英文译文（往 i18n_catalog.CATALOG 里补）:\n" + "\n".join(missing)


def test_catalog_placeholders_match_between_languages():
    """中英译文的 `{占位符}` 必须一一对应 —— 少一个会 `KeyError`，多一个会漏内容。"""
    broken = []
    for zh, en in CATALOG.items():
        if not isinstance(en, str):
            broken.append("%s → 不是字符串" % zh)
            continue
        if set(FIELD.findall(zh)) != set(FIELD.findall(en)):
            broken.append(
                "%s\n    中：%s\n    英：%s" % (zh, sorted(FIELD.findall(zh)), sorted(FIELD.findall(en)))
            )
    assert not broken, "占位符对不上:\n" + "\n".join(broken)


def test_catalog_values_are_non_empty_strings():
    """译文不能是空串 / 非字符串：英文界面里会冒出空白或 "None"。"""
    bad = [k for k, v in CATALOG.items() if not isinstance(v, str) or not v.strip()]
    assert not bad, "这些译文是空的，英文界面里会显示空白: %s" % bad[:5]
