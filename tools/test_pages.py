#!/usr/bin/env python3
"""Opens the home page, game guides and stories in a real browser at phone and desktop size. Publishes nothing. Last line: PAGE TESTS PASS

Usage: tools/test_pages.py [folder for the pictures]
Fails on: a page that scrolls sideways, anything past the screen's edge, cut-off words, a picture that doesn't load or shows squeezed,
a local link to nowhere, a script error. Each of those is tried on a broken page first, so a check that sees nothing fails too.
Needs playwright. Uses the installed Chrome, or the browser in the CHROME variable.
"""
import functools, http.server, os, sys, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parent.parent / "site"
SIZES = {"phone": (390, 844), "desktop": (1280, 800)}
LOOK = """() => {
  const out = [], wide = document.documentElement.clientWidth, name = e => e.tagName.toLowerCase() + (e.className ? '.' + e.className : '');
  if (document.documentElement.scrollWidth > wide) out.push(`scrolls sideways: ${document.documentElement.scrollWidth} of ${wide}`);
  for (const e of document.body.querySelectorAll('*')) {
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    if (r.right > wide + 1 || r.left < -1) out.push(`past the edge: ${name(e)} ${Math.round(r.left)} to ${Math.round(r.right)}`);
    if (e.matches('h1,h2,h3,p,b,a,.msg>div') && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1)
        && getComputedStyle(e).display !== 'inline' && getComputedStyle(e).overflow !== 'visible') out.push(`cut-off words: ${name(e)}`);
  }
  for (const i of document.images) {
    if (!i.complete || !i.naturalWidth) out.push(`no picture: ${i.getAttribute('src')}`);
    else if (getComputedStyle(i).objectFit === 'fill' && Math.abs(i.clientWidth / i.clientHeight - i.naturalWidth / i.naturalHeight) > 0.05) out.push(`squeezed picture: ${i.getAttribute('src')}`);
  }
  return out;
}"""
BROKEN = {
    "scrolls sideways": '<div style="width:3000px">wide</div>',
    "past the edge": '<body style="overflow:hidden"><div style="position:absolute;left:0;width:3000px">wide</div>',
    "cut-off words": '<p style="height:10px;overflow:hidden">one<br>two<br>three</p>',
    "no picture": '<img src="nothing.png" width="44" height="44">',
    "squeezed picture": '<img src="data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' width=\'90\' height=\'90\'/%3E" width="90" height="20">',
    "link to nowhere": '<a href="nothing/">go</a>',
    "script error": "<script>nope()</script>",
}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(folder):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/"


def look(browser, base, path, size, picture=None):
    page = browser.new_page(viewport=dict(zip(("width", "height"), size)))
    errors = []
    page.on("pageerror", lambda e: errors.append(f"script error: {e}"))
    page.goto(base + path)
    # Pictures further down load as the page gets there.
    page.evaluate("async () => { for (const i of document.images) { i.loading = 'eager'; await i.decode().catch(() => 0) } scrollTo(0, 0) }")
    page.wait_for_timeout(1600)  # the home page's eye takes 1.4 seconds to open
    found = errors + page.evaluate(LOOK)
    for href in sorted(set(page.eval_on_selector_all("a[href]", "all => all.map(a => a.href.split('#')[0])"))):
        # play/ gets its game when the site is built, and its own page is in site/.
        if href.startswith(base) and page.request.get(href).status >= 400:
            found.append(f"link to nowhere: {href[len(base) - 1:]}")
    if picture:
        page.screenshot(path=str(picture), full_page=True)
    page.close()
    return found


shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if shots:
    shots.mkdir(parents=True, exist_ok=True)
fails = 0
with sync_playwright() as p:
    where = {"executable_path": os.environ["CHROME"]} if os.environ.get("CHROME") else {"channel": "chrome"}
    browser = p.chromium.launch(**where)
    with tempfile.TemporaryDirectory() as t:
        base = serve(t)
        for want, body in BROKEN.items():
            Path(t, "index.html").write_text("<!doctype html><title>broken</title>" + body)
            caught = any(f.startswith(want) for f in look(browser, base, "", SIZES["phone"]))
            print("ok  " if caught else "FAIL", "a broken page is caught:", want)
            fails += not caught
    base, stories = serve(SITE), sorted(SITE.glob("stories/*/index.html"))
    if not stories:
        print("FAIL no story pages found")
        fails += 1
    guides = sorted(SITE.glob("games/*/index.html"))
    if not guides:
        sys.exit("FAIL no game guides found")
    for path in [""] + [f"stories/{s.parent.name}/" for s in stories] + [f"games/{g.parent.name}/" for g in guides]:
        for name, size in SIZES.items():
            found = look(browser, base, path, size, shots and shots / f"{path.strip('/').replace('/', '-') or 'home'}-{name}.png")
            print("FAIL" if found else "ok  ", path or "home", name, *(f"\n     {f}" for f in found))
            fails += bool(found)
    browser.close()
if fails:
    sys.exit(f"{fails} PAGE TESTS FAILED")
print("PAGE TESTS PASS")
