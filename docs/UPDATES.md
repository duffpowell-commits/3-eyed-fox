# How finished builds reach the website and itch.io

**Put finished builds up** (`update_games.yml`) does it, from the list in `games.txt`.

1. It finds every listed game whose newest finished build isn't up yet. Finished means a green run of that game's `build.yml` for a push to main. So review and play come first, before the merge.
2. For each one it takes that exact run's own files. GitHub never changes those and keeps their digest. It checks the source commit, the phone app's package, version and signing key, and that the web build is whole. Then it starts the game in a browser.
3. If all of that passes, the build goes to 3idfoxstudios.com (when the site has a playable copy) and to the game's existing itch.io page.
4. If anything fails, the last good build stays up, and an issue called **Update stopped: (game)** says why. The next good run closes it.

It is safe to start by hand at any time: with nothing new it does nothing.

## What it doesn't do
- It is not a review or a play test. It only shows that the export starts.
- It never creates an itch page, deletes a file, or changes a page's text, pictures or price.
- It doesn't upload a debug phone app to a page marked `clean` in `games.txt`.
- itch is asked for the version number of what it shows, not for every byte.

## Adding a game
Add one line to `games.txt`. Its build has to keep its release web files and its phone app as run artifacts.

## The itch key
`BUTLER_API_KEY` lives only in this repo's `itch` environment. Limit that environment to the main branch (Settings, Environments, itch, Deployment branches), so no other branch can read it.

## The first upload to an itch page
itch keeps files uploaded by hand apart from files uploaded by key. So the first upload of each file is hidden, and the page doesn't change.
Someone signed in to itch then does this once per page: test the new file, tick "played in the browser" on the web one, show it, and hide the old file.
After that every upload replaces the last one at once.

## The first publish of the site
The live site says which builds it holds in `builds.json`. Until that exists, run **Publish studio site** once with "first" ticked. It starts from `game.lock`. After that, a live site that can't show its `builds.json` stops every publish, so a bad moment can't roll a game back.

## Going back
- **Website:** run **Publish studio site** with "go back to" set to the number of an earlier good run. It puts up exactly the files that run put up. They are kept for 90 days.
- **itch:** every run keeps its files for 90 days. Upload the older ones by hand on the itch edit page.
