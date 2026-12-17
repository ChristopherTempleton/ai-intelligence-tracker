# Phase 2.5.6 · Event evidence

Open events/Events.html locally. Start with Cross-organization and choose Reading desk or policy to focus on groups with at least one such lead. All reports includes background security stories whose AI relevance is unconfirmed. The tabs overlap. A comparison points to two reports already in the index and does not add another report.

## How to check a claim

1. Open the original links. Write the narrow claim under review, including the date, version or affected organization.
2. Check whether both sources support the same claim. Distinguish an announcement from availability and a vulnerability from exploitation.
3. Trace the evidence. A press article paraphrasing a vendor release can support a match while relying on the same underlying source. Use Shared source for that case. Check for original reporting, independently obtained records or separate observations before selecting Independently corroborated.
4. Record differences or missing information in the notes. Use Different events for false matches. Export review to JSON before closing. Import it into the same snapshot to resume. A decision annotates the candidate and never changes the public archive or merges database rows.

## Method and limits

The local MiniLM model compares headlines and extracted release text within seven UTC calendar days. Most grouping rules require two days or less. Shared model versions, distinctive terms and publication dates strengthen a match. Conflicting versions, variants and retirement language block many false matches. Same-day announcements from different vendors generally go to comparison. Identical headlines, joint statements and common distribution channels are weak evidence of independence. Publisher families are curated in cluster_events.py. They describe publishing channels, not article authorship or ownership verification.

Every pair inside a candidate group needs a direct match. A strong link from A to B and from B to C cannot force A and C together. Higher similarities are considered first. Unused links and previous related-report suggestions appear under Compare separately. Bill stages and invalid metadata stay separate. Similarity is a text comparison, never a probability. A single report may still have coverage outside this dataset or outside the date window. Group labels come from an included headline. No article bodies are retrieved for corroboration.

The candidate_groups, candidate_members and candidate_pairs tables and the event_evidence view are derived from the current review pipeline. Membership uses the original item IDs. Group keys change when membership changes. Rebuild after refreshing the earlier review stages. Use the cumulative snapshot and the model setup in SEMANTIC.md.

```sh
python cluster_events.py ai-tracker-2.5.6.sqlite3 minilm --export events
python evaluate_clusters.py ai-tracker-2.5.6.sqlite3
python -m unittest discover
```

The event_evidence.csv file contains one row per original report. Use item_a and item_b from candidate_pairs.csv to look up the two item values in that file. The model files are separate downloads.

## December 17 snapshot

All 3,996 reports remain accessible. There are 48 proposed groups containing 98 reports, plus 3,898 singles. Of the 48 groups, 41 come from one organization. Seven span publisher families, including two shared statements, four pairs of news outlets and one vendor with press coverage. Five of the seven have at least one reading or policy lead. The desk offers 166 additional comparisons, 37 across publisher families. None are automatically confirmed.

The earlier 57 assistant-labeled headline pairs measure related coverage only. Five of 26 related pairs were grouped, 20 were offered for comparison and one was missed. All 31 unrelated pairs stayed unlinked. Those labels overlap development examples and earlier suggestions. This is a regression check, not a measurement of independent corroboration or accuracy on unseen events.
