"""Check related-document visibility against earlier pair labels."""
from collections import Counter
from contextlib import closing
import csv
from pathlib import Path
import sqlite3
import sys


def evaluate(db):
    items={r[0] for r in db.execute('SELECT item FROM candidate_members')}
    edges={frozenset((a,b)):v for a,b,v in db.execute(
        'SELECT item_a,item_b,disposition FROM candidate_pairs')}
    counts=Counter()
    with Path(__file__).with_name('review_labels.csv').open() as f:
        for r in csv.DictReader(f):
            if r['task']!='related':
                continue
            pair=frozenset((r['first'],r['second']))
            if not pair<=items:
                raise ValueError('Missing benchmark entries')
            counts[int(r['expected']),edges.get(pair,'unlinked')]+=1
    return counts


if __name__=='__main__':
    with closing(sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        print(evaluate(db))
