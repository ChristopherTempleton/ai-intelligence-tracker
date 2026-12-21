"""Prioritize validated links-1 metadata at build time. No event dates or new claims."""
from datetime import datetime
import re
import unicodedata


def _terms(pattern):
    return re.compile(r'\b(?:' + pattern + r')\b').search


_HOLD = _terms(
    r'may|might|could|would|if|potential|possible|likely|apparently|reportedly|alleg\w*|'
    r'suspect\w*|unconfirmed|unverified|investigating|investigates|investigation into|rumou?r(?:s|ed)?|claims?|den(?:y|ies|ied)|disputes?|'
    r'incorrect|inaccurate|untrue|unfounded|refut(?:e|es|ed)|rul(?:e|es|ed|ing) out|'
    r'no|not|never|false|debunk\w*|hoax|simulation|simulated|hypothetical|exercise|fictional|scenario|'
    r'warn\w*|risks?|fears?|plans?|proposes?|promises?|predictions?|expected|aims?|seeks?|'
    r'breach of (?:contract|trust|duty|terms)|breach response|training exercise|in (?:a |an )?(?:test|sandbox)|'
    r'prevent\w*|avert\w*|foiled|thwart\w*|attempted|near miss|drill|test run|proof of concept|'
    r'explained|speculation|'
    r'repost(?:ed)?|roundup|recap|in other news|digest|year in review|weekly|opinion|podcast|'
    r'guide|tutorial|how to|best practices|lessons|tips|webinars?|sponsored|'
    r'promo\w*|funding|valuation|raises|award\w*|sign up|join us|watch now|'
    r'supercharge|unlock|superior|breakthrough of the year|game chang\w*|groundbreaking|'
    r'revolution\w*|unprecedented|ultimate|best ever|huge gains|workshop|timeline|'
    r'preview|beta|pricing|discount|now available|rollout|integration|changelog|sdk|api update')
_AI = _terms(r'ai|artificial intelligence|machine learning|llms?|deepfakes?|chatgpt|'
             r'gpt(?: [a-z]+)? ?\d+|claude|gemini|language models?|frontier (?:\w+ ){0,2}models?')
_BILL = re.compile(r'BILLS-(\d+)(hr|s)(\d+)(enr|eh|es|eah|eas|rh|rs|rfs|rfh)/?$')
_AUTHORIZED = _terms(
    r'authori[sz]ed|white hat|penetration test(?:ing)?|as (?:instructed|requested|directed)|'
    r"(?:at|on|upon) (?:[\w'’]+ ){0,3}request|"
    r"with (?:[\w'’]+ ){0,3}(?:permission|approval|authori[sz]ation|consent)")
_INCIDENT = _terms(
    r'(?:confirms?|confirmed|discloses?|disclosed|reports?|reported|suffers?|suffered)'
    r' (?:\w+ ){0,4}(?:breach|intrusion|cyber ?attack|unauthorized access|data theft|ransomware attack)|'
    r'(?:hackers?|attackers?|intruders?) (?:breach|breached|infiltrate|compromise[d]?|steal|stole|exfiltrated)|'
    r'(?:breach|ransomware|cyber ?attack) (?:exposes?|exposed|affects?|affected|disrupts?|disrupted|shuts down)|'
    r'(?:systems?|networks?|records?|accounts?|data) (?:was |were )?(?:breached|compromised|stolen|exposed)')
_STAKES = _terms(
    r'government|federal|department of|justice department|doj|ministry|military|intelligence agency|'
    r'national security|critical infrastructure|hospitals?|healthcare|power grid|utilities|'
    r'emergency|banks?|elections?|airports?|'
    r'\d{5,} (?:records|patients|users|accounts|people)|millions?|\d+(?:[.,]\d+)?[mk]|\d{1,3},\d{3}|patient records|'
    r'openai|microsoft|google|amazon|meta|apple|anthropic')
_AGENT = _terms(r'(?:ai |autonomous |rogue )agents? (?:\w+ ){0,2}'
                r'(?:deletes?|deleted|wipes?|wiped|destroys?|destroyed|leaks?|leaked|transferred)')
_COURT = _terms(r'(?:court|judge|tribunal) (?:\w+ ){0,2}'
                r'(?:orders?|ordered|compels?|compelled|sanctions?|sanctioned|rules|ruled|bars|upholds|rejects)')
_DISCOVERY = _terms(r'e ?discovery|document (?:review|production)|privilege (?:review|logs?)|'
                    r'(?:legal|litigation) holds?|spoliation|preservation of evidence|discovery sanctions|'
                    r'(?:preserv(?:ation of|e)|produc(?:tion of|e)) (?:ai |chatgpt )?(?:chat logs|messages|prompts)')
_RESEARCH = _terms(r'study|researchers?|scientists?|trial|replication|evaluation|audit|benchmark')
_SURVEY = _terms(r'survey|poll|concerns?')
_RESULT = _terms(r'finds?|found|show(?:s|ed)?|demonstrates?|outperforms?|fails? to replicate|'
                 r'replicates?|disproves?|reduces?|predicts?|identifies|detects?|solves?|surpasses?')
_MEASURE = _terms(r'measur(?:ing|es|ed)|evaluat(?:ing|es|ed)|benchmark(?:ing|s|ed)|testing')
_IMPACT = _terms(r'oversight|safety|deception|bias|hallucinations?|reasoning|diagnos\w*|'
                 r'cancer|disease|proteins?|drug discovery|mathematics|weather|climate|reproducibility')
_LAUNCH = _terms(r'introducing|introduces|launches|releases|unveils|debuts')
_CAPABILITY = _terms(r'frontier (?:\w+ ){0,2}model|full duplex|native multimodal|'
                     r'real time (?:voice|video|translation)|'
                     r'(?:first|new) (?:reasoning|multimodal) model')
_ACTION = _terms(r'(?:ftc|fcc|fda|faa|regulators?|commission|court|judge|government|eu|agency) '
                 r'(?:fines|penalizes|bans|halts|suspends|blocks|mandates|orders|requires|restricts)')
_HARM = _terms(r'without (?:user )?(?:approval|permission|authorization)|production|customer data')
_INITIATIVE = _terms(r'launches|initiates|issues|publishes')
_STANDARD = _terms(r'deepfakes?|forensics|testing|standards?|guidance|evidence')


def _priority(item, text):
    """Return a relative weight and optional bill identity. Match explicit signals only."""
    if ('?' in text or '!!' in text or _HOLD(text) or
            re.match(r'^(?:did|does|can|will|is|was|why|how|what|when)\b', text) or re.search(r"n['’]t\b", text)):
        return None
    ai = _AI(text)
    if item['publisher'] == 'GovInfo':
        # Require agreement between the displayed version and the official link.
        text = re.sub(r'^h\.r\.|^s\.', lambda m: m[0].replace('.', ''), text)
        match = _BILL.fullmatch(item['url'].split('/details/')[-1])
        if match and ai:
            congress, chamber, number, version = match.groups()
            if text.startswith(f'{chamber} {number} ({version}) '):
                weight = 90 if version == 'enr' else 80 if version.startswith('e') else 65
                return weight, (congress, chamber, number)
        return None
    # Significance can stand on its own. Do not assign an AI role or rewrite topics.
    if (_INCIDENT(text) and _STAKES(text)) or (_AGENT(text) and _HARM(text)):
        if _AUTHORIZED(text):
            return None
        return 100, None
    if _COURT(text) and _DISCOVERY(text):
        return 90, None
    if not ai:
        return None
    if _ACTION(text):
        return 85, None
    if item['publisher'] == 'NIST' and _INITIATIVE(text) and _STANDARD(text):
        return 80, None
    if _SURVEY(text):
        return None
    if _RESEARCH(text) and _RESULT(text) and _IMPACT(text):
        return 90, None
    if _MEASURE(text) and _IMPACT(text) and item['publisher'] in (
            'Google AI', 'Google DeepMind', 'Microsoft Research', 'OpenAI News', 'NIST'):
        return 72, None
    if _LAUNCH(text) and _CAPABILITY(text):
        return 86, None
    return None


def select(items, checked):
    """Return up to five positions without mutating items. Age is elapsed feed time."""
    at = datetime.fromisoformat(checked)
    seen_titles, seen_urls = set(), set()
    ranked = []
    # Anchor copies across the whole packet before applying the shorter cutoff.
    for pos, item in sorted(enumerate(items), key=lambda pair: (pair[1]['date'], pair[1]['url'])):
        text = unicodedata.normalize('NFKC', item['title']).casefold()
        text = re.sub(r'[-‐‑–—\s]+', ' ', text).strip()
        candidate = _priority(item, text)
        if not candidate:
            continue
        weight, bill = candidate
        # Cosmetic punctuation and a repost label do not renew a headline.
        text = re.sub(r'^(?:updated?|breaking)\b[: ]*', '', text)
        text = re.sub(r'\b([a-z])\.([a-z])\.\s', r'\1\2 ', text)
        text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', text)
        # Keep version numbers and percentages, ignore sentence punctuation.
        key = tuple(re.findall(r'\d+(?:[.,]\d+)*%?|[^\W\d_]+', text))
        url = item['url'].rstrip('/')
        repeated = key in seen_titles or url in seen_urls
        seen_titles.add(key)
        seen_urls.add(url)
        age = at - datetime.fromisoformat(item['date'])
        if repeated or not 0 <= age.days < 5:
            continue
        # Compound once per full 24 hours. Integer arithmetic keeps ties exact.
        score = weight * 4**age.days * 5**(4 - age.days)
        ranked.append((-score, age, url, pos, bill))

    picks, bills = [], set()
    for _, _, _, pos, bill in sorted(ranked):
        if bill is not None:
            if bill in bills:
                continue
            bills.add(bill)
        picks.append(pos)
        if len(picks) == 5:
            break
    return picks
