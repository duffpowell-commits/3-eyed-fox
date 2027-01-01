#!/bin/sh
# Prints one column of a game's line in games.txt, and stops if the game isn't there. Usage: tools/game.sh <page> repo|app|web|phone|android|site
set -eu
case "$2" in repo) n=2 ;; app) n=3 ;; web) n=4 ;; phone) n=5 ;; android) n=6 ;; site) n=7 ;; *) echo "STOP: no column $2" >&2; exit 1 ;; esac
awk -F' *[|] *' -v page="$1" -v n="$n" '
  /^#/ || !NF { next }
  $1 == page { if (NF != 7 || $n == "") exit; print $n; found = 1; exit }
  END { if (!found) { print "STOP: " page " has no complete line in games.txt" > "/dev/stderr"; exit 1 } }' "$(dirname "$0")/../games.txt"
