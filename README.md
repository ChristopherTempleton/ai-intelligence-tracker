# AI Intelligence Tracker

[Search the Research Index](https://ChristopherTempleton.com/ai-intelligence-tracker/#all) or visit [The Overview](https://ChristopherTempleton.com/ai-intelligence-tracker/). Switch between Priority links and Latest by section. [Archive highlights](https://ChristopherTempleton.com/ai-intelligence-tracker/#archives) preserves the four handpicked historical selections. The searchable catalog retains 40 historical records from 2014–2025.

## Sharing a record

Open a record in the Study desk and choose **Copy link**. The link contains a record identifier only. It leaves your search and filters out. Recent records use the publisher, source URL and full feed timestamp, so reordering links or correcting a headline keeps the address stable. A changed feed timestamp creates a different address. Historical records use their archive ID.

Recent links work while the record is in the current Index. If it expires or is withdrawn, the reader shows an unavailable message. Returning to the list keeps your filters and place in the same tab. For a citation beyond the Index window, retain the original publisher link.

## How the reader selects Priority links

At each build, automatic rules look for signals in publisher headlines and source metadata, such as a reported hospital breach, a new model capability or an official bill version. A referral does not establish enactment. The rules may miss important stories or pick misleading headlines. They do not verify claims.

Each full day since the feed timestamp reduces a link’s weight by 20%. Links leave Priority after five days. Matching headline variants within the current index share one place. Rewritten headlines or reposts can still return. The list can contain fewer than five links, including none. Every indexed link remains searchable. If the priority file is missing or belongs to a different update, the reader shows the latest link in each section.

## Recent links

The Research Index automatically adds eligible source links from a rolling 14-day window. The upstream schedule runs every six hours. Delivery can be delayed. The displayed check time belongs to the collection, not the browser or the website deployment. The list can change without a new article when a headline changes, a publisher is unavailable or a link is withdrawn. Only the latest 250 eligible links fit this edition. The site hides recent links if the source check is eight hours old, unavailable or invalid.

Automated results contain publisher headlines, direct links, feed dates and machine-assigned topics. A feed date is not necessarily an event date. Bill versions do not establish enactment. Coverage is partial. Topic labels and statements made by publishers have not been independently verified. The archive retains its own descriptions. No source text beyond headlines accompanies new links.

## Delivery

GitHub Pages uses the Deploy Research Index workflow. A validated link packet arrives by workflow dispatch. The build checks its structure and freshness, then publishes HTML, CSS, the reader, the historical archive, data/index.json and an optional data/overview.json containing a format version, the index digest and up to five positions. This link format is separate from the editorial editions contract. No database or private credential is needed by this repository. Source changes reach production on the next successful deployment. For emergency rollback, run the workflow from main with Archive only and no packet. Suspend upstream publication separately before rollback.

The build checks the public page against the data endpoint. Conflicting responses stop publication. An archive-only build records a cutoff 30 seconds after staging. To restore recent links, wait until the cutoff has passed and prepare a fresh packet with all current withdrawals applied. If the archive page lacks a cutoff, run Archive only again before restoring.

To report an error or request removal, use the email link on [Christopher Templeton’s portfolio](https://ChristopherTempleton.com/). Include the publisher and article URL.
