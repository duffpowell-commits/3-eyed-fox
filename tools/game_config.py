#!/usr/bin/env python3
"""Read and validate the entire games.txt before returning any routing data."""
from dataclasses import dataclass
from pathlib import Path
import re
import sys

DEFAULT_OWNER = "duffpowell-commits"
CONFIG = Path(__file__).resolve().parent.parent / "games.txt"
OWNER = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}")
SLUG = re.compile(r"[a-z0-9][a-z0-9_-]*")


@dataclass(frozen=True)
class Game:
    page: str
    repo: str
    app: str
    web: str
    phone: str
    android: str
    site: str
    owner: str

    @property
    def github(self):
        return f"{self.owner}/{self.repo}"


def games():
    result, repos, folders = {}, set(), set()
    for n, line in enumerate(CONFIG.read_text(encoding="utf-8").split("\n"), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        cells = [c.strip(" ") for c in line.split("|")]
        if len(cells) == 7:
            cells.append(DEFAULT_OWNER)
        if len(cells) != 8 or not all(cells):
            sys.exit(f"STOP: games.txt line {n} needs seven columns and an optional owner")
        g = Game(*cells)
        if (len(g.owner) > 39 or not OWNER.fullmatch(g.owner)
                or not NAME.fullmatch(g.repo) or ".." in g.repo or g.repo.lower().endswith((".", ".git"))
                or not SLUG.fullmatch(g.page) or g.page == "all"
                or (g.site != "-" and not SLUG.fullmatch(g.site))
                or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*(?:[.][a-zA-Z][a-zA-Z0-9_]*)*", g.app)
                or not NAME.fullmatch(g.web) or not NAME.fullmatch(g.phone)
                or g.android not in ("clean", "any")):
            sys.exit(f"STOP: invalid game or GitHub address on games.txt line {n}")
        if g.page in result or g.github.lower() in repos or (g.site != "-" and g.site in folders):
            sys.exit(f"STOP: duplicate page, repository or site folder on games.txt line {n}")
        result[g.page] = g
        repos.add(g.github.lower())
        folders.add(g.site)
    if not result:
        sys.exit("STOP: no games in games.txt")
    return result


def game(page):
    row = games().get(page)
    if not row:
        sys.exit(f"STOP: {page} has no complete line in games.txt")
    return row


if __name__ == "__main__":
    if sys.argv[1:] == ["--list"]:
        for row in games().values():
            print(row.page, row.github)
    elif len(sys.argv) == 3 and sys.argv[2] in ("repo", "app", "web", "phone", "android", "site", "github"):
        print(getattr(game(sys.argv[1]), sys.argv[2]))
    else:
        sys.exit("STOP: expected --list or a page and known column")
