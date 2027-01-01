# How finished builds reach the website and itch.io

**Put finished builds up** (`update_games.yml`) does it, from the list in `games.txt`.

It starts the moment a game's repo signals that its main build finished green. There is no timer.

1. It looks at every listed game's newest green main build. If that one isn't up yet, it has to be **cleared**. Cleared means the studio's own steps passed before the merge, read from the pull request itself: see "Verdicts" below. Nobody is asked again. A push straight to main, or a merge without those, never goes up.
2. It takes that exact run's own files. GitHub never changes those and keeps their digest. It checks the source commit, the phone app's package, version and signing key, and that the web build is whole. Then it starts the game in a browser.
3. If all of that passes, the build goes to 3idfoxstudios.com (when the site has a playable copy) and to the game's existing itch.io page. Both are downloaded again and compared file by file.
4. An **Update stopped** issue records failure. A failed preflight leaves both destinations untouched by that attempt. Once publication starts, either destination may change independently. Failed readback leaves live state unverified. Check both destinations and follow “Going back” before reporting recovery.

A manual run repeats the same checks. Resolve any uncertain live state first.

## The signal
A game's repo puts a check mark named `build ready` on this repo's newest main commit, and GitHub starts the run. The mark carries nothing that is trusted: the run looks everything up for itself.
The key for that is `SITE_HOOK_TOKEN` in the game repo's Actions secrets: a fine-grained token for this repo only, with **Commit statuses: Read and write**. All it can do is put check marks on commits here. It can't change code, start or stop other runs, or read the itch key.

## Verdicts

Only the studio account counts. GitHub must identify the PR opener's app on the issue. All other apps and manual openers are held. Use these exact first lines with the final 40-character lowercase SHA. Put notes on later lines.

- For `chatgpt-codex-connector` builds, Claude posts an unedited PR conversation comment through the `claude` app with `Claude REVIEW PASS <sha>`.
- For `claude` builds, Codex submits a formal review on that head with `FRESH-EYES REVIEW: PASS <sha>`. Only COMMENTED or APPROVED counts. We verify the review's body, state and absence of edits through GitHub's review node. Missing evidence holds the build.
- After the independent review, Vig posts an unedited conversation comment through `chatgpt-codex-connector`. Use `Vig RELEASE PASS <sha>, review <id>`. The decimal ID is Claude's issue comment ID on the first route or Codex's formal review ID on the second. For example, `Vig RELEASE PASS 649c9aefd3760a65f032c30098257a87accf58f1, review 6581990198`. This attests that Vig verified the actual builder, the named independent reviewer and scoped play. A scoped PASS alone has no effect.
- The first line determines each verdict. A later verdict heading (`Claude REVIEW`, `FRESH-EYES`, or `Vig RELEASE`) supersedes the earlier one, even if the new receipt is malformed. A first line starting with the relevant role’s name and containing the uppercase word HOLD, FAIL or PARTIAL anywhere on that line stops release. Even “Vig explained the earlier HOLD” counts. Put historical discussion below the first line. Notes there never change a verdict. Post a new verdict to change the result.
- Independent review must come strictly before Vig acceptance, and both must precede the recorded merge. Missing, invalid or tied times fail. A new pass after merge cannot clear that merge. Only the newest green main run is considered, and the merge tree must equal the reviewed tree.

The publisher checks the complete PR commit list against the PR's count and final SHA. Each commit must have a matching `AI-Agent: claude` or `AI-Agent: codex` trailer or corresponding co-author trailer and consistent GitHub account metadata. A conflicting or unknown writer anywhere in the history holds the build. Missing history and PRs over GitHub's 250-commit listing limit also stay held. Words like “handoff” in discussion have no bearing on ownership.

Every merge into the PR must carry the actual builder’s trailer too, including updates from main. Include `AI-Agent: claude` or `AI-Agent: codex` in the merge commit’s final trailer block. A GitHub signature or a login alone cannot establish who resolved conflicts. A trailerless merge stays held, even if GitHub marks it verified. Leave ambiguous histories with the existing release coordinator.

GitHub identifies the app on issue comments. It cannot distinguish people sharing an app or establish independent authorship from trailers alone. Vig attests to the actual builder, independent reviewer and scoped play. The existing Check dry run verifies the read-only GraphQL review lookup against [a real formal review](https://github.com/duffpowell-commits/hunter/pull/64#pullrequestreview-6584616699). That check grants no release approval.

## What it doesn't do
- It is not a review or a play test. It only shows that the export starts.
- It never creates an itch page, deletes a file, or changes a page's text, pictures or price.
- It doesn't upload a debug phone app to a page marked `clean` in `games.txt`.

The phone artifact must contain the regular file `<repo>.apk` at its root. Only that file reaches staging. Hunter's release and developer builds share an ID and signer, so a debug build in the player slot stops the run. The other games keep their existing Android policies.

## Game repository owners

The first seven columns of `games.txt` keep their original meanings. Omit the eighth column to use `DEFAULT_OWNER` in `tools/game_config.py`. To route one game separately, append ` | owner-name` to that row. Use only a GitHub owner name. Keep the repository column as the bare repository name so the player APK filename and game-specific checks stay the same.

The resolver validates the full list before returning addresses. Missing pages, duplicate page names, duplicate owner/repository pairs, conflicting site folders and unsafe values stop the operation. `python3 tools/game_config.py --list` previews page and repository pairs without contacting GitHub. For local site tests, `GAMES_URL` is the host root with the owner and repository appended.

This setting only selects a game repository. It grants no access and does not change the trusted studio login, reviewer apps, site repository, itch account or release rules. A transfer and its permissions require separate authorization.

## Adding a game
Add one line to `games.txt`. Its build has to keep its release web files and its phone app as run artifacts. Then add `site_hook.yml` and the secret to its repo.

## The itch key
`BUTLER_API_KEY` lives only in this repo's `itch` environment. That environment is limited to the main branch, so no other branch can read it.

## The first upload to an itch page
itch keeps files uploaded by hand apart from files uploaded by key. So the first upload of each file is hidden, and the page doesn't change.
Until that is done, the build doesn't count as up and the issue says so. Someone signed in to itch then does this once per page: test the new file, tick "played in the browser" on the web one, show it, and hide the old file.
A failed curl stops preflight even if the response looks valid. After successful transport, HTTP 200 with a single `latest` field containing a canonical `0.1.<build>` version identifies a public channel. Only HTTP 404 with exactly `{"errors":["invalid channel"]}` allows the hidden lookup. All other combinations stop before upload. When the public channel is absent, Butler must return a successful JSON result for this target. Only an empty channel list proves absence. [Butler 15.32.0's status encoder](https://github.com/itchio/butler/blob/v15.32.0/cmd/status/status.go#L109-L124) omits `pending` when no build is pending. An explicit `null` falls outside that format and is held, as are a pending build, unreadable status and a newer hidden build. An identical version still requires matching files.

After that every upload replaces the last one at once.

## The first publish of the site
The live site says which builds it holds in `builds.json`. Until that exists, run **Publish studio site** once with "first" ticked. It starts from `game.lock`. After that, a live site that can't show its `builds.json` stops every publish, so a bad moment can't roll a game back.

## Going back
Record the affected run and compare each destination against its saved receipt and file digests. A failed upload or readback may already have changed files. Keep the update open until verification succeeds. Recovery is a separate authorized operation.

- For the website, use **Publish studio site** with **go back to** set to a previous main run ID whose publish job and readback succeeded. The rollback checks the single saved artifact's GitHub digest and requires its manifest. Verify the restored live manifest and all files again.
- For itch, use the last verified player files for that channel from a known good run. Check the artifact and file digests before restoring. Download again and compare the version and every file, then confirm public visibility and browser selection as applicable. A hidden file still means WAITING.

Saved artifacts expire after 90 days. If verified recovery evidence is missing, keep the hold.
