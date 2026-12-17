import sqlite3
import unittest
from collect_feeds import setup
from import_archive import ROOT, load, read_archive
from register_sources import register
from process_feeds import process, canonical, classify


class ProcessingTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        load(self.db, read_archive(ROOT / "archive.js"))
        register(self.db)
        setup(self.db)

    def add(self, title, path, day, host="openai.com"):
        dt = f"2026-01-{day:02d}T01:00:00+00:00"
        self.db.execute("INSERT INTO feed_items VALUES (?,?,?,?,?,?,?,?,?)",
                        ("openai-news", path, dt, title, "https://"+host+"/"+path, "", 1, dt, dt))
        self.db.commit()

    def test_replay(self):
        self.add("Headline","item",1)
        self.add("Headline","item/?utm_source=abc",2)
        self.add("Different headline","item",3)
        # Keep the differing version and suppress only the matching repeat.
        first = process(self.db)
        self.assertEqual(first["possible_overlap"], 1)
        self.assertEqual(first["repeat"], 1)
        self.assertEqual(process(self.db), first)
        self.assertEqual(self.db.execute("SELECT count(*) FROM feed_items").fetchone()[0], 3)

    def test_matches(self):
        self.add("GPT-4", "index/gpt-4/",1)
        self.add("GPT-4", "other",2)
        self.add("New release","another",3)
        self.add("New release","another/?utm_campaign=test",4)
        self.add("Bad host","url",5,"example.org")
        self.assertEqual(process(self.db),dict(archive_link=1,possible_overlap=1,repeat=1,review=1,invalid=1))
        self.assertEqual(self.db.execute("SELECT count(*) FROM dashboard_records").fetchone()[0],40)

    def test_urls(self):
        self.assertEqual(canonical("https://example.org/a/?id=3&utm_source=X#ref"),"https://example.org/a?id=3")
        with self.assertRaises(ValueError):
            canonical("http://example.org/")

    def test_rules(self):
        for title, expected in [("Introducing GPT-5.2","models"),("Scaling laws for models","news"),
                                ("AI security incident","security"),("AI Act","legislation"),
                                ("New features with GPT-5","news")]:
            self.assertEqual(classify(dict(title=title,feed_key="openai-news",tags=""))[0],expected)
