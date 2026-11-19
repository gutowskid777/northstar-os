# Routine: retire (the end of a chat)
# STATUS: ACTIVE
# Trigger: the user says "retire", or you would otherwise recommend it: the move this chat was opened
# for has shipped, nothing waits on the user, or the chat is degrading (vaguer answers, the same files
# re-read). Do it unprompted. The user should never be the one who has to pull this trigger.
# Writes: brain/queue.json, brain/history/decisions-YYYY-MM.md, brain/your-move.md and the YOUR MOVE
# block of brain/brain-state.md (only if the move changed). Then one commit of those named paths.

A chat is a window onto the files. Retiring closes the window after making sure the files hold
everything the chat learned, so the next chat starts from the truth instead of from memory.

## Steps

1. **Re-read before writing.** Open `brain/queue.json`, `brain/your-move.md` and `brain/brain-state.md`
   fresh. Another chat may have changed them since this one started.
2. **Flip the rows this chat touched.** For each row the work moved: set `status` (done, doing,
   blocked, killed), set `updated` to today, and set `verified_by` to the proof (a file path, a commit,
   a URL). Merge by `id`; never rewrite the file from memory. Keep `_meta.count` equal to the row count.
3. **File what was asked but never rowed.** Scan the chat for every ask, idea and open decision. Each
   one without a row gets one now: a short slug `id`, the user's own words in `verbatim`, today's date.
   Ideas go in as `parked`.
4. **One dated line in history.** Append to `brain/history/decisions-YYYY-MM.md` (this month; create
   it if missing): `- YYYY-MM-DD <what was decided or shipped, one line>`. Long reasoning, if any,
   goes under it, and the related row ends with `FULL REASONING: brain/history/decisions-YYYY-MM.md`.
5. **Refresh the move, only if it changed.** If the live move shipped or the ranking moved, rewrite
   `brain/your-move.md` (line `1. ` is the move) per `brain/routines/your-move-refresh.md`, and the
   YOUR MOVE block of `brain/brain-state.md`, within the 150-line cap. Otherwise leave both alone.
6. **Commit your named paths.** Stage only the files this retire wrote, by name, for example
   `git add brain/queue.json brain/history/decisions-2026-11.md` and commit with a one-line message.
   Never `git commit -am`: other chats may have files in flight. Never push as part of a retire.
   If the guard blocks the commit, its message says what is wrong and the one-line fix: fix it, retry.
7. **Say what changed, in one line.** For example: "Retired: 2 rows done, 1 new idea parked, move
   unchanged." Nothing else.

## What this routine must not do

- Start new work. A retire that finds a next thing to build is not a retire.
- Rotate the queue or tidy unrelated files. That belongs to the weekly review.
- Push, deploy or send anything.
