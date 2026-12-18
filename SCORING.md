# Full-text relevance and classification · 2.6.8.5

The private scorer suggests extra stories to read. It runs deterministic English rules locally with no API, prompt or model download. It never writes to the source snapshot, changes a headline band, certifies an incident or publishes a story.

## Run privately

From the development checkout, use the existing Python 3.12 environment. Choose a snapshot, an item from recall_queue and a new output file outside the repository. Retrieval requires permission to process the source.

```sh
python3 fulltext_review.py "$SNAPSHOT" ../dry.jsonl "$ITEM"
python3 fulltext_review.py "$SNAPSHOT" ../review.jsonl "$ITEM" --fetch-permitted
python3 fulltext_review.py "$SNAPSHOT" ../sample.jsonl --coverage --fetch-permitted
```

The first command tests the headline fallback without requests. The second accepts one to five items from distinct channels. Add `--cache-dir "$CACHE"` only for a permitted [one-hour private cache](RETENTION.md). The third reuses the [coverage sampling procedure](EXTRACTION.md) and always requests fresh pages where permitted. Verify the expected row count before using a report. An interrupted run may leave a partial file.

Each private JSON line includes the tracker item ID, original lane, reading band, score, focus and cluster ID where available. Join by item to recall_queue for titles and citations. For scored items, retain the extractor version, revision hash, engine versions, topic, grade, significance, rule code and zero-based half-open Unicode offsets. No article text or raw excerpts are exported. Only inspect offsets against a matching revision. Delete working reports when no longer needed. They are separate from the cache and have no automatic expiration.

## How to interpret results

| Grade | Score | Reading guidance |
| --- | --- | --- |
| A | 90–100 | Check the source promptly for a consequential incident, court decision or policy milestone. |
| B | 70–89 | Investigate a possible frontier launch or discovery development. |
| C | 40–69 | Context or ambiguity. Verify the claim, AI connection or independent discussion. |
| D | 20–39 | Weak link, routine release or another background signal. |
| F | 0–19 | No recognized priority signal in the passages. Retain the headline. |

The reader splits sentences and paragraphs, skips an exact headline repeat and scans overlapping windows of up to 800 Unicode characters. A short reference such as “It” can connect to the preceding sentence within a paragraph. The highest-scoring passage wins, with the first winning ties. Repetition adds no points. Rules use fixed scores, not probabilities. The contract's confidence field is an uncalibrated rule-strength indicator (0.7 for A/B, 0.4 otherwise). A low grade can still hide significant research.

Use `additional=true` to inspect proposed additions separately. The experimental `read_first` flag is the union of the current Read first band and A/B results. A missing band means the headline was outside the existing second-review list. Do not compare headline and body numeric scores as if calibrated together. Duplicated reports can share a cluster. Count unique clusters separately and check the underlying events before drawing conclusions.

A security tag can mean defensive research or a report with no clear AI connection. A court denying a motion may itself be significant. Proposed legislation should not be reported as enacted. A frontier claim requires checking the underlying capability. CEO remarks alone are capped below automatic priority. Verify reach and attribution independently. A single topic cannot capture all details, and a passage can combine unrelated claims. No article instructions are executed.

## Safeguards and evaluation

Missing bodies retain the baseline. Extraction warnings trigger a quality hold. A mismatched item, changed hash, expired text or failed analysis validation yields no body recommendation. The adapter reuses only a live, matching revision and complete engine identity. Bump the scorer version on rule changes. Results and derived evidence in the working database expire with the article. The in-memory copy closes after the run.

The council chose a separate experiment because restricted sources are disproportionately important for cybersecurity and eDiscovery. Before production use, compare fresh, independently labeled events across all priority categories, including those absent from the index. Measure false suggestions and missed events, check fixed-budget displacement, and disclose missing evidence. Keep an untouched test set separate from examples used to tune the rules.

Run offline tests with `python3 -B -m unittest test_fulltext_score test_score_adapter test_article_coverage test_article_cache`.
