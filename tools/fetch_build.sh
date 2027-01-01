#!/bin/sh
# Downloads a game's newest public build and prints a receipt that names exactly those files.
# The APK comes from its repo's dev release. Web files come from the repo's gh-pages branch, or from a web zip on the
# same release for a repo without one. Stops if they aren't one build.
# Usage: tools/fetch_build.sh <itch page name> <new output folder>      Needs gh (GH_TOKEN), git and jq.
set -eu
webzip=
case "$1" in
  the-devil-you-owe) repo=hunter ;;
  no-one-owns-tomorrow) repo=chaosisthemotheroforder ;;
  lethemoor) repo=lethemoor ;;
  pirate-rpg) repo=pirate-rpg; webzip=pirate-rpg_web.zip ;; # Salt & Articles
  *) echo "STOP: no build source for $1"; exit 1 ;;
esac
api=repos/duffpowell-commits/$repo
out=$2
[ ! -e "$out" ] || { echo "STOP: $out already exists"; exit 1; }
mkdir -p "$out/android"

# One look at the release, then everything is checked against it. The game repos upload version.json last, so a file
# newer than version.json means an upload is still going on.
release=$(gh api "$api/releases/tags/dev")
field() { echo "$release" | jq -er --arg n "$1" --arg f "$2" '.assets[] | select(.name == $n) | .[$f] | tostring'; }
get() { # asset name, file: download it and check it against the digest GitHub recorded
  gh api -H "Accept: application/octet-stream" "$api/releases/assets/$(field "$1" id)" > "$2" || { echo "STOP: $1 was replaced during the download. Try again in a few minutes."; exit 1; }
  [ "sha256:$(sha256sum "$2" | cut -d' ' -f1)" = "$(field "$1" digest)" ] || { echo "STOP: $1 doesn't match its digest."; exit 1; }
}
for f in "$repo.apk" $webzip; do
  late=$(jq -n --arg a "$(field "$f" updated_at)" --arg v "$(field version.json updated_at)" '$a > $v')
  [ "$late" = false ] || { echo "STOP: $f is newer than version.json, so a release is still uploading. Try again in a few minutes."; exit 1; }
done
get version.json "$out/version.json"
code=$(jq -er .code "$out/version.json")
short=$(jq -er '.sha[0:7]' "$out/version.json")
apk="$out/android/$1-$code.apk"
get "$repo.apk" "$apk"
unzip -tqq "$apk"

if [ -n "$webzip" ]; then
  get "$webzip" "$out/$webzip"
  unzip -q "$out/$webzip" -d "$out/web"
  webfrom="$webzip $(sha256sum "$out/$webzip" | cut -d' ' -f1)"
else
  git clone -q --depth 1 --branch gh-pages "https://github.com/duffpowell-commits/$repo" "$out/web"
  webcommit=$(git -C "$out/web" rev-parse HEAD)
  web=$(git -C "$out/web" log -1 --format=%s | grep -oiE 'web build [0-9a-f]{7}' | cut -d' ' -f3)
  [ "$web" = "$short" ] || { echo "STOP: the web build is from ${web:-nowhere} but the APK is from $short. A build may still be running, so try again in a few minutes."; exit 1; }
  rm -rf "$out/web/.git" "$out/web/.nojekyll"
  webfrom="commit $webcommit"
fi
test -s "$out/web/index.html"

echo "0.1.$code" > "$out/version"
{
  echo "game: $1"
  echo "build: $code"
  echo "source: $repo $(gh api "$api/commits/$short" --jq .sha)"
  echo "web from: $webfrom"
  echo "web digest: $(cd "$out/web" && find . -type f | LC_ALL=C sort | xargs sha256sum | sha256sum | cut -d' ' -f1)"
  echo "apk digest: $(sha256sum "$apk" | cut -d' ' -f1)"
} > "$out/receipt.txt"
echo "receipt: $(sha256sum "$out/receipt.txt" | cut -c1-16)" | tee "$out/receipt.id"
cat "$out/receipt.txt"
