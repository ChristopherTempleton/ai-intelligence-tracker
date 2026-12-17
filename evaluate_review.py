"""Compare the frozen metadata rules and semantic review against manual headline labels."""
import csv
import sqlite3
import argparse
from pathlib import Path
from contextlib import closing


def evaluate(db):
    db.row_factory = sqlite3.Row
    items = {r['item']: r for r in db.execute("""SELECT r.*,i.title,i.url,a.status,a.priority,a.related_url
        FROM relevance r JOIN feed_items i USING(feed_key,guid,published_at)
        JOIN feed_assessments a USING(feed_key,guid,published_at)""")}
    pairs = {frozenset(r) for r in db.execute("SELECT first,second FROM related_reports")}
    with Path(__file__).with_name("review_labels.csv").open() as f:
        for label in csv.DictReader(f):
            a=items[label['first']]
            b=items.get(label['second'])
            if label['task']=='priority':
                old=a['priority']=='high'
                new=a['score']>=75
            else:
                if b is None:
                    raise ValueError("Missing labeled comparison")
                old=a['related_url']==b['url'] or b['related_url']==a['url']
                new=old or frozenset([a['item'],b['item']]) in pairs
            yield dict(**label,baseline=int(old),enhanced=int(new),headline=a['title'],
                       comparison=b['title'] if b else '')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('database',type=Path)
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        rows=list(evaluate(db))
    if args.report:
        if args.report.suffix.lower()!='.csv':
            parser.error('Use .csv for the report')
        with args.report.open('w',newline='',encoding='utf-8-sig') as f:
            writer=csv.DictWriter(f,fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
    for task in ('priority','related'):
        subset=[r for r in rows if r['task']==task]
        for method in ('baseline','enhanced'):
            tp,fp,fn,tn=[sum((int(r['expected']),r[method])==case for r in subset)
                         for case in [(1,1),(0,1),(1,0),(0,0)]]
            print(task,len(subset),method,'TP FP FN TN',tp,fp,fn,tn,
                  'precision',round(tp/max(tp+fp,1),3),'recall',round(tp/max(tp+fn,1),3))
