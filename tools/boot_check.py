#!/usr/bin/env python3
"""Starts a Godot web build in a real browser and fails unless it gets past loading, draws, and survives taps.

Usage: tools/boot_check.py <folder with index.html> [screenshot.png]
Needs playwright and Pillow. Uses the installed Chrome, or the browser in the CHROME variable.
It is not a play test: it only shows that this export starts. Play and review happen before a game's pull request is merged.
"""
import functools, http.server, io, os, sys, threading, time
from PIL import Image
from playwright.sync_api import Error, TimeoutError, sync_playwright

LOAD_SECONDS = int(os.environ.get("LOAD_SECONDS", 180))
WATCH_SECONDS = int(os.environ.get("WATCH_SECONDS", 20))
PICTURE_SECONDS = int(os.environ.get("PICTURE_SECONDS", 180))  # GitHub's machines have no graphics card, so one frame of a 3D game can take seconds
SIZE = {"width": 640, "height": 360}
COLORS = 24  # a blank or one-color screen has a handful; an intro card has hundreds


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check(folder, shot=None):
    """Returns "" when the build starts, or one line saying what went wrong."""
    if not os.path.isfile(os.path.join(folder, "index.html")):
        return "there is no index.html"
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=folder))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    crashes, missing = [], []
    try:
        with sync_playwright() as p:
            where = {"executable_path": os.environ["CHROME"]} if os.environ.get("CHROME") else {"channel": "chrome"}
            browser = p.chromium.launch(**where, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
            page = browser.new_page(viewport=SIZE)
            page.on("pageerror", lambda e: crashes.append(str(e)))
            page.on("crash", lambda _: crashes.append("the browser tab crashed"))
            page.on("response", lambda r: missing.append(r.url.rsplit("/", 1)[-1]) if r.status >= 400 and "favicon" not in r.url else None)
            page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
            # Godot's page removes #status once the game runs, and shows #status-notice when it can't start.
            started = "() => document.getElementById('canvas') && !document.getElementById('status')"
            notice = "() => { const n = document.getElementById('status-notice'); return n && n.style.display === 'block' ? n.innerText : '' }"
            end = time.time() + LOAD_SECONDS
            while not page.evaluate(started):
                if crashes or missing:
                    break
                if said := page.evaluate(notice):
                    return f"the page says: {said.strip()[:200]}"
                if time.time() > end:
                    return f"still loading after {LOAD_SECONDS} seconds"
                page.wait_for_timeout(500)
            best, began, taps = 0, time.time(), 0
            while not crashes and not missing:
                spent = time.time() - began
                if spent > (WATCH_SECONDS if best >= COLORS else PICTURE_SECONDS):
                    break
                page.wait_for_timeout(2000)
                if best >= COLORS and taps < 3:
                    page.mouse.click(SIZE["width"] / 2, SIZE["height"] / 2)
                    taps += 1
                    page.wait_for_timeout(1000)
                try:
                    png = page.screenshot(timeout=30000)
                except TimeoutError:
                    continue
                colors = len(Image.open(io.BytesIO(png)).convert("RGB").resize((320, 180)).getcolors(320 * 180))
                if taps == 3 and colors < 3:
                    return "the screen went blank after a few taps"
                if colors > best:
                    best = colors
                    if shot:
                        open(shot, "wb").write(png)
            if missing:
                return "missing file: " + missing[0]
            if crashes:
                return "the page crashed: " + crashes[0].splitlines()[0][:200]
            return "" if best >= COLORS else f"nothing but a blank screen for {PICTURE_SECONDS} seconds ({best} colors)"
    except Error as e:
        return "the browser check broke: " + str(e).splitlines()[0][:200]
    finally:
        server.shutdown()


if __name__ == "__main__":
    wrong = check(*sys.argv[1:3])
    print("STOP: " + wrong if wrong else "The game starts.")
    sys.exit(bool(wrong))
