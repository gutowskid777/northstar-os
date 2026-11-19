#!/usr/bin/env python3
"""dump_imessage.py: source tier 4. iMessage, Mac only, read only.

Opens ~/Library/Messages/chat.db read-only (the file can never be changed by this script). One-to-one threads only;
group chats stay off unless the settings turn them on. To keep a first run small it reads only the top 40 people by
message count, only the last 12 months, and only the people ticked in the pick file:
  brain/knowledge/_build/imessage-pick.md   (private, gitignored; untick a line or add "= Name" to name someone)
Writes one file per person per month to brain/knowledge/_raw/imessage/<person>/<yyyy-mm>.txt. A month is rewritten
only when it has new messages, so a rerun only costs what is new.

Usage:
  python3 packs/footprint/tools/dump_imessage.py [--top 40] [--since 12] [--groups]            dump
  python3 packs/footprint/tools/dump_imessage.py --estimate [--top 40] [--since 12]           counts only, writes nothing
  python3 packs/footprint/tools/dump_imessage.py --pick                                       (re)write the pick file only
Needs Full Disk Access for the app you run it in (macOS guards the Messages folder). The error says how.
Test hook: NORTHSTAR_CHAT_DB=<file> reads that database instead.
"""
import argparse
import collections
import datetime as dt
import os
import pathlib
import re
import sqlite3
import sys

from common import BUILD, RAW, ensure_dirs, estimate_line, load_json, log, save_json, settings, slug, write_raw

OUT = RAW / "imessage"
STATE = BUILD / "dump-imessage-state.json"
PICK = BUILD / "imessage-pick.md"
APPLE_EPOCH = dt.datetime(2001, 1, 1)

FDA_HELP = """iMessage could not be read: macOS blocks the Messages folder until you allow it.
Fix: open System Settings, then Privacy & Security, then Full Disk Access. Switch on the app you run Claude in
(Terminal, iTerm, or the Claude app). If it is not in the list, press +, pick it from Applications, then switch it on.
Quit and reopen that app, then run this again. This only lets it read; the script opens the file read-only."""


def db_path():
    if os.environ.get("NORTHSTAR_CHAT_DB"):
        return pathlib.Path(os.environ["NORTHSTAR_CHAT_DB"])
    if sys.platform != "darwin":
        raise SystemExit("imessage: iMessage only exists on a Mac. This source is off on this computer.")
    return pathlib.Path.home() / "Library" / "Messages" / "chat.db"


def connect():
    p = db_path()
    if not p.exists():
        raise SystemExit(f"imessage: no Messages database at {p}. Is Messages set up on this Mac?")
    try:
        conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        conn.execute("select count(*) from message").fetchone()
    except sqlite3.Error as e:
        msg = str(e).lower()
        if "unable to open" in msg or "authorization" in msg or "not authorized" in msg or "operation not permitted" in msg:
            raise SystemExit(FDA_HELP)
        raise SystemExit(f"imessage: could not read the Messages database ({e}).")
    return conn


def when(raw):
    if raw is None:
        return None
    raw = int(raw)
    secs = raw / 1e9 if raw > 10**11 else raw          # newer macOS stores nanoseconds, older stores seconds
    return APPLE_EPOCH + dt.timedelta(seconds=secs)


def decode_body(blob):
    """Best effort: the text inside an attributedBody blob (newer macOS leaves message.text empty)."""
    if not blob:
        return None
    try:
        i = blob.index(b"NSString")
        rest = blob[i + 8:]
        j = rest.index(b"+")
        rest = rest[j + 1:]
        n = rest[0]
        if n == 0x81:
            n = int.from_bytes(rest[1:3], "little")
            rest = rest[3:]
        else:
            rest = rest[1:]
        return rest[:n].decode("utf-8", "replace")
    except (ValueError, IndexError):
        return None


def columns(conn, table):
    return {r[1] for r in conn.execute(f"pragma table_info({table})")}


def threads(conn, since, groups):
    """[(chat_id, handle, display_name, count)] for one-to-one chats (and groups if asked), busiest first."""
    cols = columns(conn, "chat")
    style = "c.style" if "style" in cols else "NULL"
    rows = conn.execute(f"""
        select c.ROWID, c.chat_identifier, coalesce(c.display_name, ''), {style},
               (select count(*) from chat_handle_join chj where chj.chat_id = c.ROWID) as members,
               count(m.ROWID)
        from chat c
        join chat_message_join cmj on cmj.chat_id = c.ROWID
        join message m on m.ROWID = cmj.message_id
        where m.date >= ? or m.date >= ?
        group by c.ROWID""", (since["ns"], since["s"])).fetchall()
    out = []
    for cid, ident, name, st, members, n in rows:
        is_group = (st == 43) if st is not None else members > 1
        if is_group and not groups:
            continue
        out.append((cid, ident, name, n))
    out.sort(key=lambda r: -r[3])
    return out


def contact_names():
    """Best effort names from the Mac's Contacts database (read-only). Empty when not readable."""
    names = {}
    if os.environ.get("NORTHSTAR_CHAT_DB") or sys.platform != "darwin":
        return names
    base = pathlib.Path.home() / "Library" / "Application Support" / "AddressBook"
    for db in list(base.glob("Sources/*/AddressBook-v22.abcddb")) + [base / "AddressBook-v22.abcddb"]:
        try:
            c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            for first, last, num in c.execute("""select r.ZFIRSTNAME, r.ZLASTNAME, p.ZFULLNUMBER from ZABCDRECORD r
                                                  join ZABCDPHONENUMBER p on p.ZOWNER = r.Z_PK"""):
                digits = re.sub(r"\D", "", num or "")[-10:]
                if digits:
                    names[digits] = " ".join(x for x in (first, last) if x)
            for first, last, addr in c.execute("""select r.ZFIRSTNAME, r.ZLASTNAME, e.ZADDRESS from ZABCDRECORD r
                                                   join ZABCDEMAILADDRESS e on e.ZOWNER = r.Z_PK"""):
                if addr:
                    names[addr.lower()] = " ".join(x for x in (first, last) if x)
            c.close()
        except sqlite3.Error:
            continue
    return names


def name_for(ident, display, names):
    if display:
        return display
    key = ident.lower() if "@" in ident else re.sub(r"\D", "", ident)[-10:]
    return names.get(key) or ident


def read_pick():
    """{handle: (ticked, name)} from the pick file."""
    out = {}
    if not PICK.exists():
        return out
    for line in PICK.read_text(encoding="utf-8").splitlines():
        m = re.match(r"- \[( |x|X)\] (\S+)(?: = ([^·]+?))?\s*(?:·.*)?$", line.strip())
        if m:
            out[m.group(2)] = (m.group(1).lower() == "x", (m.group(3) or "").strip())
    return out


def write_pick(rows, names, top):
    old = read_pick()
    lines = ["# iMessage pick file (private: never committed)",
             f"# The top {top} one-to-one threads by message count. Only ticked lines [x] are read.",
             "# Untick someone to skip them. Add \" = Name\" after the handle to give a name.", ""]
    for cid, ident, display, n in rows:
        ticked, nm = old.get(ident, (True, ""))
        nm = nm or name_for(ident, display, names)
        lines.append(f"- [{'x' if ticked else ' '}] {ident}" + (f" = {nm}" if nm and nm != ident else "")
                     + f" · {n:,} messages")
    PICK.parent.mkdir(parents=True, exist_ok=True)
    PICK.write_text("\n".join(lines) + "\n", encoding="utf-8")


def messages(conn, cid, since, after_rowid=0):
    has_body = "attributedBody" in columns(conn, "message")
    body = "m.attributedBody" if has_body else "NULL"
    q = f"""select m.ROWID, m.date, m.is_from_me, m.text, {body} from message m
            join chat_message_join cmj on cmj.message_id = m.ROWID
            where cmj.chat_id = ? and (m.date >= ? or m.date >= ?) and m.ROWID > ? order by m.date"""
    for rowid, d, me, text, blob in conn.execute(q, (cid, since["ns"], since["s"], after_rowid)):
        t = text if text else decode_body(blob)
        if t and t.strip() and t.strip() != "￼":
            yield rowid, when(d), bool(me), t.replace("\n", " ").strip()


def since_bounds(months):
    start = dt.datetime.now() - dt.timedelta(days=int(months * 30.44))
    secs = (start - APPLE_EPOCH).total_seconds()
    return {"ns": int(secs * 1e9), "s": int(secs) if secs < 10**11 else 0, "start": start}


def main():
    st = settings()["imessage"]
    ap = argparse.ArgumentParser(description="Dump one-to-one iMessage threads for the knowledge brain (Mac only).")
    ap.add_argument("--estimate", action="store_true", help="print counts and size, write nothing")
    ap.add_argument("--pick", action="store_true", help="only (re)write the pick file")
    ap.add_argument("--top", type=int, default=st.get("top", 40), help="how many people, busiest first (default 40)")
    ap.add_argument("--since", type=int, default=st.get("since_months", 12), help="months back (default 12)")
    ap.add_argument("--groups", action="store_true", default=bool(st.get("groups")), help="include group chats")
    a = ap.parse_args()
    since = since_bounds(a.since)
    # seconds-era databases: compare against the seconds value only (the ns bound would match everything)
    conn = connect()
    sample = conn.execute("select max(date) from message").fetchone()[0] or 0
    if sample and sample < 10**11:
        since["ns"] = since["s"]
    else:
        since["s"] = since["ns"]
    rows = threads(conn, since, a.groups)[: a.top]
    names = contact_names()
    if a.estimate:
        n_msgs = chars = 0
        for cid, *_ in rows:
            for _, w, me, t in messages(conn, cid, since):
                n_msgs += 1
                chars += len(t) + 26
        print(estimate_line("imessage", [("people", len(rows)), ("messages", n_msgs)], chars)
              + f" (top {a.top} people, last {a.since} months, group chats {'on' if a.groups else 'off'})")
        return 0
    ensure_dirs()
    if a.pick or not PICK.exists():
        write_pick(rows, names, a.top)
        if a.pick:
            print(f"imessage: pick file written to {PICK}")
            return 0
    pick = read_pick()
    state = load_json(STATE, {"threads": {}})
    months_written = people = total = 0
    for cid, ident, display, n in rows:
        ticked, nm = pick.get(ident, (False, ""))
        if not ticked:
            continue
        name = nm or name_for(ident, display, names)
        folder = OUT / slug(name if name != ident else ident)
        last = state["threads"].get(ident, {}).get("last_rowid", 0)
        new = list(messages(conn, cid, since, last))
        if not new:
            continue
        people += 1
        touched = sorted({w.strftime("%Y-%m") for _, w, _, _ in new if w})
        by_month = collections.defaultdict(list)
        top_row = last
        for rowid, w, me, t in messages(conn, cid, since):
            top_row = max(top_row, rowid)
            if w and w.strftime("%Y-%m") in touched:
                by_month[w.strftime("%Y-%m")].append(f"{w:%Y-%m-%d %H:%M}  {'ME' if me else name}: {t}")
        for month in touched:
            body = by_month.get(month, [])
            head = (f"# imessage with {name}\n# month: {month}, {len(body)} messages\n"
                    f"# tag: imessage {slug(name)} {month}\n\n")
            if write_raw(folder / f"{month}.txt", head + "\n".join(body) + "\n"):
                months_written += 1
                total += len(body)
        state["threads"][ident] = {"last_rowid": top_row, "name": name}
    conn.close()
    state["_last_run"] = dt.datetime.now().isoformat(timespec="seconds")
    save_json(STATE, state)
    log(f"imessage: {people} people with new messages, {months_written} month files written ({total:,} messages)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
