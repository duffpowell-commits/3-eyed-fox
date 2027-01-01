#!/usr/bin/env python3
"""Builds what gets published into _site: the pages in site/ plus a playable copy of every game with a site folder in games.txt.

Usage: tools/build_site.py [page=folder]   builds _site. page=folder is a build from fetch_build.sh that goes in as the new one.
       tools/build_site.py --first         the same, for the one time the live site has no builds.json yet: games start from game.lock.
       tools/build_site.py --live          after publishing: waits until the live site serves exactly what _site holds.
Every other game stays at the build that is live now, copied from the live site and checked file by file. So a page edit never
changes a game, and a game build that fails its checks never gets here: the last good one stays up.
Without --first, a live site that doesn't answer with its builds.json stops everything, so a bad moment there can't roll a game back.
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(os.environ.get("OUT", ROOT / "_site"))
LIVE = os.environ.get("SITE_URL", "https://3idfoxstudios.com")
GITHUB = os.environ.get("GAMES_URL", "https://github.com/duffpowell-commits")
WAIT = int(os.environ.get("WAIT", 15))


def stop(why):
    sys.exit(f"STOP: {why}")


def games():
    """[(page, repo, site folder)] for the games that have a playable copy on the site."""
    rows = [[c.strip() for c in l.split("|")] for l in (ROOT / "games.txt").read_text().splitlines() if l.strip() and l[0] != "#"]
    if any(len(r) != 7 or not all(r) for r in rows):
        stop("a line in games.txt doesn't have its seven columns")
    return [(r[0], r[1], r[6]) for r in rows if r[6] != "-"]


def get(path):
    """A file from the live site, never an old copy from a cache. None when the site doesn't have it."""
    req = urllib.request.Request(f"{LIVE}/{path}?t={time.time_ns()}", headers={"Cache-Control": "no-cache", "User-Agent": "site-build"})
    try:
        return urllib.request.urlopen(req, timeout=120).read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def hashes(folder):
    return {str(f.relative_to(folder)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(folder.rglob("*")) if f.is_file() and not f.relative_to(folder).parts[0].startswith(".")}


def digest(files):
    """One number for a whole folder, the same one game.lock and fetch_build.sh use: sha256 of the sorted sha256sum listing."""
    return hashlib.sha256(b"".join(f"{h}  ./{n}\n".encode() for n, h in sorted(files.items()))).hexdigest()


def from_build(page, folder, into):
    receipt = dict(l.split(": ", 1) for l in (folder / "receipt.txt").read_text().splitlines())
    if receipt["game"] != page:
        stop(f"{folder} holds {receipt['game']}, not {page}")
    shutil.copytree(folder / "web", into)
    files = hashes(into)
    if digest(files) != receipt["web digest"]:
        stop(f"{page}'s files changed after they were checked")
    return {"build": int(receipt["build"]), "source": receipt["source"].split()[-1], "files": files}


def from_live(page, folder, was, into):
    into.mkdir(parents=True)
    for name, want in was["files"].items():
        if not re.fullmatch(r"[\w.-]+(/[\w.-]+)*", name) or ".." in name:
            stop(f"builds.json names an odd file: {name}")
        data = get(f"play/{folder}/{name}")
        if data is None or hashlib.sha256(data).hexdigest() != want:
            stop(f"the live copy of {page}'s {name} is missing or changed")
        (into / name).parent.mkdir(parents=True, exist_ok=True)
        (into / name).write_bytes(data)
    return was


def from_lock(page, repo, into):
    lock = dict(re.findall(r"^(\w+)=(\S+)$", (ROOT / "game.lock").read_text(), re.M))
    if lock.get("GAME") != page:
        stop(f"{page} isn't on the live site yet, so its first build has to come in as {page}=<folder>")
    with tempfile.TemporaryDirectory() as tmp:
        git = lambda *a: subprocess.run(["git", "-C", tmp, *a], check=True, stdout=subprocess.PIPE, text=True).stdout.strip()
        git("init", "-q")
        git("fetch", "-q", "--depth", "1", f"{GITHUB}/{repo}", lock["GAME_SHA"])
        git("checkout", "-q", "FETCH_HEAD")
        m = re.fullmatch(r"Web build ([0-9a-f]{7}) \(#(\d+)\)", git("log", "-1", "--format=%s"))
        if not m:
            stop("can't read the build number in game.lock's commit")
        shutil.copytree(tmp, into, ignore=shutil.ignore_patterns(".*"))
    files = hashes(into)
    if digest(files) != lock["GAME_DIGEST"]:
        stop(f"game files are {digest(files)}, reviewed {lock['GAME_DIGEST']}")
    return {"build": int(m[2]), "source": m[1], "files": files}


def build(new, first):
    listed = games()
    if unknown := set(new) - {page for page, _, _ in listed}:
        stop(f"{unknown.pop()} has no site folder in games.txt")
    raw = get("builds.json")
    if first == bool(raw):
        stop("the live site already has a builds.json" if raw else "the live site has no builds.json. Only its very first publish may say so, with --first")
    live = json.loads(raw)["games"] if raw else {}
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / "site", OUT)
    now = {}
    for page, repo, folder in listed:
        into, was = OUT / "play" / folder, live.get(page)
        if page in new:
            now[page] = from_build(page, Path(new[page]), into)
            if was and was["build"] > now[page]["build"]:
                stop(f"{page} {was['build']} is live, newer than {now[page]['build']}")
            if was and was["build"] == now[page]["build"] and was["files"] != now[page]["files"]:
                stop(f"{page} {was['build']} is live with other files than this build {was['build']}")
        else:
            if not was and not first:
                stop(f"the live builds.json doesn't name {page}. Its first build has to come in as {page}=<folder>")
            now[page] = from_live(page, folder, was, into) if was else from_lock(page, repo, into)
        print(f"{page}: build {now[page]['build']} ({now[page]['source'][:7]}), "
              f"{'new' if page in new else 'as it is live now' if was else 'from game.lock'}, digest {digest(now[page]['files'])}")
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], check=True, stdout=subprocess.PIPE, text=True).stdout.strip()
    folders = tuple(f"play/{folder}/" for _, _, folder in listed)
    pages = {n: h for n, h in hashes(OUT).items() if not n.startswith(folders)}
    (OUT / "builds.json").write_text(json.dumps({"site": commit, "pages": pages, "games": now}, indent=1) + "\n")
    print(f"site commit: {commit}\nsite digest: {digest(hashes(OUT))}")


def check_live():
    want = (OUT / "builds.json").read_bytes()
    for _ in range(40):
        try:
            if get("builds.json") == want:
                break
        except OSError as e:
            print("waiting:", e)
        time.sleep(WAIT)
    else:
        stop("the live site still doesn't show this publish")
    record = json.loads(want)
    folders = {page: folder for page, _, folder in games()}
    files = dict(record["pages"])
    for page, g in record["games"].items():
        files |= {f"play/{folders[page]}/{name}": h for name, h in g["files"].items()}
    if files != {n: h for n, h in hashes(OUT).items() if n != "builds.json"}:
        stop("builds.json doesn't list exactly the files that were published")
    wrong = [name for name, h in files.items() if hashlib.sha256(get(name) or b"").hexdigest() != h]
    if wrong:
        stop("the live site serves other files than were published: " + ", ".join(wrong))
    print(f"Live: all {len(files)} files of the site match.")
    for page, g in record["games"].items():
        print(f"Live: {page} build {g['build']}.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--live"]:
        check_live()
    else:
        build(dict(a.split("=", 1) for a in sys.argv[1:] if a != "--first"), "--first" in sys.argv[1:])
