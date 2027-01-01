#!/usr/bin/env python3
"""Read premerge review and release evidence for one main build. See docs/UPDATES.md.

Usage: tools/cleared.py <page in games.txt> <run id>
GitHub identifies apps on issue comments, not the people sharing them. Vig attests
to actual authorship, independent review and play when naming the review.
"""
from datetime import datetime
import json, re, subprocess, sys
from pathlib import Path

STUDIO = "duffpowell-commits"
CHATGPT = "chatgpt-codex-connector"
CLAUDE = "claude"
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


def app(item):
    return (item.get("performed_via_github_app") or {}).get("slug")


def studio(rows):
    return [row for row in rows if (row.get("user") or {}).get("login") == STUDIO]


def unedited_review(review):
    """REST reviews omit edit history. Check the same GitHub node, fail closed on missing evidence."""
    if not review.get("node_id"):
        return False
    query = """query($id: ID!) {
      node(id: $id) { ... on PullRequestReview { lastEditedAt body state } }
    }"""
    result = subprocess.run(["gh", "api", "graphql", "-f", "query=" + query, "-f", "id=" + review["node_id"]],
                            stdout=subprocess.PIPE)
    if result.returncode:
        return False
    response = json.loads(result.stdout)
    if response.get("errors"):
        return False
    node = response.get("data") or {}
    return node.get("node") == {"lastEditedAt": None, "body": review["body"], "state": review["state"]}


def timestamp(value):
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return None


def verdict(rows, marker, expected, formal=False):
    """Keep malformed and edited verdicts in the ordering. Never fall back to an older PASS."""
    candidates = []
    for row in rows:
        body = row.get("body") or ""
        if not re.search(marker, body, re.I):
            continue
        created = timestamp(row.get("submitted_at" if formal else "created_at"))
        updated = timestamp(row.get("updated_at", row.get("submitted_at") if formal else None))
        if not created or not updated or updated < created:
            return None
        candidates.append((updated, created, row))
    if not candidates:
        return None
    latest = max(t for t, _, _ in candidates)
    final = [(t, row) for u, t, row in candidates if u == latest]
    if len(final) != 1:
        return None
    when, row = final[0]
    body = row["body"].replace("\r\n", "\n")
    if (when != latest or body.split("\n", 1)[0] != expected
            or re.search(r"\b(?:HOLD|FAIL|PARTIAL)\b", body, re.I)
            or type(row.get("id")) is not int or row["id"] <= 0):
        return None
    return when, row


def ambiguous(opened, message, comments):
    # Commit trailers are hints, never independent proof. A shared login and
    # an unchanged opener cannot settle a writer transfer on the same PR.
    if any(re.search(r"\b(?:hand[ -]?off|only writer|sole writer|branch is yours|taking over|takeover)\b",
                     c.get("body") or "", re.I) for c in comments):
        return True
    authors = re.findall(r"^AI-Agent:[ \t]*(\S+)", message, re.I | re.M)
    if any(a.lower() != ("claude" if opened == CLAUDE else "codex") for a in authors):
        return True
    claude = re.search(r"^Co-Authored-By: Claude\b", message, re.I | re.M)
    codex = re.search(r"^Co-Authored-By: (?:Codex|ChatGPT)\b", message, re.I | re.M)
    if opened == CLAUDE:
        return bool(codex or not (authors or claude))
    return bool(claude or not (authors or codex))


def cleared(repo, source):
    """(receipt lines, "") or (None, why not)"""
    api = f"duffpowell-commits/{repo}"
    pulls = [p for p in gh(f"{api}/commits/{source}/pulls") if p["merged_at"] and p["merge_commit_sha"] == source and p["base"]["ref"] == "main"]
    if len(pulls) != 1:
        return None, f"commit {source[:7]} isn't the merge of a pull request"
    number, head = pulls[0]["number"], pulls[0]["head"]["sha"]
    issue = gh(f"{api}/issues/{number}")
    opened = app(issue)
    if opened not in (CLAUDE, CHATGPT) or not studio([issue]):
        return None, f"#{number} has no known studio builder"
    if not re.fullmatch("[0-9a-f]{40}", head):
        return None, f"#{number} has no full head SHA"
    commit = gh(f"{api}/git/commits/{head}")
    tree = commit["tree"]["sha"]
    if gh(f"{api}/git/commits/{source}")["tree"]["sha"] != tree:
        return None, f"#{number} was merged onto a newer main, so the merged code isn't exactly what was reviewed"
    comments = studio(every(f"{api}/issues/{number}/comments"))
    if ambiguous(opened, commit.get("message", ""), comments):
        return None, f"#{number} has a writer transfer or unclear authorship"
    if opened == CHATGPT:
        review = verdict([c for c in comments if app(c) == CLAUDE],
                         r"\bClaude\b[^\n]*(?:\bREVIEW\b|\bHOLD\b|\bFAIL\b|\bPARTIAL\b)",
                         f"Claude REVIEW PASS {head}")
    else:
        reviews = studio(every(f"{api}/pulls/{number}/reviews"))
        review = verdict(reviews, r"\bFRESH-EYES\b", f"FRESH-EYES REVIEW: PASS {head}", formal=True)
        if review:
            row = review[1]
            if (row.get("commit_id") != head or row.get("state") not in ("COMMENTED", "APPROVED")
                    or app(row) not in (None, CHATGPT) or not unedited_review(row)):
                review = None
    if not review:
        return None, f"#{number} has no valid independent review on {head}"
    reviewed, evidence = review
    play = verdict([c for c in comments if app(c) == CHATGPT],
                   r"\bVig\b[^\n]*(?:\bRELEASE\b|\bHOLD\b|\bFAIL\b|\bPARTIAL\b)",
                   f"Vig RELEASE PASS {head}, review {evidence['id']}")
    if not play or play[0] <= reviewed:
        return None, f"#{number} needs a later Vig release verdict naming {head} and review {evidence['id']}"
    return [f"pull request: #{number} at {head}, opened through {opened}",
            f"review: PASS {evidence['html_url']}", f"Vig: RELEASE PASS {play[1]['html_url']}",
            f"merged code: exactly the reviewed code, tree {tree}"], ""


if __name__ == "__main__":
    repo = column(sys.argv[1], 1)
    lines, why = cleared(repo, gh(f"duffpowell-commits/{repo}/actions/runs/{int(sys.argv[2])}")["head_sha"])
    if why:
        sys.exit(f"STOP: {why}")
    print("\n".join(lines))
