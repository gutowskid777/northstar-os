---
description: Close this chat cleanly so the files hold everything it learned
argument-hint: (no arguments)
---

# /retire

Execute `brain/routines/retire.md` exactly as written.

The spec is the single source of truth; this command only points at it. In short: re-read, flip the
queue rows this chat touched, file rows for anything asked but not rowed, one dated line in
`brain/history/decisions-YYYY-MM.md`, refresh the move only if it changed, commit the named paths,
then one line saying what changed.
