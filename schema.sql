-- AI Intelligence Tracker, schema v1. Run once against an empty SQLite 3.37+ database.
-- Applications must also enable foreign keys on every new connection.
PRAGMA foreign_keys = ON;
BEGIN;

-- A source identifies the site that hosts the evidence. Feed configuration comes later.
CREATE TABLE sources (
    source_id INTEGER PRIMARY KEY,
    host TEXT NOT NULL UNIQUE
        CHECK (host = lower(trim(host)) AND host GLOB '?*.?*'
               AND host NOT GLOB '*[ /?#]*')
) STRICT;

CREATE TABLE documents (
    document_id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES sources(source_id),
    canonical_url TEXT NOT NULL UNIQUE
        CHECK (canonical_url GLOB 'https://?*' AND instr(canonical_url, ' ') = 0),
    credit TEXT NOT NULL CHECK (length(trim(credit)) > 0),
    published_on TEXT CHECK (published_on IS NULL OR
        (length(published_on) = 10 AND date(published_on, '+0 days') IS published_on))
) STRICT;
CREATE INDEX documents_by_source ON documents(source_id, published_on DESC);

-- Keep the existing public IDs stable even if an event is reclassified.
CREATE TABLE events (
    event_id TEXT PRIMARY KEY CHECK (length(trim(event_id)) > 0),
    category TEXT NOT NULL CHECK (category IN ('news','models','security','legislation')),
    event_type TEXT NOT NULL CHECK (length(trim(event_type)) > 0),
    jurisdiction TEXT CHECK (jurisdiction IS NULL OR length(trim(jurisdiction)) > 0),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    summary TEXT NOT NULL CHECK (length(trim(summary)) > 0),
    -- The catalog may be ordered by disclosure even if the incident happened earlier.
    catalog_date TEXT NOT NULL CHECK (
        length(catalog_date) = 10 AND date(catalog_date, '+0 days') IS catalog_date),
    occurred_on TEXT CHECK (occurred_on IS NULL OR
        (length(occurred_on) = 10 AND date(occurred_on, '+0 days') IS occurred_on))
) STRICT;
CREATE INDEX events_by_category ON events(category, catalog_date DESC, event_id);
CREATE INDEX events_by_date ON events(catalog_date DESC, event_id);

-- One report can cover several events. An event can have multiple reports.
CREATE TABLE event_documents (
    event_id TEXT NOT NULL REFERENCES events(event_id),
    document_id INTEGER NOT NULL REFERENCES documents(document_id),
    PRIMARY KEY (event_id, document_id)
) STRICT;
CREATE INDEX events_by_document ON event_documents(document_id, event_id);

-- Only selected events appear in the public export. The chosen citation must
-- already belong to the event. Removing a selection retains the research.
CREATE TABLE publications (
    event_id TEXT PRIMARY KEY,
    primary_document_id INTEGER NOT NULL,
    featured INTEGER NOT NULL DEFAULT 0 CHECK (featured IN (0,1)),
    FOREIGN KEY (event_id, primary_document_id)
        REFERENCES event_documents(event_id, document_id)
) STRICT;
CREATE UNIQUE INDEX one_featured_story ON publications(featured) WHERE featured = 1;

-- Matches archive.js. Convert featured from 0/1 to a boolean when exporting JSON.
CREATE VIEW dashboard_records AS
SELECT e.event_id AS id, e.category, e.catalog_date AS date,
       coalesce(e.jurisdiction || ' · ', '') || e.event_type AS type,
       d.credit AS source, e.title, e.summary, d.canonical_url AS source_url,
       p.featured
FROM publications AS p
JOIN events AS e ON e.event_id = p.event_id
JOIN documents AS d ON d.document_id = p.primary_document_id;

PRAGMA user_version = 1;
COMMIT;
