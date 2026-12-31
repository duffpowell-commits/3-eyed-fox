#!/usr/bin/env python3
"""Brings site/ and game.lock up to hunter's newest public build. Changes files only: it never publishes.

Usage: tools/update_site.py [--photos FILE.zip]      Needs git and Pillow. Prints a summary in Markdown.
- Game: takes the newest commit on hunter's gh-pages and writes its commit and digest to game.lock.
- Photos: takes hunter_photos.zip from hunter's dev release. If it was not taken from that same build,
  the photos stay as they are, and a later run picks them up.
- Text: the download size, and the "now" date under each photo that has a Peek back button.
"""
import argparse, gzip, hashlib, io, re, subprocess, sys, tempfile, urllib.error, urllib.request, zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LOCK, PAGE, IMG = ROOT / "game.lock", ROOT / "site/index.html", ROOT / "site/img"
REPO = "https://github.com/duffpowell-commits/hunter"
PHOTOS_URL = REPO + "/releases/download/dev/hunter_photos.zip"
# Photo on the site <- screenshot the autoplay bot takes in every build.
# devil-pews.webp (the Vesper fight) is not here: Duff had that one picked by hand on Dec 25, 2026, because the bot's shot cuts the fox off.
PHOTOS = {
    "devil-title.webp": "flow_title.png",
    "devil-lair.webp": "flow_lair_overview.png",
}


def git(cwd, *args, binary=False):
    out = subprocess.run(["git", "-C", str(cwd), *args], check=True, stdout=subprocess.PIPE).stdout
    return out if binary else out.decode().strip()


def lock_get(text, key):
    m = re.search(rf"^{key}=(\S*)$", text, re.M)
    return m.group(1) if m else ""


def lock_set(text, key, value):
    if re.search(rf"^{key}=", text, re.M):
        return re.sub(rf"^{key}=.*$", f"{key}={value}", text, flags=re.M)
    return text.rstrip("\n") + f"\n{key}={value}\n"


def digest(files):
    """Same number as digest() in build_site.sh: sha256 of the sorted `sha256sum` listing."""
    lines = sorted((f"./{n}".encode(), hashlib.sha256(b).hexdigest()) for n, b in files.items())
    return hashlib.sha256(b"".join(h.encode() + b"  " + n + b"\n" for n, h in lines)).hexdigest()


def sub_once(text, pattern, repl, what):
    text, n = re.subn(pattern, repl, text)
    if n != 1:
        sys.exit(f"STOP: expected one {what} in site/index.html, found {n}")
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", help="use this zip instead of the one on hunter's dev release")
    args = ap.parse_args()
    lock, page, notes = LOCK.read_text(), PAGE.read_text(), []

    with tempfile.TemporaryDirectory() as tmp:
        git(tmp, "init", "-q")
        git(tmp, "fetch", "-q", "--depth", "1", REPO, "gh-pages")
        sha = git(tmp, "rev-parse", "FETCH_HEAD")
        subject, day = git(tmp, "log", "-1", "--format=%s%n%cI", "FETCH_HEAD").split("\n")
        m = re.fullmatch(r"Web build ([0-9a-f]{7}) \(#(\d+)\)", subject)
        if not m:
            sys.exit(f"STOP: can't read the build number from {subject!r}")
        source, number = m.groups()
        names = [n for n in git(tmp, "ls-tree", "--name-only", "FETCH_HEAD").split("\n") if n.startswith("index")]
        files = {n: git(tmp, "show", f"FETCH_HEAD:{n}", binary=True) for n in names}
    when = datetime.fromisoformat(day).astimezone(ZoneInfo("America/Chicago"))
    label = f"{when:%b} {when.day}, {when.year}"

    if sha != lock_get(lock, "GAME_SHA"):
        if not {"index.html", "index.js", "index.pck", "index.wasm"} <= set(files):
            sys.exit(f"STOP: build {number} is missing files: {names}")
        lock = lock_set(lock_set(lock, "GAME_SHA", sha), "GAME_DIGEST", digest(files))
        # What a browser downloads: GitHub Pages compresses these on the way out.
        mb = round(sum(len(gzip.compress(b, 6)) for n, b in files.items()
                       if n.endswith((".html", ".js", ".pck", ".wasm"))) / 1e6)
        page = sub_once(page, r"(?:About|Over) \d+&nbsp;MB downloads", f"About {mb}&nbsp;MB downloads", "download size")
        notes.append(f"- The Devil You Owe goes to build {number} (hunter `{source}`, {label}), about {mb} MB to download.")

    if source != lock_get(lock, "PHOTOS_BUILD"):
        photos, why = load_photos(args.photos, source)
        if photos is None:
            notes.append(f"- Photos stay as they are: {why}.") if notes else None
        else:
            for name, image in photos.items():
                image.save(IMG / name, "WEBP", quality=82, method=6)
                fig = rf'(data-now="img/{re.escape(name)}"[^>]*data-now-label=")[^"]*("[^>]*>.*?<span class="when">)[^<]*'
                if f'data-now="img/{name}"' in page:
                    page, n = re.subn(fig, rf"\g<1>{label}\g<2>{label}", page, count=1, flags=re.S)
                    if n != 1:
                        sys.exit(f"STOP: can't find the date for {name} in site/index.html")
            lock = lock_set(lock, "PHOTOS_BUILD", source)
            notes.append(f"- {len(photos)} photos retaken from build {number}: {', '.join(photos)}.")

    LOCK.write_text(lock)
    PAGE.write_text(page)
    print("\n".join(notes) if notes else f"Nothing to update: the site already has build {number}.")


def load_photos(path, source):
    """Returns ({site name: image}, "") or (None, reason)."""
    if path:
        raw = Path(path).read_bytes()
    else:
        try:
            raw = urllib.request.urlopen(PHOTOS_URL, timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            return None, "hunter doesn't publish hunter_photos.zip yet"
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        taken = z.read("build.txt").decode().strip()
        if taken != source:
            return None, f"the newest ones are from `{taken}`, not this build"
        out = {}
        for name, shot in PHOTOS.items():
            image = Image.open(io.BytesIO(z.read(shot))).convert("RGB")
            if image.size != (1280, 720):
                sys.exit(f"STOP: {shot} is {image.size}, expected 1280x720")
            out[name] = image
    return out, ""


if __name__ == "__main__":
    main()
