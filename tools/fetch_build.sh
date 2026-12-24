#!/bin/sh
# Downloads a game's newest public build: web files from its repo's gh-pages branch, APK from its dev release.
# Stops if the two come from different commits. Usage: tools/fetch_build.sh <itch page name> <empty output folder>
set -eu
case "$1" in
  the-devil-you-owe) repo=hunter ;;
  no-one-owns-tomorrow) repo=chaosisthemotheroforder ;;
  lethemoor) repo=lethemoor ;;
  *) echo "STOP: no build source for $1"; exit 1 ;;
esac
url=https://github.com/duffpowell-commits/$repo
out=$2
[ ! -e "$out" ] || { echo "STOP: $out already exists"; exit 1; }
mkdir -p "$out/android"
git clone -q --depth 1 --branch gh-pages "$url" "$out/web"
web=$(git -C "$out/web" log -1 --format=%s | grep -oiE 'web build [0-9a-f]{7}' | cut -d' ' -f3)
rm -rf "$out/web/.git" "$out/web/.nojekyll"
test -s "$out/web/index.html"
info=$(curl -fsSL --retry 3 "$url/releases/download/dev/version.json")
code=$(echo "$info" | jq -r .code)
apk=$(echo "$info" | jq -r '.sha[0:7]')
[ -n "$web" ] && [ "$web" = "$apk" ] || { echo "STOP: the web build is from $web but the APK is from $apk. A build may still be running, so try again in a few minutes."; exit 1; }
curl -fsSL --retry 3 -o "$out/android/$1-$code.apk" "$url/releases/download/dev/$repo.apk"
unzip -tqq "$out/android/$1-$code.apk"
echo "0.1.$code" > "$out/version"
echo "$1: build $code from $repo $web"
echo "web: $(find "$out/web" -type f | wc -l) files, $(du -sm "$out/web" | cut -f1) MB"
echo "android: $1-$code.apk, $(du -sm "$out/android" | cut -f1) MB"
