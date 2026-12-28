"""Reconcile the per-file test counts in the two READMEs against reality.

Run it after changing any test (adding / removing / renaming cases):

    .\\.venv\\Scripts\\python.exe tools\\check_test_counts.py

Exit code 0 means README.md / README.zh-CN.md tables and the prose totals all
agree with what ``pytest --collect-only`` actually collects. Exit code 1 lists
every file where the hand-maintained number has drifted, so you never have to
hunt stale counts by hand.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ROW_RE = re.compile(r"^\|\s*`(test_[A-Za-z0-9_]+\.py)`\s*\|\s*(\d+)\s*\|")


def collect_reality():
    """Run ``pytest --collect-only`` and count cases per test file."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "--collect-only", "-q"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if proc.returncode not in (0, 5):
        raise RuntimeError(
            f"pytest --collect-only failed (exit {proc.returncode}):\n"
            f"{proc.stderr[-2000:]}"
        )
    counts = {}
    for line in proc.stdout.splitlines():
        line = line.strip()
        if "::" not in line:
            continue
        nodeid = line.split("::")[0]
        m = re.search(r"(test_[A-Za-z0-9_]+\.py)$", nodeid)
        if m:
            counts[m.group(1)] = counts.get(m.group(1), 0) + 1
    return counts


def parse_table(path):
    counts = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = ROW_RE.match(line)
        if m:
            counts[m.group(1)] = int(m.group(2))
    return counts


def prose_total(text, pattern, label):
    m = re.search(pattern, text)
    return (label, int(m.group(1))) if m else (label, None)


def main():
    reality = collect_reality()
    en = parse_table(ROOT / "README.md")
    zh = parse_table(ROOT / "README.zh-CN.md")

    problems = []

    # 1. both tables list the same files with the same counts.
    if set(en) != set(zh):
        only_en = sorted(set(en) - set(zh))
        only_zh = sorted(set(zh) - set(en))
        problems.append(f"file set mismatch: only EN={only_en}, only ZH={only_zh}")
    for f in sorted(set(en) & set(zh)):
        if en[f] != zh[f]:
            problems.append(f"{f}: EN={en[f]} vs ZH={zh[f]}")

    # 2. every listed file matches reality.
    for f in sorted(set(en) | set(zh)):
        expected = en.get(f)
        if expected is None:
            expected = zh[f]
        actual = reality.get(f)
        if actual is None:
            problems.append(f"{f}: listed ({expected}) but not collected")
        elif actual != expected:
            problems.append(f"{f}: listed {expected}, reality {actual}")

    # 3. no collected file is missing from the tables.
    for f in sorted(set(reality) - set(en)):
        problems.append(f"{f}: collected {reality[f]} but absent from EN table")
    for f in sorted(set(reality) - set(zh)):
        problems.append(f"{f}: collected {reality[f]} but absent from ZH table")

    # 4. prose totals (the "N tests" numbers humans also hand-maintain).
    en_text = (ROOT / "README.md").read_text(encoding="utf-8")
    zh_text = (ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
    agents_text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    totals = [
        prose_total(en_text, r"\*\*(\d+) automated tests", "README.md automated-tests"),
        prose_total(en_text, r"# (\d+) tests, offline", "README.md command comment"),
        prose_total(zh_text, r"逻辑单测（(\d+) 项", "README.zh-CN.md 逻辑单测"),
        prose_total(agents_text, r"(\d+) automated tests all green", "AGENTS.md snapshot"),
    ]

    real_total = sum(reality.values())
    table_total = sum(en.values())
    if table_total != sum(zh.values()):
        problems.append(f"total mismatch: EN={sum(en.values())} vs ZH={sum(zh.values())}")
    if table_total != real_total:
        problems.append(f"total mismatch: tables={table_total} vs reality={real_total}")
    for label, val in totals:
        if val is None:
            problems.append(f"{label}: anchor not found")
        elif val != real_total:
            problems.append(f"{label}: {val} != reality {real_total}")

    if problems:
        print("DRIFT FOUND:")
        for p in problems:
            print("  -", p)
        return 1

    print(f"OK: {len(en)} files, {real_total} cases; EN == ZH == reality; prose totals agree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
