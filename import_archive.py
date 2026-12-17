"""Load the curated tracker archive into SQLite without overwriting existing research."""
import argparse
import json
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
FIELDS = {"id", "category", "date", "type", "source", "title", "summary", "source_url", "featured"}


def read_archive(path):
    text = path.read_text(encoding="utf-8").strip()
    if text.startswith("const archive = ") and text.endswith(";"):
        text = text[len("const archive = "):-1]
    rows = json.loads(text)
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty array")
    seen = set()
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict) or set(row) != FIELDS or type(row["featured"]) is not bool:
            raise ValueError(f"Invalid record structure at row {i}")
        for key in FIELDS - {"featured"}:
            if not isinstance(row[key], str) or not row[key].strip():
                raise ValueError(f"Invalid {key} at row {i}")
        if row["id"] in seen:
            raise ValueError(f"Repeated ID: {row['id']}")
        seen.add(row["id"])
        if date.fromisoformat(row["date"]).isoformat() != row["date"]:
            raise ValueError(f"Invalid catalog date at row {i}")
        url = urlsplit(row["source_url"])
        if (url.scheme != "https" or not url.hostname or "." not in url.hostname
                or url.username is not None or url.port is not None
                or any(c.isspace() for c in row["source_url"])):
            raise ValueError(f"Invalid source URL at row {i}")
    return rows


def load(db, rows):
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    if not db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
        db.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
    if db.execute("PRAGMA user_version").fetchone()[0] != 1:
        raise ValueError("Expected tracker schema version 1")
    added = 0
    with db:
        db.execute("BEGIN IMMEDIATE")
        for r in rows:
            eid = r["id"]
            if not db.execute("SELECT 1 FROM events WHERE event_id=?", (eid,)).fetchone():
                host = urlsplit(r["source_url"]).hostname
                db.execute("INSERT INTO sources(host) VALUES (?) ON CONFLICT(host) DO NOTHING", (host,))
                db.execute("""INSERT INTO documents(source_id, canonical_url, credit)
                              SELECT source_id, ?, ? FROM sources WHERE host=?
                              ON CONFLICT(canonical_url) DO NOTHING""",
                           (r["source_url"], r["source"], host))
                doc = db.execute("""SELECT document_id, host FROM documents JOIN sources USING(source_id)
                                    WHERE canonical_url=?""", (r["source_url"],)).fetchone()
                if doc["host"] != host:
                    raise ValueError(f"Source mismatch for {eid}")
                area, _, action = r["type"].rpartition(" · ")
                db.execute("""INSERT INTO events(event_id, category, event_type, jurisdiction,
                              title, summary, catalog_date) VALUES (?,?,?,?,?,?,?)""",
                           (eid, r["category"], action, area or None, r["title"], r["summary"], r["date"]))
                db.execute("INSERT INTO event_documents VALUES (?,?)", (eid, doc["document_id"]))
                db.execute("INSERT INTO publications VALUES (?,?,?)", (eid, doc["document_id"], r["featured"]))
                added += 1
            saved = db.execute("SELECT * FROM dashboard_records WHERE id=?", (eid,)).fetchone()
            if saved is None or dict(saved) != r:
                raise ValueError(f"Conflicting or unpublished record {eid}. Review before importing.")
        if db.execute("PRAGMA foreign_key_check").fetchone() or db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Database integrity check failed")
    return added


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--archive", type=Path, default=ROOT / "archive.js")
    args = parser.parse_args()
    records = read_archive(args.archive)
    with closing(sqlite3.connect(args.database)) as connection:
        inserted = load(connection, records)
        print(f"{inserted} added, {len(records) - inserted} unchanged. Integrity checks passed.")
