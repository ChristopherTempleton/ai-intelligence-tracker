"""Build a private, offline reading copy. Never deploy the generated file."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

import edition
import critical_incidents

ROOT = Path(__file__).resolve().parent
LABELS = dict(security='Security & misuse', ediscovery='AI in eDiscovery',
              legislation='AI legislation', models='Frontier models', leadership='CEO remarks')


def save(db, as_of):
    picks = edition.select(db, as_of)
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS morning_edition(
            position INTEGER PRIMARY KEY, item TEXT UNIQUE NOT NULL REFERENCES candidate_members(item)
            ON DELETE CASCADE, topic TEXT NOT NULL, reason TEXT NOT NULL,
            evidence_items TEXT NOT NULL, selected_at TEXT NOT NULL) STRICT""")
        critical_incidents.refresh(db)
        db.execute('DELETE FROM morning_edition')
        db.executemany('INSERT INTO morning_edition VALUES (?,?,?,?,?,?)', [
            (i, p['item'], p['topic'], p['reason'], json.dumps(p['evidence_items']), as_of.isoformat())
            for i,p in enumerate(picks,1)])
    return picks


def preview(db, as_of, output):
    picks = {p['item']:p for p in edition.select(db,as_of)}
    records = []
    peers = {r['item']:r for r in db.execute("SELECT item,organization,url FROM event_evidence")}

    for r in db.execute("""SELECT e.*, q.prior_status, q.suggested_topic
        FROM event_evidence e JOIN recall_queue q USING(item) ORDER BY published_at DESC"""):
        pick = picks.get(r['item'])
        topic = pick['topic'] if pick else r['suggested_topic']
        url = r['url']
        if r['prior_status']=='invalid' or urlsplit(url).scheme!='https':
            url = ''
        alert = critical_incidents.flag(r) if r['prior_status']!='invalid' else None
        label = {'critical':'Critical incident · Verify', 'verify':'Verify AI link'}.get(
            alert.level if alert else None)
        also = [dict(source=peers[i]['organization'],url=peers[i]['url'])
                for i in (pick['evidence_items'] if pick else [])
                if urlsplit(peers[i]['url']).scheme=='https']
        records.append(dict(also=also,id=r['item'],title=r['title'],date=r['published_at'][:10],
            type=LABELS[topic] if pick else r['organization'],
            topic=label or (LABELS[topic] if pick else ''), source=r['organization'], source_url=url,
            category=topic if topic in ('models','security','legislation') else 'news',
            summary=pick['reason'] if pick else (alert.reason if alert else 'Collected headline · Unreviewed')))
    def script_data(x):
        return json.dumps(x,ensure_ascii=True).replace('<',r'\u003c')
    page = (ROOT/'index.html').read_text()
    page = page.replace('<link rel="stylesheet" href="style.css">','<style>'+(ROOT/'style.css').read_text()+'</style>')
    page = page.replace('<script defer src="archive.js"></script>','').replace('<script defer src="dashboard.js"></script>','')
    page = page.replace('Historical archive','Private review · '+str(as_of.date())+' UTC')
    page = page.replace('Selected historical records · Automatic updates are off','Private snapshot · Headlines are unverified leads')
    page = page.replace('Search the full published archive across all topics.', 'Search every collected headline, including routine updates and background material.')
    page = page.replace('Releases, previews and technical papers. Paper dates mark first publication on arXiv.', 'Model coverage, including routine announcements.')
    page = page.replace('Industry announcements and research milestones. Research dates mark first publication on arXiv.', 'Reporting, research and eDiscovery coverage.')
    page = page.replace('Entries use the disclosure date.', 'Dates reflect the source feed.')
    code = 'const archive='+script_data(records)+';const selection='+script_data(list(picks))+';\n'+(ROOT/'dashboard.js').read_text()
    output.write_text(page.replace('</body>', '<script>'+code+'</script></body>'),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    db=sqlite3.connect(args.database.resolve().as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    preview(db, datetime.now(timezone.utc), args.output)
