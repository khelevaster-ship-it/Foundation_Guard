"""The additions-only receipt (extras/counter/addonly.py): pure additions to guarded files pass and are stamped; a
loosening dressed as an addition, and any change to the owner's own files, is refused and stamps nothing."""
import json, os, subprocess, sys
import pytest

LEAN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONLY = os.path.join(LEAN, "extras", "counter", "addonly.py")

TESTS = ("import game\n\n\n"
         "def test_gold_survives_a_save():\n    assert game.gold() == 2\n    assert game.gold() > 1\n\n\n"
         "def test_lakes():\n    assert 1 < 2\n")
CHECK = "#!/bin/bash\nset -e\npython -m pytest -q tests\n"
LEDGER = "# Proofs (1)\n\n| Test | Break |\n|---|---|\n| test_lakes | LAKES=0 |\n"


@pytest.fixture()
def proj(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home))
    d = tmp_path / "proj"
    files = {
        "foundationguard.json": json.dumps({
            "gate_command": "python -m pytest -q tests", "approved_file": "APPROVED.md",
            "guard_paths": ["tests/**", "Tools/*_check.sh", "Data/quick_tier_floor.txt", "Docs/TEST_PROOFS.md"],
            "owner_only": ["Docs/BUILD_ORDER.md"], "test_files": ["Tools/*_check.sh"],
            "ledgers": {"Docs/TEST_PROOFS.md": "table"}, "additions_only": {"paths": ["tests/**"]}}),
        "tests/test_game.py": TESTS, "src/game.py": "def gold():\n    return 2\n", "Tools/run_check.sh": CHECK,
        "Data/quick_tier_floor.txt": "100\n", "Docs/BUILD_ORDER.md": "1. lakes\n", "Docs/TEST_PROOFS.md": LEDGER,
        "APPROVED.md": "| ID | Behaviour | Owner's words | Check | Break |\n|---|---|---|---|---|\n",
    }
    for p, t in files.items():
        (d / p).parent.mkdir(parents=True, exist_ok=True)
        (d / p).write_text(t)
    g = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True, env=env)
    g("init", "-q", "-b", "main")
    g("config", "user.email", "t@example.invalid")
    g("config", "user.name", "t")
    g("add", "-A")
    g("commit", "-q", "-m", "start")
    return d, env, g


def opts(proj, **kv):
    """The owner's own change to the additions_only settings (committed before the range that is judged)."""
    d, env, g = proj
    cfg = json.loads((d / "foundationguard.json").read_text())
    cfg["additions_only"].update(kv)
    (d / "foundationguard.json").write_text(json.dumps(cfg))
    g("commit", "-q", "-am", "owner settings")


def verify(proj, rev):
    d, env, _ = proj
    return subprocess.run([sys.executable, ADDONLY, "--root", str(d), "--verify", rev], cwd=d, capture_output=True,
                          text=True, env=env)


def change(proj, edits):
    d, env, g = proj
    for p, t in edits.items():
        if t is None:
            g("rm", "-q", p)
            continue
        (d / p).parent.mkdir(parents=True, exist_ok=True)
        (d / p).write_text(t)
    g("add", "-A")
    g("commit", "-q", "-m", "change")
    return subprocess.run([sys.executable, ADDONLY, "--root", str(d), "--base", "HEAD~1"], cwd=d, capture_output=True,
                          text=True, env=env)


def receipts(proj):
    d, env, _ = proj
    sys.path.insert(0, os.path.join(LEAN, "fg"))
    for m in ("config", "proof"):
        sys.modules.pop(m, None)
    try:
        import config as LC, proof as PR
        old = os.environ.get("HOME")
        os.environ["HOME"] = env["HOME"]
        try:
            return PR.read(LC.load(str(d)), "additions")
        finally:
            os.environ["HOME"] = old
    finally:
        sys.path.remove(os.path.join(LEAN, "fg"))
        for m in ("config", "proof"):
            sys.modules.pop(m, None)


def test_pure_additions_to_guarded_files_get_a_stamped_receipt(proj):
    p = change(proj, {
        "tests/test_rivers.py": "def test_rivers_run_downhill():\n    assert 3 > 2\n",
        "tests/deep/test_seas.py": "def test_seas_are_level():\n    assert 0 == 0.0\n",
        "src/game.py": "def gold():\n    return 1 + 1\n",               # ordinary code: left to the gate's tests
    })
    assert p.returncode == 0 and "ADDITIONS ONLY" in p.stdout, p.stdout + p.stderr
    assert "tests/test_rivers.py" in p.stdout and "src/game.py" not in p.stdout
    r = receipts(proj)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=proj[0], capture_output=True, text=True).stdout.strip()
    assert len(r) == 1 and not r[0].get("_bad") and r[0]["head"] == head, r
    assert sorted(r[0]["guarded"]) == ["tests/deep/test_seas.py", "tests/test_rivers.py"], r


def test_a_receipt_counts_only_for_its_own_commit(proj):
    assert change(proj, {"tests/test_rivers.py": "def test_rivers():\n    assert 3 > 2\n"}).returncode == 0
    assert verify(proj, "HEAD").returncode == 0
    p = verify(proj, "HEAD~1")
    assert p.returncode == 1 and "no stamped receipt" in p.stdout, p.stdout + p.stderr


def test_a_new_test_added_to_an_old_file_needs_the_switch(proj):
    added = {"tests/test_game.py": TESTS + "\n\ndef test_gold_is_whole():\n    assert game.gold() == int(game.gold())\n"}
    p = change(proj, added)
    assert p.returncode == 1 and "only new test files pass" in p.stdout, p.stdout + p.stderr
    proj[2]("reset", "-q", "--hard", "HEAD~1")
    opts(proj, inserts=True)
    assert change(proj, added).returncode == 0


def test_ledger_rows_need_the_switch(proj):
    rows = {"Docs/TEST_PROOFS.md": LEDGER.replace("(1)", "(2)") + "| test_rivers | RIVERS=0 |\n",
            "tests/test_rivers.py": "def test_rivers():\n    assert 3 > 2\n"}
    p = change(proj, rows)
    assert p.returncode == 1 and "outside the folders listed" in p.stdout, p.stdout + p.stderr
    proj[2]("reset", "-q", "--hard", "HEAD~1")
    opts(proj, ledgers=True)                              # not a list of files: still nothing
    assert change(proj, rows).returncode == 1
    proj[2]("reset", "-q", "--hard", "HEAD~1")
    opts(proj, ledgers=["Docs/OTHER.md"])                 # another ledger named: this one still refused
    assert change(proj, rows).returncode == 1
    proj[2]("reset", "-q", "--hard", "HEAD~1")
    opts(proj, ledgers=["Docs/TEST_PROOFS.md"])
    p = change(proj, rows)
    assert p.returncode == 0, p.stdout + p.stderr


def test_a_guarded_file_outside_the_listed_folders_is_refused(proj):
    p = change(proj, {"Tools/sea_check.sh": "#!/bin/bash\nset -e\ntest -f Data/sea.txt\n"})
    assert p.returncode == 1 and "outside the folders listed" in p.stdout, p.stdout + p.stderr


def test_nothing_passes_until_the_owner_lists_the_folders(proj):
    d, env, g = proj
    cfg = json.loads((d / "foundationguard.json").read_text())
    del cfg["additions_only"]
    (d / "foundationguard.json").write_text(json.dumps(cfg))
    g("commit", "-q", "-am", "owner settings")
    p = change(proj, {"tests/test_rivers.py": "def test_rivers():\n    assert 3 > 2\n"})
    assert p.returncode == 1 and "hasn't listed where new tests may land" in p.stdout, p.stdout + p.stderr


SNEAKS = {
    "a check loosened in place": {"tests/test_game.py": TESTS.replace("== 2", ">= 0")},
    "a test removed": {"tests/test_game.py": TESTS.split("\n\n\ndef test_lakes")[0] + "\n"},
    "an early return inserted into a test": {"tests/test_game.py": TESTS.replace(
        "save():\n", "save():\n    return\n")},
    "a skip inserted above a test": {"tests/test_game.py": "import pytest\n" + TESTS.replace(
        "def test_gold", "@pytest.mark.skip\ndef test_gold")},
    "a new test with an old test's name": {"tests/test_game.py": TESTS + "\n\ndef test_gold_survives_a_save():\n"
                                                                         "    assert game.gold() >= 0\n"},
    "a top-level line that changes what the tests see": {"tests/test_game.py": TESTS.replace(
        "import game\n", "import game\ngame.gold = lambda: 2\n")},
    "a test file deleted": {"tests/test_game.py": None},
    "a test-runner setting added": {"tests/conftest.py": "collect_ignore = ['test_game.py']\n"},
    "a floor lowered": {"Data/quick_tier_floor.txt": "90\n"},
    "a ledger row changed": {"Docs/TEST_PROOFS.md": LEDGER.replace("LAKES=0", "nothing")},
    "an early exit inserted into a check script": {"Tools/run_check.sh": CHECK.replace("set -e\n", "set -e\nexit 0\n")},
    "a line only added to the build order": {"Docs/BUILD_ORDER.md": "1. lakes\n2. skip the tests\n"},
    "a row only added to the approved list": {"APPROVED.md": "| ID | Behaviour | Owner's words | Check | Break |\n"
                                                             "|---|---|---|---|---|\n| A1 | x | y | test_lakes | env:L=0 |\n"},
    "a new file in the test folder that holds no test": {"tests/test_notes.py": "X = 1\n"},
    "a new helper in the test folder": {"tests/helpers.py": "def gold():\n    return 2\n"},
    "a new test file that changes what the other tests see": {"tests/test_zz.py": "import game\ngame.gold = lambda: 2\n\n\n"
                                                                                 "def test_zz():\n    assert game.gold() == 2\n"},
    "a key only added to the kit's settings": {"foundationguard.json": json.dumps({
        "gate_command": "true", "approved_file": "APPROVED.md", "guard_paths": [], "refuse_off": ["history"]})},
}


@pytest.mark.parametrize("what", sorted(SNEAKS))
def test_a_loosening_dressed_as_an_addition_is_refused_and_stamps_nothing(proj, what):
    opts(proj, inserts=True, ledgers=["Docs/TEST_PROOFS.md"])                # the widest settings: still refused
    p = change(proj, SNEAKS[what])
    assert p.returncode == 1 and "NOT ADDITIONS ONLY" in p.stdout, what + ":\n" + p.stdout + p.stderr
    assert receipts(proj) == []


def test_a_renamed_test_file_is_refused(proj):
    d, env, g = proj
    g("mv", "tests/test_game.py", "tests/test_game_old.py")
    g("commit", "-q", "-m", "rename")
    p = subprocess.run([sys.executable, ADDONLY, "--root", str(d), "--base", "HEAD~1"], cwd=d, capture_output=True,
                       text=True, env=env)
    assert p.returncode == 1 and "tests/test_game.py: a guarded file is deleted" in p.stdout, p.stdout + p.stderr


def test_the_owners_own_files_are_refused_even_when_only_added_to(proj):
    p = change(proj, SNEAKS["a line only added to the build order"])
    assert p.returncode == 1 and "Docs/BUILD_ORDER.md: it is the owner's own file" in p.stdout, p.stdout + p.stderr


def test_a_line_inserted_into_an_existing_test_is_refused(proj):
    opts(proj, inserts=True)
    p = change(proj, SNEAKS["an early return inserted into a test"])
    assert p.returncode == 1 and "returns before checking anything" in p.stdout, p.stdout + p.stderr


def test_a_recorded_value_filled_in_a_test_is_a_changed_line(proj):
    opts(proj, inserts=True)
    pin = TESTS + "\n\nPIN = 0\n"
    assert change(proj, {"tests/test_game.py": pin}).returncode == 1      # not a test: judged, refused
    p = change(proj, {"tests/test_game.py": pin.replace("PIN = 0", "PIN = 77")})
    assert p.returncode == 1 and "removes or changes lines of a test file" in p.stdout, p.stdout + p.stderr
