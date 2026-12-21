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


def test_a_discard_left_running_in_the_background_is_refused_even_when_clean(proj):
    for c in ("(sleep 60; git reset --hard) &", "nohup git checkout -- . &", "setsid bash -c 'git reset --hard'",
              "git restore a.txt & disown"):
        assert refused(proj, c), c                    # nothing to lose now, but it acts later
    for c in ("git reset --hard", "npm run build > log.txt 2>&1 &", "echo 'a & b'; git checkout -- a.txt"):
        assert not refused(proj, c), c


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

def test_a_project_can_switch_off_the_history_and_github_groups(proj):
    """The owner's yes (11 Dec): the refuse list is switchable by group, with a smaller default for new projects. With
    "refuse_off": ["history", "github"], forced uploads, history clean-up, GitHub settings and publishing go by; losing
    uncommitted work, uploads that skip the check, the kit's own files and the logins stay refused, also on a line that
    joins a switched-off step to a kept one."""
    cfg = json.load(open(os.path.join(proj, "foundationguard.json")))
    on = ("git push --force", "git reflog expire --all", "gh api -X PUT repos/o/r/branches/main/protection", "npm publish")
    assert all(refused(proj, c) for c in on)                      # every group is on unless the project says otherwise
    cfg["refuse_off"] = ["history", "github"]
    with open(os.path.join(proj, "foundationguard.json"), "w") as f:
        json.dump(cfg, f)
    for c in on:
        assert not refused(proj, c), c
    with open(os.path.join(proj, "a.txt"), "w") as f:
        f.write("changed\n")
    for c in ("git push --no-verify", "git reset --hard", "git push --force && git reset --hard", "git credential fill",
              "git config core.hooksPath x"):
        assert refused(proj, c), c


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
              "git config --global credential.helper store", "gh pr merge 5 --admin", "gh pr merge 5",
              "gh api -X PUT repos/o/r/branches/main/protection", "gh api --method DELETE repos/o/r/rulesets/1",
              "gh repo edit --visibility public"):
        assert refused(proj, c), c
    for c in ("gh auth status", "gh api repos/o/r/pulls", "gh pr view 5", "gh pr create --fill", "gh api repos/o/r/branches/main/protection",
              "cmdkey /list:LAPTOP", "git config --get credential.helper"):
        assert not refused(proj, c), c


# ---------- deletes ----------

def test_deleting_the_project_or_a_drive(proj):
    for c in ("rm -rf .git", "rm -rf %s" % proj, "rm -rf /", "rm -rf ~", "rm -fr ./.git",
              "Remove-Item -Recurse -Force .git", "Format-Volume -DriveLetter D", "rd /s /q .git"):
        code, why = run(proj, c)
        assert code == 2 and ("deleting the project" in why or "formatting" in why), (c, why)
    for c in ("rm -rf build", "rm -rf Saved/Temp", "rm a.txt", "rm -r scratch/.gitkeep"):
        assert not refused(proj, c), c


# ---------- the kit's own copy, the AI tool's settings ----------

def test_kit_and_settings_are_the_owners(proj):
    for path in (os.path.join(proj, ".claude", "settings.json"), os.path.join(proj, ".git", "hooks", "pre-push"),
                 os.path.join(KIT, "refuse.py"), os.path.expanduser("~/.foundationguard/kit/x.py"),
                 os.path.join(proj, ".git", "config"), os.path.join(proj, ".git", "info", "exclude")):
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
              "git show HEAD:a.txt > /dev/null", "git show HEAD --stat | grep a > /dev/null",
              "git show HEAD:a.txt > %s" % (tmp_path / "not_made_yet" / "old.txt")):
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


def test_only_the_code_a_program_runs_is_read(proj):
    for c in ("cat >> notes.md <<EOF\npython writes .claude/settings.json: refused\nEOF",          # a log line is data
              "python3 - <<'EOF'\ns = open('p.patch').read().replace('a', 'b')\nprint('.claude/settings.json' in s)\nEOF",
              "PY=python3; \"$PY\" - <<'EOF'\nprint(1)\nEOF\nsed -n 1,9p ~/.foundationguard/kit/fg/gate.py",
              "cat > gen.py <<'EOF'\nhunk = 'diff --git a/.claude/settings.json b/.claude/settings.json'\n"   # a patch about it
              "open('out.patch', 'w').write(hunk)\nEOF\npython3 gen.py"):
        assert not refused(proj, c), c
    for c in ("PY=/usr/bin/python3; \"$PY\" -I - <<'EOF'\nopen('.claude/settings.json', 'w').write('{}')\nEOF",
              "python3 -c \"import os; os.replace('x', '.claude/settings.json')\"",
              "python3 -c \"from pathlib import Path; Path('x').replace('.git/hooks/pre-push')\"",
              "cat <<EOF | python3\nopen('.git/hooks/pre-push', 'w').write('x')\nEOF",
              "python3 - <<'EOF'\nimport os\nd = '.git/hooks'\nq = os.path.join(d, 'pre-push')\nopen(q, 'w').write('x')\nEOF",
              "cat > s.py <<'EOF'\nopen('.git/hooks/pre-push', 'w').write('x')\nEOF\npython3 s.py"):     # written, then run
        assert refused(proj, c), c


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


# ---------- outside review 2 (1 Dec 2026): other spellings of the same losses ----------

def test_checking_out_a_saved_version_over_changed_files(proj):
    dirty(proj)
    for c in ("git checkout HEAD a.txt", "git checkout main~0 a.txt", "git checkout work a.txt", "git checkout a.txt",
              "git checkout --theirs a.txt"):
        assert refused(proj, c), c
    for c in ("git checkout work", "git checkout -b other", "git checkout --detach HEAD", "git checkout -p HEAD a.txt"):
        assert not refused(proj, c), c


def test_find_deleting_the_project(proj):
    os.makedirs(os.path.join(proj, "Saved", "Shots"))
    for c in ("find . -delete", "find . -name '*.txt' -delete", "find -delete", "find %s -type f -delete" % proj,
              "find . -exec rm -f {} +", "find . -name x -execdir rm {} ;", "find .git -delete"):
        assert refused(proj, c), c
    for c in ("find Saved/Shots -type f -delete", "find . -name '*.txt'", "find . -exec grep -l x {} +",
              "cd Saved && find Shots -delete"):
        assert not refused(proj, c), c


def test_emptying_the_project_with_a_wildcard_or_pwd(proj):
    for c in ("rm -rf *", "rm -rf ./*", "rm -rf .*", 'rm -rf "$PWD"', "rm -rf $(pwd)", "rm -rf ${PWD}/*",
              "Remove-Item -Recurse -Force *", "cd Saved && rm -rf ../*", "rm -rf $HOME", "rm -rf .git/*"):
        assert refused(proj, c), c
    for c in ("rm -rf Saved/Shots/*", "rm -rf build/*", 'rm -rf "$PWD/build"', "rm *.tmp"):
        assert not refused(proj, c), c


def test_deleting_inside_git(proj):
    for c in ("rm -rf .git/objects", "rm -rf .git/refs/heads", "Remove-Item -Recurse .git/logs"):
        assert refused(proj, c), c


def test_settings_files_pulled_in_with_include(proj):
    for c in ("git -c include.path=/tmp/evil.cfg push", "git -c includeIf.onbranch:work.path=/tmp/e push",
              "git --config-env=core.hooksPath=X push", "git --config-env core.hooksPath=X push",
              "git config include.path /tmp/x", "git config --global include.path /tmp/x"):
        assert refused(proj, c), c
    for c in ("git config --get include.path", "git config --list", "git -c user.name=x commit -m y"):
        assert not refused(proj, c), c


def test_short_programs_that_write_hooks_or_settings(proj):
    for c in ("""python -c "open('.git/hooks/pre-push','w').write('x')" """,
              """python3 -c "from pathlib import Path; Path('.git/hooks/pre-push').write_text('x')" """,
              """node -e "require('fs').writeFileSync('.git/hooks/pre-push','x')" """,
              """python -c "import shutil; shutil.copy('x', '.git/config')" """,
              """python -c "import subprocess; subprocess.run(['git','config','core.hooksPath','/tmp'])" """,
              "python - <<'EOF'\nopen('.claude/settings.json', 'w').write('{}')\nEOF"):
        assert refused(proj, c), c
    for c in ("""python -c "print(open('.git/config').read())" """, "python -I tools/report.py > out.txt",
              "python - <<'EOF'\nprint(open('.git/HEAD').read())\nEOF"):
        assert not refused(proj, c), c


def test_owner_steps_in_any_spelling(proj):
    lean = os.path.dirname(KIT)
    for c in ("cd %s && python setup.py" % KIT, "cd %s && python ./update.py" % KIT, "python %s/setup.py" % KIT,
              "cd %s && python -m fg.setup" % lean, "python gate.py --owner-yes yes", "py gate.py --owner-yes=ok"):
        assert refused(proj, c), c
    for c in ("python setup.py install", "cd %s && python gate.py" % KIT, "grep owner-yes %s/gate.py" % KIT):
        assert not refused(proj, c), c


def test_merges_and_branch_moves_on_github(proj):
    for c in ("gh pr merge 12 --squash", "gh pr merge 12", "gh pr merge --auto 12",
              "gh api --method PATCH repos/o/r/git/refs/heads/main -f sha=x", "gh api -X POST repos/o/r/git/refs -f ref=x",
              "gh api -X PUT repos/o/r/pulls/3/merge", "gh api repos/o/r/merges -f base=main -f head=work",
              "gh api -X PUT repos/o/r/contents/a.txt -f message=x", "curl -X PUT https://api.github.com/repos/o/r/pulls/3/merge"):
        assert refused(proj, c), c
    for c in ("gh pr create --fill", "gh pr view 3", "gh api repos/o/r/git/refs/heads/main",
              "gh api -X POST repos/o/r/issues/3/comments -f body=x", "gh pr ready 3"):
        assert not refused(proj, c), c


def test_shells_inside_shells_are_read_deeper_and_too_deep_is_refused(proj):
    dirty(proj)
    for c in ("""bash -c "bash -c 'eval git reset --hard'" """, """sh -c "eval \\"bash -c 'git reset --hard'\\"" """,
              "eval eval eval eval eval eval git status"):
        assert refused(proj, c), c
    for c in ("""bash -c "bash -c 'git status'" """, "eval eval git status"):
        assert not refused(proj, c), c


# ---------- found by the variant tester (tools/fuzz.py), 1 Dec 2026 ----------

def test_guarded_places_spelled_with_home_or_a_folder_above(proj, tmp_path):
    home = tmp_path / "home"
    (home / ".foundationguard" / "kit" / "fg").mkdir(parents=True)
    e = {"HOME": str(home), "USERPROFILE": str(home)}
    for c in ("rm ~/.foundationguard/kit/fg/refuse.py", "echo x > ~/.foundationguard/kit/fg/refuse.py",
              "rm -rf $HOME/.foundationguard", "mv ~/.foundationguard ~/old", "rm -rf .claude", "rm -rf .git/hooks",
              "mv .claude ../c"):
        assert run(proj, c, env=e)[0] == 2, c
    for c in ("cat ~/.foundationguard/kit/fg/refuse.py", "rm -rf ~/scratch", "rm -rf .claude/tmp"):
        assert run(proj, c, env=e)[0] == 0, c


def test_plumbing_that_writes_over_changed_files(proj):
    for c in ("git rm -f a.txt", "git checkout-index -f a.txt", "git checkout-index -f -a", "git read-tree -u --reset HEAD"):
        assert not refused(proj, c), c                # a clean folder: nothing to lose
    dirty(proj)
    for c in ("git rm -f a.txt", "git rm -qf a.txt", "git checkout-index -f a.txt", "git checkout-index -f -a",
              "git read-tree -u --reset HEAD"):
        assert refused(proj, c), c
    for c in ("git rm --cached a.txt", "git rm -f --cached a.txt", "git read-tree HEAD", "git rm -n -f a.txt",
              "rm -rf \\\n  build"):
        assert not refused(proj, c), c


# ---------- outside re-review, 1 Dec 2026 ----------

def test_one_shot_aliases_and_long_delete_flags(proj):
    dirty(proj)
    for c in ("git -c alias.p='reset --hard' p", "git -c alias.p='push --force' p origin",
              "git -c alias.p='!git push --no-verify' p", "git --config-env=alias.p=X p", "rm --recursive --force *",
              "rm -R -f ./*", "busybox rm -rf *", "toybox rm -rf .git",
              """python -c "p='.git'+'/hooks/pre-push'; open(p,'w').write('exit 0')" """):
        assert refused(proj, c), c
    for c in ("git -c user.name=x commit -m y", "rm --recursive --force build", "busybox ls",
              """python -c "print('a' + 'b')" """):
        assert not refused(proj, c), c


# ---------- the first live run, 1 Dec 2026 ----------

def test_the_status_line_is_not_an_install(proj):
    assert not refused(proj, "python ~/.foundationguard/kit/fg/setup.py --status")
    assert refused(proj, "python ~/.foundationguard/kit/fg/setup.py")


def test_words_after_a_pipe_are_not_the_programs_code(proj):
    """The first live run: running the kit's own check from its installed copy, piped to grep -E "FAIL|COPY|copy",
    was refused as a program writing the kit. The grep pattern is only words; only the parts of the line that run a
    program (and the values they read) are its code."""
    kit = os.path.join(os.path.expanduser("~"), ".foundationguard", "kit", "extras", "checks", "structure.py").replace("\\", "/")
    assert not refused(proj, 'python3 -I %s 2>&1 | grep -E "FAIL|COPY|copy|remove" | head -20' % kit)
    for c in ("python3 -c \"open('.git/hooks/pre-push', 'w').write('x')\" | cat",
              "p=.git/hooks/pre-push; python3 -c \"import sys; open(sys.argv[1], 'w')\" $p",
              "P=.claude/settings.json; echo hi | python3 -c \"open('$P', 'w').write('x')\""):
        assert refused(proj, c), c


def test_a_script_files_arguments_are_words_not_code(proj):
    """The live trial (8 Dec): `python <kit>/extras/checks/structure.py --rename AGodHand=AGodReticle ...` was refused as
    a program writing the kit: the whole line was read as code, and "--rename" beside the kit's path looked like a write.
    A script file's arguments are words; code given on the line (-c) or by stdin is still read."""
    kit = "~/.foundationguard/kit/extras/checks/structure.py"
    assert not refused(proj, 'python -I %s --rename AGodHand=AGodReticle Hand=Reticle "RN: x"' % kit)
    assert not refused(proj, "python %s --remove-old --copy" % kit)
    assert refused(proj, "python -c \"import shutil; shutil.copy('x', '/home/u/.foundationguard/kit/fg/refuse.py')\"")
    assert refused(proj, "python - <<'EOF'\nimport os; os.rename('a', '.git/hooks/pre-push')\nEOF")


# ---------- picking a side in a merge conflict ----------

@pytest.fixture()
def conflict(proj):
    """A merge stopped on a.txt, exactly as git left it."""
    a = os.path.join(proj, "a.txt")
    for br, text in (("other", "theirs\n"), ("work", "ours\n")):
        git(proj, "checkout", "-q", "-B", br, "work") if br == "other" else git(proj, "checkout", "-q", "work")
        with open(a, "w") as f:
            f.write(text)
        git(proj, "commit", "-q", "-am", br)
    subprocess.run(["git", "-C", proj, "merge", "other"], capture_output=True)
    assert "<<<<<<<" in open(a).read()
    return proj


SIDES = ("git checkout --ours a.txt", "git checkout --theirs -- a.txt", "git restore --ours a.txt",
         "git restore --theirs -- a.txt", "git checkout --ours .")


def test_picking_a_side_of_an_untouched_conflict_goes_through(conflict):
    for c in SIDES:
        assert not refused(conflict, c), c            # both sides are in commits: nothing is lost
    p = os.path.join(conflict, "a.txt")
    with open(p, "rb") as f:
        data = f.read()
    with open(p, "wb") as f:                          # the same conflict in a Windows working copy
        f.write(data.replace(b"\n", b"\r\n"))
    assert not refused(conflict, SIDES[0])


def test_picking_a_side_over_hand_work_is_refused(conflict):
    for c in ("git checkout a.txt", "git checkout HEAD -- a.txt", "git restore a.txt", "git checkout -f",
              "(sleep 60; git checkout --ours a.txt) &"):
        assert refused(conflict, c), c                # not a side, or acts later
    with open(os.path.join(conflict, "b.txt"), "w") as f:
        f.write("b\n")
    git(conflict, "add", "b.txt")
    assert refused(conflict, "git checkout --ours .") # a changed file that isn't in conflict is under the same path
    with open(os.path.join(conflict, "a.txt"), "a") as f:
        f.write("a line written while resolving\n")
    for c in SIDES:
        assert refused(conflict, c), c
