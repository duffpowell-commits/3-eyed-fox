#!/bin/sh
# Tests for push_itch.sh with a fake itch: nothing leaves this machine. Usage: tools/test_itch.sh      Last line: ITCH TESTS PASS
set -eu
here=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d); export T
mkdir "$T/bin" "$T/b" "$T/b/web" "$T/b/android"; echo web > "$T/b/web/index.html"; echo apk > "$T/b/android/a.apk"; echo 0.1.75 > "$T/b/version"; echo "apk: x, release" > "$T/b/receipt.txt"
fails=0
is() { # name, text that must be in the output, expected exit, command...
  name=$1 want=$2 code=$3; shift 3
  rc=0; out=$("$@" 2>&1) || rc=$?
  if [ "$rc" = "$code" ] && printf '%s' "$out" | grep -qF "$want"; then echo "ok   $name"; else echo "FAIL $name (exit $rc): $out"; fails=$((fails + 1)); fi
}

# $T/<channel> is the version fake itch has; $T/log is what was pushed.
cat > "$T/bin/curl" <<'F'
#!/bin/sh
set -eu
while [ "$#" -gt 1 ]; do
  case "$1" in
    -o) out=$2; shift 2 ;;
    -w) [ "$2" = '%{http_code}' ] || exit 2; shift 2 ;;
    --retry) shift 2 ;;
    -sS) shift ;;
    *) exit 2 ;; # in particular, -f would mask the missing-channel response
  esac
done
c=${1##*channel_name=}
[ ! -e "$T/down" ] || exit 7
echo >> "$T/asked"
if [ -e "$T/curl_$c" ]; then
  cat "$T/curl_$c" > "$out"
  printf %s "${HTTP_CODE:-200}"
  exit "${CURL_RC:-0}"
elif [ -e "$T/flip" ] && [ "$(wc -l < "$T/asked")" -gt 2 ]; then
  cat "$T/flip" > "$out"
  printf 200
elif [ -e "$T/$c" ]; then
  printf '{"latest":"%s"}\n' "$(cat "$T/$c")" > "$out"
  printf 200
else
  echo '{"errors":["invalid channel"]}' > "$out"
  printf 404
fi
F
cat > "$T/bin/butler" <<'F'
#!/bin/sh
if [ "$1" = fetch ]; then cp -r "$T/held_${2##*:}" "$3"; [ ! -e "$T/rot" ] || echo x > "$3/rot"; exit; fi
if [ "$1" = status ]; then
  [ "$3" = --json ] || exit 2
  c=${2##*:}; f="$T/hidden_$c"
  if [ -e "$T/status_$c" ]; then cat "$T/status_$c"; [ ! -e "$T/error" ]; exit; fi
  channels='[]'
  if [ -e "$f" ] && [ ! -e "$T/blind" ]; then
    channels=$(printf '[{"name":"%s","head":{"state":"completed","userVersion":"%s"}}]' "$c" "$(cat "$f")")
  fi
  printf '{"type":"result","value":{"target":"%s","channels":%s}}\n' "${2%:*}" "$channels"
  exit
fi
c=${3##*:}
[ ! -e "$T/fail_$c" ] || exit 1
echo "$c $5 ${6:-}" >> "$T/log"; rm -rf "$T/held_$c"; cp -r "$2" "$T/held_$c"
if [ -n "${6:-}" ]; then echo "$5" > "$T/hidden_$c"; else echo "$5" > "$T/$c"; fi
F
chmod +x "$T/bin/curl" "$T/bin/butler"
push() { PATH="$T/bin:$PATH" WAIT=0 TRIES=2 "$here/push_itch.sh" "${1:-pirate-rpg}" "$T/b"; }
state() { rm -f "$T/html5" "$T/android" "$T/log" "$T/down" "$T"/fail_* "$T/asked" "$T/flip" "$T/blind" "$T/rot" "$T"/hidden_* "$T"/status_* "$T"/curl_* "$T/error"; rm -rf "$T"/held_*; cp -r "$T/b/web" "$T/held_html5"; cp -r "$T/b/android" "$T/held_android"; [ -z "$1" ] || echo "$1" > "$T/html5"; [ -z "$2" ] || echo "$2" > "$T/android"; }
log() { [ -e "$T/log" ] && cat "$T/log" || echo "no pushes"; }
missing='{"errors":["invalid channel"]}'
version='{"latest":"0.1.70"}'
reject_lookup() {
  state 0.1.70 ""
  echo "$2" > "$T/curl_android"
  is "reject HTTP $1, transport $3, body $2" "can't tell" 1 env PATH="$T/bin:$PATH" \
    HTTP_CODE="$1" CURL_RC="$3" "$here/push_itch.sh" pirate-rpg "$T/b"
  is "  neither channel pushed" "no pushes" 0 log
}
reject_lookup 404 "$missing" 7
reject_lookup 200 "$version" 7
reject_lookup 404 "$version" 0
reject_lookup 200 "$missing" 0
reject_lookup 404 '{"errors":["not found"]}' 0
reject_lookup 404 '{"errors":["invalid channel"],"extra":1}' 0
reject_lookup 404 '{"errors":["invalid channel","other"]}' 0
for code in 000 302 403 500; do
  reject_lookup "$code" "$version" 0
  reject_lookup "$code" "$missing" 0
done
for reply in '{"latest":"none"}' '{"errors":["invalid channel"],"latest":"0.1.70"}' '{"latest":"0.1.70"} {}' '{"latest":null}' '{"latest":"0.1.70x"}'; do
  state 0.1.70 ""; echo "$reply" > "$T/curl_android"
  is "invalid public channel reply" "can't tell" 1 push
  is "  no mutation" "no pushes" 0 log
done
state "" 0.1.75; echo 0.1.75 > "$T/hidden_html5"
is "completed hidden head with pending absent" "WAITING" 3 push
is "  no replacement" "no pushes" 0 log
for pending in 'null' '{"state":"processing","userVersion":"0.1.99"}'; do
  state 0.1.70 ""
  printf '{"type":"result","value":{"target":"3-eyedfox/pirate-rpg","channels":[{"name":"android","head":{"state":"completed","userVersion":"0.1.70"},"pending":%s}]}}\n' "$pending" > "$T/status_android"
  is "unexpected pending value $pending" "cannot verify hidden android" 1 push
  is "  neither channel updated" "no pushes" 0 log
done
empty='{"type":"result","value":{"target":"3-eyedfox/pirate-rpg","channels":[]}}'
for data in '' 'oops 0.1.70' '{}' '{"type":"error"}' '{"type":"result","value":{"target":"wrong","channels":[]}}' \
    '{"type":"result","value":{"target":"3-eyedfox/pirate-rpg"}}' '{"type":"result","value":{"target":"3-eyedfox/pirate-rpg","channels":[{"name":"android","pending":{}}]}}'; do
  state 0.1.70 ""; echo "$data" > "$T/status_android"
  is "unknown status stops preflight" "cannot verify hidden android" 1 push
  is "  web untouched" "no pushes" 0 log
done
state 0.1.70 ""; echo "$empty" > "$T/status_android"; : > "$T/error"
is "nonzero status even with empty result" "cannot verify hidden android" 1 push
is "  web untouched" "no pushes" 0 log
state "" ""; echo 0.1.71junk > "$T/hidden_html5"
is "malformed hidden version" "cannot verify hidden html5" 1 push
is "  no mutation" "no pushes" 0 log
state "" "";           is "404 invalid channel allows first hidden upload" "WAITING: still hidden on itch: html5 android" 3 push; is "  and passes --hidden" "html5 0.1.75 --hidden" 0 log
rm "$T/log";           is "  a repeat still waits" "WAITING" 3 push; is "  and pushes nothing" "no pushes" 0 log
echo 0.1.80 > "$T/hidden_html5"; is "  a newer hidden build is never replaced by an older one" "a newer html5 build, 0.1.80, waits hidden" 1 push; is "  no downgrade" "no pushes" 0 log; echo 0.1.75 > "$T/hidden_html5"
echo 0.1.75 | tee "$T/html5" > "$T/android"; is "  until it is shown" "android: already 0.1.75" 0 push
state "" 0.1.70;       is "one channel new, one known" "WAITING: still hidden on itch: html5." 3 push; is "  the known one is updated" 0.1.75 0 cat "$T/android"
state "" 0.1.70;       is "  and says which is which" "result html5: hidden" 3 push
state 0.1.70 0.1.70;   is "update is read back" "android: itch has 0.1.75, every file matches" 0 push
state 0.1.70 0.1.70;   is "web goes up too" "html5: itch has 0.1.75, every file matches" 0 push
state 0.1.75 0.1.75;   is "same build is a no-op" "already 0.1.75" 0 push; is "  pushes nothing" "no pushes" 0 log
state 0.1.75 0.1.75; echo x > "$T/held_html5/other"; is "same version, other files" "files aren't this build's" 1 push; is "  pushes nothing" "no pushes" 0 log
state 0.1.70 0.1.70; : > "$T/rot"; is "upload that comes back wrong" "files aren't this build's" 1 push
state 0.1.80 0.1.70;   is "older build is refused" "newer than 0.1.75" 1 push; is "  pushes nothing" "no pushes" 0 log
state 0.1.70 0.1.80;   is "refused if only android is newer" "newer than 0.1.75" 1 push; is "  before web is touched" "no pushes" 0 log
state 0.1.70 0.1.70; : > "$T/down";         is "itch unreachable" "Nothing was uploaded" 1 push; is "  pushes nothing" "no pushes" 0 log
state 0.1.70 0.1.70; : > "$T/fail_android"; is "android fails after web" "Already uploaded in this run: html5" 1 push
rm "$T/fail_android";                       is "  repeat finishes it" "android: itch has 0.1.75, every file matches" 0 push; is "  without web again" "html5: already 0.1.75" 0 push
state 0.1.70 0.1.70; : > "$T/fail_html5"; is "failed push leaves state uncertain" "Live state is unverified" 1 push
state "" ""; : > "$T/blind"; is "hidden upload that can't be read back" "itch doesn't show 0.1.75" 1 push
state 0.1.70 0.1.70; echo '{"latest":"0.1.90"}' > "$T/flip"; is "newer build lands meanwhile" "newer than 0.1.75" 1 push; is "  pushes nothing" "no pushes" 0 log
state 0.1.70 0.1.70; echo 'oops' > "$T/flip"; is "itch stops answering meanwhile" "can't tell" 1 push; is "  pushes nothing" "no pushes" 0 log
echo "apk: x, debug (test build)" > "$T/b/receipt.txt"
state 0.1.70 0.1.70; is "debug APK, page takes clean ones only" "android: left alone" 0 push; is "  leaves android alone" 0.1.70 0 cat "$T/android"; is "  but the web build goes up" "html5 0.1.75" 0 log
state 0.1.70 0.1.70; is "  and says which is which" "result android: left alone" 0 push
state 0.1.70 0.1.70; is "debug APK, page takes any" "android: itch has 0.1.75, every file matches" 0 push lethemoor
state 0.1.70 0.1.70; is "game that isn't listed" "no complete line in games.txt" 1 push duff-quest; is "  pushes nothing" "no pushes" 0 log

[ "$fails" = 0 ] || { echo "$fails ITCH TESTS FAILED"; exit 1; }
echo "ITCH TESTS PASS"
