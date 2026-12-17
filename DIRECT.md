# Phase 2.5.5 · Direct company monitoring

The tracker can check 16 feeds plus eight direct pages. The collector runs on demand. No schedule, login, paid API or publishing step is involved. Open direct/Review.html locally and select All, Direct vendor pages and Latest 30 days. Export decisions before closing the browser. The date filter uses the newest reading entry as its endpoint.

| Publication | Key | Entries | Nov 18 through Dec 17, 2026 |
|---|---|---:|---:|
| Anthropic newsroom | anthropic | 30 | 10 |
| Claude platform release notes | claude | 410 | 59 |
| Meta AI blog | meta | 10 | 0 |
| Mistral news | mistral | 100 | 7 |
| DeepSeek API changes | deepseek | 26 | 1 |
| Gemini API changes | gemini | 262 | 26 |
| OpenAI API changes | openai-api | 216 | 16 |
| Grok developer releases | grok | 61 | 2 |

These 1,115 entries include historical material, routine changes and potentially overlapping reports. They describe public listings and developer notes. They do not establish 1,115 distinct events. All direct entries reach the reading desk to preserve recall. The same ranking model orders them. Inspect the linked source to confirm the event, eligibility and exact date.

## Collection and limits

The explicit PAGES mapping in direct_pages.py enables a subset of the registry's legacy manual (non-feed) URLs. Each must be active and match exactly. The report's method column distinguishes page and feed collectors. Inactive sources skip collection. Newsroom titles and links come from dated cards on the current listing. We do not follow pagination, execute scripts or crawl linked articles. The release parsers use dated sections and headings or bullet text. Gemini uses Markdown. Some publishers only provide page-level links. Dates without times use midnight UTC for sorting. For Grok, unlabeled months use the year after the most recent explicitly labeled historical year.

News titles corrected at the same URL and date update their row. A change to the extracted release text creates a separate candidate with a new fingerprint. Multiple changes on one date remain separate. Identical entries collapse. Changes outside the extracted fields, including body-only edits to heading-based logs, can be missed. Descriptions in the desk are clipped to 200 characters. A page returning no dated entries logs a failure without erasing data. Partial layout changes can still omit entries. Inspect feed_runs and direct/sources-report.csv for changes in volume, errors and stale sources. The 60-day flag is a review prompt.

Meta's newest visible post was July 27, 2026. The xAI newsroom denied access. Grok developer notes cover developer updates only. Three previous reading leads rescored as policy and remain in both the desk and recall-policy.csv so previous decisions still import. The report counts primary lanes only.

## Reproduce

Use the cumulative database and the local model setup from SEMANTIC.md. Install the updated requirements including Beautiful Soup. Work on a copy. The supplied database is already processed. Run from the project directory.

```sh
python -m pip install -r requirements-review.txt
db=ai-tracker-2.5.5.sqlite3
python register_sources.py "$db"
python collect_feeds.py "$db" --pages-only
python process_feeds.py "$db"
python semantic_review.py "$db" minilm
python recall_review.py "$db" minilm --export reports
python second_review.py "$db" minilm --export reports
python coverage_report.py "$db" reports/sources-report.csv
python -m unittest discover
```

Use --all for all 24 sources or --feed grok for one page. The default remains the 16 RSS and Atom feeds. Verify collector status before rebuilding. A fresh collection may differ from the frozen snapshot. Original model weights are downloaded separately.
