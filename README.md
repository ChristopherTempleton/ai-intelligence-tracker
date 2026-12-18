# AI Intelligence Tracker

A research dashboard by [Christopher Templeton](https://christophertempleton.github.io/) for following AI news, model releases, security incidents and legislation.

[**Open the AI tracker**](https://christophertempleton.github.io/ai-intelligence-tracker/)

**Phase 1.7 — Published historical archive.** The four catalogs each contain ten selected records from 2014–2025. Automatic collection is off. The [original timeline and CSV download](https://christophertempleton.github.io/#tracker) is maintained separately.

GitHub Pages serves the root of the main branch. The portfolio navigation and green AI tracker cover link here. Select Christopher Templeton in the dashboard to return to the portfolio.

## Local research pipeline

The [development council](COUNCIL.md) documents how changes are proposed, challenged and independently verified.

[Phase 2.6.1](PIPELINE.md) combines collection, ranking, clustering and validation in one Python command. It runs on demand on the development branch. The local review files are separate from the public dashboard.

[Storage and recovery](STORAGE.md) explains how to verify a backup and rebuild the local review tools.

[Article retention](RETENTION.md) covers the optional private one-hour cache, cleanup, backup exclusion and recovery tests.

[Full-text scoring](SCORING.md) explains the experimental article review queue and headline fallback.

[Independent calibration](CALIBRATION.md) compares rankings at a fixed reading budget.

[Critical incident review](INCIDENTS.md) documents the DOJ regression, source grouping and incident queue.

## What readers will see

The dashboard uses the portfolio’s Private Library theme. A green **Card Catalog** sidebar stays in place as readers move between sections. **Morning Edition** opens first with an editor’s pick and the latest archived headline from each catalog.

| Section | Reader question |
| --- | --- |
| Overview | What deserves a closer look today? |
| News | What changed in AI research and industry? |
| Models | What was released, updated or retired? |
| Security | What happened, who was affected and what has been confirmed? |
| Legislation | Which proposals or laws changed, where and when? |

Search each catalog by headline, summary, source, date or type. Use either a displayed date such as `Mar 24, 2023` or an ISO date such as `2023-03-24`. Combine a search with a type filter and reverse the date order. Reset clears the current catalog’s filters, restores newest first and focuses search. The source link on each card opens the original publication in a new tab.

## Try the dashboard locally

Open `index.html` directly in your browser, or run `python3 -m http.server 8000 --bind 127.0.0.1` from the project directory and open http://127.0.0.1:8000/. No package installation or API keys are needed.

- Use the sidebar or the four links in Morning Edition. Below 801 pixels, the sidebar becomes a horizontal tab strip.
- Press Tab to focus the selected tab. Use Up and Down in the sidebar, Left and Right in the horizontal strip, or Home and End to jump to the first and last sections.
- Reload a link such as `index.html#security` or try the browser’s Back and Forward buttons. An unknown section falls back to Overview.
- The header shows the collection’s date range. Each record uses the announcement, action, public disclosure or first arXiv submission date. Security incident dates may be earlier.

The page structure is in `index.html`, the visual theme is in `style.css`, and `dashboard.js` controls section selection, keyboard navigation and history.

## Data file

`archive.js` assigns a JSON array to `archive` so local copies work without a web server. Each record has a stable ID, category, ISO date, type, source, title, summary, original URL and featured flag. Keep one featured record and at least one record in each category. Research papers link to arXiv, which may display later revisions. Company disclosures reflect the reporting organization’s account. Legislation entries describe historical actions.

## Dashboard test checklist

Phase 1.6 passed in the in-app browser using simulated widths. Repeat these checks after changes to the layout, records or search controls.

- Open all five sections at 320, 375, 620, 621, 800, 801, 1024 and 1440 CSS pixels. Check for horizontal scrolling. At 320 pixels the full Unauthorized access label should fit.
- Use the arrow keys along the tab strip, including both ends. Home and End should move selection and focus together. Check Back, Forward and reload.
- With the initial archive, expect ten records in each catalog. Check each type and both date orders. An unmatched query should show zero results. Reset should restore all ten.
- In Security, search for `Mar 24, 2023` to find the ChatGPT incident. Reset, select Data exposure and search for `deepseek` to find one record. Switch sections and go back to check that the selection persists.
- Check original source links in a browser if automated checks are blocked. During this pass, 37 returned HTTP 200 directly. The FTC, Council of Europe and Council of the EU pages opened successfully in the browser.

## Release plan

- [x] 1.1 Explore dashboard layouts.
- [x] 1.2 Select Card Catalog with Morning Edition as the overview.
- [x] 1.3 Create a dedicated repository.
- [x] 1.4 Build navigation and the five dashboard sections.
- [x] 1.5 Add 40 sourced historical records, search, filters and date sorting.
- [x] 1.6 Check desktop and mobile layouts, keyboard navigation and filters.
- [x] 1.7 Publish and verify the first dashboard release.

Later releases will introduce SQLite storage, Python collectors, JSON exports and scheduled updates through GitHub Actions. Each feature will be developed on a branch and reviewed before merging into main.

## Evidence and data handling

- Link each entry to its sources and distinguish the event date from the publication date.
- Group multiple reports of the same event and retain updates and corrections.
- Distinguish a reported security concern from a confirmed breach. Review sensitive allegations before publication.
- Keep synthetic examples separate from verified records.
- Keep credentials, private drafts and client data out of this public repository.
