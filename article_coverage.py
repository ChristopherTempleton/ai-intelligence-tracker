"""Opt-in diagnostic for the reviewed sources. Never export HTML or body text."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from urllib.parse import urlsplit

from article_extract import extract
from article_fetch import FetchError
from article_sample import sample
import fulltext_store as store


def check(db, *, permitted=False, review=None):
    store.memory_only(db)
    last = {}
    stopped = {}

    def wait_for_host(host):
        if host in last:
            pause = 2 - (time.monotonic() - last[host])
            if pause > 0:
                time.sleep(pause)

    def before_redirect(host):
        if host in stopped:
            raise FetchError('permission')
        wait_for_host(host)

    for r in sorted(sample(db),key=lambda row:(row['rank'],row['channel'])):
        host = urlsplit(r['url']).hostname
        if host in stopped:
            yield dict(r,stage='preflight',outcome='deferred',words=0,characters=0,
                       http_status=None,warnings=[],note=stopped[host])
            continue
        wait_for_host(host)
        trace = {}
        result = extract(db, r['item'], permitted=permitted, trace=trace,
                         before_redirect=before_redirect)
        info = asdict(result)
        content_id = info.pop('content_id')
        if review is not None:
            info['review'] = review(db, r['item'], content_id, trace['warnings'])
        if trace['stage'] != 'preflight':
            last[host] = time.monotonic()
        destination = trace.get('redirect_host', host)
        if destination != host:
            last[destination] = time.monotonic()
        if result.http_status in (401,403,429,451) or (trace['stage']=='robots'
                and result.http_status in (404,410)):
            stopped[destination] = f"Host paused after {trace['stage']} HTTP {result.http_status}"
        yield {**r, **info, **trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot',type=Path)
    parser.add_argument('output',type=Path,help='New private JSONL outside the public repository')
    parser.add_argument('--fetch-permitted',action='store_true',
                        help='Allow requests to reviewed channels where processing is permitted')
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(Path(__file__).resolve().parent):
        parser.error('Choose a private results location outside the repository')
    with store.sandbox(args.snapshot) as db, args.output.open('x',encoding='utf-8') as out:
        for row in check(db,permitted=args.fetch_permitted):
            row['checked_at'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
            print(json.dumps(row,ensure_ascii=True),file=out,flush=True)
            print(row['channel'],row['rank'],row['stage'],row['outcome'],row['words'],flush=True)


if __name__ == '__main__':
    main()
