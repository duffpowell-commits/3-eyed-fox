# How finished builds reach the website and itch.io

1. A game's main build finishes green. That repo's `site_hook.yml` runs **Bring a game up to date** here. There is no timer.
2. That run gets the build from GitHub and checks that every file belongs to it. Then it starts the game in a browser.
3. If it passes, the build goes to 3idfoxstudios.com (when the site has a playable copy) and to the game's existing itch.io page.
4. If anything fails, the last good build stays up, and an issue called **Update stopped: (game)** says why. The next good run closes it.

## Adding a game
Add one line to `games.txt`. Then put this file in the game's repo as `.github/workflows/site_hook.yml`, with its name from `games.txt`:

```yaml
name: site hook
on:
  workflow_run:
    workflows: [build]
    types: [completed]
    branches: [main]
permissions: {}
jobs:
  tell:
    if: github.event.workflow_run.conclusion == 'success' && github.event.workflow_run.event == 'push'
    runs-on: ubuntu-latest
    steps:
      - env:
          GH_TOKEN: ${{ secrets.SITE_HOOK_TOKEN }}
        run: gh workflow run update_game.yml -R duffpowell-commits/3-eyed-fox -f game=the-devil-you-owe
```

## The two keys, both added by Duff
- `BUTLER_API_KEY`: the itch.io key. It lives only here, in the `itch` environment. That environment shouldn't wait for an approval, or every update waits for a tap.
- `SITE_HOOK_TOKEN`: lets a game's repo start the run here, and nothing else. It is a fine-grained GitHub token for this repo only, with **Actions: Read and write**. It goes in each game repo's Actions secrets.

## The first upload to an itch page
itch keeps files uploaded by hand apart from files uploaded by key. So the first upload of each file is hidden, and the page doesn't change.
Someone signed in to itch then does this once per page: test the new file, tick "played in the browser" on the web one, show it, and hide the old file.
After that every upload replaces the last one at once.

## Going back a build
Every run keeps its files for 90 days. For the website, re-run the last good **Publish studio site** job. For itch, upload the older run's files by hand.
