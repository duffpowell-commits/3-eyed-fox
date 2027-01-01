#!/bin/sh
# Uploads one fetched build to its itch.io page, then reads back what itch has. Needs BUTLER_API_KEY, butler, curl, jq.
# Usage: tools/push_itch.sh <page in games.txt> <build folder from fetch_build.sh>
# - Uses only its own two channels, html5 and android. It never deletes a file or changes the page.
# - The first upload to a channel is hidden, so the page stays as it is until someone tests the file and shows it.
# - Later uploads replace the channel's last version at once.
# - A channel that already has this version is left alone, so a run that failed halfway can be repeated.
# - An older build is refused. To go back, upload the older run's saved files by hand on the itch edit page.
# - A debug (test) APK stays off the page when games.txt says clean for that game. The browser game still goes up.
set -eu
stop() { echo "STOP: $*"; exit 1; }
dir=$2 target=3-eyedfox/$1 want=$(cat "$2/version")
list="html5:web android:android"
rule=$("$(dirname "$0")/game.sh" "$1" android) # stops here when the game isn't listed
if [ "$rule" = clean ] && ! grep -q '^apk: .*, release$' "$dir/receipt.txt"; then
  list="html5:web"
  echo "android: left alone. Build $want's phone app is a debug (test) build, and this page only takes clean ones."
fi
live() { # channel: the version itch shows, "none" for a channel that isn't there, or "unknown"
  curl -sS --retry 3 "https://api.itch.io/wharf/latest?target=$target&channel_name=$1" |
    jq -r '.latest // (if .errors == ["invalid channel"] then "none" else "unknown" end)' 2>/dev/null || echo unknown
}
look() { # channel: sets have, and stops unless uploading there is safe
  have=$(live "$1")
  case "$have" in
    none) ;;
    0.1.*[!0-9]* | 0.1.) stop "can't read the version itch has on $1 ($have).${done:-$clean}" ;;
    0.1.*) [ "${have##*.}" -le "${want##*.}" ] || stop "itch already has $have on $1, newer than $want.${done:-$clean}" ;;
    *) stop "can't tell what itch has on $1.${done:-$clean}" ;;
  esac
}
shown() { # a hidden file is only visible to the account that owns it, so butler has to ask
  if [ -n "$hidden" ]; then butler status "$target:$channel" 2>/dev/null | grep -qwF "$want"; else [ "$(live "$channel")" = "$want" ]; fi
}
clean=" Nothing was uploaded."
done=
# Look at every channel before touching any of them, and again right before its own upload.
for c in $list; do look "${c%:*}"; echo "${c%:*}: itch has $have, this is $want"; done
for c in $list; do
  channel=${c%:*} hidden=
  look "$channel"
  if [ "$have" = "$want" ]; then echo "$channel: already $want by its version number, left alone"; continue; fi
  [ "$have" != none ] || hidden=--hidden
  butler push "$dir/${c#*:}" "$target:$channel" --userversion "$want" $hidden ||
    stop "the $channel upload failed.${done:-$clean} The old $channel file is still there. Run this again."
  done=" Already uploaded in this run: $channel."
  n=0 # itch needs a moment to process an upload
  until shown; do
    n=$((n + 1)); [ "$n" -lt "${TRIES:-30}" ] || stop "$channel was uploaded but itch doesn't show $want yet. Check the page."
    sleep "${WAIT:-10}"
  done
  if [ -n "$hidden" ]; then echo "$channel: $want uploaded HIDDEN. On the itch edit page: test it, show it, then hide the old file."
  else echo "$channel: itch now shows $want"; fi
done
