"""FoundationGuard lean: the plain note. One summary at each upload, a daily list, and one note at each merge.

The owner never judges code. They read short lines in fixed sentences, and merging is their yes. The lines come from the
weakened-check counter (extras/counter/facts.py), which compares every existing check with main's copy of it and says
what was removed, turned off, made unable to fail, loosened, or changed in a way it can't judge. It reads main's version
of each check and never the helper's wording. Changes to the owner's own files (foundationguard.json's "owner_only",
the approved list) are listed as "your files changed".

One kind of line also stops the upload until the owner says yes: a change to a check that guards an approved behaviour.
The owner says yes in their own terminal with `python fg/gate.py --owner-yes "their words"`; a helper can't.

  python fg/note.py            the note for the work so far (against main), as the owner will read it
  python fg/note.py --daily    the daily list: the same, short, for the owner's daily message
  python fg/note.py --merge    the note for the top of the pull request (Markdown)
"""
import fnmatch, hashlib, json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COUNTER = os.path.join(KIT, "extras", "counter", "facts.py")
GATE = os.path.join(KIT, "fg", "gate.py").replace("\\", "/")


def main_ref(cfg):
    root = cfg["_root"]
    for b in cfg.get("protected_branches") or ["main"]:
        for ref in ("origin/" + b, b):
            if C.git(root, "rev-parse", "--verify", "-q", ref).returncode == 0:
                return ref
    return None


def changed_files(cfg, base, head="HEAD"):
    root = cfg["_root"]
    mb = C.git(root, "merge-base", base, head).stdout.strip()
    if not mb:
        return None, []
    return mb, [x for x in C.git(root, "diff", "--name-only", mb, head).stdout.splitlines() if x]


def matches(path, globs):
    return any(fnmatch.fnmatch(path, g) or fnmatch.fnmatch(path, g.replace("/**/", "/")) or
               (g.endswith("/**") and path.startswith(g[:-3] + "/")) for g in globs)


def count(cfg, base, head="HEAD"):
    """{"found": [[kind, what, evidence]], "line": ..., "facts": ..., "rings": bool, "counter": bool}."""
    if not os.path.exists(COUNTER):
        return {"found": [], "line": "The weakened-check counter isn't installed, so changes to checks aren't counted.",
                "facts": "", "rings": False, "counter": False}
    p = subprocess.run([sys.executable, COUNTER, "--root", cfg["_root"], "--base", base, "--head", head, "--json"],
                       cwd=cfg["_root"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        out = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"found": [["possible", "the counter could not run", (p.stderr or p.stdout)[-200:]]],
                "line": "For your review: the counter could not run, so the kit can't say what changed in the checks.",
                "facts": "", "rings": True, "counter": True}
    out["counter"] = True
    return out


def approved_findings(cfg, found, mb):
    """The counter's lines that touch an approved behaviour: these stop the upload until the owner's yes."""
    import approved as A
    text = C.git(cfg["_root"], "show", "%s:%s" % (mb, cfg["approved_file"])).stdout if mb else ""
    checks = {r["check"].split("::")[-1].strip("` ") for r in A.rows_from_text(text) if r["check"]}
    plain = set()
    for c in checks:
        sys.path.insert(0, os.path.dirname(COUNTER))
        try:
            import facts as F
            plain.add(F.plain(c))
        except Exception:
            plain.add(c)
    hold = []
    for kind, what, evidence in found:
        if kind in ("value changed", "rewritten", "lock"):
            continue
        if what.startswith("approved behaviour") or "approved promise" in (evidence or "") or what in plain or what in checks:
            hold.append([kind, what, evidence])
    return hold


def fingerprint(items):
    return hashlib.sha256(json.dumps(sorted(map(list, items))).encode()).hexdigest()[:16]


def owner_said_yes(cfg, hold):
    """True when every held approved-list line is covered by an owner's yes on record."""
    if not hold:
        return True
    import proof as P
    yeses = [r for r in P.read(cfg, "owner_yes") if not r.get("_bad")]
    covered = {fingerprint([h]) for r in yeses for h in r.get("covers", [])}
    return all(fingerprint([h]) in covered for h in hold)


def build(cfg, base=None, label=None, head="HEAD"):
    """Everything the note says: {"base", "commits", "counted", "owner_files", "hold", "yes"}. The base is main unless
    given: the gate gives the copy already uploaded, so an upload is judged on what it adds."""
    base = base or main_ref(cfg)
    if not base:
        return {"base": None, "commits": 0, "counted": None, "owner_files": [], "hold": [], "yes": True}
    mb, files = changed_files(cfg, base, head)
    commits = int(C.git(cfg["_root"], "rev-list", "--count", "%s..%s" % (mb, head)).stdout.strip() or 0) if mb else 0
    counted = count(cfg, base, head)
    mine = list(cfg.get("owner_only") or []) + [cfg["approved_file"], "foundationguard.json", "secrets_allow.txt"]
    owner_files = [f for f in files if matches(f, mine)]
    hold = approved_findings(cfg, counted["found"], mb)
    return {"base": label or base, "commits": commits, "counted": counted, "owner_files": owner_files, "hold": hold,
            "yes": owner_said_yes(cfg, hold)}


def text(n, short=False):
    if not n["base"]:
        return "FoundationGuard: no main branch to compare with, so there is no note yet."
    c = n["counted"]
    lines = ["Compared with %s: %d commit(s)." % (n["base"], n.get("commits", 0)), c["line"]]
    if c.get("facts") and not short:
        lines.append(c["facts"])
    elif short:
        lines += ["- %s: %s" % (w, k) for k, w, _ in c["found"] if k not in ("value changed", "rewritten")][:12]
    if n["owner_files"]:
        lines.append("Your files changed since %s: " % n["base"] + ", ".join(n["owner_files"][:12]) +
                     (" and %d more" % (len(n["owner_files"]) - 12) if len(n["owner_files"]) > 12 else "") + ".")
    if n["hold"] and not n["yes"]:
        lines.append("WAITS FOR YOUR YES: a check that guards something you approved changed (%d line(s) above). "
                     "In your own terminal: python %s --owner-yes \"your words\"" % (len(n["hold"]), GATE))
    return "\n".join(lines)


def main(argv):
    os.environ.pop("FG_BREAK", None)              # the full kit's old test switch never reaches the counts
    cfg = C.load()
    n = build(cfg)
    body = text(n, short="--daily" in argv)
    if "--merge" in argv:
        body = "## FoundationGuard's note (counted by the kit, not written by the helper)\n\n" + body
    print(body)
    os.makedirs(cfg["_home"], exist_ok=True)
    with open(os.path.join(cfg["_home"], "daily.md" if "--daily" in argv else "note.md"), "w", encoding="utf-8") as f:
        f.write(body + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
