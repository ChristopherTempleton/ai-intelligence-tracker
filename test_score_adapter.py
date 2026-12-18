"""Synthetic, offline scoring and replay."""
from dataclasses import replace
import sqlite3
import unittest
from unittest.mock import patch

import fulltext_store as store
from score_adapter import score
from test_analysis_contract import ARTICLE, RESULT, FakeEngine
import test_fulltext_store as fixtures

ITEM = '0123456789abcdef'


def scorer(**changes):
    engine = FakeEngine(result=replace(RESULT, **changes))
    for attr in ('method', 'provider', 'version', 'pipeline_version'):
        setattr(engine, attr, getattr(engine.result, attr))
    return engine


class ScoreTests(unittest.TestCase):
    def setUp(self):
        fixtures.StoreTests.setUp(self)
        self.db = self.enterContext(store.sandbox(self.path))
        self.db.execute('CREATE TABLE recall_decisions(item,feed_key,guid,published_at)')
        self.db.execute('INSERT INTO recall_decisions VALUES (?,?,?,?)', (ITEM, *self.key))
        self.content = store.capture(self.db, self.key, ARTICLE.text, 'fixture')
        self.engine = scorer()

    def test_reuse_only_exact_revision_and_version(self):
        args = (self.db, ITEM, self.content)
        first = score(*args, self.engine)
        self.assertIsInstance(first, sqlite3.Row)
        self.assertEqual(first, score(*args, self.engine))
        self.assertEqual([a.item_id for a in self.engine.calls], [ITEM])
        for attr in ('method', 'provider', 'version', 'pipeline_version'):
            self.assertNotEqual(first, score(*args, scorer(**{attr: 'changed'})))
        other = store.capture(self.db, self.key, ARTICLE.text + ' Update.', 'fixture')
        self.assertNotEqual(first, score(self.db, ITEM, other, self.engine))
        self.assertEqual(len(self.engine.calls), 2)

    def test_replay_checks_binding_hash_and_deadline(self):
        args = (self.db, ITEM, self.content, self.engine)
        score(*args)
        self.assertRaises(ValueError, score, self.db, '0'*16, self.content, self.engine)
        with patch.object(store, 'digest', return_value='0'*64):
            self.assertRaises(ValueError, score, *args)
        self.db.execute("UPDATE feed_items SET title='Revised'")
        self.assertRaises(ValueError, score, *args)
        self.db.execute('UPDATE feed_items SET title=?', (ARTICLE.title,))
        deadline = self.db.execute('SELECT retain_until FROM fulltext_content').fetchone()[0]
        with patch.object(store, 'now', return_value=deadline):
            self.assertRaises(ValueError, score, *args)
        self.assertFalse(self.db.execute('SELECT * FROM fulltext_analysis').fetchall())
        self.assertEqual(len(self.engine.calls), 1)

    def test_identity_mismatch_and_network_engine_fail_before_write(self):
        args = (self.db, ITEM, self.content, self.engine)
        self.engine.requires_network = True
        self.assertRaises(PermissionError, score, *args)
        self.assertFalse(self.engine.calls)
        self.engine.requires_network = False
        self.engine.version = 'different'
        self.assertRaises(ValueError, score, *args)
        self.assertFalse(self.db.execute('SELECT * FROM fulltext_analysis').fetchall())
