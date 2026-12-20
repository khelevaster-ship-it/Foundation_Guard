"""FoundationGuard lean: the project's settings, foundationguard.json at the project's top folder.

Keys the lean kit reads (every one optional except gate_command):
  gate_command        the project's tests, e.g. "python -m pytest -q" or "bash Tools/Scripts/prepush_tests.sh"
  gate_pass_regex     a line the gate's output must hold as well as exiting 0
  test_log            a JUnit report the gate writes; removed before each run so an old one is never read as new
  protected_branches  never uploaded to by a helper (default main, master)
  work_branch         if set, the only branch the upload step sends
  approved_file       the approved list (default APPROVED.md)
  check_command       how one approved check runs on its own, with {check} for its name
  check_timeout_s     how long one check may run (default 1800)
  expected_checks     checks that must keep running, with their receipts (see fg/proof.py)
  secret_scan         true (default): no keys in what is uploaded
  commit_message_block  [{"pattern": "...", "why": "..."}]: words that never go into a commit message
  extras              commands the gate also runs, each a line in the project's own gate (code shape, docs ...)
  checks              where the project's checks live, for the counter (globs); else guard_paths
  owner_only          the owner's own files: changes to them are shown in the note as "your files changed"
  upload_commands     the owner's upload or wait commands the AI tool may run without asking (setup's permission)
  block_while_running, job_patterns, extra_block, also_guard, refuse_off   the refuse list's project lines (fg/refuse.py)
  strict              true: the refuse list also reads each line the way it will run (extras/strict; setup --strict)
Keys from the full kit that lean doesn't use (box_hours, chat_first ...) are listed by setup as unused, never an error.
"""
import json, os, subprocess, sys

DEFAULTS = {
    "protected_branches": ["main", "master"],
    "work_branch": None,
    "gate_command": None,
    "gate_pass_regex": None,
    "test_log": None,
    "approved_file": "APPROVED.md",
    "check_command": None,
    "check_timeout_s": 1800,
    "expected_checks": [],
    "secret_scan": True,
    "commit_message_block": [],
    "extras": [],
    "checks": [],
    "owner_only": [],
}
USED = set(DEFAULTS) | {"guard_paths", "block_while_running", "job_patterns", "extra_block", "also_guard", "refuse_off", "strict",
                        "upload_commands", "additions_only", "_comment"}


def _utf8():
    for s in (sys.stdout, sys.stderr):
        try:
            if s and (s.encoding or "").lower().replace("-", "") != "utf8":
                s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def find_root(start=None):
    d = os.path.abspath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    while True:
        if os.path.exists(os.path.join(d, "foundationguard.json")):
            return d
        if os.path.dirname(d) == d:
            raise SystemExit("FoundationGuard: no foundationguard.json here or above; run the owner's setup first.")
        d = os.path.dirname(d)


def load(root=None):
    _utf8()
    root = root or find_root()
    with open(os.path.join(root, "foundationguard.json"), encoding="utf-8-sig") as f:
        cfg = dict(DEFAULTS, **json.load(f))
    cfg["_root"] = root
    cfg["_home"] = state_home(root)
    return cfg


def unused(cfg):
    return sorted(k for k in cfg if not k.startswith("_") and k not in USED)


def state_home(root):
    """The kit's own records, inside git's folder so no commit can carry or change them: .git/foundationguard."""
    p = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=root, capture_output=True, text=True)
    g = p.stdout.strip() if p.returncode == 0 and p.stdout.strip() else ".git"
    d = os.path.join(root, g) if not os.path.isabs(g) else g
    return os.path.join(d, "foundationguard")


def git(root, *a, check=False):
    p = subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and p.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(a), p.stderr.strip()[:300]))
    return p
