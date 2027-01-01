#!/bin/sh
# Downloads a game's newest public build and prints a receipt that names exactly those files. Uploads nothing.
# The APK comes from its repo's dev release. Web files come from the repo's gh-pages branch, or from a web zip on the
# same release for a repo without one. Every file must have been published by the one green main build that
# version.json names, so a file left over from an older build stops it.
# Usage: tools/fetch_build.sh <page in games.txt> <new output folder>      Needs gh (GH_TOKEN), git, jq, aapt, apksigner.
set -eu
stop() { echo "STOP: $*"; exit 1; }
studio=f46723eedc1833de9f170584e254547ce15e37c171559317454d3b55d9497a27 # the signing key every game shares, except Lethemoor
here=$(dirname "$0")
repo=$("$here/game.sh" "$1" repo) package=$("$here/game.sh" "$1" app) webzip=$("$here/game.sh" "$1" web) key=$studio
[ "$webzip" != gh-pages ] || webzip=
[ "$repo" != lethemoor ] || key=de71980e26b27b9a29c4857f92ebc4469d20bd544394d4b5fa7732fe9cdbe1ff
api=repos/duffpowell-commits/$repo
out=$2
[ ! -e "$out" ] || stop "$out already exists"
mkdir -p "$out/android"

# One look at the release, then everything is checked against it.
release=$(gh api "$api/releases/tags/dev")
field() { printf '%s\n' "$release" | jq -er --arg n "$1" --arg f "$2" '.assets[] | select(.name == $n) | .[$f] | tostring'; }
get() { # asset name, file: download it and check it against the digest GitHub recorded
  gh api -H "Accept: application/octet-stream" "$api/releases/assets/$(field "$1" id)" > "$2" || stop "$1 was replaced during the download. Try again in a few minutes."
  [ "sha256:$(sha256sum "$2" | cut -d' ' -f1)" = "$(field "$1" digest)" ] || stop "$1 doesn't match its digest."
}
get version.json "$out/version.json"
code=$(jq -er .code "$out/version.json")
source=$(gh api "$api/commits/$(jq -er .sha "$out/version.json")" --jq .sha)

# The build that made it: a green run of build.yml on main, for that commit and that build number.
run=$(gh api "$api/actions/workflows/build.yml/runs?head_sha=$source&branch=main&event=push&status=success" |
  jq -c --argjson n "$code" '[.workflow_runs[] | select(.run_number == $n)][0] // empty')
[ -n "$run" ] || stop "no green main build $code for $source. It may still be running, so try again in a few minutes."
from=$(printf "%s\n" "$run" | jq -r .run_started_at) to=$(printf "%s\n" "$run" | jq -r .updated_at)
during() { # what, time (UTC, like GitHub writes it): stops unless build $code published it
  ok=$(jq -n --arg t "$2" --arg a "$from" --arg b "$to" '$t >= $a and $t <= $b')
  [ "$ok" = true ] || stop "$1 was not published by build $code (it is from $2, the build ran $from to $to)."
}
# If another main build ran at the same time, the time of a file can't say which of the two made it. A build that was only
# waiting its turn made nothing, and GitHub counts its start from when it began to wait, so look at when its jobs really ran.
for id in $(gh api "$api/actions/workflows/build.yml/runs?branch=main&per_page=50" |
  jq --arg a "$from" --arg b "$to" --argjson n "$code" '.workflow_runs[] | select(.run_number != $n and .run_started_at <= $b and .updated_at >= $a) | .id'); do
  busy=$(gh api "$api/actions/runs/$id/jobs?per_page=100" |
    jq --arg a "$from" --arg b "$to" '[.jobs[] | select(.status == "in_progress" or .status == "completed") | select(.conclusion != "skipped") | select(.started_at <= $b and (.completed_at // "9999") >= $a)] | length')
  [ "$busy" = 0 ] || stop "another main build ran at the same time as build $code, so its files can't be told apart."
done
for f in version.json "$repo.apk" $webzip; do
  during "$f" "$(field "$f" updated_at)"
  by=$(printf '%s\n' "$release" | jq -r --arg n "$f" '.assets[] | select(.name == $n) | .uploader.login')
  [ "$by" = "github-actions[bot]" ] || stop "$f was uploaded by $by, not by a build."
done

apk="$out/android/$1-$code.apk"
get "$repo.apk" "$apk"
info=$(aapt dump badging "$apk" 2>/dev/null) || true # it gives up on one odd attribute after printing the package line
case "$info" in "package: name='$package' versionCode='$code' "*) ;; *) stop "the APK is not $package build $code: $(echo "$info" | head -1)" ;; esac
certs=$(apksigner verify --print-certs "$apk" 2>/dev/null) || stop "the APK's signature doesn't verify"
# Newer apksigner versions word these lines differently and repeat the key per signature scheme. Two different keys give two lines, which never match.
signer=$(echo "$certs" | sed -n 's/^.*certificate SHA-256 digest: //p' | sort -u)
[ "$signer" = "$key" ] || stop "the APK is signed with another key: ${signer:-none in: $(echo "$certs" | head -3)}"
manifest=$(aapt dump xmltree "$apk" AndroidManifest.xml)
case "$manifest" in
  *"E: application"*) ;;
  *) stop "can't read the APK's manifest" ;;
esac
if echo "$manifest" | grep 'android:debuggable' | grep -qv '(type 0x12)0x0$'; then flavor="debug (test build)"; else flavor=release; fi

if [ -n "$webzip" ]; then
  get "$webzip" "$out/$webzip"
  unzip -q "$out/$webzip" -d "$out/web"
  webfrom="$webzip $(sha256sum "$out/$webzip" | cut -d' ' -f1)"
else
  git clone -q --depth 1 --branch gh-pages "https://github.com/duffpowell-commits/$repo" "$out/web"
  web=$(git -C "$out/web" log -1 --format=%s | grep -oiE 'web build [0-9a-f]{7}' | cut -d' ' -f3)
  [ "$web" = "$(echo "$source" | cut -c1-7)" ] || stop "the web build is from ${web:-nowhere} but the APK is from $source. A build may still be running, so try again in a few minutes."
  during "the web build" "$(TZ=UTC0 git -C "$out/web" log -1 --date=format-local:%Y-%m-%dT%H:%M:%SZ --format=%cd)"
  webfrom="gh-pages commit $(git -C "$out/web" rev-parse HEAD)"
  rm -rf "$out/web/.git" "$out/web/.nojekyll"
fi
# The page lists the game files it loads, with their sizes. All of them have to be there, whole.
sizes=$(grep -oE '"fileSizes":\{[^}]*\}' "$out/web/index.html" 2>/dev/null) || stop "the web build's index.html is missing or isn't a Godot page"
echo "${sizes#*:}" | jq -e 'any(keys[]; endswith(".pck")) and any(keys[]; endswith(".wasm"))' > /dev/null || stop "the web page doesn't list a .pck and a .wasm"
echo "${sizes#*:}" | jq -r 'to_entries[] | "\(.value) \(.key)"' > "$out/sizes"
while read -r size name; do
  [ "$(stat -c %s "$out/web/$name" 2>/dev/null)" = "$size" ] || stop "the web build's $name is missing or not $size bytes"
  [ -s "$out/web/${name%.*}.js" ] || stop "the web build's ${name%.*}.js is missing"
done < "$out/sizes"

echo "0.1.$code" > "$out/version"
{
  echo "game: $1"
  echo "build: $code"
  echo "source: $repo $source"
  echo "made by: $(printf "%s\n" "$run" | jq -r .html_url)"
  echo "web from: $webfrom"
  echo "web digest: $(cd "$out/web" && find . -type f | LC_ALL=C sort | xargs sha256sum | sha256sum | cut -d' ' -f1)"
  echo "apk: $package, $flavor"
  echo "apk digest: $(sha256sum "$apk" | cut -d' ' -f1)"
} > "$out/receipt.txt"
echo "receipt: $(sha256sum "$out/receipt.txt" | cut -d' ' -f1)" | tee "$out/receipt.id"
cat "$out/receipt.txt"
