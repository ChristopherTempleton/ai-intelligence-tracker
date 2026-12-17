-- Run each SELECT against ai-tracker.sqlite3.
-- 1. Check the count and coverage of each dashboard tab.
SELECT category, COUNT(*) AS events, MIN(date) AS earliest, MAX(date) AS latest
FROM dashboard_records
GROUP BY category ORDER BY category;

-- 2. Read the security archive with citations.
SELECT date AS disclosure_date, title, source, source_url
FROM dashboard_records
WHERE category = 'security'
ORDER BY date DESC;

-- 3. Separate jurisdiction from the action taken.
SELECT jurisdiction, event_type, COUNT(*) AS actions
FROM events JOIN publications USING (event_id)
WHERE category = 'legislation'
GROUP BY jurisdiction, event_type
ORDER BY actions DESC, jurisdiction, event_type;

-- 4. Count distinct events and supporting reports by host.
SELECT s.host, COUNT(DISTINCT ed.event_id) AS events,
       COUNT(DISTINCT d.document_id) AS reports
FROM sources AS s
JOIN documents AS d USING (source_id)
JOIN event_documents AS ed USING (document_id)
GROUP BY s.host ORDER BY reports DESC, s.host;
