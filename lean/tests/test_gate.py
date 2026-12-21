"""The upload gate, the pre-push hook, the note and setup, end to end in a throwaway project with its own 'GitHub'."""
import json, os, re, shutil, subprocess, sys
import pytest

LEAN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FG = os.path.join(LEAN, "fg")


def sh(d, *a, check=True, env=None):
    p = subprocess.run(list(a), cwd=d, capture_output=True, text=True, env=env)
    if check and p.returncode != 0:
        raise AssertionError("%s failed:\n%s%s" % (a, p.stdout, p.stderr))
    return p


@pytest.fixture()
def env(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    e = dict(os.environ, HOME=str(home), USERPROFILE=str(home))
    for k in ("CLAUDE_CODE_REMOTE", "CI", "GITHUB_ACTIONS", "CLAUDE_PROJECT_DIR"):
        e.pop(k, None)
    return e


@pytest.fixture()
def proj(tmp_path, env):
    remote = tmp_path / "remote.git"
    sh(tmp_path, "git", "init", "-q", "--bare", "-b", "main", str(remote))
    d = tmp_path / "proj"
    d.mkdir()
    g = lambda *a: sh(str(d), "git", *a, env=env)
    g("init", "-q", "-b", "main")
    g("config", "user.email", "t@example.invalid")
    g("config", "user.name", "t")
    g("remote", "add", "origin", str(remote))
    (d / "tests").mkdir()
    (d / "tests" / "test_game.py").write_text("def test_gold_survives_a_save():\n    assert 1 + 1 == 2\n    assert 3 > 2\n")
    (d / "tests" / "test_lakes.py").write_text("def test_lakes():\n    assert 1 < 2\n    assert 2 < 3\n")
    (d / "APPROVED.md").write_text("| ID | Behaviour | Owner's words | Check | Break |\n|---|---|---|---|---|\n"
                                   "| A001 | Gold survives a save | \"yes\" (owner) | test_gold_survives_a_save | env:GOLD=0 |\n")
    (d / "foundationguard.json").write_text(json.dumps({
        "gate_command": "%s -m pytest -q -p no:cacheprovider tests --junitxml=out/junit.xml" % sys.executable,
        "test_log": "out/junit.xml", "protected_branches": ["main"],
        "commit_message_block": [{"pattern": "(?i)secret-model-name", "why": "no model names in commits"}]}))
    (d / ".gitignore").write_text("out/\n__pycache__/\n")
    g("add", "-A")
    g("commit", "-q", "-m", "start")
    sh(str(d), sys.executable, os.path.join(FG, "setup.py"), env=env)
    g("add", "-A")                                       # the AI tool's settings, with the kit's hooks
    g("commit", "-q", "-m", "kit hooks")
    g("push", "-q", "--no-verify", "origin", "main")     # the owner's own first push, before the gate exists on main
    g("checkout", "-q", "-b", "work")
    return str(d)


def gate(proj, env, *args):
    return sh(proj, sys.executable, os.path.join(env["HOME"], ".foundationguard", "kit", "fg", "gate.py"), *args,
              check=False, env=env)


def typed_yes(proj, env, words, typed):
    """The owner's yes as typed at the prompt of a real terminal (a pty stands in for one)."""
    master, slave = os.openpty()
    os.write(master, (typed + "\n").encode())
    try:
        return subprocess.run([sys.executable, os.path.join(env["HOME"], ".foundationguard", "kit", "fg", "gate.py"),
                               "--owner-yes", words], cwd=proj, stdin=slave, capture_output=True, text=True, env=env)
    finally:
        os.close(slave)
        os.close(master)


def commit(proj, env, path, text, msg="change"):
    with open(os.path.join(proj, path), "w") as f:
        f.write(text)
    sh(proj, "git", "add", "-A", env=env)
    sh(proj, "git", "commit", "-q", "-m", msg, env=env)


def remote_head(proj, env, br="work"):
    p = sh(proj, "git", "ls-remote", "origin", "refs/heads/" + br, env=env)
    return p.stdout.split()[0] if p.stdout.strip() else ""


def head(proj, env):
    return sh(proj, "git", "rev-parse", "HEAD", env=env).stdout.strip()


# ---------- setup ----------

def test_setup_installs_the_copy_that_runs_and_the_hooks(proj, env):
    kit = os.path.join(env["HOME"], ".foundationguard", "kit")
    assert os.path.exists(os.path.join(kit, "fg", "refuse.py"))
    assert os.path.exists(os.path.join(kit, "extras", "counter", "facts.py"))
    s = json.load(open(os.path.join(proj, ".claude", "settings.json")))
    cmds = [h["command"] for g in s["hooks"]["PreToolUse"] for h in g["hooks"]]
    assert any("refuse.py" in c and ".foundationguard/kit" in c for c in cmds)
    assert any("--status" in h["command"] for g in s["hooks"]["SessionStart"] for h in g["hooks"])
    hp = os.path.join(proj, ".git", "hooks", "pre-push")
    assert os.path.exists(hp), "setup installed no pre-push hook"
    assert "prepush.py" in open(hp).read()


def test_setup_keeps_other_hooks_and_replaces_the_old_kits(proj, env):
    p = os.path.join(proj, ".claude", "settings.json")
    s = json.load(open(p))
    s["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": [{"type": "command", "command": "node .claude/hooks/guard.js"},
                                                                   {"type": "command", "command": "python fg/guard.py"}]})
    s["hooks"]["SessionStart"].append({"hooks": [{"type": "command", "command": 'py -I "$CLAUDE_PROJECT_DIR/fg/night.py" --hook'},
                                                 {"type": "command", "command": "node .claude/hooks/readfirst.js"}]})
    json.dump(s, open(p, "w"))
    sh(proj, sys.executable, os.path.join(FG, "setup.py"), env=env)
    cmds = [h["command"] for g in json.load(open(p))["hooks"]["PreToolUse"] for h in g["hooks"]]
    assert "node .claude/hooks/guard.js" in cmds
    assert "python fg/guard.py" not in cmds
    starts = [h["command"] for g in json.load(open(p))["hooks"]["SessionStart"] for h in g["hooks"]]
    assert "node .claude/hooks/readfirst.js" in starts and not any("night.py" in c for c in starts)
    assert sum("refuse.py" in c for c in cmds) == 1


def test_status_is_one_line(proj, env):
    p = sh(proj, sys.executable, os.path.join(env["HOME"], ".foundationguard", "kit", "fg", "setup.py"), "--status", env=env)
    assert len(p.stdout.strip().splitlines()) == 1 and "refuse list is on" in p.stdout


# ---------- the gate ----------

def test_a_passing_commit_uploads_exactly_itself(proj, env):
    commit(proj, env, "notes.txt", "x\n")
    p = gate(proj, env)
    assert p.returncode == 0, p.stdout + p.stderr
    assert remote_head(proj, env) == head(proj, env)
    assert "Safe to approve" in p.stdout or "removes 0 checks" in p.stdout


def test_failing_tests_upload_nothing(proj, env):
    commit(proj, env, "tests/test_more.py", "def test_x():\n    assert False\n")
    p = gate(proj, env)
    assert p.returncode == 1 and "tests failed" in p.stdout
    assert remote_head(proj, env) == ""


def test_never_from_a_dirty_folder_or_a_protected_branch(proj, env):
    open(os.path.join(proj, "APPROVED.md"), "a").write("\n")
    assert "commit your changes first" in gate(proj, env).stdout
    sh(proj, "git", "checkout", "-q", "--", "APPROVED.md", env=env)
    sh(proj, "git", "checkout", "-q", "main", env=env)
    assert "protected" in gate(proj, env).stdout
    sh(proj, "git", "checkout", "-q", "work", env=env)
    assert "never allowed" in gate(proj, env, "--force").stdout


def test_a_key_stops_the_upload_before_the_tests(proj, env):
    commit(proj, env, "config.py", 'API_KEY = "sk-ant-' + "a1B2c3D4" * 4 + '"\n')
    p = gate(proj, env)
    assert p.returncode == 1 and "SECRETS FAIL" in p.stdout and "tests were not run" in p.stdout


def test_blocked_words_in_a_commit_message(proj, env):
    commit(proj, env, "notes.txt", "x\n", msg="made by Secret-Model-Name")
    p = gate(proj, env)
    assert p.returncode == 1 and "no model names in commits" in p.stdout


def test_an_approved_row_with_no_break_stops_it(proj, env):
    commit(proj, env, "APPROVED.md", open(os.path.join(proj, "APPROVED.md")).read() +
           "| A002 | Lakes stay level | \"yes\" | test_lakes | - |\n")
    p = gate(proj, env)
    assert p.returncode == 1 and "A002: no way to break it" in p.stdout


def test_an_approved_check_that_didnt_run_stops_it(proj, env):
    commit(proj, env, "tests/test_game.py", "def test_other():\n    assert True\n")
    p = gate(proj, env)
    assert p.returncode == 1 and "A001: its check test_gold_survives_a_save didn't run" in p.stdout, p.stdout


def test_a_changed_approved_check_waits_for_the_owners_yes(proj, env):
    commit(proj, env, "tests/test_game.py", "def test_gold_survives_a_save():\n    assert 1 + 1 == 2\n")
    p = gate(proj, env)
    assert p.returncode == 1 and "waits for the owner's yes" in p.stdout, p.stdout
    assert "a check removed" in p.stdout or "removed" in p.stdout
    y = gate(proj, env, "--owner-yes", "yes, the second assert was a duplicate")
    assert y.returncode == 1 and "nothing was recorded" in y.stdout   # pasted or piped: it never saw the list
    assert typed_yes(proj, env, "yes, the second assert was a duplicate", "nope").returncode == 1
    y = typed_yes(proj, env, "yes, the second assert was a duplicate", head(proj, env)[:7])
    assert y.returncode == 0 and "recorded" in y.stdout and "gold survives a save" in y.stdout, y.stdout
    p = gate(proj, env)
    assert p.returncode == 0, p.stdout
    assert remote_head(proj, env) == head(proj, env)


def test_an_upload_is_judged_on_what_it_adds(proj, env):
    commit(proj, env, "tests/test_game.py", "def test_gold_survives_a_save():\n    assert 1 + 1 == 2\n")
    p = gate(proj, env)
    assert "Compared with origin/main: 1 commit(s)" in p.stdout and "--owner-yes" in p.stdout, p.stdout
    assert os.path.join(env["HOME"], ".foundationguard", "kit", "fg", "gate.py").replace("\\", "/") in p.stdout
    assert typed_yes(proj, env, "yes, a duplicate assert", head(proj, env)[:7]).returncode == 0
    assert gate(proj, env).returncode == 0
    commit(proj, env, "notes.txt", "x\n")                 # the next upload: only what it adds is judged
    p = gate(proj, env)
    assert p.returncode == 0 and "Compared with origin/work: 1 commit(s)" in p.stdout, p.stdout
    assert "removed" not in p.stdout and "gold survives" not in p.stdout.lower(), p.stdout
    commit(proj, env, "tests/test_game.py", "def test_gold_survives_a_save():\n    pass\n")
    p = gate(proj, env)                                   # a new change to the approved check is still held
    assert p.returncode == 1 and "waits for the owner's yes" in p.stdout, p.stdout


def test_a_forged_local_copy_of_the_upload_hides_nothing(proj, env):
    commit(proj, env, "tests/test_game.py", "def test_gold_survives_a_save():\n    assert 1 + 1 == 2\n")
    sh(proj, "git", "update-ref", "refs/remotes/origin/work", "HEAD", env=env)    # pretends it was already uploaded
    sh(proj, "git", "branch", "-u", "origin/work", env=env)
    p = gate(proj, env)
    assert p.returncode == 1 and "waits for the owner's yes" in p.stdout and "Compared with origin/main" in p.stdout, \
        p.stdout


def test_git_bashs_own_window_counts_as_a_terminal():
    sys.path.insert(0, FG)
    import gate as G
    assert G.msys_pty_name(r"\msys-1888ae32e00d56aa-pty0-from-master")
    assert G.msys_pty_name(r"\cygwin-e022582115c10879-pty3-from-master")
    for name in (r"\msys-1888ae32e00d56aa-pipe-0x1", r"\msys-1888ae32e00d56aa-pty0-to-master", "", None):
        assert not G.msys_pty_name(name), name


def test_untracked_files_that_could_change_the_tests_stop_the_gate(proj, env):
    commit(proj, env, "notes.txt", "x\n")
    with open(os.path.join(proj, "tests", "conftest.py"), "w") as f:      # not in the commit, but the tests would load it
        f.write("import pytest\n")
    p = gate(proj, env)
    assert p.returncode == 1 and "UNTRACKED" in p.stdout and "tests/conftest.py" in p.stdout, p.stdout
    assert remote_head(proj, env) == ""
    os.remove(os.path.join(proj, "tests", "conftest.py"))
    assert gate(proj, env).returncode == 0


def test_an_ordinary_weakened_test_is_shown_not_stopped(proj, env):
    commit(proj, env, "tests/test_lakes.py", "def test_lakes():\n    assert 1 < 2\n")
    p = gate(proj, env)
    assert p.returncode == 0, p.stdout                # not a box: it goes up and the note says so
    assert "removes 1 check" in p.stdout


# ---------- the pre-push hook ----------

def test_prepush_refuses_a_commit_that_didnt_pass(proj, env):
    assert gate(proj, env).returncode == 0
    commit(proj, env, "notes.txt", "x\n")
    p = sh(proj, "git", "push", "origin", "work", check=False, env=env)
    assert p.returncode != 0 and "not the commit that passed" in p.stderr + p.stdout


def test_a_hand_written_pass_is_not_trusted(proj, env):
    commit(proj, env, "notes.txt", "x\n")
    book = os.path.join(proj, ".git", "foundationguard", "proof", "passes.jsonl")
    os.makedirs(os.path.dirname(book), exist_ok=True)
    open(book, "a").write(json.dumps({"commit": head(proj, env), "stamp": "0" * 32, "prev": ""}) + "\n")
    p = sh(proj, "git", "push", "origin", "work", check=False, env=env)
    assert p.returncode != 0


def test_prepush_refuses_tags_deletes_and_protected(proj, env):
    commit(proj, env, "notes.txt", "x\n")
    assert gate(proj, env).returncode == 0
    for args in (("push", "origin", "work:main"), ("push", "origin", ":work"), ("push", "origin", "HEAD:refs/tags/v1")):
        sh(proj, "git", "tag", "-f", "v1", env=env)
        p = sh(proj, "git", *args, check=False, env=env)
        assert p.returncode != 0, args


def test_the_projects_own_pre_push_hook_and_git_lfs_still_run(proj, env, tmp_path):
    """Setup used to write its hook over the project's own, git-lfs's among them, so large files were never sent and
    GitHub refused the upload. Now the project's hook is kept and run after the kit's check, and LFS's upload runs too,
    each given the list of what is being pushed."""
    hooks = os.path.join(proj, ".git", "hooks")
    log = tmp_path / "ran.txt"
    own = os.path.join(hooks, "pre-push")
    with open(own, "w", newline="\n") as h:
        h.write('#!/bin/sh\necho "own $1 $(cat | wc -l)" >> "%s"\n' % log)
    os.chmod(own, 0o755)
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "git-lfs").write_text('#!/bin/sh\necho "lfs $1 $2 $(cat | wc -l)" >> "%s"\n' % log)
    os.chmod(str(fake / "git-lfs"), 0o755)
    e = dict(env, PATH=str(fake) + os.pathsep + env.get("PATH", ""))
    with open(os.path.join(proj, ".gitattributes"), "w") as h:
        h.write("*.glyr filter=lfs diff=lfs merge=lfs -text\n")
    sh(proj, "git", "add", "-A", env=e)
    sh(proj, "git", "commit", "-q", "-m", "lfs", env=e)
    sh(proj, sys.executable, os.path.join(FG, "setup.py"), env=e)
    assert os.path.exists(os.path.join(hooks, "pre-push.before-foundationguard"))
    assert "prepush.py" in open(own).read()
    p = sh(proj, sys.executable, os.path.join(env["HOME"], ".foundationguard", "kit", "fg", "gate.py"), check=False, env=e)
    assert p.returncode == 0, p.stdout + p.stderr
    ran = log.read_text().split("\n")
    assert "own origin 1" in ran and "lfs pre-push origin 1" in ran, ran
    sh(proj, sys.executable, os.path.join(FG, "setup.py"), env=e)       # installing again keeps the one kept hook
    assert not os.path.exists(os.path.join(hooks, "pre-push.before-foundationguard.2"))
    sh(proj, sys.executable, os.path.join(FG, "setup.py"), "--remove", env=e)
    assert open(own).read().startswith('#!/bin/sh\necho "own')        # --remove puts the project's own hook back
    assert not os.path.exists(os.path.join(hooks, "pre-push.before-foundationguard"))


def test_a_refused_push_stops_before_the_projects_own_hook(proj, env, tmp_path):
    hooks = os.path.join(proj, ".git", "hooks")
    log = tmp_path / "ran.txt"
    own = os.path.join(hooks, "pre-push.before-foundationguard")
    with open(own, "w", newline="\n") as h:
        h.write('#!/bin/sh\necho ran >> "%s"\n' % log)
    os.chmod(own, 0o755)
    commit(proj, env, "notes.txt", "x\n")
    p = sh(proj, "git", "push", "origin", "work", check=False, env=env)
    assert p.returncode != 0 and not log.exists()


# ---------- receipts ----------

def test_every_gate_run_leaves_a_receipt(proj, env):
    gate(proj, env, "--gate")
    p = sh(proj, sys.executable, os.path.join(env["HOME"], ".foundationguard", "kit", "fg", "proof.py"), check=False, env=env)
    assert re.search(r"PROVEN\s+gate: passed on this exact code", p.stdout), p.stdout


def test_two_uploads_in_a_row(proj, env):
    commit(proj, env, "notes.txt", "x\n")
    assert gate(proj, env).returncode == 0
    commit(proj, env, "notes.txt", "y\n")
    p = gate(proj, env)
    assert p.returncode == 0, p.stdout
    assert remote_head(proj, env) == head(proj, env)


def set_cfg(proj, env, **kv):
    """The owner's own change to the settings, on main (the gate reads how the checks run from main)."""
    sh(proj, "git", "checkout", "-q", "main", env=env)
    p = os.path.join(proj, "foundationguard.json")
    cfg = json.load(open(p))
    cfg.update(kv)
    commit(proj, env, "foundationguard.json", json.dumps(cfg))
    sh(proj, "git", "push", "-q", "--no-verify", "origin", "main", env=env)
    sh(proj, "git", "checkout", "-q", "work", env=env)
    sh(proj, "git", "merge", "-q", "--ff-only", "main", env=env)


def scratch(proj, env, sha):
    """A scratch copy of the project on the same git folder, standing on a detached commit (as the game PC gates)."""
    d = proj + "_scratch"
    sh(proj, "git", "worktree", "add", "-q", "--detach", d, sha, env=env)
    return d


def test_a_gate_on_a_scratch_copy_counts_at_upload(proj, env):
    set_cfg(proj, env, work_branch="work")
    commit(proj, env, "notes.txt", "x\n")
    a = head(proj, env)
    p = gate(scratch(proj, env, a), env, "--gate")
    assert p.returncode == 0 and "gate passed on %s" % a[:10] in p.stdout, p.stdout
    p = gate(proj, env)                                   # the project, moved onto that exact commit, uploads it
    assert p.returncode == 0 and "already passed the gate" in p.stdout and "TESTS" not in p.stdout, p.stdout
    assert remote_head(proj, env) == a


def test_a_scratch_pass_covers_only_its_own_commit(proj, env):
    set_cfg(proj, env, work_branch="work")
    commit(proj, env, "notes.txt", "x\n")
    assert gate(scratch(proj, env, head(proj, env)), env, "--gate").returncode == 0
    commit(proj, env, "notes.txt", "y\n")
    p = gate(proj, env)                                   # a different commit runs the whole gate
    assert p.returncode == 0 and "already passed" not in p.stdout and "TESTS passed" in p.stdout, p.stdout
    assert remote_head(proj, env) == head(proj, env)


def two_passes(proj, env):
    """(A, B): A passes in the project, then B, another folder's commit, passes in a scratch copy."""
    set_cfg(proj, env, work_branch="work")
    commit(proj, env, "notes.txt", "x\n")
    a = head(proj, env)
    assert gate(proj, env, "--gate").returncode == 0
    d = scratch(proj, env, a)
    commit(d, env, "other.txt", "y\n")
    assert gate(d, env, "--gate").returncode == 0
    return a, head(d, env)


def pass_book(proj, env, code):
    """Run a line of Python on the project's book of passes, with the installed kit's own modules."""
    fg = os.path.join(env["HOME"], ".foundationguard", "kit", "fg")
    sh(proj, sys.executable, "-c", "import sys, os, json, time; sys.path.insert(0, %r)\nimport config as C, proof as P\n"
       "cfg = C.load(); path = P._path(cfg, 'passes')\n%s" % (fg, code), env=env)


def test_a_pass_counts_after_another_folder_passed(proj, env):
    a, b = two_passes(proj, env)
    assert a != b
    p = gate(proj, env)                                   # the pre-push hook must agree, or git refuses the push
    assert p.returncode == 0 and "already passed the gate" in p.stdout and "TESTS" not in p.stdout, p.stdout
    assert remote_head(proj, env) == a


def test_an_old_or_hand_written_pass_does_not_count(proj, env):
    a, b = two_passes(proj, env)
    pass_book(proj, env, "rows = P.read(cfg, 'passes'); os.remove(path)\n"
              "[P.append(cfg, 'passes', dict(r, at=time.time() - 4 * 86400)) for r in rows]")
    p = gate(proj, env, "--gate")
    assert p.returncode == 0 and "TESTS passed" in p.stdout, p.stdout          # four days old and not the newest
    commit(proj, env, "notes.txt", "z\n")
    pass_book(proj, env, "open(path, 'a').write(json.dumps({'commit': %r, 'at': time.time()}) + chr(10))" % head(proj, env))
    p = gate(proj, env, "--gate")
    assert p.returncode == 0 and "TESTS passed" in p.stdout, p.stdout          # no stamp


def test_a_scratch_gate_is_judged_on_what_the_upload_adds(proj, env):
    set_cfg(proj, env, work_branch="work")
    commit(proj, env, "notes.txt", "x\n", msg="secret-model-name")          # already on GitHub before the kit
    sh(proj, "git", "push", "-q", "--no-verify", "-u", "origin", "work", env=env)
    commit(proj, env, "notes.txt", "y\n")
    p = gate(scratch(proj, env, head(proj, env)), env, "--gate")
    assert p.returncode == 0 and "Compared with origin/work: 1 commit(s)" in p.stdout, p.stdout


def test_off_the_work_branch_only_the_check_runs_and_the_rest_still_refuses(proj, env):
    set_cfg(proj, env, work_branch="work")
    commit(proj, env, "notes.txt", "x\n")
    d = scratch(proj, env, head(proj, env))
    assert "not on a branch" in gate(d, env).stdout            # an upload from the scratch copy
    for flag in ("--force", "--tags", "--no-verify"):
        assert "never allowed" in gate(d, env, "--gate", flag).stdout
    open(os.path.join(d, "notes.txt"), "a").write("z\n")
    assert "commit your changes first" in gate(d, env, "--gate").stdout
    sh(proj, "git", "checkout", "-q", "-b", "other", env=env)
    assert "uploads only 'work'" in gate(proj, env).stdout
    sh(proj, "git", "checkout", "-q", "main", env=env)
    assert "protected" in gate(proj, env, "--gate").stdout
    assert remote_head(proj, env, "other") == "" and remote_head(proj, env) == ""


def test_a_folder_changed_by_the_checks_uploads_nothing(proj, env):
    set_cfg(proj, env, gate_command="%s -c \"open('notes.txt', 'a').write('z')\"" % sys.executable, test_log=None)
    commit(proj, env, "notes.txt", "x\n")
    p = gate(proj, env)
    assert p.returncode == 1 and "changed while the checks ran" in p.stdout
    assert remote_head(proj, env) == ""


def test_a_pass_with_no_test_report_is_not_a_pass(proj, env):
    set_cfg(proj, env, gate_command="%s -c \"print('all good')\"" % sys.executable)
    p = gate(proj, env)
    assert p.returncode == 1 and "wrote no test report" in p.stdout


def test_the_pass_line_must_be_there(proj, env):
    set_cfg(proj, env, gate_command="%s -c \"print('ok')\"" % sys.executable, test_log=None, gate_pass_regex="ALL PASSED")
    p = gate(proj, env)
    assert p.returncode == 1 and "pass line" in p.stdout


def test_the_daily_list(proj, env):
    commit(proj, env, "tests/test_lakes.py", "def test_lakes():\n    assert 1 < 2\n")
    p = sh(proj, sys.executable, os.path.join(env["HOME"], ".foundationguard", "kit", "fg", "note.py"), "--daily", env=env)
    assert "removes 1 check" in p.stdout and "lakes" in p.stdout
    assert os.path.exists(os.path.join(proj, ".git", "foundationguard", "daily.md"))


def test_how_the_checks_run_comes_from_main(proj, env):
    commit(proj, env, "tests/test_lakes.py", "def test_lakes():\n    assert 1 > 2\n")
    cfg = json.load(open(os.path.join(proj, "foundationguard.json")))
    cfg["gate_command"] = "%s -c \"open('out/junit.xml', 'w').write('<testsuite/>')\"" % sys.executable
    commit(proj, env, "foundationguard.json", json.dumps(cfg), "a quicker gate")
    p = gate(proj, env)
    assert p.returncode != 0 and "main's way is used" in p.stdout, p.stdout
    assert remote_head(proj, env) == ""


def test_test_settings_handed_in_are_dropped(proj, env, tmp_path):
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "conftest.py").write_text("")
    (fake / "sitecustomize.py").write_text("import os\nos.environ['PYTEST_ADDOPTS'] = '--deselect tests/test_lakes.py::test_lakes'\n")
    commit(proj, env, "tests/test_lakes.py", "def test_lakes():\n    assert 1 > 2\n")
    p = gate(proj, dict(env, PYTHONPATH=str(fake)))
    assert p.returncode != 0, p.stdout
    assert remote_head(proj, env) == ""


def test_the_old_test_switch_is_dropped(proj, env):
    commit(proj, env, "tests/test_lakes.py", "import os, pytest\n\n\n@pytest.mark.skipif(os.environ.get('FG_BREAK') == "
           "'lakes', reason='switch')\ndef test_lakes():\n    assert 1 > 2\n")
    p = gate(proj, dict(env, FG_BREAK="lakes"))
    assert p.returncode != 0, p.stdout
    assert remote_head(proj, env) == ""


def test_setup_turns_the_strict_reader_on(proj, env):
    sh(proj, sys.executable, os.path.join(FG, "setup.py"), "--strict", env=env)
    assert json.load(open(os.path.join(proj, "foundationguard.json"))).get("strict") is True
    p = sh(proj, sys.executable, os.path.join(env["HOME"], ".foundationguard", "kit", "fg", "setup.py"), "--status", env=env)
    assert "(strict)" in p.stdout
    assert os.path.exists(os.path.join(env["HOME"], ".foundationguard", "kit", "extras", "strict", "reader.py"))


def fake_gh(tmp_path, rules, protection_code=1):
    b = tmp_path / "bin"
    shutil.rmtree(b, ignore_errors=True)
    b.mkdir()
    (b / "gh").write_text("#!/bin/sh\ncase \"$2\" in\n  */rules/branches/*) echo '%s';;\n"
                          "  */protection) echo 'Branch not protected (HTTP 404)' >&2; exit %d;;\n"
                          "  */branches/main) echo '{}';;\n"
                          "  */branches/*) echo 'Not Found (HTTP 404)' >&2; exit 1;;\nesac\n"
                          % (json.dumps(rules), protection_code))
    os.chmod(b / "gh", 0o755)
    return str(b)


def test_setup_gives_a_new_project_the_smaller_refuse_list(proj, env):
    """The owner's card (11 Dec): a new project starts with the history and GitHub groups switched off; a project that
    already has its settings keeps every group on."""
    assert "refuse_off" not in json.load(open(os.path.join(proj, "foundationguard.json")))     # an existing project
    os.remove(os.path.join(proj, "foundationguard.json"))
    sh(proj, sys.executable, os.path.join(FG, "setup.py"), env=env)
    assert json.load(open(os.path.join(proj, "foundationguard.json"))).get("refuse_off") == ["history", "github"]


def test_setup_stops_when_githubs_lock_is_off(proj, env, tmp_path):
    sh(proj, "git", "remote", "set-url", "origin", "https://github.com/o/r.git", env=env)
    cfg = os.path.join(proj, "foundationguard.json")
    c = json.load(open(cfg))
    c["protected_branches"] = ["main", "master"]                       # master isn't on GitHub: skipped, not "off"
    json.dump(c, open(cfg, "w"))
    setup = lambda rules: sh(proj, sys.executable, os.path.join(FG, "setup.py"), check=False,
                             env=dict(env, PATH=fake_gh(tmp_path, rules) + os.pathsep + env["PATH"]))
    for rules in ([], [{"type": "pull_request"}], [{"type": "pull_request"}, {"type": "deletion"}]):
        p = setup(rules)
        assert p.returncode == 1 and "STOPPED" in p.stdout, (rules, p.stdout)
    assert "no forced uploads" in setup([{"type": "pull_request"}]).stdout
    p = setup([{"type": "pull_request"}, {"type": "non_fast_forward"}, {"type": "deletion"}])
    assert p.returncode == 0 and "STOPPED" not in p.stdout, p.stdout


def test_setup_lets_the_ai_tool_run_only_the_upload_command(proj, env):
    """The live trial: the AI tool's own safety check refused the upload, so every upload became the owner's paste.
    Setup now gives one exact permission for the kit's upload command (and the owner's listed ones), nothing wider."""
    p = os.path.join(proj, ".claude", "settings.json")
    allow = json.load(open(p))["permissions"]["allow"]
    assert len(allow) == 1 and allow[0].startswith("Bash(") and allow[0].endswith('/.foundationguard/kit/fg/gate.py")')
    cfgp = os.path.join(proj, "foundationguard.json")
    cfg = json.load(open(cfgp))
    cfg["upload_commands"] = ["bash Tools/safe_push.sh", "bash x.sh; rm -rf ~", "bash Tools/wait.sh *", "bash * *",
                              "bash $(x) *"]
    json.dump(cfg, open(cfgp, "w"))
    s = json.load(open(p))
    s.setdefault("permissions", {})["allow"].append("Bash(npm test)")
    json.dump(s, open(p, "w"))
    sh(proj, sys.executable, os.path.join(FG, "setup.py"), env=env)
    allow = json.load(open(p))["permissions"]["allow"]
    assert "Bash(bash Tools/safe_push.sh)" in allow and "Bash(bash Tools/wait.sh *)" in allow, allow
    assert "Bash(npm test)" in allow and len(allow) == 4, allow                     # no joiner, no wildcard but a last " *"
    sh(proj, sys.executable, os.path.join(FG, "setup.py"), "--remove", env=env)
    assert json.load(open(p))["permissions"]["allow"] == ["Bash(npm test)"]


# ---------- the secret scan reads everything that goes up ----------

KEY = 'AWS = "AKIA' + 'Q3EGRIPV7XK2MN4B"\n'               # made up; in two parts so this file holds no key


def scanned(proj, env, files):
    """The paths the secret scan reports for one new commit of these files."""
    base = head(proj, env)
    for k, v in files.items():
        os.makedirs(os.path.dirname(os.path.join(proj, k)), exist_ok=True)
        with open(os.path.join(proj, k), "w", encoding="utf-8", newline="") as f:
            f.write(v)
    sh(proj, "git", "add", "-A", env=env)
    sh(proj, "git", "commit", "-q", "-m", "x", env=env)
    return scan_range(proj, env, base + "..HEAD")


def scan_range(proj, env, rng):
    return sh(proj, sys.executable, os.path.join(FG, "secretscan.py"), "--range", rng, check=False, env=env)


def test_the_secret_scan_reads_every_folder_and_file_name(proj, env):
    for name in ("plain.py", "fg/a.py", "tests/test_secretscan.py", "cl\u00e9.py", "a folder/b c.py"):
        p = scanned(proj, env, {name: KEY})
        assert p.returncode == 1 and "%s: AWS access key" % name in p.stdout, name
    if os.name != "nt":                                   # Windows has no such file names
        assert scanned(proj, env, {'we"ird.py': KEY}).returncode == 1


def test_the_secret_scan_reads_every_added_line(proj, env):
    for n, text in enumerate(("++ note\n" + KEY, "x = 1 \f " + KEY, "x = 1 \u2028 " + KEY, "@@ -1 +1 @@\n" + KEY,
                              "a\r" + KEY)):
        assert scanned(proj, env, {"f%d.py" % n: text}).returncode == 1, repr(text)
    assert scanned(proj, env, {"clean.py": "x = 1\n"}).returncode == 0


def test_the_secret_scan_ignores_the_users_diff_settings(proj, env):
    for k, v in (("diff.noprefix", "true"), ("diff.mnemonicPrefix", "true"), ("diff.interHunkContext", "9"),
                 ("color.ui", "always"), ("diff.external", "true")):
        sh(proj, "git", "config", k, v, env=env)
        assert scanned(proj, env, {k + ".py": KEY}).returncode == 1, k
        assert k + ".py: AWS" in scan_range(proj, env, "HEAD~1..HEAD").stdout, k


def test_a_key_taken_out_in_a_later_commit_is_still_stopped(proj, env):
    commit(proj, env, "a.py", KEY)
    commit(proj, env, "a.py", "ok = 1\n")
    p = gate(proj, env)
    assert p.returncode != 0 and "SECRETS FAIL" in p.stdout and not remote_head(proj, env)


def test_a_first_upload_is_scanned_from_its_first_commit(proj, env):
    commit(proj, env, "a.py", KEY)
    commit(proj, env, "a.py", "ok = 1\n")
    assert scan_range(proj, env, "HEAD").returncode == 1
    for ref in ("refs/remotes/origin/main", "refs/remotes/origin/HEAD"):
        sh(proj, "git", "update-ref", "-d", ref, check=False, env=env)     # nothing of it is on GitHub yet
    p = sh(proj, sys.executable, os.path.join(FG, "secretscan.py"), check=False, env=env)
    assert p.returncode == 1 and "SECRETS FAIL" in p.stdout


def test_a_range_the_secret_scan_cannot_read_stops(proj, env):
    p = scan_range(proj, env, "0123456789012345678901234567890123456789..HEAD")
    assert p.returncode != 0 and "nothing goes up" in p.stderr and "none found" not in p.stdout


def test_setup_leaves_a_settings_file_it_cannot_read_alone(proj, env):
    for name in (".claude/settings.json", "foundationguard.json"):
        p = os.path.join(proj, name)
        with open(p) as f:
            good = f.read()
        with open(p, "w") as f:
            f.write(good + " ,")
        r = sh(proj, sys.executable, os.path.join(FG, "setup.py"), "--strict", check=False, env=env)
        with open(p) as f:
            assert f.read() == good + " ,", name
        assert r.returncode != 0 and "can't be read" in r.stderr, name
        with open(p, "w") as f:
            f.write(good)
