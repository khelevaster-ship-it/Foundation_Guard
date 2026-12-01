"""FoundationGuard lean: proof. No receipt, no green.

Every run of a check leaves a receipt: "started" before it runs and "finished" after, with the exact code it ran on, how
it ended and where it ran. Receipts live in .git/foundationguard/proof/receipts.jsonl, inside git's own folder, so no
commit can carry or change them. Each line is stamped with a key kept outside the project (~/.foundationguard/stamp.key)
and carries the fingerprint of the line before it, so a line written by hand or changed later is not trusted.
Limit: a program on the same computer that reads the key can still forge a line. It stops a helper's shortcut, not a
determined attack; GitHub's lock is the lock.

The status of each expected check is one word. Only PROVEN is green:
  PROVEN, PASSED ON A RETRY, OUT OF DATE, FAILED, DID NOT FINISH, RUNNING, NEVER RAN, OVERDUE, CLAIMED ONLY

Expected checks are listed in foundationguard.json:
  "expected_checks": [{"name": "replay", "command": "python tools/replay.py", "every_hours": 24,
                       "evidence": "ran \\d+ worlds", "limit_minutes": 60}]
The gate is always on the list as "gate".

  python fg/proof.py               the status of every expected check
  python fg/proof.py run NAME      run one expected check through the receipt runner
  python fg/proof.py show ID       one receipt
"""
import hashlib, hmac, json, os, re, secrets, signal, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C

BOOK = "receipts"
GATE = "gate"
WORDS = {
    "PROVEN": "passed on exactly the code as it is now",
    "PASSED ON A RETRY": "failed and then passed on the same code: not a pass until it passes every time",
    "OUT OF DATE": "passed, but the code has changed since",
    "FAILED": "ran and failed on the code as it is now",
    "DID NOT FINISH": "started and never ended (a crash, a power cut, or it was stopped)",
    "RUNNING": "started a short while ago and hasn't ended yet",
    "NEVER RAN": "no record of it running at all",
    "OVERDUE": "it should run every so often, and the last run is older than that",
    "CLAIMED ONLY": "there is a record, but the kit can't trust it (made in a cloud session, by hand, or changed since)",
}


# ---------- the stamped book ----------

def _key():
    d = os.path.join(os.path.expanduser("~"), ".foundationguard")
    p = os.path.join(d, "stamp.key")
    try:
        with open(p, "rb") as f:
            return f.read().strip()
    except OSError:
        os.makedirs(d, exist_ok=True)
        k = secrets.token_hex(32).encode()
        with open(p, "wb") as f:
            f.write(k)
        return k


def _stamp(rec):
    body = json.dumps({k: v for k, v in rec.items() if k not in ("stamp", "_bad")}, sort_keys=True)
    return hmac.new(_key(), body.encode(), hashlib.sha256).hexdigest()[:32]


def _fp(line):
    return hashlib.sha256(line.encode()).hexdigest()[:16]


def _path(cfg, book):
    return os.path.join(cfg["_home"], "proof", book + ".jsonl")


def _lines(cfg, book):
    try:
        with open(_path(cfg, book), encoding="utf-8") as f:
            return [l for l in f.read().split("\n") if l.strip()]
    except OSError:
        return []


def append(cfg, book, rec):
    lines = _lines(cfg, book)
    rec = dict(rec, prev=_fp(lines[-1]) if lines else "", at=rec.get("at") or time.time())
    rec["stamp"] = _stamp(rec)
    os.makedirs(os.path.dirname(_path(cfg, book)), exist_ok=True)
    with open(_path(cfg, book), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")
    return rec


def read(cfg, book):
    """Every record, oldest first; one the kit can't trust carries "_bad"."""
    out, prev = [], ""
    for line in _lines(cfg, book):
        try:
            rec = json.loads(line)
            rec = rec if isinstance(rec, dict) else {}
        except ValueError:
            rec = {}
        if not hmac.compare_digest(str(rec.get("stamp", "")), _stamp(rec)):
            rec["_bad"] = "its stamp doesn't match (written by hand or changed)"
        elif rec.get("prev", "") != prev:
            rec["_bad"] = "the line before it was changed or removed"
        out.append(rec)
        prev = _fp(line)
    return out


# ---------- the code as it is now ----------

def _git(root, *a):
    p = C.git(root, *a)
    return p.stdout.strip() if p.returncode == 0 else ""


def work_now(root):
    """A fingerprint of changes not committed (tracked changes and new files git doesn't ignore); "" when none."""
    diff = subprocess.run(["git", "diff", "HEAD", "--binary"], cwd=root, capture_output=True).stdout
    new = _git(root, "ls-files", "-o", "--exclude-standard")
    if not diff and not new:
        return ""
    ids = subprocess.run(["git", "hash-object", "--stdin-paths"], cwd=root, input=new + "\n", capture_output=True,
                         text=True).stdout if new else ""
    return hashlib.sha256(diff + new.encode() + ids.encode()).hexdigest()[:20]


def code_now(root):
    """(commit, tree, work): the tree is git's fingerprint of every committed file, work of the changes on top."""
    return _git(root, "rev-parse", "HEAD"), _git(root, "rev-parse", "HEAD^{tree}"), work_now(root)


def where():
    """'cloud' (a Claude Code cloud session), 'ci' or 'pc'. A cloud session is never CI."""
    if os.environ.get("CLAUDE_CODE_REMOTE"):
        return "cloud"
    if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
        return "ci"
    return "pc"


# ---------- receipts ----------

def started(cfg, name):
    commit, tree, work = code_now(cfg["_root"])
    rid = "R" + os.urandom(3).hex().upper()
    append(cfg, BOOK, {"id": rid, "check": name, "event": "started", "commit": commit, "tree": tree, "work": work,
                       "where": where()})
    return rid


def finished(cfg, rid, name, ok, detail=""):
    append(cfg, BOOK, {"id": rid, "check": name, "event": "finished", "ok": bool(ok), "detail": detail[:300],
                       "work": work_now(cfg["_root"])})


def expected(cfg):
    out = [{"name": GATE, "command": "(python fg/gate.py)"}]
    return out + [e for e in cfg.get("expected_checks") or []
                  if isinstance(e, dict) and e.get("name") and e.get("command") and e["name"] != GATE]


def limit(cfg, e):
    return float(e["limit_minutes"]) * 60 if e.get("limit_minutes") else float(cfg.get("check_timeout_s", 1800))


def run_limited(cmd, root, seconds):
    """(exit code, or None when it ran past its limit and was ended with everything it started; output)."""
    win = os.name == "nt"
    p = subprocess.Popen(cmd, shell=True, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", start_new_session=not win)
    try:
        out = p.communicate(timeout=seconds)[0]
        return p.returncode, out or ""
    except subprocess.TimeoutExpired:
        if win:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        else:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                p.kill()
        return None, _drain(p)


def _drain(p):
    try:
        return p.communicate(timeout=10)[0] or ""
    except (subprocess.TimeoutExpired, ValueError):
        return ""


def run(cfg, name):
    e = next((x for x in expected(cfg) if x["name"] == name and name != GATE), None)
    if not e:
        print("FoundationGuard: '%s' is not on the list of expected checks (expected_checks in foundationguard.json)." % name)
        return 2
    rid = started(cfg, name)
    t0 = time.time()
    code, out = run_limited(e["command"], cfg["_root"], limit(cfg, e))
    ok, why = code == 0, "exit %s" % code
    if code is None:
        ok, why = False, "it ran past its time limit (%s), so the kit ended it" % ago(limit(cfg, e))
    elif ok and e.get("evidence") and not re.search(e["evidence"], out):
        ok, why = False, "it ended OK but its output lacks the line that shows it really ran (%s)" % e["evidence"]
    finished(cfg, rid, name, ok, "%s; %d s" % (why, time.time() - t0))
    sys.stdout.write(out[-3000:])
    print("FoundationGuard receipt %s: %s %s (%s)." % (rid, name, "PASSED" if ok else "FAILED", why))
    return 0 if ok else 1


def runs(cfg):
    out = {}
    for r in read(cfg, BOOK):
        rid = r.get("id")
        if not rid:
            continue
        one = out.setdefault(rid, {"id": rid, "check": r.get("check"), "bad": ""})
        one.update({k: v for k, v in r.items() if k not in ("event", "prev", "stamp", "_bad", "at")})
        one["bad"] = one["bad"] or r.get("_bad", "")
        one["started" if r.get("event") == "started" else "finished"] = r.get("at")
    return out


def trusted(r):
    return not r["bad"] and r.get("where") in ("pc", "ci")


def state(cfg, e, all_runs, now, t=None):
    """(word, plain words) for one expected check on the code as it is now."""
    t = t or time.time()
    commit, tree, work = now
    mine = sorted((r for r in all_runs.values() if r.get("check") == e["name"] and r.get("started")),
                  key=lambda r: r["started"])
    if not mine:
        return "NEVER RAN", WORDS["NEVER RAN"]
    last = mine[-1]
    if "finished" not in last:
        if t - last["started"] < limit(cfg, e):
            return "RUNNING", "started %s ago (receipt %s)" % (ago(t - last["started"]), last["id"])
        return "DID NOT FINISH", "started %s ago and never ended (receipt %s)" % (ago(t - last["started"]), last["id"])
    here = [r for r in mine if "finished" in r and r.get("tree") == tree and r.get("work", "") == work]
    word, words = on_this_code(cfg, here, mine, work)
    every = e.get("every_hours")
    if every and word != "FAILED" and t - last["finished"] > float(every) * 3600:
        return "OVERDUE", "should run every %s h; the last run ended %s ago (%s)" % (every, ago(t - last["finished"]), words)
    return word, words


def on_this_code(cfg, here, mine, work):
    if not here:
        done = [r for r in mine if "finished" in r and r.get("ok") and trusted(r)]
        if not done:
            if any(r.get("ok") for r in mine):
                return "CLAIMED ONLY", "only passes the kit can't trust (a cloud session's, or written by hand), on older code"
            return ("FAILED" if mine[-1].get("ok") is False and not work else "NEVER RAN"), describe(mine[-1])
        last = done[-1]
        behind = _git(cfg["_root"], "rev-list", "--count", (last.get("commit") or "") + "..HEAD") or "?"
        also = "; there are also changes not yet committed" if work else ""
        return "OUT OF DATE", "passed on %s, %s commit(s) ago%s (receipt %s)" % (str(last.get("commit"))[:9], behind, also,
                                                                                last["id"])
    if not all(trusted(r) for r in here):
        r = next(r for r in here if not trusted(r))
        return "CLAIMED ONLY", "receipt %s: %s; run it again on this computer to prove it" % (
            r["id"], r["bad"] or "it ran in a %s session" % r.get("where"))
    oks = [bool(r.get("ok")) for r in here]
    last = here[-1]
    if not oks[-1]:
        return "FAILED", describe(last)
    if all(oks):
        return "PROVEN", "passed on this exact code (receipt %s, %s ago)" % (last["id"], ago(time.time() - last["finished"]))
    return "PASSED ON A RETRY", "failed %d time(s), then passed, on this same code (receipt %s)" % (oks.count(False), last["id"])


def describe(r):
    return "receipt %s: %s (%s)" % (r["id"], "passed" if r.get("ok") else "failed", r.get("detail", ""))


def ago(s):
    s = max(0, int(s))
    return "%d h %d min" % (s // 3600, s % 3600 // 60) if s >= 3600 else "%d min" % (s // 60) if s >= 60 else "%d s" % s


def status(cfg):
    all_runs, now = runs(cfg), code_now(cfg["_root"])
    return [(e["name"],) + state(cfg, e, all_runs, now) for e in expected(cfg)]


def main(argv):
    cfg = C.load()
    if argv[:1] == ["run"] and len(argv) > 1:
        return run(cfg, argv[1])
    if argv[:1] == ["show"] and len(argv) > 1:
        r = runs(cfg).get(argv[1])
        if not r:
            print("FoundationGuard: no receipt %s." % argv[1])
            return 1
        for k in ("id", "check", "commit", "tree", "work", "where", "ok", "detail", "bad"):
            print("  %s: %s" % (k, r.get(k)))
        return 0
    rows = status(cfg)
    for c, w, why in rows:
        print("  %-18s %s: %s" % (w, c, why))
    print("FoundationGuard: only PROVEN is green.")
    return 0 if all(w == "PROVEN" for _, w, _ in rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
