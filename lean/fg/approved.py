"""FoundationGuard lean: the approved list, and proving each check by breaking its feature.

The approved list (APPROVED.md, or foundationguard.json's approved_file) holds one table row per behaviour the owner
signed off:
  | ID | Behaviour | Owner's words | Check | Break |
  | A001 | Old saves still load | "Yes, keep that" (owner, 2026-11-05) | test_old_saves | env:SAVE_COMPAT=0 |
Check names the automatic check that guards it. Break says how to break the feature on purpose so the check can be
proven: env:NAME=VALUE (set while the check runs) or patch:path/to/file.patch (applied, run, then taken off). A table
whose header names its columns (Check, Break, Behaviour ...) may put them in any order.

At upload the gate fails if a row has no check or no break, or if its check didn't run and pass in the gate's test log.

  python fg/approved.py              the rows, checked against the last test log
  python fg/approved.py --prove ID   run one row's check whole (must pass), then broken (must fail); --all for every row
"""
import os, re, subprocess, sys, time, xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C

FIXED = {"behaviour": 1, "words": 2, "check": 3, "break": 4}
NAMES = {"behaviour": ("behaviour", "behavior"), "words": ("owner's words", "words", "owner words"),
         "check": ("check", "checks"), "break": ("break", "breaks")}


def cells(line):
    return [x.strip() for x in line.strip().strip("|").split("|")]


def columns(header):
    c = [x.lower() for x in cells(header or "")]
    named = {k: next((i for i, h in enumerate(c) if h in names), None) for k, names in NAMES.items()}
    if named["check"] is None or named["break"] is None:
        return dict(FIXED)
    return {k: (i if i is not None else FIXED[k]) for k, i in named.items()}


def row_of(line, col):
    c = cells(line)
    if len(c) < 5 or not re.match(r"^[A-Za-z][A-Za-z0-9_.-]*$", c[0]) or c[0].lower() == "id":
        return None
    get = lambda k: c[col[k]] if col[k] < len(c) else ""
    return {"id": c[0], "behaviour": get("behaviour"), "words": get("words"), "check": get("check"), "break": get("break")}


def rows_from_text(text):
    out, col = [], dict(FIXED)
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            continue
        if cells(line)[0].lower() == "id":
            col = columns(line)
        r = row_of(line, col)
        if r:
            out.append(r)
    return out


def rows(cfg):
    p = os.path.join(cfg["_root"], cfg["approved_file"])
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return rows_from_text(f.read())


def results(log):
    """{check name: passed} from a JUnit or NUnit XML report, or from 'PASS name' / 'FAIL name' lines."""
    res = {}
    if not log or not os.path.exists(log):
        return res
    with open(log, encoding="utf-8", errors="replace") as f:
        txt = f.read()
    if not txt.lstrip().startswith("<"):
        return {m.group(2): m.group(1) == "PASS" for m in re.finditer(r"^(PASS|FAIL|SKIP)\s+(\S+)", txt, re.M)}
    tree = ET.fromstring(txt)
    for tc in tree.iter("testcase"):
        bad = any(ch.tag in ("failure", "error", "skipped") for ch in tc)
        for n in (tc.get("name"), (tc.get("classname") or "") + "." + (tc.get("name") or "")):
            res[n] = res.get(n, True) and not bad
    for tc in tree.iter("test-case"):
        for n in (x for x in (tc.get("name"), tc.get("fullname")) if x):
            res[n] = res.get(n, True) and tc.get("result") == "Passed"
    return res


def problem(r, got, have_log):
    if not r["check"] or r["check"] in ("-", "none"):
        return "%s: no check named" % r["id"]
    if not re.match(r"^(env:[A-Za-z_]\w*=.*|patch:.+)$", r["break"]):
        return "%s: no way to break it on purpose (Break column), so its check can't be proven" % r["id"]
    if not have_log:
        return None
    c = r["check"]
    hit = [v for k, v in got.items() if k == c or k.endswith("." + c) or k.endswith("::" + c)]
    if not hit:
        return "%s: its check %s didn't run" % (r["id"], c)
    if not all(hit):
        return "%s: its check %s failed" % (r["id"], c)
    return None


def check(cfg, written_only=False):
    """(ok, report). written_only: judge the rows as written, before any test has run."""
    R = rows(cfg)
    log = os.path.join(cfg["_root"], cfg["test_log"]) if cfg.get("test_log") and not written_only else None
    got = results(log)
    bad = [p for p in (problem(r, got, bool(log)) for r in R) if p]
    return not bad, "APPROVED %d of %d approved behaviours checked" % (len(R) - len(bad), len(R)) + \
        ("" if not bad else ":\n  " + "\n  ".join(bad))


# ---------- proving ----------

def run_check(cfg, check, env_extra=None):
    env = dict(os.environ, **(env_extra or {}))
    cmd = cfg["check_command"].replace("{check}", check)
    try:
        p = subprocess.run(cmd, shell=True, cwd=cfg["_root"], env=env, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=float(cfg.get("check_timeout_s", 1800)))
    except subprocess.TimeoutExpired:
        return False, "ran past check_timeout_s"
    return p.returncode == 0, (p.stdout + p.stderr)[-600:]


def prove(cfg, r):
    """{"id", "verdict": BITES | HOLLOW | ALREADY FAILING | BREAK DOESN'T FIT | NO BREAK, "detail"}."""
    if not cfg.get("check_command"):
        return {"id": r["id"], "verdict": "NO BREAK", "detail": "no check_command in foundationguard.json"}
    ok0, out0 = run_check(cfg, r["check"])
    if not ok0:
        return {"id": r["id"], "verdict": "ALREADY FAILING", "detail": out0}
    brk, root = r["break"], cfg["_root"]
    if brk.startswith("env:"):
        k, v = brk[4:].split("=", 1)
        ok1, _ = run_check(cfg, r["check"], {k: v})
    elif brk.startswith("patch:"):
        patch = os.path.join(root, brk[6:])
        a = C.git(root, "apply", patch)
        if a.returncode != 0:
            return {"id": r["id"], "verdict": "BREAK DOESN'T FIT", "detail": a.stderr[-400:]}
        try:
            ok1, _ = run_check(cfg, r["check"])
        finally:
            C.git(root, "apply", "-R", patch)
    else:
        return {"id": r["id"], "verdict": "NO BREAK", "detail": "the Break column holds no env: or patch: recipe"}
    return {"id": r["id"], "verdict": "HOLLOW" if ok1 else "BITES",
            "detail": "the check still passed with the feature broken" if ok1 else ""}


def main(argv):
    cfg = C.load()
    if "--prove" in argv:
        import proof as P
        R = rows(cfg)
        if "--all" not in argv:
            want = argv[argv.index("--prove") + 1] if len(argv) > argv.index("--prove") + 1 else ""
            R = [r for r in R if r["id"] == want]
        bad = 0
        for r in R:
            t = time.time()
            res = prove(cfg, r)
            commit, tree, work = P.code_now(cfg["_root"])
            P.append(cfg, "bites", {"row": r["id"], "verdict": res["verdict"], "commit": commit, "tree": tree,
                                    "work": work, "where": P.where(), "seconds": round(time.time() - t, 1)})
            print("PROVE %s: %s %s" % (r["id"], res["verdict"], res["detail"][:200]))
            bad += res["verdict"] != "BITES"
        print("PROVE: %d of %d bite" % (len(R) - bad, len(R)))
        return 1 if bad or not R else 0
    ok, msg = check(cfg)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
