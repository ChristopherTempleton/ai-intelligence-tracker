"""Audit the configured feeds against the current reading desk."""
import argparse
from datetime import datetime, timezone, timedelta
import csv
import sqlite3
from contextlib import closing
from pathlib import Path
from collect_feeds import FEEDS, PAGES


def report(db):
    db.row_factory=sqlite3.Row
    for key,url in sorted({**FEEDS, **PAGES}.items()):
        row=db.execute("""SELECT s.name,s.authority,s.url,s.active,
            (SELECT count(*) FROM feed_items WHERE feed_key=s.key) AS collected,
            count(q.item) AS assessed,count(v.item) AS reading,
            count(*) FILTER (WHERE v.band='Read first') AS first_reads,
            count(*) FILTER (WHERE q.lane='policy') AS policy,
            count(*) FILTER (WHERE q.lane='background') AS background,
            count(*) FILTER (WHERE q.lane='check') AS needs_check,
            max(q.published_at) AS latest_entry,
            (SELECT finished_at FROM feed_runs WHERE feed_key=s.key ORDER BY run_id DESC LIMIT 1) AS last_run,
            (SELECT error FROM feed_runs WHERE feed_key=s.key ORDER BY run_id DESC LIMIT 1) AS error
            FROM source_registry s LEFT JOIN recall_queue q ON q.feed_key=s.key
            LEFT JOIN second_review v USING(item) WHERE s.key=? GROUP BY s.key""",(key,)).fetchone()
        if not row or row['url']!=url:
            raise ValueError('Refresh registry for '+key)
        if row['collected']!=row['assessed'] or row['assessed']!=sum(
                row[k] for k in ('reading','policy','background','needs_check')):
            raise ValueError('Refresh rankings for '+key)
        stale=not row['latest_entry'] or datetime.fromisoformat(row['latest_entry']) < datetime.now(timezone.utc)-timedelta(days=60)
        yield dict(feed=key,older_than_60_days=int(stale),method="page" if key in PAGES else "feed",**dict(row))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.output.suffix.lower()!='.csv':
        parser.error('Expected CSV output')
    with closing(sqlite3.connect(args.database.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        rows=list(report(db))
    with args.output.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        for r in rows:
            if r['error']:
                r['error']="Error: "+r['error']
            writer.writerow(r)
    print(len(rows),'sources',sum(r['collected'] for r in rows),'items',sum(r['reading'] for r in rows),'reading')
