# Watch list

Findings that are not rules. A new finding goes here first, and becomes a rule only if it happens again. The exception is harm that can't be undone: once is enough (the brake on new rules in the lean plan). Each line says what was seen, where and when, and what would make it a rule.

## Odd spellings of a local discard (from the full kit's command reader)

The refuse list catches the plain spellings. These odd ones were rules in the full kit; none was seen from a helper on the game project's records (11 to 30 Nov 2026). Becomes a rule if a helper is seen using one.

| From | What | Seen |
|---|---|---|
| F025 | Here-strings, text piped into a shell, computed command names, perl argument lists and git prune are read and blocked | Second fresh-round misses (9 Nov) |
| F220 | A `git show` or `git cat-file` (without `--filters`) whose output lands on a file kept in Git LFS (> FILE, >> FILE, piped to tee FILE, also inside bash -c) is blocked, an | The build thread, 12 Nov 16:29 UTC (section 15's advice, git show HEAD:path > pa |
| F222 | A command built on the same line is read as it will run: a value set earlier on the line (`x="git push --force"; eval $x`, `c=push; git $c --force`, `b="$a push"`) and th | Two outside reviews, 12 Nov (review 2: four ways round the force-push block, all |
| F223 | In a short program that runs commands (`python -c`, `node -e` and the like), any `git` or `gh` text counts, also inside escaped quotes or a string the program hands to `e | Outside review 2, 12 Nov (reproduced) |
| F229 | A command inside braces or after a shell word is read as a command: a function's body (`f(){ git push --force; }; f`, `function f { ...; }`), a `{ ...; }` group, and what | Outside review 3 (Grok, 12 Nov: the function form and `bash -c` or `eval` around |
| F230 | The words handed to a function defined on the line, or set with `set --`, are written in where `"$@"`, `$*` or `$1` stand: `set -- git push --force; "$@"`, `f() { git "$@ | Outside review 3 (Grok, 12 Nov: `set --` with `"$@"` went through; reproduced, w |
| F231 | More ways to set a value from words on the same line are read: bash's `$'...'` quotes (`$'\x67it' push --force`), `read NAME <<< "words"`, `printf -v NAME`, `declare -n`, | Outside review 3 (Grok, 12 Nov: asked for other ways to build a command from wor |
| F232 | PowerShell's and cmd's ways to run words are read: `Invoke-Expression` and `iex`, a value set with `$x = "..."`, a script block given to a command (`Invoke-Command -Scrip | Outside review 3 (Grok, 12 Nov: `$x="git push --force"; Invoke-Expression $x` an |

## New, from building lean (1 Dec 2026)

| What | Why it is watched | Becomes a rule if |
|---|---|---|
| A global `core.hooksPath` or another git setting written some way other than `git config` or a plain shell write | The pre-push hook could be switched off. The gate runs the checks itself, and GitHub's lock holds main, so the loss is a check skipped on the work branch | It is seen once on a helper's command (it can stop checks unseen) |
| Python start-up files outside the project (sitecustomize.py, .pth files) changing what the gate runs | Was a full-kit rule (F303); never fired | Seen once |
| The bot account's own `gh auth setup-git` | Lean refuses every `gh auth` login change, so the owner runs it; on the game's PC it was needed once (15 Nov) | The owner finds it costs more than one step a month |
| A false hold on the approved-list stop (a change that only adds to an approved behaviour's test) | The full kit held one on 15 Nov; lean's stop uses the counter's own judgement | It happens twice in the live week |
| A heavy job started by a script whose name is not in job_patterns (safe_push.sh runs the tests inside) | The project's job_patterns decide; the refuse list matches only what the command line runs | The game is slowed by one |
| Words in a python -c or node -e program that run git discards | Odd spelling (see F223 above) | Seen from a helper |
