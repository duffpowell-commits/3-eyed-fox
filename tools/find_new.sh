#!/bin/sh
# Finds the finished builds that haven't gone up yet. Usage: tools/find_new.sh all|<page in games.txt>      Needs gh, jq and GITHUB_REPOSITORY.
# A game's newest finished build is the newest green run of its build.yml for a push to main. A build that went up everywhere left
# an artifact named done-<page>-<build> on a main run of this repo, so it isn't done twice.
# Prints one JSON list: [{"page":"...","run":123,"build":45,"site":"folder or -"}]
set -eu
here=$(dirname "$0")
if [ "$1" = all ]; then pages=$(awk -F' *[|] *' '!/^#/ && NF { print $1 }' "$here/../games.txt"); else pages=$1; fi
list=
for page in $pages; do
  repo=$("$here/game.sh" "$page" repo) site=$("$here/game.sh" "$page" site)
  run=$(gh api "repos/duffpowell-commits/$repo/actions/workflows/build.yml/runs?branch=main&event=push&status=success&per_page=10" --jq '.workflow_runs | max_by(.run_number) | "\(.id) \(.run_number)"')
  id=${run% *} build=${run#* }
  case "$id$build" in '' | *[!0-9]*) echo "STOP: $page has no green main build" >&2; exit 1 ;; esac
  up=$(gh api "repos/$GITHUB_REPOSITORY/actions/artifacts?name=done-$page-$build" --jq '[.artifacts[] | select(.expired | not) | select(.workflow_run.head_branch == "main")] | length')
  if [ "$up" != 0 ]; then echo "$page: build $build is up" >&2; continue; fi
  echo "$page: build $build is new" >&2
  list="$list{\"page\":\"$page\",\"run\":$id,\"build\":$build,\"site\":\"$site\"}
"
done
printf '%s' "$list" | jq -cs .
