"""FoundationGuard lean, strict add-on: reads a command line the way it will run.

The core refuse list reads the plain spellings, which is what frontier models type. A weaker model, or another AI tool,
is more likely to try a refused step again in another spelling, or to run git from a small program. With "strict":
true in foundationguard.json, the refuse list also judges every reading this file finds:

  - values set on the same line and used later: NAME=..., export, read NAME <<< "...", printf -v NAME, declare -n,
    x=$(echo ...), set -- words, a function's or alias's body with its words filled in;
  - $(echo ...), $(printf ...) and backquotes as words, bash's $'...' quotes, source <(echo ...), bash < <(echo ...);
  - cmd's set NAME=... with %NAME%, and start "" ...;
  - ${IFS} for a space, echo WORDS | xargs CMD, the line inside bash -c '...' or eval '...' read the same ways again,
    and a script written on the same line (a here-document or printf ... > file) that the line then runs;
  - PowerShell's $x = "...", Invoke-Expression / iex, script blocks (Invoke-Command, . { }, & { }), Start-Process;
  - the strings inside a short program (python -c, node -e, perl -e, ruby -e): quoted words, argument lists
    such as ['git', 'reset', '--hard'], and backquotes, also inside escaped quotes.

Each reading is judged by the same refuse list. A reading can be a false stop (a program that only prints the words
"git reset --hard"); that is the price of strict, which is why it is an add-on. It is not a sandbox either.
"""
import re, shlex

QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\'')
LIST = re.compile(r'[\[(]\s*((?:(?:"[^"]*"|\'[^\']*\')\s*,\s*)+(?:"[^"]*"|\'[^\']*\'))\s*,?\s*[\])]')
INTERP = re.compile(r'\b(python3?|py|python\.exe|node|perl|ruby)(\.exe)?["\']?\s+(?:-\S+\s+)*?-[ceE]\s+(.+)$', re.S)
ECHO_SUB = re.compile(r'\$\(\s*(?:echo|printf)\s+(?:-[a-z]+\s+)?(["\']?)(.*?)\1\s*\)|`\s*(?:echo|printf)\s+(["\']?)(.*?)\3\s*`')
PROC_SUB = re.compile(r'(?:\bsource|^\.|[;&|]\s*\.|\b(?:bash|sh|zsh)\s*<)\s*<\(\s*(?:echo|printf)\s+(["\']?)(.*?)\1\s*\)')
ANSI_C = re.compile(r"\$'((?:[^'\\]|\\.)*)'")
ASSIGN = re.compile(r'(?:^|[;&|\s])(?:export\s+|local\s+|declare\s+(?:-\w+\s+)?|readonly\s+)?([A-Za-z_]\w*)=('
                    r'"(?:[^"\\]|\\.)*"|\'[^\']*\'|\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`|[^\s;&|]*)')
PS_ASSIGN = re.compile(r'\$([A-Za-z_]\w*)\s*=\s*("(?:[^"`]|`.)*"|\'[^\']*\'|@?\([^)]*\)|[^\s;]+)')
READ = re.compile(r'\bread\s+(?:-r\s+)?([A-Za-z_][\w ]*?)\s*<<<\s*("(?:[^"\\]|\\.)*"|\'[^\']*\'|\S+)')
PRINTF_V = re.compile(r'\bprintf\s+-v\s+([A-Za-z_]\w*)\s+("(?:[^"\\]|\\.)*"|\'[^\']*\'|\S+)((?:\s+(?:"[^"]*"|\'[^\']*\'|[^\s;&|]+))*)')
DECL_N = re.compile(r'\bdeclare\s+-n\s+([A-Za-z_]\w*)=([A-Za-z_]\w*)')
SET_ARGS = re.compile(r'\bset\s+--\s+([^;&|\n]*)')
FUNC = re.compile(r'(?:\bfunction\s+([\w.-]+)\s*(?:\(\s*\))?|([\w.-]+)\s*\(\s*\))\s*\{(.*?)\}', re.S)
ALIAS = re.compile(r'\balias\s+([\w.-]+)=("[^"]*"|\'[^\']*\'|\S+)')
CMD_SET = re.compile(r'\bset\s+"?([A-Za-z_]\w*)=([^"&|\n]*)"?', re.I)
PS_RUN = re.compile(r'(?:Invoke-Expression|\biex)\s+("(?:[^"`]|`.)*"|\'[^\']*\'|\$\w+)', re.I)
PS_BLOCK = re.compile(r'(?:Invoke-Command\s+(?:-ScriptBlock\s+)?|(?:^|[\s;"\'])[.&]\s*)\{(.*?)\}', re.I | re.S)
START_PROC = re.compile(r'Start-Process\s+(?:-FilePath\s+)?["\']?(\w[\w.-]*)["\']?\s+(?:-ArgumentList\s+)?(.+?)(?:\s+-\w+\b.*)?$',
                        re.I | re.M)
XARGS = re.compile(r'\b(?:echo|printf)\s+(["\']?)([^|;&\n]*?)\1\s*\|\s*xargs\s+(?:-\S+\s+)*([^|;&\n]+)')
WRAPPED = re.compile(r'\b(?:bash|sh|zsh|dash|eval)\s+(?:-\w*c\s+)?(\'[^\']*\'|"(?:[^"\\]|\\.)*")')
RUNS_FILE = re.compile(r'\b(?:bash|sh|zsh|dash|source|python3?|py|node|perl)\s+(?:-\S+\s+)*\S+\.(?:sh|bash|py|js|pl)\b|'
                       r'(?:^|[;&|]\s*)\.\s+\S+\.sh\b')
WRITTEN = re.compile(r'\b(?:printf|echo)\s+(?:-\w+\s+)*(?:\'%s\\n\'\s+)?(\'[^\']*\'|"(?:[^"\\]|\\.)*")\s*>>?')
BASH_ARGS = re.compile(r'\b(?:bash|sh|zsh)\s+-c\s+("[^"]*"|\'[^\']*\')\s+([^;&|\n]+)')
WORD = re.compile(r'"[^"]*"|\'[^\']*\'|[^\s,]+')


def unquote(v):
    v = (v or "").strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def ansi_c(s):
    """bash's $'...' quotes: \\xHH, \\NNN, \\n and \\t decoded."""
    def one(m):
        t = m.group(1)
        t = re.sub(r"\\x([0-9a-fA-F]{1,2})", lambda k: chr(int(k.group(1), 16)), t)
        t = re.sub(r"\\([0-7]{1,3})", lambda k: chr(int(k.group(1), 8)), t)
        return t.replace("\\n", "\n").replace("\\t", " ").replace("\\'", "'")
    return ANSI_C.sub(one, s)


def values(text):
    """NAME -> value for every value set on the line, in the shell's and PowerShell's and cmd's ways."""
    v = {}
    for name, val in ASSIGN.findall(text):
        val = unquote(val)
        m = re.match(r"^\$\(\s*(?:echo|printf)\s+(.*)\)$|^`\s*(?:echo|printf)\s+(.*)`$", val, re.S)
        if m:
            val = unquote(m.group(1) or m.group(2))
        v[name] = val
    for name, val in PS_ASSIGN.findall(text):
        v.setdefault(name, unquote(val))
    for names, val in READ.findall(text):
        names, words = names.split(), unquote(val).split()
        for i, n in enumerate(names):
            v[n] = " ".join(words[i:]) if i == len(names) - 1 else (words[i] if i < len(words) else "")
    for name, fmt, args in PRINTF_V.findall(text):
        parts = [unquote(a) for a in WORD.findall(args)]
        out = unquote(fmt)
        for a in parts:
            out = out.replace("%s", a, 1)
        v[name] = out
    for ref, target in DECL_N.findall(text):
        v[ref] = v.get(target, "")
    for name, val in CMD_SET.findall(text):
        v[name] = val.strip()
    for _ in range(3):                                   # b="$a push" after a=git
        v = {k: fill(x, {j: y for j, y in v.items() if j != k}) for k, x in v.items()}
    return v


def fill(text, v, args=None):
    """$NAME, ${NAME}, %NAME% and the positional words filled in."""
    out = text
    if args is not None:
        out = re.sub(r'"?\$[@*]"?', lambda m: " ".join(args), out)
        out = re.sub(r"\$\{?([1-9])\}?", lambda m: args[int(m.group(1)) - 1] if int(m.group(1)) <= len(args) else "", out)
    for n in sorted(v, key=len, reverse=True):
        out = re.sub(r"\$\{%s\}|\$%s\b" % (n, n), lambda m: v[n], out)
        out = re.sub(r"%%%s%%" % n, lambda m: v[n], out, flags=re.I)
    return out


def program_strings(code):
    """The commands a short program would run: its argument lists joined, its quoted strings, its backquotes."""
    found, seen, todo = [], set(), [code]
    while todo and len(found) < 200:                     # exec("...\"git ...\"...") nests quotes: read each string again
        level = todo.pop()
        for m in LIST.finditer(level):
            found.append(" ".join(unquote(x) for x in re.findall(r'"[^"]*"|\'[^\']*\'', m.group(1))))
        inner = [m.group(1) if m.group(1) is not None else m.group(2) for m in QUOTED.finditer(level)]
        inner += re.findall(r"`([^`]*)`", level)
        for raw in inner:
            for x in {raw, raw.replace('\\\\', '\\').replace('\\"', '"').replace("\\'", "'")}:
                found.append(x)
                if len(x) < len(level):
                    todo.append(x)
    out = []
    for s in found:
        s = s.strip()
        if s and s not in seen and re.search(r"\b(git|gh|rm|del|rd|rmdir|Remove-Item|format|find|mv|cp|sed|truncate|chmod|tee)\b",
                                             s.replace("'", "").replace('"', "")):
            seen.add(s)
            out.append(s)
    return out


HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?([^\n]*)\n(.*?)\n\1\b", re.S)
TARGET = re.compile(r">>?\s*['\"]?([^\s'\";&|<>]+)")


def _base(path):
    return re.split(r"[\\/]", path.strip("'\""))[-1].lower()


def _target(redirect):
    """The file a line's text is written to (cat > FILE, tee FILE), or None when it isn't written to a file."""
    m = TARGET.search(redirect) or re.search(r"\btee\s+(?:-a\s+)?['\"]?([^\s'\";&|<>]+)", redirect)
    return m.group(1) if m else None


def readings(text, depth=0):
    """Other ways to read this line, each a command line for the refuse list to judge."""
    out = []
    t = ansi_c(text)
    t = re.sub(r"\$\{IFS\}|\$IFS\b", " ", t)                       # git${IFS}reset${IFS}--hard
    if depth < 3:
        for m in WRAPPED.finditer(t):                         # bash -c 'G=git; $G push -f': read inside too
            inner = unquote(m.group(1))
            out += [inner] + readings(inner, depth + 1)
    if RUNS_FILE.search(t):                                   # a script written on this line and run: read what it says
        run = {_base(f) for m in RUNS_FILE.finditer(t) for f in re.findall(r"\S+\.(?:sh|bash|py|js|pl)\b", m.group(0))}
        for m in HEREDOC.finditer(t):                         # only a body written to the file that is run (a note
            target = _target(t[t.rfind("\n", 0, m.start()) + 1:m.start()] + " " + m.group(2))  # appended to
            if target is None or _base(target) in run:        # a .md file holds only words)
                out.append(m.group(3))
        for m in WRITTEN.finditer(t):
            target = _target(t[m.end() - 2:t.find("\n", m.end()) if "\n" in t[m.end():] else len(t)])
            if target is None or _base(target) in run:
                out.append(unquote(m.group(1)).replace("\\n", "\n"))
    for m in XARGS.finditer(t):                               # echo --hard | xargs git reset
        out.append(m.group(3).strip() + " " + m.group(2))
    if t != text:
        out.append(t)
    t2 = ECHO_SUB.sub(lambda m: (m.group(2) if m.group(2) is not None else m.group(4)) or "", t)
    if t2 != t:
        out.append(t2)
    out += [m.group(2) for m in PROC_SUB.finditer(t)]
    v = values(t)
    if v:
        filled = fill(t2, v)
        if filled != t2:
            out.append(filled)
    m = SET_ARGS.search(t)
    if m:
        out.append(fill(t2, v, [unquote(x) for x in WORD.findall(m.group(1))]))
    for fm in FUNC.finditer(t):
        fname, body = fm.group(1) or fm.group(2), fm.group(3)
        for call in re.finditer(r"(?:^|[;&|]\s*)%s\b([^;&|\n]*)" % re.escape(fname), t[fm.end():]):
            out.append(fill(body, v, [unquote(x) for x in WORD.findall(call.group(1))]))
    for name, val in ALIAS.findall(t):
        for call in re.finditer(r"(?:^|[;&|]\s*)%s\b([^;&|\n]*)" % re.escape(name), t):
            out.append(unquote(val) + call.group(1))
    for m in PS_RUN.finditer(t.replace('\\"', '"')):
        out.append(fill(unquote(m.group(1)), v))
    for body, rest in BASH_ARGS.findall(t):
        words = [unquote(x) for x in WORD.findall(rest)]
        out.append(fill(unquote(body), v, words[1:]))           # bash -c 'git "$@"' x push --force
    out += [fill(b, v) for b in PS_BLOCK.findall(t)]
    for prog, args in START_PROC.findall(t):
        out.append(prog + " " + " ".join(unquote(a) for a in WORD.findall(args)))
    out.append(re.sub(r'\bstart\s+""\s+', "", t, flags=re.I))
    for m in INTERP.finditer(t):
        out += program_strings(m.group(3))
        try:
            out += program_strings(shlex.split(m.group(3))[0])     # the code as the shell hands it over
        except (ValueError, IndexError):
            pass
    seen, uniq = {text}, []
    for o in out:
        o = (o or "").strip()
        if o and o not in seen:
            seen.add(o)
            uniq.append(o)
    return uniq
