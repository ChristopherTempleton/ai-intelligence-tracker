# AI Intelligence Tracker

A research dashboard by [Christopher Templeton](https://christophertempleton.github.io/) for following AI news, model releases, security incidents and legislation.

**Status — Planning and design.** This repository contains the project brief. The dashboard and automated collection are still to come. The [current portfolio tracker](https://christophertempleton.github.io/#tracker) is maintained separately.

## What readers will see

The dashboard will use the portfolio’s Private Library theme. A green **Card Catalog** sidebar will stay in place as readers move between sections. **Morning Edition** will open first, with one lead story and a short list of other developments.

| Section | Reader question |
| --- | --- |
| Overview | What deserves a closer look today? |
| News | What changed in AI research and industry? |
| Models | What was released, updated or retired? |
| Security | What happened, who was affected and what has been confirmed? |
| Legislation | Which proposals or laws changed, where and when? |

Readers will be able to search records, sort by date and bookmark stories.

## Release plan

- [x] 1.1 Explore dashboard layouts.
- [x] 1.2 Select Card Catalog with Morning Edition as the overview.
- [x] 1.3 Create a dedicated repository.
- [ ] 1.4 Build navigation and the five dashboard sections.
- [ ] 1.5 Add clearly labeled fictional records for testing.
- [ ] 1.6 Check desktop and mobile layouts, keyboard navigation and filters.
- [ ] 1.7 Publish and verify the first dashboard release.

Later releases will introduce SQLite storage, Python collectors, JSON exports and scheduled updates through GitHub Actions. Each feature will be developed on a branch and reviewed before merging into main.

## Evidence and data handling

- Link each entry to its sources and distinguish the event date from the publication date.
- Group multiple reports of the same event and retain updates and corrections.
- Distinguish a reported security concern from a confirmed breach. Review sensitive allegations before publication.
- Keep synthetic examples separate from verified records.
- Keep credentials, private drafts and client data out of this public repository.
