#!/usr/bin/env python3
"""Reads the approvals a build already has. Nobody is asked anything: the studio's review and play happen before a merge.

Usage: tools/cleared.py <page in games.txt> <run id>      Needs gh (GH_TOKEN). Prints the receipt, or STOP and why.
A green main run is cleared when:
1. its commit is the merge of a pull request that wasn't opened through ChatGPT's app, and the merged code is exactly the reviewed code,
2. the last FRESH-EYES verdict in a review on that pull request's exact final commit is PASS,
3. Vig's last word on that commit is a RELEASE PASS that names the commit in full and the number of the review in 2. A PASS that only
   covers a part, like a picture or a clip, isn't one and changes nothing. A later HOLD, FAIL or PARTIAL stops it again.

Who said it: all of the studio's AIs post from one GitHub account, so names in the text prove nothing. But GitHub records the app each
comment and pull request came through (claude, chatgpt-codex-connector, meta-muse-ai), and nobody can write that by hand. So:
- Vig's word only counts from a comment that came through ChatGPT's app and was never edited, since another app could edit it.
- GitHub doesn't record the app for reviews. That's why Vig's comment has to name the review it goes by.
- Vig and Codex share ChatGPT's app. So what that app built itself is held: nobody else's word on it could be told apart.
- Words from any other account count for nothing, for or against.
"""
import json, re, subprocess, sys
from pathlib import Path

STUDIO = "duffpowell-commits"
CHATGPT = "chatgpt-codex-connector"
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
            last = (bad[0] if bad else "PASS", r["html_url"], r["id"])
    return last


def vig(comments, head):
    """Vig's last word on this exact commit: (PASS, something else, or None, url, text)."""
    last = None
    for c in sorted(comments, key=lambda c: c["created_at"]):
        body = (c["body"] or "").strip()
        first = re.split(r"(?<=[a-z0-9*)])\. ", body.split("\n")[0])[0]
        if (c.get("performed_via_github_app") or {}).get("slug") != CHATGPT or not re.match(r"\W*Vig\b", first):
            continue
        if c["updated_at"] != c["created_at"]:
            last = ("in a comment that was edited afterwards, so it needs a fresh one", c["html_url"], body)
        elif head in body and (bad := re.findall(r"\b(FAIL|HOLD|PARTIAL)\b", first)):
            last = (bad[0], c["html_url"], body)
        elif head in body and re.search(r"\bRELEASE PASS\b", first):
            last = ("PASS", c["html_url"], body)
    return last


def cleared(repo, source):
    """(receipt lines, "") or (None, why not)"""
    api = f"duffpowell-commits/{repo}"
    pulls = [p for p in gh(f"{api}/commits/{source}/pulls") if p["merged_at"] and p["merge_commit_sha"] == source and p["base"]["ref"] == "main"]
    if len(pulls) != 1:
        return None, f"commit {source[:7]} isn't the merge of a pull request"
    number, head = pulls[0]["number"], pulls[0]["head"]["sha"]
    opened = (gh(f"{api}/issues/{number}").get("performed_via_github_app") or {}).get("slug")
    if opened == CHATGPT or not opened:
        return None, f"#{number} was opened through {'ChatGPT, so its own pass' if opened else 'no known app, so a pass'} can't count as somebody else's"
    tree = gh(f"{api}/git/commits/{head}")["tree"]["sha"]
    if gh(f"{api}/git/commits/{source}")["tree"]["sha"] != tree:
        return None, f"#{number} was merged onto a newer main, so the merged code isn't exactly what was reviewed"
    ours = lambda rows: [r for r in rows if r["user"] and r["user"]["login"] == STUDIO]
    review = fresh_eyes(ours(every(f"{api}/pulls/{number}/reviews")), head)
    play = vig(ours(every(f"{api}/issues/{number}/comments")), head)
    for who, last in (("review", review), ("Vig release", play)):
        if last is None:
            return None, f"#{number} has no {who} verdict on its final commit {head[:7]}"
        if last[0] != "PASS":
            return None, f"the last {who} verdict on #{number} at {head[:7]} is {last[0]}"
    if not re.search(rf"\b{review[2]}\b", play[2]):
        return None, f"Vig's release pass on #{number} doesn't name the review it goes by, {review[2]}"
    return [f"pull request: #{number} at {head}, opened through {opened}", f"review: PASS {review[1]}", f"Vig: RELEASE PASS {play[1]}",
            f"merged code: exactly the reviewed code, tree {tree}"], ""


if __name__ == "__main__":
    repo = column(sys.argv[1], 1)
    lines, why = cleared(repo, gh(f"duffpowell-commits/{repo}/actions/runs/{int(sys.argv[2])}")["head_sha"])
    if why:
        sys.exit(f"STOP: {why}")
    print("\n".join(lines))
