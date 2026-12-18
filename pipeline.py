#!/usr/bin/env python3
"""Collect, rank and group tracker reports in a new local snapshot."""
import argparse
import csv
import fcntl
import hashlib
import json
import os
import re
import sqlite3
import sys
import tempfile
import traceback
import uuid
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

import agent_watch
import cluster_events
import collect_feeds
import coverage_report
import edition_preview
import process_feeds
import recall_review
import register_sources
import second_review
import semantic_review
import tracker_storage

ROOT = Path(__file__).resolve().parent
SOURCES = {**collect_feeds.FEEDS, **collect_feeds.PAGES}
SEED = ROOT / 'ai-tracker-2.5.6.sqlite3'


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


@contextmanager
def locked(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / '.pipeline.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError('Another run is using this output directory') from exc
        yield


def starting_database(folder, seed):
    marker = folder / 'latest.json'
    if marker.exists():
        name = json.loads(marker.read_text())['run']
        if not re.fullmatch(r'\d{8}T\d{6}Z-[a-f0-9]{8}', name):
            raise ValueError('Invalid snapshot name in latest.json')
        path = folder / name / 'tracker.sqlite3'
    else:
        path = seed
    if not path.is_file():
        raise FileNotFoundError(f'Missing cumulative database {path}. See PIPELINE.md')
    return path


def check_model(model):
    for name, digest in semantic_review.FILES.items():
        if hashlib.sha256((model / name).read_bytes()).hexdigest() != digest:
            raise ValueError('Unexpected model file '+name)


def snapshot(source, db):
    with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro', uri=True)) as original:
        original.backup(db)
    db.execute('PRAGMA foreign_keys=ON')
    with (ROOT / 'review_labels.csv').open() as f:
        training = {r['first'] for r in csv.DictReader(f) if r['task']=='priority'}
    if not training <= {r[0] for r in db.execute('SELECT item FROM recall_decisions')}:
        raise ValueError('Required training records missing from the starting snapshot')


def collect(db, keys, summary):
    summary['sources'] = results = {}
    # Retry only failures after giving every other source its first chance.
    pending = list(keys)
    for attempt in (1, 2):
        for key in pending:
            before = db.execute('SELECT coalesce(max(run_id),0) FROM feed_runs').fetchone()[0]
            ok = collect_feeds.collect(db, key, strict=True)
            row = db.execute('SELECT * FROM feed_runs WHERE run_id>? AND feed_key=?',
                             (before,key)).fetchone()
            if not row:
                raise RuntimeError('Missing collection audit row for '+key)
            if not ok and (row['added'] or row['updated']):
                raise RuntimeError('Failed batch changed records for '+key)
            results[key] = dict(row, status='ok' if ok else 'failed', attempts=attempt)
        pending = [k for k,r in results.items() if r['status']=='failed']
        if not pending:
            break
    summary['failed_sources'] = pending
    if keys and len(pending)==len(results):
        raise RuntimeError('All sources failed: '+', '.join(pending))
    for field in ('received','added','updated','rejected'):
        summary[field] = sum(r.get(field,0) for r in results.values())


def changes(db, work, summary):
    cursor = db.execute("""SELECT CASE WHEN old.guid IS NULL THEN 'new' ELSE 'updated' END AS change,
        i.feed_key,i.published_at,d.lane,s.band,i.title,i.url,old.title AS previous_title,d.item
        FROM feed_items i JOIN recall_decisions d USING(feed_key,guid,published_at)
        LEFT JOIN second_review s USING(item)
        LEFT JOIN prior_items old USING(feed_key,guid,published_at)
        WHERE old.guid IS NULL OR (i.title,i.url,i.tags,i.ai_hint)
            IS NOT (old.title,old.url,old.tags,old.ai_hint)
        ORDER BY i.published_at DESC,d.item""")
    records = list(cursor)
    if (sum(r['change']=='new' for r in records)!=summary['added'] or
            len(records)!=summary['added']+summary['updated']):
        raise ValueError('Collection totals disagree with changed records')
    with (work/'changes.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow([c[0] for c in cursor.description])
        for row in records:
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@'))
                             else v for v in row])


def verify(db, original, initial):
    if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute(
            'PRAGMA foreign_key_check').fetchone():
        raise ValueError('Database integrity failure')
    if original != [tuple(r) for r in db.execute('SELECT * FROM dashboard_records ORDER BY id')]:
        raise ValueError('Curated archive changed')
    counts = {name:db.execute('SELECT count(*) FROM '+name).fetchone()[0]
              for name in ('feed_items','recall_queue','reading_list','event_evidence','dashboard_records')}
    if counts['feed_items']!=initial or counts['recall_queue']!=initial or counts['event_evidence']!=initial:
        raise ValueError('Report count mismatch')
    counts['groups'] = db.execute('SELECT count(*) FROM candidate_groups WHERE reports>1').fetchone()[0]
    counts['comparisons'] = db.execute("SELECT count(*) FROM candidate_pairs WHERE disposition='compare'").fetchone()[0]
    return counts


def execute(db, source, model, work, keys, summary):
    db.row_factory = sqlite3.Row
    def stage(message):
        summary['stage'] = message
        print(message, flush=True)

    stage('1/8  Check model and copy database')
    check_model(model)
    snapshot(source, db)
    archive = [tuple(r) for r in db.execute('SELECT * FROM dashboard_records ORDER BY id')]
    initial = db.execute('SELECT count(*) FROM feed_items').fetchone()[0]
    stage('2/8  Refresh registry and collect' if keys else '2/8  Refresh registry offline')
    register_sources.register(db)
    collect_feeds.setup(db)
    db.execute("CREATE TEMP TABLE prior_items AS SELECT * FROM feed_items")
    collect(db, keys, summary)
    summary['agent_sources'] = agent_watch.refresh(db, set(keys)==set(SOURCES))
    for name, check in summary['agent_sources'].items():
        if str(check['result']).startswith('Failed'):
            print('::warning::'+name+' unavailable. Previous leads retained.',flush=True)
    write_json(work/'agent-review.json',list(agent_watch.review(db)))
    summary['agent_lanes']=dict(db.execute('SELECT lane,count(*) FROM agent_leads GROUP BY lane'))
    stage('3/8  Validate and flag duplicates')
    summary['assessment'] = dict(process_feeds.process(db))
    process_feeds.export(db, work / 'queue.csv')
    stage('4/8  Score headlines and match related reports')
    semantic_review.run(db, model)
    semantic_review.export(db, work)
    stage('5/8  Recover borderline leads')
    recall_review.rebuild(db, model)
    recall_review.export(db, work)
    stage('6/8  Rank candidates and build Reading Desk')
    second_review.export(second_review.run(db, model), work)
    stage('7/8  Cluster events and build evidence view')
    cluster_events.build(db, model)
    cluster_events.export(db, work)
    picks = edition_preview.save(db, datetime.now(timezone.utc))
    summary['edition'] = picks
    write_json(work/'morning-edition.json', picks)
    incidents = [dict(r) for r in db.execute('''SELECT i.*,e.cluster_id,e.title,e.url,e.published_at
        FROM incident_review i JOIN event_evidence e USING(item)
        ORDER BY i.level,e.published_at DESC,i.item''')]
    write_json(work/'incident-review.json', incidents)
    # A lower-confidence supporting headline must not double-count the same event.
    levels = {}
    for record in incidents:
        levels.setdefault(record['cluster_id'],record['level'])
    summary['incident_counts'] = {level:list(levels.values()).count(level)
                                  for level in ('critical','verify')}
    stage('8/8  Check source coverage, database and exported files')
    changes(db,work,summary)
    rows = list(coverage_report.report(db))
    with (work / 'sources-report.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        for row in rows:
            if row['error']:
                row['error']='Error: '+row['error']
            writer.writerow(row)
    summary['stale_sources'] = [r['feed'] for r in rows if r['older_than_60_days']]
    counts = verify(db, archive, initial+summary['added'])
    summary['counts'] = counts
    for name,table in [('recall-all.csv','recall_queue'),('reading-list.csv','reading_list'),
                       ('event_evidence.csv','event_evidence')]:
        with (work / name).open(encoding='utf-8-sig', newline='') as f:
            items = [r['item'] for r in csv.DictReader(f)]
        if len(items)!=counts[table] or set(items)!={r[0] for r in db.execute('SELECT item FROM '+table)}:
            raise ValueError('Incomplete export '+name)
    for name in ('Events.html','Review.html'):
        page = (work / name).read_text()
        if '/*DATA*/' in page or not page.strip().endswith('</html>'):
            raise ValueError('Unpopulated template '+name)


def write_json(path, obj):
    path.write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n',encoding='utf-8')


def run(folder, seed, model, keys):
    with locked(folder):
        name = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ-')+uuid.uuid4().hex[:8]
        summary = dict(run=name,started=now(),mode='online' if keys else 'offline',stage='startup')
        with tempfile.TemporaryDirectory(dir=folder,prefix='.building-') as temp:
            work = Path(temp)
            try:
                source = starting_database(folder,seed)
                summary['input'] = source.name if source==seed else source.parent.name
                with closing(sqlite3.connect(work / 'tracker.sqlite3')) as db:
                    execute(db,source,model,work,keys,summary)
                summary.update(status='success',finished=now(),stage='complete')
                print('Verifying compressed recovery copy',flush=True)
                archive = tracker_storage.backup(work / 'tracker.sqlite3',summary,folder/'backups')
                write_json(work / 'summary.json',summary)
                final = folder / name
                work.rename(final)
                marker = folder / ('.'+name+'.json')
                write_json(marker,summary)
                os.replace(marker,folder / 'latest.json')
            except Exception as exc:
                summary.update(status='failed',finished=now(),error=str(exc),trace=traceback.format_exc())
                write_json(folder / ('failed-'+name+'.json'),summary)
                raise
        print('Backup',archive,flush=True)
        print('Completed', final, flush=True)
        print(json.dumps(summary['counts'],indent=2))
        return final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed',type=Path,default=SEED,help='Cumulative database for the first run')
    parser.add_argument('--model',type=Path,default=ROOT/'minilm')
    parser.add_argument('--runs',type=Path,default=ROOT/'runs')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--offline',action='store_true',help='Reprocess saved data without fetching sources')
    mode.add_argument('--source',choices=sorted(SOURCES),action='append',help='Limit collection, repeatable')
    args=parser.parse_args()
    keys=[] if args.offline else list(dict.fromkeys(args.source or SOURCES))
    try:
        run(args.runs.resolve(),args.seed.resolve(),args.model.resolve(),keys)
    except Exception as exc:
        print('Pipeline failed:',exc,file=sys.stderr)
        return 1
    return 0


if __name__=='__main__':
    sys.exit(main())
