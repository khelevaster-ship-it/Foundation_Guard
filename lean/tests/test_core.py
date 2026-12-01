"""The core's own promises: no test switches, every core rule's break still fits, and the core stays readable."""
import os, re, subprocess, sys

LEAN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FG = os.path.join(LEAN, "fg")


def core_files():
    return [os.path.join(FG, f) for f in sorted(os.listdir(FG)) if f.endswith(".py")]


def test_the_core_has_no_test_switches():
    for f in core_files():
        text = open(f, encoding="utf-8").read()
        assert "FG_BREAK" not in text, f
        assert not re.search(r"os\.environ\.get\(\s*['\"]FG_", text), f


def test_every_break_still_fits_and_the_list_matches():
    p = subprocess.run([sys.executable, os.path.join(LEAN, "tools", "core_rows.py"), "--check"], capture_output=True,
                       text=True)
    assert p.returncode == 0, p.stdout


def test_core_size_is_reported():
    lines = 0
    for f in core_files():
        for l in open(f, encoding="utf-8"):
            s = l.strip()
            if s and not s.startswith("#"):
                lines += 1
    print("core: %d lines in %d files (the reviewer's target is about 2,000)" % (lines, len(core_files())))
    assert lines < 3000          # a report, not a pass line: this only catches the core doubling unnoticed
