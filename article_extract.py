"""Bounded article pilot. Only approved feed items, only in the temporary store."""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

from article_clean import clean_article, CleanError, EXTRACTOR_VERSION, govinfo_url
from article_listing import is_listing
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


def extract(db, item, *, permitted=False, trace=None, before_redirect=None):
    """Record one outcome. Source failures leave the searchable headline intact."""
    store.memory_only(db)
    audit = trace is not None
    if not audit:
        trace = {}
    trace.update(stage='preflight', note='Inactive or not opted in', warnings=[])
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
        trace['note'] = 'Shared changelog' if channel in LOGS else 'Invalid catalog entry'
        return skip('unsupported')
    try:
        data = fetch_article(channel, row['url'], permitted=True, trace=trace,
                             before_redirect=before_redirect)
        bill = None
        if channel == 'us-bills':
            trace.update(stage='clean', note='No verified bill text link')
            bill = govinfo_url(data, row['url'], row['title'])
            if not bill:
                return skip('unsupported', 200)
            trace['linked_bill'] = True
            time.sleep(2)
            data = fetch_article(channel, bill, permitted=True, trace=trace)
        trace.update(stage='clean', note='Text validation')
        body = clean_article(data, expected_title=row['title'], bill_url=bill)
    except FetchError as exc:
        return skip(exc.reason, exc.http_status)
    except CleanError as exc:
        trace['note'] = exc.detail
        return skip(exc.reason, 200)
    if is_listing(data, body):
        trace['note'] = 'Document listing rather than article text'
        return skip('unsupported', 200)
    if len(body.encode('utf-8')) > store.MAX_BYTES:
        trace['note'] = 'Cleaned text exceeds storage limit'
        return skip('unsupported', 200)
    ident = store.capture(db, key, body, EXTRACTOR_VERSION)
    if audit:
        from article_quality import assess
        trace.update(stage='accepted', note='Passed extraction gates', warnings=assess(data, body))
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
