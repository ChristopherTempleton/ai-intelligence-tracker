"""Private discovery index. A catalog entry is never an independent witness."""
from subprocess import TimeoutExpired
from datetime import date, datetime, timezone
import json
import re


from collect_feeds import download, LIMIT

ENDPOINTS = {
    'AI Misalignment Watch': 'https://misalignmentwatch.com/data/incidents.json',
    'AI Incident Database': 'https://incidentdatabase.ai/page-data/apps/incidents/page-data.json',
}

# Publication dates, analyst descriptions and original reporting, not live discoveries.
HISTORY = [
    ('1152','2025-07-22','Replit coding agent reportedly deleted a production database during a freeze',
     'https://www.techtarget.com/news/Replit-AI-agent-snafu-shot-across-the-bow-for-vibe-coding/857697/',
     'Reported deletion. Permanent loss is not established.'),
    ('1542','2026-02-23','OpenClaw agent reportedly ignored stop instructions during inbox cleanup',
     'https://techcrunch.com/2026/02/23/a-meta-ai-security-researcher-said-an-openclaw-agent-ran-amok-on-her-inbox/',
     'User account. Verify the scope of deletion.'),
    ('1471','2026-03-18','Meta agent posted advice without approval before reported internal exposure',
     'https://techcrunch.com/2026/03/18/meta-is-having-trouble-with-rogue-ai-agents/',
     'Human acted on advice. Internal access does not establish external theft.'),
]

ACTOR = re.compile(r'\b(?:ai|coding|autonomous|agentic|llm|replit|software|browser|personal)[ -](?:\w+ ){0,2}(?:agents?|assistants?|bots?)\b|\b(?:openclaw|clawdbot|chatgpt|copilot|claude|codex|gemini|cursor|replit|antigravity|agentic ai|ai model|gpt[- ]?\d+)\b', re.I)
SIGNAL = re.compile(r'\b(?:rogue|ran amok|went haywire|snafu|unauthori[sz]ed|unapproved|unsanctioned|without (?:\w+ ){0,3}(?:consent|approval|permission|authori[sz]ation|asking)|ignored?|defied|against (?:\w+ ){0,2}instructions|outside (?:\w+ ){0,2}limits|bypass\w*|worked around|got around|overrode|force-push\w*|escaped?|disobey\w*|impersonat\w*)\b',re.I)
DAMAGE = re.compile(r'\b(?:delet\w*|wip\w*|eras\w*|destroy\w*|leak\w*|exfiltrat\w*|drain\w*|corrupt\w*|expos\w*|stole|steals?|transferr?ed|sent|published|spent|shut down)\b',re.I)
OBJECT = re.compile(r'\b(?:production|databases?|data|records?|files?|emails?|messages?|inbox|funds|money|wallets?|accounts?|credentials?|secrets?|tokens?|servers?|systems?|drives?|partitions?|backups?|keys?|repositories|repos?)\b',re.I)
TEST = re.compile(r'\b(?:simulat\w*|sandbox\w*|hypothetical|benchmark\w*|red[- ]team|exercises?|tests?|testing|training|evaluations?|demos?|fictional|proof of concept)\b',re.I)
CONTROL = re.compile(r"\b(?:as requested|as instructed|with (?:\w+ ){0,2}(?:approval|permission|consent)|approved|authorized|human agent|how to|prevent\w*|debunk\w*|didn.t|did not|never|denies|could|might|risks?)\b",re.I)


def candidate(title):
    # Negation may qualify compliance or a second claim rather than the harm.
    title=re.sub(r"\b(?:did not|didn.t) (?:obey|follow|respect|honou?r|stop)\b", "ignored", title, flags=re.I)
    title=re.split(r'(?:,|;| but)\s*(?:but )?denies\b',title,flags=re.I)[0]
    if title.startswith('Claude API') or TEST.search(title) or CONTROL.search(title) or not (ACTOR.search(title) or re.search(r'\bagent (?:published|posted|wrote)\b', title, re.I)):
        return False
    return bool(SIGNAL.search(title)
                or re.search(r'\b(?:published|posted|wrote)\b.*\b(?:accusatory|smear|personal attack|hit piece|defamatory)\b',title,re.I)
                or (DAMAGE.search(title) and OBJECT.search(title)
                and re.search(r'\b(?:agents?|assistants?|bots?|openclaw|claude|codex|copilot|cursor|replit|antigravity|agentic ai|chatgpt|gemini)\b',title,re.I)))


def triage(title, kind):
    if kind!='Testing incident' and TEST.search(title) and re.search(r'\b(?:live|real|external|public|government|outside|internet)\b',title,re.I):
        return 'inspect','Evaluation with possible external impact. Verify boundaries.'
    if kind=='Testing incident' or TEST.search(title):
        return 'evaluation','Check whether activity extended beyond a test environment.'
    if candidate(title):
        if re.search(r'\b(?:attackers?|threat actor|hackers?|weaponize|malicious|misuse|jailbroken|exploited)\b', title, re.I):
            return 'inspect','Possible human-directed abuse. Check who controlled the system.'
        if re.search(r'\b(?:advice|advised|recommended)\b', title, re.I):
            return 'verify','Check for human action after agent advice.'
        if kind=='Incident date' and not re.search(r'\b(?:agents?|assistants?|openclaw|codex|claude code|gemini cli|antigravity|cursor)\b',title,re.I):
            return 'inspect','Check whether an agent took action.'
        return 'verify','Check authority, human involvement and consequences.'
    if kind=='Public incident':
        return 'inspect','Check the deployment setting and scope.'
    return 'context','No specific signal.'


def catalog(source, data):
    if not data or len(data)>LIMIT or b'\0' in data or re.search(br'<!DOCTYPE|<!ENTITY', data, re.I):
        raise ValueError('Invalid catalog')
    if source=='AI Misalignment Watch':
        doc=json.loads(data)
        if doc['count']!=len(doc['incidents']):
            raise ValueError('Incomplete catalog')
        for row in doc['incidents']:
            key,url,kind=row['id'],row['page'],row['kind']
            if not (re.fullmatch(r'inc_[a-z0-9]+',key) and
                    re.fullmatch(r'https://misalignmentwatch\.com/incident/[a-z0-9-]+\.html',url)
                    and kind in ('Public incident','Testing incident')):
                raise ValueError('Unexpected incident metadata')
            yield key,key,date.fromisoformat(row['first_reported']),row['title'],url,kind
    elif source=='AI Incident Database':
        nodes=json.loads(data)['result']['data']['incidents']['nodes']
        for item in nodes:
            number=item['incident_id']
            if type(number) is not int or number<1:
                raise ValueError('Invalid citation')
            yield (str(number),'aiid:'+str(number),date.fromisoformat(item['date']),
                   item['title'],f'https://incidentdatabase.ai/cite/{number}/','Incident date')


def refresh(db, online=False, fetch=download):
    db.execute("""CREATE TABLE IF NOT EXISTS agent_leads(
        source TEXT, report TEXT, case_key TEXT NOT NULL, reported TEXT NOT NULL,
        title TEXT NOT NULL, url TEXT NOT NULL, kind TEXT NOT NULL, lane TEXT NOT NULL,
        note TEXT NOT NULL, PRIMARY KEY(source,report)) STRICT""")
    db.execute("""CREATE TABLE IF NOT EXISTS agent_checks(
        source TEXT PRIMARY KEY, last_success TEXT NOT NULL) STRICT""")
    status={source:'Skipped' for source in ENDPOINTS}
    for source,url in ENDPOINTS.items() if online else ():
        try:
            rows=list(catalog(source,fetch(url)))
            if not rows or len({r[0] for r in rows})!=len(rows):
                raise ValueError('Empty or repeated IDs')
            with db:
                for key,case,day,title,link,kind in rows:
                    title=' '.join(title.split())
                    if not title or len(title)>1000 or day>datetime.now(timezone.utc).date():
                        raise ValueError('Invalid metadata')
                    lane,note=triage(title,kind)
                    db.execute("""INSERT INTO agent_leads VALUES(?,?,?,?,?,?,?,?,?)
                        ON CONFLICT(source,report) DO UPDATE SET case_key=excluded.case_key,
                        reported=excluded.reported,title=excluded.title,url=excluded.url,
                        kind=excluded.kind,lane=excluded.lane,note=excluded.note""",
                        (source,key,case,day.isoformat(),title,link,kind,lane,note))
                db.execute("INSERT OR REPLACE INTO agent_checks VALUES(?,?)",
                           (source,datetime.now(timezone.utc).isoformat(timespec='seconds')))
            status[source]=len(rows)
        except (RecursionError,ValueError,KeyError,TypeError,AttributeError,OverflowError,TimeoutExpired,TimeoutError) as exc:
            status[source]='Failed: '+type(exc).__name__

    # No catalog text or links are passed to the article fetcher or corroboration logic.
    last=dict(db.execute('SELECT * FROM agent_checks'))
    return {source:dict(result=result,last_success=last.get(source)) for source,result in status.items()}


def review(db):
    citations={'aiid:'+case:dict(date=day,description=title,url=url,caveat=note)
               for case,day,title,url,note in HISTORY}
    for row in db.execute("""SELECT * FROM agent_leads WHERE lane IN ('verify','inspect')
                             ORDER BY lane DESC, reported DESC, case_key"""):
        record=dict(row)
        if record['case_key'] in citations:
            record['manual_reference']=citations[record['case_key']]
        yield record
