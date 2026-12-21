"""FoundationGuard: a stamped receipt that a range of commits only adds new test files to the guarded tests.

Some projects have the owner land every change to a guarded file by hand, so that no helper can quietly loosen what
"passing" means. Most of those changes only add tests. This judges a range of commits on the diff itself and, when
every guarded file in it is a new test file in a folder the owner listed, writes a stamped receipt for that exact
range, which the project's own rules can let stand in for the owner's hand.

  python extras/counter/addonly.py --base <commit> [--head HEAD] [--root <project>]
      exit 0: "ADDITIONS ONLY", and the receipt in the kit's stamped book (.git/foundationguard/proof/additions.jsonl)
      exit 1: each file that isn't, with its reason; nothing is recorded
  python extras/counter/addonly.py --verify <commit>
      exit 0 only when a stamped receipt ends at exactly that commit (a line written by hand isn't trusted)

Settings (foundationguard.json), all the owner's:
  "additions_only": {"paths": ["tests/**"],   the folders where a new test file may land this way (required)
                     "ledgers": [],           ledger files (also in "ledgers") whose rows only added may pass, counts
                                              moved by just those; only the files named here, never a whole kind
                     "inserts": false}        also pass new tests inserted into a test file there (no line removed or
                                              changed, and the add-only reader finds nothing)
What passes: a new file (git's status A) in those folders whose name marks it as a test, that holds a test, and whose
top-level lines can't change what the other tests see. Files outside the guard are listed and left to the gate's tests.
What never passes: any other change to a guarded file (changed, deleted, renamed, made unreadable, or outside those
folders); the approved list, the owner's own files ("owner_only"), the kit, its settings and hooks, and the test
runner's settings (conftest.py, pytest.ini ...), whatever the change.

A guess from text, like the rest of the kit: a new test can still change what other tests see in ways this doesn't
read. The gate still runs every test, and the project's own break proofs still have to fail.
"""
import argparse, difflib, json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adds as AD
import config as C
import paths as P

LEAN_FG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "fg")
SAY = "FoundationGuard additions-only: "


def _git(root, *a):
    return subprocess.run(["git", *a], cwd=root, capture_output=True)


def _text(root, rev, path):
    """The file at a commit, or None when it can't be read as text."""
    p = _git(root, "cat-file", "-p", "%s:%s" % (rev, path))
    if p.returncode != 0 or b"\0" in p.stdout:
        return None
    try:
        return p.stdout.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError:
        return None


def owners(cfg):
    """Files no helper's change passes here, whatever it is."""
    out = list(C.ALWAYS_GUARDED) + C._runner_files(cfg) + list(cfg.get("owner_only") or [])
    out += [cfg[k] for k in ("approved_file", "merge_signoff_file") if cfg.get(k)]
    out += [(cfg.get("state_dir") or ".foundationguard").strip("/") + "/**"]
    out += [g for g, d in (cfg.get("guard_decisions") or {}).items() if d == "deny"]
    return out


def only_inserts(old, new):
    """True when the new text is the old one with lines inserted, and nothing removed or changed."""
    ol, nl = old.split("\n"), new.split("\n")
    return all(op in ("equal", "insert") for op, *_ in
               difflib.SequenceMatcher(None, ol, nl, autojunk=False).get_opcodes())


def judge_file(cfg, root, base, head, status, path):
    """None when this file's change may land without the owner's hand; else the plain reason."""
    import ledgers as LG
    opt = cfg.get("additions_only") or {}
    if P.matches(path, owners(cfg)):
        return "it is the owner's own file (the approved list, the kit or its settings, or listed in owner_only)"
    if not (P.matches(path, C.guard_globs(cfg)) or AD.is_test_file(path, cfg)):
        return None
    if status not in ("A", "M"):
        return "a guarded file is %s" % {"D": "deleted", "T": "changed in kind (a link or a folder)"}.get(status[:1],
                                                                                                       "renamed or copied")
    ledger = status == "M" and P.matches(path, [g for g in opt.get("ledgers") or [] if isinstance(g, str)]) and \
        LG.kind_of(cfg, path)
    if not ledger and not P.matches(path, opt.get("paths") or []):
        return "it is a guarded file outside the folders listed in additions_only"
    if status == "M" and not ledger and opt.get("inserts") is not True:
        return "it changes a file that was there; only new test files pass"
    old = "" if status == "A" else _text(root, base, path)
    new = _text(root, head, path)
    if old is None or new is None:
        return "it can't be read as text, so the kit can't tell what changed"
    if ledger:
        return LG.judge(cfg, path, old, new) or None
    if not AD.is_test_file(path, cfg):
        return "its name doesn't mark it as a test file (like FooTests.cpp or test_foo.py)"
    if old.strip() and not only_inserts(old, new):
        return "it removes or changes lines of a test file that were there"
    return AD.only_adds(path, old, new, cfg)


def changed(root, base, head):
    p = _git(root, "diff", "--no-renames", "--no-ext-diff", "--name-status", "-z", base, head, "--")
    if p.returncode != 0:
        raise SystemExit(SAY + "git couldn't compare %s with %s: %s" % (base, head, p.stderr.decode(errors="replace")[:200]))
    parts = [x.decode("utf-8", "replace") for x in p.stdout.split(b"\0") if x]
    return [(parts[i], parts[i + 1].replace("\\", "/")) for i in range(0, len(parts) - 1, 2)]


def _book(root):
    """The lean kit's stamped book and its settings, beside the gate's passes."""
    for m in ("config", "proof"):
        sys.modules.pop(m, None)
    sys.path.insert(0, LEAN_FG)
    import config as LC, proof as PR
    return PR, LC.load(root)


def stamp(root, rec):
    PR, cfg = _book(root)
    return PR.append(cfg, "additions", dict(rec, where=PR.where()))


def verify(root, commit):
    PR, cfg = _book(root)
    good = [r for r in PR.read(cfg, "additions") if not r.get("_bad") and r.get("head") == commit]
    if not good:
        print(SAY + "no stamped receipt ends at %s: it needs the owner." % commit[:10])
        return 1
    print(SAY + "%s has a stamped receipt (%s..%s, receipt %s): %s." % (commit[:10], good[-1]["base"][:10],
          commit[:10], good[-1]["stamp"][:10], ", ".join(good[-1].get("guarded") or []) or "no guarded files"))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description="Is this range of commits additions only, in every guarded file?")
    ap.add_argument("--base")
    ap.add_argument("--verify", metavar="COMMIT")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--root", default=None)
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root or C.find_root())
    cfg = C.load(root)
    rev = lambda r: _git(root, "rev-parse", "--verify", "-q", r + "^{commit}").stdout.decode().strip()
    if a.verify:
        return verify(root, rev(a.verify) or a.verify)
    if not a.base:
        ap.error("--base is needed (or --verify)")
    base, head = rev(a.base), rev(a.head)
    if not base or not head:
        print(SAY + "no such commit: %s" % (a.base if not base else a.head))
        return 1
    try:                                       # judged by the settings as they were before the range, never its own
        cfg = dict(C.DEFAULTS, **json.loads(_text(root, base, "foundationguard.json") or "{}"), _root=root)
    except ValueError:
        print(SAY + "foundationguard.json at %s can't be read, so nothing passes." % base[:10])
        return 1
    if not (cfg.get("additions_only") or {}).get("paths"):
        print(SAY + 'the owner hasn\'t listed where new tests may land ("additions_only": {"paths": [...]}), so nothing '
                    "passes.")
        return 1
    if _git(root, "merge-base", "--is-ancestor", base, head).returncode != 0:
        print(SAY + "%s is not in %s's history, so the range isn't one line of work." % (base[:10], head[:10]))
        return 1
    files = changed(root, base, head)
    bad = [(f, why) for s, f in files for why in [judge_file(cfg, root, base, head, s, f)] if why]
    if bad:
        print(SAY + "NOT ADDITIONS ONLY (%s..%s); this needs the owner:" % (base[:10], head[:10]))
        print("\n".join("  - %s: %s" % (f, why) for f, why in bad))
        return 1
    guarded = [f for s, f in files if P.matches(f, C.guard_globs(cfg)) or AD.is_test_file(f, cfg)]
    rec = stamp(root, {"base": base, "head": head, "guarded": guarded, "files": len(files)})
    print(SAY + "ADDITIONS ONLY: %s..%s, %d file(s), %d of them guarded, each only gains (receipt %s)."
          % (base[:10], head[:10], len(files), len(guarded), rec["stamp"][:10]))
    print("\n".join("  + " + f for f in guarded))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
