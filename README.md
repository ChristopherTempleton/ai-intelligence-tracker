# AI Intelligence Tracker

A research dashboard by [Christopher Templeton](https://christophertempleton.github.io/) for following AI news, model releases, security incidents and legislation.

**Phase 1.5 — Historical archive.** The four catalogs each contain ten selected records from 2014–2025. Automatic collection is off. The [current portfolio tracker](https://christophertempleton.github.io/#tracker) is maintained separately.

## What readers will see

The dashboard uses the portfolio’s Private Library theme. A green **Card Catalog** sidebar stays in place as readers move between sections. **Morning Edition** opens first with an editor’s pick and the latest archived headline from each catalog.

| Section | Reader question |
| --- | --- |
| Overview | What deserves a closer look today? |
| News | What changed in AI research and industry? |
| Models | What was released, updated or retired? |
| Security | What happened, who was affected and what has been confirmed? |
| Legislation | Which proposals or laws changed, where and when? |

Search each catalog by headline, summary, source, date or type. Combine a search with a type filter and reverse the date order. The source link on each card opens the original publication in a new tab.

## Try the dashboard locally

Open `index.html` directly in your browser, or run `python3 -m http.server 8000 --bind 127.0.0.1` from the project directory and open http://127.0.0.1:8000/. No package installation or API keys are needed.

- Use the sidebar or the four links in Morning Edition. Below 801 pixels, the sidebar becomes a horizontal tab strip.
- Press Tab to focus the selected tab. Use Up and Down in the sidebar, Left and Right in the horizontal strip, or Home and End to jump to the first and last sections.
- Reload a link such as `index.html#security` or try the browser’s Back and Forward buttons. An unknown section falls back to Overview.
- The header shows the collection’s date range. Each record uses the announcement, action, public disclosure or first arXiv submission date. Security incident dates may be earlier.

The page structure is in `index.html`, the visual theme is in `style.css`, and `dashboard.js` controls section selection, keyboard navigation and history.

## Data file

`archive.js` assigns a JSON array to `archive` so local copies work without a web server. Each record has a stable ID, category, ISO date, type, source, title, summary, original URL and featured flag. Keep one featured record and at least one record in each category. Research papers link to arXiv, which may display later revisions. Company disclosures reflect the reporting organization’s account. Legislation entries describe historical actions.

## Release plan

- [x] 1.1 Explore dashboard layouts.
- [x] 1.2 Select Card Catalog with Morning Edition as the overview.
- [x] 1.3 Create a dedicated repository.
- [x] 1.4 Build navigation and the five dashboard sections.
- [x] 1.5 Add 40 sourced historical records, search, filters and date sorting.
- [ ] 1.6 Check desktop and mobile layouts, keyboard navigation and filters.
- [ ] 1.7 Publish and verify the first dashboard release.

Later releases will introduce SQLite storage, Python collectors, JSON exports and scheduled updates through GitHub Actions. Each feature will be developed on a branch and reviewed before merging into main.

## Evidence and data handling

- Link each entry to its sources and distinguish the event date from the publication date.
- Group multiple reports of the same event and retain updates and corrections.
- Distinguish a reported security concern from a confirmed breach. Review sensitive allegations before publication.
- Keep synthetic examples separate from verified records.
- Keep credentials, private drafts and client data out of this public repository.
