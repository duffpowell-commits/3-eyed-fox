#!/bin/sh
# Tests for go_back.sh and say.sh with a pretend GitHub. Nothing leaves this machine. Last line: GO BACK TESTS PASS
set -eu
here=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d); export T; cd "$T"
mkdir bin site; echo '{"games":{"alpha":{"build":4}}}' > site/builds.json
tar -cf artifact.tar -C site . && python3 -c "import zipfile; zipfile.ZipFile('saved.zip', 'w').write('artifact.tar')" && rm artifact.tar
export GITHUB_REPOSITORY=x/y D="sha256:$(sha256sum saved.zip | cut -d' ' -f1)"
fails=0
is() { # name, text that must be in the output, expected exit, command...
  name=$1 want=$2 code=$3; shift 3
  rc=0; out=$("$@" 2>&1) || rc=$?
  if [ "$rc" = "$code" ] && printf '%s' "$out" | grep -qF -- "$want"; then echo "ok   $name"; else echo "FAIL $name (exit $rc): $out"; fails=$((fails + 1)); fi
}
cat > bin/gh <<'F'
#!/bin/sh
if [ "$1" = issue ]; then
  case "$2" in
    list) cat issues.json ;;
    view) cat body.txt ;;
    *) echo "$*" >> did.txt; [ "$2" = close ] || cat said.md >> body.txt ;;
  esac; exit
fi
case "$2" in */zip) exec cat saved.zip ;; esac
case "$2" in
  */jobs*) j=${JOBS:-'[{"name":"up (1) / site / publish","conclusion":"success"},{"name":"find","conclusion":"success"}]'}; echo "{\"jobs\":$j}" ;;
  */artifacts*) a="{\"id\":9,\"name\":\"github-pages-alpha\",\"expired\":${GONE:-false},\"digest\":\"${DIG:-$D}\"}"; echo "{\"artifacts\":[$a${TWO:+,$a},{\"id\":8,\"name\":\"build-alpha\",\"expired\":false}]}" ;;
  *) echo "{\"head_branch\":\"${BRANCH:-main}\"}" ;;
esac | jq -r "$4"
F
chmod +x bin/gh
back() { rm -rf out; env PATH="$T/bin:$PATH" "$@" "$here/go_back.sh" "${RUN:-5}" out; }
is "a run that published" "alpha: build 4" 0 back A=1
is "a run from another branch" "isn't one from main" 1 back BRANCH=x
is "a run whose publish failed" "didn't publish a site" 1 back JOBS='[{"name":"up / site / publish","conclusion":"failure"}]'
is "a run that published nothing" "didn't publish a site" 1 back JOBS='[{"name":"find","conclusion":"success"}]'
is "a saved site that expired" "exactly one saved site" 1 back GONE=true
is "two saved sites" "exactly one saved site" 1 back TWO=1
is "a changed saved site" "doesn't match its digest" 1 back DIG=sha256:0
is "a run id that isn't a number" "has to be a number" 1 "$here/go_back.sh" ../1 out

quiet() { [ ! -s did.txt ] && echo nothing; }
say() { PATH="$T/bin:$PATH" "$here/say.sh" "$@"; }
echo '[]' > issues.json; : > body.txt; : > did.txt; echo "why [x](https://a/1)" > why.md
say stuck alpha 4 why.md; is "trouble opens an issue" "issue create --title Update stopped: alpha" 0 cat did.txt
is "failure before publish" "stopped before publishing" 0 cat said.md
CHECK=success say stuck alpha 4 why.md
is "post-check failure" "live state as unverified" 0 cat said.md
is "recovery guidance" "docs/UPDATES.md" 0 cat said.md
echo '[{"number":3,"title":"Update stopped: alpha"}]' > issues.json; : > did.txt
echo "why" > why.md; say stuck alpha 4 why.md; : > did.txt; say stuck alpha 4 why.md; is "the same trouble is said once" "nothing" 0 quiet
say stuck alpha 5 why.md; is "a newer build's trouble is said" "issue comment 3" 0 cat did.txt
: > did.txt; say fine alpha 5 link; is "working again closes it" "issue close 3" 0 cat did.txt
: > did.txt; say fine beta 5 link; is "another game's issue is left alone" "nothing" 0 quiet
[ "$fails" = 0 ] || { echo "$fails GO BACK TESTS FAILED"; exit 1; }
echo "GO BACK TESTS PASS"
