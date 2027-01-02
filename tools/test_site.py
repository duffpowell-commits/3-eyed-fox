#!/usr/bin/env python3
"""Tests for build_site.py with a pretend live site and pretend games. Publishes nothing. Last line: SITE TESTS PASS"""
import functools, hashlib, http.server, json, os, shutil, subprocess, sys, tempfile, threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
T = Path(tempfile.mkdtemp())
ROOT, LIVE, OUT = T / "repo", T / "live", T / "repo/_site"
fails = 0


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(cwd), *args], check=True, stdout=subprocess.PIPE, text=True).stdout.strip()


def tree_digest(folder):
    lines = sorted((f"./{f.relative_to(folder)}", hashlib.sha256(f.read_bytes()).hexdigest()) for f in folder.rglob("*") if f.is_file())
    return hashlib.sha256("".join(f"{h}  {n}\n" for n, h in lines).encode()).hexdigest()


def a_build(page, number, text):
    """A folder like the one fetch_build.sh leaves."""
    d = T / f"{page}-{number}"
    shutil.rmtree(d, ignore_errors=True)
    (d / "web").mkdir(parents=True)
    (d / "web/index.html").write_text(text)
    (d / "web/index.pck").write_text(text * 3)
    (d / "receipt.txt").write_text(f"game: {page}\nbuild: {number}\nsource: repo {number:040x}\nweb digest: {tree_digest(d / 'web')}\n")
    return f"{page}={d}"


def run(*args):
    env = {**os.environ, "SITE_URL": f"http://127.0.0.1:{server.server_port}", "GAMES_URL": str(T / "hub"), "WAIT": "0"}
    return subprocess.run([sys.executable, str(ROOT / "tools/build_site.py"), *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def is_(name, want, code, *args):
    global fails
    r = run(*args)
    ok = (r.returncode != 0) == bool(code) and want in r.stdout
    print("ok  " if ok else "FAIL", name, "" if ok else f"\n(exit {r.returncode}) {r.stdout}")
    fails += not ok


def publish():
    shutil.rmtree(LIVE, ignore_errors=True)
    shutil.copytree(OUT, LIVE)


def live_builds():
    return {k: v["build"] for k, v in json.loads((OUT / "builds.json").read_text())["games"].items()}


def same(name, got, want):
    global fails
    print("ok  " if got == want else "FAIL", name, "" if got == want else f"got {got}, wanted {want}")
    fails += got != want


LIVE.mkdir()
(ROOT / "tools").mkdir(parents=True)
shutil.copy(HERE / "build_site.py", ROOT / "tools")
shutil.copy(HERE / "game_config.py", ROOT / "tools")
(ROOT / "site/play").mkdir(parents=True)
(ROOT / "site/index.html").write_text("home")
(ROOT / "site/play/index.html").write_text("frame")
(ROOT / "games.txt").write_text("# comment\nalpha | a | x | web | apk | any | one | fixture-studio\nbeta | b | x | web | apk | any | -\n")
game = T / "hub/fixture-studio/a"
game.mkdir(parents=True)
git(game, "init", "-q")
(game / "index.html").write_text("first")
(game / ".nojekyll").write_text("")
git(game, "add", "-A")
git(game, "commit", "-qm", "Web build abcdef1 (#10)")
git(game, "config", "uploadpack.allowAnySHA1InWant", "true")
pin = f"GAME=alpha\nGAME_SHA={git(game, 'rev-parse', 'HEAD')}\nGAME_DIGEST="
only = T / "only"
only.mkdir()
(only / "index.html").write_text("first")
(ROOT / "game.lock").write_text(pin + "0" * 64 + "\n")
git(ROOT, "init", "-q")
git(ROOT, "add", "-A")
git(ROOT, "commit", "-qm", "site")
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(LIVE)))
threading.Thread(target=server.serve_forever, daemon=True).start()

is_("no live builds.json without --first", "no builds.json", 1)
is_("first publish with the wrong digest", "reviewed 0000", 1, "--first")
(ROOT / "game.lock").write_text(pin + tree_digest(only) + "\n")
is_("first publish starts from game.lock", "alpha: build 10", 0, "--first")
same("  a game without a site folder stays out", live_builds(), {"alpha": 10})
is_("live check before it is live", "still doesn't show", 1, "--live")
publish()
is_("live check", "Live: alpha build 10", 0, "--live")
is_("a new build goes in", "alpha: build 11", 0, a_build("alpha", 11, "second"))
publish()
(ROOT / "site/index.html").write_text("home, edited")
is_("a page edit keeps the game that is live", "alpha: build 11 (0000000), as it is live now", 0)
same("  with the same files", (OUT / "play/one/index.html").read_text(), "second")
same("  and the edit", (OUT / "index.html").read_text(), "home, edited")
is_("an older build is refused", "11 is live, newer than 10", 1, a_build("alpha", 10, "old"))
is_("the same build again", "alpha: build 11", 0, a_build("alpha", 11, "second"))
is_("the same build number with other files", "live with other files", 1, a_build("alpha", 11, "not second"))
is_("--first when the site is already going", "already has a builds.json", 1, "--first")
arg = a_build("alpha", 12, "third")
(T / "alpha-12/web/index.pck").write_text("swapped")
is_("files changed after the checks", "changed after they were checked", 1, arg)
arg = a_build("alpha", 12, "third").replace("alpha=", "gamma=")
is_("a game that isn't listed", "gamma has no site folder", 1, arg)
is_("a game the site only links to", "beta has no site folder", 1, a_build("beta", 3, "x"))
(ROOT / "games.txt").write_text("alpha | a | x | web | apk | any | one | fixture-studio\nbeta | b | x | web | apk | any | two\n")
is_("a game new to the site needs its first build", "has to come in as beta=", 1)
kept = (LIVE / "builds.json").read_text()
(LIVE / "builds.json").write_text('{"site": "x", "pages": {}, "games": {}}')
is_("a live record that lost a game can't send it back to game.lock", "doesn't name alpha", 1)
(LIVE / "builds.json").write_text(kept)
is_("  and comes in with it", "beta: build 3", 0, a_build("beta", 3, "b"))
same("  next to the other one", live_builds(), {"alpha": 11, "beta": 3})
publish()
(LIVE / "play/two/index.pck").write_text("rotten")
is_("live check finds a wrong file", "play/two/index.pck", 1, "--live")
is_("a wrong live file is never copied", "index.pck is missing or changed", 1)
(ROOT / "games.txt").write_text("alpha | a | x\n")
is_("a broken line in games.txt", "seven columns", 1)
server.shutdown()
if fails:
    sys.exit(f"{fails} SITE TESTS FAILED")
print("SITE TESTS PASS")
