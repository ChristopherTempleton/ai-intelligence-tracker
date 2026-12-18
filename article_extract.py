"""Bounded article pilot. Only approved feed items, only in the temporary store."""
import argparse
from dataclasses import asdict, dataclass, replace
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

from article_clean import clean_article, CleanError, EXTRACTOR_VERSION, govinfo_url
from article_cache import ArticleCache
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
    cached: bool = False
    captured: int | None = None
    checksum: str | None = None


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


def cached_extract(db, item, cache, *, permitted=False, refresh=False, trace=None):
    """Require explicit retrieval and disk-storage opt-in, even on hits."""
    store.memory_only(db)
    if permitted is not True:
        raise ValueError('Cache requires explicit permission')
    row = lookup(db, item)
    channel = row['feed_key']
    key = (item, row['title'], row['url'], EXTRACTOR_VERSION)
    if not row['active'] or channel in LOGS or row['status']=='invalid':
        cache.purge(item)
        return extract(db, item, permitted=permitted, trace=trace)
    if refresh:
        # Never serve an older revision as fresh after an unsuccessful refresh.
        cache.purge(item)
    record = cache.get(*key)
    if record:
        source = (channel, row['guid'], row['published_at'])
        ident = store.capture(db, source, record.body, EXTRACTOR_VERSION, deadline=record.expires)
        return Outcome(item, channel, 'ok', ident, len(record.body), len(record.body.split()),
                       cached=True, captured=record.captured, checksum=record.checksum)
    if trace is None:
        trace = {}
    result = extract(db, item, permitted=permitted, trace=trace)
    if result.outcome != 'ok' or trace['warnings']:
        return result
    body = db.execute('SELECT body FROM fulltext_content WHERE content_id=?',
                      (result.content_id,)).fetchone()[0]
    captured = cache.put(*key, body)
    return replace(result, captured=captured, checksum=store.digest(row['title'],row['url'],body))


def pilot(db, items, *, permitted=False, cache=None, refresh=False):
    """Constrain the pilot to one item per source and preflight IDs before retrieval."""
    store.memory_only(db)
    items = list(items)
    if not 1 <= len(items) <= MAX_ITEMS:
        raise ValueError('Choose one to five items')
    channels = {lookup(db, item)['feed_key'] for item in items}
    if len(channels) != len(items):
        raise ValueError('Choose only one article per channel')
    if cache is not None:
        if permitted is not True:
            raise ValueError('Cache requires explicit permission')
        return [cached_extract(db, item, cache, permitted=permitted, refresh=refresh) for item in items]
    if refresh:
        raise ValueError('Refresh requires cache')
    return [extract(db, item, permitted=permitted) for item in items]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('items', nargs='+', help='16-character IDs from recall_queue')
    parser.add_argument('--fetch-permitted', action='store_true',
                        help='Fetch only articles you have permission to process')
    parser.add_argument('--cache-dir', type=Path, help='Opt into permitted private storage for one hour')
    parser.add_argument('--refresh', action='store_true', help='Discard cached versions before fetching')
    args = parser.parse_args()
    try:
        with store.sandbox(args.snapshot) as db:
            cache = ArticleCache(args.cache_dir) if args.cache_dir else None
            results = pilot(db, args.items, permitted=args.fetch_permitted, cache=cache, refresh=args.refresh)
            for result in results:
                print(json.dumps(asdict(result), sort_keys=True))
    except (ValueError, OSError, sqlite3.Error):
        print('Check snapshot, item selection, permissions and private cache. Retry without caching if needed.', file=sys.stderr)
        return 2
    return int(args.fetch_permitted and any(r.outcome != 'ok' for r in results))


if __name__ == '__main__':
    sys.exit(main())
