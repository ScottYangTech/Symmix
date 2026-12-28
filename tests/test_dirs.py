"""目录嵌套/去重逻辑单元测试。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from symmix import dirs  # noqa: E402

A = r"D:\Music\A"
B = r"D:\Music\A\B"
C = r"D:\Music\C"


def test_add_plain():
    plan = dirs.plan_add([], A)
    assert plan.action == dirs.ACTION_ADDED
    assert plan.dirs == [A]


def test_add_second_independent():
    plan = dirs.plan_add([A], C)
    assert plan.action == dirs.ACTION_ADDED
    assert plan.dirs == [A, C]


def test_duplicate():
    plan = dirs.plan_add([A], A)
    assert plan.action == dirs.ACTION_DUPLICATE
    assert plan.dirs == [A]


def test_duplicate_case_insensitive():
    plan = dirs.plan_add([A], A.upper())
    assert plan.action == dirs.ACTION_DUPLICATE


def test_duplicate_trailing_slash():
    plan = dirs.plan_add([A], A + "\\")
    assert plan.action == dirs.ACTION_DUPLICATE


def test_child_rejected():
    """先选 A，再选 A\\B -> 拒绝。"""
    plan = dirs.plan_add([A], B)
    assert plan.action == dirs.ACTION_CHILD
    assert plan.parent == A
    assert plan.dirs == [A]
    assert "位于已添加的目录之下" in plan.message


def test_child_case_insensitive():
    plan = dirs.plan_add([A.lower()], B.upper())
    assert plan.action == dirs.ACTION_CHILD


def test_parent_needs_confirm():
    """先选 A\\B，再选 A -> 需要用户确认。"""
    plan = dirs.plan_add([B], A)
    assert plan.action == dirs.ACTION_PARENT
    assert plan.needs_confirm
    assert plan.covered == [B]
    assert plan.dirs == [B]  # 未确认前不变


def test_parent_merge():
    plan = dirs.plan_add([B], A, confirm_merge=True)
    assert plan.action == dirs.ACTION_ADDED
    assert plan.dirs == [A]


def test_parent_merge_keeps_others():
    plan = dirs.plan_add([B, C], A, confirm_merge=True)
    assert plan.action == dirs.ACTION_ADDED
    assert plan.dirs == [C, A]


def test_similar_prefix_not_nested():
    """D:\\Music\\AB 不在 D:\\Music\\A 之下。"""
    plan = dirs.plan_add([A], r"D:\Music\AB")
    assert plan.action == dirs.ACTION_ADDED


def test_drive_root_is_rejected():
    """整个磁盘（D:\）不当目录用：扫一整块盘既慢又没意义（T67）。

    这条以前期望的是"上级目录合并"（覆盖 D:/Music 这种子目录），现在改成直接拒绝 ——
    用户的音乐总是放在某个文件夹里，而扫一遍 C 盘 / D 盘可能是几分钟、几十万个文件。
    """
    plan = dirs.plan_add([A], "D:\\")
    assert plan.action == dirs.ACTION_DRIVE_ROOT
    assert not plan.ok and not plan.needs_confirm
    assert plan.dirs == [A], "被拒绝时清单一个字都不许动"
    assert "整个磁盘" in plan.message


def test_only_drive_roots_are_rejected():
    """只拦盘符根：子目录、UNC 共享根都照常能加（NAS 上整个共享当图片库很常见）。"""
    assert dirs.is_drive_root("D:\\")
    assert dirs.is_drive_root("D:/")
    assert not dirs.is_drive_root(A)
    assert not dirs.is_drive_root(os.path.join("D:\\", "Music"))
    assert not dirs.is_drive_root("\\\\NAS\\share")


def test_is_inside_same_dir():
    assert not dirs.is_inside(A, A)
    assert dirs.is_inside(B, A)
    assert not dirs.is_inside(A, B)


def test_plan_remove():
    assert dirs.plan_remove([A, C], A) == [C]
    assert dirs.plan_remove([A, C], A.lower()) == [C]
