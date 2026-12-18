"""Build a recall-first, ungrouped review list after semantic_review.py."""
import argparse
import csv
from agent_watch import candidate
import hashlib
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from semantic_review import normalized, vectors
from process_feeds import CONTEXT, INCIDENT
from direct_pages import PAGES, LOGS

BROAD = {"bleeping","hackernews","cisa","nist-news","uk-dsit","ms-ai"}
AI_NAMES = re.compile(r"\b(?:gpt|llama|deepseek|gemma|qwen|grok|nemotron|deepmind|hugging face|"
                      r"prompt injection|model context protocol|mcp servers?|ai agents?|chatbots?|"
                      r"generative models?|neural networks?|agentic|chatgpt|genai|perplexity)\b",re.I)

SIGNALS = [
    "A hacker exposed user records or compromised an AI service in a data breach",
    "An investigation identified AI-assisted fraud, impersonation or criminal abuse",
    "A malicious campaign used AI, malware, surveillance or social engineering",
    "Researchers disclosed a critical security flaw in a language model or AI agent",
    "A new AI model launches with major reasoning, voice, coding or image capabilities",
    "An AI developer expands model availability or releases a new version of its API",
    "A major upgrade or retirement changes which AI models developers can use",
]
SECURITY = re.compile(r"\b(?:breach\w*|compromis\w+|leak(?:ed|s)?|incident|intrusion|unauthorized|"
    r"malware|ransomware|backdoor|phishing|espionage|exploit(?:ed|s)?|cyberattack\w*|"
    r"attacks?|impersonat\w+|deceptive|deception|scams?|fraud\w*|malicious|"
    r"social engineering|threat actors?|data exposure|supply chain attack|vulnerabilit\w+|"
    r"disrupting|covert influence|abuse|jailbreak\w*|prompt injection)\b")
MODEL = re.compile(r"\b(?:gpt|o[134]|sora|dall.e|whisper|codex|claude|gemini|llama|mistral|"
                   r"models?|realtime api|images? \d|image generation|chatgpt|reasoning)\b")
CHANGE = re.compile(r"\b(?:introduc\w+|launch\w*|upgrad\w+|releas\w+|announc\w+|available|"
                    r"availability|access|new|preview|rollout|retir\w+|deprecat\w+|"
                    r"improv\w+|is here|now|update\w*|generation|expan\w+)\b")
VERSION = re.compile(r"^(?:openai )?(?:gpt[- ]\w+|o[134]|sora|dall.e|whisper|clip|codex|image gpt)\b")
POLICY = re.compile(r"\b(?:legislation|regulat\w+|executive order|ai act|ai policy|artificial intelligence|"
                    r"deepfakes?|automated decision|synthetic media|algorithmic|machine learning|ai)\b")


def decide(row, sec, model, *, fallback=True):
    title = normalized(row['title'])
    old = row['score'] or 0
    topic = row['topic'] or 'other'
    if row['status'] == 'invalid':
        return 'check', topic, 'metadata validation failed'
    key = row['feed_key']
    if key in PAGES:
        if SECURITY.search(title) or INCIDENT.search(title):
            return 'priority','security','official vendor security signal, verify scope'
        if re.search(r'\b(?:model[s]?|gpt|llama|grok[- ]?\d|mistral \d|muse|deepseek-v|gemini \d|'
                     r'claude (?:opus|sonnet|haiku)|deprecat\w*|retir\w*|end of life|generally available)\b',title):
            return 'priority','models','vendor model or lifecycle signal'
        return 'secondary','models' if key in LOGS else 'news','direct vendor update, verify impact'
    if candidate(row['title']):
        return 'priority','security','check possible unauthorized agent action'
    if key in BROAD:
        text = title + ' ' + row['tags']
        if not (CONTEXT.search(text) or AI_NAMES.search(text)):
            return 'background',topic,'broad feed, no explicit AI link, retained for audit'
        if INCIDENT.search(title) or SECURITY.search(title) or key in ('bleeping','hackernews','cisa'):
            return 'priority','security','AI signal in security coverage, confirm incident'
        if key in ('nist-news','uk-dsit'):
            return 'policy','legislation','government AI activity, verify status'
        return 'secondary','models','AI research, check impact'
    if key=='securityweek':
        return ('priority' if SECURITY.search(title) or INCIDENT.search(title) else 'secondary',
                'security','AI security coverage, verify affected system')
    if row['feed_key']=='us-bills':
        if topic=='legislation' or POLICY.search(title):
            return 'policy','legislation','possible AI measure, keep every version'
        return 'background',topic,'no explicit AI signal in bill title'
    if old >= 75:
        return 'priority',topic,'previous high score'
    risk = SECURITY.search(title)
    if risk:
        return 'priority','security','security wording: '+risk[0]
    if VERSION.search(title) or (MODEL.search(title) and CHANGE.search(title)):
        return 'priority','models','model name and possible capability or access change'
    if sec >= .48 or model >= .50:
        return 'priority','security' if sec>=model else 'models','strong semantic match'
    if fallback and re.search(r'\b(?:influence (?:activity|content|operation|campaign)|cyber activity|hacks?|hacked|hacking|hackers?)\b',title):
        return 'priority','security','possible operation or compromise'
    if fallback and MODEL.search(title) and (len(title.split())<=5 or re.search(
            r'\b(?:bring|brings|bringing|deploy|deploys|roll out|extend|extends|adopt|adopts|distillation)\b',title)):
        return 'secondary','models','short product title or possible deployment'
    if topic=='legislation' or re.search(r'\b(legislation|regulatory|executive order|ai act)\b',title):
        return 'policy','legislation','possible policy development'
    if (topic in ('security','models') or row['feed_key']=='ms-security' or
            sec>=.32 or model>=.34 or re.search(r'\b(cyber\w*|security|threats?|misuse|'
            r'protections?|dangerous|harmful|influence|surveillance|data loss)\b',title)):
        return 'secondary','security' if sec>=model else 'models','borderline topic or semantic match'
    if key in ('deepmind','google-ai','nvidia','aws','hf-blog') and (
            AI_NAMES.search(title) or re.search(r'\b(?:gemini|models?|llms?|claude|reasoning|transformers?|diffusion)\b',title)):
        return 'secondary','models','model signal in AI publisher feed'
    return 'background',topic,'retained for search and sampling'


DDL = """
CREATE TABLE IF NOT EXISTS recall_decisions(
 item TEXT PRIMARY KEY, feed_key TEXT, guid TEXT, published_at TEXT,
 lane TEXT CHECK(lane IN ('priority','secondary','policy','background','check')),
 suggested_topic TEXT, explanation TEXT, security_similarity REAL, model_similarity REAL,
 UNIQUE(feed_key,guid,published_at),
 FOREIGN KEY(feed_key,guid,published_at) REFERENCES feed_items(feed_key,guid,published_at)
) STRICT;
CREATE VIEW IF NOT EXISTS recall_queue AS
 SELECT d.lane,d.suggested_topic,d.explanation,i.title,i.url,i.published_at,i.feed_key,
 a.status AS prior_status,r.score AS prior_score,a.archive_id,a.related_url,d.item,
 d.security_similarity,d.model_similarity
 FROM recall_decisions d JOIN feed_items i USING(feed_key,guid,published_at)
 JOIN feed_assessments a USING(feed_key,guid,published_at)
 LEFT JOIN relevance r USING(feed_key,guid,published_at);
"""


def retain(decision,previous):
    if previous and decision[0]=='policy':
        return 'secondary','legislation','previous review lead also flagged for policy'
    if previous and decision[0]=='background':
        return 'secondary',previous,'previous review lead retained after rescoring'
    return decision


def rebuild(db, folder):
    db.row_factory = sqlite3.Row
    rows = list(db.execute("""SELECT i.*,a.status,r.score,r.topic FROM feed_items i
        LEFT JOIN feed_assessments a USING(feed_key,guid,published_at)
        LEFT JOIN relevance r USING(feed_key,guid,published_at)
        ORDER BY i.feed_key,i.guid,i.published_at"""))
    if not rows or any(r['status'] is None or (r['score'] is None and r['status'] not in ('invalid','repeat')) for r in rows):
        raise ValueError('Run processing and semantic scoring on this snapshot first')
    matrix = vectors(SIGNALS + [normalized(r['title']) for r in rows],folder)
    sim = matrix[len(SIGNALS):] @ matrix[:len(SIGNALS)].T
    db.executescript(DDL)
    with db:
        previous=dict(db.execute("""SELECT item,suggested_topic FROM recall_decisions
            WHERE lane IN ('priority','secondary')"""))
        db.execute('DELETE FROM recall_decisions')
        for r, values in zip(rows,sim):
            key = r['feed_key'],r['guid'],r['published_at']
            item = hashlib.sha256('\n'.join(key).encode()).hexdigest()[:16]
            sec,model = float(max(values[:4])),float(max(values[4:]))
            db.execute('INSERT INTO recall_decisions VALUES (?,?,?,?,?,?,?,?,?)',
                       (item,*key,*retain(decide(r,sec,model),previous.get(item)),sec,model))
        if db.execute('PRAGMA foreign_key_check').fetchone() or db.execute('SELECT count(*) FROM recall_queue').fetchone()[0]!=len(rows):
            raise ValueError('Incomplete review coverage')


def export(db,folder):
    folder.mkdir(parents=True,exist_ok=True)
    for lane in ['priority','secondary','policy','all']:
        cursor=db.execute("""SELECT * FROM recall_queue WHERE lane=? OR ?='all'
            OR (?='policy' AND lane='secondary' AND suggested_topic='legislation')
            ORDER BY published_at DESC,item""",(lane,lane,lane))
        with (folder/('recall-'+lane+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f)
            writer.writerow([c[0] for c in cursor.description])
            writer.writerows(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
                              for v in row] for row in cursor)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('model',type=Path)
    parser.add_argument('--export',type=Path)
    args=parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri()+'?mode=rw',uri=True)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        rebuild(db,args.model)
        if args.export:
            export(db,args.export)
        for row in db.execute("SELECT lane,count(*) FROM recall_queue GROUP BY lane"):
            print(*row)
