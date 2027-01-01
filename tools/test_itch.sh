#!/bin/sh
# Tests for push_itch.sh (fake itch, nothing leaves this machine) and fetch_build.sh (Salt & Articles' real release with one thing
# made wrong at a time). Uploads nothing. Usage: tools/test_itch.sh      Last line: ITCH TESTS PASS
set -eu
here=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d); export T
mkdir "$T/bin" "$T/b" "$T/b/web" "$T/b/android"; echo 0.1.75 > "$T/b/version"; echo "apk: x, release" > "$T/b/receipt.txt"
fails=0
is() { # name, text that must be in the output, expected exit, command...
  name=$1 want=$2 code=$3; shift 3
  rc=0; out=$("$@" 2>&1) || rc=$?
  if [ "$rc" = "$code" ] && printf '%s' "$out" | grep -qF "$want"; then echo "ok   $name"; else echo "FAIL $name (exit $rc): $out"; fails=$((fails + 1)); fi
}

# --- push_itch.sh. $T/<channel> is the version fake itch has; $T/log is what was pushed.
cat > "$T/bin/curl" <<'F'
#!/bin/sh
for u; do :; done
c=${u##*channel_name=}
[ ! -e "$T/down" ] || exit 7
# flip: what itch says from the third question on, after both channels were looked at once
echo >> "$T/asked"; if [ -e "$T/flip" ] && [ "$(wc -l < "$T/asked")" -gt 2 ]; then cat "$T/flip"; exit; fi
if [ -e "$T/$c" ]; then echo "{\"latest\":\"$(cat "$T/$c")\"}"; else echo '{"errors":["invalid channel"]}'; fi
F
cat > "$T/bin/butler" <<'F'
#!/bin/sh
if [ "$1" = status ]; then [ -e "$T/blind" ] || echo "| ${2##*:} | #1 | #2 | $(cat "$T/hidden") |"; exit; fi
c=${3##*:}
[ ! -e "$T/fail_$c" ] || exit 1
echo "$c $5 ${6:-}" >> "$T/log"
if [ -n "${6:-}" ]; then echo "$5" > "$T/hidden"; else echo "$5" > "$T/$c"; fi
F
chmod +x "$T/bin/curl" "$T/bin/butler"
push() { PATH="$T/bin:$PATH" WAIT=0 TRIES=2 "$here/push_itch.sh" "${1:-pirate-rpg}" "$T/b"; }
state() { rm -f "$T/html5" "$T/android" "$T/log" "$T/down" "$T"/fail_* "$T/asked" "$T/flip" "$T/blind" "$T/hidden"; [ -z "$1" ] || echo "$1" > "$T/html5"; [ -z "$2" ] || echo "$2" > "$T/android"; }
log() { [ -e "$T/log" ] && cat "$T/log" || echo "no pushes"; }
state "" "";           is "first upload is hidden" "uploaded HIDDEN" 0 push; is "  and passes --hidden" "html5 0.1.75 --hidden" 0 log
state 0.1.70 0.1.70;   is "update is read back" "android: itch now shows 0.1.75" 0 push
state 0.1.70 0.1.70;   is "web goes up too" "html5: itch now shows 0.1.75" 0 push
state 0.1.75 0.1.75;   is "same build is a no-op" "already 0.1.75" 0 push; is "  pushes nothing" "no pushes" 0 log
state 0.1.80 0.1.70;   is "older build is refused" "newer than 0.1.75" 1 push; is "  pushes nothing" "no pushes" 0 log
state 0.1.70 0.1.80;   is "refused if only android is newer" "newer than 0.1.75" 1 push; is "  before web is touched" "no pushes" 0 log
state 0.1.70 0.1.70; : > "$T/down";         is "itch unreachable" "Nothing was uploaded" 1 push; is "  pushes nothing" "no pushes" 0 log
state 0.1.70 0.1.70; : > "$T/fail_android"; is "android fails after web" "Already uploaded in this run: html5" 1 push
rm "$T/fail_android";                       is "  repeat finishes it" "android: itch now shows 0.1.75" 0 push; is "  without web again" "html5: already 0.1.75" 0 push
state "" ""; : > "$T/blind"; is "hidden upload that can't be read back" "itch doesn't show 0.1.75" 1 push
state 0.1.70 0.1.70; echo '{"latest":"0.1.90"}' > "$T/flip"; is "newer build lands meanwhile" "newer than 0.1.75" 1 push; is "  pushes nothing" "no pushes" 0 log
state 0.1.70 0.1.70; echo 'oops' > "$T/flip"; is "itch stops answering meanwhile" "can't tell" 1 push; is "  pushes nothing" "no pushes" 0 log
echo "apk: x, debug (test build)" > "$T/b/receipt.txt"
state 0.1.70 0.1.70; is "debug APK, page takes clean ones only" "android: left alone" 0 push; is "  leaves android alone" 0.1.70 0 cat "$T/android"; is "  but the web build goes up" "html5 0.1.75" 0 log
state 0.1.70 0.1.70; is "debug APK, page takes any" "android: itch now shows 0.1.75" 0 push no-one-owns-tomorrow
state 0.1.70 0.1.70; is "game that isn't listed" "no complete line in games.txt" 1 push duff-quest; is "  pushes nothing" "no pushes" 0 log

# --- fetch_build.sh. Each case changes one answer on its way in. EDIT is a jq edit for calls whose address contains ON.
for c in gh aapt apksigner unzip; do eval "export REAL_$c=$(command -v $c)"; done
cat > "$T/bin/gh" <<'F'
#!/bin/sh
case "$*" in
  *"/jobs?"*) [ -z "${WAITED:-}" ] && "$REAL_gh" "$@" || "$REAL_gh" "$@" | jq '.jobs[].status = "queued"' ;;
  *"${ON:-nothing}"*) "$REAL_gh" "$@" | jq "$EDIT" ;;
  *) "$REAL_gh" "$@" ;;
esac
F
cat > "$T/bin/aapt" <<'F'
#!/bin/sh
"$REAL_aapt" "$@" | sed "${AAPT:-}"
F
cat > "$T/bin/apksigner" <<'F'
#!/bin/sh
"$REAL_apksigner" "$@" | sed "${SIGN:-}"
exit "${SIGNRC:-0}"
F
cat > "$T/bin/unzip" <<'F'
#!/bin/sh
"$REAL_unzip" "$@"
for d; do :; done # the folder, when it unpacks the web files
[ -z "${LOSE:-}" ] || [ ! -d "$d" ] || rm "$d/$LOSE"
[ -z "${CUT:-}" ] || [ ! -d "$d" ] || echo x > "$d/$CUT"
F
rm "$T/bin/curl" "$T/bin/butler"; chmod +x "$T"/bin/*
k=0; fetch() { k=$((k + 1)); rm -rf "$T/out"; env PATH="$T/bin:$PATH" "$@" "$here/fetch_build.sh" pirate-rpg "$T/out"; }
asset() { echo "(.assets[] | select(.name == \"$1\") | .$2) = \"$3\""; }
is "real release" "receipt: " 0 fetch A=1
is "web zip left from an older build" "pirate-rpg_web.zip was not published by build" 1 fetch ON=releases/tags/dev EDIT="$(asset pirate-rpg_web.zip updated_at 2026-12-31T20:00:00Z)"
is "APK from a newer build" "pirate-rpg.apk was not published by build" 1 fetch ON=releases/tags/dev EDIT="$(asset pirate-rpg.apk updated_at 2037-01-01T00:00:00Z)"
is "changed file" "doesn't match its digest" 1 fetch ON=releases/tags/dev EDIT="$(asset pirate-rpg.apk digest sha256:0)"
is "no green build" "no green main build" 1 fetch ON=runs?head_sha EDIT='.workflow_runs = []'
is "another build number" "no green main build" 1 fetch ON=runs?head_sha EDIT='.workflow_runs[].run_number = 1'
# Listing the newest finished build a second time under another number makes its own jobs look like another build's.
other='.workflow_runs += [[.workflow_runs[] | select(.conclusion == "success")][0] | .run_number = 1]'
is "another build at the same time" "ran at the same time" 1 fetch ON=runs?branch EDIT="$other"
is "a build that only waited its turn" "receipt: " 0 fetch ON=runs?branch EDIT="$other" WAITED=1
is "file uploaded by hand" "uploaded by someone, not by a build" 1 fetch ON=releases/tags/dev EDIT="$(asset pirate-rpg_web.zip uploader.login someone)"
is "signature fails but prints its key" "signature doesn't verify" 1 fetch SIGNRC=1
is "app id that only looks alike" "the APK is not com.duffpowell.piraterpg" 1 fetch AAPT='s/com.duffpowell/comXduffpowell/'
is "another app" "the APK is not com.duffpowell.piraterpg" 1 fetch AAPT='s/com.duffpowell.piraterpg/com.other.app/'
is "another APK version" "the APK is not com.duffpowell.piraterpg" 1 fetch AAPT="s/versionCode='[0-9]*'/versionCode='1'/"
is "another signing key" "signed with another key" 1 fetch SIGN="s/SHA-256 digest: .*/SHA-256 digest: 00/"
is "a second signer" "signed with another key" 1 fetch SIGN="\$ a Signer #2 certificate SHA-256 digest: 00"
for f in index.pck index.wasm index.js; do is "web build without $f" "web build's $f is missing" 1 fetch LOSE=$f; done
is "web build without its page" "index.html is missing" 1 fetch LOSE=index.html
is "web build cut short" "index.pck is missing or not" 1 fetch CUT=index.pck
[ "$fails" = 0 ] || { echo "$fails ITCH TESTS FAILED"; exit 1; }
echo "ITCH TESTS PASS"
