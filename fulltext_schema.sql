-- Additive extension to tracker v1. Enable foreign keys on each connection.
-- Adapter verifies SHA-256 of serialized [title,url,body] before insertion.
PRAGMA foreign_keys=ON;
BEGIN;
CREATE TABLE IF NOT EXISTS fulltext_content (
    content_id INTEGER PRIMARY KEY,
    feed_key TEXT NOT NULL, guid TEXT NOT NULL, published_at TEXT NOT NULL,
    title TEXT NOT NULL CHECK(trim(title)<>''),
    url TEXT NOT NULL CHECK(url GLOB 'https://?*'),
    content_hash TEXT NOT NULL CHECK(length(content_hash)=64 AND content_hash NOT GLOB '*[^0-9a-f]*'),
    extracted_at TEXT NOT NULL CHECK(julianday(extracted_at) IS NOT NULL),
    extractor TEXT NOT NULL CHECK(trim(extractor)<>''),
    body TEXT CHECK(body IS NULL OR (trim(body)<>'' AND instr(body,char(0))=0)),
    retain_until TEXT NOT NULL CHECK(julianday(retain_until) IS NOT NULL AND julianday(retain_until)>=julianday(extracted_at)),
    purged_at TEXT CHECK(purged_at IS NULL OR
        (julianday(purged_at) IS NOT NULL AND julianday(purged_at)>=julianday(extracted_at))),
    CHECK((body IS NULL)=(purged_at IS NOT NULL)),
    UNIQUE(content_id,feed_key,guid,published_at),
    FOREIGN KEY(feed_key,guid,published_at) REFERENCES feed_items(feed_key,guid,published_at)
) STRICT;
-- A re-fetch after purge creates a new version. Never resurrect old text.
CREATE UNIQUE INDEX IF NOT EXISTS fulltext_active_hash
ON fulltext_content(feed_key,guid,published_at,content_hash) WHERE body IS NOT NULL;
CREATE INDEX IF NOT EXISTS fulltext_expiry ON fulltext_content(retain_until) WHERE body IS NOT NULL;
CREATE TRIGGER IF NOT EXISTS fulltext_content_fixed BEFORE UPDATE OF
    content_id,feed_key,guid,published_at,title,url,content_hash,extracted_at,extractor,retain_until
ON fulltext_content BEGIN SELECT RAISE(ABORT,'Immutable content metadata'); END;
CREATE TRIGGER IF NOT EXISTS fulltext_purge_only BEFORE UPDATE OF body,purged_at ON fulltext_content
WHEN OLD.body IS NULL OR NEW.body IS NOT NULL
BEGIN SELECT RAISE(ABORT,'Only one-way body purge allowed'); END;

CREATE TABLE IF NOT EXISTS fulltext_attempts (
    attempt_id INTEGER PRIMARY KEY,
    feed_key TEXT NOT NULL, guid TEXT NOT NULL, published_at TEXT NOT NULL,
    attempted_at TEXT NOT NULL CHECK(julianday(attempted_at) IS NOT NULL),
    status TEXT NOT NULL CHECK(status IN ('ok','blocked','error')),
    http_status INTEGER CHECK(http_status BETWEEN 100 AND 599),
    error TEXT, content_id INTEGER,
    CHECK((status='ok' AND content_id IS NOT NULL AND error IS NULL
            AND (http_status IS NULL OR http_status BETWEEN 200 AND 299))
        OR (status<>'ok' AND content_id IS NULL AND error IS NOT NULL AND trim(error)<>'')),
    FOREIGN KEY(feed_key,guid,published_at) REFERENCES feed_items(feed_key,guid,published_at),
    FOREIGN KEY(content_id,feed_key,guid,published_at)
        REFERENCES fulltext_content(content_id,feed_key,guid,published_at)
) STRICT;
CREATE INDEX IF NOT EXISTS fulltext_history ON fulltext_attempts(feed_key,guid,published_at,attempted_at DESC);
CREATE TRIGGER IF NOT EXISTS fulltext_attempt_fixed BEFORE UPDATE ON fulltext_attempts
BEGIN SELECT RAISE(ABORT,'Append a new attempt'); END;

CREATE TABLE IF NOT EXISTS fulltext_analysis (
    analysis_id INTEGER PRIMARY KEY,
    content_id INTEGER NOT NULL REFERENCES fulltext_content(content_id),
    method TEXT NOT NULL CHECK(trim(method)<>''),
    provider TEXT NOT NULL CHECK(trim(provider)<>''),
    version TEXT NOT NULL CHECK(trim(version)<>''),
    pipeline_version TEXT NOT NULL CHECK(trim(pipeline_version)<>''),
    classification TEXT NOT NULL CHECK(classification IN ('A','B','C','D','F')),
    topic TEXT NOT NULL CHECK(topic IN ('security','ediscovery','models','legislation','leadership','news','other')),
    significance REAL NOT NULL CHECK(significance BETWEEN 0 AND 100),
    confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
    summary TEXT NOT NULL CHECK(trim(summary)<>''),
    elapsed_ms INTEGER NOT NULL CHECK(elapsed_ms>=0),
    cost_microusd INTEGER NOT NULL CHECK(cost_microusd>=0),
    analyzed_at TEXT NOT NULL CHECK(julianday(analyzed_at) IS NOT NULL),
    UNIQUE(content_id,method,provider,version,pipeline_version)
) STRICT;
CREATE TRIGGER IF NOT EXISTS fulltext_analysis_fixed BEFORE UPDATE ON fulltext_analysis
BEGIN SELECT RAISE(ABORT,'Append a new analysis version'); END;
CREATE TRIGGER IF NOT EXISTS fulltext_analysis_live BEFORE INSERT ON fulltext_analysis
WHEN NOT EXISTS(SELECT 1 FROM fulltext_content WHERE content_id=NEW.content_id AND body IS NOT NULL)
BEGIN SELECT RAISE(ABORT,'No retained body'); END;

-- Half-open Unicode code-point offsets within body. No second copy of quotations.
CREATE TABLE IF NOT EXISTS fulltext_evidence (
    analysis_id INTEGER NOT NULL REFERENCES fulltext_analysis(analysis_id) ON DELETE CASCADE,
    start_offset INTEGER NOT NULL CHECK(start_offset>=0),
    end_offset INTEGER NOT NULL CHECK(end_offset>start_offset),
    PRIMARY KEY(analysis_id,start_offset,end_offset)
) STRICT;
CREATE TRIGGER IF NOT EXISTS fulltext_evidence_bounds BEFORE INSERT ON fulltext_evidence
WHEN NOT EXISTS(SELECT 1 FROM fulltext_analysis JOIN fulltext_content USING(content_id)
    WHERE analysis_id=NEW.analysis_id AND NEW.end_offset<=length(body))
BEGIN SELECT RAISE(ABORT,'Evidence outside article'); END;
CREATE TRIGGER IF NOT EXISTS fulltext_evidence_fixed BEFORE UPDATE ON fulltext_evidence
BEGIN SELECT RAISE(ABORT,'Immutable evidence'); END;
CREATE TABLE IF NOT EXISTS fulltext_entities (
    analysis_id INTEGER NOT NULL REFERENCES fulltext_analysis(analysis_id) ON DELETE CASCADE,
    entity TEXT NOT NULL CHECK(trim(entity)<>''),
    PRIMARY KEY(analysis_id,entity)
) STRICT;
CREATE TRIGGER IF NOT EXISTS fulltext_entity_fixed BEFORE UPDATE ON fulltext_entities
BEGIN SELECT RAISE(ABORT,'Immutable entity'); END;
COMMIT;
