"""Apply the reviewed CSV registry to a local tracker database. No network access."""
import argparse
import csv
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

REGISTRY = Path(__file__).with_name("sources.csv")
CATEGORIES = {"news", "models", "security", "legislation"}


def register(db, path=REGISTRY):
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    if not rows or len({r["key"] for r in rows}) != len(rows):
        raise ValueError("Registry is empty or repeats a key")
    db.execute("PRAGMA foreign_keys=ON")
    if db.execute("PRAGMA user_version").fetchone()[0] != 1:
        raise ValueError("Import the tracker archive first")
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS source_registry(
            key TEXT PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES sources(source_id),
            name TEXT NOT NULL, url TEXT NOT NULL UNIQUE,
            access TEXT NOT NULL CHECK(access IN ('rss','atom','manual')),
            authority TEXT NOT NULL CHECK(authority IN ('vendor','government','research','reporting','community')),
            review_rule TEXT NOT NULL, checked_on TEXT NOT NULL,
            active INTEGER NOT NULL CHECK(active IN (0,1))
        ) STRICT""")
        db.execute("""CREATE TABLE IF NOT EXISTS source_topics(
            key TEXT NOT NULL REFERENCES source_registry(key),
            category TEXT NOT NULL CHECK(category IN ('news','models','security','legislation')),
            PRIMARY KEY(key,category)
        ) STRICT""")
        # Missing entries are retired without removing historical citations.
        db.execute("UPDATE source_registry SET active=0")
        for r in rows:
            if None in r or not all(v and v.strip() for v in r.values()):
                raise ValueError("Malformed or empty registry field")
            url = urlsplit(r["url"])
            host = r["host"]
            if (url.scheme != "https" or not url.hostname or url.username is not None
                    or url.port is not None or not (url.hostname == host or url.hostname.endswith("." + host))
                    or url.query or url.fragment or any(c.isspace() for c in r["url"])):
                raise ValueError("Invalid endpoint for " + r["key"])
            if date.fromisoformat(r["checked_on"]).isoformat() != r["checked_on"]:
                raise ValueError("Expected ISO date")
            topics = r["categories"].split()
            if not set(topics) <= CATEGORIES:
                raise ValueError("Unknown category")
            db.execute("INSERT INTO sources(host) VALUES (?) ON CONFLICT(host) DO NOTHING", (host,))
            db.execute("""INSERT INTO source_registry
                SELECT :key,source_id,:name,:url,:access,:authority,:review_rule,:checked_on,1
                FROM sources WHERE host=:host
                ON CONFLICT(key) DO UPDATE SET source_id=excluded.source_id,
                name=excluded.name,url=excluded.url,access=excluded.access,
                authority=excluded.authority,review_rule=excluded.review_rule,
                checked_on=excluded.checked_on,active=1""", r)
            db.execute("DELETE FROM source_topics WHERE key=?", (r["key"],))
            db.executemany("INSERT INTO source_topics VALUES (?,?)", [(r["key"], t) for t in topics])
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Broken reference")
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=rw", uri=True)) as db:
        print(register(db), "registered channels. Collection is off.")
