#!/bin/sh
# Tests for fetch_build.sh: a real finished build of The Devil You Owe, with one thing made wrong at a time.
# It only reads from GitHub. Usage: tools/test_fetch.sh      Needs what fetch_build.sh needs. Last line: FETCH TESTS PASS
set -eu
here=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d); export T
mkdir "$T/bin" "$T/kept"
fails=0
is() { # name, text that must be in the output, expected exit, command...
  name=$1 want=$2 code=$3; shift 3
  rc=0; out=$("$@" 2>&1) || rc=$?
  if [ "$rc" = "$code" ] && printf '%s' "$out" | grep -qF -- "$want"; then echo "ok   $name"; else echo "FAIL $name (exit $rc): $out"; fails=$((fails + 1)); fi
}
for c in gh aapt apksigner unzip; do eval "export REAL_$c=$(command -v $c)"; done
# Each case changes one answer on its way in: EDIT is a jq edit for calls whose address contains ON. Downloads are kept and reused.
cat > "$T/bin/gh" <<'F'
#!/bin/sh
case "$2" in
  */zip) k="$T/kept/$(echo "$2" | tr / _)"; [ -e "$k" ] || "$REAL_gh" "$@" > "$k"; [ -z "${SPOIL:-}" ] || { cat "$k"; echo x; exit; }; exec cat "$k" ;;
  *"${ON:-nothing}"*)
    url=$2; shift 2; f=.; [ "${1:-}" != --jq ] || f=$2
    "$REAL_gh" api "$url" | jq -r "($EDIT) | $f" ;;
  *) exec "$REAL_gh" "$@" ;;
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
for d; do :; done # the folder
case "$d" in */web) ;; *) exit ;; esac
[ -z "${LOSE:-}" ] || rm "$d/$LOSE"
[ -z "${CUT:-}" ] || echo x > "$d/$CUT"
F
chmod +x "$T"/bin/*
run=53016268589 # The Devil You Owe's build 218, from Dec 31, 2026. Its files are kept until Mar 31, 2027: then put a newer run and build here.
fetch() { rm -rf "$T/out"; env PATH="$T/bin:$PATH" "$@" "$here/fetch_build.sh" the-devil-you-owe "${RUN:-$run}" "$T/out"; }
is "real build" "build: 218" 0 fetch A=1
is "  names its source" "source: hunter 0bfb3ff" 0 cat "$T/out/receipt.txt"
is "a game that isn't listed" "no complete line in games.txt" 1 "$here/fetch_build.sh" duff-quest $run "$T/no"
is "a run id that isn't a number" "has to be a number" 1 "$here/fetch_build.sh" the-devil-you-owe 1/../2 "$T/no"
on="ON=actions/runs/$run"
is "a red build" "didn't finish green" 1 fetch "$on" EDIT='if .conclusion then .conclusion = "failure" else . end'
is "a build that is still going" "didn't finish green" 1 fetch "$on" EDIT='if .status then .status = "in_progress" else . end'
is "a pull request's build" "isn't a push to main" 1 fetch "$on" EDIT='if .event then .event = "pull_request" else . end'
is "another branch's build" "isn't a push to main" 1 fetch "$on" EDIT='if .head_branch then .head_branch = "x" else . end'
is "a fork's build" "isn't a push to main" 1 fetch "$on" EDIT='if .head_repository then .head_repository.full_name = "x/y" else . end'
is "another workflow" "isn't its build" 1 fetch "$on" EDIT='if .path then .path = ".github/workflows/other.yml" else . end'
is "a commit that left main" "isn't on hunter's main" 1 fetch ON=/compare/ EDIT='.status = "diverged"'
is "a build review didn't clear" "has no review verdict" 1 fetch ON=/reviews EDIT='[]'
is "a build pushed straight to main" "isn't the merge of a pull request" 1 fetch ON=/pulls EDIT='if type == "array" and (.[0].merged_at // null) then [] else . end'
is "no web files" "doesn't have one web artifact" 1 fetch ON=/artifacts EDIT='.artifacts |= map(select(.name != "web"))'
is "files that expired" "doesn't have one web artifact" 1 fetch ON=/artifacts EDIT='.artifacts[].expired = true'
is "a changed download" "doesn't match the digest" 1 fetch SPOIL=1
is "signature fails but prints its key" "signature doesn't verify" 1 fetch SIGNRC=1
is "app id that only looks alike" "the APK is not com.duffpowell.hunter" 1 fetch AAPT='s/com.duffpowell/comXduffpowell/'
is "another APK version" "the APK is not com.duffpowell.hunter" 1 fetch AAPT="s/versionCode='[0-9]*'/versionCode='1'/"
is "another signing key" "signed with another key" 1 fetch SIGN="s/SHA-256 digest: .*/SHA-256 digest: 00/"
is "a second signer" "signed with another key" 1 fetch SIGN="\$ a Signer #2 certificate SHA-256 digest: 00"
for f in index.pck index.wasm index.js; do is "web build without $f" "web build's $f is missing" 1 fetch LOSE=$f; done
is "web build without its page" "index.html is missing" 1 fetch LOSE=index.html
is "web build cut short" "index.pck is missing or not" 1 fetch CUT=index.pck

[ "$fails" = 0 ] || { echo "$fails FETCH TESTS FAILED"; exit 1; }
echo "FETCH TESTS PASS"
