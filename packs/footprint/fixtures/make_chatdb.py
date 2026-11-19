#!/usr/bin/env python3
"""make_chatdb.py: build a tiny fake Messages database (chat.db) for the tests. Every person and message is invented.

Usage: python3 packs/footprint/fixtures/make_chatdb.py <out.db>
Dates are set relative to today (days ago), so they always fall inside the default 12-month window.
The tables and columns are the minimum dump_imessage.py reads: handle, chat, chat_handle_join, chat_message_join,
message (ROWID, text, attributedBody, date in nanoseconds since 2001-01-01, is_from_me).
"""
import datetime as dt
import pathlib
import sqlite3
import sys

PEOPLE = [  # (handle, chat style 45 = one-to-one, 43 = group)
    ("+15550100101", 45), ("+15550100202", 45), ("marcus.hale@example.com", 45)]
MESSAGES = [
    # (chat index, days ago, from me, text)
    (0, 40, 0, "Hey, I can beta test the Trailmark export next week, send me a build"),
    (0, 40, 1, "Amazing, I will send it Monday"),
    (0, 39, 0, "Also I start the new job at the bike co-op on the 15th"),
    (0, 12, 1, "Export build is in your inbox"),
    (1, 30, 0, "Last night was fun"),
    (1, 30, 1, "Jordan and I kissed after the concert, still thinking about it"),
    (1, 29, 0, "Ha. Are we still on for climbing Thursday?"),
    (2, 20, 0, "Cabin is booked for August 14 to 17, you owe me 180"),
    (2, 20, 1, "Paying you back this week"),
    (3, 10, 0, "group chat message that must never be read"),
]


def ns(days_ago):
    t = dt.datetime.now() - dt.timedelta(days=days_ago)
    return int((t - dt.datetime(2001, 1, 1)).total_seconds() * 1e9)


def main(out):
    p = pathlib.Path(out)
    if p.exists():
        p.replace(p.with_suffix(".old"))
    c = sqlite3.connect(p)
    c.executescript("""
      create table handle (ROWID integer primary key, id text);
      create table chat (ROWID integer primary key, chat_identifier text, display_name text, style integer);
      create table chat_handle_join (chat_id integer, handle_id integer);
      create table chat_message_join (chat_id integer, message_id integer);
      create table message (ROWID integer primary key, text text, attributedBody blob, date integer,
                            is_from_me integer, handle_id integer);""")
    for i, (h, style) in enumerate(PEOPLE, 1):
        c.execute("insert into handle values (?, ?)", (i, h))
        c.execute("insert into chat values (?, ?, '', ?)", (i, h, style))
        c.execute("insert into chat_handle_join values (?, ?)", (i, i))
    c.execute("insert into chat values (4, 'chat-group-1', 'Climbing crew', 43)")
    for hid in (1, 2, 3):
        c.execute("insert into chat_handle_join values (4, ?)", (hid,))
    for rowid, (ci, days, me, text) in enumerate(MESSAGES, 1):
        body, txt = None, text
        if rowid == 3:     # newer macOS: text empty, words inside attributedBody
            txt = None
            raw = text.encode()
            body = b"\x04\x0bstreamtyped\x81\xe8\x03\x84\x01@\x84\x84\x84\x12NSAttributedString\x00\x84\x84\x08NSObject\x00\x85\x92\x84\x84\x84\x08NSString\x01\x94\x84\x01+" + bytes([len(raw)]) + raw + b"\x86"
        c.execute("insert into message values (?, ?, ?, ?, ?, ?)", (rowid, txt, body, ns(days), me, ci + 1))
        c.execute("insert into chat_message_join values (?, ?)", (ci + 1, rowid))
    c.commit()
    c.close()
    print(f"fake chat.db written: {p} ({len(MESSAGES)} messages, {len(PEOPLE)} one-to-one chats, 1 group chat)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "chat.db")
