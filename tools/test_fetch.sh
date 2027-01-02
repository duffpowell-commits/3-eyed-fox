#!/bin/sh
# Tests for fetch_build.sh: a real finished build of The Devil You Owe, with one thing made wrong at a time.
# Pass --offline to use synthetic fixtures without GitHub or the Android SDK.
# The default run only reads from GitHub. Usage: tools/test_fetch.sh      Needs what fetch_build.sh needs. Last line: FETCH TESTS PASS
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
# --offline exercises the same downloader and validation logic with tiny
# synthetic ZIPs and tool output. CI's default still verifies the real APKs.
fixture="real build"
if [ "${1:-}" = --offline ]; then
  fixture="offline fixture"
  FIXTURE_REPO=$("$here/game.sh" the-devil-you-owe github)
  export FIXTURE_REPO
  mkdir "$T/fake"
  (
    cd "$T/fake"
    echo player > hunter.apk
    echo dev > hunter-dev.apk
    zip -q apk.zip hunter.apk hunter-dev.apk
    echo '{"fileSizes":{"index.pck":5,"index.wasm":5}}' > index.html
    for ext in js wasm pck; do echo data > "index.$ext"; done
    zip -q web.zip index.*
  )
  cat > "$T/fake/gh" <<'F'
#!/bin/sh
cd "$T/fake" || exit 1
case "$2" in
  */compare/*) if [ "${3:-}" = --jq ]; then echo identical; else echo '{"status":"identical"}'; fi ;;
  */artifacts\?*) printf '{"artifacts":[{"id":1,"name":"web","digest":"sha256:%s"},{"id":2,"name":"apk","digest":"sha256:%s"}]}\n' \
    "$(sha256sum web.zip | cut -d' ' -f1)" "$(sha256sum apk.zip | cut -d' ' -f1)" ;;
  */1/zip) cat web.zip ;;
  */2/zip) cat apk.zip ;;
  */runs/53167064378) echo '{"path":".github/workflows/build.yml","status":"completed","event":"push","head_branch":"main","head_repository":{"full_name":"'"$FIXTURE_REPO"'"},"repository":{"full_name":"'"$FIXTURE_REPO"'"},"conclusion":"success","run_number":224,"head_sha":"3077abf889dabe0270489c921c86af43fbfda0b6","html_url":"fixture"}' ;;
  *) exit 2 ;;
esac
F
  cat > "$T/fake/aapt" <<'F'
#!/bin/sh
case "$2" in
  badging) echo "package: name='com.duffpowell.hunter' versionCode='224' versionName='0.1.224'" ;;
  xmltree) echo "E: application"; if grep -qx dev "$3"; then echo "A: android:debuggable=(type 0x12)0xffffffff"; fi ;;
esac
F
  cat > "$T/fake/apksigner" <<'F'
#!/bin/sh
echo 'Signer #1 certificate SHA-256 digest: f46723eedc1833de9f170584e254547ce15e37c171559317454d3b55d9497a27'
F
  chmod +x "$T"/fake/gh "$T"/fake/aapt "$T"/fake/apksigner
  export PATH="$T/fake:$PATH"
fi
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
case "$d" in
  */android)
    case "${APK_CASE:-}" in
      only-dev) rm "$d/hunter.apk" ;;
      renamed) mv "$d/hunter-dev.apk" "$d/hunter.apk" ;;
    esac
    exit ;;
  */web) ;;
  *) exit ;;
esac
[ -z "${LOSE:-}" ] || rm "$d/$LOSE"
[ -z "${CUT:-}" ] || echo x > "$d/$CUT"
F
chmod +x "$T"/bin/*
run=53167064378 # Hunter 224, Jan 1, 2027. Contains hunter.apk and hunter-dev.apk.
fetch() { rm -rf "$T/out"; env PATH="$T/bin:$PATH" "$@" "$here/fetch_build.sh" the-devil-you-owe "${RUN:-$run}" "$T/out"; }
is "$fixture" "build: 224" 0 fetch A=1
is "  names its source" "source: hunter 3077abf" 0 cat "$T/out/receipt.txt"
is "only player exported from dual APK artifact" "the-devil-you-owe-224.apk" 0 ls "$T/out/android"
is "no dev sibling escapes" "only player" 0 sh -c '[ "$(find "$T/out/android" -type f | wc -l)" = 1 ] && echo "only player"'
is "only dev present" "no regular hunter.apk" 1 fetch APK_CASE=only-dev
is "dev renamed to player" "debug build in the player slot" 1 fetch APK_CASE=renamed
is "a game that isn't listed" "no complete line in games.txt" 1 "$here/fetch_build.sh" duff-quest $run "$T/no"
is "a run id that isn't a number" "has to be a number" 1 "$here/fetch_build.sh" the-devil-you-owe 1/../2 "$T/no"
on="ON=actions/runs/$run"
is "a red build" "didn't finish green" 1 fetch "$on" EDIT='if .conclusion then .conclusion = "failure" else . end'
is "a build that is still going" "didn't finish green" 1 fetch "$on" EDIT='if .status then .status = "in_progress" else . end'
is "a pull request's build" "isn't a push to main" 1 fetch "$on" EDIT='if .event then .event = "pull_request" else . end'
is "another branch's build" "isn't a push to main" 1 fetch "$on" EDIT='if .head_branch then .head_branch = "x" else . end'
is "a fork's build" "isn't a push to main" 1 fetch "$on" EDIT='if .head_repository then .head_repository.full_name = "x/y" else . end'
is "wrong owner even when both repositories agree" "does not belong to the configured repository" 1 fetch "$on" EDIT='if .head_repository then (.head_repository.full_name, .repository.full_name) = "other/hunter" else . end'
is "another workflow" "isn't its build" 1 fetch "$on" EDIT='if .path then .path = ".github/workflows/other.yml" else . end'
is "a commit that left main" "isn't on hunter's main" 1 fetch ON=/compare/ EDIT='.status = "diverged"'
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
