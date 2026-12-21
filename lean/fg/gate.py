"""FoundationGuard lean: the upload gate. Only the exact version that passed the checks uploads.

  python fg/gate.py                      check this commit and, if it passes, upload exactly it to the work branch
  python fg/gate.py --gate               check only (records the pass; may run on a scratch copy of the project)
  python fg/gate.py --owner-yes "words"  the owner's yes to the held approved-list lines (the owner's own terminal only)

The checks, in order (the quick ones first, so a long test run isn't wasted):
  1. the approved list as written: every row names a check and a way to break it;
  2. no keys or passwords in the lines being uploaded (secrets_allow.txt lists the owner's exceptions);
  3. no words from "commit_message_block" in the commit messages being uploaded;
  4. the project's tests (gate_command), with a fresh test report, and gate_pass_regex if set;
  5. every approved behaviour's check ran and passed;
  6. the extras the project lists ("extras": code shape, docs ...), each a command that must exit 0;
  7. a change to a check that guards an approved behaviour waits for the owner's yes.
How the checks run (gate_command, extras, the pass line ...) is read from main's foundationguard.json, never the work
branch's. Test settings handed in through the environment (PYTHONPATH, PYTEST_ADDOPTS, GIT_CONFIG ...) are dropped.
Never forced, never tags, never a protected branch, never a folder with uncommitted changes, and nothing if the commit
or folder changes while the checks run. Every run leaves a receipt (fg/proof.py); the pass goes in the kit's stamped
book, which git's pre-push hook reads, so a push made any other way must be the same commit.
"""
import json, os, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C
import proof as P
import approved as A
import secretscan as S
import note as N

SAY = "FoundationGuard: "
ME = os.path.abspath(__file__).replace("\\", "/")


def msys_pty_name(name):
    """True for the pipe name Git Bash's own window (mintty) gives a program's input: Windows Python sees a pipe there,
    though the owner is typing at it."""
    return bool(re.search(r"\\(msys|cygwin)-[0-9a-f]+-pty\d+-from-master$", name or ""))


def typed_at(f):
    """True when this input is a person's terminal: a real one, or Git Bash's own window on Windows."""
    if f.isatty():
        return True
    if os.name != "nt":
        return False
    try:
        import ctypes, msvcrt
        buf = ctypes.create_string_buffer(4 + 2 * 1024)
        if not ctypes.windll.kernel32.GetFileInformationByHandleEx(msvcrt.get_osfhandle(f.fileno()), 2, buf,
                                                                    ctypes.sizeof(buf)):
            return False
        n = int.from_bytes(buf.raw[:4], "little")
        return msys_pty_name(buf.raw[4:4 + n].decode("utf-16-le", "replace"))
    except Exception:
        return False


RUN_KEYS = ("gate_command", "gate_pass_regex", "test_log", "extras", "approved_file", "check_command", "secret_scan",
            "commit_message_block", "gate_timeout_s", "check_timeout_s", "protected_branches", "work_branch")


def mains_rules(cfg):
    """cfg with how the checks run taken from main's foundationguard.json, when main has one."""
    base = N.main_ref(cfg)
    if not base:
        return cfg
    p = C.git(cfg["_root"], "show", "%s:foundationguard.json" % base)
    if p.returncode != 0:
        return cfg
    try:
        mains = json.loads(p.stdout.lstrip("\ufeff"))
    except ValueError:
        return cfg
    out = dict(cfg)
    for k in RUN_KEYS:
        if k in mains or k in C.DEFAULTS:
            out[k] = mains.get(k, C.DEFAULTS.get(k))
        else:
            out.pop(k, None)
    if any(out.get(k) != cfg.get(k) for k in RUN_KEYS):
        print(SAY + "this branch changes how the checks run (foundationguard.json); main's way is used until the owner "
                    "merges it.")
    return out


def head(root):
    return C.git(root, "rev-parse", "HEAD").stdout.strip()


def untracked(root):
    """Files in the folder that aren't in the commit and aren't ignored: a test could read them (a conftest.py)."""
    return [x for x in C.git(root, "ls-files", "--others", "--exclude-standard").stdout.splitlines() if x]


def clean(root):
    return C.git(root, "status", "--porcelain", "--untracked-files=no").stdout.strip() == ""


def refuse_reason(cfg, argv, br):
    if any(a in argv for a in ("--force", "-f", "--tags", "--mirror", "--delete", "--no-verify")):
        return "force, tag, mirror, delete and no-verify are never allowed."
    if not br and "--gate" not in argv:         # a check-only run may stand on a scratch copy (detached)
        return "not on a branch."
    if br.lower() in [b.lower() for b in cfg["protected_branches"]]:
        return "'%s' is protected; it changes only through a pull request the owner merges." % br
    if cfg.get("work_branch") and br != cfg["work_branch"] and "--gate" not in argv:
        return "this project uploads only '%s'." % cfg["work_branch"]
    if not clean(cfg["_root"]):
        return "commit your changes first (the gate tests a commit, not a folder)."
    return None


def upload_range(cfg):
    root = cfg["_root"]
    up = C.git(root, "rev-parse", "--verify", "-q", (cfg.get("work_branch") or "") + "@{upstream}").stdout.strip()
    if up:
        return up + "..HEAD"
    base = N.main_ref(cfg)
    mb = C.git(root, "merge-base", base, "HEAD").stdout.strip() if base else ""
    return (mb + "..HEAD") if mb else None


def upload_base(cfg):
    """What this upload is judged against: the copy already uploaded, or main's merge base for a new branch."""
    root = cfg["_root"]
    br = cfg.get("work_branch") or C.git(root, "branch", "--show-current").stdout.strip()
    if br:                                  # asked of GitHub itself: a local ref or upstream setting can't stand in
        p = C.git(root, "ls-remote", "origin", "refs/heads/" + br)
        sha = p.stdout.split()[0] if p.returncode == 0 and p.stdout.strip() else ""
        if sha and C.git(root, "merge-base", "--is-ancestor", sha, "HEAD").returncode == 0:
            return sha, "origin/" + br
    return N.main_ref(cfg), None


def message_problem(cfg, rng):
    rules = [r for r in cfg.get("commit_message_block") or [] if isinstance(r, dict) and r.get("pattern")]
    if not rules or not rng:
        return None
    log = C.git(cfg["_root"], "log", "--format=%H%x00%B%x01", rng).stdout
    for entry in log.split("\x01"):
        if "\x00" not in entry:
            continue
        h, msg = entry.strip().split("\x00", 1)
        for r in rules:
            if re.search(r["pattern"], msg):
                return "commit %s: %s" % (h[:10], r.get("why") or "its message holds words this project keeps out")
    return None


def run_tests(cfg):
    """(ok, report)."""
    root = cfg["_root"]
    if not cfg.get("gate_command"):
        return False, "no gate_command in foundationguard.json"
    if cfg.get("test_log"):
        log = os.path.join(root, cfg["test_log"])
        os.makedirs(os.path.dirname(log) or root, exist_ok=True)
        if os.path.exists(log):
            os.remove(log)                        # an old report is never read as this run's
    code, out = P.run_limited(cfg["gate_command"], root, float(cfg.get("gate_timeout_s", 6 * 3600)))
    if code is None:
        return False, "the tests ran past their time limit and were ended:\n" + out[-1500:]
    if code != 0:
        return False, "the tests failed (exit %d):\n%s" % (code, out[-2000:])
    if cfg.get("test_log") and not os.path.exists(os.path.join(root, cfg["test_log"])):
        return False, "the tests said they passed but wrote no test report (%s), so nobody can tell what ran" % cfg["test_log"]
    if cfg.get("gate_pass_regex") and not re.search(cfg["gate_pass_regex"], out):
        return False, "the tests' output lacks its pass line (gate_pass_regex)"
    return True, "TESTS passed"


def run_extras(cfg):
    bad, report = [], []
    for cmd in cfg.get("extras") or []:
        code, out = P.run_limited(cmd, cfg["_root"], float(cfg.get("check_timeout_s", 1800)))
        report.append("EXTRA %s: %s" % (cmd, "ok" if code == 0 else "stopped the upload"))
        if code != 0:
            bad.append("%s:\n%s" % (cmd, out[-800:]))
    return bad, "\n".join(report)


def checks(cfg):
    """(ok, report, note)."""
    rng = upload_range(cfg)
    report = []
    ok, msg = A.check(cfg, written_only=True)
    first = [] if ok else [msg]
    if cfg.get("secret_scan", True):
        ok, msg = S.check(cfg, rng)
        report.append(msg)
        if not ok:
            first.append(msg)
    why = message_problem(cfg, rng)
    if why:
        first.append("COMMIT MESSAGE: " + why)
    loose = untracked(cfg["_root"])
    if loose:
        first.append("UNTRACKED: files that aren't in the commit could change what the tests see, so the pass wouldn't "
                     "be this commit's: %s%s. Commit them, move them out of the project, or add them to .gitignore."
                     % (", ".join(loose[:8]), " and %d more" % (len(loose) - 8) if len(loose) > 8 else ""))
    if first:
        return False, "\n".join(first + ["(the tests were not run: these quick checks stopped the upload first)"]), None
    ok, msg = run_tests(cfg)
    report.append(msg)
    if not ok:
        return False, "\n".join(report), None
    ok, msg = A.check(cfg)
    report.append(msg)
    if not ok:
        return False, "\n".join(report), None
    bad, msg = run_extras(cfg)
    if msg:
        report.append(msg)
    if bad:
        return False, "\n".join(report + bad), None
    n = N.build(cfg, *upload_base(cfg))
    if n["hold"] and not n["yes"]:
        report.append("APPROVED: a check that guards something the owner approved changed; it waits for the owner's yes")
        return False, "\n".join(report), n
    return True, "\n".join(report), n


def passes(cfg):
    """The commits the gate passed, newest last, from the stamped book (a line written by hand isn't trusted): the last one,
    and any of the past three days, so two folders that share the book don't undo each other's pass."""
    good = [r for r in P.read(cfg, "passes") if not r.get("_bad") and r.get("commit")]
    return [r["commit"] for r in good if r is good[-1] or time.time() - r["at"] < 3 * 86400]


def gate_once(cfg, h):
    """0 when this exact commit has passed (now or before), 1 when it is stopped."""
    if h in passes(cfg):
        print(SAY + "%s already passed the gate." % h[:10])
        return 0
    rid = P.started(cfg, P.GATE)
    t0 = time.time()
    ok, report, n = checks(cfg)
    last = (report.strip().splitlines() or ["(no report)"])[-1]
    P.finished(cfg, rid, P.GATE, ok, "%s; %d s" % (last, time.time() - t0))
    print(report)
    if n is not None:
        print("\n" + N.text(n, short=True))
    if not ok:
        print(SAY + "the gate did not pass (receipt %s): nothing uploaded." % rid)
        return 1
    if head(cfg["_root"]) != h or not clean(cfg["_root"]):
        print(SAY + "the commit or the folder changed while the checks ran: nothing uploaded. Run it again.")
        return 1
    P.append(cfg, "passes", {"commit": h, "receipt": rid, "where": P.where()})
    print(SAY + "gate passed on %s (receipt %s)." % (h[:10], rid))
    return 0


def owner_yes(cfg, argv):
    i = argv.index("--owner-yes")
    words = argv[i + 1].strip() if i + 1 < len(argv) else ""
    if len(words) < 4:
        print(SAY + 'the owner\'s yes needs their own words: python %s --owner-yes "why, in your words"' % ME)
        return 1
    n = N.build(cfg, *upload_base(cfg))
    if not n["hold"]:
        print(SAY + "nothing is waiting for your yes.")
        return 0
    h = head(cfg["_root"])
    print(SAY + "your yes would cover commit %s and these line(s):\n" % h[:7] +
          "\n".join("  - %s: %s" % (w, k) for k, w, _ in n["hold"]))
    if not typed_at(sys.stdin):                    # a pasted or piped yes never saw the list above
        print(SAY + "the owner's yes is typed at the prompt in their own terminal; nothing was recorded.")
        return 1
    try:
        typed = input("Type %s (the commit above) to say yes, anything else to stop: " % h[:7]).strip()
    except EOFError:
        typed = ""
    if typed.lower() != h[:7].lower():
        print(SAY + "not recorded.")
        return 1
    P.append(cfg, "owner_yes", {"commit": h, "covers": n["hold"], "words": words[:300], "where": P.where()})
    print(SAY + "your yes is recorded for %d line(s)." % len(n["hold"]))
    return 0


def push(cfg, h, br):
    root = cfg["_root"]
    p = C.git(root, "push", "-u", "origin", "%s:refs/heads/%s" % (h, br))
    print((p.stdout + p.stderr).strip()[-800:])
    if p.returncode != 0:
        print(SAY + "NOT UPLOADED. The checks passed, but the upload itself failed (git's words above).")
        return 1
    C.git(root, "branch", "--set-upstream-to=origin/%s" % br, br)
    print(SAY + "uploaded %s to %s." % (h[:10], br))
    return 0


def main(argv):
    for k in [k for k in os.environ if k.startswith(("GIT_CONFIG", "PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME")) or
              k in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "GIT_DIR", "GIT_WORK_TREE", "NODE_OPTIONS", "FG_BREAK")]:
        os.environ.pop(k, None)                   # no settings handed in from outside
    cfg = mains_rules(C.load())
    if "--owner-yes" in argv:
        return owner_yes(cfg, argv)
    root = cfg["_root"]
    br = C.git(root, "branch", "--show-current").stdout.strip()
    why = refuse_reason(cfg, argv, br)
    if why:
        print(SAY + why)
        return 1
    h = head(root)
    if gate_once(cfg, h):
        return 1
    if "--gate" in argv:
        return 0
    return push(cfg, h, br)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
