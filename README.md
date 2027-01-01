# 3 Eyed Fox Studios site

One-page studio site. `index.html` + `img/` is the site; `standalone.html` is the same page with images inlined (used for one-click Netlify imports).

Hosted free on Netlify. The email sign-up uses Netlify Forms (form name `news`); submissions show under the site's Forms tab.

## Studio site
`site/` is the 3idfoxstudios.com site.

- **Publish studio site** (`pages.yml`) puts the pages on main live. By hand only. Every game stays at the build that is live.
- **Bring a game up to date** (`update_game.yml`) is the hook: a game's finished build reaches the site and its itch.io page by itself, after its checks. See `docs/HOOK.md`, and `games.txt` for the list.

The old Netlify page above is unchanged.
