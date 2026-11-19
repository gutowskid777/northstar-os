# brain/connectors.md: which connectors this brain may use, and for what
# Written by /connect (.claude/commands/connect.md). Every connect routine reads this file before it touches a
# connector, through `python3 packs/connect/tools/connectors.py on <id>`. Edit it by running /connect again.
#
# A connector is an app you linked to Claude (Settings, then Connectors): Gmail, Google Calendar, Slack, Drive,
# Notion and so on. Only Claude inside a chat can use one. Nothing on this computer gets your password.

## The rule for every connector
Reading is the only standing permission. Nothing is ever sent, replied to, forwarded, drafted into your mailbox,
marked read, archived, labeled, moved, deleted, accepted, declined or changed in any way without a yes from you in
that same chat. A yes covers that one action, not the next one.

## Connectors
| id | status | tools look like | may read | used for | sends |
|---|---|---|---|---|---|
| (none yet) | off | | | run /connect to fill this table | never without a yes |

## Notes
- status is `on` or `off`. A routine skips any connector that is not `on` here.
- "may read" is the widest a routine reads: for mail, the last 7 days of the inbox plus your own sent mail for the
  voice profile; for a calendar, the next 7 days.
- An unknown connector gets a row once you say what it is for.
