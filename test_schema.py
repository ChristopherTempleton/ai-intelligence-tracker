"""Exercise schema.sql against temporary in-memory data. No files are imported permanently."""
import json
import sqlite3
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent


class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        self.assertEqual(self.db.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        js = (ROOT / "archive.js").read_text(encoding="utf-8").strip()
        self.records = json.loads(js.split("=", 1)[1].strip().rstrip(";"))
        for r in sorted(self.records, key=lambda row: (row["id"] != "NEW-001", row["id"])):
            host = urlsplit(r["source_url"]).hostname
            self.db.execute("INSERT INTO sources(host) VALUES (?) ON CONFLICT DO NOTHING", (host,))
            document = self.db.execute(
                """INSERT INTO documents(source_id, canonical_url, credit)
                   SELECT source_id, ?, ? FROM sources WHERE host = ?""",
                (r["source_url"], r["source"], host)).lastrowid
            area, _, action = r["type"].rpartition(" · ")
            self.db.execute(
                """INSERT INTO events(event_id, category, event_type, jurisdiction,
                                      title, summary, catalog_date) VALUES (?,?,?,?,?,?,?)""",
                (r["id"], r["category"], action, area or None, r["title"], r["summary"], r["date"]))
            self.db.execute("INSERT INTO event_documents VALUES (?,?)", (r["id"], document))
            self.db.execute("INSERT INTO publications VALUES (?,?,?)", (r["id"], document, r["featured"]))

    def test_round_trip(self):
        result = [dict(row) for row in self.db.execute("SELECT * FROM dashboard_records ORDER BY id")]
        for row in result:
            row["featured"] = bool(row["featured"])
        self.assertEqual(result, sorted(self.records, key=lambda r: r["id"]))
        self.assertEqual(self.db.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_evidence_and_review(self):
        self.db.execute("INSERT INTO event_documents VALUES ('NEW-001', 2)")
        self.assertEqual(self.db.execute("SELECT count(*) FROM dashboard_records").fetchone()[0],
                         len(self.records))
        self.db.execute("DELETE FROM publications WHERE event_id='NEW-001'")
        self.assertIsNone(self.db.execute("SELECT * FROM dashboard_records WHERE id='NEW-001'").fetchone())
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM event_documents WHERE event_id='NEW-001'").fetchone()[0], 2)

    def test_invalid_changes(self):
        for sql in [
            "UPDATE events SET category='other' WHERE event_id='NEW-001'",
            "UPDATE events SET catalog_date='2025-02-29' WHERE event_id='NEW-001'",
            "UPDATE documents SET published_on='unknown' WHERE document_id=1",
            "UPDATE events SET occurred_on='2024-13-01' WHERE event_id='NEW-001'",
            "UPDATE publications SET featured=1 WHERE featured=0",
            "INSERT INTO publications VALUES ('missing',1,0)",
            "UPDATE publications SET primary_document_id=2 WHERE event_id='NEW-001'",
            "DELETE FROM event_documents WHERE event_id='NEW-001'",
            "INSERT INTO event_documents SELECT * FROM event_documents LIMIT 1",
            "INSERT INTO documents(source_id,canonical_url,credit) SELECT source_id,canonical_url,credit FROM documents LIMIT 1",
        ]:
            with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                self.db.execute(sql)


if __name__ == "__main__":
    unittest.main()
