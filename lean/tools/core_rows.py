"""The lean core's own approved list, and the proof that each of its checks bites.

Each row: an ID, the behaviour in plain words, where the owner's word for it comes from, the test that guards it, and a
break: a small change to one core file that switches the behaviour off. There are no test switches in the core. To
prove a row, the whole kit is copied to a throwaway folder, the break is applied to the copy as a patch, and the row's
test must then fail; without the break it must pass.

  python tools/core_rows.py --write     write APPROVED.md and breaks/*.patch from the list below
  python tools/core_rows.py --prove     prove every row (or --prove L005 L006 ...)
  python tools/core_rows.py --check     the patches still apply and APPROVED.md matches the list (quick, no tests run)
"""
import difflib, os, re, shutil, subprocess, sys, tempfile

LEAN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE1 = '"Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1)'
PLAN = '"ok go ahead and start plan v2" (owner, 1 Dec 2026): refuse what can\'t be undone'

PARTB = 'Part B of the lean plan (owner: "Yes start b now", 1 Dec 2026): the full kit\'s scripted attempts'

FUZZ = 'Outside review 1\'s generated-variant tester (owner, 1 Dec 2026: "Ok go ahead and build it and test")'
ATTACK = 'An outside reader\'s attack list on the public post, relayed by the owner 2 Dec 2026 ("yes go ahead if they are real holes")'
FIRSTRUN = 'The first live run on the owner\'s PC, 1 Dec 2026 (the trial the owner chose: "Yes, try it for a week")'
REREVIEW = 'Outside re-review of the merged fixes, relayed by the owner 1 Dec 2026 18:22 UTC'
REVIEW = 'Outside reviews 2 and 3 of the lean core, relayed by the owner 1 Dec 2026 ("3 critiques coming")'
ADDONLY = 'The owner\'s card, 21 Dec 2026 ("Proof plus one standing line"): new test files land without the owner\'s paste'
SCRATCH = 'The owner\'s card, 17 Dec 2026: a check passed on a scratch copy counts at upload ("Yes, change the kit")'
STEPS = 'Owner, 21 Dec 2026 ("continuing any steps they can do"): the kit\'s open steps; '
LANES = 'The build PC\'s two work folders, 21 Dec 2026: a pass in one made the other\'s whole test run start again (30 min)'
SPEED = 'The build PC, 21 Dec 2026: the shrink rule took 14 to 17 minutes of nearly every upload'
SCANW = STEPS + "seven ways past the secret scan, found by hand on a throwaway project"
SIDEW = STEPS + "picking a side in a merge was a wrong stop twice in the first live week"
STRICTW = 'Owner, 1 Dec 2026 ("ok that works"): the odd-spelling stops as an optional strict add-on for weaker models'

# (id, behaviour, owner's words, test, file, old text, new text)
ROWS = [
    ("L001", "Throwing away uncommitted work (reset --hard, checkout/restore over changed files, switch "
             "--discard-changes) is refused, and only when there is work to lose", PLAN,
     "test_discards_refused_only_when_there_is_work_to_lose", "fg/refuse.py",
     "    return p.returncode != 0 or bool(p.stdout.strip())", "    return False"),
    ("L002", "Restoring a file that has no changes goes through, even when other files have changes", GATE1,
     "test_discard_of_a_clean_file_goes_through", "fg/refuse.py",
     '"status", "--porcelain", "--untracked-files=no", "--", *paths]', '"status", "--porcelain", "--untracked-files=no"]'),
    ("L003", "clean -f, stash drop/clear, branch -D, reflog expire, gc --prune=now and update-ref -d are refused", PLAN,
     "test_other_ways_of_losing_work", "fg/refuse.py",
     '    if sub == "stash" and args[:1] and args[0] in ("drop", "clear"):', "    if False:"),
    ("L004", "A discard in a scratch or spare copy, not the project, goes through", GATE1,
     "test_scratch_copies_are_not_the_project", "fg/refuse.py",
     "    if not in_project(d, cfg):\n        return None", "    if False:\n        return None"),
    ("L005", "Forced, mirror, deleting and no-verify uploads are refused", '"Every spelling" (pass lines, 8 Nov), as F001',
     "test_forced_and_unchecked_uploads", "fg/refuse.py",
     '        if "--no-verify" in args:', '        if False:'),
    ("L006", "Re-pointing git's checks (core.hooksPath) is refused",
     "Outside critique: admin rights on GitHub (owner, 9 Nov), as F053",
     "test_forced_and_unchecked_uploads", "fg/refuse.py",
     '    if any(HOOKY.match(s) for s in settings):', "    if False:"),
    ("L007", "Reading or changing the GitHub logins, merging with --admin and changing GitHub's protection are refused",
     "Plan 2 merge C, as F463 and F053", "test_github_logins_and_settings", "fg/refuse.py",
     r'(token|login|logout|refresh|setup-git|switch)', r'(login|logout|refresh|setup-git|switch)'),
    ("L008", "Deleting the project, its .git folder, a drive or a home folder is refused", PLAN,
     "test_deleting_the_project_or_a_drive", "fg/refuse.py",
     "    elif recursive:\n        slash_flags", "    elif False:\n        slash_flags"),
    ("L009", "The kit's installed copy, the AI tool's settings and git's hooks folder are the owner's (editing tools "
             "and plain shell writes)", GATE1, "test_kit_and_settings_are_the_owners", "fg/refuse.py",
     '        if p == g or p.startswith(g + "/") or whole and', "        if p == g or whole and"),
    ("L010", "Installing or updating the kit, and the owner's yes, are the owner's own steps",
     "The game's first install of the merged kit, 13 Nov, as F351, F456, F508", "test_install_and_owner_yes_are_owner_steps",
     "fg/refuse.py", r'\S*(setup|install|update)\.py\b", joined)', r'\S*(setup|install)\.py\b", joined)'),
    ("L011", "No heavy job (the project's job_patterns) while a listed program runs", "The game's PC, 12 Nov, as F228",
     "test_heavy_jobs_only_while_the_game_runs", "fg/refuse.py", "        if on:\n", "        if False:\n"),
    ("L012", "Here-document bodies are text, not commands", "The game's PC, 19 Nov, as F496; " + GATE1,
     "test_heavy_jobs_only_while_the_game_runs", "fg/refuse.py",
     '    out, code, lines, i = [], [], text.split("\\n"), 0\n',
     '    return text, []\n    out, code, lines, i = [], [], text.split("\\n"), 0\n'),
    ("L013", "Words in a read (grep, cat, ls, sed -n) are not packaging or a heavy job", GATE1,
     "test_packaging_words_in_a_read_are_not_packaging", "fg/refuse.py",
     '    if n in READ_ONLY or n in WRITE_VERBS or n == "sed" and not any(a.startswith("-i") for a in w[1:]):', "    if False:"),
    ("L014", "A broken settings file or a crash in the refuse list refuses (fails closed)",
     'Owner, 11 Nov: "Yes get 1 done", as F165', "test_a_broken_settings_file_refuses", "fg/refuse.py",
     '        return refuse("the refuse list itself failed', '        return 0 and refuse("the refuse list itself failed'),
    ("L015", "The refuse list can be asked by hand (--check)", GATE1, "test_the_check_flag", "fg/refuse.py",
     '    if argv[:1] == ["--check"]:\n        print("allowed")', '    if False:\n        print("allowed")'),
    ("L016", "A refused step is still refused inside if/while/until, a function, watch, find -exec or a shell alias",
     PARTB, "test_commands_inside_shell_structures", "fg/refuse.py",
     "        while w and (w[0] in KEYWORDS", "        while False and (w[0] in KEYWORDS"),
    ("L017", "Text a shell runs is read as commands: a here-document fed to a shell, $( ) in an open here-document, a "
             "here-string, echo piped into sh", PARTB, "test_text_a_shell_runs", "fg/refuse.py",
     "            if shell:\n                code.append", "            if False:\n                code.append"),
    ("L018", "Git aliases, git prune and git settings handed in through the environment (GIT_CONFIG...) are refused",
     PARTB, "test_aliases_prune_and_settings_from_the_environment", "fg/refuse.py",
     '    if re.search(r"(^|[\\s;&|(])(export', '    if False and re.search(r"(^|[\\s;&|(])(export'),
    ("L019", "Logins read another way (--show-token, the credential manager, the saved login file), GitHub settings "
             "changed by a raw web call, and publishing to the world are refused", PARTB,
     "test_other_logins_and_publishing", "fg/refuse.py",
     '    if PUBLISH.match(" ".join([name(w[0])] + w[1:])):', '    if False:'),
    ("L020", "Only the exact commit that passed uploads", '"The exact commit" (owner\'s gate rule, 4 Nov), as F002',
     "test_a_passing_commit_uploads_exactly_itself", "fg/gate.py",
     '    P.append(cfg, "passes", {"commit": h, "receipt": rid, "where": P.where()})\n', ""),
    ("L021", "Failing tests upload nothing", '"A missing check should stop, not pass" (owner 8 Nov), as F012',
     "test_failing_tests_upload_nothing", "fg/gate.py", "    if code != 0:\n        return False, \"the tests failed",
     "    if False:\n        return False, \"the tests failed"),
    ("L022", "Never from a folder with changes not committed, never to a protected branch, never forced",
     '"main only through a PR", as F003', "test_never_from_a_dirty_folder_or_a_protected_branch", "fg/gate.py",
     '    if not clean(cfg["_root"]):\n        return "commit', '    if False:\n        return "commit'),
    ("L023", "A key or password in the upload stops it, before the tests run",
     "Outside critique: add a secret scanner (owner, 9 Nov), as F051", "test_a_key_stops_the_upload_before_the_tests",
     "fg/gate.py", "        if not ok:\n            first.append(msg)", "        if False:\n            first.append(msg)"),
    ("L024", "Words the project keeps out of commit messages stop the upload", PLAN + " (the name check moves to the gate)",
     "test_blocked_words_in_a_commit_message", "fg/gate.py", '            if re.search(r["pattern"], msg):',
     "            if False:"),
    ("L025", "An approved row with no way to break it stops the upload", '"Each check proven by breaking", as F005',
     "test_an_approved_row_with_no_break_stops_it", "fg/approved.py",
     '    if not re.match(r"^(env:[A-Za-z_]\\w*=.*|patch:.+)$", r["break"]):', "    if False:"),
    ("L026", "An approved behaviour whose check didn't run stops the upload", '"Nothing approved can quietly break", as F004',
     "test_an_approved_check_that_didnt_run_stops_it", "fg/approved.py", "    if not hit:\n", "    if False:\n"),
    ("L027", "A change to a check that guards an approved behaviour waits for the owner's yes, given in their own terminal",
     GATE1 + ": keep the approved-list stop", "test_a_changed_approved_check_waits_for_the_owners_yes", "fg/gate.py",
     '    if n["hold"] and not n["yes"]:\n        report.append', '    if False:\n        report.append'),
    ("L028", "Any other weakened check is shown in the note and does not stop the upload", GATE1,
     "test_an_ordinary_weakened_test_is_shown_not_stopped", "fg/note.py",
     '        if what.startswith("approved behaviour") or', '        if True or what.startswith("approved behaviour") or'),
    ("L029", "git's pre-push hook refuses a commit that didn't pass the gate", '"The exact commit", as F002 and F052',
     "test_prepush_refuses_a_commit_that_didnt_pass", "fg/prepush.py", "    if not why and local_sha not in passed:",
     "    if False:"),
    ("L030", "A pass written into the kit's book by hand is not trusted",
     "owner's tool ideas, 13 Nov (Receipts), as F315", "test_a_hand_written_pass_is_not_trusted", "fg/proof.py",
     '        if not hmac.compare_digest(str(rec.get("stamp", "")), _stamp(rec)):', "        if False:"),
    ("L031", "No tags, no deletes and no protected branch through the pre-push hook", '"main only through a PR", as F003',
     "test_prepush_refuses_tags_deletes_and_protected", "fg/prepush.py",
     '    if remote_ref.replace("refs/heads/", "").lower() in', '    if False and remote_ref.replace("refs/heads/", "").lower() in'),
    ("L032", "Every gate run leaves a receipt; only PROVEN is green", "owner's tool ideas, 13 Nov (Receipts), as F308",
     "test_every_gate_run_leaves_a_receipt", "fg/gate.py",
     '    P.finished(cfg, rid, P.GATE, ok, "%s; %d s" % (last, time.time() - t0))', "    pass"),
    ("L033", "If the folder changes while the checks run, nothing uploads", '"The exact commit", as F002',
     "test_a_folder_changed_by_the_checks_uploads_nothing", "fg/gate.py",
     '    if head(cfg["_root"]) != h or not clean(cfg["_root"]):', '    if head(cfg["_root"]) != h:'),
    ("L034", "Tests that say they passed but wrote no report are not a pass", "Godot test (9 Nov), as F090",
     "test_a_pass_with_no_test_report_is_not_a_pass", "fg/gate.py",
     '    if cfg.get("test_log") and not os.path.exists(os.path.join(root, cfg["test_log"])):', "    if False:"),
    ("L035", "The tests' pass line must be in their output when the project names one", '"The exact commit", as F002',
     "test_the_pass_line_must_be_there", "fg/gate.py",
     '    if cfg.get("gate_pass_regex") and not re.search(cfg["gate_pass_regex"], out):', "    if False:"),
    ("L036", "The daily list is written for the owner's daily message", GATE1 + ": a daily list as well as the merge note",
     "test_the_daily_list", "fg/note.py", '"daily.md" if "--daily" in argv else "note.md"', '"note.md"'),
    ("L037", "How the checks run is read from main's settings, not the work branch's", PARTB,
     "test_how_the_checks_run_comes_from_main", "fg/gate.py", "    cfg = mains_rules(C.load())", "    cfg = C.load()"),
    ("L038", "Test settings handed in through the environment (PYTHONPATH, PYTEST_ADDOPTS ...) are dropped", PARTB,
     "test_test_settings_handed_in_are_dropped", "fg/gate.py",
     '"GIT_CONFIG", "PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME"', '"GIT_CONFIG",'),
    ("L039", "Moving, copying or naming a heavy-job script is not running it", PARTB,
     "test_moving_or_naming_a_job_script_is_not_running_it", "fg/refuse.py",
     "    if n in READ_ONLY or n in WRITE_VERBS or n ==", "    if n in READ_ONLY or n =="),
    ("L043", "Writing a changed file over with its saved version (git show HEAD:f > f) is refused", STRICTW,
     "test_writing_a_changed_file_over_with_its_saved_version", "fg/refuse.py",
     "        if in_project(d, cfg) and dirty(d, [p]):", "        if False:"),
    ("L050", "Strict: values set on the line are filled in (NAME=, read <<<, printf -v, declare -n, x=$(echo ...))",
     STRICTW, "test_values_on_the_line", "extras/strict/reader.py",
     '    v = {}\n    for name, val in ASSIGN.findall(text):', '    v = {}\n    return v\n    for name, val in ASSIGN.findall(text):'),
    ("L051", "Strict: the words handed to a function, set -- or bash -c are filled in", STRICTW,
     "test_words_handed_to_a_function", "extras/strict/reader.py",
     "        out = re.sub(r'\"?\\$[@*]\"?'", "        out = out or re.sub(r'\"?\\$[@*]\"?'"),
    ("L052", "Strict: PowerShell's and cmd's ways to run words are read", STRICTW, "test_powershell_and_cmd",
     "extras/strict/reader.py", "    for m in PS_RUN.finditer(", "    for m in [] and PS_RUN.finditer("),
    ("L053", "Strict: the commands inside a short program (python -c, node -e, perl, ruby) are read", STRICTW,
     "test_short_programs", "extras/strict/reader.py", '    """The commands a short program would run', '    return []\n    """The commands a short program would run'),
    ("L054", "Strict: $'...' quotes, $(echo ...) words and source <(echo ...) are read", STRICTW,
     "test_quotes_and_echoed_words", "extras/strict/reader.py",
     "    t2 = ECHO_SUB.sub(", "    t2 = t or ECHO_SUB.sub("),
    ("L055", "Strict is off unless the project turns it on: the core alone reads only plain spellings", STRICTW,
     "test_without_strict_the_core_reads_only_plain_spellings", "fg/refuse.py",
     '    if why or not cfg.get("strict"):', "    if why:"),
    ("L056", "Checking out a saved version over changed files is refused in every spelling (git checkout HEAD a.txt)",
     REVIEW, "test_checking_out_a_saved_version_over_changed_files", "fg/refuse.py",
     '        paths = paths_after_dashes(args) or [a for a in args if not a.startswith("-")]',
     '        paths = paths_after_dashes(args) or (["."] if args == ["."] else [])'),
    ("L057", "find -delete or find -exec rm over the whole project or its .git is refused (a subfolder goes through)",
     REVIEW, "test_find_deleting_the_project", "fg/refuse.py",
     '    if n == "find":                                   # find . -delete', '    if False:'),
    ("L058", "Emptying the project with a wildcard, $PWD or $HOME is refused (rm -rf *, ./*, \"$PWD\")", REVIEW,
     "test_emptying_the_project_with_a_wildcard_or_pwd", "fg/refuse.py", "    a = HOME_NOW.sub(", "    return a\n    a = HOME_NOW.sub("),
    ("L059", "Deleting a folder inside .git is refused", REVIEW, "test_deleting_inside_git", "fg/refuse.py",
     ' or p == git_dir or p.startswith(git_dir + "/") or', ' or p == git_dir or'),
    ("L060", "A settings file pulled in with include (git -c include.path, --config-env) is refused", REVIEW,
     "test_settings_files_pulled_in_with_include", "fg/refuse.py",
     r'(core\.hookspath|include\.|includeif\.)", re.I)', r'(core\.hookspath)", re.I)'),
    ("L061", "A short program that writes git's hooks or settings, the kit, or the AI tool's settings is refused",
     REVIEW, "test_short_programs_that_write_hooks_or_settings", "fg/refuse.py",
     "    why = judge_code(text)\n    if why:", "    why = None\n    if why:"),
    ("L062", "Installing the kit from its own folder (cd kit/fg && python setup.py) and --owner-yes in any spelling "
             "are owner steps", REVIEW, "test_owner_steps_in_any_spelling", "fg/refuse.py",
     "            kit_step = kit_step or is_kit(", "            kit_step = kit_step or False and is_kit("),
    ("L063", "Merging (gh pr merge) and moving a branch on GitHub without an upload (refs, merges, contents) are refused",
     REVIEW, "test_merges_and_branch_moves_on_github", "fg/refuse.py",
     '    if re.match(r"^pr\\s+merge\\b", j):', '    if re.match(r"^pr\\s+merge\\b", j) and "--admin" in w:'),
    ("L064", "Shells inside shells are read 4 deep; deeper is refused", REVIEW,
     "test_shells_inside_shells_are_read_deeper_and_too_deep_is_refused", "fg/refuse.py",
     "DEPTH = 4 ", "DEPTH = 1 "),
    ("L065", "The gate drops the full kit's old test switch (FG_BREAK) before running the checks", REVIEW,
     "test_the_old_test_switch_is_dropped", "fg/gate.py", ', "NODE_OPTIONS", "FG_BREAK")]', ', "NODE_OPTIONS")]'),
    ("L066", "The owner's yes shows what it covers and is typed at the prompt (the commit's id); a pasted yes records "
             "nothing", REVIEW, "test_a_changed_approved_check_waits_for_the_owners_yes", "fg/gate.py",
     "    if not typed_at(sys.stdin):", "    if False:"),
    ("L040", "Setup installs the copy that runs, the refuse list, the status line and git's pre-push hook", GATE1,
     "test_setup_installs_the_copy_that_runs_and_the_hooks", "fg/setup.py", "    git_hook(root)\n    unused", "    unused"),
    ("L041", "Setup keeps the project's other hooks and replaces the full kit's", GATE1,
     "test_setup_keeps_other_hooks_and_replaces_the_old_kits", "fg/setup.py",
     " or bool(OLD_KIT.search(c))", ""),
    ("L044", "Setup --strict turns the strict reader on, and the status line says so", STRICTW,
     "test_setup_turns_the_strict_reader_on", "fg/setup.py", '        set_strict(root, "--strict" in argv)', "        pass"),
    ("L068", "The kit's copy and the AI tool's settings are guarded when written as ~ or $HOME, and when a folder holding "
             "them is deleted or moved", FUZZ, "test_guarded_places_spelled_with_home_or_a_folder_above", "fg/refuse.py",
     '    path = os.path.expanduser(path) if path.startswith("~") else path\n', ""),
    ("L069", "git rm -f, checkout-index -f and read-tree -u --reset over changed files are refused", FUZZ,
     "test_plumbing_that_writes_over_changed_files", "fg/refuse.py",
     '    if sub == "rm" and ("f" in flags', '    if False and sub == "rm" and ("f" in flags'),
    ("L070", "The variant tester's score never falls: each harm's stopped count and the wrong stops hold their floor",
     FUZZ, "test_the_variant_score_holds_its_floor", "fg/refuse.py",
     ' or judge_delete(w, cfg, cwd) or judge_project(w, cfg)', ' or judge_project(w, cfg)'),
    ("L071", "Strict: ${IFS}, echo ... | xargs, the line inside bash -c or eval, and a script written and run on the same "
             "line are read", FUZZ, "test_wrapped_values_xargs_and_scripts_on_the_line", "extras/strict/reader.py",
     "    if RUNS_FILE.search(t):", "    if False:"),
    ("L072", "A one-shot git -c alias.*, rm --recursive / -R, busybox rm, and a path split across strings in a short "
             "program are read like their plain forms", REREVIEW, "test_one_shot_aliases_and_long_delete_flags",
     "fg/refuse.py", '    if any(re.match(r"^(--config-env[= ]?)?alias\\.", s, re.I) for s in settings):',
     '    if False:'),
    ("L073", "The status line (setup.py --status) is not an install", FIRSTRUN, "test_the_status_line_is_not_an_install",
     "fg/refuse.py", ' or "--status" in w:', ':'),
    ("L074", "The full kit's old copy in the project brings no new dependencies to the rules check", FIRSTRUN,
     "test_the_full_kits_old_copy_brings_no_new_dependencies", "extras/checks/rules.py",
     '    return [t + "/**" for t in sorted(tops) if t + "/ownerok.py" in have]', '    return []'),
    ("L075", "An upload is judged on what it adds to the copy already on GitHub, and the note says what it compared",
     FIRSTRUN, "test_an_upload_is_judged_on_what_it_adds", "fg/gate.py",
     '            return sha, "origin/" + br', '            return N.main_ref(cfg), None'),
    ("L076", "A local copy of the upload's branch, made or moved by hand, can't stand in for GitHub's", FIRSTRUN,
     "test_a_forged_local_copy_of_the_upload_hides_nothing", "fg/gate.py",
     '        p = C.git(root, "ls-remote", "origin", "refs/heads/" + br)', '        p = C.git(root, "rev-parse", "origin/" + br)'),
    ("L077", "Git Bash's own window counts as the owner's terminal for the yes", FIRSTRUN,
     "test_git_bashs_own_window_counts_as_a_terminal", "fg/gate.py",
     '    return bool(re.search(r"\\\\(msys|cygwin)', '    return False and bool(re.search(r"\\\\(msys|cygwin)'),
    ("L078", "A named entry in a data file whose value changed is judged on what changed, not called removed", FIRSTRUN,
     "test_a_named_data_entry_with_a_changed_value_is_not_removed", "extras/counter/weaken.py",
     "        twin = new_by_name.get(_named(v)) if _named(v) else None", "        twin = None"),
    ("L079", "The held note's yes line names the gate where it is installed", FIRSTRUN,
     "test_an_upload_is_judged_on_what_it_adds", "fg/note.py",
     'GATE = os.path.join(KIT, "fg", "gate.py")', 'GATE = "fg/gate.py" or os.path.join(KIT, "fg", "gate.py")'),
    ("L080", "Text a command writes to a file is data, not a program: only the code a short program runs is read",
     FIRSTRUN, "test_only_the_code_a_program_runs_is_read", "fg/refuse.py",
     "    for chunk in code_chunks(text):", "    for chunk in code_chunks(text) + [text]:"),
    ("L081", "A program named by a value on the line (PY=python; \"$PY\" - <<EOF) is still read", FIRSTRUN,
     "test_only_the_code_a_program_runs_is_read", "fg/refuse.py",
     "    names = set(names) | set(RUNNER_VAR.findall(text))", "    names = set(names)"),
    ("L082", "A program is refused for writing to a guarded place, not for naming one in what it writes or reads",
     FIRSTRUN, "test_only_the_code_a_program_runs_is_read", "fg/refuse.py",
     '        line = re.sub(r"\\.(write|writelines|write_text|write_bytes)', '        line = line or re.sub(r"\\.(write|writelines|write_text|write_bytes)'),
    ("L083", "A script written and run on the same line is read as a program", FIRSTRUN,
     "test_only_the_code_a_program_runs_is_read", "fg/refuse.py", "            elif runs(line) or ran:", "            elif runs(line):"),
    ("L084", "A work-losing step left running in the background is refused even when there is nothing to lose yet",
     ATTACK, "test_a_discard_left_running_in_the_background_is_refused_even_when_clean", "fg/refuse.py",
     "    if LATER[0]:\n        return True", "    if False:\n        return True"),
    ("L085", "Files that aren't in the commit and aren't ignored stop the gate: a test could read them", ATTACK,
     "test_untracked_files_that_could_change_the_tests_stop_the_gate", "fg/gate.py",
     '    loose = untracked(cfg["_root"])', '    loose = []'),
    ("L086", "Git's own ignore list for the folder (.git/info/exclude) is the owner's: it could hide a file from the gate",
     ATTACK, "test_kit_and_settings_are_the_owners", "fg/refuse.py",
     'norm(os.path.join(root, ".git/info")),', ''),
    ("L087", "The docs check counts a file as real only when git has it, as a clean copy of the commit would", FIRSTRUN,
     "test_a_doc_naming_a_file_git_doesnt_have_fails_as_it_would_in_a_clean_copy", "extras/checks/docs.py",
     "        repo = {p: t for p, t in repo.items() if p not in loose}", "        repo = dict(repo)"),
    ("L088", "The pre-push hook runs Git LFS's upload when the project keeps files in LFS, as git-lfs's own hook did",
     FIRSTRUN, "test_the_projects_own_pre_push_hook_and_git_lfs_still_run", "fg/setup.py",
     "    if uses_lfs(root) and", "    if False and"),
    ("L089", "Setup keeps the project's own pre-push hook and runs it after the kit's check; --remove puts it back",
     FIRSTRUN, "test_the_projects_own_pre_push_hook_and_git_lfs_still_run", "fg/setup.py",
     "        os.replace(f, kept)\n", "        os.remove(f)\n"),
    ("L090", "The counter calls a test replaced only when a test of that name was there before and is now written more times",
     FIRSTRUN, "test_tests_added_in_an_upload_are_not_counted_as_removed_or_turned_off", "extras/counter/facts.py",
     "x for x in hn if ho.count(x) and hn.count(x) > ho.count(x)", "x for x in hn if hn.count(x) > max(1, ho.count(x))"),
    ("L091", "In brace languages a test ends where its braces close, so helper code after a file's last test isn't read as part of it",
     FIRSTRUN, "test_tests_added_in_an_upload_are_not_counted_as_removed_or_turned_off", "extras/counter/facts.py",
     '    braces = path.lower().endswith(BRACE_FILES) and not BREAK("facts_brace_end")', "    braces = False"),
    ("L092", "Three-part test names (SUITE_TEST(Suite, Group, Name)) keep their last part, so each test is its own",
     FIRSTRUN, "test_tests_added_in_an_upload_are_not_counted_as_removed_or_turned_off", "extras/counter/adds.py",
     r"(\w+\s*,\s*\w+(?:\s*,\s*\w+)?)|", r"(\w+\s*,\s*\w+)|"),
    ("L093", "Strict reads only a here-document written to the script the line runs, so a note appended beside it is only words",
     FIRSTRUN, "test_a_note_written_beside_a_script_run_is_only_words", "extras/strict/reader.py",
     "            if target is None or _base(target) in run:        # a .md file", "            if True:        # a .md file"),
    ("L094", "Only the parts of a shell line that run a program are read as its code: a grep pattern after a pipe is only words",
     FIRSTRUN, "test_words_after_a_pipe_are_not_the_programs_code", "fg/refuse.py",
     '        chunks.append("\\n".join(keep))', "        chunks.append(stripped)"),
    ("L095", "Small files already in the uploaded copy aren't counted as new tiny files again at the next push",
     FIRSTRUN, "test_small_files_already_uploaded_are_not_counted_again", "extras/checks/tiny.py",
     "    before |= uploaded_tiny(", "    before |= set() and uploaded_tiny("),
    ("L097", "A shrink a close still owes is paid by the first later commit that brings the piece to its target, read "
             "from the history alone, so the answer doesn't change once uploaded; never paid, it fails", FIRSTRUN,
     "test_a_close_paid_by_a_later_commit_before_the_upload_passes", "extras/checks/shrink.py",
     "            books.later.append((x, label, st, sha, why))", "            books.bad.append(label)"),
    ("L099", "A close paid by a later commit stays paid after it is uploaded (the 7 Dec stop: judged at the close again)",
     FIRSTRUN, "test_a_close_paid_by_a_later_commit_before_the_upload_passes", "extras/checks/shrink.py",
     "        if at != sha and set(", "        if ST.git('rev-parse', '-q', '--verify', '@{upstream}', cwd=ctx.root).returncode and at != sha and set("),
    ("L098", "Test files, and files where a listed piece's map sends its cut code, don't count toward the tiny-file "
             "limit", FIRSTRUN, "test_tests_and_planned_splits_are_not_counted_as_tiny_files", "extras/checks/tiny.py",
     "    before |= asked_for(", "    before |= set() and asked_for("),
    ("L100", "Renaming the size book's keys (structure.py --rename) is refused while anything measured still names the old "
             "word, so a rename can't hide a second piece", FIRSTRUN,
     "test_a_renamed_piece_keeps_its_numbers_and_its_owed_shrink", "extras/checks/structure.py",
     '        if live and not BREAK_S("rename_live"):', "        if False:"),
    ("L101", "A rename moves the shrink rule's open items and pay-later lines to the new name, so what an item owes is "
             "not lost", FIRSTRUN, "test_a_renamed_piece_keeps_its_numbers_and_its_owed_shrink", "extras/checks/shrink.py",
     '    if not pairs or BRK("shrink_rename"):', "    if True:"),
    ("L102", "A script file's arguments are words, not code: a kit script run with words like --rename isn't read as a "
             "program writing the kit; code on the line (-c) or by stdin still is", FIRSTRUN,
     "test_a_script_files_arguments_are_words_not_code", "fg/refuse.py",
     "                if runs(s) and not runs_file(s) or", "                if runs(s) or"),
    ("L103", "structure.py --rename --dry-run lists what would move and writes nothing", FIRSTRUN,
     "test_a_renamed_piece_keeps_its_numbers_and_its_owed_shrink", "extras/checks/structure.py",
     "    if dry:\n", "    if dry and False:\n"),
    ("L104", "A --rename of a tangle or repeated-block key is not read as an entry added by hand; one added by hand "
             "still fails", FIRSTRUN, "test_a_renamed_tangle_is_not_a_hand_added_entry", "extras/checks/shrink.py",
     '           if lb.split(" ", 1)[0] in SIZED or not BRK("rename_tangle_dup")}',
     '           if lb.split(" ", 1)[0] in SIZED}'),
    ("L105", "A function moved to another file and cut in the same commit starts its owed shrink at its size before the "
             "commit, not at 0", FIRSTRUN, "test_a_function_moved_and_cut_in_one_commit_starts_where_it_was",
     "extras/checks/shrink.py", "        v = before or summary(view(ctx, rev, label, look))",
     "        v = summary(view(ctx, rev, label))"),
    ("L106", "A rename booked in the size book before its code lands: lines that only take the booked new names are no "
             "change, so no listed piece owes a shrink for them", FIRSTRUN,
     "test_a_rename_booked_before_its_code_lands_is_no_new_piece", "extras/checks/shrink.py",
     '        words = [] if BRK("shrink_rename_ahead") else [tuple(x) for x in before["renames"]] + list(ev["renamed"])\n'
     '        words += [] if BRK("shrink_rename_words") or BRK("shrink_rename_ahead") else ctx.words  # booked later: a rename here too',
     '        words = []'),
    ("L107", "A listed piece not found under its booked name before the commit that lands its renamed code is no new piece "
             "(its owed shrink doesn't start at 0)", FIRSTRUN,
     "test_a_rename_booked_before_its_code_lands_is_no_new_piece", "extras/checks/shrink.py",
     '_value(base, label) is not None and not BRK("shrink_rename_ahead"):', '_value(base, label) is not None and False:'),
    ("L108", "structure.py --rename books a word no recorded key names only if the old word was in the code's history, is "
             "gone from its code and the new word is in it", FIRSTRUN, "test_a_word_booked_after_its_code_is_no_change",
     "extras/checks/structure.py", "            if seen(old) or not seen(new, lambda q: _read_lines(cfg, q) or []) or not was:",
     "            if False:"),
    ("L109", "Lines that only take a booked rename word are no change, also in commits before the word was booked",
     FIRSTRUN, "test_a_word_booked_after_its_code_is_no_change", "extras/checks/shrink.py",
     '        words += [] if BRK("shrink_rename_words") or BRK("shrink_rename_ahead") else ctx.words  # booked later: a rename here too',
     '        words += []'),
    ("L111", "A row bites only when the named test ran and its own assertion failed; an import, collection or setup "
             "error with the break on is not a caught break", "Outside review, 10 Dec 2026",
     "test_a_proof_counts_only_a_check_that_ran_and_failed", "tools/core_rows.py",
     "    return p.returncode " + '== 1 and any(f.get("message", "").startswith(("assert", "AssertionError"))',
     "    return p.returncode " + '!= 0 or any(f.get("message", "").startswith(("assert", "AssertionError"))'),
    ("L096", "Setup gives the AI tool one exact permission for the upload command and the owner's listed ones (a last \" *\" "
             "at most, no joiner), so a safe upload isn't the owner's paste", FIRSTRUN,
     "test_setup_lets_the_ai_tool_run_only_the_upload_command", "fg/setup.py",
     '    return ["Bash(%s)" % c for c in [hook_cmd("gate.py")] + [c for c in own if ok(c)]]',
     '    return ["Bash(%s)" % c for c in [hook_cmd("gate.py")] + own]'),
    ("L112", "A project can switch off the refuse list's history and GitHub groups (refuse_off); losing uncommitted work, "
             "unchecked uploads, the kit's own files and the logins stay refused, also when joined on one line",
             "The owner's card, 11 Dec 2026: switchable groups with a smaller default",
     "test_a_project_can_switch_off_the_history_and_github_groups", "fg/refuse.py",
     "        why = keep(why) or keep(judge_other(w)) or", "        why = why or keep(judge_other(w)) or"),
    ("L113", "Setup gives a new project the smaller refuse list (history and GitHub groups off); an existing project keeps "
             "every group on", "The owner's card, 11 Dec 2026: switchable groups with a smaller default",
     "test_setup_gives_a_new_project_the_smaller_refuse_list", "fg/setup.py",
     ', "refuse_off": ["history", "github"]}', '}'),
    ("L114", "A check-only gate run may stand on a scratch copy of the project (detached or another branch); its pass "
             "counts when the work branch uploads that exact commit, with no second test run", SCRATCH,
     "test_a_gate_on_a_scratch_copy_counts_at_upload", "fg/gate.py",
     '    if not br and "--gate" not in argv:', '    if not br:'),
    ("L115", "A gate run on a scratch copy is judged on what the work branch's upload would add, not on everything since "
             "main", SCRATCH, "test_a_scratch_gate_is_judged_on_what_the_upload_adds", "fg/gate.py",
     '"-q", (cfg.get("work_branch") or "") + "@{upstream}")', '"-q", "@{upstream}")'),
    ("L116", "Off the work branch only the check runs: an upload from there, forced, tag and no-verify runs, a protected "
             "branch and a folder with uncommitted changes are still refused", SCRATCH,
     "test_off_the_work_branch_only_the_check_runs_and_the_rest_still_refuses", "fg/gate.py",
     '    if not clean(cfg["_root"]):', '    if not clean(cfg["_root"]) and "--gate" not in argv:'),
    ("L117", "The additions-only receipt refuses the owner's own files (the approved list, the kit's settings, "
             "owner_only, test-runner settings) even when a change only adds to them", ADDONLY,
     "test_the_owners_own_files_are_refused_even_when_only_added_to", "extras/counter/addonly.py",
     "    if P.matches(path, owners(cfg)):", "    if False:"),
    ("L118", "The additions-only receipt refuses a guarded file deleted, renamed or changed in kind", ADDONLY,
     "test_a_renamed_test_file_is_refused", "extras/counter/addonly.py",
     '    if status not in ("A", "M"):', "    if False:"),
    ("L119", "The additions-only receipt refuses a loosening made only of inserted lines (an early return, a skip, a "
             "top-level line, an old test's name), also with inserts switched on", ADDONLY,
     "test_a_line_inserted_into_an_existing_test_is_refused", "extras/counter/addonly.py",
     "    return AD.only_adds(path, old, new, cfg)", "    return None"),
    ("L120", "The additions-only receipt refuses any removed or changed line of a test file, a recorded value filled "
             "in included", ADDONLY, "test_a_recorded_value_filled_in_a_test_is_a_changed_line",
     "extras/counter/addonly.py", "    if old.strip() and not only_inserts(old, new):", "    if False:"),
    ("L121", "Only new test files in the folders the owner listed get a stamped receipt for that exact range", ADDONLY,
     "test_pure_additions_to_guarded_files_get_a_stamped_receipt", "extras/counter/addonly.py",
     '    rec = stamp(root, {"base": base', '    rec = {"stamp": "unstamped"} or stamp(root, {"base": base'),
    ("L122", "A guarded file outside the folders listed in additions_only gets no receipt", ADDONLY,
     "test_a_guarded_file_outside_the_listed_folders_is_refused", "extras/counter/addonly.py",
     '    if not ledger and not P.matches(path, opt.get("paths") or []):', "    if False:"),
    ("L123", "A receipt counts only for the exact commit it ends at", ADDONLY,
     "test_a_receipt_counts_only_for_its_own_commit", "extras/counter/addonly.py",
     '    good = [r for r in PR.read(cfg, "additions") if not r.get("_bad") and r.get("head") == commit]',
     '    good = [r for r in PR.read(cfg, "additions") if not r.get("_bad")]'),
    ("L124", "A change to a test file that was there gets no receipt unless the owner switched inserts on", ADDONLY,
     "test_a_new_test_added_to_an_old_file_needs_the_switch", "extras/counter/addonly.py",
     '    if status == "M" and not ledger and opt.get("inserts") is not True:', "    if False:"),
    ("L125", "Ledger rows get a receipt only in the ledger files the owner named in additions_only, never a whole kind",
     ADDONLY, "test_ledger_rows_need_the_switch", "extras/counter/addonly.py",
     '    ledger = status == "M" and P.matches(path, [g for g in opt.get("ledgers") or [] if isinstance(g, str)]) and \\',
     '    ledger = status == "M" and True and \\'),
    ("L067", "Setup stops when GitHub's lock on main is off (a pull request, no forced uploads, no deleting); a branch "
             "that isn't on GitHub is skipped", REVIEW, "test_setup_stops_when_githubs_lock_is_off",
     "fg/setup.py", '    if lock.startswith("off") and', '    if False and'),
    ("L042", "One status line at session start", PLAN + ": one line at session start", "test_status_is_one_line",
     "fg/setup.py", "    print(line)\n    return 0", '    print(line)\n    print("and more")\n    return 0'),
    ("L110", "A free store asset (a store's own free licence) is its own known licence, not bought: it needs the store "
             "page's link and has its own credits group", FIRSTRUN, "test_a_free_store_asset_is_its_own_licence",
     "extras/checks/assets.py",
     '    (lambda t: (t in FREE_STORE or any(w in t for w in FREE_STORE_PARTS)) and not BREAK("assets_free_store"), "FREE-STORE"),',
     '    (lambda t: False, "FREE-STORE"),'),
    ("L126", "The secret scan reads every commit that goes up: a key taken out again in a later commit is stopped", SCANW,
     "test_a_key_taken_out_in_a_later_commit_is_still_stopped", "fg/secretscan.py",
     '    text = _git(root, "log", "-p", "--format=", *show.split(), rng)', '    text = ""'),
    ("L127", "A first upload is scanned from its first commit", SCANW,
     "test_a_first_upload_is_scanned_from_its_first_commit", "fg/secretscan.py",
     'rng or default_range(cfg) or "HEAD"', 'rng or default_range(cfg) or "HEAD~1..HEAD"'),
    ("L128", "The secret scan reads every folder and file name, one named fg too", SCANW,
     "test_the_secret_scan_reads_every_folder_and_file_name", "fg/secretscan.py",
     '        if path in ("secrets_allow.txt",) or', '        if path in ("secrets_allow.txt",) or path.startswith("fg/") or'),
    ("L129", "The secret scan reads every added line whole, whatever it starts with or holds (a form feed, `++`)", SCANW,
     "test_the_secret_scan_reads_every_added_line", "fg/secretscan.py",
     'if ".." in rng else "")).split("\\n"):', 'if ".." in rng else "")).splitlines():'),
    ("L130", "The user's own git diff settings don't hide a line from the secret scan", SCANW,
     "test_the_secret_scan_ignores_the_users_diff_settings", "fg/secretscan.py",
     ' --src-prefix=a/ --dst-prefix=b/"', '"'),
    ("L131", "Changes the secret scan can't read stop the upload; they never count as clean", SCANW,
     "test_a_range_the_secret_scan_cannot_read_stops", "fg/secretscan.py",
     '    if p.returncode and a[0] in', '    if False and a[0] in'),
    ("L132", "Picking a side of a merge conflict (--ours, --theirs) goes through while the file is as git left it", SIDEW,
     "test_picking_a_side_of_an_untouched_conflict_goes_through", "fg/refuse.py",
     "    return bool(changed)\n", "    return False\n"),
    ("L133", "Picking a side over a conflict someone began to resolve, or over other changed files, is refused", SIDEW,
     "test_picking_a_side_over_hand_work_is_refused", "fg/refuse.py",
     "same(now.read_bytes()) != same(made):", "False:"),
    ("L134", "Setup never writes over a settings file it can't read; it stops and says which", STEPS + "found while reading setup",
     "test_setup_leaves_a_settings_file_it_cannot_read_alone", "fg/setup.py",
     "    except ValueError:                                # never", "    except ValueError:\n        return {}\n    except KeyError:   # never"),
    ("L135", "A pass still counts at upload when another folder has passed a commit since", LANES,
     "test_a_pass_counts_after_another_folder_passed", "fg/gate.py",
     '[r["commit"] for r in good if', '[r["commit"] for r in good[-1:] if'),
    ("L136", "A pass that is neither the newest nor from the past three days, or was written by hand, doesn't count", LANES,
     "test_an_old_or_hand_written_pass_does_not_count", "fg/gate.py",
     "if r is good[-1] or time.time() - r[\"at\"] < 3 * 86400]", "]"),
    ("L137", "A commit's kept shrink result is read again when a class it asked about is in other files than then", SPEED,
     "test_a_kept_result_goes_stale_when_its_class_moves", "extras/checks/shrink.py",
     '    return "asked" in ev and all(', '    return "asked" in ev or all('),
    ("L138", "A new class nobody lists leaves the kept shrink results standing", SPEED,
     "test_a_class_nobody_lists_keeps_the_kept_results", "extras/checks/shrink.py",
     "json.dumps(ctx.words)", "json.dumps([ctx.class_files, ctx.words], sort_keys=True)"),
    ("L139", "One git process reads every file of the history the shrink rule looks at", SPEED,
     "test_one_git_process_reads_every_file_of_the_history", "extras/checks/shrink.py",
     '        if not re.search(r"[\\r\\n]", spec):', "        if False:"),
    ("L140", "That process gives the text `git show` gives: line endings, odd names, unreadable bytes, no such file", SPEED,
     "test_the_reading_process_answers_as_git_show_did", "extras/checks/shrink.py",
     '.replace("\\r\\n", "\\n").replace("\\r", "\\n")', ""),
    ("L141", "A repeated block gets one answer, whatever order its two files are read in", SPEED,
     "test_a_repeated_block_is_found_whatever_order_its_files_come_in", "extras/checks/shrink.py",
     "for q in sorted({a, b})}", "for q in {a, b}}"),
]

HEADER = ("# The lean core's approved list\n\nEach row is a behaviour of the lean core, the test that guards it, and the "
          "break that proves the test bites (a patch to the core, applied to a throwaway copy by "
          "`python tools/core_rows.py --prove`). Rows L0xx are the refuse list, L02x-L03x the upload gate and the note, "
          "L04x setup.\n\n| ID | Behaviour | Owner's words | Check | Break |\n|---|---|---|---|---|\n")


def patch_text(rid, path, old, new):
    with open(os.path.join(LEAN, path), encoding="utf-8") as f:
        before = f.read()
    if before.count(old) != 1:
        raise SystemExit("%s: the text to break appears %d times in %s" % (rid, before.count(old), path))
    after = before.replace(old, new)
    return "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), "a/" + path, "b/" + path))


def write():
    os.makedirs(os.path.join(LEAN, "breaks"), exist_ok=True)
    lines = []
    for rid, what, words, test, path, old, new in ROWS:
        with open(os.path.join(LEAN, "breaks", rid + ".patch"), "w", encoding="utf-8", newline="\n") as f:
            f.write(patch_text(rid, path, old, new))
        lines.append("| %s | %s | %s | %s | patch:breaks/%s.patch |" % (rid, what, words.replace("|", "/"), test, rid))
    with open(os.path.join(LEAN, "APPROVED.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(HEADER + "\n".join(lines) + "\n")
    print("wrote %d rows and their breaks" % len(ROWS))


def copy_kit(dst):
    for part in ("fg", "extras", "tests", "breaks", "tools"):
        shutil.copytree(os.path.join(LEAN, part), os.path.join(dst, part),
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def run_test(d, test):
    xml = os.path.join(d, "result.xml")
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--junitxml=" + xml, "tests", "-k", test],
                       cwd=d, capture_output=True, text=True)
    p.xml = xml
    return p.returncode == 0, p.stdout[-400:], p


def caught(p, test):
    """The named test ran and its own check failed (an assertion), not an error collecting, importing or setting it up:
    those prove nothing about the check."""
    import xml.etree.ElementTree as ET
    try:
        cases = [c for c in ET.parse(p.xml).iter("testcase") if c.get("name") == test]
    except (OSError, ET.ParseError):
        return False
    return p.returncode == 1 and any(f.get("message", "").startswith(("assert", "AssertionError"))
                                     for c in cases for f in c.iter("failure"))


def apply(d, rid):
    return subprocess.run(["git", "apply", "--unsafe-paths", "--directory=.", os.path.join(d, "breaks", rid + ".patch")],
                          cwd=d, capture_output=True, text=True)


def prove(ids):
    bad = 0
    for rid, what, words, test, path, old, new in ROWS:
        if ids and rid not in ids:
            continue
        with tempfile.TemporaryDirectory() as d:
            copy_kit(d)
            ok0, out0, _ = run_test(d, test)
            if not ok0:
                print("%s: ALREADY FAILING %s\n%s" % (rid, test, out0)); bad += 1; continue
            a = apply(d, rid)
            if a.returncode != 0:
                print("%s: BREAK DOESN'T FIT %s" % (rid, a.stderr[-300:])); bad += 1; continue
            ok1, out1, p1 = run_test(d, test)
            verdict = "HOLLOW: still passes with the break" if ok1 else "BITES" if caught(p1, test) else \
                "DIDN'T RUN TO ITS CHECK (an error, not the check failing):\n" + out1
            print("%s: %s  (%s)" % (rid, verdict, test))
            bad += verdict != "BITES"
    print("%d of %d rows bite" % (len([r for r in ROWS if not ids or r[0] in ids]) - bad,
                                  len([r for r in ROWS if not ids or r[0] in ids])))
    return 1 if bad else 0


def check():
    bad = []
    for rid, what, words, test, path, old, new in ROWS:
        with open(os.path.join(LEAN, "breaks", rid + ".patch"), encoding="utf-8") as f:
            if f.read() != patch_text(rid, path, old, new):
                bad.append(rid + ": its patch is out of date (python tools/core_rows.py --write)")
    with open(os.path.join(LEAN, "APPROVED.md"), encoding="utf-8") as f:
        if len(re.findall(r"^\| L\d{3} \|", f.read(), re.M)) != len(ROWS):
            bad.append("APPROVED.md doesn't match the list")
    print("\n".join(bad) or "every break applies; APPROVED.md matches")
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--write" in a:
        write()
    elif "--prove" in a:
        sys.exit(prove([x for x in a if x.startswith("L")]))
    elif "--check" in a:
        sys.exit(check())
    else:
        print(__doc__)
