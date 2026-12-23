# 3i'd Fox Studios site

The website for 3idfoxstudios.com. Black, gold and blue: the logo's third eye opens on a game.

## Change something

Everything you'd want to change is in `site.json`:

- **`first`**: the game the home page opens on. It's always playable on the site. Swap `"devil"` for `"rush"` and Rush takes over, build included.
- **`playHere`**: every other game that plays on the site and not in a new tab. Its `build` repo needs a `gh-pages` branch.
- **`games`**: names, lines, status, screenshots, what's done and what isn't.
- **`crew`**: the roster.

Pictures are in `src/img/`: `<game>.webp` (wide), `<game>_t.webp` (tall), `<game>_eye.webp` (in the eye), `<game>_dot.webp` (small eye).

## New game builds

The site carries the newest public web build of each game that plays on it. To pick up a new one: Actions > site > Run workflow.

## Build it

```sh
node build.mjs            # once, makes dist/
tools/games.sh            # puts the game builds in dist/play/
node build.mjs            # again, now it knows the download sizes
node tools/check.mjs      # must say SITE CHECK PASS
```

No packages to install. Pull requests build and check. `main` goes live on GitHub Pages.

## What it doesn't do

No email sign-up, no analytics, no cookies, and no press page yet. The press page waits for the press layout.

Fonts are Protest Revolution and Hanken Grotesk, both under the SIL Open Font License, served from this repo.
