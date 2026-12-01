"""FoundationGuard lean: setup. The owner's own step, run in the owner's own terminal (the refuse list stops a helper).

  python path/to/kit/fg/setup.py            from the project's top folder: install or update the kit
  python ~/.foundationguard/kit/fg/setup.py --status    the one status line (the AI tool prints it at session start)
  python ~/.foundationguard/kit/fg/setup.py --remove    take the kit's hooks out of this project
  add --strict (or --no-strict) to an install: the strict reader (extras/strict), for smaller or local models and AI
  tools other than Claude Code, which reads each command line the way it will run; it writes "strict" in
  foundationguard.json

What setup does:
  1. copies the kit (fg/ and extras/) to ~/.foundationguard/kit, the copy that runs. A change to the kit's files in any
     project does nothing until the owner installs it here, so the kit never has to guard its own files in the project;
  2. writes foundationguard.json if the project has none (fill in gate_command if setup can't find the tests);
  3. adds the refuse list and the status line to Claude Code's project settings (.claude/settings.json), keeping every
     other hook the project has, and replacing the full kit's hooks if they are there;
  4. installs git's pre-push hook (.git/hooks/pre-push);
  5. checks with gh that GitHub's lock on main is on (a pull request needed, no forced uploads) and stops if it is
     off; it only warns when it can't tell (no gh, no GitHub remote).
Kit updates come as one bundle a week: setup says when the last install was, and the status line shows it.
"""
import datetime, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.dirname(HERE)
HOME = os.path.join(os.path.expanduser("~"), ".foundationguard")
INSTALLED = os.path.join(HOME, "kit")
RECORD = os.path.join(HOME, "installed.json")
MATCHER = "Bash|PowerShell|Monitor|Edit|Write|MultiEdit|NotebookEdit"
OLD_KIT = re.compile(r"(^|[\s\"'=]|PROJECT_DIR[}%]?/|\./)fg/[A-Za-z_]+\.py\b")  # the full kit's hooks: any script in the project's fg/


def say(x):
    print("FoundationGuard: " + x)


def py():
    exe = sys.executable.replace("\\", "/")
    return '"%s"' % exe if " " in exe else exe


def kit_version(src):
    p = subprocess.run(["git", "-C", src, "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else "unversioned"


def last_install():
    try:
        with open(RECORD, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def install_copy():
    """Copy the kit to ~/.foundationguard/kit unless setup already runs from there."""
    if os.path.normcase(os.path.abspath(SOURCE)) == os.path.normcase(os.path.abspath(INSTALLED)):
        return last_install().get("version", "?")
    before = last_install()
    version = kit_version(SOURCE)
    if os.path.isdir(INSTALLED):
        old = INSTALLED + ".old"
        shutil.rmtree(old, ignore_errors=True)
        os.replace(INSTALLED, old)
    os.makedirs(INSTALLED)
    for part in ("fg", "extras"):
        if os.path.isdir(os.path.join(SOURCE, part)):
            shutil.copytree(os.path.join(SOURCE, part), os.path.join(INSTALLED, part),
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    now = datetime.datetime.now()
    with open(RECORD, "w", encoding="utf-8") as f:
        json.dump({"version": version, "when": now.isoformat(timespec="minutes"), "from": SOURCE}, f, indent=1)
    if before.get("when"):
        days = (now - datetime.datetime.fromisoformat(before["when"])).days
        if days < 7:
            say("this is a second install within a week (the last was %d day(s) ago); kit updates are meant to come "
                "as one bundle a week." % days)
    say("kit %s installed in %s." % (version, INSTALLED))
    return version


def find_tests(root):
    if os.path.exists(os.path.join(root, "package.json")):
        return "npm test"
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x not in ("node_modules", "venv", "fg", "extras")
                   and not os.path.exists(os.path.join(d, x, "pyvenv.cfg"))]
        if any(f.startswith("test") and f.endswith(".py") for f in files):
            return "%s -m pytest -q" % py()
    return None


def set_strict(root, on):
    p = os.path.join(root, "foundationguard.json")
    with open(p, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    cfg["strict"] = on
    with open(p, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")
    say("the strict reader is %s." % ("on: each command line is also read the way it will run" if on else "off"))


def write_config(root):
    p = os.path.join(root, "foundationguard.json")
    if os.path.exists(p):
        return
    cfg = {"gate_command": find_tests(root), "protected_branches": ["main", "master"]}
    with open(p, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")
    say("wrote foundationguard.json" + ("" if cfg["gate_command"] else
                                        "; fill in gate_command (how your tests run) before the first upload") + ".")


def hook_cmd(script, *args):
    return " ".join([py(), '"%s"' % os.path.join(INSTALLED, "fg", script).replace("\\", "/")] + list(args))


def is_ours(cmd):
    c = (cmd or "").replace("\\", "/")
    return "/.foundationguard/kit/fg/" in c or bool(OLD_KIT.search(c))


def claude_settings(root, remove=False):
    p = os.path.join(root, ".claude", "settings.json")
    try:
        with open(p, encoding="utf-8-sig") as f:
            s = json.load(f)
    except (OSError, ValueError):
        s = {}
    hooks = s.setdefault("hooks", {})
    replaced = 0
    for event in list(hooks):
        kept = []
        for group in hooks[event] or []:
            inner = [h for h in group.get("hooks", []) if not is_ours(h.get("command"))]
            replaced += len(group.get("hooks", [])) - len(inner)
            if inner:
                kept.append(dict(group, hooks=inner))
        hooks[event] = kept
    if not remove:
        hooks.setdefault("PreToolUse", []).append(
            {"matcher": MATCHER, "hooks": [{"type": "command", "command": hook_cmd("refuse.py"), "timeout": 30}]})
        hooks.setdefault("SessionStart", []).append(
            {"hooks": [{"type": "command", "command": hook_cmd("setup.py", "--status"), "timeout": 15}]})
    s["hooks"] = {k: v for k, v in hooks.items() if v}
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2)
        f.write("\n")
    if replaced:
        say("took out %d hook(s) of the kit's older copy from .claude/settings.json." % replaced)


def git_hook(root, remove=False):
    p = subprocess.run(["git", "rev-parse", "--git-path", "hooks"], cwd=root, capture_output=True, text=True)
    d = os.path.join(root, p.stdout.strip() or ".git/hooks")
    f = os.path.join(d, "pre-push")
    if remove:
        if os.path.exists(f):
            os.remove(f)
        return
    os.makedirs(d, exist_ok=True)
    with open(f, "w", encoding="utf-8", newline="\n") as h:
        h.write('#!/bin/sh\n# FoundationGuard lean: every pushed commit must be the one the gate passed.\n'
                'exec %s "$@"\n' % hook_cmd("prepush.py"))
    os.chmod(f, 0o755)


def github_lock(root, branches):
    """'on', 'off: <what is missing>' or why it can't tell: GitHub's lock on each protected branch that exists there (a
    pull request needed, no forced upload, no deleting), read with the owner's gh. The refuse list stops the usual ways round it; the lock is what nothing on
    this computer can skip, so setup won't finish without it."""
    url = subprocess.run(["git", "-C", root, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    m = re.search(r"github\.com[:/]+([^/\s]+)/([^/\s]+?)(\.git)?/?$", url)
    if not m:
        return "no GitHub remote named origin"
    repo = "%s/%s" % (m.group(1), m.group(2))

    def api(path):
        try:
            p = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return None, "gh (GitHub's command line) isn't installed or didn't answer"
        if p.returncode != 0:
            return None, (p.stderr or p.stdout).strip()[:160]
        try:
            return json.loads(p.stdout or "null"), None
        except ValueError:
            return None, "GitHub's answer wasn't readable"
    seen = 0
    for b in branches:
        _, err = api("repos/%s/branches/%s" % (repo, b))
        if err and ("Not Found" in err or "404" in err):
            continue                                  # no such branch on GitHub (a fresh settings file lists main and master)
        if err:
            return "couldn't ask GitHub (%s)" % err
        seen += 1
        rules, err = api("repos/%s/rules/branches/%s" % (repo, b))
        if err:
            return "couldn't ask GitHub (%s)" % err
        kinds = {r.get("type") for r in rules or [] if isinstance(r, dict)}
        need = {"a pull request before merging": "pull_request" in kinds, "no forced uploads": "non_fast_forward" in kinds,
                "no deleting the branch": "deletion" in kinds}
        if not all(need.values()):
            prot, perr = api("repos/%s/branches/%s/protection" % (repo, b))
            if prot:
                need["a pull request before merging"] |= prot.get("required_pull_request_reviews") is not None
                need["no forced uploads"] |= not (prot.get("allow_force_pushes") or {}).get("enabled", False)
                need["no deleting the branch"] |= not (prot.get("allow_deletions") or {}).get("enabled", False)
            elif perr and "Not Found" not in perr and "not protected" not in perr.lower():
                return "couldn't read the lock on %s (%s)" % (b, perr)
        missing = [k for k, ok in need.items() if not ok]
        if missing:
            return "off: %s on %s" % (", ".join(missing), b)
    return "on" if seen else "none of %s is on GitHub yet" % ", ".join(branches)


def status():
    rec = last_install()
    when = rec.get("when")
    days = (datetime.datetime.now() - datetime.datetime.fromisoformat(when)).days if when else None
    try:
        with open(os.path.join(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd(), "foundationguard.json"),
                  encoding="utf-8-sig") as f:
            strict = bool(json.load(f).get("strict"))
    except (OSError, ValueError):
        strict = False
    line = "FoundationGuard lean %s: the refuse list is on%s; upload with python %s." % (
        rec.get("version", "?"), " (strict)" if strict else "", os.path.join(INSTALLED, "fg", "gate.py").replace("\\", "/"))
    if days is not None:
        line += " Kit installed %d day(s) ago (updates come as one bundle a week)." % days
    print(line)
    return 0


def main(argv):
    if "--status" in argv:
        return status()
    root = os.getcwd()
    if subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).returncode != 0:
        say("run this from your project's top folder (a git folder).")
        return 1
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
    if "--remove" in argv:
        claude_settings(root, remove=True)
        git_hook(root, remove=True)
        say("the kit's hooks are out of this project; its installed copy stays in %s." % INSTALLED)
        return 0
    install_copy()
    write_config(root)
    if "--strict" in argv or "--no-strict" in argv:
        set_strict(root, "--strict" in argv)
    sys.path.insert(0, os.path.join(INSTALLED, "fg"))
    import config as C
    cfg = C.load(root)
    lock = github_lock(root, cfg.get("protected_branches") or ["main"])
    if lock.startswith("off") and "--without-github-lock" not in argv:
        say("STOPPED: GitHub's lock is not fully on (missing %s), so anyone with the login could merge or overwrite "
            "without the checks. Turn it on in the repository's Settings > Rules: require a pull request before "
            "merging, block force pushes, and restrict deletions. Then run setup again. (A project that really has no "
            "lock: add --without-github-lock, and know the kit's guard on this computer is then the only one.)"
            % lock[5:])
        return 1
    if lock != "on" and not lock.startswith("off"):
        say("couldn't check GitHub's lock on main: %s. Make sure it is on (a pull request needed before merging, "
            "no forced uploads); the refuse list alone can be got round by a determined helper." % lock)
    claude_settings(root)
    git_hook(root)
    unused = C.unused(cfg)
    if unused:
        say("settings the lean kit doesn't use (harmless, listed so you know): " + ", ".join(unused) + ".")
    say("done. Start a new AI session so it loads the hooks. Uploads: python %s" %
        os.path.join(INSTALLED, "fg", "gate.py").replace("\\", "/"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
