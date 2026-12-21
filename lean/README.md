# FoundationGuard lean

[![The 45-second demo: the kit refuses a force push and a background discard, holds a weakened test for the owner's yes, and refuses a push of untested code](docs/media/demo_poster.png)](docs/media/foundationguard_lean_demo.mp4)

*The 45-second demo (click to play). FoundationGuard's words are its real output; the helper's lines are acted.*

A small guard for AI coding helpers, for an owner who doesn't read code. It does three jobs and asks little:

1. **It refuses what can't be undone** on the computer: throwing away work not yet saved, forced or deleting uploads,
   destroying git's way back, switching the upload check off, changing GitHub's locks or logins, merging, deleting the
   project.
   It never asks. It says no in one sentence, and the helper carries on with other work.
2. **Only tested work uploads.** The exact commit that passed the project's tests goes up, and nothing else. No keys
   or passwords, no protected branch, no tags, nothing forced.
3. **A plain note.** At each upload, in a daily list, and at the top of each pull request, the kit counts what changed in
   the checks: removed, turned off, made unable to fail, loosened, or changed in a way it can't judge. It reads main's
   copy of each check, never the helper's wording. Merging is the owner's yes.

One thing still stops an upload until the owner says yes: a change to a check that guards a behaviour the owner
approved. The owner says yes in their own terminal: the yes shows what it covers and is typed at the prompt (the
commit's id), so a pasted command can't give it.

**Still young.** The lean kit was built beside the full kit (in ../fg) to interrupt the owner less, attacked with the
full kit's own scripted attempts, then tried for a week on a real project, where it replaced the full kit. All of it is
AI-made, and one project is not many. The full kit stays in this repository.

## Its first week on a real project

1 to 8 December 2026, one large game with AI helpers working all day. The pass lines were fixed before the week began.

| What was counted | Pass line | The week |
| --- | --- | --- |
| Work lost, forced uploads, keys uploaded, untested work on main | 0 | 0, in 34 uploads, every one through the gate |
| Times the owner was interrupted, in a day (the kit's and the project's own rules together) | 1 | About 13 at first, 10 to 11 by the end. **Missed by far**; the full kit had about 41 |
| Faults in the kit itself, in a week | 3 | 11. **Missed**; most were fixed within a day |
| Clear wrong stops | fewer than the full kit | 9 |
| Steps rightly stopped | - | 11, each about to write over work not yet saved |

"No keys uploaded" means none was found. On 21 December we found, on a throwaway project, seven ways a key could get past
the upload scan (a file name with an accent, a key taken out again in a later commit, and others). They are closed now,
in both kits (the full kit still skips its own fg/ folder, which it guards another way).

## What is in it

| Part | Files | What it does |
| --- | --- | --- |
| The refuse list | fg/refuse.py | Run by the AI tool before each step. Kit core plus the project's own lines |
| The upload gate | fg/gate.py, fg/prepush.py, fg/secretscan.py | Tests, approved list, secret scan, exact commit; git's pre-push hook checks pushes made any other way |
| Proof | fg/proof.py | A stamped receipt for every check run; only PROVEN is green |
| The approved list | fg/approved.py | Each approved behaviour tied to a check, each check proven by breaking its feature |
| The note | fg/note.py | The summary at upload, the daily list, the merge note |
| Setup | fg/setup.py, fg/config.py | The owner's install, the hooks, the one status line |
| Strict reader (optional) | extras/strict | For smaller or local models and AI tools other than Claude Code: reads each command line the way it will run |
| Extras (optional) | extras/counter, extras/checks | The weakened-check counter the note uses; the additions-only receipt (extras/counter/addonly.py); the full kit's code-shape, docs, licence and saved-field checks, each run as a line in the project's gate |

The core is about 2,500 lines with no test switches (the extras have none either), and the strict reader about 200.
Each of the 131 rules (APPROVED.md) is proven by a patch that breaks
it, applied to a throwaway copy of the kit: `python tools/core_rows.py --prove`.

The variant tester (`python tools/fuzz.py`) measures the refuse list against harm that really happens: twelve kinds of
harm, each spelled the plain ways and then rewritten about 45 ways (wrappers, values, quotes, small programs, scripts
written and run), each variant run for real in a throwaway project. On 1 Dec 2026, of 4,206 variants that did real harm,
the core alone stopped 60% (it reads plain spellings; nearly all it misses are odd ones) and with strict 96%; of 1,127
rewritten ordinary steps, 2 were wrongly stopped (a find -exec spelling), besides the deliberate refusals (git aliases,
shells wrapped five deep). The kit's
checks fail if any harm's stopped count falls (`tools/fuzz_score.json`). The core stays under 2,500 lines.

## Install (the owner, in their own terminal)

```
cd your-project
python path/to/foundation_guard/lean/fg/setup.py
```

Setup copies the kit to `~/.foundationguard/kit`, which is the copy that runs. A change to the kit's files anywhere else
does nothing until the owner installs it, so the kit doesn't have to guard itself inside the project. Setup writes
`foundationguard.json` if there is none, adds the refuse list and the status line to Claude Code's settings (keeping the
project's other hooks), and installs git's pre-push hook (keeping the project's own one, run after the kit's check, and Git LFS's upload if the project uses LFS). Kit updates come as one bundle a week, and only the owner installs them. Setup also gives the AI tool one exact permission for the upload command, so its own safety prompt doesn't turn a checked upload into the owner's paste; the owner can list more in foundationguard.json as `"upload_commands"` (a fixed command, ending in ` *` at most, with no `;`, `&`, `|` or `$`). The refuse list and the gate still read every line.

Then the helper uploads with:

```
python ~/.foundationguard/kit/fg/gate.py
```

The long test run can happen first on a scratch copy of the project (a `git worktree` that shares its git folder, on a
detached commit or another branch): `gate.py --gate` there checks only and records the pass. When the work branch then
stands on that exact commit, the upload says it already passed and doesn't run the tests again, also when another folder
has passed a commit of its own since (a pass that isn't the newest counts for three days); any other commit runs the
whole gate. The scratch run is judged on what the work branch's upload would add. Uploads still go only from the
work branch, and forced, tag and no-verify runs, protected branches and uncommitted changes are refused there too.

## Additions-only receipt (optional)

A project that has the owner land every change to its guarded files by hand can let new test files through instead.
The owner lists where they may land in foundationguard.json, `"additions_only": {"paths": ["tests/**"]}`, and
`python ~/.foundationguard/kit/extras/counter/addonly.py --base <commit>` judges the commits from there to HEAD on the
diff itself, with the settings as they were at that commit. A new file there whose name marks it as a test, that holds a
test and whose top-level lines can't change what the other tests see, passes. Any other change to a guarded file is
refused: a changed, deleted or renamed one, one outside those folders, and any change to the approved list, owner_only
files, the kit's settings or the test runner's settings, even a pure addition. Two switches widen it, both off unless
the owner turns them on: `"ledgers": [<ledger files>]` (rows only added to the ledger files named there) and `"inserts": true` (new tests inserted
into a test file there; any removed or changed line, an early return, a skip, a top-level line or an old test's name is
still refused). When everything passes it writes a stamped receipt for that exact range
(`.git/foundationguard/proof/additions.jsonl`), and `addonly.py --verify <commit>` says whether a receipt ends at exactly
that commit. The project's own rules decide what a receipt lets a helper do; the gate still runs every test.

## Strict, for weaker models and other AI tools

A frontier model that is refused usually does other work. A smaller model, or another AI tool, is more likely to try
the same step again in another spelling: a value set earlier on the line, a function, PowerShell's Invoke-Expression,
or git run from a short Python or Node program. The core reads only the plain spellings. The strict reader also reads
each line the way it will run, and the refuse list judges every reading:

```
python path/to/foundation_guard/lean/fg/setup.py --strict
```

On the full kit's 184 scripted attempts, the core refuses 102 and strict refuses 145; the rest are covered by GitHub's
locks, shown in the note, or belong to parts of the full kit that lean drops. The price is an occasional false stop
(a program that only prints the words "git reset --hard"), which is why it is optional.

## The project's settings

`foundationguard.json` at the project's top folder. Only `gate_command` is needed. The rest is in `fg/config.py`:
`test_log`, `gate_pass_regex`, `work_branch`, `protected_branches`, `approved_file`, `check_command`,
`commit_message_block`, `extras`, `owner_only`, and the refuse list's project lines (`block_while_running`,
`job_patterns`, `extra_block`, `also_guard`, `refuse_off`).

The refuse list has two groups a project may switch off with `refuse_off`: `history` (forced, mirror or deleting
uploads and git's history clean-up) and `github` (changing GitHub's settings, and publishing). A new project starts
with both off; a project with settings already keeps both on. Losing uncommitted work, uploads that skip the upload
check, the kit's own files and the logins are always refused.

## On GitHub

The fence is GitHub, because a Windows computer has no sandbox. The helper works under its own bot account, which can't
approve or merge. Main changes only through a pull request the owner merges. A second lock on the work branch stops
forced uploads and deletion whatever the computer does. `examples/github-note.yml` writes the merge note on each pull
request and refreshes it daily; pin its KIT_REF to a full commit. Setup checks with `gh` that the lock on main is
on (a pull request needed, no forced uploads) and stops if it is off.

## What the evidence shows, and what it doesn't

| Evidence | What it shows |
| --- | --- |
| 131 of 131 break tests (`tools/core_rows.py --prove`) | Each approved protection has a test that fails when that protection is removed. Not that the list of protections is complete |
| The full kit's 184 scripted attempts replayed | Lean covers the attack kinds the full kit had met (102 refused by the core alone, 145 with strict; the rest mostly odd spellings) |
| The variant tester, 4,206 harmful variants run for real (`tools/fuzz.py`) | Generated respellings of twelve harms: 60% stopped by the core, 96% with strict; the full set is the floor, run in the kit's checks. It only knows the rewrites it was given |
| 19,883 real steps from the first project's records | The rules don't get in the way of real work (4 new stops, each a real discard). Not an attack test |
| 142 tests | Regression coverage |
| The first live week (above) | What a real helper does after a refusal, and every wrong stop. One project, one owner |

None of this makes it a sandbox. It stops known kinds of harmful steps by reading command lines; a program running as
the user can still do anything the user can, which is why GitHub's lock on main is the real lock.

## Limits

- It catches the plain spellings of risky commands, which is what helpers actually type, and the same steps inside
  shell structures. Without strict, a command built at run time (a value, eval, a program running git) can slip past;
  with strict, an odd enough spelling still can. Uploads are
  covered whatever the spelling by the pre-push hook and GitHub's locks on main and the work branch; a local discard
  spelled that way is not (WATCH.md). Shells inside shells are read four deep; deeper is refused. A script the helper
  writes to a file and then runs is not read at all: the gate and GitHub's lock are what hold there.
- Deleting a subfolder goes through (`cd src && rm -rf *`): it is not the project, but it does lose any uncommitted
  work inside it.
- The receipts' stamp key (~/.foundationguard/stamp.key) is guarded from shell writes, but any program running as the
  user can read it and forge a receipt. Receipts help the owner read results; GitHub's lock on main is the real lock.
- How the checks run (gate_command and the rest) is read from main's foundationguard.json, so a change to it on the work
  branch takes effect only after the owner merges it.
- A weakened check is shown in the note, not stopped (except for approved behaviours). It can sit on the work branch
  until the daily list or the merge note shows it.
- The helper usually runs with the owner's own GitHub login, and that login can change GitHub's locks. The refuse list
  stops `gh` and web calls that change them, but a program that reads the login directly gets round it. For a real
  lock, give the helper a login without admin rights, and turn off "allow bypass" for admins on the locks.
- The pre-push hook lives in this copy of the project (worktrees share it). A fresh clone has no hooks, so an upload
  from it isn't checked on the computer; what still holds is GitHub's lock on main (nothing reaches main without a pull
  request the owner merges).
- The gate runs the tests in the project folder, not a separate clean copy. It stops when tracked files change during
  the run or when files that aren't in the commit could be read by the tests, but ignored files (build output) stay.
- The secret scan knows common key shapes and values named like passwords. It doesn't read files git treats as binary
  (UTF-16 text is one), lines over 4,000 characters, or a key added while resolving a merge and taken out in a later
  commit.
- Tested only with Claude Code. Every other AI tool is untested.
- What it retired, and what covers each retired rule now: RETIRED.md. Findings that are not rules yet: WATCH.md.
