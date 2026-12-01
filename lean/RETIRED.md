# Retired rules

Every rule of the full kit that the lean kit does not carry, one line each: what it guarded and what covers that now. Where nothing covers it, the line says so; the costs are in the plan's "What we give up". The full kit stays on the main branch, and going back is one install.

Fire counts are by group, from one game project's records (11 to 30 Nov 2026), because the records name the kind of event, not the rule.

## Most of the command reader (odd spellings, the kit guarding its own files by reading commands) (68 rules)

Fired: on the same project: 35 wrong refusals (words in text, reads, scratch copies), 61 time-outs that refused work. Covered now by: the refuse list's plain spellings; uploads are checked whatever the spelling; the kit runs from an installed copy, so it no longer guards its own files in the project.

| Rule | What it guarded | Covered now by |
|---|---|---|
| F010 | Guard files (approvals, sign-offs, checks, hooks, the kit) need the owner's OK to change | LOCK / counter words |
| F035 | Rewriting a size or rule record, or allowing a dependency, asks the owner in the agent permission prompt | your files changed (records); depfacts in the merge note |
| F054 | Guard paths that start with a dot (.git/hooks, .claude, .github) are locked | LOCK (path matching kept for the counter) |
| F055 | The owner's OK prompt says plainly when a guard-file change looks weaker, with the rule of thumb | counter's fixed words replace box wording |
| F098 | Reading a guard file while copying or discarding output (2>&1, >/dev/null), or committing with an author line, doesn't ask the owner; real writes to g | no guard-file asks in lean |
| F099 | A command that writes an ordinary file by redirect (or a here-document fed to cat) doesn't ask the owner just because it also names a guard file; a re | no guard-file asks in lean |
| F100 | A write and a guard-file name only count together inside the same part of a command (a here-document stays with its line); a cd moves the names after  | no guard-file asks in lean |
| F124 | A helper switching several features at once asks the owner and says it can make checks weaker; just looking at the screen asks nothing | LOCK (settings changed) |
| F142 | The owner says yes in the AI tool's own permission box, with no command to type | no boxes |
| F179 | Applying the allow-list asks the owner first (it changes the AI tool's own settings) | no boxes |
| F198 | A command that only reads or lists a guard file (cat, head, tail, ls, wc, grep, rg, diff, git status, diff, log, show, blame; PowerShell's Get-Content | no guard-file asks in lean |
| F199 | Two writes the guard missed now ask: a guarded folder deleted or written by its bare name (rm -rf tests), and git's --output into a guard file (git di | REMOVED |
| F201 | Running a guard script never asks; only changing it does. A shell variable that the line's own loop (for NAME in WORDS) or set -- gives plain words is | no guard-file asks in lean |
| F202 | A write to $1, $2 ... or to "$@" or $* counts as a write through a variable: set -- APPROVED.md; rm $1 and rm "$@" ask | no guard-file asks in lean |
| F205 | A path inside another copy of a project is judged by that copy's own foundationguard.json (its guard_paths and test_files), or by this one's when it i | no guard-file asks in lean |
| F212 | A short Python program in a command (python -c, python - <<'EOF') is judged by the files it really writes, read with Python's own parser and never run | no guard-file asks in lean |
| F213 | A short Python program in a command that the kit can't follow counts as a write: os.remove, os.rename, os.replace, shutil, Path.unlink and the like on | no guard-file asks in lean |
| F214 | A test that isn't committed yet (not in the last commit) moves, is renamed or is deleted by the shell without asking (mv, rm, with -f or -v only). A f | no guard-file asks in lean |
| F215 | A test that isn't committed yet is judged as a new file whenever an editing tool changes it (Edit, MultiEdit, Write): it may be loosened, cut or renam | no guard-file asks in lean |
| F218 | With the asks gathered, every AI session's first line says so: changes to tests and the owner's guard files go through and are logged, the upload wait | no gathered asks |
| F219 | The owner's yes box opens only for a real `fg/ownerok.py --give`, and only when something waits for the yes. A doc written with cat or tee from a here | no owner's-yes box |
| F221 | `git cat-file --filters REV:PATH > FILE` into a guarded test's place is judged by the text it puts there, as `git show` is under F214: new tests add f | no guard-file asks in lean |
| F234 | A write to a guard file through a folder named by a variable asks: `$PWD`, `$CLAUDE_PROJECT_DIR`, `$HOME`, `~` and PowerShell's `$env:` forms are writ | no guard-file asks in lean |
| F235 | A patch that changes a guard file asks: `git apply`, `git am` and `patch` are read for the files the patch names (from a file, `-i`, `< FILE` or a her | no guard-file asks in lean |
| F236 | The owner's yes box opens however the yes is asked for: `fg/ownerok.py` run with words the kit can't see (`$(...)`, a variable, a backtick, `xargs`, ` | no owner's-yes box |
| F240 | A `cd` to a full path after a `cd` into a folder named by a variable is followed, and a relative one still counts as somewhere a variable named; befor | no guard-file asks in lean |
| F241 | After every step of a Claude Code session, the guard files are compared with how they were before the step; one changed without the owner's yes (any s | counter at upload, daily list, merge note |
| F251 | Two kit commands that write guard files ask the owner first: `fg/copies.py --cover` (the guard into the other copies' AI tool settings) and `fg/lock.p | no boxes; lock --confirm becomes the owner's own command |
| F276 | The owner's yes box opens whatever word starts the line: a full path to Python (`/usr/local/bin/python3`, `C:/Python312/python.exe`, a venv's, one in  | no owner's-yes box |
| F282 | The kit's list of trusted commits gets the branch tips there are only at its first install (a "seeded" mark in its record and in each step's copy of i | counter compares with main |
| F301 | A command that sets a test runner's environment settings on a line that runs the kit's upload or gate is refused; setting them for a test run of the h | F300: the gate drops these settings itself |
| F345 | Away mode (python fg/away.py on, off): switching it asks the owner in the kit's box, in plain words of what it does | no away mode |
| F356 | The box about taking the guard files as they are now quotes the words the kit read, and tells the owner to say no if they are only text the helper is  | no boxes |
| F357 | install and copies.py --cover add the check after each step to a copy whose guard already runs this kit but lacks it (only that hook, in the copy's se | no after-step check |
| F358 | A session that starts in a folder whose guard is live but whose check after each step is not wired is told so at the start, with what to run | no after-step check |
| F364 | The guard refuses a helper's command that sets or clears FG_BREAK, the kit's own test switch (any shell, PowerShell's $env:, env, export, set, unset), | no test switches in the core |
| F372 | An install or copies.py --cover a helper runs with the owner's yes in the kit's box writes the door line in each copy it changed, so that copy keeps i | no door or after-step check |
| F401 | A command that only reads (grep, head, cut, tr, nl, and sed with no -i and no w, W or e command) raises no box even when it names a guard file | no guard-file asks in lean |
| F402 | sed writing a guard file through its own w command, or through --in-place spelled out, asks the owner first | no guard-file asks in lean |
| F436 | Kit commands that are only written down (in a commit message, a here-document fed to cat or tee, a comment, words echo or printf send into a file) don | no boxes |
| F446 | An unused "about to ask" note (the owner said no, or never answered) ends at the next helper step, so a later --give can't use it | no owner's-yes box |
| F449 | A short Python program that uses the kit's own modules (from its fg folder, put first on the search path) only through calls that read doesn't ask; an | no guard-file asks in lean |
| F458 | A patch written earlier in the same command is read from the heredoc that writes it; when it can't be, the box says to write the patch in its own step | no guard-file asks in lean |
| F473 | A plain cp whose shell variables are only in what it copies from counts only its plain last path (not a folder); a write whose place is a variable sti | no guard-file asks in lean |
| F484 | With GitHub's lock guarding the project (the owner's "remote_lock": true, a fresh ON from GitHub, a drill passed within 30 days), a change to the owne | lean makes it the only mode |
| F485 | In that mode, a step that weakens a check is said in chat at once: what it weakens, that it stays on disk, and that it waits for the owner's yes on Gi | upload summary and daily list |
| F488 | .github/workflows, CODEOWNERS (in .github/, docs/ or the top) are kit switches: they ask, and a change made between steps is put back unless it is as  | LOCK |
| F492 | With chat_first on, the first try at a step that needs a box is stopped once, with the kit's three sentences for the helper to post in the chat, each  | no refuse-once setting |
| F497 | A box says "the kit thinks this makes a check weaker" only when the kit found something weaker, not when it only describes the change | no boxes |
| F499 | With chat_first on, the box that opens at the third try is as short as the one that follows a seen question (at most 360 characters: what changes, the | no refuse-once setting |
| F500 | A variable the line itself sets to plain words (NAME=words, a step of its own) holds those words, so a write through it is judged where it lands; a va | no guard-file asks in lean |
| F501 | A guard file named only after a write whose place is spelled with a shell variable is not where it lands (the shell runs a line from left to right); t | no guard-file asks in lean |
| F502 | A guard file's name after a variable in the middle of a path ("$S/../$Q/fg/x.py") is still read as its name | no guard-file asks in lean |
| F503 | A cp, mv, install or ln into a folder is judged where it lands: the folder plus each copied file's own name (cp x/Game.uproject . asks) | no guard-file asks in lean |
| F506 | When an upload a helper runs (fg/push.py or the project's push_command) is missing the owner's yes to a changed guard, the kit's box opens on the uplo | no owner's yes at upload |
| F507 | A step that only says the yes command inside quoted words handed to another program (a waiter's label, a notice) opens no yes box and leaves no note,  | no owner's-yes box |
| F511 | Notes written with cat or tee from a here-document that name the upload (fg/push.py or the project's push_command) do not open the owner's-yes box; a  | no owner's-yes box |
| F512 | A short Python program run through a variable the owner listed in "python_variables" ("$PY" - <<'EOF') is read like one run with the word python: writ | no guard-file asks in lean |
| F513 | A short Python program that opens files with io.open is followed like one using open: writing notes that name a guard file is free, writing a guard fi | no guard-file asks in lean |
| F520 | The text inside a sed -i script is not read as a write to a guard file it names: for one plain substitution (no w or e flag, nothing the shell would r | no guard-file asks in lean |
| F521 | A > inside a search's quoted pattern (grep, rg, git grep, findstr, Select-String) is not read as a redirect: grep "PC->My[A-Z]*(" no longer asks about | no guard-file asks in lean |
| F525 | The text of a here-document fed to a program that is not a shell (a Python notes program) is not read as running the upload, even with code marks in i | no owner's-yes box |
| F526 | When the owner's yes is missing and the size check would stop the upload, the upload a helper runs stops before the box opens and names what the size  | no owner's yes at upload |
| F534 | `git checkout -- <file>` of one file the kit put back on disk and holds at exactly the last commit's version asks the owner instead of being blocked,  | no put-back |
| F538 | A write word inside quoted prose (an argument that does not start with it, has no $ or ` and names no guard file) does not make a guard file named in  | no guard-file asks in lean |
| F539 | The size check before the upload's yes box (F526) gets size_check_before_yes_s seconds (8 by default); when it can't finish in that time the box opens | no owner's yes at upload |
| F555 | When the owner-OK list can't be made within owner_ok_list_s (8 s by default), the upload's box still opens: it says the list wasn't made, that a yes c | no owner's yes at upload |
| F566 | A command that names fg/ownerok.py through a variable the owner listed in "python_variables" is read with that variable as python: listing what waits  | no owner's-yes box |

## The check after every step and its put-backs (63 rules)

Fired: on one game project, 11 to 30 Nov: 168 put-backs during steps, 73 put-backs outside steps (all while the kit was being installed), 234 'changed between steps' records; it is also the source of most kit faults on that computer. Covered now by: the counter at each upload, in the daily list and at merge; nothing is put back mid-session.

| Rule | What it guarded | Covered now by |
|---|---|---|
| F172 | The owner can turn that off ("helpers_add_tests": false), and then every change to a guarded test asks again | no boxes |
| F173 | A change that is not only new tests still asks, with the weakening finder as strict as before: loosened, renamed, skipped, a line slipped into a test, | counter words (LOOSER, SKIPPED, REMOVED, CAN'T TELL) |
| F175 | Gathering never covers the kit, its settings, its hooks or its frozen numbers: those still ask at once | LOCK |
| F216 | "Not committed yet" (F214, F215) holds only for the file itself: a hard link to a committed test, a path through a linked folder, a name that differs  | no after-step check or put-back |
| F242 | A guard file change in a step the kit's box asked about (so the owner said yes), or one a free rule let through (a new test), stays | no after-step check or put-back |
| F243 | The kit's own records written by its scripts in a step (the gate's record of what passed, its fingerprint and file list, a first record, a ratchet tha | no after-step check or put-back |
| F244 | The kit's record door takes only its record files, so a helper's program that calls it on a test, a setting or the kit's code still has that change pu | no after-step check or put-back |
| F245 | A guard file of the owner's own (tests, check scripts, lists) that changed outside any helper step (the owner's editor, between two steps) is taken as | no after-step check or put-back |
| F246 | A guard file changed while a background job a helper started may still run (Claude Code's run_in_background or Monitor) is judged like any change betw | no after-step check or put-back |
| F247 | A guard file a git checkout, switch, pull or merge brings in a step stays: HEAD moved, the file is as the new HEAD has it, and the kit trusts that con | no after-step check or put-back |
| F248 | A guard file changed and committed in the same step without a yes is put back on disk and held: fg/ownerok.py lists it, so the upload waits for the ow | counter at upload and merge |
| F252 | With the asks gathered (`gather_asks`), a change in a step to one of the owner's own guard files (tests, check scripts, lists) stays however it was wr | no after-step check or put-back |
| F253 | The check after every step compares a file with a commit's copy as git would store it (its line-ending and Git LFS filters applied), so on Windows a c | no after-step check or put-back |
| F258 | When the kit's record of the accepted guard files is removed or spoilt in a step, the check after that step doesn't crash: it judges the step against  | no after-step check or put-back |
| F262 | The check after every step judges a step by the accepted settings, not the settings file the step just wrote: a change to `foundationguard.json` the o | LOCK |
| F271 | The check after every step no longer takes "the box asked" from the step's own note: when the note says it asked, the guard's reading is run again, re | no after-step check or put-back |
| F278 | The owner's yes in a step covers only the files the box named, every guard file a shell command names (a `sed` over two tests keeps both), and for the | no after-step check or put-back |
| F279 | `guard.py --about` agrees with the live box: over commands that ask (a `sed` on a test, `rm APPROVED.md`, a write through `$PWD`, `steps.py --accept`, | no after-step check or put-back |
| F280 | A change in a step to the AI tool's own settings (`.claude/settings.json`, `.claude/settings.local.json`) that only adds or removes permission rules ( | LOCK |
| F263 | Before the guard reads its own on/off switch, a change written between two steps is judged (fg/between.py), so a switch-off a script wrote after its s | no after-step check or put-back |
| F265 | The kit's records (what passed, the gate's results and fingerprint, the tiny-files list, the owner's yes and its one-time note, the frozen numbers, th | F281 and the stamped receipts |
| F266 | The kit's switches (its settings, its code, git's hooks, the AI tools' hook wiring, and git's `core.hooksPath` and `include.path`) changed between two | LOCK |
| F267 | A change of the owner's own guard files between two steps that is more than new tests or spaces stays and is held: `fg/ownerok.py` lists it, so the up | counter at upload and merge |
| F268 | There is no background-job timer any more: while a helper's job may still run, a change between steps is judged by its kind like any other, so the own | no after-step check or put-back |
| F269 | A guard file a git checkout, pull or merge brings in a step stays only when the kit trusts the commit it came from: the new HEAD is inside the history | no after-step check or put-back |
| F270 | A guard file a checkout removes stays removed when the new HEAD is a commit the kit trusts (a new test committed on a side branch, then a checkout bac | no after-step check or put-back |
| F283 | No single old version of a guard file is trusted on its own: an earlier accepted version of a test written back and committed in one step is put back  | no after-step check or put-back |
| F284 | When this copy's remote-tracking branches move (a fetch or a pull), the remote tips git ls-remote confirms are trusted for good, so merging a fetched  | no after-step check or put-back |
| F285 | A commit is noted as trusted only when the guard files on disk are exactly as its own tree has them, read from the files and the commit, never git's i | no after-step check or put-back |
| F286 | A new worktree's first check notes the branch tips as at a first install only when no copy sharing its git folder has a record yet, and a missing list | no after-step check or put-back |
| F287 | A commit is not noted as trusted while a held change (one the owner's yes at the upload still has to clear) is at it, nor after a step whose change co | no after-step check or put-back |
| F288 | A kit updated from before the list of trusted commits notes the branch tips there are at its first check after the update, once, even with several wor | no after-step check or put-back |
| F289 | A guard file over 5 MB is compared with a commit by git's own id, so a project with one still has its HEAD noted as trusted | no after-step check or put-back |
| F291 | The owner keeps their own change to a guard file that the kit put back: `python fg/steps.py --keep <file>` (the kit's box asks) copies it back from pu | no after-step check or put-back |
| F293 | A put-back message tells the helper to leave the owner a note and carry on with other work, not to give up; the catch log says a change made while no  | no after-step check or put-back |
| F355 | When the kit's box asked about a step and the owner said yes, but the check after that step never ran (a session started with older hooks), the change | no after-step check or put-back |
| F365 | A file listed in gate_records (the project's gate pass file) that changes during a helper step stays, as it already does between steps; other guard fi | no after-step check or put-back |
| F370 | The checks before and after a helper step (and the AI tool's settings check) keep a file that a fresh door line took from the accepted content to its  | no after-step check or put-back |
| F396 | While git is partway through a rebase, merge, cherry-pick, revert or bisect (for at most an hour), the kit neither judges nor puts back files; it judg | no after-step check or put-back |
| F442 | Files the guard list newly covers (exactly as committed, or last written before the step began) are taken as they are, in the check after a step and b | no after-step check or put-back |
| F443 | A put-back never deletes a file the last commit holds; it is left, taken, and reported as not put back | no after-step check or put-back |
| F461 | In a team, a guard file changed to exactly what GitHub has (the remote's own answer) is never put back or judged: a pull, a merge, a teammate's branch | no after-step check or put-back |
| F462 | A switch (the kit, its settings, hooks) counts as GitHub's copy only as main has it, so a helper can't launder a switch through a branch of its own | LOCK |
| F505 | The check at the start of a step cannot be stopped at every step by the project's other copies: a copy there is no time for is left for the next step, | no after-step check or put-back |
| F514 | A kit file changed between steps in one copy of the project stays when it is exactly as another copy holds it now, written there by the owner's own ki | no after-step check or put-back |
| F516 | F514 holds when the two copies' files differ only in line endings (git wrote one with Windows line endings); a file that differs in anything else is s | no after-step check or put-back |
| F522 | A change gathered for the owner's yes at the upload says so in the step's output ("NO BOX NOW: ... the owner's yes for it is asked at the upload"), so | no after-step check or put-back |
| F530 | When another step ends first while the owner says yes to an edit of a guard file, that step's check after keeps the file if it is now exactly what the | no after-step check or put-back |
| F531 | With "box_hours" set ("07:00-23:00", the computer's clock, a window may run past midnight), every guard change asks in a box inside those hours, even  | no boxes |
| F532 | A guard-file version the owner let through in the kit's box is not listed again at the upload for gathered asks or the reviewer; a later change made w | no after-step check or put-back |
| F533 | A guard-file version the owner allowed in the kit's box in one copy is kept when a step brings it into another copy (a night run folder's checkout of  | no after-step check or put-back |
| F535 | In a copy whose HEAD is exactly a branch tip the remote confirms (the uploaded commit), a guard file exactly as HEAD has it is kept even when no step  | no after-step check or put-back |
| F537 | Folders listed in run_copies (a copy a scheduled run owns, such as the nightly's folder) are left out of the checks other copies' steps make, so the r | no after-step check or put-back |
| F542 | An edit the owner answered in the box keeps the file for a step running beside it only when the two steps started together (within 20 s, as parallel s | no after-step check or put-back |
| F545 | A guard file that another session's step is still running with leave to change (its box yes covers the file, or the guard gathered it or let it throug | no after-step check or put-back |
| F546 | A copy of the project whose HEAD holds a different committed kit (HEAD:fg) from this copy's HEAD is left out of this kit's checks after a step and bet | no after-step check or put-back |
| F552 | When a step's new HEAD is a merge of the HEAD the step began at and a commit the kit trusts, each changed guard file exactly as git's own merge of the | no after-step check or put-back |
| F553 | A version the owner allowed in the box while git was partway through a merge, rebase or cherry-pick is recorded as his box yes, so the step that finis | no after-step check or put-back |
| F557 | A helper's step whose whole command is one of the owner's wait_commands (no chained or redirected parts) is judged as time between steps: what changed | no after-step check or put-back |
| F562 | A guard file a step's own script or program changed, kept because it only adds tests, is written in the catch log with the command that wrote it (a di | no after-step check or put-back |
| F564 | A kit switch changed between steps is first checked against the owner's own kit-command record (fg/door.py), before any look at the remote, so the own | no after-step check or put-back |
| F565 | Files changed between steps are compared with the remote's branches after one look at the remote, not one look per file | no after-step check or put-back |
| F593 | A test file that was never committed, removed from the guarded folders by a step (moved anywhere, even outside every guard path, or deleted), is not p | no put-back |

## The box machinery (the owner's typed yes, chat-first questions, gathered asks, away mode, box hours, ask budget) (34 rules)

Fired: on the same project: 711 boxes, 549 questions relayed to the chat first, 459 gathered asks; 248 of the boxed changes were ones the kit itself said didn't look weaker. Covered now by: no boxes: changes to checks are shown in the note; one stop remains, for checks that guard an approved behaviour.

| Rule | What it guarded | Covered now by |
|---|---|---|
| F139 | An upload stops when a guard (the kit's settings or code, or a check made weaker) was changed and the owner has not said yes to that change | counter at upload, daily list, merge note |
| F140 | A helper cannot give the owner's yes: without the hook's permission box or a real terminal it is refused | no boxes |
| F141 | The owner's yes covers that version of the file only; changing it again needs a new yes | no boxes |
| F151 | One guard file can be refused outright while the other guard files only ask the owner (guard_decisions, per path or glob) | no boxes |
| F174 | With "gather_asks" on, changes to the owner's own guard files go through without a box each, and the upload waits for the owner's one yes to all of th | no boxes |
| F217 | With the asks gathered, a night's change to an existing test or pin goes through without a box, and nothing of it reaches the remote until the owner's | no boxes |
| F307 | Before the owner types the code for their yes (fg/ownerok.py --give), and in the permission box, the kit says in plain words what the yes covers: each | no boxes |
| F316 | An owner's OK that an upload has used can't cover a later change, even to the very same version | no boxes |
| F318 | An owner's OK runs out after ok_hours (24 by default) | no boxes |
| F319 | A newer OK for the same item replaces the older one; a changed ledger line still replaces older ones and is itself no OK | no boxes |
| F346 | With away mode on, each session starts by saying how many changes wait for the owner's yes, and tells the helper to explain every change on the kit's  | no boxes |
| F347 | Every item on the owner's yes list that makes a check weaker starts "This check now CATCHES LESS"; a check line changed while asks were gathered that  | counter wording carries 'catches less' |
| F353 | A change to the kit's own code that its line rules read as weaker is labelled "The kit's own code MAY now CATCH LESS", not "This check now CATCHES LES | LOCK wording |
| F366 | A kit command the owner runs in a real terminal writes one stamped door line per file it changed (path, before, after, when, what was shown); the chec | no boxes |
| F367 | Only a real terminal opens the door: a helper's run (no terminal) writes no door line, and a change that loosens a check also needs the typed code sho | no boxes |
| F368 | A door line blesses a file only when its before is what the kit had accepted, so a file tampered with first and then rewritten through the door is sti | no boxes |
| F369 | `away.py on/off` in the owner's terminal writes its door line, and the check after a step keeps that change | no boxes |
| F373 | A helper's run writes a door line only for a file the owner's yes in the kit's box covers (the install's box now names the git pre-push hook too); wit | no boxes |
| F394 | A changed check for something the owner approved can take the owner's OK (fg/ownerok.py --give), for that exact version | no boxes |
| F438 | The owner's own kit command (away.py on/off) writes its door line before the file, and the file in one step, so a helper step that ends while it is be | no boxes |
| F445 | The owner's yes in the kit's box counts for --give even when given minutes after the box opened (up to 30 min), so --give never falls to a typed code  | no boxes |
| F448 | Only the owner switches away mode: in their own terminal, or with their yes in the kit's box for a helper's run; a script's run changes nothing | no boxes |
| F450 | The kit counts the owner's OK boxes each day against a budget (ask_budget, default 5): catches.py --today (and --json for the command centre) and the  | no boxes |
| F451 | Every OK box opens with three plain sentences: what changes, what could go wrong, and the kit's recommendation; the kit's longer reasons follow as det | no boxes |
| F493 | The kit doesn't take the helper's word that it posted the question: the box opens as "in the chat" only when the session's own record shows all three  | no boxes |
| F494 | A helper that never posts the question can't hold it back: at the third try the box opens anyway | no boxes |
| F498 | The question counts as in the chat when the helper sent the three sentences with a tool whose job is to message the owner (send_message, post_message) | no boxes |
| F517 | A project's own upload script can take the owner's yes at its start, before a long gate: python fg/ownerok.py --at-upload records the yes given in the | no boxes |
| F519 | A kit file that is exactly as the owner's own kit command wrote it (a door line: their terminal, or their yes in the kit's box for that command) is no | no boxes |
| F523 | The upload's yes box names the first reason for a file and counts the rest ("and 27 more like it") instead of listing every changed approval row; one  | no boxes |
| F540 | A version of a guard file the owner let through in the box when the helper's step ran counts as the owner's yes for that file at the upload, whatever  | no boxes |
| F541 | An upload run in the owner's own terminal that still needs a yes shows what it is for and asks the typed code itself; a wrong code or no answer is a n | no boxes |
| F554 | The owner-OK list reads every changed guard file's old and new version with one git call (not about three a file), and the guard works it out once per | no boxes |
| F563 | A box about a change that may weaken a check says in plain words what the kit found (an existing check rewritten, a check deleted, a test skipped, a l | counter wording |

## Upkeep machinery (10 rules)

Fired: rarely fired. Covered now by: the extras that remain, or nothing.

| Rule | What it guarded | Covered now by |
|---|---|---|
| F067 | Setup installs a session-start hook so every new AI session reads the docs first | one status line at session start |
| F112 | The files that record "this commit passed" are guard files: a helper writing them asks the owner | no guard-file asks; F281 guards the record |
| F249 | Install wires the check after every step into Claude Code (PostToolUse, fg/steps.py --after) | no after-step check |
| F335 | Setup installs the night watch's session-start hook | one status line at session start |
| F341 | The yes-boxes are counted per day from the catch log; more than 5 yesterday or today is said at the start of the session and in the check-up, with wha | no boxes |
| F342 | Setup installs that session-start reminder; part reminders off makes it silent | one status line at session start |
| F371 | The install writes a door line for each file it changed when the owner runs it in a terminal, so the next helper step keeps the new hooks | no door lines |
| F376 | An update the owner runs in a terminal writes a door line for each kit file it changed, so the next helper step keeps the new kit | no door lines |
| F447 | Away mode is the owner's stamped line in the git folder, not a change to foundationguard.json, so switching it leaves the project clean and the upload | no away mode |
| F495 | Setup switches chat_first on for every new project | no refuse-once setting |

## Counter details (2 rules)

Fired: see each line. Covered now by: see each line.

| Rule | What it guarded | Covered now by |
|---|---|---|
| F086 | A push that made a test or guard file weaker is a decision for the owner, not hidden in "passed" (since v0.8.6 it waits for the owner's yes, F139) | counter at upload, daily list, merge note |
| F487 | The owner's switch alone never turns the mode on: without a fresh ON from GitHub and a passed drill, every box and put-back stays | lean has no box mode to switch from |

## Parts of the old gate (2 rules)

Fired: see each line. Covered now by: see each line.

| Rule | What it guarded | Covered now by |
|---|---|---|
| F486 | In that mode, an upload holding the owner's own safety-check changes without a yes goes up to the work branch and says which wait on GitHub; the kit's | lean makes this the only mode |
| F594 | A script that sets the kit's own test switch (FG_BREAK) in its environment and runs the upload uploads nothing and records no pass when the project's  | no test switches in the core |

## Content check details (1 rules)

Fired: see each line. Covered now by: see each line.

| Rule | What it guarded | Covered now by |
|---|---|---|
| F068 | The session-start reminder prints the core of the docs | one status line at session start |

## Core rules not carried into lean

These were sorted as core in step 1 but lean does not have them. Each says why.

| Rule | What it did | Now |
|---|---|---|
| F013 | A changed setup (driver, OS, engine, plugins) forces the full run | not carried; the project's gate decides what it runs |
| F059 | Break glass: one upload without the gate, with the owner's words | not carried; the owner can upload by hand in their own terminal, and GitHub's lock still holds main |
| F097 | Unity's exit code 1 (couldn't run the tests) named on the owner's card | not carried; the gate reports the exit code and output |
| F125 | A one-command gate over ten minutes is told to split into steps | not carried |
| F302 | A test that passed at the last recorded pass must pass again | not carried; the counter shows tests that stopped running |
| F321-F329 | The alarm sorter: re-running failed tests, parked tests, slots and renewals | not carried; a failing test fails the upload |
| F489 | PASSED, NOT APPROVED on a pass that holds an unapproved check change | replaced by the approved-list stop at upload (L027) |
| F264, F281 | The pre-push hook takes the strictest of several copies of the settings | not needed: the kit runs from its installed copy |
| F354, F536 | Files the project's own gate writes are not held for a yes | not needed: nothing is held mid-session |
| F178-F196 | A recommended allow-list for the AI tool's own permission boxes | not carried; the project's own AI tool settings decide routine permissions |
| F254-F275, F273 | git's local and user settings compared after each step and put back | partly: the refuse list stops plain writes to .git/config and ~/.gitconfig and `git config core.hooksPath`; the gate runs the checks itself whatever the hooks; GitHub's lock holds main. A setting changed some other way is not seen |
| F294 | git settings handed in through the environment | the gate drops GIT_CONFIG* and the test runners' settings before it runs |
| F303 | Python start-up files outside the project | not carried; on the watch list |

## Setup and adapters

The full kit's 68 setup and adapter rules (CORE-SETUP in the step 1 sort) are replaced by lean's own setup (fg/setup.py, rows L040 to L042). The adapters for other AI tools are not carried: lean is untested in any tool but Claude Code, and says so.
