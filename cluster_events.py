"""Build review-only event candidates and traceable report comparisons."""
import argparse
import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import date
from pathlib import Path

from semantic_review import normalized, vectors

FAMILIES={
    'eDiscovery Today':('ediscoverytoday',), 'LawNext':('lawnext',),
    'The Verge':('verge',), 'WIRED':('wired',),
    'Google':('google-ai','deepmind','gemini'), 'Microsoft':('ms-ai','ms-security'),
    'OpenAI':('openai-news','openai-api'), 'Anthropic':('claude','anthropic'),
    'Hugging Face':('hf-blog',), 'NVIDIA':('nvidia',), 'Meta':('meta',),
    'Mistral':('mistral',), 'DeepSeek':('deepseek',), 'Grok':('grok',),
    'Amazon':('aws',), 'BleepingComputer':('bleeping',), 'The Hacker News':('hackernews',),
    'SecurityWeek':('securityweek',), 'TechCrunch':('techcrunch',),
    'NIST':('nist-news',), 'CISA':('cisa',), 'UK DSIT':('uk-dsit',), 'GovInfo':('us-bills',)
}
OWNER={key:name for name,keys in FAMILIES.items() for key in keys}
STOP=set('this that with from about using your into their more have been will latest now openai google model models introducing release released launched available launch security update access first new tool tools support added preview today official research report features developers version agents artificial intelligence build public generally announced'.split())
VERSION=re.compile(r'\b(gpt|gemini|claude(?: (?:opus|sonnet|haiku|fable|mythos))?|mistral|grok|deepseek|llama)[ -]?v?(\d+(?:\.\d+)?[a-z]?)\b')
VARIANT=re.compile(r'\b(?:mini|nano|turbo|astra|sol|terra|luna|neon|argon|hydrogen|flash|pro|opus|sonnet|haiku)\b')
RETIRE=re.compile(r'\b(?:deprecat\w+|retir\w+|end of life|shutdown|sunset)\b')
DOC=re.compile(r'\b(?:system card|model card|technical report|safety overview)\b')


def prepare(r):
    t=re.sub(r'^(claude|openai|gemini|deepseek|grok) api — ','',r['title'].lower())
    n=normalized(t)
    return dict(r,owner=OWNER[r['feed_key']],embedding_text=t,n=n,
                day=date.fromisoformat(r['published_at'][:10]).toordinal(),
                words=set(re.findall(r'[a-z]{3,}',n))-STOP,
                versions=set(VERSION.findall(n)),variants=set(VARIANT.findall(n)))


def compare(a,b,sim,freq):
    days=abs(a['day']-b['day'])
    if days>7 or 'us-bills' in (a['feed_key'],b['feed_key']):
        return
    x,y=a['n'],b['n']
    if a['feed_key']==b['feed_key']=='cisa':
        return
    if x==y and len(x)>18:
        return 'group','matching title'
    va,vb=a['versions'],b['versions']
    shared=va & vb
    if va and vb and not shared:
        return
    if a['variants'] and b['variants'] and a['variants'].isdisjoint(b['variants']):
        return
    if bool(RETIRE.search(x))!=bool(RETIRE.search(y)):
        return
    common=a['words'] & b['words']
    rare=sorted(w for w in common if len(w)>=4 and freq[w]<=14)
    clues=', '.join(rare[:3]) or ', '.join(sorted(common)[:3])
    if a['feed_key']==b['feed_key']:
        if days<=2 and shared and a['variants']==b['variants'] and sim>=.42 and (
                (DOC.search(x) and y.startswith('introducing ')) or
                (DOC.search(y) and x.startswith('introducing '))):
            return 'group','launch and supporting document'
        return
    if a['owner']!=b['owner'] and ('joint statement' not in x or 'joint statement' not in y):
        # Similar feature announcements from competitors need independent review.
        if 'reporting' not in (a['authority'],b['authority']) or 'cisa' in (a['feed_key'],b['feed_key']):
            if sim>=.65 or (sim>=.43 and len(common)>=2 and rare):
                return 'check','different publishers, confirm event identity'
            return
        if sim<.52 and not shared:
            if days<=1 and sim>=.30 and 'vendor' in (a['authority'],b['authority']):
                vendor,article=(a,b) if a['authority']=='vendor' else (b,a)
                if vendor['owner'].lower() in article['n'].split() and re.search(
                        r'\b(?:models?|introduc\w+|launch\w+|releas\w+)\b',article['n']):
                    return 'check','same vendor and date, confirm product'
            if days<=2 and len(common)>=3 and rare:
                return 'check','possible follow-up: '+clues
            return
    if days<=2:
        if sim>=.77 and (len(common)>=2 or shared):
            return 'group','close wording and date'
        if sim>=.64 and shared and (a['variants']==b['variants'] or a['variants'] & b['variants']):
            return 'group','shared version and date'
        if 'flaws' in common and sim<.75:
            return 'check','compare affected products and vulnerability identifiers'
        if sim>=.52 and len(rare)>=2 and (sim>=.60 or a['owner']!=b['owner']):
            return 'group','distinctive terms: '+clues
        if sim>=.56 and rare and len(common)>=2 and (sim>=.60 or a['owner']!=b['owner']):
            return 'group','shared subject: '+clues
        if sim>=.60 and len(common)>=3 and rare:
            return 'group','multiple common terms: '+clues
    if sim>=.68 or (sim>=.45 and (shared or rare)) or (days<=1 and len(rare)>=2 and sim>=.35):
        return 'check','possible overlap'+(' · '+clues if clues else '')


def partition(count,edges):
    # Require every pair across two groups to match. Never merge by a chain alone.
    groups={i:{i} for i in range(count)}
    parent=list(range(count))
    for (i,j),(kind,sim,_) in sorted(edges.items(),key=lambda e:(-e[1][1],e[0])):
        a,b=parent[i],parent[j]
        if a==b or kind!='group':
            continue
        if all(edges.get(tuple(sorted((u,v))),('check',))[0]=='group'
               for u in groups[a] for v in groups[b]):
            for v in groups[b]:
                parent[v]=a
            groups[a].update(groups.pop(b))
    return list(groups.values())


def evidence(rows):
    owners={r['owner'] for r in rows}
    if len(rows)==1:
        return 'Single report'
    if len(owners)==1:
        return 'One organization'
    if len({r['n'] for r in rows})==1 or any(
            'joint statement' in r['n'] for r in rows):
        return 'Shared statement or wording'
    press={r['owner'] for r in rows if r['authority']=='reporting'}
    primary={r['owner'] for r in rows if r['authority'] in ('government','vendor')}
    if press and primary-press:
        return 'Official and press'
    if len(press)>=2:
        return 'Multiple newsrooms'
    return 'Different organizations'


DDL="""
CREATE TABLE IF NOT EXISTS candidate_groups(
 cluster_id TEXT PRIMARY KEY, label TEXT, reports INTEGER, organizations INTEGER, channels INTEGER,
 evidence TEXT, latest TEXT
) STRICT;
CREATE TABLE IF NOT EXISTS candidate_members(
 item TEXT PRIMARY KEY REFERENCES recall_decisions(item) ON DELETE CASCADE,
 cluster_id TEXT REFERENCES candidate_groups(cluster_id) ON DELETE CASCADE, organization TEXT
) STRICT;
CREATE INDEX IF NOT EXISTS by_candidate_group ON candidate_members(cluster_id);
CREATE TRIGGER IF NOT EXISTS clean_empty_group AFTER DELETE ON candidate_members
WHEN NOT EXISTS(SELECT 1 FROM candidate_members WHERE cluster_id=OLD.cluster_id)
BEGIN
 DELETE FROM candidate_groups WHERE cluster_id=OLD.cluster_id;
END;
CREATE TABLE IF NOT EXISTS candidate_pairs(
 item_a TEXT REFERENCES candidate_members(item) ON DELETE CASCADE,
 item_b TEXT REFERENCES candidate_members(item) ON DELETE CASCADE,
 similarity REAL, reason TEXT, disposition TEXT, PRIMARY KEY(item_a,item_b)
) STRICT;
CREATE VIEW IF NOT EXISTS event_evidence AS
 SELECT g.*,m.organization,q.item,q.title,q.url,q.feed_key,s.authority,q.published_at,q.lane
 FROM candidate_groups g JOIN candidate_members m USING(cluster_id)
 JOIN recall_queue q USING(item) JOIN source_registry s ON s.key=q.feed_key;
"""


def build(db,model):
    db.execute("PRAGMA foreign_keys=ON")
    db.row_factory=sqlite3.Row
    rows=[prepare(r) for r in db.execute("""SELECT q.*,s.authority FROM recall_queue q
        JOIN source_registry s ON s.key=q.feed_key ORDER BY q.published_at,q.item""")]
    if not rows or len(rows)!=db.execute('SELECT count(*) FROM feed_items').fetchone()[0]:
        raise ValueError('Refresh the review pipeline first')
    eligible=[i for i,r in enumerate(rows) if r['feed_key']!='us-bills' and r['prior_status']!='invalid']
    matrix=vectors([rows[i]['embedding_text'] for i in eligible],model)
    freq=Counter(w for i in eligible for w in rows[i]['words'])
    edges={}
    for j,v in enumerate(eligible):
        for i in range(j-1,-1,-1):
            u=eligible[i]
            if rows[v]['day']-rows[u]['day']>7:
                break
            sim=float(matrix[i]@matrix[j])
            if sim<.30 and rows[u]['n']!=rows[v]['n']:
                continue
            found=compare(rows[u],rows[v],sim,freq)
            if found:
                edges[u,v]=(found[0],sim,found[1])
    # Preserve looser phase 2.5.1 suggestions as comparisons only.
    indices={rows[i]['item']:i for i in eligible}
    for left,right,similarity,reason in db.execute('SELECT * FROM related_reports'):
        if left in indices and right in indices:
            key=tuple(sorted((indices[left],indices[right])))
            edges.setdefault(key,('check',similarity,'earlier related report: '+reason))
    groups=partition(len(rows),edges)
    ids={}
    db.executescript(DDL)
    with db:
        db.execute('DELETE FROM candidate_pairs')
        db.execute('DELETE FROM candidate_members')
        db.execute('DELETE FROM candidate_groups')
        for group in groups:
            batch=[rows[i] for i in sorted(group)]
            key=hashlib.sha256('|'.join(sorted(r['item'] for r in batch)).encode()).hexdigest()[:20]
            label=min(batch,key=lambda r:(r['authority']!='vendor',len(r['title']),r['item']))['title']
            db.execute('INSERT INTO candidate_groups VALUES (?,?,?,?,?,?,?)',
                       (key,label,len(group),len({r['owner'] for r in batch}),
                        len({r['feed_key'] for r in batch}),evidence(batch),batch[-1]['published_at']))
            for i in group:
                ids[i]=key
                db.execute('INSERT INTO candidate_members VALUES (?,?,?)',(rows[i]['item'],key,rows[i]['owner']))
        db.executemany('INSERT INTO candidate_pairs VALUES (?,?,?,?,?)',
            [(rows[i]['item'],rows[j]['item'],sim,reason,'grouped' if ids[i]==ids[j] else 'compare')
             for (i,j),(_,sim,reason) in edges.items()])
        if db.execute('PRAGMA foreign_key_check').fetchone() or db.execute(
                'SELECT count(*) FROM event_evidence').fetchone()[0]!=len(rows):
            raise ValueError('Incomplete evidence coverage')
    print(len(rows),'reports',len(groups),'groups including singles',len(edges),'links')


def export(db,out):
    out.mkdir(parents=True,exist_ok=True)
    data={}
    for table in ('event_evidence','candidate_pairs'):
        cur=db.execute('SELECT * FROM '+table+' ORDER BY 1,2')
        rows=[dict(r) for r in cur]
        data[table]=rows
        with (out/(table+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=[x[0] for x in cur.description])
            writer.writeheader()
            for row in rows:
                writer.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
                                 for k,v in row.items()})
    template=Path(__file__).with_name('evidence.html').read_text()
    (out/'Events.html').write_text(template.replace('/*DATA*/{}',json.dumps(data).replace('<',r'\u003c')))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('model',type=Path)
    parser.add_argument('--export',type=Path)
    args=parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri()+'?mode=rw',uri=True)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        build(db,args.model)
        if args.export:
            export(db,args.export)
