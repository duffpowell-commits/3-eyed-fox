#!/bin/sh
# Uploads one fetched build to its itch.io page, then downloads it back and compares every file. Needs BUTLER_API_KEY, butler, curl, jq.
# Usage: tools/push_itch.sh <page in games.txt> <build folder from fetch_build.sh>
# - Uses only its own two channels, html5 and android. It never deletes a file or changes the page.
# - The first upload to a channel is hidden, so the page stays as it is until someone tests the file and shows it. Until then this
#   ends with "WAITING" (exit 3): the build is on itch, but players don't have it yet.
# - Later uploads replace the channel's last version at once.
# - A channel that already has this version is only compared, so a run that failed halfway can be repeated. Other files under the same
#   version stop it.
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
# A missing channel is a specific HTTP 404. Keep the transport result,
# final HTTP code and JSON body separate, including across curl retries.
live() (
  body=$(mktemp) || return 1
  trap 'rm -f "$body"' 0
  code=$(curl -sS --retry 3 -o "$body" -w '%{http_code}' \
    "https://api.itch.io/wharf/latest?target=$target&channel_name=$1") || return 1
  jq -esr --arg code "$code" '
    select(length == 1) | .[0] | select(type == "object")
    | if $code == "404" and . == {"errors":["invalid channel"]} then "none"
      elif $code == "200" and keys == ["latest"] then
        .latest | strings | select(test("^0[.]1[.](0|[1-9][0-9]*)\\z"))
      else empty end' "$body" 2>/dev/null
)
# Butler 15.32.0 emits a result event even for a missing channel. Never
# confuse a failed command, a pending build or a partial response with [].
# channelToJSON omits pending for nil in this version. Explicit null is
# not a representation produced by that encoder. See docs/UPDATES.md.
hidden() {
  status=$(butler status "$target:$1" --json 2>/dev/null) || return 1
  printf '%s\n' "$status" | jq -esr --arg target "$target" --arg channel "$1" '
    select(all(.[]; .type == "result" or (.type == "log" and .level != "error")))
    | map(select(.type == "result")) | select(length == 1) | .[0].value
    | select(.target == $target and (.channels | type == "array"))
    | .channels
    | if length == 0 then "none"
      elif length == 1 then
        .[0] | select(.name == $channel and (has("pending") | not) and .head.state == "completed")
        | .head.userVersion | strings | select(test("^0[.]1[.](0|[1-9][0-9]*)\\z"))
      else empty end' 2>/dev/null
}
hidden_has() {
  observed=$(hidden "$1") || return 1
  [ "$observed" = "$want" ]
}
look() { # channel: sets have, and stops unless uploading there is safe
  have=$(live "$1") || stop "can't tell what itch has on $1.${done:-$clean}"
  case "$have" in
    none) # never put an older build over a newer one that still waits to be shown
      held=$(hidden "$1") || stop "cannot verify hidden $1 status.${done:-$clean}"
      [ "$held" = none ] || [ "${held##*.}" -le "${want##*.}" ] || stop "a newer $1 build, $held, waits hidden on itch.${done:-$clean}" ;;
    0.1.*[!0-9]* | 0.1.) stop "can't read the version itch has on $1 ($have).${done:-$clean}" ;;
    0.1.*) [ "${have##*.}" -le "${want##*.}" ] || stop "itch already has $have on $1, newer than $want.${done:-$clean}" ;;
    *) stop "can't tell what itch has on $1.${done:-$clean}" ;;
  esac
}
files() { (cd "$1" && find . -type f | LC_ALL=C sort | xargs sha256sum); }
same() { # channel, folder: downloads what itch holds and compares every file
  rm -rf back
  butler fetch "$target:$1" back > /dev/null || stop "couldn't download $1 from itch to compare it.${done:-$clean}"
  [ "$(files back)" = "$(files "$2")" ] || stop "itch's $1 files aren't this build's, though the version says $want.${done:-$clean}"
  rm -rf back
}
clean=" Nothing was uploaded."
done=
waiting=
# Look at every channel before touching any of them, and again right before its own upload.
for c in $list; do look "${c%:*}"; echo "${c%:*}: itch has $have, this is $want"; done
for c in $list; do
  channel=${c%:*} folder=$dir/${c#*:} flag=
  look "$channel"
  [ "$have" != none ] || flag=--hidden
  if [ "$have" = "$want" ] || { [ -n "$flag" ] && [ "$held" = "$want" ]; }; then
    same "$channel" "$folder"
    echo "$channel: already $want, every file matches"
  else
    butler push "$folder" "$target:$channel" --userversion "$want" $flag ||
      stop "the $channel upload failed. Live state is unverified.${done:-} Check both channels before recovery."
    done=" Already uploaded in this run: $channel."
    n=0 # itch needs a moment to process an upload
    until if [ -n "$flag" ]; then hidden_has "$channel"; else [ "$(live "$channel")" = "$want" ]; fi; do
      n=$((n + 1)); [ "$n" -lt "${TRIES:-30}" ] || stop "$channel was uploaded but itch doesn't show $want yet. Live state is unverified. Check the page."
      sleep "${WAIT:-10}"
    done
    same "$channel" "$folder"
    echo "$channel: itch has $want, every file matches"
  fi
  [ -z "$flag" ] || waiting="$waiting $channel"
done
for c in html5 android; do
  case " $waiting " in *" $c "*) state="hidden, players don't have it" ;; *) case "$list" in *"$c:"*) state="public, build $want" ;; *) state="left alone, older build or none" ;; esac ;; esac
  echo "result $c: $state"
done
[ -z "$waiting" ] || { echo "WAITING: still hidden on itch:$waiting. On the itch edit page: test it, show it, then hide the old file."; exit 3; }
