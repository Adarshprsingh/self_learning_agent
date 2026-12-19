"""Local, single-user study records. Each operation owns its connection."""

import sqlite3
from contextlib import closing, contextmanager
from datetime import date, timedelta

from . import config


@contextmanager
def database():
    # Reuse older databases in place, including SQLite sidecars.
    path = config.BASE_DIR / "fabson.sqlite3"
    for legacy in ("foxsan.sqlite3", "nova.sqlite3"):
        if not path.exists() and (config.BASE_DIR / legacy).exists():
            path = config.BASE_DIR / legacy
            break
    with closing(sqlite3.connect(path, timeout=10)) as db:
        db.row_factory = sqlite3.Row
        with db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version >= 2:
                yield db
                return
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            db.execute("""CREATE TABLE IF NOT EXISTS items(
                id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
                text TEXT NOT NULL, detail TEXT NOT NULL, done INTEGER DEFAULT 0,
                due TEXT DEFAULT '', level INTEGER DEFAULT 0)""")
            db.execute("CREATE INDEX IF NOT EXISTS item_kind ON items(kind,id)")
            if not version and config.NOTES_FILE.exists():
                db.executemany(
                    "INSERT INTO items(kind,text,detail) VALUES('notes',?,'')",
                    [
                        (line,)
                        for line in config.NOTES_FILE.read_text(
                            encoding="utf8"
                        ).splitlines()
                        if line.strip()
                    ],
                )
            if version < 2:
                db.execute("ALTER TABLE items ADD COLUMN trace TEXT DEFAULT ''")
                db.execute("PRAGMA user_version=2")
            db.commit()
            yield db


def records(kind):
    with database() as db:
        return [
            dict(row)
            for row in db.execute(
                "SELECT * FROM items WHERE kind=? ORDER BY id DESC", (kind,)
            )
        ]


def add(kind, text, detail="", trace=""):
    if not text.strip() or (kind == "cards" and not detail.strip()):
        raise ValueError("Missing text or answer")
    with database() as db:
        return db.execute(
            "INSERT INTO items(kind,text,detail,trace) VALUES(?,?,?,?)",
            (kind, text.strip(), detail.strip(), trace),
        ).lastrowid


def update(kind, key, action):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT level FROM items WHERE id=? AND kind=?", (key, kind)
        ).fetchone()
        if not row:
            return False
        if action == "delete":
            db.execute("DELETE FROM items WHERE id=?", (key,))
        elif action == "toggle" and kind == "tasks":
            db.execute("UPDATE items SET done=1-done WHERE id=?", (key,))
        elif kind == "cards" and action in ("again", "known"):
            level = min(6, row[0] + 1) if action == "known" else 0
            due = date.today() + timedelta(days=(0, 1, 3, 7, 14, 30, 60)[level])
            db.execute(
                "UPDATE items SET level=?,due=? WHERE id=?",
                (level, due.isoformat(), key),
            )
        else:
            raise ValueError("Invalid action")
        return True
