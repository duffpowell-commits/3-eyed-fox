# 3 Eyed Fox Studios site

One-page studio site. `index.html` + `img/` is the site; `standalone.html` is the same page with images inlined (used for one-click Netlify imports).

Hosted free on Netlify. The email sign-up uses Netlify Forms (form name `news`); submissions show under the site's Forms tab.

## New studio site (in review)
`site/` is the 3idfoxstudios.com site. `.github/workflows/pages.yml` publishes it with the game build, on demand only. The old Netlify page above is unchanged.

### Keeping it current
- **Check for site updates** (`update.yml`) runs by hand, with no timer. When hunter has a newer public build it opens a pull request with that build, its title and lair photos, the photo dates and the download size. The Vesper fight photo is picked by hand, so it stays. It never publishes.
- **Publish studio site** (`pages.yml`) puts what's on main live. By hand only.
- **Update a game on itch.io** (`itch.yml`) uploads the newest public build of The Devil You Owe, No One Owns Tomorrow, Lethemoor or Salt & Articles. By hand only. Run it once to get a receipt, review and play that build, then run it again from main with the receipt to upload exactly those files. The first upload to a page is hidden until someone tests it and shows it on the itch edit page. To go back a version, upload the older run's saved files. It needs an environment named `itch` holding the `BUTLER_API_KEY` secret, with Duff as required reviewer. itch has no way to update screenshots or page text from here, so those stay by hand.
