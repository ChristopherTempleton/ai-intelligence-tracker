# AI tracker source registry

The December 17, 2026 review covers 32 channels across 30 hosts. Each channel has a stable key, an endpoint, one or more topics, an evidence category and a review rule in [sources.csv](sources.csv). One host can have several channels. The arXiv feed runs on rss.arxiv.org and its papers live on arxiv.org.

## Coverage

| Topic | Channels | RSS or Atom | Manual |
| --- | ---: | ---: | ---: |
| Security | 10 | 6 | 4 |
| Models | 12 | 5 | 7 |
| Legislation | 14 | 5 | 9 |
| News | 12 | 8 | 4 |

Totals overlap. Coverage favors US, UK and European policy, with state sources for California and Colorado. It is selective. The four sections use these editorial checks.

- **Security** — Look for a named AI product or provider. Distinguish an advisory, a research demonstration, an exposure, confirmed unauthorized access and misuse of an AI service. Seek an affected-party disclosure or independent corroboration. Keep disputed scope attributed. Avoid collecting leaked personal data or secrets.
- **Models** — Match provider, model ID, release channel and effective date. Prioritize new models, major capability changes, availability changes and retirements. Check previews against release notes. A paper alone cannot confirm a release.
- **Legislation** — Track jurisdiction, measure number and stage. Separate votes, signatures, commencement dates, guidance and enforcement. Consult the official text and history before asserting legal effect.
- **News** — Follow citations to the original announcement, paper or record. Label preprints and company claims. Group syndicated coverage of one event together.

## Access review

The 12 RSS and two Atom feeds returned parseable XML containing entries during this check. This is a point-in-time connectivity check. Feed access does not confer republication rights. Check terms, polling limits and freshness before scheduling. Store citations and original summaries. Never auto-publish a feed item.

Manual sources include release logs, government pages and the Congress.gov API documentation. Several government endpoints presented access checks to a direct client. Use manual review or documented APIs where appropriate. The FTC, California bill search, EU Council, Council of Europe and EUR-Lex entries stay manual. The GovInfo bill-status feed returned no items and is excluded. The separate congressional bills feed covers bill text. Federal Register feed items were out of order. Inspect every item date.

For a first collector trial, use OpenAI News, Microsoft Security Blog, GovInfo Congressional Bills and TechCrunch AI. Treat entries as leads. Confirm dates and claims before adding events. Inspect destination hosts independently because links can leave the feed publisher’s domain.

## Local setup

Run `python3 register_sources.py ../ai-tracker.sqlite3` after importing the archive. Run `python3 -m unittest discover -v` to check the setup. The registry loader uses no network connection. It adds two tables to the existing version 1 schema and keeps original source IDs. The checked_on field records the editorial review date.

Edit the CSV and rerun the loader to update channels. Keep keys stable. Omitted keys become inactive while their citations remain. Active means listed for consideration. No background jobs are enabled.

To see security feeds and the review criteria for each, run this query.

```sql
SELECT r.name, r.access, r.url, r.review_rule
FROM source_registry AS r
JOIN source_topics AS t USING (key)
WHERE r.active = 1 AND t.category = 'security'
  AND r.access IN ('rss', 'atom')
ORDER BY r.name;
```
