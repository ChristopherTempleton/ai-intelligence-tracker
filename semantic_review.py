"""Rank review candidates and flag related reports without changing editorial decisions."""
import argparse
import csv
import hashlib
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

FILES = {"tokenizer.json":"be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
         "model_quint8_avx2.onnx":"b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"}
TOPICS = [
    "An AI company disclosed a data breach, unauthorized access or leaked customer information",
    "Attackers used artificial intelligence in an intrusion or cyber espionage campaign",
    "An AI developer announced a major new model release or upgrade with improved capabilities",
    "A government introduced legislation or a regulatory decision governing artificial intelligence",
    "Customer success story about using software for business productivity and marketing",
    "Training webinar, developer tutorial or general company news",
]


def vectors(texts, folder):
    for name, digest in FILES.items():
        if hashlib.sha256((folder/name).read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected model file: "+name)
    tokenizer = Tokenizer.from_file(str(folder/"tokenizer.json"))
    tokenizer.enable_truncation(max_length=128)
    tokenizer.enable_padding()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    session = ort.InferenceSession(str(folder/"model_quint8_avx2.onnx"), opts,
                                   providers=["CPUExecutionProvider"])
    batches = []
    for start in range(0,len(texts),32):
        batch = tokenizer.encode_batch(texts[start:start+32])
        ids = np.array([e.ids for e in batch], dtype=np.int64)
        mask = np.array([e.attention_mask for e in batch], dtype=np.int64)
        out = session.run(None, {"input_ids":ids, "attention_mask":mask,
                                 "token_type_ids":np.zeros_like(ids)})[0]
        pooled = (out * mask[:,:,None]).sum(axis=1)
        batches.append(pooled/np.maximum(np.linalg.norm(pooled,axis=1,keepdims=True),1e-9))
    return np.vstack(batches)


def normalized(s):
    return re.sub("[‑–—‐]", "-", s.lower())


def score(r, sim):
    t = normalized(r["title"])
    topic = r["category"] or "other"
    value, why = {"high":79,"policy":65,"normal":34,"low":15}[r["priority"]], r["reason"]
    if r["feed_key"] == "us-bills":
        value = 70 if topic == "legislation" else 12
    elif re.search(r"model spec|gpt store|before release|preparing for|cybersecurity in|custom models program|incident (analysis|investigation)",t):
        value,why = 42,"program, guidance or general coverage"
    elif re.search(r"\b(breach|compromise|security incident|data exposure|data leak|unauthorized access|"
                   r"malware|scam|social engineering|surveillance|cyber operations?|distillation campaign|supply chain attack|threat actors|phishing|intrusion|espionage|"
                   r"disrupting .*uses|campaign targets)\b",t) or (sim[:2].max()>.56 and topic=="security"):
        topic,value,why = "security",90,"incident or malicious activity signal"
    elif re.search(r"influence (?:campaign|activity|operation)|^operation |disrupting",t):
        topic,value,why = "security",59,"possible coordinated activity"
    elif "incident" in t and (topic=="security" or sim[:2].max()>.28):
        topic,value,why = "security",86,"possible incident follow-up"
    elif re.search(r"system card|model card|technical report|addendum|evaluations|safety overview",t):
        value,why = 49,"supporting documentation"
    elif re.search(r"^(how |using |building with )|\b(uses|helps|powered by|case study|workflows|webinar)\b",t):
        value,why = 24,"application or training"
    elif re.search(r"^(introducing upgrades to|introducing .*image generation|openai o[0-9]+-mini|introducing the realtime api)",t):
        topic,value,why = "models",84,"model or capability announcement"
    elif re.search(r"\b(is here|now available|introducing|launches|release[sd]?|new models?|retiring|upgrading)\b",t) and (
            topic=="models" or re.search(r"\b(gpt[- ]|o[134]\b|sora|whisper|dall.e|models?\b)",t)):
        topic,value,why = "models",85,"release or availability signal"
    elif topic=="security" and r["priority"]!="high":
        value = 48
    elif sim[3]>.49 and sim[3]>max(sim[0],sim[1],sim[2]):
        topic,value,why = "legislation",60,"policy similarity"
    adjustment = round(18*(max(sim[:4])-max(sim[4:])))
    return max(0,min(74 if value<75 else 100,value+adjustment)),topic,why


def pair(a,b,cos):
    ta,tb = normalized(a["title"]),normalized(b["title"])
    days = abs((datetime.fromisoformat(a["published_at"])-datetime.fromisoformat(b["published_at"])).total_seconds())/86400
    if days>45 or a["feed_key"]=="us-bills" or b["feed_key"]=="us-bills":
        return None
    version = r"\b(?:gpt[- ]?\d+(?:\.\d+)?[a-z]?|o[134]|sora \d+)(?:-codex(?:-max|-spark)?)?\b"
    va,vb = (set(re.findall(version,t)) for t in (ta,tb))
    if va and vb and va.isdisjoint(vb):
        return None
    if va and vb and days>2 and set(re.findall(r"\b(mini|nano|instant|thinking|turbo)\b",ta)) != set(re.findall(r"\b(mini|nano|instant|thinking|turbo)\b",tb)):
        return None
    shared = bool(va & vb)
    def release(t):
        return re.search(r"^(introducing |hello |first look at |gpt-|openai o[134]|sora )|system card|safety overview", t)
    variants = r"\b(mini|nano|turbo|spark|astra|sol|terra|luna)\b"
    if shared and set(re.findall(variants,ta)) != set(re.findall(variants,tb)):
        return None
    if days<2 and cos>=.38:
        for report,launch in [(ta,tb),(tb,ta)]:
            if re.search(r"(?:system|model) card",report) and launch.startswith("introducing "):
                stem = launch.removeprefix("introducing ").strip()
                if len(stem)>=4 and stem in report and not ("addendum" in report and stem=="gpt-5"):
                    return "launch with supporting documentation"
    if shared and days<2 and cos>=.34 and release(ta) and release(tb):
        return "same model and launch window"
    if cos>=.78 and days<=10 and ((shared and release(ta) and release(tb)) or ta==tb):
        return "similar headline meaning"
    common = set(re.findall(r"[a-z]{4,}",ta)) & set(re.findall(r"[a-z]{4,}",tb))
    if cos>=.40 and "incident" in common and len(common)>=2:
        return "possible incident follow-up"
    return None


def run(db,folder):
    db.row_factory = sqlite3.Row
    rows = list(db.execute("""SELECT a.*,i.title,i.url FROM feed_assessments a
        JOIN feed_items i USING(feed_key,guid,published_at)
        WHERE status NOT IN ('invalid','repeat') ORDER BY feed_key,guid,published_at"""))
    if not rows:
        raise ValueError("Run process_feeds.py first")
    matrix = vectors(TOPICS+[normalized(r["title"]) for r in rows],folder)
    x = matrix[len(TOPICS):]
    scores = x @ matrix[:len(TOPICS)].T
    similarities = x @ x.T
    db.executescript("""
    CREATE TABLE IF NOT EXISTS relevance(
      item TEXT PRIMARY KEY,feed_key TEXT,guid TEXT,published_at TEXT,score INTEGER CHECK(score BETWEEN 0 AND 100),
      topic TEXT,explanation TEXT,UNIQUE(feed_key,guid,published_at),
      FOREIGN KEY(feed_key,guid,published_at) REFERENCES feed_items(feed_key,guid,published_at)) STRICT;
    CREATE TABLE IF NOT EXISTS related_reports(
      first TEXT REFERENCES relevance(item),second TEXT REFERENCES relevance(item),similarity REAL,reason TEXT,
      PRIMARY KEY(first,second)) STRICT;
    CREATE VIEW IF NOT EXISTS ranked_queue AS SELECT r.item,r.score,r.topic,r.explanation,
      q.title,q.url,q.published_at,q.feed_key,q.status,q.related_url FROM relevance r
      JOIN review_queue q USING(feed_key,guid,published_at);
    """)
    ids = []
    with db:
        db.execute("DELETE FROM related_reports")
        db.execute("DELETE FROM relevance")
        for i,r in enumerate(rows):
            key = (r["feed_key"],r["guid"],r["published_at"])
            ids.append(hashlib.sha256("\n".join(key).encode()).hexdigest()[:16])
            db.execute("INSERT INTO relevance VALUES (?,?,?,?,?,?,?)",(ids[-1],*key,*score(r,scores[i])))
            for j in np.flatnonzero(similarities[i,:i]>=.34):
                reason = pair(r,rows[j],similarities[i,j])
                if reason:
                    db.execute("INSERT INTO related_reports VALUES (?,?,?,?)",
                               (ids[j],ids[i],float(similarities[i,j]),reason))
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Broken reference")
    print(len(rows),"scored,",db.execute("SELECT count(*) FROM related_reports").fetchone()[0],"pairs")


def export(db, folder):
    """Fold directly linked priority items into the highest-ranked representative."""
    db.row_factory = sqlite3.Row
    folder.mkdir(exist_ok=True, parents=True)
    pairs = list(db.execute("""SELECT first,second,similarity,reason,a.title AS title_a,
            b.title AS title_b,a.url AS url_a,b.url AS url_b FROM related_reports
            JOIN relevance x ON x.item=first JOIN relevance y ON y.item=second
            JOIN feed_items a ON (a.feed_key,a.guid,a.published_at)=(x.feed_key,x.guid,x.published_at)
            JOIN feed_items b ON (b.feed_key,b.guid,b.published_at)=(y.feed_key,y.guid,y.published_at)
            ORDER BY similarity DESC,first,second"""))
    neighbors = {}
    for a,b,*_ in pairs:
        neighbors.setdefault(a,set()).add(b)
        neighbors.setdefault(b,set()).add(a)
    rows = list(db.execute("SELECT * FROM ranked_queue ORDER BY score DESC,published_at DESC,item"))
    leads = {}
    for row in rows:
        if row["score"] < 75:
            break
        parent = next((key for key in leads if key in neighbors.get(row["item"],set())),None)
        if parent:
            leads[parent]["also_review"] += row["url"] + " "
        else:
            leads[row["item"]] = dict(row,also_review="")
    for name,records in [("ranked.csv",rows),("shortlist.csv",list(leads.values())),("pairs.csv",pairs)]:
        with (folder/name).open("w",newline="",encoding="utf-8-sig") as f:
            if records:
                keys = records[0].keys()
                writer = csv.writer(f)
                writer.writerow(keys)
                for r in records:
                    writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@"))
                                     else v for v in (r[k] for k in keys)])
        print(name,len(records))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database",type=Path)
    parser.add_argument("model",type=Path)
    parser.add_argument("--export",type=Path)
    args=parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri()+"?mode=rw",uri=True)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        run(db,args.model)
        if args.export:
            export(db,args.export)
