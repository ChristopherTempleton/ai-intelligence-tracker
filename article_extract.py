"""Bounded article pilot. Only approved feed items, only in the temporary store."""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import sqlite3
import sys

from article_clean import clean_article, CleanError, EXTRACTOR_VERSION
from article_fetch import fetch_article, FetchError
from direct_pages import LOGS
import fulltext_store as store

MAX_ITEMS = 5


@dataclass(frozen=True)
class Outcome:
    item: str
    channel: str
    outcome: str
    content_id: int | None = None
    characters: int = 0
    words: int = 0
    http_status: int | None = None


def lookup(db, item):
    if not isinstance(item, str) or not re.fullmatch('[0-9a-f]{16}', item):
        raise ValueError('Expected a tracker item ID')
    row = db.execute("""SELECT i.feed_key,i.guid,i.published_at,i.title,i.url,a.status,s.active
        FROM recall_decisions d JOIN feed_items i USING(feed_key,guid,published_at)
        JOIN feed_assessments a USING(feed_key,guid,published_at)
        JOIN source_registry s ON s.key=i.feed_key WHERE d.item=?""", (item,)).fetchone()
    if not row:
        raise ValueError('Unknown tracker item')
    return row


def extract(db, item, *, permitted=False):
    """Record one outcome. Source failures leave the searchable headline intact."""
    store.memory_only(db)
    row = lookup(db, item)
    channel = row['feed_key']
    key = (channel, row['guid'], row['published_at'])

    def skip(reason, code=None):
        store.skipped(db, key, reason, code)
        return Outcome(item, channel, reason, http_status=code)

    if permitted is not True or not row['active']:
        return skip('permission')
    # A changelog item describes just one of many changes on a shared page.
    if channel in LOGS or row['status']=='invalid':
        return skip('unsupported')
    try:
        data = fetch_article(channel, row['url'], permitted=True)
        body = clean_article(data, expected_title=row['title'])
    except FetchError as exc:
        return skip(exc.reason, exc.http_status)
    except CleanError as exc:
        return skip(exc.reason, 200)
    if len(body.encode('utf-8')) > store.MAX_BYTES:
        return skip('unsupported', 200)
    ident = store.capture(db, key, body, EXTRACTOR_VERSION)
    return Outcome(item, channel, 'ok', ident, len(body), len(body.split()), 200)


def pilot(db, items, *, permitted=False):
    """Constrain the pilot to one item per source and preflight IDs before retrieval."""
    store.memory_only(db)
    items = list(items)
    if not 1 <= len(items) <= MAX_ITEMS:
        raise ValueError('Choose one to five items')
    channels = {lookup(db, item)['feed_key'] for item in items}
    if len(channels) != len(items):
        raise ValueError('Choose only one article per channel')
    return [extract(db, item, permitted=permitted) for item in items]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('items', nargs='+', help='16-character IDs from recall_queue')
    parser.add_argument('--fetch-permitted', action='store_true',
                        help='Fetch only articles you have permission to process')
    args = parser.parse_args()
    try:
        with store.sandbox(args.snapshot) as db:
            results = pilot(db, args.items, permitted=args.fetch_permitted)
            for result in results:
                print(json.dumps(asdict(result), sort_keys=True))
    except (ValueError, OSError, sqlite3.Error):
        print('Check the snapshot, channel selection and item IDs.', file=sys.stderr)
        return 2
    return int(args.fetch_permitted and any(r.outcome != 'ok' for r in results))


if __name__ == '__main__':
    sys.exit(main())
