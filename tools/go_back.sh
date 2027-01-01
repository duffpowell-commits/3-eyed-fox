#!/bin/sh
# Gets the exact site an earlier run of "Publish studio site" or "Put finished builds up" published. Usage: tools/go_back.sh <run id> <new folder>
set -eu
stop() { echo "STOP: $*"; exit 1; }
case "$1" in '' | *[!0-9]*) stop "the run id has to be a number" ;; esac
api=repos/$GITHUB_REPOSITORY/actions
[ "$(gh api "$api/runs/$1" --jq .head_branch)" = main ] || stop "run $1 isn't one from main"
one=$(gh api "$api/runs/$1/artifacts?per_page=100" | jq -c '[.artifacts[] | select((.name | startswith("github-pages")) and (.expired | not))] | max_by(.id) // empty')
[ -n "$one" ] || stop "run $1 has no saved site"
gh api "$api/artifacts/$(printf '%s\n' "$one" | jq -r .id)/zip" > old.zip
[ "sha256:$(sha256sum old.zip | cut -d' ' -f1)" = "$(printf '%s\n' "$one" | jq -r .digest)" ] || stop "the saved site doesn't match its digest"
mkdir "$2" && unzip -q old.zip && rm old.zip && tar -xf artifact.tar -C "$2" && rm artifact.tar
[ -s "$2/builds.json" ] || stop "that run is from before builds.json, so the live site couldn't be checked after"
echo "Going back to the site of run $1:"
jq -r '.games | to_entries[] | "\(.key): build \(.value.build)"' "$2/builds.json"
