# Phase 2.5.2 · Finding more important leads

Start with recall-priority.csv (343 headlines), then scan recall-secondary.csv (476). Both count toward security and model coverage. Review policy separately (17). The remaining 768 are searchable in recall-all.csv. Periodically sample those for misses. Every entry in this December 17 snapshot has a row, including the exact repeat. Look at prior_status and related_url before deciding whether to combine reports. Nothing here publishes an event.

The new Python step reads original metadata and previous scores. It compares headlines with seven examples using the local encoder. Strong matches and explicit risk or release language can override earlier low scores. Short product titles, possible deployments and weaker matches get a second look. The explanation column records the deciding rule. Similarity is not a probability. Invalid records go to check in the full export. SQL users can query recall_queue directly.

## Headline evaluation

The earlier cutoff selected 100 rows before grouping. The new two queues select 819 of 1,604. More unrelated stories and duplicate reports are expected.

| Sample and method | Leads found | Extra titles | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| Original 145, earlier cutoff |62/69|0|100%|89.9%|94.7%|
| Original 145, final combined |69/69|55|55.6%|100%|71.5%|
| New 80, earlier cutoff |4/20|0|100%|20%|33.3%|
| New 80, first combined pass |18/20|32|36%|90%|51.4%|
| New 80, tuned priority alone |17/20|10|63%|85%|72.3%|
| New 80, tuned combined |20/20|35|36.4%|100%|53.3%|

The assistant labeled titles for potential incident, abuse, capability and availability leads. Policy relevance and factual accuracy were outside this test. The new sample excluded all previously labeled identifiers and used a seeded shuffle (252) with 25 security keyword matches, 35 model or product matches and 20 remaining titles. Labels preceded inspection of first-pass predictions. The first pass missed a rollout described as a partnership and a short product title. The fallback rules in decide were then added using that evidence. Only the first pass was blind on these 80. The tuned results measure regression coverage. No independent human review or estimate of all events on the internet is implied. Test future changes on a new batch, including background items.

## Reproduce

Use the environment and model setup in SEMANTIC.md. On new data run processing and semantic scoring first. Run evaluation against the frozen snapshot containing the labeled IDs. Keep review notes outside generated exports.

```sh
python recall_review.py ai-tracker-2.5.2.sqlite3 minilm --export reports
python evaluate_recall.py ai-tracker-2.5.2.sqlite3 --report reports/evaluation.csv
python -m unittest discover
```

The local bundle includes the SQLite snapshot and both evaluation CSVs. To reproduce first-pass decisions call decide with fallback=False using the same scores.
