import sqlite3
import tempfile
import unittest
from pathlib import Path

from import_archive import ROOT, load, read_archive
from register_sources import REGISTRY, register


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        load(self.db, read_archive(ROOT / "archive.js"))
        self.before = self.snapshot()
        register(self.db)

    def snapshot(self):
        return [tuple(row) for row in self.db.execute("SELECT * FROM dashboard_records ORDER BY id")]

    def test_registry(self):
        size = register(self.db)
        self.assertEqual(self.snapshot(), self.before)
        self.assertEqual(size, self.db.execute("SELECT count(*) FROM source_registry WHERE active").fetchone()[0])
        self.assertEqual(self.db.execute("""SELECT COUNT(DISTINCT category) FROM source_topics
            JOIN source_registry USING(key) WHERE active AND access IN ('rss','atom')""").fetchone()[0], 4)
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_atomic_failure(self):
        saved = list(self.db.iterdump())
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "invalid.csv"
            path.write_text(REGISTRY.read_text(encoding="utf-8").replace("https://api.congress.gov/",
                            "https://wrong.example/"), encoding="utf-8")
            with self.assertRaises(ValueError):
                register(self.db, path)
        self.assertEqual(saved, list(self.db.iterdump()))
