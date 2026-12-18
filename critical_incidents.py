"""Headline triage for human review. An urgency flag never verifies a claim."""
from dataclasses import dataclass
import re
import unicodedata
from agent_watch import candidate, TEST, CONTROL


def words(pattern):
    return re.compile(r'\b(?:' + pattern + r')\b')


SECTORS = {
    'government': words(r'government|federal (?:agency|agencies|bureau)|doj|justice department|'
                        r'department of \w+|ministry|minist(?:er|ries)|pentagon|municipal|'
                        r'city hall|treasury|parliament|white house|state agency|courthouse|'
                        r'public agency|intelligence agency|military|police|fbi|nasa'),
    'infrastructure': words(r'critical infrastructure|power (?:plant|grid)|electric grid|utilities|utility|'
                            r'water (?:supply|treatment|system|plant)|pipeline operator|telecoms?|'
                            r'emergency (?:communications?|alert|services?)|airports?|railways?|grid control'),
    'finance': words(r'banks?|banking|credit unions?|financial (?:institutions?|services)|'
                     r'payment (?:network|processor)|stock exchange|insurer|fintech|wire fraud'),
    'healthcare': words(r'hospitals?|healthcare|health care|medical (?:center|records?)|'
                        r'patient (?:data|records?)|health system|clinics?'),
    'enterprise': words(r'fortune (?:100|500)|major (?:company|corporation|firm|retailer|tech company)|'
                        r'multinational|microsoft|amazon|apple|google|meta|nvidia|openai|anthropic|'
                        r'hugging face|deepseek|salesforce|oracle|samsung|tesla'),
}
AI = words(r'ai|artificial intelligence|chatgpt|claude|llms?|deepfakes?|generative ai|'
           r'agentic|autonomous agents?|machine learning|ai agents?|copilot|openclaw|prompt injection')
ROLE = words(r'ai[- ](?:enabled|powered|assisted|driven|generated|based|fueled)|'
             r'(?:using|used|uses|via|with|leveraging|weaponizing) (?:an? )?(?:generative )?(?:ai|chatgpt|claude|llms?)|'
             r'deepfake\w*|prompt injection|agentic|ai (?:agents?|assistants?|chatbots?)')
AGENT = words(r'(?:ai|coding|autonomous|rogue|agentic|openclaw) (?:agents?|assistants?)|openclaw')
HARM = words(r'delet(?:ed|es)|wip(?:ed|es)|destroy(?:ed|s)|eras(?:ed|es)|leak(?:ed|s)|'
             r'shut(?:s)? down|divert(?:ed|s)|transferr?ed|exfiltrat(?:ed|es)|'
             r'expos(?:ed|es)|stole|steals|sent|sends|publish(?:ed|es)|disrupt(?:ed|s)')
ASSET = words(r'data|databases?|files?|emails?|inbox|records?|funds|money|secrets?|'
              r'credentials?|accounts?|keys|production|systems?|grid|servers?|payments?|'
              r'configurations?|configs?|code|messages?|documents?|services?|information')
UNSAFE = words(r'without (?:human |user |explicit )?(?:approval|authorization|permission|consent)|'
               r'went rogue|rogue|despite (?:a )?(?:stop|freeze)|against instructions|'
               r'ignored (?:a |the )?(?:stop|instructions)|unauthorized|accidentally')
ATTACK = words(r'breach(?:ed|es)?|hack(?:ed|s)|cyber[- ]?attacks?|ransomware attack|'
               r'intrusions?|security incident|compromis(?:e|ed|es)|unauthorized access|'
               r'data (?:exposure|theft|leak)|disclos(?:ed|es) (?:an? )?attack')
UNCERTAIN = words(r'suspected|alleged\w*|possible|potential|unconfirmed|reportedly|'
                  r'claims?|investigating whether|amid|during (?:an? )?ai|after (?:an? )?ai wave')
EXCLUDE = words(r'threatsday|roundup|weekly digest|recap|simulat\w*|hypothetical\w*|exercise|researcher-planted|test(?:s|ed|ing)?|'
                r'demo(?:nstrat\w*)?|proof of concept|tutorial|how to|guidance|guide|'
                r'webinar|predictions?|training|benchmark\w*|fictional|what if|could|would|'
                r'might|can|may|if|risks?|warns?|prevents?|prevented|preventing|avoided|'
                r'blocked|foiled|thwarted|protect\w*|denies|denied|deny|never|not|no|'
                r'false alarm|debunk\w*|didn.t|wasn.t|charges|indicts|prosecutes|'
                r'arrests|sentences|sues|fines|investigates attacks? on')
DEFENSIVE = words(r'detect\w*|discover\w*|identify|identified|identifies|investigat\w*|'
                  r'analys\w*|analyz\w*|spot(?:s|ted)?|alerted|flags?|flagged|scan\w*|'
                  r'remediat\w*|patch\w*|defen\w*|monitor\w*|combat\w*')
AUTHORIZED = words(r'authorized|approved|intentionally|with (?:user |human )?(?:permission|approval)|'
                   r'as (?:instructed|requested|planned)|routine|human agent|malicious files|malware files')
LOSS = re.compile(r'\b(?:drain(?:s|ed|ing)?|lost|loses|stole|steals?|siphon(?:ed|s)?) (?:over |nearly )?'
                  r'(?:[$£€][0-9]|[0-9,.]+ (?:million|billion|dollars))')
DESTRUCTIVE = words(r'deleted|deletes|wiped|wipes|destroyed|destroys|leaked|stole|steals|'
                    r'exfiltrated|erased|shut down|shuts down|diverted|disrupted|exposed')
AI_SERVICE = words(r'openai|chatgpt|anthropic|deepseek|hugging face')


@dataclass(frozen=True)
class Alert:
    level: str
    sector: str
    reason: str


def classify(title):
    text = unicodedata.normalize('NFKC', title).casefold()
    text = re.sub('[‐‑–—]', '-', text)
    text = re.sub(r'\b(?:in|during|on) may\b|\bmay (?=\d)', ' ', text)
    text = re.split(r'(?:[,;] | but | with )(?:but )?no (?:money|funds|data|passwords?|disruption|records?)\b',text)[0]
    if candidate(title) and words(r'did not|didn.t|denies').search(text):
        return Alert('verify','agent','Check which action or consequence was denied')
    if AGENT.search(text) and (TEST.search(text) or CONTROL.search(text)):
        return None
    if EXCLUDE.search(text) or AUTHORIZED.search(text) or '?' in text:
        return None
    sector = next((name for name,p in SECTORS.items() if p.search(text)),None)
    damage = HARM.search(text) and ASSET.search(text)
    unsafe = UNSAFE.search(text)
    agent = AGENT.search(text) or (unsafe and words('utility agent').search(text))
    if candidate(title) and words('advice|advised|recommended|suggestion').search(text):
        return Alert('verify','agent','Check who acted on the advice and what was exposed')
    if agent and damage and (unsafe or DESTRUCTIVE.search(text)):
        if (UNCERTAIN.search(text) or DEFENSIVE.search(text)
                or ('rogue agent' in text and not AI.search(text))):
            return Alert('verify','agent','Check reported agent action and actual consequences')
        return Alert('critical','agent','Reported agent harm. Verify authorization and consequences')
    fallback = Alert('verify','agent','Check authority, human involvement and actual impact') if candidate(title) else None
    if not sector or not (ATTACK.search(text) or LOSS.search(text)
                          or (damage and (unsafe or DESTRUCTIVE.search(text)))):
        return fallback
    if not (AI.search(text) or AI_SERVICE.search(text)):
        return fallback
    if UNCERTAIN.search(text) or DEFENSIVE.search(text) or not ROLE.search(text):
        return Alert('verify',sector,'Check the incident and the specific role of AI')
    return Alert('critical',sector,'Reported high-impact incident. Verify AI involvement and impact')


def flag(row):
    if row['authority'] not in ('government','reporting','vendor','research'):
        return None
    if row['feed_key'] in ('openai-api','claude','gemini','grok','deepseek','us-bills'):
        return None
    return classify(row['title'])


def refresh(db):
    # Rebuild on the same snapshot as the candidate groups, including overflow.
    db.execute('''CREATE TABLE IF NOT EXISTS incident_review(
        item TEXT PRIMARY KEY REFERENCES candidate_members(item) ON DELETE CASCADE,
        level TEXT NOT NULL CHECK(level IN ('critical','verify')),
        sector TEXT NOT NULL, reason TEXT NOT NULL) STRICT''')
    db.execute('DELETE FROM incident_review')
    for row in db.execute('''SELECT e.* FROM event_evidence e JOIN recall_queue q USING(item)
                              WHERE q.prior_status!='invalid' ORDER BY item'''):
        alert = flag(row)
        if alert:
            db.execute('INSERT INTO incident_review VALUES (?,?,?,?)',
                       (row['item'],alert.level,alert.sector,alert.reason))
