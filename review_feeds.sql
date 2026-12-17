-- Check recent attempts, including failures.
SELECT run_id, feed_key, started_at, received, added, updated, rejected, error
FROM feed_runs ORDER BY run_id DESC LIMIT 20;

-- Count candidates and review hints by source.
SELECT feed_key, COUNT(*) AS candidates, SUM(ai_hint) AS flagged
FROM feed_items GROUP BY feed_key;

-- Review recent candidate headlines alongside the source-specific evidence rule.
WITH recent AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY feed_key ORDER BY published_at DESC, guid) AS position
  FROM feed_items WHERE ai_hint = 1
)
SELECT s.name, r.published_at, r.title, r.url, s.review_rule
FROM recent r JOIN source_registry s ON s.key = r.feed_key
WHERE r.position <= 5 ORDER BY s.name, r.position;

-- Show repeated publisher identifiers that have multiple timestamps.
SELECT feed_key, guid, COUNT(*) AS versions
FROM feed_items GROUP BY feed_key, guid HAVING COUNT(*) > 1;
