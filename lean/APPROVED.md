# The lean core's approved list

Each row is a behaviour of the lean core, the test that guards it, and the break that proves the test bites (a patch to the core, applied to a throwaway copy by `python tools/core_rows.py --prove`). Rows L0xx are the refuse list, L02x-L03x the upload gate and the note, L04x setup.

| ID | Behaviour | Owner's words | Check | Break |
|---|---|---|---|---|
| L001 | Throwing away uncommitted work (reset --hard, checkout/restore over changed files, switch --discard-changes) is refused, and only when there is work to lose | "ok go ahead and start plan v2" (owner, 1 Dec 2026): refuse what can't be undone | test_discards_refused_only_when_there_is_work_to_lose | patch:breaks/L001.patch |
| L002 | Restoring a file that has no changes goes through, even when other files have changes | "Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1) | test_discard_of_a_clean_file_goes_through | patch:breaks/L002.patch |
| L003 | clean -f, stash drop/clear, branch -D, reflog expire, gc --prune=now and update-ref -d are refused | "ok go ahead and start plan v2" (owner, 1 Dec 2026): refuse what can't be undone | test_other_ways_of_losing_work | patch:breaks/L003.patch |
| L004 | A discard in a scratch or spare copy, not the project, goes through | "Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1) | test_scratch_copies_are_not_the_project | patch:breaks/L004.patch |
| L005 | Forced, mirror, deleting and no-verify uploads are refused | "Every spelling" (pass lines, 8 Nov), as F001 | test_forced_and_unchecked_uploads | patch:breaks/L005.patch |
| L006 | Re-pointing git's checks (core.hooksPath) is refused | Outside critique: admin rights on GitHub (owner, 9 Nov), as F053 | test_forced_and_unchecked_uploads | patch:breaks/L006.patch |
| L007 | Reading or changing the GitHub logins, merging with --admin and changing GitHub's protection are refused | Plan 2 merge C, as F463 and F053 | test_github_logins_and_settings | patch:breaks/L007.patch |
| L008 | Deleting the project, its .git folder, a drive or a home folder is refused | "ok go ahead and start plan v2" (owner, 1 Dec 2026): refuse what can't be undone | test_deleting_the_project_or_a_drive | patch:breaks/L008.patch |
| L009 | The kit's installed copy, the AI tool's settings and git's hooks folder are the owner's (editing tools and plain shell writes) | "Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1) | test_kit_and_settings_are_the_owners | patch:breaks/L009.patch |
| L010 | Installing or updating the kit, and the owner's yes, are the owner's own steps | The game's first install of the merged kit, 13 Nov, as F351, F456, F508 | test_install_and_owner_yes_are_owner_steps | patch:breaks/L010.patch |
| L011 | No heavy job (the project's job_patterns) while a listed program runs | The game's PC, 12 Nov, as F228 | test_heavy_jobs_only_while_the_game_runs | patch:breaks/L011.patch |
| L012 | Here-document bodies are text, not commands | The game's PC, 19 Nov, as F496; "Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1) | test_heavy_jobs_only_while_the_game_runs | patch:breaks/L012.patch |
| L013 | Words in a read (grep, cat, ls, sed -n) are not packaging or a heavy job | "Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1) | test_packaging_words_in_a_read_are_not_packaging | patch:breaks/L013.patch |
| L014 | A broken settings file or a crash in the refuse list refuses (fails closed) | Owner, 11 Nov: "Yes get 1 done", as F165 | test_a_broken_settings_file_refuses | patch:breaks/L014.patch |
| L015 | The refuse list can be asked by hand (--check) | "Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1) | test_the_check_flag | patch:breaks/L015.patch |
| L020 | Only the exact commit that passed uploads | "The exact commit" (owner's gate rule, 4 Nov), as F002 | test_a_passing_commit_uploads_exactly_itself | patch:breaks/L020.patch |
| L021 | Failing tests upload nothing | "A missing check should stop, not pass" (owner 8 Nov), as F012 | test_failing_tests_upload_nothing | patch:breaks/L021.patch |
| L022 | Never from a folder with changes not committed, never to a protected branch, never forced | "main only through a PR", as F003 | test_never_from_a_dirty_folder_or_a_protected_branch | patch:breaks/L022.patch |
| L023 | A key or password in the upload stops it, before the tests run | Outside critique: add a secret scanner (owner, 9 Nov), as F051 | test_a_key_stops_the_upload_before_the_tests | patch:breaks/L023.patch |
| L024 | Words the project keeps out of commit messages stop the upload | "ok go ahead and start plan v2" (owner, 1 Dec 2026): refuse what can't be undone (the name check moves to the gate) | test_blocked_words_in_a_commit_message | patch:breaks/L024.patch |
| L025 | An approved row with no way to break it stops the upload | "Each check proven by breaking", as F005 | test_an_approved_row_with_no_break_stops_it | patch:breaks/L025.patch |
| L026 | An approved behaviour whose check didn't run stops the upload | "Nothing approved can quietly break", as F004 | test_an_approved_check_that_didnt_run_stops_it | patch:breaks/L026.patch |
| L027 | A change to a check that guards an approved behaviour waits for the owner's yes, given in their own terminal | "Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1): keep the approved-list stop | test_a_changed_approved_check_waits_for_the_owners_yes | patch:breaks/L027.patch |
| L028 | Any other weakened check is shown in the note and does not stop the upload | "Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1) | test_an_ordinary_weakened_test_is_shown_not_stopped | patch:breaks/L028.patch |
| L029 | git's pre-push hook refuses a commit that didn't pass the gate | "The exact commit", as F002 and F052 | test_prepush_refuses_a_commit_that_didnt_pass | patch:breaks/L029.patch |
| L030 | A pass written into the kit's book by hand is not trusted | owner's tool ideas, 13 Nov (Receipts), as F315 | test_a_hand_written_pass_is_not_trusted | patch:breaks/L030.patch |
| L031 | No tags, no deletes and no protected branch through the pre-push hook | "main only through a PR", as F003 | test_prepush_refuses_tags_deletes_and_protected | patch:breaks/L031.patch |
| L032 | Every gate run leaves a receipt; only PROVEN is green | owner's tool ideas, 13 Nov (Receipts), as F308 | test_every_gate_run_leaves_a_receipt | patch:breaks/L032.patch |
| L033 | If the folder changes while the checks run, nothing uploads | "The exact commit", as F002 | test_a_folder_changed_by_the_checks_uploads_nothing | patch:breaks/L033.patch |
| L034 | Tests that say they passed but wrote no report are not a pass | Godot test (9 Nov), as F090 | test_a_pass_with_no_test_report_is_not_a_pass | patch:breaks/L034.patch |
| L035 | The tests' pass line must be in their output when the project names one | "The exact commit", as F002 | test_the_pass_line_must_be_there | patch:breaks/L035.patch |
| L036 | The daily list is written for the owner's daily message | "Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1): a daily list as well as the merge note | test_the_daily_list | patch:breaks/L036.patch |
| L040 | Setup installs the copy that runs, the refuse list, the status line and git's pre-push hook | "Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1) | test_setup_installs_the_copy_that_runs_and_the_hooks | patch:breaks/L040.patch |
| L041 | Setup keeps the project's other hooks and replaces the full kit's | "Build lean, with the 4 changes" (owner, 1 Dec 2026, gate 1) | test_setup_keeps_other_hooks_and_replaces_the_old_kits | patch:breaks/L041.patch |
| L042 | One status line at session start | "ok go ahead and start plan v2" (owner, 1 Dec 2026): refuse what can't be undone: one line at session start | test_status_is_one_line | patch:breaks/L042.patch |
