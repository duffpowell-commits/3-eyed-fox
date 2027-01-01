#!/usr/bin/env python3
"""Reads the approvals a build already has. Nobody is asked anything: the studio's review and play happen before a merge.

Usage: tools/cleared.py <page in games.txt> <run id>      Needs gh (GH_TOKEN). Prints the receipt, or STOP and why.
A green main run is cleared when:
1. its commit is the merge of a pull request, so nothing pushed straight to main gets through,
2. the last FRESH-EYES verdict in a review on that pull request's exact final commit is PASS,
3. Vig's last verdict that names that same full commit is PASS, in a comment that GitHub itself records as posted through ChatGPT's app,
4. the code that was merged is exactly the code that was reviewed. A branch that was behind main has to take main in first.
Only verdicts posted from the studio's own GitHub account count, so nobody from outside can clear or block a build. All of the studio's AIs
post from that one account, but GitHub records the app each comment came through (claude, chatgpt-codex-connector, meta-muse-ai), and
nobody can write that by hand. Another app can edit a comment though, so an edited one doesn't count. So a builder that isn't ChatGPT can't clear its own build. GitHub doesn't record the app for reviews, so
the review in 2 alone proves less, and it never clears a build without 3.
Both are read from the pull request itself. A missing or later HOLD, FAIL or PARTIAL stops it, and a new PASS clears it again.
"""
import json, re, subprocess, sys
from pathlib import Path

STUDIO = "duffpowell-commits"
VIG_APP = "chatgpt-codex-connector"
ROOT = Path(__file__).resolve().parent.parent


def gh(path):
    out = subprocess.run(["gh", "api", f"repos/{path}"], check=True, stdout=subprocess.PIPE).stdout
    return json.loads(out)


def every(path):
    """All pages of a list."""
    rows, n = [], 1
    while True:
        page = gh(f"{path}{'&' if '?' in path else '?'}per_page=100&page={n}")
        rows += page
        if len(page) < 100:
            return rows
        n += 1


def column(page, number):
    for line in (ROOT / "games.txt").read_text().splitlines():
        cells = [c.strip() for c in line.split("|")]
        if line[:1] != "#" and cells[0] == page:
            if len(cells) != 7 or not all(cells):
                break
            return cells[number]
    sys.exit(f"STOP: {page} has no complete line in games.txt")


def fresh_eyes(reviews, head):
    """The last verdict of a review on this exact commit: PASS, something else, or None."""
    last = None
    for r in sorted(reviews, key=lambda r: r["submitted_at"] or ""):
        found = re.findall(r"FRESH-EYES(?:[ \w]*:)?[ *]*(PASS|FAIL|HOLD|PARTIAL)", r["body"] or "")
        if r["commit_id"] == head and found and r["state"] != "DISMISSED":
            bad = [f for f in found if f != "PASS"]
            last = (bad[0] if bad else "PASS", r["html_url"])
    return last


def vig(notes, head):
    """Vig's last verdict that names this exact commit in full. The verdict is in the first line."""
    last = None
    for body, when, changed, url in sorted(notes, key=lambda n: n[1] or ""):
        if changed != when and re.match(r"\W*Vig\b", body or ""):
            last = ("in a comment that was edited afterwards, so it needs a fresh one", url)
            continue
        first = (body or "").strip().split("\n")[0]
        first = re.split(r"(?<=[a-z0-9*)])\. ", first)[0]
        if re.match(r"\W*Vig\b", first) and head in body and (found := re.findall(r"\b(PASS|FAIL|HOLD|PARTIAL)\b", first)):
            bad = [f for f in found if f != "PASS"]
            last = (bad[0] if bad else "PASS", url)
    return last


def cleared(repo, source):
    """(receipt lines, "") or (None, why not)"""
    api = f"duffpowell-commits/{repo}"
    pulls = [p for p in gh(f"{api}/commits/{source}/pulls") if p["merged_at"] and p["merge_commit_sha"] == source and p["base"]["ref"] == "main"]
    if len(pulls) != 1:
        return None, f"commit {source[:7]} isn't the merge of a pull request"
    number, head = pulls[0]["number"], pulls[0]["head"]["sha"]
    ours = lambda rows: [r for r in rows if r["user"] and r["user"]["login"] == STUDIO]
    reviews = ours(every(f"{api}/pulls/{number}/reviews"))
    notes = [(c["body"], c["created_at"], c["updated_at"], c["html_url"]) for c in ours(every(f"{api}/issues/{number}/comments"))
             if (c.get("performed_via_github_app") or {}).get("slug") == VIG_APP]
    lines = [f"pull request: #{number} at {head}"]
    for who, last in (("review", fresh_eyes(reviews, head)), ("Vig", vig(notes, head))):
        if last is None:
            return None, f"#{number} has no {who} verdict on its final commit {head[:7]}"
        if last[0] != "PASS":
            return None, f"the last {who} verdict on #{number} at {head[:7]} is {last[0]}"
        lines.append(f"{who}: PASS {last[1]}")
    tree = gh(f"{api}/git/commits/{head}")["tree"]["sha"]
    if gh(f"{api}/git/commits/{source}")["tree"]["sha"] != tree:
        return None, f"#{number} was merged onto a newer main, so the merged code isn't exactly what was reviewed"
    lines.append(f"merged code: exactly the reviewed code, tree {tree}")
    return lines, ""


if __name__ == "__main__":
    repo = column(sys.argv[1], 1)
    lines, why = cleared(repo, gh(f"duffpowell-commits/{repo}/actions/runs/{int(sys.argv[2])}")["head_sha"])
    if why:
        sys.exit(f"STOP: {why}")
    print("\n".join(lines))
