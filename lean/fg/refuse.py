"""FoundationGuard lean: the refuse list.

One small program the AI tool runs before each step. It refuses the steps that can't be undone on this computer and
lets everything else through. It never asks: it says no in one plain sentence, and the helper carries on.

Kit core (every project):
  - throwing away uncommitted work: reset --hard/--merge, clean -f, checkout/restore/switch over changed files,
    stash drop/clear, branch -D; only when there is uncommitted work to lose, and only in the project's own folders;
  - destroying git's own way back: reflog expire, gc --prune=now, update-ref -d;
  - forced, mirror or deleting uploads, and uploads that skip the upload check (--no-verify);
  - re-pointing git's checks (core.hooksPath) and changing GitHub's protection, rulesets or logins;
  - deleting the project, its .git folder, a drive or a home folder; formatting a drive;
  - changing the kit's installed copy, the AI tool's settings, git's hooks folder or git's settings files (by editing
    tool or a shell write); running the kit's install or update, or giving the owner's yes (the owner's own steps);
  - git aliases, git prune, and git settings handed in through the environment (GIT_CONFIG...);
  - reading the logins another way (--show-token, the credential manager, ~/.git-credentials);
  - publishing to the world (npm publish, vercel, netlify deploy, butler push, gh release create ...).
The same steps are found inside if/while/until, functions, watch, find -exec, a shell alias, a here-document or text
fed to a shell, and $( ) inside an open here-document. Project lines (foundationguard.json):
  - "block_while_running" + "job_patterns": no heavy job while a listed program runs (the owner's game);
  - "extra_block": [{"pattern": "...", "why": "..."}], matched against commands that run, never against text;
  - "refuse_off": ["history", "github"]: let forced uploads and history clean-up, or GitHub settings and publishing, by.

Text is not a command: here-document bodies, and the arguments of programs that only read or print (grep, cat, echo,
sed -n ...), are never matched. It catches the plain spellings helpers type. It is not a sandbox, and the upload check
and GitHub's lock cover uploads whatever the spelling.

  Claude Code hook (PreToolUse): python <kit>/fg/refuse.py reads the hook's JSON on stdin; exit 2 with the reason
  on stderr refuses. By hand: python <kit>/fg/refuse.py --check "git reset --hard"
"""
import json, os, pathlib, re, shlex, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
LABEL = "FoundationGuard: "
DEPTH = 4                # how many shells inside shells are unwrapped (bash -c "eval '...'" ...); deeper: refused
SUB_TIMEOUT = 5          # seconds for each git or process-list call; past it the step is refused (fail closed)

READ_ONLY = {"grep", "egrep", "fgrep", "rg", "ag", "cat", "type", "less", "more", "head", "tail", "wc", "echo",
             "printf", "ls", "dir", "find", "findstr", "select-string", "get-content", "gc", "write-output",
             "write-host", "sort", "uniq", "cut", "awk", "jq", "diff", "file", "stat", "test", "[", "true", ":",
             "date", "basename", "dirname", "realpath", "readlink", "which", "where", "command", "tr", "column", "nl",
             "tee"}
PREFIX = {"busybox", "toybox", "env", "sudo", "nohup", "setsid", "time", "nice", "exec", "builtin", "noglob", "xargs", "call", "&", "start", "npx",
          "bunx", "pnpx"}
KEYWORDS = {"if", "elif", "while", "until", "then", "do", "else", "coproc", "!"}
WRAPPERS = {"bash", "sh", "zsh", "dash", "pwsh", "powershell", "powershell.exe", "pwsh.exe", "cmd", "cmd.exe"}
INTERPRETERS = WRAPPERS | {"python", "python3", "py", "python.exe", "node", "ruby", "perl"}
WRITE_VERBS = {"rm", "del", "erase", "rmdir", "rd", "mv", "move", "cp", "copy", "xcopy", "robocopy", "tee", "truncate",
               "remove-item", "move-item", "copy-item", "set-content", "add-content", "out-file", "new-item", "ni",
               "ri", "chmod", "attrib", "ln", "touch", "install", "rename-item", "clear-content"}


class Refused(Exception):
    pass


HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
SUBST = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")


def fed_to_shell(line):
    """True when a here-document on this line is read by a shell (bash <<EOF, cat <<EOF | sh): its body runs."""
    head = line.split("<<")[0].split("|")[-1]
    tail = line.split("|")[-1] if "|" in line.split("<<", 1)[-1] else ""
    for bit in (head, tail):
        w = core_words(words(bit.strip()))
        if w and name(w[0]) in WRAPPERS and not any(t.lower() in ("-c", "/c", "/k", "-command") for t in w[1:]) \
                and not any(not t.startswith("-") for t in w[1:]):
            return True
    return False


def heredocs(text):
    """(the command with every here-document body removed, the code inside them that runs). A body is data, except
    when a shell reads it, and except $( ) and backquotes in a body whose tag isn't quoted: those run."""
    out, code, lines, i = [], [], text.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        found = [(m.group(1), m.group(2)) for m in HEREDOC.finditer(line)]
        shell = bool(found) and fed_to_shell(line)
        i += 1
        for quote, tag in found:
            body = []
            while i < len(lines) and lines[i].strip() != tag:
                body.append(lines[i]); i += 1
            i += 1
            if shell:
                code.append("\n".join(body))
            elif not quote:
                code += [a or b for a, b in SUBST.findall("\n".join(body))]
    return "\n".join(out), code


def strip_heredocs(text):
    """The command with every here-document body removed: what follows `<<EOF` up to the EOF line is data."""
    return heredocs(text)[0]


def split_parts(text):
    """Every simple command in a line: split on ; && || | & and new lines, outside quotes."""
    parts, cur, q, i = [], "", None, 0
    while i < len(text):
        c = text[i]
        if q:
            cur += c
            if c == q:
                q = None
            elif c == "\\" and q == '"' and i + 1 < len(text):
                cur += text[i + 1]; i += 1
        elif c in "'\"":
            q = c; cur += c
        elif c in ";\n|&":
            if c == "&" and cur.rstrip().endswith((">", "<")):     # 2>&1
                cur += c
            else:
                parts.append(cur); cur = ""
        elif c in "()" and not cur.strip():
            pass                                                    # ( subshell ) and { group }
        else:
            cur += c
        i += 1
    parts.append(cur)
    return [p.strip().strip("(){} ") for p in parts if p.strip().strip("(){} ")]


def words(part):
    try:
        w = shlex.split(part, posix=True)
    except ValueError:
        w = part.split()
    return [x for x in w if x not in ("{", "}", "(", ")")]


def name(token):
    return os.path.basename(token.replace("\\", "/")).lower()


def core_words(w):
    """The words of a simple command without leading VAR=x assignments and prefixes such as env, sudo, timeout 5."""
    i = 0
    while i < len(w):
        t = w[i]
        if name(t) == "command" and i + 1 < len(w) and not w[i + 1].startswith("-"):
            i += 1                                    # command git push -f runs git; command -v git only looks
        elif re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t):
            i += 1
        elif name(t) in PREFIX:
            i += 1
            while i < len(w) and w[i].startswith("-"):
                i += 1
        elif name(t) == "timeout":
            i += 1
            while i < len(w) and (w[i].startswith("-") or re.match(r"^\d", w[i])):
                i += 1
        else:
            break
    return w[i:]


def commands(text, depth=0):
    """[(words, raw part)] for every simple command that runs, unwrapping bash -c "...", eval and the like
    up to DEPTH shells deep (deeper is refused)."""
    if depth > DEPTH:
        raise Refused("a command wrapped in more than %d shells is too deep to read, so it was refused; run it "
                      "less wrapped" % DEPTH)
    out = []
    plain, code = heredocs(re.sub(r"\\\r?\n", " ", text))
    for c in code:
        out += commands(c, depth + 1)
    for m in re.finditer(r"\b(?:echo|printf)\s+(['\"])(.*?)\1\s*\|\s*(?:bash|sh|zsh|dash|pwsh|cmd)\b", plain):
        out += commands(m.group(2).replace("\\n", "\n"), depth + 1)          # echo '...' | sh
    for part in split_parts(plain):
        w = core_words(words(part))
        while w and (w[0] in KEYWORDS or w[0] == "function" or re.match(r"^[\w.-]+\(\)\{?$", w[0])):
            w = core_words(w[2:] if w[0] == "function" else w[1:])        # if/while/until ..., f() { ... }
        if not w:
            continue
        n = name(w[0])
        inner = None
        if n == "alias":
            for t in w[1:]:
                if "=" in t:
                    out += commands(t.split("=", 1)[1], depth + 1)            # alias gp='git push -f'
            continue
        if n == "watch":
            w = [t for t in w[1:] if not t.startswith("-") and not t.isdigit()]
            if not w:
                continue
            n = name(w[0])
        if len(w) == 1 and " " in w[0].strip():
            inner = w[0]                                                 # watch "git reset --hard"
        elif n in WRAPPERS and "<<<" in w:
            inner = " ".join(w[w.index("<<<") + 1:])                     # bash <<< 'cmd'
        elif n == "find" and any(t in ("-exec", "-execdir", "-ok", "-okdir") for t in w):
            k = next(i for i, t in enumerate(w) if t in ("-exec", "-execdir", "-ok", "-okdir"))
            rest = w[k + 1:]
            end = next((i for i, t in enumerate(rest) if t in (";", "\\;", "+")), len(rest))
            inner = " ".join(shlex.quote(t) for t in rest[:end])
        elif n in WRAPPERS:
            flag = next((i for i, t in enumerate(w[1:], 1) if t.lower() in ("-c", "/c", "/k", "-command", "-lc")), None)
            if flag is not None and flag + 1 < len(w):
                inner = " ".join(w[flag + 1:])
        elif n == "eval":
            inner = " ".join(w[1:])
        if inner:
            out += commands(inner, depth + 1)
            if n == "find":
                out.append((w, part))                                    # where it deletes is judged on find itself
        else:
            out.append((w, part))
    return out


def project_root(data):
    for d in (os.environ.get("CLAUDE_PROJECT_DIR"), data.get("cwd"), os.getcwd()):
        if d:
            top = git_top(d)
            if top:
                return top
    return None


def git_top(d):
    try:
        p = subprocess.run(["git", "-C", d, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           timeout=SUB_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return norm(p.stdout.strip()) if p.returncode == 0 and p.stdout.strip() else None


def norm(p):
    """A path in one spelling: Git Bash's /c/Work is C:/Work, slashes forward, case folded on Windows."""
    p = (p or "").replace("\\", "/")
    m = re.match(r"^/([a-zA-Z])(/|$)", p)
    if m and os.name == "nt":
        p = m.group(1).upper() + ":/" + p[3:]
    p = os.path.normpath(os.path.expanduser(p)).replace("\\", "/")
    return p.lower() if os.name == "nt" else p


def target_dir(w, cwd):
    """Where a git command acts: git -C <dir>, else the line's cwd."""
    for i, t in enumerate(w[:-1]):
        if t == "-C":
            d = w[i + 1]
            return norm(d if os.path.isabs(d) or re.match(r"^/[a-zA-Z]/", d) else os.path.join(cwd, d))
    return norm(cwd)


def cwd_after_cds(text, cwd):
    """The folder a line ends up in when it starts with cd <dir> (the common `cd X && git ...`)."""
    for w, _ in commands(text):
        if name(w[0]) in ("cd", "pushd", "set-location") and len(w) > 1:
            d = os.path.expanduser(HOME_NOW.sub("~", w[1]))
            cwd = d if os.path.isabs(d) or re.match(r"^/[a-zA-Z]/", d) else os.path.join(cwd, d)
    return cwd


def in_project(d, cfg):
    tops = [cfg["_root"]] + [norm(os.path.join(cfg["_root"], x)) for x in cfg.get("also_guard") or []]
    top = git_top(d) if os.path.isdir(d) else None
    return top is not None and any(top == t for t in tops if t)


LATER = [False]      # set while judging a line that runs something in the background: it may act after this check
BACKGROUND = re.compile(r"(?<![&>|])&(?![&>])|(^|[\s;&|(])(nohup|setsid|disown|systemd-run|Start-Process|Start-Job|"
                        r"crontab|schtasks)\b|(^|[;&|(\n])\s*(start|at|batch)\s", re.I)


def runs_later(text):
    """True when the line starts something that keeps running after it returns (cmd &, nohup, setsid, start, ...)."""
    unquoted = re.sub(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", "''", strip_heredocs(text))
    return bool(BACKGROUND.search(unquoted))


def dirty(d, paths=()):
    """True when the folder has uncommitted changes to tracked files (in these paths, if given). Unknown counts as yes.
    Always yes for a line that runs something in the background: the work it would lose may not exist yet."""
    if LATER[0]:
        return True
    try:
        p = subprocess.run(["git", "-C", d, "status", "--porcelain", "--untracked-files=no", "--", *paths],
                           capture_output=True, text=True, timeout=SUB_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise Refused("git took too long to say whether this would throw work away, so it was refused to be safe; "
                      "try again in a moment")
    except OSError:
        return True
    return p.returncode != 0 or bool(p.stdout.strip())


def picks_a_side(d, args, paths):
    """True for --ours or --theirs when all that changed in these paths is merge conflicts exactly as git wrote them: both
    sides are in commits, so nothing is lost. A conflict someone began to resolve by hand is work, and stays refused."""
    if LATER[0] or not {"--ours", "--theirs"} & set(args):
        return False
    git = lambda *a: subprocess.run(["git", "-C", d, *a], capture_output=True, timeout=SUB_TIMEOUT).stdout
    same = lambda b: re.sub(rb"(?m)^(<{7}|\|{7}|>{7}) .*$", rb"\1", b.replace(b"\r\n", b"\n"))
    changed = git("status", "--porcelain", "-z", "--untracked-files=no", "--", *paths)
    for x in filter(None, changed.split(b"\0")):
        f, sides = os.fsdecode(x[3:]), []
        with tempfile.TemporaryDirectory() as t:
            for n in "213":                               # ours, the common start, theirs
                sides.append(os.path.join(t, n))
                pathlib.Path(sides[-1]).write_bytes(git("cat-file", "blob", ":%s:%s" % (n, f)))
            made, now = git("merge-file", "-p", *sides), pathlib.Path(git_top(d) or d, f)
        if x[:2] != b"UU" or not now.is_file() or same(now.read_bytes()) != same(made):
            return False
    return bool(changed)


def git_args(w):
    """(subcommand, its arguments, the -c settings given before it) for a git command."""
    i, settings = 1, []
    while i < len(w) and w[i].startswith("-"):
        if w[i] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") and i + 1 < len(w):
            if w[i] == "-c":
                settings.append(w[i + 1])
            i += 2
        elif w[i] == "--config-env" and i + 1 < len(w):
            settings.append(w[i + 1])
            i += 2
        else:
            if w[i].startswith("--config-env="):
                settings.append(w[i][len("--config-env="):])
            elif w[i].startswith("-c"):
                settings.append(w[i][2:])
            i += 1
    return (w[i] if i < len(w) else ""), w[i + 1:], settings


def short_flags(args):
    return {c for a in args if re.match(r"^-[A-Za-z]+$", a) for c in a[1:]}


def paths_after_dashes(args):
    return args[args.index("--") + 1:] if "--" in args else []


LOSE = "it would throw away uncommitted work. Commit it first on a work branch (or `git stash`), then try again"


HOOKY = re.compile(r"^(--config-env[= ]?)?(core\.hookspath|include\.|includeif\.)", re.I)
HOOKS_OFF = "re-pointing git's checks (core.hooksPath, or a settings file pulled in with include) would switch the upload check off"


def judge_git(w, d, cfg):
    sub, args, settings = git_args(w)
    if any(HOOKY.match(s) for s in settings):
        return HOOKS_OFF
    if any(re.match(r"^(--config-env[= ]?)?alias\.", s, re.I) for s in settings):
        return "a git alias can rename any step out of sight (git -c alias.x=... too); the owner sets aliases"
    flags = short_flags(args)
    if sub == "push":
        if "--no-verify" in args:
            return "an upload that skips the upload check is never allowed"
        if any(a in ("--force", "--force-with-lease", "--mirror", "--delete", "--prune") or
               a.startswith(("--force-with-lease=", "--force-if-includes")) for a in args) or flags & {"f", "d"}:
            return "forced, mirror or deleting uploads are never allowed (they can overwrite work others rely on)"
        if any(re.match(r"^\+|^:", a) for a in args[1:]):
            return "a forced (+ref) or deleting (:ref) upload is never allowed"
        return None
    if sub == "config":
        joined = " ".join(args).lower()
        if re.search(r"core\.hookspath|(^|\s)include(if)?\.", joined) and \
                not any(a in ("--get", "--get-all", "--list", "-l", "--show-origin", "--unset", "--unset-all") for a in args):
            return HOOKS_OFF
        if re.search(r"(^|\s)alias\.", joined) and not any(a in ("--get", "--get-all", "--list", "-l", "--unset") for a in args):
            return "a git alias can rename any step out of sight; the owner sets aliases"
        if re.search(r"\bcredential\.", joined) and not any(a in ("--get", "--get-all", "--list", "-l") for a in args):
            return "the GitHub logins on this computer are the owner's; a helper doesn't change them"
        return None
    if sub.startswith("credential"):
        return "the GitHub logins on this computer are the owner's; a helper doesn't read or change them"
    if sub in ("reflog",) and args[:1] == ["expire"] or sub == "gc" and any(a.startswith("--prune") for a in args) or \
            sub == "prune" and not ("n" in flags or "--dry-run" in args):
        return "it removes git's own way back to lost work"
    if sub == "update-ref" and ("-d" in args or "--delete" in args):
        return "deleting a ref by hand can lose commits for good"
    if not in_project(d, cfg):
        return None                                   # scratch and spare copies: their work is not the project's
    if sub == "reset" and any(a in ("--hard", "--merge") for a in args) and dirty(d):
        return "reset --hard " + LOSE
    if sub == "clean" and ("f" in flags or "--force" in args) and not ("n" in flags or "--dry-run" in args):
        return "clean -f deletes files git doesn't track, for good. Move them out of the way by hand if they must go"
    if sub == "stash" and args[:1] and args[0] in ("drop", "clear"):
        return "stash %s throws away saved work (use `git stash pop` or `git stash apply`)" % args[0]
    if sub == "branch" and ("D" in flags or "M" in flags or (("d" in flags or "--delete" in args) and
                                                             ("f" in flags or "--force" in args))):
        return "force-deleting a branch can lose commits that are nowhere else"
    if sub == "checkout":
        if "f" in flags or "--force" in args:
            return ("checkout -f " + LOSE) if dirty(d) else None
        if any(a in ("-b", "-B", "--orphan", "-p", "--patch") for a in args):
            return None                               # a new branch keeps the changes; -p asks for each piece
        paths = paths_after_dashes(args) or [a for a in args if not a.startswith("-")]
        if paths and dirty(d, paths) and not picks_a_side(d, args, paths):   # HEAD a.txt: every word may be a file
            return "checking out files over changed ones " + LOSE[3:]
        return None
    if sub == "restore":
        if ("--staged" in args or "S" in flags) and not ("--worktree" in args or "W" in flags):
            return None
        paths = [a for before, a in zip([""] + args, args) if a[:1] != "-" and before not in ("-s", "--source")]
        if paths and dirty(d, paths) and not picks_a_side(d, args, paths):
            return "restoring files over changed ones " + LOSE[3:]
        return None
    if sub == "rm" and ("f" in flags or "--force" in args) and not ("--cached" in args or "n" in flags or "--dry-run" in args):
        if dirty(d, paths_after_dashes(args) or [a for a in args if a[:1] != "-"]):
            return "git rm -f on changed files " + LOSE[3:]
    if (sub == "checkout-index" and ("f" in flags or "--force" in args) or
            sub == "read-tree" and "-u" in args and "--reset" in args) and dirty(d):
        return "writing saved files over changed ones " + LOSE[3:]
    if sub == "switch" and any(a in ("--discard-changes", "--force", "-f") for a in args) and dirty(d):
        return "switch --discard-changes " + LOSE
    return None


SETTINGS = re.compile(r"/(branches/[^/\s]+/protection|rulesets|collaborators|keys|hooks|secrets|environments|"
                      r"actions/permissions)\b")
REF_WRITES = re.compile(r"/(git/refs|merges\b|pulls/[^/\s]+/merge\b|contents/|branches/[^/\s]+/rename\b)")
MERGE = "merging, or moving a branch on GitHub without an upload, is the owner's step, never a helper's"
LOGINS = "the GitHub logins on this computer are the owner's; a helper doesn't read or change them"
PUBLISH = re.compile(r"^((npm|yarn|pnpm|cargo|gem|dotnet\s+nuget)\s+(publish|push)\b|twine\s+upload\b|"
                     r"(npm|yarn|pnpm)\s+run\s+(deploy|publish|release)\b|vercel(\s+(deploy|--prod|-p)\b|\s*$)|netlify\s+deploy\b|"
                     r"firebase\s+deploy\b|wrangler\s+(pages\s+)?(deploy|publish)\b|gh-pages\b|surge\b|"
                     r"butler\s+push\b|docker\s+push\b|gh\s+release\s+(create|upload)\b)", re.I)


def judge_other(w):
    """Logins read another way, GitHub's settings changed by a raw web call, and publishing to the world."""
    n, j = name(w[0]), " ".join(w)
    if n.startswith("git-credential") or any(t.replace("\\", "/").endswith(".git-credentials") for t in w):
        return LOGINS
    if n in ("curl", "curl.exe", "wget", "invoke-restmethod", "irm", "invoke-webrequest", "iwr") and \
            "api.github.com" in j and re.search(r"(-\w*X|--request|-Method)\s*['\"]?(PUT|POST|PATCH|DELETE)", j, re.I) and \
            (SETTINGS.search(j) or REF_WRITES.search(j)):
        return "changing GitHub's protection, rulesets, people, keys or branches by a raw web call is the owner's call"
    if PUBLISH.match(" ".join([name(w[0])] + w[1:])):
        return "publishing to the world can't be taken back; it's the owner's step"
    return None


def judge_gh(w):
    j = " ".join(w[1:]).lower()
    if re.match(r"^auth\s+(token|login|logout|refresh|setup-git|switch)\b", j) or \
            re.match(r"^auth\s+status\b", j) and ("--show-token" in w or "-t" in w):
        return "the GitHub logins on this computer are the owner's; a helper doesn't read or change them"
    if re.match(r"^pr\s+merge\b", j):
        return MERGE
    if re.match(r"^(ruleset|repo\s+edit|repo\s+delete|secret\s+(set|delete)|api\b)", j):
        if j.startswith("api"):
            sends = any(t in ("-f", "-F", "--field", "--raw-field", "--input") or
                        t.startswith(("--field=", "--raw-field=", "--input=")) for t in w)
            method = next((w[i + 1].upper() for i, t in enumerate(w[:-1]) if t in ("-X", "--method")),
                          "POST" if sends else "GET")
            if method != "GET" and SETTINGS.search(j):
                return "changing GitHub's protection, rulesets, people or keys is the owner's call"
            if method != "GET" and REF_WRITES.search(j):
                return MERGE
            return None
        return "changing the repository's settings on GitHub is the owner's call"
    return None


def guarded_places(cfg):
    """Folders and files a helper never writes: the kit's copy, the AI tools' settings, git's hooks, the kit's state
    (foundationguard.json's "owner_only" is NOT here: those are shown in the note instead)."""
    root = cfg["_root"]
    home = norm("~")
    return [norm(KIT), norm(os.path.join(home, ".foundationguard")), norm(os.path.join(home, ".claude/settings.json")),
            norm(os.path.join(root, ".claude/settings.json")), norm(os.path.join(root, ".claude/settings.local.json")),
            norm(os.path.join(root, ".git/hooks")), norm(os.path.join(root, ".git/foundationguard")),
            norm(os.path.join(root, ".git/config")), norm(os.path.join(root, ".git/info")),
            norm(os.path.join(home, ".gitconfig"))]


def guarded(path, cfg, cwd, whole=False):
    """The guarded place this path is, or is inside; with whole (a delete or move), also one it holds."""
    path = HOME_NOW.sub("~", path)
    path = os.path.expanduser(path) if path.startswith("~") else path
    p = norm(path if os.path.isabs(path) or re.match(r"^/[a-zA-Z]/", path) else os.path.join(cwd, path))
    for g in guarded_places(cfg):
        if p == g or p.startswith(g + "/") or whole and g.startswith(p.rstrip("/") + "/"):
            return g
    return None


def written_paths(w, part):
    """Paths a plain shell write would change: redirect targets, and the arguments of rm, mv, cp, sed -i, Set-Content..."""
    out = [m.group(1) for m in re.finditer(r"(?<![0-9&])>>?\s*['\"]?([^\s'\";|&]+)", part)
           if m.group(1) not in ("/dev/null", "nul", "$null", "&1", "&2")]
    n = name(w[0])
    if n in WRITE_VERBS or n == "sed" and any(a.startswith("-i") or a == "--in-place" for a in w[1:]):
        out += [a for a in w[1:] if not a.startswith("-")]
    return out


def drive_or_home(p):
    p = norm(p).rstrip("/") or "/"
    return bool(re.match(r"^([a-z]:|/|/[a-z]|~|" + re.escape(norm("~")) + r")$", p, re.I))


HERE_NOW = re.compile(r"^(\$PWD|\$\{PWD\}|\$\(pwd\)?|`pwd`|\$pwd|%CD%|\(Get-Location\))(?=/|\\\\|$)", re.I)
HOME_NOW = re.compile(r"^(\$HOME|\$\{HOME\}|%USERPROFILE%|\$env:USERPROFILE|\$env:HOME)(?=/|\\\\|$)", re.I)
ERASERS = {"rm", "del", "erase", "unlink", "shred", "rmdir", "rd", "remove-item", "ri"}


def whole_of(a, cwd):
    """The folder a delete argument empties: `*`, `./*`, `dir/*` and `dir/.*` empty their folder; $PWD is here."""
    a = HOME_NOW.sub("~", HERE_NOW.sub(lambda m: cwd.replace("\\", "/"), a.replace("\\", "/")))
    return re.sub(r"(^|/)(\.?\*(\.\*)?|\.\*)$", r"\1", a) or "."


def judge_delete(w, cfg, cwd):
    n = name(w[0])
    flags = "".join(a[1:] for a in w[1:] if re.match(r"^-[A-Za-z]+$", a)).lower()
    recursive = n in ("rm",) and ("r" in flags or "--recursive" in w) or n in ("remove-item", "ri", "rmdir", "rd") and \
        any(a.lower() in ("-recurse", "/s", "-r") for a in w[1:])
    if n in ("format", "format-volume", "diskpart", "mkfs", "clear-disk", "initialize-disk") or n.startswith("mkfs."):
        return "formatting or wiping a drive can't be undone"
    targets = []
    if n == "find":                                   # find . -delete, find . -exec rm {} +: deletes under its start
        if "-delete" in w or any(t in ("-exec", "-execdir", "-ok", "-okdir") and i + 1 < len(w) and
                                 name(w[i + 1]) in ERASERS for i, t in enumerate(w)):
            k = next((i for i, t in enumerate(w[1:], 1) if t.startswith(("-", "(", "!", "\\("))), len(w))
            targets = w[1:k] or ["."]
    elif recursive:
        slash_flags = n in ("rmdir", "rd", "del", "erase")
        targets = [a for a in w[1:] if not (a.startswith("-") or slash_flags and re.match(r"^/[A-Za-z]$", a))]
    git_dir = norm(os.path.join(cfg["_root"], ".git"))
    for a in targets:
        a = whole_of(a, cwd)
        p = norm(a if os.path.isabs(a) or re.match(r"^/[a-zA-Z]?(/|$)", a) else os.path.join(cwd, a))
        if drive_or_home(a) or drive_or_home(p) or p == cfg["_root"] or p == git_dir or p.startswith(git_dir + "/") or \
                cfg["_root"].startswith(p + "/") or p.endswith("/.git") and in_project(os.path.dirname(p), cfg):
            return "deleting the project, its history (.git), a drive or a home folder can't be undone"
    return None


def is_kit(d):
    return os.path.isfile(os.path.join(d, "refuse.py")) and os.path.isfile(os.path.join(d, "gate.py"))


def owner_step(w, cwd):
    if name(w[0]) in READ_ONLY | {"sed", "git"} or "--status" in w:
        return None                                   # setup.py --status only prints the status line
    joined = " ".join(w).replace("\\", "/")
    if any(t == "--owner-yes" or t.startswith("--owner-yes=") for t in w):
        return "the owner's yes is given by the owner in their own terminal, never by a helper"
    kit_step = re.search(r"(fg/|\.foundationguard/)\S*(setup|install|update)\.py\b", joined)
    for t in w[1:]:                                   # cd ~/.foundationguard/kit/fg && python setup.py
        m = re.match(r"^(.*?)(setup|install|update)\.py$", t.replace("\\", "/"))
        if m:
            d = m.group(1) or "."
            kit_step = kit_step or is_kit(norm(d if os.path.isabs(d) or re.match(r"^/[a-zA-Z]/", d) else os.path.join(cwd, d)))
    i = w.index("-m") if "-m" in w else -1
    if 0 < i < len(w) - 1 and re.match(r"^(fg\.)?(setup|install|update)$", w[i + 1]) and \
            (is_kit(norm(cwd)) or w[i + 1].startswith("fg.") and is_kit(norm(os.path.join(cwd, "fg")))):
        kit_step = True
    if kit_step:
        return "installing or updating the kit is the owner's own step, done in their own terminal"
    return None


def running(programs):
    """The listed programs that are running now (Windows: tasklist; elsewhere: ps)."""
    try:
        if os.name == "nt":
            out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True,
                                 timeout=SUB_TIMEOUT).stdout
            have = {line.split('","')[0].strip('"').lower() for line in out.splitlines() if line}
        else:
            out = subprocess.run(["ps", "-A", "-o", "comm="], capture_output=True, text=True, timeout=SUB_TIMEOUT).stdout
            have = {os.path.basename(line.strip()).lower() for line in out.splitlines()}
    except subprocess.TimeoutExpired:
        raise Refused("the list of running programs took too long, so this heavy job was refused to be safe")
    except OSError:
        return []
    return [p for p in programs if p.lower() in have]


def runs(w):
    """The text of a command that runs something: the program and, for an interpreter, its script and arguments.
    A program that only reads or prints gives nothing to match."""
    n = name(w[0])
    if n in READ_ONLY or n in WRITE_VERBS or n == "sed" and not any(a.startswith("-i") for a in w[1:]):
        return ""
    if n in INTERPRETERS - WRAPPERS and any(a in ("-c", "-e") for a in w[1:]):
        return ""                                                    # python -c "...": its words are code text
    keep, skip = [], False
    for t in w:
        if skip or t in (">", ">>", "2>", "1>"):
            skip = t in (">", ">>", "2>", "1>")
            continue
        if not re.match(r"^\d?>>?\S", t):
            keep.append(t)
    if n == "git" and git_args(keep)[0] in ("log", "show", "diff", "grep", "status", "blame", "ls-files", "cat-file",
                                            "rev-parse", "branch"):
        return ""
    return " ".join(keep)


def judge_project(w, cfg):
    text = runs(w)
    if not text:
        return None
    for rule in cfg.get("extra_block") or []:
        if isinstance(rule, dict) and rule.get("pattern") and re.search(rule["pattern"], text):
            return rule.get("why") or "this project's settings refuse it"
    jobs, programs = cfg.get("job_patterns") or [], cfg.get("block_while_running") or []
    if programs and any(re.search(p, text) for p in jobs):
        on = running(programs)
        if on:
            return "%s is running: no heavy jobs (builds, tests, captures) until it's closed" % on[0]
    return None


OPTIONAL = {"history": r"^forced|^a forced|way back|deleting a ref", "github": r"protection, rulesets|settings on GitHub|^publishing"}
SHELL_TOOLS = {"bash", "powershell", "monitor", "shell"}
EDIT_TOOLS = {"edit", "write", "multiedit", "notebookedit"}
STRICT = os.path.join(KIT, "extras", "strict")
FROM_HISTORY = re.compile(r"\bgit\b[^|;&\n]*\b(?:show|cat-file)\b[^|;&\n>]*?(?:>>?\s*|\|\s*tee(?:\s+-a)?\s+)[\"']?([^\s\"';|&]+)")


def judge_command(text, cfg, cwd):
    """The reason this command line is refused, or None. With "strict": true, also every reading of the line the
    strict add-on finds (extras/strict/reader.py)."""
    why = judge_plain(text, cfg, cwd)
    if why or not cfg.get("strict"):
        return why
    if STRICT not in sys.path:
        sys.path.insert(0, STRICT)
    import reader                                  # missing or broken: main() refuses (fails closed)
    for alt in reader.readings(text):
        why = judge_plain(alt, cfg, cwd)
        if why:
            return why + " (read the way the line will run)"
    return None


GUARDED_TEXT = re.compile(r"\.git[/\\]+(hooks|config\b|foundationguard)|(~|\$HOME|\$\{HOME\}|USERPROFILE%?|home\(\)\W*)[/\\'\"\s,]*"
                          r"\.foundationguard|\.foundationguard[/\\]+kit|\.claude[/\\]+settings|\.gitconfig", re.I)
CODE_WRITES = re.compile(r"open\([^),]*,\s*(mode\s*=\s*)?['\"][rbt]*[wax+][rwxabt+]*['\"]|\b(write\w*|copy\w*|move|rename|unlink|remove|"
                         r"rmtree|rmdir|symlink\w*|link|chmod|truncate|Set-Content|Add-Content|Out-File|Copy-Item|"
                         r"Move-Item|Remove-Item|New-Item|appendFile\w*|rm\w*|cp|mv)\b|hookspath|"
                         r"\bos\s*\.\s*replace\b|(?<![.\w])replace\s*\(|\.replace\s*\((?![^()]*,)", re.I)
CODE_RUNNERS = re.compile(r"(^|[\s;&|(/\\\"'])(python3?|py|python\.exe|node|perl|ruby|pwsh|powershell)(\.exe)?[\"']?\s", re.I)


RUNNER_VAR = re.compile(r"\b([A-Za-z_]\w*)=[\"']?[^\s;&|]*?(?:python3?|py|node|perl|ruby|pwsh|powershell)(?:\.exe)?"
                        r"[\"']?(?=[\s;&|]|$)", re.I)


def shell_parts(t):
    """A shell line cut at |, ;, & and new lines that aren't inside quotes."""
    out, cur, q = [], [], None
    for ch in t:
        if q:
            q = None if ch == q else q
        elif ch in "'\"":
            q = ch
        elif ch in "|;&\n":
            out.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    out.append("".join(cur))
    return [x for x in out if x.strip()]


def runs_file(part):
    """A part that runs a script file (python tool.py --rename A=B): its words are arguments, not code (not -c/-e/stdin)."""
    m = CODE_RUNNERS.search(part + " ")
    for w in (x.strip("'\"") for x in (part[m.end():].split() if m else [])):
        if re.fullmatch(r"-(c|e|E|p|r|ec|Command|EncodedCommand|-eval|-print)|-|<<<?|<", w, re.I) or not w.startswith("-"):
            return not w.startswith("-") and w not in ("<", "<<", "<<<") and bool(re.search(r"\.(pyw?|[cm]?js|ts|pl|rb|ps1)$", w, re.I))
    return False


def code_chunks(text, names=()):
    """The code short programs on this line run: the line itself (python -c '...') with here-document bodies taken
    out, the bodies fed to a program, and the code inside bodies a shell reads. A body written to a file is data."""
    names = set(names) | set(RUNNER_VAR.findall(text))
    runs = lambda t: bool(CODE_RUNNERS.search(t + " ")) or any(
        re.search(r"(^|[\s;&|(])[\"']?\$\{?%s\}?[\"']?(\s|$)" % re.escape(n), t) for n in names)
    chunks, lines, i = [], text.split("\n"), 0
    stripped = strip_heredocs(text)
    if runs(stripped):                                # only the parts of the line that run a program, and the values
        keep = [s for s in shell_parts(stripped)       # they read: a grep pattern after a pipe is only words
                if runs(s) and not runs_file(s) or re.match(r"\s*(export\s+)?[A-Za-z_]\w*=", s)]
        chunks.append("\n".join(keep))
    while i < len(lines):
        line = lines[i]
        i += 1
        found = HEREDOC.findall(line)
        for quote, tag in found:
            body = []
            while i < len(lines) and lines[i].strip() != tag:
                body.append(lines[i])
                i += 1
            i += 1
            body = "\n".join(body)
            target = re.search(r">\s*[\"']?([^\s\"';|&<>]+)", line.split("<<")[0] + line.split("<<", 1)[-1][len(tag) + 2:])
            ran = target and runs(stripped) and stripped.count(os.path.basename(target.group(1))) > 1
            if fed_to_shell(line):
                chunks += code_chunks(body, names)
            elif runs(line) or ran:
                chunks.append(body)
            elif not quote:
                for a, b in SUBST.findall(body):
                    chunks += code_chunks(a or b, names)
    return chunks


def writes_guarded(code):
    """True when a write in this code names a guarded place, itself or through a value that holds it
    (p = '.git/hooks/pre-push'; open(p, 'w')). A guarded name in text the program only reads or prints is not a write."""
    lines = [x for line in code.split("\n") for x in line.split(";")]
    held, grew = set(), True
    while grew:                                         # names that hold a guarded place, and names made from them
        grew = False
        for line in lines:
            if GUARDED_TEXT.search(line) or any(re.search(r"\b%s\b" % re.escape(n), line) for n in held):
                for n in re.findall(r"\b([A-Za-z_]\w*)\s*(?:=(?!=)|\bas\b)", line) + \
                        re.findall(r"\bas\s+([A-Za-z_]\w*)", line):
                    if n not in held:
                        held.add(n)
                        grew = True
    for line in lines:
        line = re.sub(r"\.(write|writelines|write_text|write_bytes)\s*\((?:[^()]|\([^()]*\))*\)", r".\1()", line)    # what is written isn't where
        if CODE_WRITES.search(line) and (GUARDED_TEXT.search(line) or
                                         any(re.search(r"\b%s\b" % re.escape(n), line) for n in held)):
            return True
    return False


def judge_code(text):
    """A short program (python -c, node -e, a here-document fed to one) that writes into git's hooks or settings,
    the kit, or the AI tool's settings: the same places a shell write may not touch."""
    for chunk in code_chunks(text):
        chunk = re.sub(r"(['\"])\s*\+\s*(['\"])", "", chunk)          # '.git' + '/hooks/pre-push' is one path
        if writes_guarded(chunk) or re.search(r"core\.hookspath", chunk, re.I) and \
                not re.search(r"--get|--list|--show-origin|\s-l\b", chunk):
            return "a program that writes git's hooks or settings, the kit, or the AI tool's settings changes what " \
                   "only the owner changes"
    return None


def judge_plain(text, cfg, cwd):
    outer = LATER[0]                                  # a line inside a backgrounded one runs later too
    later = LATER[0] = outer or runs_later(text)
    try:
        why = judge_line(text, cfg, cwd)
    finally:
        LATER[0] = outer
    if why and later and "uncommitted work" in why:
        why += " (it runs in the background, so work made after this check could be lost)"
    return why


def judge_line(text, cfg, cwd):
    cwd = cwd_after_cds(text, cwd)
    why = judge_code(text)
    if why:
        return why
    if re.search(r"(^|[\s;&|(])(export\s+|set\s+|\$env:)?GIT_CONFIG[A-Z0-9_]*\s*=", strip_heredocs(text)):
        return "git settings handed in through the environment (GIT_CONFIG...) can switch the upload check off"
    for target in FROM_HISTORY.findall(strip_heredocs(text)):
        if target.lower() in ("/dev/null", "nul", "$null") or "$" in target:
            continue
        p = norm(target if os.path.isabs(target) or re.match(r"^/[a-zA-Z]/", target) else os.path.join(cwd, target))
        if not os.path.isfile(p):                       # a new file (a scratch copy) throws nothing away
            continue
        d = os.path.dirname(p)
        if in_project(d, cfg) and dirty(d, [p]):
            return "writing a file over with its saved version " + LOSE[3:]
    keep = lambda r: None if r and any(re.search(OPTIONAL.get(g, "^$"), r) for g in cfg.get("refuse_off") or ()) else r
    for w, part in commands(text):
        n = name(w[0])
        why = owner_step(w, cwd)
        if not why and n in ("git", "git.exe"):
            why = judge_git(w, target_dir(w, cwd), cfg)
        elif not why and n in ("gh", "gh.exe"):
            why = judge_gh(w)
        why = keep(why) or keep(judge_other(w)) or judge_delete(w, cfg, cwd) or judge_project(w, cfg)
        if not why:
            whole = n in ("rm", "del", "erase", "rmdir", "rd", "mv", "move", "remove-item", "ri", "move-item")
            for p in written_paths(w, part):
                g = guarded(p, cfg, cwd, whole)
                if g:
                    why = "%s is the kit's or the AI tool's own; only the owner changes it" % g
                    break
        if why:
            return why
    return None


def judge(data, cfg):
    tool = (data.get("tool_name") or "").lower()
    ti = data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    if tool in SHELL_TOOLS or (not tool and ti.get("command")):
        return judge_command(ti.get("command") or "", cfg, cwd)
    if tool in EDIT_TOOLS:
        path = ti.get("file_path") or ti.get("notebook_path") or ti.get("path") or ""
        g = guarded(path, cfg, cwd) if path else None
        return ("%s is the kit's or the AI tool's own; only the owner changes it" % g) if g else None
    return None


def load_cfg(root):
    cfg = {}
    p = os.path.join(root or "", "foundationguard.json")
    if root and os.path.exists(p):
        with open(p, encoding="utf-8-sig") as f:
            cfg = json.load(f)
    cfg["_root"] = norm(root) if root else None
    return cfg


def refuse(reason):
    msg = LABEL + "refused: " + reason + "."
    sys.stderr.write(msg + "\n")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": msg}}))
    return 2


def main(argv):
    try:
        if argv[:1] == ["--check"]:
            data = {"tool_name": "Bash", "tool_input": {"command": " ".join(argv[1:])}, "cwd": os.getcwd()}
        else:
            raw = sys.stdin.read()
            data = json.loads(raw) if raw.strip() else {}
        root = project_root(data)
        cfg = load_cfg(root)
        if not cfg["_root"]:
            cfg["_root"] = norm(data.get("cwd") or os.getcwd())
        why = judge(data, cfg)
    except Refused as e:
        return refuse(str(e))
    except Exception as e:                       # a broken guard refuses: a hook that dies reads as "go ahead"
        return refuse("the refuse list itself failed (%s: %s in %s), so this was refused to be safe; the owner fixes "
                      "the cause" % (type(e).__name__, str(e)[:160], HERE))
    if why:
        return refuse(why)
    if argv[:1] == ["--check"]:
        print("allowed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
