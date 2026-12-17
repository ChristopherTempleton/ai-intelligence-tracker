See [direct company monitoring](DIRECT.md) for the 2.5.5 page collectors and the --all option.

# Expanded collection

Phase 2.5.4 supersedes the four-feed defaults below. See [coverage and current commands](COVERAGE.md). Running collect_feeds.py without a filter now checks 16 configured feeds. Refresh the registry first.

# Four-feed RSS pilot

The collector reads the registered OpenAI News, Microsoft Security Blog, GovInfo Congressional Bills and TechCrunch AI RSS feeds. It writes only to local staging and run history. The public archive and Pages deployment stay separate.

## Run locally

Use Python 3.9+, SQLite 3.37+ and curl on PATH. Unzip the package and run the following in its folder. The included database already contains the first two runs.

```sh
python3 collect_feeds.py ai-tracker-2.4.sqlite3
python3 collect_feeds.py ai-tracker-2.4.sqlite3 --feed us-bills
python3 -m unittest discover -v
```

If starting from the repository alone, build a separate local file first.

```sh
python3 import_archive.py ../pilot.sqlite3
python3 register_sources.py ../pilot.sqlite3
python3 collect_feeds.py ../pilot.sqlite3
```

Open [review_feeds.sql](review_feeds.sql) in a SQLite client for per-feed counts, recent headlines, evidence rules and repeated IDs. Tests are offline. They deliberately simulate failed requests so diagnostic messages are expected.

## Reading the results

| Feed | First run received | Flagged for review |
| --- | ---: | ---: |
| OpenAI News | 1,474 | 1,474 |
| Microsoft Security Blog | 10 | 4 |
| GovInfo Congressional Bills | 100 | 7 |
| TechCrunch AI | 20 | 20 |

The December 17, 2026 snapshot includes back catalog items. Each publisher determines feed depth. Counts cannot be compared as publication rates. A GovInfo bill version does not establish enactment. Review the linked official records and check [source rules](SOURCES.md).

- **feed_items** stores titles, links, tags, publisher identifiers and UTC timestamps. No article bodies are kept. published_at comes from RSS and can reflect feed publication rather than event time. first_seen and last_changed are local collection times in UTC.
- **ai_hint** flags everything from the two AI-focused feeds. For Microsoft and GovInfo it checks titles and tags for AI-related words. This prioritization can miss relevant bills and include unrelated headlines. Unflagged records remain queryable.
- **Identity** uses channel, publisher GUID (or URL if missing) and publication timestamp. The last occurrence of an identical key in a response wins. Changed metadata updates the existing row. New timestamps stay separate. Matching the same underlying event across reports, revisions and the existing archive comes in Phase 2.5.
- **feed_runs** logs each attempted feed. Replaying identical data adds run logs without duplicating candidates. A failed download or unusable response records an error. A mixed response retains usable rows and counts rejected entries. Either case returns a nonzero exit status after the other feeds run. Inspect error and rejected before relying on results.
- **Access** uses system curl with HTTPS verification, timeouts and a bounded retry. The registry must match the reviewed endpoints in the script. Redirects are not followed. Item links are untrusted metadata and are never fetched. The collector reads only the currently available feed window. No scheduling or publication is enabled.
