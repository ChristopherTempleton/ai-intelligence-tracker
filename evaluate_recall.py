"""Measure headline-level retrieval on two frozen samples."""
import argparse
import csv
import sqlite3
from contextlib import closing
from pathlib import Path


def evaluate(db):
    db.row_factory = sqlite3.Row
    items = {r['item']: r for r in db.execute('SELECT * FROM recall_queue')}
    seen = set()
    for sample, filename in [('original','review_labels.csv'),('fresh','recall_labels.csv')]:
        with Path(__file__).with_name(filename).open() as f:
            for label in csv.DictReader(f):
                if label.get('task','priority') != 'priority':
                    continue
                key = label.get('item') or label['first']
                if key in seen or key not in items:
                    raise ValueError('Repeated or missing label key '+key)
                seen.add(key)
                r = items[key]
                baseline = r['prior_status'] in ('review','possible_overlap') and (r['prior_score'] or 0)>=75
                yield dict(sample=sample,item=key,expected=int(label['expected']),basis=label['basis'],
                           baseline=int(baseline),priority=int(r['lane']=='priority'),
                           combined=int(r['lane'] in ('priority','secondary')),lane=r['lane'],
                           explanation=r['explanation'],title=r['title'])


def metrics(rows, method):
    tp,fp,fn,tn = [sum((r['expected'],r[method])==case for r in rows)
                   for case in ((1,1),(0,1),(1,0),(0,0))]
    return tp,fp,fn,tn,tp/max(1,tp+fp),tp/max(1,tp+fn),2*tp/max(1,2*tp+fp+fn)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        rows=list(evaluate(db))
    if args.report:
        if args.report.suffix.lower()!='.csv':
            parser.error('Choose a CSV report')
        with args.report.open('w',newline='',encoding='utf-8-sig') as f:
            writer=csv.DictWriter(f,fieldnames=rows[0])
            writer.writeheader()
            for r in rows:
                if r['title'].lstrip().startswith(('=','+','-','@')):
                    r['title']="'"+r['title']
                writer.writerow(r)
    print('Sample method TP FP FN TN precision recall F1')
    for sample in ('original','fresh'):
        for method in ('baseline','priority','combined'):
            values=metrics([r for r in rows if r['sample']==sample],method)
            print(sample,method,*values[:4],*[format(v,'.1%') for v in values[4:]])
