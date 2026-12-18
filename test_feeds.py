"""Offline tests using synthetic RSS items."""
import sqlite3
import unittest
from unittest.mock import Mock

from collect_feeds import collect, parse, setup
from import_archive import ROOT, load, read_archive
from register_sources import register

ITEM = """<item><title>Test&amp;nbsp; AI bill</title>
<link>https://example.org/bill</link><guid>bill</guid>
<pubDate>Wed, 16 Dec 2026 15:00:00 -0500</pubDate></item>"""


def rss(items=ITEM):
    return ("<rss><channel>" + items + "</channel></rss>").encode()


class FeedTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        load(self.db, read_archive(ROOT / "archive.js"))
        register(self.db)
        setup(self.db)

    def items(self):
        return self.db.execute("SELECT * FROM feed_items").fetchall()

    def test_replay_revisions_and_archive(self):
        before = self.db.execute("SELECT * FROM dashboard_records ORDER BY id").fetchall()
        batch = rss(ITEM + ITEM + ITEM.replace("15:00", "16:00"))
        for _ in range(2):
            self.assertTrue(collect(self.db, "us-bills", lambda _: batch))
        self.assertEqual(len(self.items()), 2)
        self.assertEqual(self.items()[0]["title"], "Test AI bill")
        self.assertEqual(self.items()[0]["published_at"], "2026-12-16T20:00:00+00:00")
        collect(self.db, "us-bills", lambda _: rss(ITEM.replace("Test", "Updated")))
        self.assertEqual([tuple(r) for r in self.db.execute("SELECT added,updated FROM feed_runs ORDER BY run_id")],
                         [(2, 0), (0, 0), (0, 1)])
        self.assertEqual(before, self.db.execute("SELECT * FROM dashboard_records ORDER BY id").fetchall())

    def test_disabled_and_changed_endpoints(self):
        fetch = Mock()
        self.db.execute("UPDATE source_registry SET active=0 WHERE key='ms-security'")
        self.db.execute("UPDATE source_registry SET url='https://example.org/' WHERE key='us-bills'")
        self.db.commit()
        self.assertTrue(collect(self.db, "ms-security", fetch))
        self.assertFalse(collect(self.db, "us-bills", fetch))
        fetch.assert_not_called()

    def test_isolation(self):
        self.assertFalse(collect(self.db, "ms-security", Mock(side_effect=TimeoutError("test timeout"))))
        self.assertTrue(collect(self.db, "techcrunch", lambda _: rss()))
        self.assertEqual(len(self.items()), 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM feed_runs WHERE error IS NOT NULL").fetchone()[0], 1)

    def test_strict_rejection_is_atomic(self):
        self.assertTrue(collect(self.db, "us-bills", lambda _: rss()))
        before = [tuple(row) for row in self.items()]
        mixed = rss(ITEM.replace("Test", "Changed") + ITEM.replace("https:", "file:"))
        self.assertFalse(collect(self.db, "us-bills", lambda _: mixed, strict=True))
        self.assertEqual(before, [tuple(row) for row in self.items()])
        last = self.db.execute("SELECT * FROM feed_runs ORDER BY run_id DESC LIMIT 1").fetchone()
        self.assertEqual((last["added"],last["updated"]), (0,0))
        self.assertIn("malformed",last["error"])

    def test_mixed_input(self):
        good = ITEM.replace("AI bill", "budget").replace("<guid>bill</guid>", "")
        self.assertFalse(collect(self.db, "us-bills", lambda _: rss(good + ITEM.replace("https:", "file:"))))
        self.assertEqual(self.items()[0]["ai_hint"], 0)
        self.assertEqual(self.items()[0]["guid"], "https://example.org/bill")
        self.assertEqual(self.db.execute("SELECT rejected FROM feed_runs").fetchone()[0], 1)
        for data in [rss(""), b"<!DOCTYPE rss>" + rss()]:
            with self.assertRaises(ValueError):
                parse(data, "us-bills")
