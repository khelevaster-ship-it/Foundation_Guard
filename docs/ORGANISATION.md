# Keeping the work organised (AI-made, Claude, 2026-12-01)

**For you, the person who owns the project.** This is how one owner who doesn't write code keeps several AI helpers
pointed the same way. None of it is enforced by the kit, and the kit never loads it into a helper's instructions. It
helps the kit because the kit can only check what is written down: a plan, a list of approved behaviours, a record of
what was decided. Take the parts that fit.

## One plan, in order
- **A single build queue** (one file, a line or two per item, in the order the work happens). Helpers take the next
  item; nothing starts out of order. A new idea or a found problem gets a line, and you place it.
- **Each item's detail lives in its own short file**, opened only when that item is worked on, so the plan stays short.
- **A changelog line for every finished item**, with the hours it really took. Real hours make the next estimate honest.

## Decisions written once, where helpers look
- **Ask for decisions as multiple choice**: one question, two to four options, one recommended, and what each option
  leads to. You answer with a tap, and the answer is kept with the question.
- **Behaviours you approve go in the approved list** with the check that guards each one (the kit's `APPROVED.md`).
- **Dated decisions win over old notes.** A helper compares a message's date with the changelog before acting on it.
- **Tried and dropped goes in a rejected list**, so the next helper doesn't try it again.

## One job per conversation
- **Each piece of work gets its own thread**, with a title that says the goal (not the step). A thread is open while
  someone owes a next step, and closed when the work has ended.
- **A coordinator routes; it doesn't build.** Builders work one item at a time and report a result, a blocker or a
  question, never a running commentary.
- **Handoffs quote the record.** When a conversation gets long, the next one starts from a short note that points at
  the plan, the changelog and the open questions; it never invents new instructions.

## Measure, don't guess
- **Every claim names what was checked**: a test run, a measurement, a link. "Should work" is not a result.
- **Plans mark how sure each part is**: backed by a source, by your own records, or only by judgment.
- **Before changing how the helpers are run, replay your own records** against the old and the new way, set the pass
  lines first, then try it for a week with a way back.
- **Outside reviews are welcome; check their sources** before acting on them.

## Keep memory small
- **A few living notes, one per subject**, instead of a new note per fact. An index line per note. Old notes are merged
  or archived, not left to contradict the new ones.
- **Save only what changes future work**: a standing preference, a correction, a decision. Not progress reports.
- **The repo's own files win** over any helper's memory. When they disagree, follow the repo and fix the note.

## Things that need a clock go on a scheduler
Models don't keep track of time. A daily list, a weekly report or a monthly review runs as a scheduled job, never as a
line in a list a helper is meant to remember.

See also [HABITS.md](HABITS.md): what to do yourself before you approve anything.
