#!/bin/sh
# Uploads one fetched build to its itch.io page, then reads back what itch has. Needs BUTLER_API_KEY, butler, curl, jq.
# Usage: tools/push_itch.sh <itch page name> <build folder from fetch_build.sh> web|web+android
# - Uses only its own two channels, html5 and android. It never deletes a file or changes the page.
# - The first upload to a channel is hidden, so the page stays as it is until someone tests the file and shows it.
# - Later uploads replace the channel's last version at once.
# - A channel that already has this version is left alone, so a run that failed halfway can be repeated.
# - An older build is refused.
set -eu
stop() { echo "STOP: $*"; exit 1; }
dir=$2 target=3-eyedfox/$1 want=$(cat "$2/version")
case "$3" in web) list="html5:web" ;; web+android) list="html5:web android:android" ;; *) stop "pick web or web+android" ;; esac
live() { # channel: the version itch shows, "none" for a channel that isn't there, or "unknown"
  curl -sS --retry 3 "https://api.itch.io/wharf/latest?target=$target&channel_name=$1" |
    jq -r '.latest // (if .errors == ["invalid channel"] then "none" else "unknown" end)' 2>/dev/null || echo unknown
}
# Look at every channel before touching any of them.
for c in $list; do
  have=$(live "${c%:*}")
  case "$have" in
    none) ;;
    0.1.*[!0-9.]* | 0.1.) stop "can't read the version itch has on ${c%:*} ($have). Nothing was uploaded." ;;
    0.1.*) [ "${have##*.}" -le "${want##*.}" ] || stop "itch already has $have on ${c%:*}, newer than $want. Nothing was uploaded." ;;
    *) stop "can't tell what itch has on ${c%:*}. Nothing was uploaded." ;;
  esac
  echo "${c%:*}: itch has $have, this is $want"
done
done=
for c in $list; do
  channel=${c%:*} have=$(live "${c%:*}") hidden=
  if [ "$have" = "$want" ]; then echo "$channel: already $want, left alone"; continue; fi
  [ "$have" != none ] || hidden=--hidden
  butler push "$dir/${c#*:}" "$target:$channel" --userversion "$want" $hidden ||
    stop "the $channel upload failed. Already uploaded in this run:${done:- nothing}. The old $channel file is still there. Run this again with the same receipt."
  done="$done $channel"
  if [ -n "$hidden" ]; then
    echo "$channel: $want uploaded HIDDEN. On the itch edit page: test it, show it, then hide the old file."
    continue
  fi
  n=0 # itch needs a moment to process an upload
  until [ "$(live "$channel")" = "$want" ]; do
    n=$((n + 1)); [ "$n" -lt "${TRIES:-30}" ] || stop "$channel was uploaded but itch doesn't show $want yet. Check the page."
    sleep "${WAIT:-10}"
  done
  echo "$channel: itch now shows $want"
done
