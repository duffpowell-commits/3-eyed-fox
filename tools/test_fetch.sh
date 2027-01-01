#!/bin/sh
# Tests for fetch_build.sh and find_new.sh: a real finished build of Lethemoor, with one thing made wrong at a time.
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
run=51701647326 # Lethemoor's build 280, from Dec 25, 2026. Its files are kept until Mar 25, 2027: then put a newer run and build here.
fetch() { rm -rf "$T/out"; env PATH="$T/bin:$PATH" "$@" "$here/fetch_build.sh" lethemoor "${RUN:-$run}" "$T/out"; }
is "real build" "build: 280" 0 fetch A=1
is "  names its source" "source: lethemoor c263839" 0 cat "$T/out/receipt.txt"
is "a game that isn't listed" "no complete line in games.txt" 1 "$here/fetch_build.sh" duff-quest $run "$T/no"
is "a run id that isn't a number" "has to be a number" 1 "$here/fetch_build.sh" lethemoor 1/../2 "$T/no"
on="ON=actions/runs/$run"
is "a red build" "didn't finish green" 1 fetch "$on" EDIT='if .conclusion then .conclusion = "failure" else . end'
is "a build that is still going" "didn't finish green" 1 fetch "$on" EDIT='if .status then .status = "in_progress" else . end'
is "a pull request's build" "isn't a push to main" 1 fetch "$on" EDIT='if .event then .event = "pull_request" else . end'
is "another branch's build" "isn't a push to main" 1 fetch "$on" EDIT='if .head_branch then .head_branch = "x" else . end'
is "a fork's build" "isn't a push to main" 1 fetch "$on" EDIT='if .head_repository then .head_repository.full_name = "x/y" else . end'
is "another workflow" "isn't its build" 1 fetch "$on" EDIT='if .path then .path = ".github/workflows/other.yml" else . end'
is "a commit that left main" "isn't on lethemoor's main" 1 fetch ON=/compare/ EDIT='.status = "diverged"'
is "no web files" "doesn't have one lethemoor-web artifact" 1 fetch ON=/artifacts EDIT='.artifacts |= map(select(.name != "lethemoor-web"))'
is "files that expired" "doesn't have one lethemoor-web artifact" 1 fetch ON=/artifacts EDIT='.artifacts[].expired = true'
is "a changed download" "doesn't match the digest" 1 fetch SPOIL=1
is "signature fails but prints its key" "signature doesn't verify" 1 fetch SIGNRC=1
is "app id that only looks alike" "the APK is not com.duffpowell.lethemoor" 1 fetch AAPT='s/com.duffpowell/comXduffpowell/'
is "another APK version" "the APK is not com.duffpowell.lethemoor" 1 fetch AAPT="s/versionCode='[0-9]*'/versionCode='1'/"
is "another signing key" "signed with another key" 1 fetch SIGN="s/SHA-256 digest: .*/SHA-256 digest: 00/"
is "a second signer" "signed with another key" 1 fetch SIGN="\$ a Signer #2 certificate SHA-256 digest: 00"
for f in lethemoor-c263839.pck lethemoor-c263839.wasm lethemoor-c263839.js; do is "web build without $f" "web build's $f is missing" 1 fetch LOSE=$f; done
is "web build without its page" "index.html is missing" 1 fetch LOSE=index.html
is "web build cut short" "lethemoor-c263839.pck is missing or not" 1 fetch CUT=lethemoor-c263839.pck

# --- find_new.sh. A real done-... artifact doesn't exist for a made-up repo name's answer, so it is edited in.
GITHUB_REPOSITORY=duffpowell-commits/3-eyed-fox; export GITHUB_REPOSITORY
find() { env PATH="$T/bin:$PATH" "$@" "$here/find_new.sh" lethemoor; }
is "a build that isn't up" '"page":"lethemoor"' 0 find ON=name=done- EDIT='.artifacts = []'
is "a build that is up" '[]' 0 find ON=name=done- EDIT='.artifacts = [{"expired":false,"workflow_run":{"head_branch":"main"}}]'
is "a pull request can't say it is up" '"page":"lethemoor"' 0 find ON=name=done- EDIT='.artifacts = [{"expired":false,"workflow_run":{"head_branch":"x"}}]'
is "a game without a green build" "has no green main build" 1 find ON=build.yml/runs EDIT='.workflow_runs = []'
is "a game that isn't listed" "no complete line in games.txt" 1 "$here/find_new.sh" duff-quest
[ "$fails" = 0 ] || { echo "$fails FETCH TESTS FAILED"; exit 1; }
echo "FETCH TESTS PASS"
