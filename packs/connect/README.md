# Connect pack

Gmail, Google Calendar, Slack and any other connector you linked to Claude, working for you each day:

- **Needs you.** The few mail threads and Slack messages where a real person is waiting on you. Never newsletters,
  receipts or automated mail. Who and one line each, never the message itself.
- **The week.** The next 7 days of your calendar, with a clash check: two things at once, or an exam or due date
  on a day that is already packed.
- **School notices.** With the student pack on: a grade posted, a file added, an announcement, a due date moved.
- **Your voice.** Once, then monthly: a profile of how you write, learned from 30 to 50 emails you sent, so a draft
  under your name sounds like you. You approve five examples before it is saved. It is for email and messages,
  not essays.

Install it with `/connect` in a chat. It finds the connectors you have, says what each would do, and asks which
to turn on.

## The one rule
Reading is the only standing permission. Nothing is ever sent, replied to, forwarded, marked read, archived or
changed without your yes in that chat. `brain/connectors.md` says so on every row.

## How it works
A connector is something only Claude inside a chat can use, so each job is a routine (a markdown file of steps
Claude follows) plus small tools that check and save what Claude found. No API keys and no timers: a job runs when
a chat opens and its due check says so, or when you ask.

| Job id | What | Cadence | Routine | Writes |
|---|---|---|---|---|
| `inbox-scan` | needs-you mail, school notices | daily | `routines/inbox-scan.md` | `dashboard/data/today/gmail.json` |
| `calendar` | the week, clash check | daily | `routines/calendar.md` | `dashboard/data/today/calendar.json` |
| `slack-scan` | needs-you DMs and mentions | daily | `routines/slack-scan.md` | `dashboard/data/today/slack.json` |
| `voice` | voice profile | manual, monthly | `routines/voice.md` | `brain/docs/voice.md` |

Any other connector: `routines/other-connectors.md` is the pattern for adding it as a source.

## Tools
- `python3 packs/connect/tools/today.py save <source> <file | ->`: checks a piece against the Today contract and
  saves it. Unknown keys are refused, long text is cut to one line, lists are capped.
- `python3 packs/connect/tools/today.py show`: the merged Today, in plain text. `clear <source>` empties a piece.
- `python3 packs/connect/tools/clash.py <piece | ->`: adds clash lines to a calendar piece.
- `python3 packs/connect/tools/connectors.py list` and `on <id>`: reads `brain/connectors.md`.
- `python3 packs/connect/install.py [--check | --remove]`.
- Tests: `bash packs/connect/fixtures/run-tests.sh` (offline, in a scratch copy of the repo).

## What has only been tested on fixtures
The routines run only inside a chat with real connectors, so they are checked by hand, not by the test script.
Tool names differ from one install to the next; the routines find tools by the connector's name.
