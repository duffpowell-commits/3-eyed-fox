# From a clip to a game

Each game in Worlds keeps its direct play link. The adjacent Game guide link leads to a shareable mobile page. The routes live under `/games/`. The game can be opened with scripts blocked. The guides never start a download on arrival.

## Measuring interest

Collection requires the existing site configuration and the production origin. Keep the endpoint off in previews. Do not put campaign parameters on links. The site intentionally skips URLs with queries, embedded pages, automated browsers, opt-outs and unrecognized fragments. The guides never read saves, store visitor IDs or inject code into a game.

| Signal | What to record |
| --- | --- |
| Visits | Eligible page views by guide path. Reloads may count again. |
| Play intent | `play-itch-<itch slug>` or `play-the-devil-you-owe` counts clicks. These include links from other site pages. |
| Android interest | `download-options-duff-quest` counts clicks to the file chooser. |
| Browser plays and downloads | Record each project's itch.io Analytics figures separately for the same date range. Browser launches do not prove a first shift. Check individual files before attributing legacy downloads to WRR. |
| Returning players | Voluntary `reported-first-<slug>` and `reported-again-<slug>` responses. Report repeat answers divided by all answers, with the sample size. One answer per page load. People can answer on another visit. |

For a one-week test, record the starting link order and use seven complete Central days before and after a single change. Keep the game and promotion cadence comparable. Compare WRR page visits per 1,000 WRR Short views, then browser plays per 100 WRR page views. Report raw counts and mark zero denominators unavailable. These are directional ratios across channels. The direct itch link skips site analytics. Keep subscriber counts, APK downloads and browser plays separate.

## Maintainer check

Add the guide, its Worlds link and the explicit route mapping in site.js together. Check all pages with tools/test_pages.py and the event rules with node tools/test_guides.js. Keep the current play path and the game files intact. No release or hosting changes are needed to review the source.
