# Review pipeline · Phase 2.5

Run after the collector. The local processor needs no network access. The package includes the processed December 17, 2026 snapshot.

```sh
python3 process_feeds.py ai-tracker-2.5.sqlite3 --csv review-queue.csv
python3 -m unittest discover
```

The processor replaces only its derived feed_assessments rows inside one transaction. Do not store manual decisions there. The review_queue view selects review and possible_overlap rows. It does not change the public dashboard. The CSV sorts high priority first and escapes formula-like cell prefixes.

## How decisions work

1. Check the publisher host against the pilot allowlist, require HTTPS, titles and identifiers, and check publication timestamps against collection time with a 24-hour tolerance. For GovInfo, require a versioned bill ID matching the link. An invalid row stays in feed_items with a reason in feed_assessments.
2. Compare normalized links with archive citations. Ignore common tracking parameters, fragments and trailing slashes. A citation match suggests prior coverage. Check it for updates before discarding a lead.
3. Suppress repeated normalized URLs with matching normalized titles. Preserve different headlines at the same address. Keep multiple bill versions. Flag matching titles or substantial word overlap within 14 days. The similarity rule requires at least five shared words and 80% intersection over union. One comparison link is shown per flag. These rules can miss paraphrases and can flag unrelated stories.
4. Use the publisher, headline and tags for tentative topics. Security incidents and possible model changes lead the queue, followed by policy. General coverage has a broad news fallback. Low signal includes unrelated bills, weak AI signals, training and promotional material. All rows remain available for reconsideration.

These are metadata checks only. Review the original sources for facts, severity, release availability, legislative status and event dates. No full-text matching, factual verification or automatic promotion is performed.

## Check results

```sql
SELECT status, COUNT(*) FROM feed_assessments GROUP BY status;
SELECT category, priority, COUNT(*) FROM review_queue GROUP BY category, priority;
SELECT title, url, related_url, reason FROM review_queue WHERE status='possible_overlap';
SELECT title, url, reason FROM feed_items JOIN feed_assessments
USING (feed_key, guid, published_at) WHERE status IN ('low_signal','invalid');
```
