"""Offline, two-stage comparison. Fit and test files stay separate and private."""
import argparse
import hashlib
import json
import os
from pathlib import Path

from calibration_metrics import evaluate

VERSION = '2.6.8.6'
GRID = [(weight, floor) for weight in (0.8, 0.9, 1.0) for floor in (40, 55, 70, 90)]


def fingerprint(value):
    return hashlib.sha256(value.encode()).hexdigest()


def validate(rows, k):
    if type(k) is not int or not 0 < k <= len(rows):
        raise ValueError('Choose a positive reading budget within the sample')
    labels = {}
    for r in rows:
        if not isinstance(r['topic'],str) or not r['topic'].strip():
            raise ValueError('Missing category')
        if r['label'] is not None:
            if labels.setdefault(r['event'],r['label']) != r['label']:
                raise ValueError('Resolve conflicting judgments for an event')
    return sorted({fingerprint(r[key]) for r in rows for key in ('event','item')})


def fit(rows, k):
    seen = validate(rows,k)
    trials = []
    for weight, threshold in GRID:
        metrics = evaluate(rows,k,weight,threshold)
        if not metrics['positive_events']:
            raise ValueError('Calibration needs positive events')
        before, after = metrics['baseline'], metrics['hybrid']
        trials.append(dict(weight=weight,threshold=threshold,hits=len(after['hits']),
                           lost=len(metrics['lost']),unknown=after['unknown'],false=after['false'],
                           changes=len(set(before['ids']) - set(after['ids']))))
    # Prefer preserving known priorities, then recovering more. Favor a smaller
    # intervention and higher evidence threshold when results tie.
    best = min(trials,key=lambda t:(t['lost'], -t['hits'], t['unknown'], t['changes'],
                                    -t['threshold'], t['weight']))
    return dict(version=VERSION, seen=seen, k=k, weight=best['weight'],
                threshold=best['threshold'], trials=trials)


def compare(rows, plan):
    k = plan['k']
    if plan['version'] != VERSION or (plan['weight'],plan['threshold']) not in GRID:
        raise ValueError('Invalid frozen calibration settings')
    if set(validate(rows,k)) & set(plan['seen']):
        raise ValueError('Item or event crosses the split')
    result = evaluate(rows,k,plan['weight'],plan['threshold'])
    previous = evaluate(rows,k,1,70)
    result['uncalibrated'] = previous['hybrid']
    removed = set(result['baseline']['ids'])-set(result['hybrid']['ids'])
    result['displaced'] = sorted(removed)
    result['unscored_displaced'] = sorted(r['item'] for r in rows if r['item'] in removed and r['body'] is None)
    result['unknown_displaced'] = sorted(r['item'] for r in rows if r['item'] in removed and r['label'] is None)
    result['categories'] = {}
    for topic in sorted({r['topic'] for r in rows}):
        events = {r['event'] for r in rows if r['topic']==topic and r['label']==1}
        result['categories'][topic] = dict(positive=len(events), **{
            name:len(events.intersection(result[name]['hits']))
            for name in ('baseline','uncalibrated','hybrid')})
    result['review_for_expansion'] = bool(result['gained'] and not result['lost']
        and not result['unscored_displaced'] and not result['unknown_displaced']
        and result['ci95'][0]>0 and len(result['gained']) >= 6)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rows',type=Path)
    parser.add_argument('output',type=Path)
    opts = parser.add_mutually_exclusive_group(required=True)
    opts.add_argument('--fit-budget',type=int)
    opts.add_argument('--test-plan',type=Path)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(Path(__file__).resolve().parent):
        parser.error('Choose a new private path outside the repository')
    rows = json.loads(args.rows.read_text())
    result = (fit(rows,args.fit_budget) if args.test_plan is None
              else compare(rows,json.loads(args.test_plan.read_text())))
    with open(args.output,'x',opener=lambda p,f:os.open(p,f,0o600)) as out:
        json.dump(result,out,indent=2,sort_keys=True)


if __name__ == '__main__':
    main()
