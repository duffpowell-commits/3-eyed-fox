#!/bin/sh
# Downloads one finished build of a game and prints a receipt that names exactly those files. Uploads nothing.
# The files come straight from the game's own build run, not from a release or a branch: GitHub never changes a run's files
# and keeps their digest. So they can't be a mix of two builds, or something that was uploaded by hand.
# It proves the files, not the approvals: tools/cleared.py does that first.
# Usage: tools/fetch_build.sh <page in games.txt> <run id> <new output folder>      Needs gh (GH_TOKEN), jq, aapt, apksigner.
set -eu
stop() { echo "STOP: $*"; exit 1; }
here=$(dirname "$0")
github=$("$here/game.sh" "$1" github)
repo=${github#*/} package=$("$here/game.sh" "$1" app) web=$("$here/game.sh" "$1" web) phone=$("$here/game.sh" "$1" phone)
key=f46723eedc1833de9f170584e254547ce15e37c171559317454d3b55d9497a27 # the signing key every game shares, except Lethemoor
[ "$repo" != lethemoor ] || key=de71980e26b27b9a29c4857f92ebc4469d20bd544394d4b5fa7732fe9cdbe1ff
api=repos/$github
out=$3
case "$2" in '' | *[!0-9]*) stop "the run id has to be a number" ;; esac
[ ! -e "$out" ] || stop "$out already exists"

# Only a green run of build.yml for a push to main counts, and its commit has to be on main.
run=$(gh api "$api/actions/runs/$2")
is() { printf '%s\n' "$run" | jq -er "$1" > /dev/null || stop "run $2 of $repo $3"; }
is '.path | startswith(".github/workflows/build.yml")' "$2" "isn't its build"
is '.event == "push" and .head_branch == "main" and .head_repository.full_name == .repository.full_name' "$2" "isn't a push to main"
printf '%s\n' "$run" | jq -e --arg repo "$github" '.repository.full_name == $repo' > /dev/null ||
  stop "run $2 does not belong to the configured repository $github"
is '.status == "completed" and .conclusion == "success"' "$2" "didn't finish green"
code=$(printf '%s\n' "$run" | jq -er .run_number) source=$(printf '%s\n' "$run" | jq -er .head_sha)
case $(gh api "$api/compare/main...$source" --jq .status) in identical | behind) ;; *) stop "$source isn't on $repo's main" ;; esac

mkdir -p "$out/android" "$out/web"
get() { # artifact name, folder: download it, check it against GitHub's digest, unpack it
  one=$(gh api "$api/actions/runs/$2/artifacts?per_page=100" | jq -c --arg n "$1" '[.artifacts[] | select(.name == $n and (.expired | not))] | if length == 1 then .[0] else empty end')
  [ -n "$one" ] || stop "build $code doesn't have one $1 artifact"
  gh api "$api/actions/artifacts/$(printf '%s\n' "$one" | jq -r .id)/zip" > "$out/part.zip"
  [ "sha256:$(sha256sum "$out/part.zip" | cut -d' ' -f1)" = "$(printf '%s\n' "$one" | jq -r .digest)" ] || stop "$1 doesn't match the digest GitHub keeps"
  unzip -q "$out/part.zip" -d "$3"
  rm "$out/part.zip"
}
get "$web" "$2" "$out/web"
# Some games pack the web build in a zip of its own first.
inner=$(find "$out/web" -type f)
case "$inner" in *.zip) [ "$(printf '%s\n' "$inner" | wc -l)" = 1 ] && unzip -q "$inner" -d "$out/web" && rm "$inner" || stop "can't tell the web build apart from the other files in $web" ;; esac
get "$phone" "$2" "$out/android"
# Only the root player member is eligible. Never copy the rest of the
# artifact (which may include a same-package, same-key developer build).
apk="$out/android/$repo.apk"
[ -f "$apk" ] && [ ! -L "$apk" ] || stop "build $code has no regular $repo.apk player file"
mkdir "$out/one" && mv "$apk" "$out/one/$1-$code.apk" && rm -r "$out/android" && mv "$out/one" "$out/android"
apk="$out/android/$1-$code.apk"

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
if echo "$info" | grep -qxF application-debuggable ||
    echo "$manifest" | grep 'android:debuggable' | grep -qv '(type 0x12)0x0$'; then
  flavor="debug (test build)"
else
  flavor=release
fi

# Hunter exports both flavors. Unlike the legacy debug-only games it
# promises a release player file, even when no dev sibling is present.
if [ "$repo" = hunter ] && [ "$flavor" != release ]; then
  stop "$repo.apk is a debug build in the player slot"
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
  echo "made by: $(printf '%s\n' "$run" | jq -r .html_url)"
  echo "web digest: $(cd "$out/web" && find . -type f | LC_ALL=C sort | xargs sha256sum | sha256sum | cut -d' ' -f1)"
  echo "apk: $package, $flavor"
  echo "apk digest: $(sha256sum "$apk" | cut -d' ' -f1)"
} > "$out/receipt.txt"
cat "$out/receipt.txt"
