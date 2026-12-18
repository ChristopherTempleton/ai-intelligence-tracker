# Full-text analysis • 2.6.8.1

[Full-text scoring](SCORING.md) adds a local, opt-in comparison against the existing reading list.

[Article retention](RETENTION.md) covers the optional private one-hour cache, cleanup, backup exclusion and recovery tests.

The goal is to find consequential developments that a headline leaves out. The analysis interface works offline in a temporary SQLite workspace. A separate opt-in pilot retrieves and cleans individual HTML articles. Scheduled collection, the public historical catalog and the private Morning Edition keep their existing behavior. No paid calls, credentials or permanent article storage are required.

## Data flow

1. Open a private tracker snapshot through `fulltext_store.sandbox(path)`. It reads the original in read-only mode and works on a separate in-memory copy. The SQL extension preserves schema version 1. Do not apply the SQL script directly to a live database.
2. The [article pilot](EXTRACTION.md) supplies permitted plain text to `capture` or records a controlled reason with `skipped`. The test adapter accepts up to 1,000,000 UTF-8 bytes per item. No model is needed for either operation.
3. Pass the captured version to `analyze` with a trusted offline implementation. A model receives article text as data. It must return a grade, topic, evidence, summary, entities, significance (0–100), confidence (0–1), provider and version metadata. Confidence is a self-reported value until calibrated.
4. Validate each quotation against its exact span in the article. The database stores offsets instead of duplicate quotes. Verified offsets establish that the quoted text exists. They cannot prove the article or a model's interpretation is correct.
5. Compare versions by content ID. Close the session to discard the working copy. The adapter sweeps expired bodies and associated analysis on capture and analysis. An idle session has no deletion timer.

## SQL map

| Table | One row represents |
| --- | --- |
| fulltext_attempts | An attempt for a specific feed key, GUID and publication time. Outcomes include ok, blocked or error. |
| fulltext_content | One revision keyed by the SHA-256 of the UTF-8 JSON array containing the title, URL and body. Repeated captures reuse the active version. |
| fulltext_analysis | One result per revision, method, provider, version and pipeline version. Record elapsed milliseconds and millionths of a US dollar. |
| fulltext_evidence | A half-open range in the exact article text, measured in Unicode code points. |
| fulltext_entities | A distinct named entity for that analysis. |

Use a new pipeline version for any change to the prompt, extraction assumptions or scoring policy. The database rejects duplicate result identities. Before introducing billing, reserve work and budget before making a request. A database uniqueness constraint alone cannot prevent duplicate external charges.

## Reproduce the checks

From the tracker directory run `python3 -B -m unittest test_analysis_contract test_fulltext_schema test_fulltext_store`. Fixtures use synthetic evidence and fake analyzers. The tests require no credentials, model downloads or external requests.

To compare results inside a private session, execute the following SQL on the temporary connection.

```sql
SELECT content_id, provider, method, version, pipeline_version, topic,
       classification, significance, confidence, elapsed_ms, cost_microusd
FROM fulltext_analysis
ORDER BY content_id, analyzed_at, analysis_id;
```

## Decisions before activation

* Review publisher permissions before enabling retrieval for any channel. Validate extraction quality across all 28 channels before considering automated retrieval.
* Keep text out of logs, backups and public exports. Follow the opt-in retention policy for any local disk cache. Keep the headline path available for blocked, unavailable or unsupported pages.
* The offline guard trusts the implementation's network declaration. It is not a process firewall. Use reviewed engines only. The persistence adapter always disables network analysis. A future remote adapter requires separate user opt-in, permitted data handling, cost controls, per-item fallback and evidence checks. An API key alone never activates it.
* Test the same articles with headlines and full text against independent full-article judgments. Count extraction failures separately and in end-to-end recall. Include dismissed stories, court orders, malicious use and cases where vendor marketing could inflate significance. Existing headline grades cannot establish full-text accuracy.
