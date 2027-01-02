#!/bin/sh
# Keeps one open issue per game while something is stuck. Needs gh (GH_TOKEN, GH_REPO) and jq.
# Usage: tools/say.sh stuck <page> <build> <file with the reason>   opens the issue, or adds to it once per build and reason
#        tools/say.sh fine <page> <build> <link>                    closes it
set -eu
title="Update stopped: $2"
open=$(gh issue list --state open --limit 200 --json number,title | jq -r --arg t "$title" '[.[] | select(.title == $t)][0].number // empty')
if [ "$1" = fine ]; then
  [ -z "$open" ] || gh issue close "$open" --comment "Build $3 is up: $4"
  exit 0
fi
mark="<!-- build $3 $( { echo "${CHECK:-}"; grep -v 'https://' "$4"; } | sha256sum | cut -c1-12) -->" # the same trouble with the same build says nothing new
{ echo "Build $3 stopped."; echo; cat "$4"
  if [ "${CHECK:-}" = success ]; then
    echo
    echo "Publishing may have changed one or both destinations. Verify each against its receipt. If readback fails, treat live state as unverified and follow the recovery steps in docs/UPDATES.md."
  else
    echo
    echo "This attempt stopped before publishing."
  fi
  echo; echo "$mark"; } > said.md
if [ -z "$open" ]; then gh issue create --title "$title" --body-file said.md
elif ! gh issue view "$open" --json body,comments --jq '.body, .comments[].body' | grep -qF "$mark"; then gh issue comment "$open" --body-file said.md; fi
