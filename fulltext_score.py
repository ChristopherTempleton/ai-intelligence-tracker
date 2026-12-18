"""Deterministic, offline ranking of candidate passages for human review."""
import re

from analysis_contract import AnalysisResult, Evidence
import edition as ed

words = ed.words
CONTEXT = words(r'may|might|would|could|can|if|potential|possible|hypothetical(?:ly)?|risks?|'
                r'simulat\w*|exercise|scenario|fictional|demonstrat\w*|benchmarks?|'
                r'proof of concept|test(?:ed|ing|s)?|example|tutorial|training|guidance|'
                r'prevent\w*|protect\w*|mitigat\w*|defend\w*|how to')
DENIAL = words(r'no|never|not|without evidence|false alarm|unconfirmed|alleged\w*|'
               r'den(?:y|ies|ied)|ruled out|didn.t|wasn.t|hasn.t|isn.t')
AGENT = words(r'(?:ai|autonomous|coding|rogue) agents?|agentic (?:ai|system|assistant)|ai assistants?')
UNSAFE = words(r'went rogue|rogue|without (?:explicit |user |human )?(?:permission|approval|'
               r'authorization|consent)|ignor(?:ed|es) (?:a |the |its )?(?:stop|orders?|instructions?)|'
               r'disobeyed|bypassed (?:a |the )?(?:guardrails?|controls?|safeguards?)')
DAMAGE = words(r'deleted|wiped|destroyed|sent|transferred|published|modified|removed|'
               r'leaked|exfiltrated|executed|purchased|emailed|deployed|stole|erased|exposed')
INCIDENT = words(r'breached|breach|hacked|compromised|leaked|exposed|unauthorized (?:access|activity)|'
                 r'security incident|stolen|exfiltrated|stole|data theft|data leak|cyberattack|intrusion')
MISUSE = words(r'phishing|ransomware|fraud|scams?|espionage|impersonat\w*|disinformation|'
               r'malware|extortion|credential theft|covert influence|deepfakes?|malicious uses?')
OBSERVED = words(r'used|using|abused|disrupted|observed|detected|identified|investigated|'
                 r'disabled|linked|targeted|deployed|conducted|generated|reported|confirmed|'
                 r'launched|carried out|impersonated|uncovered|exploited|banned')
AI_EXTRA = words(r'ai[ -](?:powered|generated|driven|assisted)|relativity air|language models?|'
                 r'generative artificial intelligence|autonomous (?:system|assistant)s?|machine learning')
LEGAL = words(r'discovery protocol|esi protocol|responsiveness review|responsive documents|'
              r'privileged documents|privileged communications|pre-culling|production of documents|'
              r'production of (?:electronically stored information|esi)|ediscovery|e-discovery')
COURT = words(r'court|judge|magistrate|tribunal|litigation|parties|defendants?|plaintiffs?')
RULING = words(r'ordered|compelled|denied|granted|held|ruled|approved|sanctioned|imposed|'
               r'adopted|required|mandated|rejected|prohibited|shall|must|waived')
POLICY = words(r'bill|legislation|statute|regulation|executive order|ai act|law|final rule|'
               r'ordinance|directive|treaty|regulatory framework')
PENDING = words(r'proposed|proposes?|draft|introduced|would|considering|expected|pending|'
                r'calls for|urged|plans? to|should|seeks? to')
LAUNCH = words(r'launch\w*|introduc\w*|releas\w*|unveil\w*|announc\w*|debut\w*|achieved|surpassed')
CAPABILITY = words(r'frontier|state.of.the.art|breakthrough|first.ever|new generation|'
                   r'outperform\w*|surpassed|flagship|most capable|first (?:multimodal|reasoning)')
MODEL = words(r'models?|llms?|gpt-?\d+|gemini|claude|llama|mistral|grok|deepseek')
SMALL = words(r'api|sdk|patch|pricing|discount|integration|plugin|changelog|deprecat\w*|'
              r'price cut|maintenance|bug fixes|minor update')
BACKGROUND = words(r'previously|last year|years? ago|already|releases? of|publicly released|'
                   r'configuration|customi[sz]ed|fine.tuned|powered by|using existing|built on|'
                   r'policy discussions?|historically|retrospective|based on|in the past')
LAUNCH_EVENT = words(r'launch(?:ed|es|ing)?|introduc(?:e|ed|es|ing)|releas(?:e|ed|es|ing)|'
                     r'unveil(?:ed|s|ing)?|debut(?:ed|s|ing)?|announc(?:e|ed|es|ing)')
ACTION = words(r'issued|launched|released|introduced|unveiled|announced|adopted')
ANAPHORA = re.compile(r'^(?:it|they|the (?:agent|system|service|company|model|attackers?|incident)|'
                      r'this (?:attack|incident|campaign|model|agent|system))\b')
BOUNDARY = re.compile(r'\n+|(?<=[.!?])\s+')


def passages(text):
    """Bound regex input and preserve original Unicode slice positions."""
    start = 0
    for match in BOUNDARY.finditer(text):
        yield from chunks(text, start, match.start())
        start = match.end()
    yield from chunks(text, start, len(text))


def chunks(text, start, end):
    while start < end:
        stop = min(end, start + 800)
        piece = text[start:stop]
        if piece.strip():
            yield start + len(piece)-len(piece.lstrip()), stop - (len(piece)-len(piece.rstrip()))
        if stop == end:
            break
        start = stop - 120


def ai(s):
    return bool(ed.AI.search(s) or AI_EXTRA.search(s) or AGENT.search(s))


DEFENSE = words(r'detect(?:s|ed|ing)?|identif(?:y|ied|ies|ying)|defend(?:s|ed|ing)?|'
                r'flag(?:s|ged|ging)?|scan(?:s|ned|ning)?|block(?:s|ed|ing)?|enumerat\w*|'
                r'locat(?:e|es|ed|ing)|installed|discover(?:s|ed|ing)?')
ACTOR = words(r'scammers?|criminals?|attackers?|threat actors?|fraudsters?|hackers?|'
              r'adversar(?:ies|y)|state.sponsored|espionage campaign')
SPECULATIVE = words(r'could|would|might|may|if|hypothetical(?:ly)?|simulat\w*|scenario|fictional|'
                    r'example|alleged|unconfirmed|should|proposed|expected')
NEGATED_RULING = re.compile(r"\b(?:did not|didn.t|has not|hasn.t|never|no court|no judge)\b")


def signals(s):
    """Scores measure reading priority only. Returns fixed reasons, never quotations."""
    if not ai(s):
        if INCIDENT.search(s) or MISUSE.search(s) or ed.ATTACK.search(s):
            yield 30, 'security', 'security_without_ai_link'
        if ed.DISCOVERY.search(s) or LEGAL.search(s):
            yield 35, 'ediscovery', 'discovery_without_ai_link'
        return
    yield 20, 'news', 'ai_context'
    # Month names and independent disclaimers must not negate a reported event.
    s = re.sub(r'\b(?:in|since|during|on) may\b|\bmay (?=\d)', ' ', s)
    s = re.split(r'(?:,|;|\bbut)\s*(?:but )?(?=no (?:passwords?|credentials?|personal data|customer data|records?)\b)',s)[0]
    denied = bool(DENIAL.search(s))
    context = bool(CONTEXT.search(s) or ed.NOISE.search(s))
    if ed.DISCOVERY.search(s) or LEGAL.search(s):
        if (COURT.search(s) and RULING.search(s) and not SPECULATIVE.search(s)
                and not NEGATED_RULING.search(s)):
            yield 94, 'ediscovery', 'court_review'
        elif ACTION.search(s) and not context and not denied:
            yield 72, 'ediscovery', 'discovery_product_or_practice'
        else:
            yield 58, 'ediscovery', 'discovery_context'
    if POLICY.search(re.sub(r'\blaw (?:firm|school|practice|office|library|student)s?\b', '', s)):
        if ed.MILESTONE.search(s) and not (PENDING.search(s) or denied or context):
            yield 90, 'legislation', 'policy_milestone'
        else:
            yield 48, 'legislation', 'policy_context'
    unsafe = AGENT.search(s) and UNSAFE.search(s) and DAMAGE.search(s)
    incident = INCIDENT.search(s)
    abuse = MISUSE.search(s) and OBSERVED.search(s)
    if unsafe or incident or abuse or ed.ATTACK.search(s) or MISUSE.search(s) or UNSAFE.search(s):
        if denied or context:
            yield 49, 'security', 'qualified_security_reference'
        elif unsafe:
            yield 98, 'security', 'possible_unsanctioned_agent_action'
        elif abuse and DEFENSE.search(s) and not (ACTOR.search(s) and words(r'used|abused|deployed').search(s)):
            yield 55, 'security', 'security_research_or_defense'
        elif abuse:
            yield 95, 'security', 'possible_ai_misuse'
        elif incident:
            yield 92, 'security', 'possible_ai_incident'
        else:
            yield 56, 'security', 'security_context'
    if MODEL.search(s) and LAUNCH.search(s):
        if (CAPABILITY.search(s) and LAUNCH_EVENT.search(s) and
                not (SMALL.search(s) or denied or PENDING.search(s) or BACKGROUND.search(s))):
            yield 78, 'models', 'check_frontier_claim'
        else:
            yield 32, 'models', 'routine_or_unclear_release'
    if ed.SPEAKER.search(s) and ed.REMARK.search(s):
        yield 63, 'leadership', 'check_independent_discussion'


def grade(score):
    return next(letter for floor,letter in ((90,'A'),(70,'B'),(40,'C'),(20,'D'),(0,'F'))
                if score >= floor)


class PassageScorer:
    method = 'passage-rules'
    provider = 'local'
    version = '2.1'
    pipeline_version = '2.6.8.5'
    requires_network = False

    def analyze(self, item):
        best = None
        previous = None
        title = ed.normalize(item.title).strip()
        for start,end in passages(item.text):
            s = ed.normalize(item.text[start:end])
            if s.strip() == title:
                continue
            left = start
            if (previous and ANAPHORA.match(s) and not ai(s) and ai(previous[1])
                    and start - previous[2] <= 2 and end - previous[0] <= 800
                    and '\n' not in item.text[previous[2]:start]):
                left = previous[0]
            previous = (start,s,end)
            window = ed.normalize(item.text[left:end])
            if best is None:
                best = (0,'other','no_priority_signal',left,end)
            for score, topic, reason in signals(window):
                if score > best[0]:
                    best = (score,topic,reason,left,end)
        if best is None:
            raise ValueError('No distinct body passage')
        score,topic,reason,start,end = best
        span = Evidence(start,end,item.text[start:end])
        return AnalysisResult(self.method,self.provider,self.version,self.pipeline_version,
                              grade(score),topic,score,0.7 if score>=70 else 0.4,
                              reason,(span,))
