# Article extraction and cleaning · 2.6.8.2

[Article retention](RETENTION.md) covers the optional private one-hour cache, cleanup, backup exclusion and recovery tests.

The six-hour collector still gathers headlines and metadata. This pilot checks one to five items from distinct channels in a [temporary copy](FULLTEXT.md) of a private SQLite snapshot. No publisher text, cookies or API credentials are needed for the offline tests.

## Run a check

Use Python 3.12 and the existing tracker environment with Beautiful Soup from requirements-review.txt. Pick IDs from a completed snapshot using this query.

```sql
SELECT item, feed_key, title, published_at
FROM recall_queue
WHERE prior_status <> 'invalid'
ORDER BY published_at DESC LIMIT 40;
```

Run the command from the tracker directory. Replace the path and ID with the values from your snapshot.

```sh
python3 article_extract.py /path/to/tracker.sqlite3 f8566263b0fc096b
```

The default makes zero requests and reports permission as the reason for skipping. Only for pages permitted for this use, append `--fetch-permitted`. The flag records the caller's decision. A robots check alone cannot establish content rights.

The command prints one JSON object per item containing the channel, item, outcome, optional HTTP status, temporary content ID and size. A status may come from the robots check. Content IDs expire with the process. Exit 0 indicates an offline check or all successful retrievals. Exit 1 means at least one requested page was skipped. Exit 2 indicates a selection or snapshot error. A skip never deletes the headline.

## How a page reaches the database

1. **Selection.** Look up a known item in the review queue. Reject inactive channels, invalid links and shared release logs. The command does not accept arbitrary URLs.
2. **Retrieval.** Require HTTPS on the channel's approved host, a public address and a verified certificate. Use the same address for robots and article requests. Allow at most one vetted article redirect as described below. No browser sessions or retries. The pilot stops for a missing or unreadable robots file, a matching prohibition or an applicable crawl-delay or request-rate directive. The limits are 15 seconds for retrieval, 512 KiB for robots and 2 MiB for HTML. Compressed payloads and other formats are skipped.
3. **Cleaning.** Parse static HTML without running scripts. Remove menus, ads, page furniture and hidden markup. Prefer a distinct article body. Check for paywall and challenge markers, ambiguous listings and excessive link text. Require 60% overlap with significant feed headline words, with a bounded exception for extended feed headlines. Normalize whitespace while preserving paragraph boundaries, numbers and inline qualifiers.
4. **Quality checks.** Require at least 250 characters, 40 words, 15 distinct significant words and two distinct sections of 65 characters or longer. The cleaned body must fit the one-million-byte limit. These are conservative English-language heuristics. A truncated story can still pass. External styles, interactive pages, legal PDFs and shared release logs need separate handling.
5. **Storage.** Pass text to the in-memory store, where identical revisions reuse a content ID. The default pilot reports metadata and sizes only. Treat extracted text as untrusted data. No model evaluates it in this phase.

## Verification

```sh
python3 -B -m unittest test_article_fetch test_article_clean test_article_safety test_article_extract
```

The tests use synthetic pages and mocked transport. They cover explicit opt-in, network restrictions, malformed responses, wrong headlines, publisher layouts, preserved legal qualifiers, duplicate captures and isolated failures.

A December 18, 2026 manual pilot used five records in snapshot 20261218T045553Z-fc722d34. After layout fixes the four accessible pages were checked again. eDiscovery Today was left blocked. No article text was retained.

| Channel | Item | Outcome | Words |
| --- | --- | --- | ---: |
| NIST | f8566263b0fc096b | Extracted | 702 |
| LawNext | 35564c624e9b41c1 | Extracted | 491 |
| Microsoft Security | ae6565325aad11f8 | Extracted | 1,341 |
| NVIDIA | 8abd54d2f7f1d3d3 | Extracted | 4,305 |
| eDiscovery Today | 2511264f7a4473e3 | HTTP 403, headline retained | — |

The four accepted results passed automated checks. These counts cannot establish completeness or accuracy across each publisher.

## Phase 2.6.8.3 • Coverage audit

Run from this directory with an existing snapshot and a new private output path outside the repository. Use the extraction environment described above.

```sh
python article_coverage.py "$SNAPSHOT" ../preflight.jsonl
python article_coverage.py "$SNAPSHOT" ../coverage.jsonl --fetch-permitted
```

The first command makes no requests. Use the second only where permitted. Both run against an in-memory copy. The JSONL includes source URLs, titles and diagnostic metadata. Keep it private. No article text is exported. A partial file after interruption must be treated as incomplete.

For each configured channel, select the first, middle and last of up to ten recent distinct pages (ignore URL fragments). Shared logs use individual updates and skip article retrieval. The audit stops before retrieval if any channel has fewer than three samples. It spaces checks per host and pauses a host on 401, 403, 429 or 451 and on missing robots files (404/410).

Count all three ranks for each channel. Report accepted rows over standalone candidates, including deferrals. Separately measure accepted rows over actual article attempts (article, clean or accepted stages). A robots response is never an article response. Review warnings and spot-check passages before using text for evidence. Repeated paragraphs, possible boilerplate, cutoffs and missing prose are heuristics. A page linking to a document may yield text without the document itself. Sample results do not estimate coverage of the entire index.

## Phase 2.6.8.3.1 · Source-specific handling

* Follow one article redirect to the same HTTPS host, or from DeepMind to the approved Google AI blog under `/innovation-and-ai/`. Revalidate the destination address and robots rules within the original deadline. Strip simple UTM tracking fields on the approved DeepMind route. Reject all other query strings on redirects, fragments, robots redirects and redirects on congressional records. The audit applies host pauses to the destination. Trace fields record the redirect host and status, never the redirect query.
* For GovInfo, require the details page to identify the expected package and link explicitly to its HTML text. After a two-second pause, fetch that file with its own robots check and 15-second limit. Require a matching Congress, chamber, number and version, plus intact document boundaries. Keep the original catalog URL for attribution. A details page alone cannot pass.
* Allow a single matching Hacker News story body next to short promotional cards without paragraphs. Ignore author overview cards. A verbatim heading followed by a comma and an extra feed clause can match with at least seven significant words covering half the feed headline.
* Exclude GOV.UK listings when linked document cards under Documents account for over half the extracted words and at least 40 tokens. A substantive summary can pass without covering the attached documents.

Compare the same snapshot on both revisions. Match item IDs, ranks, titles and URLs before tallying changes. Count newly accepted records, lost passes, quality warnings and standalone coverage separately. Network responses and publisher content can change between runs. Continue to use feed metadata for inaccessible pages. CISA's existing CSAF and KEV fallback covers advisories and known exploited vulnerabilities, with gaps for general alerts.
