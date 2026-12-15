"""Small SQLite IT asset register. Only this CLI changes the database."""
import argparse
import json
import re
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS asset(
 tag TEXT PRIMARY KEY,
 model TEXT NOT NULL,
 serial TEXT COLLATE NOCASE UNIQUE,
 custodian TEXT,
 lifecycle TEXT NOT NULL CHECK(lifecycle IN ('available','assigned','retired')),
 CHECK((custodian IS NOT NULL) = (lifecycle = 'assigned'))
);
CREATE TABLE IF NOT EXISTS asset_event(
 id INTEGER PRIMARY KEY,
 tag TEXT NOT NULL REFERENCES asset(tag),
 occurred_at TEXT NOT NULL, event TEXT NOT NULL, custodian TEXT
);
"""

def tag_value(raw):
    value = raw.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{0,31}", value):
        raise ValueError("asset tag needs 1–32 letters, digits, dots, underscores or hyphens")
    return value

def field(raw, label, limit=160):
    value = raw.strip() if isinstance(raw, str) else ""
    if not value or len(value) > limit or any(ord(c) < 32 for c in value):
        raise ValueError(f"{label} must contain 1–{limit} printable characters")
    return value

def setup(db):
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)

def add(db, tag, model, serial=None):
    tag = tag_value(tag)
    model = field(model, "model")
    serial = field(serial, "serial") if serial is not None else None
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO asset VALUES (?, ?, ?, NULL, 'available')", (tag, model, serial))
            record(db, tag, "registered", None)
    except sqlite3.IntegrityError as exc:
        raise ValueError("that tag or serial is already registered") from exc
    return tag

def record(db, tag, event, custodian):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    db.execute("INSERT INTO asset_event(tag, occurred_at, event, custodian) VALUES (?, ?, ?, ?)",
               (tag, now, event, custodian))

def transition(db, tag, action, custodian=None):
    tag = tag_value(tag)
    rules = {"assign": ("available", "assigned", "assigned"),
             "check-in": ("assigned", "available", "checked_in"),
             "retire": ("available", "retired", "retired")}
    if action not in rules:
        raise ValueError("unknown action")
    required, next_state, event = rules[action]
    custodian = field(custodian, "custodian") if action == "assign" else None
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT lifecycle, custodian FROM asset WHERE tag=?", (tag,)).fetchone()
        if old is None:
            raise ValueError(f"unknown asset: {tag}")
        if old["lifecycle"] != required:
            raise ValueError(f"{action} needs an {required} asset; {tag} is {old['lifecycle']}")
        db.execute("UPDATE asset SET lifecycle=?, custodian=? WHERE tag=?", (next_state, custodian, tag))
        record(db, tag, event, old["custodian"] if action == "check-in" else custodian)

def list_assets(db, lifecycle=None):
    query = "SELECT * FROM asset"
    return [dict(r) for r in db.execute(query + (" WHERE lifecycle=? ORDER BY tag" if lifecycle else " ORDER BY tag"),
                                       (lifecycle,) if lifecycle else ())]

def history(db, tag):
    tag = tag_value(tag)
    if db.execute("SELECT tag FROM asset WHERE tag=?", (tag,)).fetchone() is None:
        raise ValueError(f"unknown asset: {tag}")
    return [dict(r) for r in db.execute(
        "SELECT occurred_at, event, custodian FROM asset_event WHERE tag=? ORDER BY id", (tag,))]

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="assets.sqlite3", help="local database path")
    actions = parser.add_subparsers(dest="action", required=True)
    register = actions.add_parser("add")
    register.add_argument("tag")
    register.add_argument("model")
    register.add_argument("--serial")
    for action in ("assign", "check-in", "retire", "history"):
        command = actions.add_parser(action)
        command.add_argument("tag")
        if action == "assign":
            command.add_argument("custodian", help="prefer a team name or staff ID")
    actions.add_parser("list").add_argument("--state", choices=["available", "assigned", "retired"])
    args = parser.parse_args(argv)
    try:
        with closing(sqlite3.connect(args.db)) as db:
            setup(db)
            if args.action == "add":
                print(f"Registered {add(db, args.tag, args.model, args.serial)}")
            elif args.action in {"list", "history"}:
                rows = list_assets(db, args.state) if args.action == "list" else history(db, args.tag)
                print(json.dumps(rows, indent=2, ensure_ascii=False))
            else:
                transition(db, args.tag, args.action, getattr(args, "custodian", None))
                print(f"{args.action}: {tag_value(args.tag)}")
    except (sqlite3.Error, ValueError) as exc:
        print(f"asset register: {exc}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
