"""Check prioritization within the 819 candidates."""
from pathlib import Path
import sqlite3
import csv
import sys

def evaluate(db):
    data={item:(band,lane,title,train) for item,band,lane,title,train in db.execute(
        'SELECT item,band,lane,title,training FROM reading_list')}
    for source in ['recall_labels.csv','second_labels.csv']:
        with Path(__file__).with_name(source).open() as f:
            labels={r['item']:int(r['expected']) for r in csv.DictReader(f)}
        subset=labels.keys() & data.keys()
        if not subset or any(data[k][3] for k in subset) or (source=='second_labels.csv' and len(subset)!=len(labels)):
            raise ValueError('Missing or overlapping sample')
        print(source,len(subset),'eligible',sum(labels[k] for k in subset),'positive')
        for name,check in [('priority',lambda b,l:l=='priority'),('first',lambda b,l:b=='Read first'),
                           ('first two',lambda b,l:b!='Keep for review')]:
            chosen=[k for k in subset if check(*data[k][:2])]
            print(name,len(chosen),'selected',sum(labels[k] for k in chosen),'positive')
        for k in sorted(subset):
            if labels[k] and data[k][0]=='Keep for review':
                print('Later:',data[k][2])

if __name__=='__main__':
    db=sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+'?mode=ro',uri=True)
    try:
        evaluate(db)
    finally:
        db.close()
