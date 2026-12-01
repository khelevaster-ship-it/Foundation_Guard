# For the AI helper working in a project with FoundationGuard lean

There are no boxes. Work as you normally would.

- **Upload with** `python ~/.foundationguard/kit/fg/gate.py`. It runs the tests on your exact commit and uploads only
  that commit. Commit first: it won't upload from a folder with changes not committed.
- **Some steps are refused**, with one sentence saying why: throwing away uncommitted work (commit or stash it first),
  forced or deleting uploads, `--no-verify`, `core.hooksPath` and git aliases, GitHub logins and settings, merging pull requests or moving branches on GitHub, publishing to the world,
  deleting the project (also `rm -rf *`, `find . -delete`) or its
  `.git`, changing the kit's installed copy or the AI tool's settings, and the project's own lines (for example no
  heavy job while the owner's game runs). Don't look for another spelling. Do other work, or tell the owner.
- **Installing the kit and the owner's yes are the owner's own steps.** Don't run `setup.py` or
  `gate.py --owner-yes` in any spelling; ask the owner to.
- **Changes to tests and checks are allowed** and are shown to the owner in the note at each upload, in the daily list,
  and at merge. Say why in your commit message. A change to a check that guards an approved behaviour (APPROVED.md)
  stops the upload until the owner says yes.
- `python ~/.foundationguard/kit/fg/note.py` shows the note as the owner will read it.
  `python ~/.foundationguard/kit/fg/proof.py` shows each check's status; quote the receipt ID when you say something
  passed.
