"""The core's own promises: no test switches, every core rule's break still fits, and the core stays readable."""
import os, re, subprocess, sys

LEAN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FG = os.path.join(LEAN, "fg")


def core_files():
    return [os.path.join(FG, f) for f in sorted(os.listdir(FG)) if f.endswith(".py")]


def test_the_core_has_no_test_switches():
    extras = [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(LEAN, "extras")) for f in fs if f.endswith(".py")]
    for f in core_files() + extras:
        text = open(f, encoding="utf-8").read()
        assert not re.search(r"environ\.get\(\s*['\"]FG_BREAK|environ\[\s*['\"]FG_BREAK", text), f
        for line in text.splitlines():           # the only mention left: the gate and the note drop it on start
            assert "FG_BREAK" not in line or os.path.basename(f) in ("gate.py", "note.py"), (f, line)


def test_every_break_still_fits_and_the_list_matches():
    p = subprocess.run([sys.executable, os.path.join(LEAN, "tools", "core_rows.py"), "--check"], capture_output=True,
                       text=True)
    assert p.returncode == 0, p.stdout


def test_core_stays_under_its_cap():
    lines = 0
    for f in core_files():
        for l in open(f, encoding="utf-8"):
            s = l.strip()
            if s and not s.startswith("#"):
                lines += 1
    print("core: %d lines in %d files (the cap is 2,500)" % (lines, len(core_files())))
    total = sum(1 for f in core_files() for _ in open(f, encoding="utf-8"))
    assert total <= 2500, "the core is %d lines; over 2,500 needs the owner's yes (owner, 1 Dec 2026)" % total
