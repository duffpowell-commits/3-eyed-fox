# How finished builds reach the website and itch.io

**Put finished builds up** (`update_games.yml`) does it, from the list in `games.txt`.

It starts the moment a game's repo signals that its main build finished green. There is no timer.

1. It looks at every listed game for the newest green main build that is **cleared** and not up yet. Cleared means the studio's own steps passed before the merge, read from the pull request itself: the last `FRESH-EYES` verdict in a review on the exact final commit is PASS, and so is Vig's last verdict that names that commit in full. Both have to be posted from the studio's own account, GitHub has to show that Vig's came through ChatGPT's app, and the merged code has to be exactly the reviewed code. Nobody is asked again. A push straight to main, or a merge without those, never goes up.
2. It takes that exact run's own files. GitHub never changes those and keeps their digest. It checks the source commit, the phone app's package, version and signing key, and that the web build is whole. Then it starts the game in a browser.
3. If all of that passes, the build goes to 3idfoxstudios.com (when the site has a playable copy) and to the game's existing itch.io page. Both are downloaded again and compared file by file.
4. If anything fails, the last good build stays up, and an issue called **Update stopped: (game)** says why. The next good run closes it.

Starting it by hand does the same and is safe at any time. Do that after a verdict came in late.

## The signal
A game's repo puts a check mark named `build ready` on this repo's newest main commit, and GitHub starts the run. The mark carries nothing that is trusted: the run looks everything up for itself.
The key for that is `SITE_HOOK_TOKEN` in the game repo's Actions secrets: a fine-grained token for this repo only, with **Commit statuses: Read and write**. All it can do is put check marks on commits here. It can't change code, start or stop other runs, or read the itch key.

## Verdicts have to be written so this can read them
- Review: a pull request review on the final commit with `FRESH-EYES REVIEW: PASS`.
- Vig: a pull request comment (not a review) posted through ChatGPT's own GitHub app, whose first line starts with "Vig" and has PASS, and that gives the full 40-character commit.
- Take the newest main into the branch before the final review. A merge onto a newer main isn't what was reviewed, so it doesn't go up.
- To change a verdict, post a new comment. An edited one doesn't count, because GitHub doesn't say who edited it.
- HOLD, FAIL or PARTIAL in the same place counts against it. The last one wins.

## What it doesn't do
- It is not a review or a play test. It only shows that the export starts.
- It never creates an itch page, deletes a file, or changes a page's text, pictures or price.
- It doesn't upload a debug phone app to a page marked `clean` in `games.txt`.

## Adding a game
Add one line to `games.txt`. Its build has to keep its release web files and its phone app as run artifacts. Then add `site_hook.yml` and the secret to its repo.

## The itch key
`BUTLER_API_KEY` lives only in this repo's `itch` environment. That environment is limited to the main branch, so no other branch can read it.

## The first upload to an itch page
itch keeps files uploaded by hand apart from files uploaded by key. So the first upload of each file is hidden, and the page doesn't change.
Until that is done, the build doesn't count as up and the issue says so. Someone signed in to itch then does this once per page: test the new file, tick "played in the browser" on the web one, show it, and hide the old file.
After that every upload replaces the last one at once.

## The first publish of the site
The live site says which builds it holds in `builds.json`. Until that exists, run **Publish studio site** once with "first" ticked. It starts from `game.lock`. After that, a live site that can't show its `builds.json` stops every publish, so a bad moment can't roll a game back.

## Going back
- **Website:** run **Publish studio site** with "go back to" set to the number of an earlier good run. It puts up exactly the files that run put up, and only takes a run whose publish was read back right. They are kept for 90 days.
- **itch:** every run keeps its files for 90 days. Upload the older ones by hand on the itch edit page.
