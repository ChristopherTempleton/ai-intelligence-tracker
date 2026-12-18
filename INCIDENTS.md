# Critical incident review

The private Morning Edition ranks critical review leads ahead of ordinary candidates. A critical flag is a reading priority. Confirm the event, the AI connection, the affected systems and the consequences separately before making any public claim.

## Permanent Justice Department case

The December 17, 2026 UTC feed records from [BleepingComputer](https://www.bleepingcomputer.com/news/security/us-justice-department-confirms-cyberattack-amid-ai-hacking-wave/) and [The Hacker News](https://thehackernews.com/2026/12/hackers-breach-us-justice-department.html) describe the same reported emergency communications incident. The department acknowledged an incident affecting a legacy system and reported no significant service disruption at the time. Both publications draw on common reporting about the AI tooling. Do not infer two independent confirmations, verified theft or a confirmed outage.

The agency's statement, cited through Reuters, and the attribution reported by [Forbes](https://www.forbes.com/sites/thomasbrewster/2026/12/16/justice-department-hit-in-massive-ai-powered-cyberattack-wave/) should be checked separately. The reviewed decision in cluster_events.REVIEWED_PAIRS binds exact titles, URLs, channels and UTC publication timestamps. Remove the decision and rebuild to return the pair to comparison. A changed citation requires fresh review. The regression has its own fixtures and a fixed clock so it keeps testing the incident after the 14-day briefing window closes.

## Future reports

The incident matcher recognizes a limited list of organizations and aliases. For two news reports with an identifiable target, automatic incident matching requires different organizations, distinct citations, a window of at most 24 hours and a shared named system or CVE without conflicting identifiers. A same-victim lead without sufficient specificity is a comparison. The existing exact-title and general clustering rules still cover other reports. Reviewed links receive precedence. All cross-pairs must match before groups can be combined, so a middle article cannot join two otherwise unrelated incidents. Multiple articles may trace to the same investigation.

**Critical** covers explicit AI-assisted incidents affecting government, critical infrastructure, finance, healthcare, major employers or platforms, plus reported destructive or unauthorized agent actions. **Verify** covers uncertain attributions and cases where AI appears in the surrounding context. Both use headline rules and can operate when page access is unavailable. The rules are English-language heuristics with finite vocabulary. Warnings, exercises, preventive uses and ordinary updates should not trigger critical status. A flag never authorizes publication.

The three security slots and other topic limits still apply. More urgent stories can displace routine security stories. All flagged reports, including overflow and older records, remain in the private incident_review table and incident-review.json. The summary counts each event once at its highest urgency. The briefing selection and its evidence IDs appear in morning-edition.json. This does not send alerts or change the public archive.

## Inspect a private run

Use a newly rebuilt development snapshot. Join the review table to the event view to see both citations, including any lower-confidence supporting reports.

```sql
SELECT e.cluster_id, e.organization, e.title, e.url, i.level, i.sector, i.reason
FROM event_evidence e
LEFT JOIN incident_review i USING (item)
WHERE e.cluster_id IN (
    SELECT m.cluster_id FROM candidate_members m
    JOIN incident_review r USING (item) WHERE r.level = 'critical'
)
ORDER BY e.cluster_id, e.published_at DESC;
```

Run the offline checks in the tracker environment.

```sh
python3 -B -m unittest test_critical_incidents test_incident_clusters test_clusters test_edition
```

Test new matching rules on a copy with the existing offline pipeline. Compare retained item IDs, reading bands, reviewed related pairs and briefing slots before considering deployment. The DOJ replay moved the story from second to first with both reports in one event. The explicit review is a regression fixture, so its success alone cannot measure future automatic matching accuracy.
