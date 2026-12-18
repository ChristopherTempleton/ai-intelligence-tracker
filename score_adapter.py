"""Bind offline scoring to one live article revision and one tracker record."""
from dataclasses import replace
from datetime import datetime
import sqlite3

import fulltext_store as store


def _identity(engine):
    key = tuple(getattr(engine, attr, None)
                for attr in ('method', 'provider', 'version', 'pipeline_version'))
    if any(not isinstance(s, str) or not s.strip() for s in key):
        raise ValueError('Incomplete scoring engine identity')
    return key


def score(db, item, content_id, engine) -> sqlite3.Row:
    """Validate the article before either replay or a new analysis."""
    store.memory_only(db)
    if getattr(engine, 'requires_network', None) is not False:
        raise PermissionError('Expected an offline scorer')
    key = _identity(engine)
    store.sweep(db)
    row = db.execute("""SELECT c.* FROM fulltext_content c
        JOIN recall_decisions d USING(feed_key,guid,published_at)
        JOIN feed_items i USING(feed_key,guid,published_at)
        WHERE d.item=? AND c.content_id=? AND c.title=i.title AND c.url=i.url""",
        (item, content_id)).fetchone()
    if (not row or not row['body']
            or store.digest(row['title'], row['url'], row['body']) != row['content_hash']):
        raise ValueError('Missing or mismatched article revision')

    class BoundEngine:
        requires_network = False

        def analyze(self, article):
            # The store uses a temporary content ID. Give the scorer the tracker ID.
            result = engine.analyze(replace(article, item_id=item))
            if _identity(result) != key:
                raise ValueError('Scoring engine identity changed')
            return result

    def lookup():
        return db.execute("""SELECT * FROM fulltext_analysis WHERE content_id=?
            AND (method,provider,version,pipeline_version)=(?,?,?,?)""",
            (content_id, *key)).fetchone()

    result = lookup()
    if result is None:
        store.analyze(db, content_id, BoundEngine())
        result = lookup()
    if datetime.fromisoformat(row['retain_until']) <= datetime.fromisoformat(store.now()):
        store.sweep(db)
        raise ValueError('Expired article')
    return result
