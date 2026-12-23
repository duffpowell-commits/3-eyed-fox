#!/bin/sh
# Puts the newest public web build of every game that plays on the site into dist/play/<id>/.
# Which games: "first" and "playHere" in site.json. The builds are the gh-pages branch of each game's public repo.
set -eu
cd "$(dirname "$0")/.."
node -e '
const S=require("./site.json");for(const id of new Set([S.first,...S.playHere])){const g=S.games.find(x=>x.id===id);console.log(id,g.build)}' |
while read -r id repo; do
  rm -rf "dist/play/$id" ".tmp-$id"
  git clone -q --depth 1 --single-branch -b gh-pages "$repo" ".tmp-$id"
  sha=$(git -C ".tmp-$id" rev-parse HEAD); msg=$(git -C ".tmp-$id" log -1 --format=%s)
  rm -rf ".tmp-$id/.git"; mkdir -p dist/play; mv ".tmp-$id" "dist/play/$id"
  echo "$sha $msg" > "dist/play/$id/BUILD.txt"
  echo "GAME $id: $msg ($sha)"
done
