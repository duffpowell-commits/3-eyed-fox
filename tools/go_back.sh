#!/bin/sh
# Gets the exact site an earlier run really put live. Usage: tools/go_back.sh <run id> <new folder>      Needs gh (GH_TOKEN), jq, GITHUB_REPOSITORY.
# Only a main run counts where the publish job ended green. That job's last step reads the live site back, file by file.
set -eu
stop() { echo "STOP: $*"; exit 1; }
case "$1" in '' | *[!0-9]*) stop "the run id has to be a number" ;; esac
api=repos/$GITHUB_REPOSITORY/actions
[ "$(gh api "$api/runs/$1" --jq .head_branch)" = main ] || stop "run $1 isn't one from main"
good=$(gh api "$api/runs/$1/jobs?per_page=100" --jq '[.jobs[] | select(.name | test("(^|/ )publish$"))] | length > 0 and all(.conclusion == "success")')
[ "$good" = true ] || stop "run $1 didn't publish a site that read back right"
one=$(gh api "$api/runs/$1/artifacts?per_page=100" --jq '[.artifacts[] | select((.name | startswith("github-pages")) and (.expired | not))] | if length == 1 then "\(.[0].id) \(.[0].digest)" else empty end')
[ -n "$one" ] || stop "run $1 doesn't have exactly one saved site"
gh api "$api/artifacts/${one% *}/zip" > old.zip
[ "sha256:$(sha256sum old.zip | cut -d' ' -f1)" = "${one#* }" ] || stop "the saved site doesn't match its digest"
mkdir "$2" && unzip -q old.zip && rm old.zip && tar -xf artifact.tar -C "$2" && rm artifact.tar
[ -s "$2/builds.json" ] || stop "that run is from before builds.json, so the live site couldn't be checked after"
echo "Going back to the site of run $1:"
jq -r '.games | to_entries[] | "\(.key): build \(.value.build)"' "$2/builds.json"
