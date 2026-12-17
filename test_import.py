"""Regression tests for the curated archive importer."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from import_archive import ROOT, load, read_archive


class ImportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.sqlite3"
        self.rows = read_archive(ROOT / "archive.js")
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.assertEqual(load(self.db, self.rows), len(self.rows))

    def test_repeat_on_disk(self):
        reopened = sqlite3.connect(self.path)
        self.addCleanup(reopened.close)
        self.assertEqual(load(reopened, self.rows), 0)
        self.assertEqual(reopened.total_changes, 0)
        saved = [dict(row) for row in reopened.execute("SELECT * FROM dashboard_records ORDER BY id")]
        self.assertEqual(saved, sorted(self.rows, key=lambda r: r["id"]))

    def test_conflict_rolls_back_batch(self):
        new = dict(self.rows[0], id="TEST-1", source_url="https://example.org/one", featured=False)
        conflict = dict(self.rows[1], title="Conflicting edit")
        before = list(self.db.iterdump())
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            load(self.db, [new, conflict])
        self.assertEqual(before, list(self.db.iterdump()))

    def test_preserve_unpublished_decision(self):
        self.db.execute("DELETE FROM publications WHERE event_id=?", (self.rows[0]["id"],))
        self.db.commit()
        with self.assertRaisesRegex(ValueError, "unpublished"):
            load(self.db, self.rows)
        self.assertEqual(self.db.execute("SELECT count(*) FROM publications").fetchone()[0], len(self.rows)-1)


if __name__ == "__main__":
    unittest.main()
