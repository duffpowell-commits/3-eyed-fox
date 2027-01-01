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
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return None


def verdict(rows, marker, expected, formal=False):
    """Keep malformed and edited verdicts in the ordering. Never fall back to an older PASS."""
    candidates = []
    for row in rows:
        body = row.get("body") or ""
        if not re.match(marker, body.split("\n", 1)[0], re.I):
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
            or type(row.get("id")) is not int or row["id"] <= 0):
        return None
    return when, row


def writers(message):
    """Read the final trailer block. A missing or unfamiliar writer cannot establish ownership."""
    trailers = re.split(r"\n[ \t]*\n", message.strip().replace("\r\n", "\n"))[-1]
    names = set()
    if not re.search(r"^(?:AI-Agent|Co-Authored-By):", trailers, re.I | re.M):
        return names
    # A conflicting declaration in an earlier block must not be hidden by
    # a matching final co-author trailer.
    for line in message.splitlines():
        key, _, value = line.strip().partition(":")
        if key.lower() == "ai-agent":
            names.add(value.strip().lower())
        elif key.lower() == "co-authored-by":
            name = re.match(r"\s*(Claude|Codex|ChatGPT)\b", value, re.I)
            if not name:
                names.add("unknown")
            else:
                names.add("claude" if name[1].lower() == "claude" else "codex")
    return names


def main_update(api, row, previous, merged, head, branch):
    """Only a verified GitHub main update can omit a writer. Check topology against frozen premerge main."""
    parents = row.get("parents", [])
    merge_parents = merged.get("parents", [])
    if (len(parents) != 2 or not previous or parents[0]["sha"] != previous
            or len(merge_parents) != 2 or merge_parents[1]["sha"] != head
            or (row.get("committer") or {}).get("login") != "web-flow"
            or row["commit"].get("verification", {}).get("verified") is not True
            or not branch or row["commit"]["message"].strip() != f"Merge branch 'main' into {branch}"):
        return False
    incoming, base = parents[1]["sha"], merge_parents[0]["sha"]
    return incoming == base or gh(f"{api}/compare/{incoming}...{base}")["status"] == "ahead"


def consistent_writers(api, number, opened, head, merged):
    detail = gh(f"{api}/pulls/{number}")
    count = detail.get("commits")
    # GitHub caps this endpoint at 250. Never classify a truncated history.
    if type(count) is not int or not 1 <= count <= 250 or detail["head"]["sha"] != head:
        return False
    commits = every(f"{api}/pulls/{number}/commits")
    if len(commits) != count or len({c["sha"] for c in commits}) != count or commits[-1]["sha"] != head:
        return False
    expected = "claude" if opened == CLAUDE else "codex"
    previous = None
    for row in commits:
        names = writers(row["commit"]["message"])
        if names:
            if names != {expected}:
                return False
            # Cross-check the GitHub identities where they distinguish the apps.
            allowed = {STUDIO, "claude"} if opened == CLAUDE else {STUDIO, CHATGPT, CHATGPT + "[bot]"}
            if any((row.get(k) or {}).get("login") not in allowed for k in ("author", "committer")):
                return False
        elif not main_update(api, row, previous, merged, head, detail["head"]["ref"]):
            return False
        previous = row["sha"]
    return True


def cleared(repo, source):
    """(receipt lines, "") or (None, why not)"""
    api = f"duffpowell-commits/{repo}"
    pulls = [p for p in gh(f"{api}/commits/{source}/pulls") if p.get("merged_at") and p["merge_commit_sha"] == source and p["base"]["ref"] == "main"]
    if len(pulls) != 1:
        return None, f"commit {source[:7]} isn't the merge of a pull request"
    number, head = pulls[0]["number"], pulls[0]["head"]["sha"]
    merged_at = timestamp(pulls[0]["merged_at"])
    if not merged_at:
        return None, f"#{number} has no valid merge time"
    issue = gh(f"{api}/issues/{number}")
    opened = app(issue)
    if opened not in (CLAUDE, CHATGPT) or not studio([issue]):
        return None, f"#{number} has no known studio builder"
    if not re.fullmatch("[0-9a-f]{40}", head):
        return None, f"#{number} has no full head SHA"
    commit = gh(f"{api}/git/commits/{head}")
    tree = commit["tree"]["sha"]
    merged = gh(f"{api}/git/commits/{source}")
    if merged["tree"]["sha"] != tree:
        return None, f"#{number} was merged onto a newer main, so the merged code isn't exactly what was reviewed"
    comments = studio(every(f"{api}/issues/{number}/comments"))
    if not consistent_writers(api, number, opened, head, merged):
        return None, f"#{number} has a writer transfer or unclear authorship"
    if opened == CHATGPT:
        review = verdict([c for c in comments if app(c) == CLAUDE],
                         r"[\s*>#_-]*Claude\s+(?:REVIEW|HOLD|FAIL|PARTIAL)\b",
                         f"Claude REVIEW PASS {head}")
    else:
        reviews = studio(every(f"{api}/pulls/{number}/reviews"))
        review = verdict(reviews, r"[\s*>#_-]*(?:FINAL\s+)?FRESH-EYES\b", f"FRESH-EYES REVIEW: PASS {head}", formal=True)
        if review:
            row = review[1]
            if (row.get("commit_id") != head or row.get("state") not in ("COMMENTED", "APPROVED")
                    or app(row) not in (None, CHATGPT) or not unedited_review(row)):
                review = None
    if not review:
        return None, f"#{number} has no valid independent review on {head}"
    reviewed, evidence = review
    play = verdict([c for c in comments if app(c) == CHATGPT],
                   r"[\s*>#_-]*Vig\s+(?:RELEASE\b|(?:scoped\s+)?(?:HOLD|FAIL|PARTIAL)\b)",
                   f"Vig RELEASE PASS {head}, review {evidence['id']}")
    if not play or play[0] <= reviewed:
        return None, f"#{number} needs a later Vig release verdict naming {head} and review {evidence['id']}"
    if play[0] >= merged_at:
        return None, f"#{number} needs review and Vig release strictly before merge"
    return [f"pull request: #{number} at {head}, opened through {opened}",
            f"review: PASS {evidence['html_url']}", f"Vig: RELEASE PASS {play[1]['html_url']}",
            f"merged code: exactly the reviewed code, tree {tree}"], ""


if __name__ == "__main__":
    repo = column(sys.argv[1], 1)
    lines, why = cleared(repo, gh(f"duffpowell-commits/{repo}/actions/runs/{int(sys.argv[2])}")["head_sha"])
    if why:
        sys.exit(f"STOP: {why}")
    print("\n".join(lines))
