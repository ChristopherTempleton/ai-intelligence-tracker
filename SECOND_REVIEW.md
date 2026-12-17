# Phase 2.5.3 · Reading desk

Open Review.html locally in a browser. Start with Read first, then Check next. Keep for review remains searchable. Select All to search across groups. Use Newest first for recent reports. Check the original source, then choose Shortlist, Follow up or Set aside. Export decisions before closing and import the JSON to resume. Decisions live in memory and the exported file. Nothing changes the public archive. Avoid sharing the generated HTML if the input data is private.

## How ranking works

The current cumulative SQLite snapshot contains 819 candidates from the two security and model queues. Policy stays separate. Each candidate keeps its own identifier, including repeats. The local MiniLM encoder embeds normalized titles. Ridge regression learns from the 145 earlier priority labels. The ranker also compares each title with examples of incidents, releases and general coverage. Source tags modify the score. Explicit risk or model change wording can promote a story despite a weak model match. Prior priority entries and possible access expansions get at least Check next. A match can be misleading, especially when a customer story mentions malware. The focus and verification question are suggestions.

Scores from 70 to 100 mean Read first (189), 40 to 69 mean Check next (363), and lower scores mean Keep for review (267). Of the 189 first reads, 27 came from the secondary queue. Scores indicate reading order. They cannot confirm an event, severity or credibility. This step reads no article bodies. OpenAI supplied 797 of 819 candidates, so broader source coverage remains important.

## Evaluation

Assistant headline judgments cover incident leads and significant model, capability or availability changes. No independent human assessment. Only entries already selected by the preceding step are measured.

| Sample | Earlier priority | Read first | First two groups |
|---|---|---|---|
| 55 eligible from prior 80, 20 leads | 17 in 27 | 18 in 20 | 20 in 44 |
| Fresh 60, 11 leads, initial pass | 7 in 18 | 6 in 9 | 10 in 36 |
| Same 60 after access safeguard | 7 in 18 | 6 in 9 | 11 in 37 |

The fresh sample used a seeded draw (253) from eligible IDs in sorted order, excluding previous labels and pairs. Labels were recorded before inspecting rankings. The initial pass placed a school rollout in the last group. The safeguard was added after observing that miss. The final row reuses those examples. Measure future performance on new data. Continue reviewing all three groups.

## Reproduce

Use Python and model files as described in SEMANTIC.md. The cumulative database needs all original training IDs. After collection, refresh processing, semantic scoring and recall decisions before ranking. The local bundle includes the scored database. The model weights download separately.

```sh
python second_review.py ai-tracker-2.5.3.sqlite3 minilm --export reports
python evaluate_second.py ai-tracker-2.5.3.sqlite3
python -m unittest discover
```

The SQL view reading_list supplies the export. The second_review table also stores raw model signals. Regeneration replaces derived rankings and generated reports. An exported decisions file remains separate.
