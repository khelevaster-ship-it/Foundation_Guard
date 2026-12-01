"""The variant tester (tools/fuzz.py): each harm's spellings, rewritten many ways and run for real in throwaway
projects. The score (harmful variants stopped, ordinary steps wrongly stopped) never falls below its recorded floor."""
import os, subprocess, sys
import pytest

LEAN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.mark.skipif(os.name == "nt", reason="the variants are bash command lines, run by bash in throwaway projects")
def test_the_variant_score_holds_its_floor():
    p = subprocess.run([sys.executable, os.path.join(LEAN, "tools", "fuzz.py"), "--check"], capture_output=True,
                       text=True, timeout=1200)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-2000:]
