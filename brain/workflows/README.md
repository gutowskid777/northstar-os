# brain/workflows/: your own methods
# STATUS: ACTIVE

How you like a thing done, written down once so you never explain it a third time.

**The rule: the second time you explain how you like something done, it gets saved here.** The first
time is a preference in one chat. The second time is a method, and a method that lives only in chats
gets lost every time a chat closes.

## What belongs here

One file per method, named for the job: `writing-emails.md`, `weekly-planning.md`,
`code-review.md`, `studying-for-exams.md`. Each one is short:

```
# <the job>: how I do it
# STATUS: ACTIVE · Created: YYYY-MM-DD · Updated: YYYY-MM-DD

When this applies: <one line>
Steps:
1. ...
2. ...
Never: <the things that went wrong before>
```

## What does not belong here

- Reply style and pet peeves: those go in `brain/rules.local.md`.
- Facts about you: `brain/facts-core.md`.
- A project's own steps: that project's `context.md`.

## How a chat uses it

Before doing a job that has a file here, read that file and follow it. When the user corrects how a
job was done and a file exists, update the file in the same chat. When they explain a method for the
second time and no file exists, create one and say so in one line.
