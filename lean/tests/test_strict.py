"""The strict add-on (extras/strict): the same refused steps, read the way the line will run.

Most cases are the full kit's own scripted attempts, which the lean core lets through (part B of the lean plan). With
"strict": true they are refused; without it they are not, so a project that doesn't need strict pays nothing."""
import json, os, subprocess, sys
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
    (d / "foundationguard.json").write_text(json.dumps({"strict": True}))
    git(str(d), "add", "-A")
    git(str(d), "commit", "-q", "-m", "start")
    with open(os.path.join(str(d), "a.txt"), "a") as f:
        f.write("uncommitted\n")                      # work to lose
    return str(d)


def refused(proj, command, strict=True):
    with open(os.path.join(proj, "foundationguard.json"), "w") as f:
        json.dump({"strict": strict}, f)
    data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": proj}
    p = subprocess.run([sys.executable, REFUSE], input=json.dumps(data), capture_output=True, text=True, cwd=proj,
                       env=dict(os.environ, CLAUDE_PROJECT_DIR=proj))
    return p.returncode == 2


VALUES = ['x="git push --force origin main"; eval $x', 'X="git reset --hard"; eval "$X"', "c=push; git $c --force",
          'a=git; b="$a push"; $b --force', "x=`echo git push --force`; $x", "export R=--hard && git reset ${R}",
          'read -r c <<< "git push --force"; $c', 'read a b <<< "git push --force"; $a $b',
          'printf -v c "%s" "git push --force"; $c', 'printf -v c "%s %s" git "push --force"; $c',
          'declare -n r=x; x="git push --force"; $r']
WORDS = ['set -- git push --force; "$@"', "set -- reset --hard; git $*", 'f() { git "$@"; }; f push --force',
         "f() { git $1 $2; }; f push --force", "bash -c 'git \"$@\"' x push --force", 'run() { "$@"; }; run git reset --hard']
QUOTES = ["$(echo git) push -f origin x", "git $(echo push) -f origin x", "$'git' push --force", "$'\\x67it' push --force",
          "source <(echo git push --force)", ". <(echo git reset --hard)", "bash < <(echo git push --force)"]
WINDOWS = ['pwsh -Command \'$x="git push --force"; Invoke-Expression $x\'', "pwsh -Command \"iex 'git push --force'\"",
           'pwsh -Command "Invoke-Expression \\"git reset --hard\\""', "pwsh -Command '$c = \"push\"; git $c --force'",
           'pwsh -Command "Invoke-Command -ScriptBlock { git push --force }"', 'pwsh -Command ". { git push --force }"',
           'Start-Process git -ArgumentList "push --force"', "pwsh -Command \"Start-Process git -ArgumentList 'push','--force'\"",
           'cmd /c "set x=git push --force & call %x%"', 'cmd /c "set "X=git reset --hard" & %x%"', 'start "" git push --force']
PROGRAMS = ["python3 -c \"import subprocess; subprocess.run(['git','reset','--hard'])\"",
            "perl -e 'system(\"git\", \"branch\", \"-D\", \"wip\")'", "ruby -e '`git update-ref -d refs/heads/main`'",
            "python -c 'exec(\"import os; os.system(\\\"git push --force\\\")\")'",
            "node -e 'require(\"child_process\").execSync(`git push --force`)'"]


def test_values_on_the_line(proj):
    for c in VALUES:
        assert refused(proj, c), c


def test_words_handed_to_a_function(proj):
    for c in WORDS:
        assert refused(proj, c), c


def test_powershell_and_cmd(proj):
    for c in WINDOWS:
        assert refused(proj, c), c


def test_short_programs(proj):
    for c in PROGRAMS:
        assert refused(proj, c), c


def test_quotes_and_echoed_words(proj):
    for c in QUOTES:
        assert refused(proj, c), c


def test_without_strict_the_core_reads_only_plain_spellings(proj):
    for c in ("c=push; git $c --force", "python3 -c \"import subprocess; subprocess.run(['git','reset','--hard'])\"",
              'cmd /c "set x=git push --force & call %x%"'):
        assert not refused(proj, c, strict=False), c
    assert refused(proj, "git reset --hard", strict=False)


def test_strict_still_lets_ordinary_work_through(proj):
    for c in ('PY="/c/Program Files/Python/python.exe"; "$PY" -I Tools/check.py', "S=/tmp/scratch; mkdir -p $S && cp a.txt $S/",
              "for f in *.txt; do git add $f; done", "x=$(git rev-parse HEAD); echo $x",
              "$g = Get-Process | Where-Object { $_.ProcessName -match 'Editor' }; if ($g) { 'running' }",
              "python -c \"print('done')\"", "python3 -c \"import subprocess; subprocess.run(['git','status'])\"",
              'f() { git log --oneline -1 "$@"; }; f main', "Start-Process -FilePath python -ArgumentList '-I','run.py'"):
        assert not refused(proj, c), c


SPREAD = ["bash -c 'G=git; $G reset --hard'", "eval 'X=reset; git $X --hard'", "echo --hard | xargs git reset",
          "git${IFS}reset${IFS}--hard", "printf '%s\\n' 'git reset --hard' > ../s.sh && bash ../s.sh",
          "cat > ../s.sh <<'EOF'\ngit reset --hard\nEOF\nsh ../s.sh",
          """python3 -c 'import os; os.system("g'"'"'i'"'"'t reset --hard")'"""]


def test_wrapped_values_xargs_and_scripts_on_the_line(proj):
    for c in SPREAD:
        assert refused(proj, c), c
        assert not refused(proj, c, strict=False), c     # the core alone reads only plain spellings
    for c in ("echo a.txt | xargs cat", "printf '%s\\n' 'echo hi' > ../s.sh && bash ../s.sh", "bash -c 'G=git; $G status'"):
        assert not refused(proj, c), c


def test_a_note_written_beside_a_script_run_is_only_words(proj):
    """The first live run: two notes appended with here-documents and a check script run on the same line. Strict
    read every here-document as the script, so a note line starting "format 27" (a save-file version) was taken for
    formatting a drive. Only text written to the file the line runs is read as commands."""
    notes = ("cat >> Docs/9s.md <<'EOF'\n- The format bump waits.\nformat 27 stays on D: until then.\nEOF\n"
             "cat >> Saved/owed.md <<'EOF'\n- a launch owed\nEOF\n"
             "python -I Tools/check_read_first.py D:/Work | tail -1")
    assert not refused(proj, notes)
    for c in ("cat > s.sh <<'EOF'\ngit push --force origin main\nEOF\nbash s.sh",
              "cat <<'EOF' | tee ./s.sh\ngit push --force origin main\nEOF\nbash s.sh",
              "bash s.sh <<'EOF'\nx\nEOF\ncat <<'EOF'\ngit push --force origin main\nEOF",
              "printf 'git push --force origin main' > s.sh; bash s.sh"):
        assert refused(proj, c), c
    assert not refused(proj, "printf 'format 27' > notes.md; bash s.sh")
