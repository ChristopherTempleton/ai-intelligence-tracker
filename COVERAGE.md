# Phase 2.5.4 · Source coverage

The collector now supports 16 feeds. The other registered resources remain references. No job is scheduled and no feed can publish to the site. The December 17, 2026 snapshot combines the previous pilot database with 12 new feed downloads. Replaying those same responses inserted zero additional rows.

| Added feed | Collected | Reading desk | Policy |
|---|---:|---:|---:|
| Google DeepMind |100|67|0|
| Google AI |20|14|0|
| NVIDIA Deep Learning |18|13|0|
| AWS Machine Learning |20|12|0|
| Microsoft Research |10|7|0|
| Hugging Face Blog |944|612|4|
| BleepingComputer |15|2|0|
| The Hacker News |50|10|0|
| SecurityWeek AI |10|10|0|
| CISA Advisories |30|0|0|
| NIST News |40|0|5|
| UK DSIT |20|0|2|

The new feeds supplied 747 reading leads. Rescoring the original feeds added six more. The cumulative database has 2,881 feed entries, 1,572 reading leads, 28 policy leads and 1,281 background entries. All 819 previous reading IDs remain available. A change in batch composition can move borderline similarity scores. If rescoring would place a previous reading lead in background, the queue keeps it in secondary. Validation exceptions and policy remain separate.

## Review

Open Review.html locally and choose All, Latest 30 days, then Newest first. The period covers 30 UTC calendar dates ending on the latest reading entry. Source filters use feed keys from sources-report.csv and only show sources with reading entries. Export decisions before closing. The policy list is recall-policy.csv. Search recall-all.csv to audit background items. See SECOND_REVIEW.md for scoring and limitations.

In the November 18 through December 17 window, 130 reading leads came from 11 feeds. OpenAI supplied 31. Over the full history, OpenAI supplied 803 and Hugging Face supplied 612. Feeds expose different archive depths. Google operates two feeds and Microsoft operates two. Multiple reports may describe the same event. These counts cannot measure event coverage.

NVIDIA's latest entry was October 15. Check latest_entry alongside last_run to distinguish an older feed from a download failure. The Hacker News uses FeedBurner for delivery and thehackernews.com for articles. DSIT uses Atom update times, so revised entries can appear again. Broad sources require AI signals in titles or tags. All 30 CISA advisories stayed in background for this reason. An AI connection mentioned only inside an article can be missed. Government activity can include research and consultations. Verify legal status separately. Direct Anthropic, Meta and Mistral newsroom checks remain manual.

## Refresh on a copy of the cumulative database

Follow SEMANTIC.md for model installation. Keep the earlier reviewed examples for the trained ranking step. The included snapshot is already processed. The following commands download current entries and rebuild the review files.

```sh
db=ai-tracker-2.5.4.sqlite3
python register_sources.py "$db"
python collect_feeds.py "$db"
python process_feeds.py "$db"
python semantic_review.py "$db" minilm
python recall_review.py "$db" minilm --export reports
python second_review.py "$db" minilm --export reports
python coverage_report.py "$db" reports/sources-report.csv
python -m unittest discover
```

Use --expanded-only on the collector to check just the 12 additions, or --feed deepmind for one feed. Inspect feed_runs for errors and rejected entries before assessing coverage. Download failures leave earlier rows intact. Changes in source format or host require review.

### Supplemental official sources

The Meta AI listing also collects https://about.fb.com/feed/ and the NVIDIA Deep Learning channel also collects https://blogs.nvidia.com/feed/. Both broader feeds include company news outside AI. Each article retains its original link and goes through relevance review. The channel freshness date represents the newest record across both endpoints.

If CISA RSS returns HTTP 403, collect the latest 30 publications per OT, IT and VA index from https://github.com/cisagov/CSAF and 30 most recent additions from https://github.com/cisagov/kev-data. These are overlapping windows. The fallback does not cover every general alert. A KEV date marks addition to the catalog, not the date a breach occurred. RSS is attempted again on each run. Keep these records private pending review.
