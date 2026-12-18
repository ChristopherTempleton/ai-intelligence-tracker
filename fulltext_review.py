"""Create a private, additive reading list without changing headline rankings."""
import argparse
import json
import os
from pathlib import Path
import sqlite3

import article_coverage
import article_extract
import fulltext_store as store
from fulltext_score import PassageScorer
from score_adapter import score


def review(db, item, content_id=None, warnings=()):
    store.memory_only(db)
    row = db.execute("""SELECT q.lane, l.band, l.focus, l.score, e.cluster_id
        FROM recall_queue q LEFT JOIN reading_list l USING(item)
        LEFT JOIN event_evidence e USING(item) WHERE q.item=?""", (item,)).fetchone()
    if row is None:
        raise ValueError('Missing headline')
    baseline = dict(row)
    result = dict(item=item, baseline=baseline, status='headline_only', additional=False,
                  read_first=baseline['band']=='Read first')
    if warnings:
        result.update(status='quality_hold')
    elif content_id is not None:
        try:
            scored = score(db,item,content_id,PassageScorer())
        except (ValueError, PermissionError, sqlite3.IntegrityError):
            result.update(status='analysis_unavailable')
            return result
        revision = db.execute('SELECT content_hash,extractor FROM fulltext_content WHERE content_id=?',
                              (content_id,)).fetchone()
        offsets = db.execute("""SELECT start_offset,end_offset FROM fulltext_evidence
                              WHERE analysis_id=? ORDER BY start_offset""",(scored['analysis_id'],))
        additional = scored['significance'] >= 70 and not result['read_first']
        result.update(status='scored', additional=additional, read_first=result['read_first'] or additional,
                      revision=revision[0], extractor=revision[1], spans=[list(r) for r in offsets],
                      reason=scored['summary'], **{k:scored[k] for k in (
                          'method','provider','version','pipeline_version','classification',
                          'topic','significance','confidence')})
    return result


def run(db, *, items=(), permitted=False, cache=None, coverage=False):
    if coverage:
        if items or cache is not None:
            raise ValueError('Use a fresh fixed sample for coverage')
        for r in article_coverage.check(db,permitted=permitted,review=review):
            decision = r.get('review') or review(db,r['item'])
            yield dict(decision, retrieval=r['outcome'], stage=r['stage'], warnings=r['warnings'])
        return
    if cache is not None and not permitted:
        raise ValueError('Cache requires permission')
    if not 1 <= len(items) <= article_extract.MAX_ITEMS:
        raise ValueError('Select one to five items')
    if len({article_extract.lookup(db,i)['feed_key'] for i in items}) != len(items):
        raise ValueError('Choose distinct channels')
    for item in items:
        trace = {}
        if cache is None:
            outcome = article_extract.extract(db,item,permitted=permitted,trace=trace)
        else:
            outcome = article_extract.cached_extract(db,item,cache,permitted=permitted,trace=trace)
        warnings = trace.get('warnings',[])
        decision = review(db,item,outcome.content_id,warnings)
        yield dict(decision,retrieval=outcome.outcome,stage=trace.get('stage','cache'),
                   warnings=warnings,cached=outcome.cached)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('items',nargs='*')
    parser.add_argument('--coverage',action='store_true')
    parser.add_argument('--fetch-permitted',action='store_true')
    parser.add_argument('--cache-dir',type=Path)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(Path(__file__).resolve().parent):
        parser.error('Choose a new private output outside the repository')
    cache = article_extract.ArticleCache(args.cache_dir) if args.cache_dir else None
    def private_file(path, flags):
        return os.open(path,flags,0o600)

    with store.sandbox(args.snapshot) as db, open(args.output,'x',encoding='utf8',opener=private_file) as out:
        for r in run(db,items=args.items,permitted=args.fetch_permitted,cache=cache,coverage=args.coverage):
            print(json.dumps(r,sort_keys=True),file=out,flush=True)


if __name__=='__main__':
    main()
