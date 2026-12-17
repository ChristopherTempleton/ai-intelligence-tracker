# AI tracker database design

Phase 2.1 defines a SQLite schema for the research archive. The live site still reads `archive.js`. No database file or credentials belong on GitHub Pages.

## What counts as one record?

An event is a development that deserves its own card. A document is one piece of evidence about it. Two outlets reporting one incident can support one card. Two legislative actions described in one announcement can have separate cards.

| Table | One row represents | Key |
| --- | --- | --- |
| sources | A host such as arxiv.org | source_id, unique host |
| documents | A paper, notice or report with a display credit | document_id, unique canonical_url |
| events | A development, including its category and date | event_id, such as SEC-001 |
| event_documents | A link between a development and a report | event_id + document_id |
| publications | A selection for public display with one linked citation | event_id |

The composite foreign key in publications prevents a card from citing a document linked only to another event. Removing that selection keeps all the evidence. At most one selection can be featured. The dashboard falls back to the newest card when none is featured.

## Dates and attribution

- Keep the existing date in catalog_date. Use occurred_on for a known incident date and documents.published_on for the source publication date. Unknown dates stay NULL. All three use YYYY-MM-DD.
- For SEC-001 the catalog date is March 24, 2023. The incident occurred on March 20. A query about disclosures and a query about incidents can therefore give different results.
- documents.credit holds the displayed author or organization. sources.host identifies the website. One organization can publish through several sites.
- Split a legislative label such as California · Signed into jurisdiction and event_type. The view rejoins them for the dashboard.

## Try the design

Use Python 3 with SQLite 3.37 or newer. Run `python3 test_schema.py -v` from the repository root. Tests use an in-memory database and compare every exported field with the archive. They also exercise invalid dates, duplicate URLs, missing evidence, conflicting featured selections and removal from publication.

The following query lists published actions by jurisdiction.

```sql
SELECT e.jurisdiction, e.event_type, count(*) AS actions
FROM events AS e
JOIN publications AS p ON p.event_id = e.event_id
WHERE e.category = 'legislation'
GROUP BY e.jurisdiction, e.event_type
ORDER BY actions DESC, e.jurisdiction, e.event_type;
```

The public export will use this query. Convert featured to a JSON boolean and check for at least one record per category before replacing the public file.

```sql
SELECT * FROM dashboard_records ORDER BY date DESC, id;
```

## Implementation boundaries

Apply schema.sql once on an empty database. Enable `PRAGMA foreign_keys = ON` on every connection before a transaction. Keep the database outside the public site. A SQL view selects what to export but does not protect a publicly shared database file.

The importer must validate URLs, match their hosts, normalize equivalent links and reuse existing documents. Exact URL uniqueness catches repeated strings. Identifying different reports about the same event needs separate matching and review. Feed settings, collection history and automated publishing are later work.

## Phase 2.2 · Rebuild the local database

Run these commands from the folder containing the scripts with Python 3.9+ and SQLite 3.37+. The example keeps the database one level outside that folder.

```sh
python3 import_archive.py ../ai-tracker.sqlite3
python3 -m unittest discover -v
```

The importer reads the curated archive.js without executing JavaScript. To use a plain JSON array, append `--archive AI-Archive.json` to the import command. Only use reviewed records here because new events receive a publication selection. The script does not deploy or modify the website.

The initial snapshot contains 40 events across 14 hosts. Repeating an identical import leaves the data unchanged. A changed or unpublished ID stops the batch and rolls back its data writes. Existing rows absent from the input are retained. The importer keeps original URLs including page anchors, matches exact URLs and leaves unavailable publication and occurrence dates NULL. Future collectors will need additional URL normalization and event matching.

Open ai-tracker.sqlite3 in a SQLite client and run queries.sql to explore the data. The archive is a curated sample. Counts measure its coverage and do not estimate how often incidents actually occur.
