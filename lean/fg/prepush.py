"""FoundationGuard lean: git's pre-push hook. Installed by fg/setup.py as .git/hooks/pre-push.

Covers pushes made any way, by people and other tools too: every pushed commit must be the one the gate passed (from the
kit's stamped book), nothing goes to a protected branch, no branch or tag is deleted, no tag is pushed, nothing replaces
history already on GitHub, and no key or password goes up. A person can still skip it with --no-verify (the refuse list
stops a helper from doing so); GitHub's lock on main is the part nothing on this computer can skip.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C
import secretscan as S
import gate as G

SAY = "FoundationGuard pre-push: "


def ref_problem(cfg, local_sha, remote_ref):
    if set(local_sha) == {"0"}:
        return "deleting a branch or tag on GitHub is not allowed."
    if remote_ref.startswith("refs/tags/"):
        return "pushing tags is not allowed."
    if remote_ref.replace("refs/heads/", "").lower() in [b.lower() for b in cfg["protected_branches"]]:
        return "'%s' is protected." % remote_ref
    return None


def overwrites(root, local_sha, remote_sha):
    if set(remote_sha) == {"0"}:
        return None
    if C.git(root, "cat-file", "-e", remote_sha + "^{commit}").returncode != 0:
        return ("the branch on GitHub has a commit this copy hasn't got (%s). Fetch and merge it first, then upload "
                "again." % remote_sha[:10])
    if C.git(root, "merge-base", "--is-ancestor", remote_sha, local_sha).returncode != 0:
        return "this push would replace the branch's history on GitHub (%s is not in it). Merge first." % remote_sha[:10]
    return None


def secrets_problem(cfg, local_sha, remote_sha):
    if not cfg.get("secret_scan", True):
        return None
    root = cfg["_root"]
    rng = S.push_range(root, local_sha, remote_sha)
    hits = S.scan(root, S.added_lines(root, rng) if rng else S.tracked_lines(root))
    return S.report(hits) if hits else None


def one_ref(cfg, line, passed):
    local_ref, local_sha, remote_ref, remote_sha = line[:4]
    why = ref_problem(cfg, local_sha, remote_ref) or overwrites(cfg["_root"], local_sha, remote_sha) or \
        secrets_problem(cfg, local_sha, remote_sha)
    if not why and local_sha != passed:
        why = "%s is not the commit that passed the gate. Upload with `python fg/gate.py`." % local_sha[:10]
    if why:
        print(SAY + why)
        return 1
    return 0


def main():
    cfg = C.load()
    passed = G.passed_commit(cfg)
    for line in (l.split() for l in sys.stdin):
        if len(line) >= 4 and one_ref(cfg, line, passed):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
