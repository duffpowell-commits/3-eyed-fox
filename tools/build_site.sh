#!/bin/sh
# Builds what gets published into _site: the pages in site/ plus the one reviewed game build named in game.lock.
# It stops before anything is published if the game isn't exactly that build.
# New game build: put its hunter gh-pages commit in game.lock, run this, copy the digest it prints, and have both reviewed.
set -eu
cd "$(dirname "$0")/.."
. ./game.lock
rm -rf _site _game
git init -q _game
# By commit, not by branch: hunter force-pushes gh-pages on every build, and the old commit can still be fetched by its hash.
git -C _game fetch -q --depth 1 https://github.com/duffpowell-commits/hunter "$GAME_SHA"
git -C _game checkout -q FETCH_HEAD
got=$(git -C _game rev-parse HEAD)
[ "$got" = "$GAME_SHA" ] || { echo "STOP: got game commit $got, reviewed $GAME_SHA"; exit 1; }
mkdir -p _site && cp -r site/. _site/
mkdir -p _site/play/devil-you-owe && cp _game/index* _site/play/devil-you-owe/
digest() { (cd "$1" && find . -type f | LC_ALL=C sort | xargs sha256sum | sha256sum | cut -d' ' -f1); }
game=$(digest _site/play/devil-you-owe)
[ "$game" = "$GAME_DIGEST" ] || { echo "STOP: game files are $game, reviewed $GAME_DIGEST"; exit 1; }
{
  echo "site commit: $(git rev-parse HEAD)"
  echo "site digest: $(digest _site)"
  echo "game build: $(git -C _game log -1 --format=%s)"
  echo "game commit: $GAME_SHA"
  echo "game digest: $game"
} > receipt.txt
cat receipt.txt
