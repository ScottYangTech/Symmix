"""文档成对维护的静态守卫（不跑界面，只读根目录 Markdown）。

约定：根目录的成对文档是 `NAME.md`（英文默认 / 事实基准）+ `NAME.zh-CN.md`（中文镜像），
两份顶部互相链接；`LICENSE` 是标准英文原文，`LICENSE.zh-CN.md` 是非官方中文参考译本。
任何新文档漏了配对 / 漏了互链 / 索引没登记，这条用例第一时间变红，避免 AI 工具只改一边。
"""
from __future__ import annotations

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(name: str) -> str:
    with open(os.path.join(ROOT, name), "r", encoding="utf-8-sig") as fh:
        return fh.read()


def test_root_bilingual_docs_are_paired_cross_linked_and_indexed():
    zh_files = sorted(
        name for name in os.listdir(ROOT) if name.endswith(".zh-CN.md")
    )
    assert "README.zh-CN.md" in zh_files, "README 的中文镜像不见了"
    assert "AGENTS.zh-CN.md" in zh_files
    assert "THIRD-PARTY-NOTICES.zh-CN.md" in zh_files
    assert "PHILOSOPHY.zh-CN.md" in zh_files
    assert "CHANGELOG.zh-CN.md" in zh_files
    assert "TROUBLESHOOTING.zh-CN.md" in zh_files
    assert "LICENSE.zh-CN.md" in zh_files

    for zh in zh_files:
        if zh == "LICENSE.zh-CN.md":
            en = "LICENSE"
        else:
            en = zh[: -len(".zh-CN.md")] + ".md"
        assert os.path.isfile(os.path.join(ROOT, en)), f"{zh} 没有英文默认配对文件 {en}"
        zh_text = _read(zh)
        assert en in zh_text, f"{zh} 顶部没有链接到英文默认版 {en}"
        if en != "LICENSE":
            en_head = "\n".join(_read(en).splitlines()[:30])
            assert zh in en_head, f"{en} 顶部没有链接到中文镜像 {zh}"
        else:
            assert "(LICENSE)" in zh_text, "中文许可译本必须指向英文原文 LICENSE"

    # 两份 README 的文档索引都要登记成对文档与 License 中文参考译本。
    for readme in ("README.md", "README.zh-CN.md"):
        text = _read(readme)
        for expected in (
            "README.md",
            "README.zh-CN.md",
            "AGENTS.md",
            "AGENTS.zh-CN.md",
            "THIRD-PARTY-NOTICES.md",
            "THIRD-PARTY-NOTICES.zh-CN.md",
            "PHILOSOPHY.md",
            "PHILOSOPHY.zh-CN.md",
            "CHANGELOG.md",
            "CHANGELOG.zh-CN.md",
            "TROUBLESHOOTING.md",
            "TROUBLESHOOTING.zh-CN.md",
            "LICENSE",
            "LICENSE.zh-CN.md",
        ):
            assert expected in text, f"{readme} 的索引里没有登记 {expected}"
