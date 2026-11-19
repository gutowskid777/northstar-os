# Routine: Your Move refresh
# STATUS: ACTIVE
# Trigger: /move, "what's my move", or a retire where the move changed
# Writes: brain/your-move.md, the YOUR MOVE block in brain/brain-state.md

Regenerates the one-screen answer to "what should I do next". The per-turn hook and the dashboard
both read line `1. ` of `brain/your-move.md`, so that line must stay a single line.

## Steps

1. Re-read `brain/goals.md`, `brain/brain-state.md` and the open rows in `brain/queue.json`. Build
   from the files, never from what you remember of the chat.
2. Run `python3 brain/tools/queue-rank.py --top 6` for the scored list.
3. Pick ONE top move: the highest-leverage next action, tied to this season's #1 unless a dated
   obligation is due sooner.
4. Write `brain/your-move.md` in this exact shape (keep its header lines):

```
1. <the one move, one line>

Why now: <one line, tied to a goal in brain/goals.md>

Next:
2. <project>: <next action>
3. <project>: <next action>
4. <project>: <next action>

Drift flag: <what you are at risk of over-investing in right now, or "none, current work is on the #1">
```

5. Copy the move and its "Why now" line into the YOUR MOVE block of `brain/brain-state.md`, within
   its 150-line cap.

## Rules

- **One top move.** Two top moves is zero top moves.
- **The drift flag is mandatory.** "None" is a valid answer and must be said. An omitted flag reads
  like a clean bill of health.
- **Next stays at three or four lines.** It is a shortlist, not the queue.
- **Every move traces to a goal.** A move that ties to nothing in `goals.md` is the finding: say so
  instead of laundering it into the list.
