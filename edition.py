"""Rank private Morning Edition candidates from validated, dated headlines.

A match is a reason to read the original, never a finding about what occurred.
The general catalog and recall queue are deliberately independent of this cut.
"""
from collections import Counter, defaultdict
from datetime import timedelta
import re
import unicodedata
import critical_incidents
from urllib.parse import urlsplit

CAPS = dict(security=3, ediscovery=1, legislation=1, models=1, leadership=1)
CHANGELOG = {'claude', 'openai-api', 'gemini', 'grok', 'deepseek'}


def words(pattern):
    return re.compile(r'\b(?:' + pattern + r')\b')


AI = words(r'ai|artificial intelligence|genai|llms?|large language models?|deepfakes?|'
           r'chatgpt|gpt-?\d+|openai|claude|anthropic|gemini|deepseek|grok|copilot|'
           r'agentic|rogue (?:ai )?agents?|autonomous agents?|prompt injection|machine learning|generative ai')
NOISE = words(r'webinars?|roundup|recap|threatsday|more stories|tutorial|predictions?|'
              r'weekly digest|best practices|how to|how you can|preventing|protecting|guide to|simulation|'
              r'proof of concept|researcher-planted|experiment|sponsored|podcast')
ABUSE = words(r'rogue|malicious|weaponiz\w*|extortion|ransomware|phishing|espionage|'
              r'fraud|scams?|disinformation|deceptive|impersonat\w*|data theft|'
              r'without (?:user )?(?:permission|authorization|approval|consent)|'
              r'(?:agents?|bots?) (?:deleted|deletes|wiped|wipes|destroyed|destroys)|went rogue|ignore[sd]? (?:its |the )?(?:orders|instructions)|'
              r'exfiltrat\w*|steals?|stole|surveillance|misuse|abuse[ds]?|deepfake campaign')
ATTACK = words(r'hack(?:ed|s|ers?|ing)?|breach(?:es|ed)?|cyberattacks?|cyber-attacks?|'
               r'intrusions?|leak(?:ed|s)?|expos(?:ed|es|ing|ure)|security incident|'
               r'compromis(?:ed|es)|unauthorized access|backdoors?|malware|'
               r'attack(?:s|ers|ed|ing)?|exploit(?:ed|s|ing)|hijack\w*')
DISCOVERY = words(r'e-?discovery|electronic discovery|document review|privilege review|'
                  r'legal holds?|litigation holds?|evidence preservation|discovery sanctions|'
                  r'predictive coding|technology.assisted review|privilege logs?|document production')
IMPACT = words(r'court|judge|rul(?:ing|es|ed)|sanctions?|orders?|mandates?|approves?|'
               r'requires?|rejects?|launch(?:es|ed)?|first|adopts?|authorizes?|'
               r'spoliation|prohibits?|bans?|landmark|overturns?|compels?|waiver')
LAW = words(r'laws?|act|legislation|bills?|regulations?|rules?|executive order|treaty')
MILESTONE = words(r'enact(?:ed|s)?|sign(?:ed|s)|passes|passed|veto(?:es|ed)?|'
                  r'final approval|adopts?|adopted|enters into force|takes effect|'
                  r'struck down|strikes down|overturns?|finalizes?|upholds?|becomes law')
MINOR = words(r'api|sdk|patch|preview|beta|pricing|discount|faster|cheaper|rollout|'
              r'support|integration|access|extension|plugin|features?|now available|deprecat\w*|limited access|update[sd]?|changelog|retirement')
FRONTIER = words(r'(?:first |new |dedicated )?frontier (?:\w+ ){0,2}models?|'
                 r'breakthrough|state.of.the.art|first (?:ever )?(?:multimodal|reasoning) model|'
                 r'first (?:ai |model )?to (?:solve|surpass|outperform)|'
                 r'(?:introducing|launches|releases|unveils) (?:the )?(?:gpt-?\d+|'
                 r'gemini \d+|claude \d+|llama \d+|grok \d+)(?![.]?\d)')
SPEAKER = words(r'sam altman|dario amodei|demis hassabis|sundar pichai|jensen huang|'
                r'elon musk|mark zuckerberg|satya nadella|arthur mensch|lisa su|'
                r'(?:openai|anthropic|google|nvidia|meta|microsoft|xai|mistral) ceo')
REMARK = words(r'says|said|calls|warns|warned|tells|predicts|claims|announces|'
               r'argues|urges|declares|admits|rejects|defends|insists|expects')
STOP = set('this that will from with what about says said warns tells claims predicts '
           'artificial intelligence could would should into over have their must next'.split())


def normalize(title):
    return re.sub('[‐‑–—]', '-', unicodedata.normalize('NFKC', title).casefold())


def speaker(title):
    for person in SPEAKER.finditer(title):
        if REMARK.match(title[person.end():].strip(" ,:'’")):
            return person.group(), set(re.findall('[a-z]{4,}', title[person.end():])) - STOP


def classify(row, related):
    title = normalize(row['title'])
    if row['feed_key'] in CHANGELOG or NOISE.search(title):
        return None
    # A short case title can omit the publisher's explicit AI misuse series.
    if row['feed_key'] == 'openai-news' and 'url' in row.keys():
        link = urlsplit(row['url'])
        if (link.scheme == 'https' and link.netloc == 'openai.com' and re.match(
                r'^/(?:index|global-affairs)/disrupting-malicious-uses-of-ai(?:[-/]|$)',link.path)):
            return 'security', 'Publisher report in the malicious AI use series', 100
    if AI.search(title):
        if DISCOVERY.search(title) and IMPACT.search(title):
            return 'ediscovery', 'AI in discovery practice or litigation', 95
        if LAW.search(title) and MILESTONE.search(title):
            return 'legislation', 'AI legislation or binding rule milestone', 90
        if (ABUSE.search(title) or ATTACK.search(title)) and not re.search(
                r'\b(?:may|could|might|would|hypothetical|risks?|potential)\b', title):
            misuse = bool(ABUSE.search(title) or words('agent|agents').search(title))
            return 'security', ('Possible AI misuse or unsafe agent behavior' if misuse
                                else 'Reported AI-related security incident'), 100 if misuse else 94
    if row['authority'] == 'reporting' and (who := speaker(title)):
        for other in related:
            other_title = normalize(other['title'])
            peer = speaker(other_title)
            if (other['authority'] == 'reporting' and peer and peer[0] == who[0]
                    and re.sub(r'\W+', ' ', other_title).strip() != re.sub(r'\W+', ' ', title).strip()
                    and len(peer[1] & who[1]) >= 2
                    and (AI.search(title) or AI.search(other_title))):
                return 'leadership', 'Similar CEO remarks covered by multiple outlets', 80
    if (row['authority'] in ('vendor', 'reporting') and FRONTIER.search(title)
            and not MINOR.search(title) and not SPEAKER.search(title)
            and (AI.search(title) or 'frontier' in title)
            and re.search(r'\b(?:launch\w*|introduc\w*|releases?|unveils?|achiev\w*|'
                          r'surpasses|first|breakthrough|sets|outperforms)\b', title)):
        return 'models', 'Potential frontier model or capability milestone', 85


def select(db, as_of):
    """Read the last 14 days, ranking at most one headline per candidate event."""
    if as_of.utcoffset() != timedelta(0):
        raise ValueError('Expected a timezone-aware UTC timestamp')
    groups = defaultdict(list)
    for row in db.execute("""SELECT e.* FROM event_evidence e JOIN recall_queue q USING(item)
        WHERE q.prior_status != 'invalid' AND e.published_at BETWEEN ? AND ?
        ORDER BY e.published_at DESC, e.item""",
        ((as_of - timedelta(days=14)).isoformat(), as_of.isoformat())):
        groups[row['cluster_id']].append(row)
    ranked = []
    for group in groups.values():
        # Syndicated headlines count once, even when punctuation varies.
        distinct = {}
        for row in group:
            distinct.setdefault(re.sub(r'\W+', ' ', normalize(row['title'])).strip(), row)
        group = list(distinct.values())
        for row in group:
            related = [r for r in group if r['organization'] != row['organization']
                       and r['url'] != row['url']]
            alert = critical_incidents.flag(row) if row['feed_key'] not in CHANGELOG else None
            urgent = bool(alert and alert.level=='critical')
            result = ('security', alert.reason, 100) if urgent else classify(row, related)
            if not result:
                continue
            topic, reason, score = result
            if topic == 'security' and words(
                    r'breach(?:es|ed)?|stole|steals?|exfiltrat\w*|went rogue|without permission|'
                    r'ransomware|extortion|espionage|unauthorized access').search(normalize(row['title'])):
                score += 12
            outlets = {r['organization'] for r in related if r['authority'] == 'reporting'}
            shared = 'evidence' in row.keys() and row['evidence']=='Shared reporting'
            if not shared:
                score += min(len(outlets), 2) * 8
            if alert and topic=='security':
                reason = alert.reason
                if shared:
                    reason += '. Both outlets draw on shared reporting'
                elif related:
                    reason += '. Check whether the reports share an original source'
            ranked.append((urgent, score, row['published_at'], row['item'], topic, reason, row, related))
    used, titles, urls, counts, selected = set(), set(), set(), Counter(), []
    for urgent, _, _, item, topic, reason, row, related in sorted(ranked, reverse=True):
        title = normalize(row['title'])
        if (row['cluster_id'] in used or title in titles or row['url'] in urls
                or counts[topic] >= CAPS[topic]):
            continue
        alert = critical_incidents.flag(row) if topic=='security' else None
        selected.append(dict(item=item, topic=topic, reason=reason,
                             priority=alert.level if alert else 'standard',
                             sector=alert.sector if alert else None,
                             evidence_items=[r['item'] for r in related]))
        counts[topic] += 1
        used.add(row['cluster_id'])
        titles.update(normalize(r['title']) for r in groups[row['cluster_id']])
        urls.update(r['url'] for r in groups[row['cluster_id']])
    return selected
