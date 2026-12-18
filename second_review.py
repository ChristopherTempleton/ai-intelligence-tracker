"""Rank both recall queues locally. Editorial decisions stay separate."""
import argparse
import csv
from agent_watch import candidate
import json
import re
import sqlite3
from pathlib import Path
from contextlib import closing

import numpy as np
from semantic_review import normalized, vectors
from direct_pages import PAGES

PROMPTS = {
    'incident': [
        'Attackers stole confidential data from an AI service through a breach',
        'Investigation into a malicious campaign exploiting AI for fraud and impersonation',
        'Disrupted covert influence operations and state backed cyber activity',
        'New critical vulnerability permits prompt injection and data theft'],
    'release': [
        'Introducing a new generation of reasoning models',
        'New model is now available to developers and customers',
        'Major upgrade to coding, voice, video or image generation capabilities',
        'New models in the API and retirement of an older version'],
    'context': [
        'How a company uses AI in their business and customer stories',
        'Learn how to use the tools in our training webinar',
        'A research paper evaluating the safety of language models',
        'Our partnership, investments, hiring and company announcements',
        'A guide to preventing security risks and protecting your account']
}
RISK = re.compile(r'\b(?:breach\w*|compromised|malware|ransomware|stolen|unauthorized|hacked|'
                  r'leaked|phishing|impersonat\w+|intrusion|exfiltration|threat actors?|'
                  r'covert influence|influence activity|cyber activity|deceptive|espionage|'
                  r'malicious|vulnerability|zero.day|exploited|disrupting|attackers?)\b')
PRODUCT = re.compile(r'\b(?:gpt|o[134]|sora|dall.e|codex|whisper|models?|claude|gemini|llama|mistral|images? \d)\b')
ACTION = re.compile(r'\b(?:introducing|new|release\w*|launch\w*|available|availability|preview|'
                    r'upgrade\w*|retir\w*|deprecat\w*|access|rollout|rolling out)\b')
QUESTIONS = {
    'incident':'Who was affected, what happened, and is the AI connection confirmed?',
    'release':'Which version, capability or access condition changed, and when?',
    'context':'Does the source document a new incident or material model change?'
}


def classify(row, learned, similarities, *, access_guard=True):
    title = normalized(row['title'])
    risk = RISK.search(title)
    release = PRODUCT.search(title) and ACTION.search(title)
    topic = max(similarities, key=similarities.get)
    evidence = ['Closest description: '+topic]
    margin = max(similarities['incident'], similarities['release'])-similarities['context']
    value = 50 + 35*learned + 50*margin
    if row['tags'] in ('Release','Product','API','Security','Malware'):
        value += 6
        evidence.append('source tag: '+row['tags'])
    if row['tags'] in ('Story','Webinar','Webinars','Guides','OpenAI Academy'):
        value -= 14
        evidence.append('likely tutorial or case study')
    if candidate(row['title']):
        topic='incident'
        evidence.append('possible agent action, check authorization')
        value=max(78,value)
    elif risk:
        topic='incident'
        evidence.append('risk wording: '+risk[0])
        value=max(78,value+15)
    elif release:
        topic='release'
        evidence.append('model and change wording: '+release[0])
        value=max(74,value+10)
    elif access_guard and (PRODUCT.search(title) or 'chatgpt' in title) and re.search(
            r'\b(?:bring(?:ing|s)?|expanding|expands?|roll(?:ing)? out|available|access|to more|for everyone)\b',title):
        topic='release'
        evidence.append('possible expansion of access')
        value=max(45,value)
    elif row['lane']=='priority':
        value=max(45,value)
    score=int(np.clip(round(value),0,100))
    band='Read first' if score>=70 else 'Check next' if score>=40 else 'Keep for review'
    return band, score, topic, ' | '.join(evidence), QUESTIONS[topic]


def run(db, model):
    db.row_factory=sqlite3.Row
    rows=list(db.execute("""SELECT q.*,i.tags FROM recall_queue q JOIN recall_decisions d USING(item)
        JOIN feed_items i ON (i.feed_key,i.guid,i.published_at)=(d.feed_key,d.guid,d.published_at)
        ORDER BY q.item"""))
    if not rows or len(rows)!=db.execute('SELECT count(*) FROM feed_items').fetchone()[0]:
        raise ValueError('Refresh the recall queue first')
    with Path(__file__).with_name('review_labels.csv').open() as f:
        labels={r['first']:2*int(r['expected'])-1 for r in csv.DictReader(f) if r['task']=='priority'}
    train=[i for i,r in enumerate(rows) if r['item'] in labels]
    if len(train)!=len(labels):
        raise ValueError('Training examples missing. Use the original cumulative database.')
    prompts=[s for group in PROMPTS.values() for s in group]
    matrix=vectors(prompts+[normalized(r['title']) for r in rows],model)
    x=matrix[len(prompts):]
    # Ridge regression on normalized sentence vectors, using the smaller dual system.
    y=np.array([labels[rows[i]['item']] for i in train])
    z=x[train]
    predictions=x @ (z.T @ np.linalg.solve(z @ z.T + .5*np.eye(len(z)),y))
    similarity=x @ matrix[:len(prompts)].T
    decisions=[]
    for i,r in enumerate(rows):
        if r['lane'] not in ('priority','secondary'):
            continue
        start=0
        scores={}
        for name,examples in PROMPTS.items():
            scores[name]=float(max(similarity[i,start:start+len(examples)]))
            start+=len(examples)
        decisions.append((r['item'],*classify(r,predictions[i],scores),float(predictions[i]),
                          *scores.values(),int(r['item'] in labels)))
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS second_review(
            item TEXT PRIMARY KEY REFERENCES recall_decisions(item) ON DELETE CASCADE,
            band TEXT, score INTEGER CHECK(score BETWEEN 0 AND 100), focus TEXT, reason TEXT,
            verify TEXT, learned REAL, incident REAL, release REAL, context REAL, training INTEGER
            ) STRICT""")
        db.execute('DELETE FROM second_review')
        db.executemany('INSERT INTO second_review VALUES (?,?,?,?,?,?,?,?,?,?,?)',decisions)
        db.execute("""CREATE VIEW IF NOT EXISTS reading_list AS
            SELECT s.band,s.score,s.focus,q.title,s.reason,s.verify,q.url,q.published_at,q.feed_key,
            q.lane,q.prior_status,q.archive_id,q.related_url,q.item,s.training
            FROM second_review s JOIN recall_queue q USING(item)
            ORDER BY s.score DESC,q.published_at DESC,q.item""")
        if db.execute('PRAGMA foreign_key_check').fetchone() or len(decisions)!=db.execute(
                "SELECT count(*) FROM recall_queue WHERE lane IN ('priority','secondary')").fetchone()[0]:
            raise ValueError('Coverage or integrity failure')
    return [dict(r) for r in db.execute('SELECT * FROM reading_list')]


def export(rows,folder):
    rows=[dict(r,channel='direct' if r['feed_key'] in PAGES else 'feed') for r in rows]
    folder.mkdir(exist_ok=True,parents=True)
    with (folder/'reading-list.csv').open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]))
        out.writeheader()
        for row in rows:
            out.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
                          for k,v in row.items()})
    template=Path(__file__).with_name('reviewer.html').read_text()
    (folder/'Review.html').write_text(template.replace('/*DATA*/[]',json.dumps(rows).replace('<',r'\u003c')))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('model',type=Path)
    parser.add_argument('--export',type=Path)
    args=parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri()+'?mode=rw',uri=True)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        rows=run(db,args.model)
        if args.export:
            export(rows,args.export)
        for r in db.execute('SELECT band,focus,count(*) FROM second_review GROUP BY 1,2'):
            print(*r)
