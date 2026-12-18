# Private agent watch

Full-source runs refresh AI Misalignment Watch (first report date) and the AI Incident Database public incident index (incident date). These are two discovery catalogs in addition to the regular news sources. Indexes can lag reporting or change format. No paid API is used. Only metadata and generated review notes enter SQLite. No catalog URL is followed by the article fetcher.

Use agent-review.json for the two review lanes. Verify means possible agent action. Inspect includes potential human-directed abuse, ambiguous public reports and possible real consequences during tests. The remaining evaluation and context rows stay in agent_leads. Alerting is based on titles and catalog classification. Check the original evidence for authority, intent, actual effects, human decisions and recovery. One catalog entry is not an independent witness. IDs are source-specific and overlaps across catalogs remain possible.

agent_checks records last successful refresh. Check agent_sources in summary.json for failures and skips. Offline and partial runs keep saved leads. Invalid batches roll back per catalog. Old IDs remain available even after delisting. Review links attached to the three regression cases are manually supplied citations only. They cannot create leads.

The council favored recall with separate review over automatic promotion. The auditor identified ambiguous negations and a risk of downgrading serious breaches. Regression tests preserve review for disputed consequences and protect existing urgency. The first frozen description test caught two of four additional cases with neither control flagged. The subsequent four of four is a calibration result. Repeat with new independent cases before drawing conclusions about future coverage.

Run python -m unittest test_agent_watch test_critical_incidents. To roll back, use the previous code and a pre-change snapshot in a separate runs folder. Keep the new backup for recovery. No public dashboard or workflow deployment is part of this change.
