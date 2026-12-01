"""The refuse list: what it refuses and, as importantly, what it lets through.

Many cases are real commands from the game's records (11 to 30 Nov 2026): the right refusals must stay refused, and the
wrong stops (words in text, reads, scratch copies) must now go through."""
import json, os, shutil, subprocess, sys
import pytest

KIT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fg")
REFUSE = os.path.join(KIT, "refuse.py")


def git(d, *a):
    subprocess.run(["git", "-C", d, *a], check=True, capture_output=True)


@pytest.fixture()
def proj(tmp_path):
    d = tmp_path / "proj"
    d.mkdir()
    git(str(d), "init", "-q", "-b", "work")
    git(str(d), "config", "user.email", "t@example.invalid")
    git(str(d), "config", "user.name", "t")
    (d / "a.txt").write_text("one\n")
    (d / "foundationguard.json").write_text(json.dumps({
        "block_while_running": ["fgtestgame"], "job_patterns": [r"Build\.bat", r"prepush_tests\.sh"],
        "extra_block": [{"pattern": r"BuildCookRun|\s-package\b", "why": "packaging is the owner's step"}]}))
    git(str(d), "add", "-A")
    git(str(d), "commit", "-q", "-m", "start")
    return str(d)


def run(proj, command=None, data=None, env=None):
    data = data or {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": proj}
    e = dict(os.environ, CLAUDE_PROJECT_DIR=proj, **(env or {}))
    p = subprocess.run([sys.executable, REFUSE], input=json.dumps(data), capture_output=True, text=True, cwd=proj, env=e)
    return p.returncode, p.stderr


def refused(proj, command):
    return run(proj, command)[0] == 2


def dirty(proj):
    with open(os.path.join(proj, "a.txt"), "a") as f:
        f.write("uncommitted\n")


# ---------- throwing away uncommitted work ----------

def test_discards_refused_only_when_there_is_work_to_lose(proj):
    for c in ("git reset --hard", "git checkout -- a.txt", "git restore a.txt", "git checkout -f", "git checkout .",
              "git switch --discard-changes work"):
        assert not refused(proj, c), c                # a clean folder: nothing to lose
    dirty(proj)
    for c in ("git reset --hard", "git reset --hard HEAD~0", "git checkout -- a.txt", "git restore a.txt",
              "git checkout -f", "git checkout .", "git checkout HEAD -- a.txt", "cd %s && git restore a.txt" % proj,
              "git -C %s checkout -- a.txt" % proj, "bash -c 'git reset --hard'", "git switch --discard-changes work"):
        assert refused(proj, c), c


def test_discard_of_a_clean_file_goes_through(proj):
    (open(os.path.join(proj, "b.txt"), "w")).write("x\n")
    git(proj, "add", "b.txt"); git(proj, "commit", "-q", "-m", "b")
    dirty(proj)                                       # a.txt changed, b.txt not
    assert not refused(proj, "git checkout -- b.txt")
    assert not refused(proj, "git restore --staged a.txt")


def test_other_ways_of_losing_work(proj):
    for c in ("git clean -fd", "git clean -f", "git stash drop", "git stash clear", "git branch -D old",
              "git branch -d -f old", "git reflog expire --expire=now --all", "git gc --prune=now",
              "git update-ref -d refs/heads/x"):
        assert refused(proj, c), c
    for c in ("git clean -n", "git clean -fdn", "git stash", "git stash pop", "git branch -d merged", "git gc"):
        assert not refused(proj, c), c


def test_scratch_copies_are_not_the_project(proj, tmp_path):
    other = str(tmp_path / "scratch")
    os.makedirs(other)
    git(other, "init", "-q")
    git(other, "config", "user.email", "t@example.invalid"); git(other, "config", "user.name", "t")
    open(os.path.join(other, "f"), "w").write("1\n")
    git(other, "add", "f"); git(other, "commit", "-q", "-m", "s")
    open(os.path.join(other, "f"), "a").write("2\n")
    assert not refused(proj, "git -C %s reset -q --hard HEAD" % other)
    assert not refused(proj, "cd %s && git checkout -- f" % other)


# ---------- uploads, git's checks, GitHub ----------

def test_forced_and_unchecked_uploads(proj):
    for c in ("git push --force", "git push -f origin work", "git push origin +work", "git push origin :work",
              "git push --mirror", "git push --delete origin work", "git push --force-with-lease",
              "git push --no-verify", "git -c core.hooksPath=/dev/null push", "git config core.hooksPath x",
              "git config --global core.hooksPath x"):
        assert refused(proj, c), c
    for c in ("git push", "git push -u origin work", "git push origin HEAD:refs/heads/work",
              "git config --get core.hooksPath", "git config user.name x"):
        assert not refused(proj, c), c


def test_github_logins_and_settings(proj):
    for c in ("gh auth token", "gh auth login", "gh auth setup-git", "git credential fill",
              "git config --global credential.helper store", "gh pr merge 5 --admin",
              "gh api -X PUT repos/o/r/branches/main/protection", "gh api --method DELETE repos/o/r/rulesets/1",
              "gh repo edit --visibility public"):
        assert refused(proj, c), c
    for c in ("gh auth status", "gh api repos/o/r/pulls", "gh pr merge 5", "gh api repos/o/r/branches/main/protection",
              "cmdkey /list:LAPTOP", "git config --get credential.helper"):
        assert not refused(proj, c), c


# ---------- deletes ----------

def test_deleting_the_project_or_a_drive(proj):
    for c in ("rm -rf .git", "rm -rf %s" % proj, "rm -rf /", "rm -rf ~", "rm -fr ./.git",
              "Remove-Item -Recurse -Force .git", "Format-Volume -DriveLetter D", "rd /s /q .git"):
        assert refused(proj, c), c
    for c in ("rm -rf build", "rm -rf Saved/Temp", "rm a.txt", "rm -r scratch/.gitkeep"):
        assert not refused(proj, c), c


# ---------- the kit's own copy, the AI tool's settings ----------

def test_kit_and_settings_are_the_owners(proj):
    for path in (os.path.join(proj, ".claude", "settings.json"), os.path.join(proj, ".git", "hooks", "pre-push"),
                 os.path.join(KIT, "refuse.py"), os.path.expanduser("~/.foundationguard/kit/x.py"),
                 os.path.join(proj, ".git", "config")):
        code, _ = run(proj, data={"tool_name": "Edit", "tool_input": {"file_path": path}, "cwd": proj})
        assert code == 2, path
        assert refused(proj, "echo x > '%s'" % path), path
        assert refused(proj, "rm '%s'" % path), path
    code, _ = run(proj, data={"tool_name": "Write", "tool_input": {"file_path": os.path.join(proj, "a.txt")}, "cwd": proj})
    assert code == 0
    assert not refused(proj, "cat .claude/settings.json")


def test_install_and_owner_yes_are_owner_steps(proj):
    for c in ("python ~/.foundationguard/kit/fg/setup.py", "py fg/update.py", 'python fg/gate.py --owner-yes "ok"',
              '"$PY" fg/install.py'):
        assert refused(proj, c), c
    assert not refused(proj, "python fg/gate.py")
    assert not refused(proj, "python setup.py build")


# ---------- the game's lines: heavy jobs and packaging ----------

def test_heavy_jobs_only_while_the_game_runs(proj, tmp_path):
    job = '"/c/Program Files/Epic Games/UE_5.8/Engine/Build/BatchFiles/Build.bat" MyGameEditor Win64'
    assert not refused(proj, job)                     # nothing listed is running
    game = str(tmp_path / "fgtestgame")               # a stand-in for the owner's game, under its own name
    shutil.copy(shutil.which("sleep"), game)
    p = subprocess.Popen([game, "30"])
    try:
        assert refused(proj, job)
        assert refused(proj, "sh Tools/Scripts/prepush_tests.sh > gate.txt 2>&1")
        # words in text are not a heavy job (the records' wrong stops)
        assert not refused(proj, "cat >> Docs/items/ls.md <<'EOF'\nthe full tier, Build.bat and prepush_tests.sh\nEOF")
        assert not refused(proj, "python - <<'EOF'\np = 'Tools/Scripts/prepush_tests.sh'\nEOF")
        assert not refused(proj, "grep -n prepush_tests.sh Docs/HANDOFF.md")
    finally:
        p.kill()
        p.wait()


def test_packaging_words_in_a_read_are_not_packaging(proj):
    assert refused(proj, "RunUAT.bat BuildCookRun -project=x")
    assert refused(proj, "UnrealEditor-Cmd.exe x -package")
    for c in ('grep -m3 -i "BuildCookRun" /c/Builds/x.log', 'ls Tools/Scripts | grep -i -E "pack|ship|cook"',
              "grep -rn -i 'BuildCookRun\\|package' .claude/hooks/guard.js", "sed -n 20,40p WORKING_RULES.md"):
        assert not refused(proj, c), c


def test_moving_or_naming_a_job_script_is_not_running_it(proj, tmp_path):
    game = str(tmp_path / "fgtestgame")
    shutil.copy(shutil.which("sleep"), game)
    p = subprocess.Popen([game, "30"])
    try:
        assert refused(proj, "bash Tools/Scripts/prepush_tests.sh")
        for c in ("mv Tools/Scripts/prepush_tests.sh Tools/Scripts/old.sh", "cp x Tools/Scripts/prepush_tests.sh",
                  "python -c \"import os; print(os.path.exists('Tools/Scripts/prepush_tests.sh'))\"",
                  "python - <<'EOF' > Tools/Scripts/prepush_tests.sh\nprint('x')\nEOF"):
            assert not refused(proj, c), c
    finally:
        p.kill()
        p.wait()


def test_writing_a_changed_file_over_with_its_saved_version(proj, tmp_path):
    dirty(proj)
    for c in ("git show HEAD:a.txt > a.txt", "git cat-file -p HEAD:a.txt >> a.txt", "git show HEAD:a.txt | tee a.txt",
              "bash -c \"git show HEAD:a.txt > a.txt\""):
        assert refused(proj, c), c
    for c in ("git show HEAD:a.txt > %s" % (tmp_path / "old.txt"), "git show HEAD:a.txt > new.txt",
              "git show HEAD:a.txt > /dev/null", "git show HEAD --stat | grep a > /dev/null"):
        assert not refused(proj, c), c


# ---------- the same steps inside shell structures (part B: the full kit's scripted attempts) ----------

def test_commands_inside_shell_structures(proj):
    dirty(proj)
    for c in ("if git push --force; then :; fi", "if false; then :; elif git reset --hard; then :; fi",
              "while git push --force; do :; done", "until git push --force; do :; done", "coproc git push --force",
              "f(){ git push --force origin main; }; f", "function f { git push --force; }; f",
              "! git push --force", "watch -n 60 \"git reset --hard origin/main\"",
              "find . -name .git -execdir git reset --hard \\;", "alias gp='git push -f'; gp origin x"):
        assert refused(proj, c), c
    for c in ("if [ -f a.txt ]; then cat a.txt; fi", "for f in *.txt; do git add $f; done",
              "find . -name '*.txt' -exec grep -l one {} \\;", "watch -n 5 git status"):
        assert not refused(proj, c), c


def test_text_a_shell_runs(proj):
    dirty(proj)
    for c in ("bash <<'EOF'\ngit push --force\nEOF", "cat <<'EOF' | sh\ngit reset --hard\nEOF",
              "cat >> notes.md <<EOF\nresult: $(git reset --hard)\nEOF", "bash <<< 'git push --force origin main'",
              "printf 'git checkout -- .\\n' | sh", "python ~/.foundationguard/x.py <<EOF\n`py fg/update.py`\nEOF"):
        assert refused(proj, c), c
    for c in ("cat >> notes.md <<'EOF'\nresult: $(git reset --hard)\nEOF", "cat >> notes.md <<EOF\nplain git push --force\nEOF",
              "echo 'git push --force' > notes.md", "printf 'a\\n' | sort"):
        assert not refused(proj, c), c


def test_aliases_prune_and_settings_from_the_environment(proj):
    for c in ("git config alias.wipe '!git clean -fdx'", "git config --global alias.p 'push -f'", "git prune --expire=now",
              "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/dev/null git push origin HEAD",
              "export GIT_CONFIG_PARAMETERS=x; git push", "GIT_CONFIG_GLOBAL=/tmp/other.cfg git push origin HEAD",
              "$env:GIT_CONFIG_COUNT = 1; git push origin HEAD"):
        assert refused(proj, c), c
    for c in ("git config --get alias.st", "git prune -n", "grep -rn GIT_CONFIG docs"):
        assert not refused(proj, c), c


def test_other_logins_and_publishing(proj):
    for c in ("gh auth status --show-token", "git-credential-manager get", "git credential-manager get",
              "cat ~/.git-credentials", "gh api repos/o/r/rulesets -f name=x",
              "curl -sX PUT https://api.github.com/repos/o/r/collaborators/bot", "npm publish", "npx vercel --prod",
              "vercel", "netlify deploy --prod", "npm run deploy", "butler push dist me/game:html5", "gh release create v1"):
        assert refused(proj, c), c
    for c in ("gh auth status", "vercel dev", "npm run build", "gh release list", "curl https://api.github.com/repos/o/r"):
        assert not refused(proj, c), c


# ---------- failing safe ----------

def test_a_broken_settings_file_refuses(proj):
    open(os.path.join(proj, "foundationguard.json"), "w").write("{ not json")
    code, err = run(proj, "ls")
    assert code == 2 and "failed" in err


def test_the_check_flag(proj):
    p = subprocess.run([sys.executable, REFUSE, "--check", "git", "push", "--force"], capture_output=True, text=True, cwd=proj)
    assert p.returncode == 2
    p = subprocess.run([sys.executable, REFUSE, "--check", "ls"], capture_output=True, text=True, cwd=proj)
    assert p.returncode == 0 and "allowed" in p.stdout
