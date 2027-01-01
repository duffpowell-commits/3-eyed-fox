#!/usr/bin/env python3
"""Finds the builds that should go up now. Usage: tools/find_new.py all|<page in games.txt>      Needs gh and GITHUB_REPOSITORY.

For each game it takes the newest green main run of its build.yml and no older one. It goes up when it isn't up already and the studio's own
review and play have cleared it (tools/cleared.py). A build that isn't cleared never goes up, and is named on stderr.
A build that is up left an artifact named done-<page>-<build> on a main run of this repo.
Prints {"new": [{"page", "run", "build", "site"}], "held": [{"page", "build", "why"}]} as one JSON line.
"""
import json, os, sys
import cleared


def is_up(page, build):
    found = cleared.gh(f"{os.environ['GITHUB_REPOSITORY']}/actions/artifacts?name=done-{page}-{build}")["artifacts"]
    return any(not a["expired"] and a["workflow_run"]["head_branch"] == "main" for a in found)


def look(page):
    repo, site = cleared.column(page, 1), cleared.column(page, 6)
    runs = cleared.gh(f"duffpowell-commits/{repo}/actions/workflows/build.yml/runs?branch=main&event=push&status=success&per_page=20")["workflow_runs"]
    if not runs:
        return None, {"page": page, "build": 0, "why": "there is no green main build"}
    run = max(runs, key=lambda r: r["run_number"])
    build = run["run_number"]
    if is_up(page, build):
        return None, None
    lines, why = cleared.cleared(repo, run["head_sha"])
    if not lines:
        return None, {"page": page, "build": build, "why": why}
    return {"page": page, "run": run["id"], "build": build, "site": site}, None


def main(which):
    lines = (cleared.ROOT / "games.txt").read_text().splitlines()
    pages = [l.split("|")[0].strip() for l in lines if l.strip() and l[0] != "#"] if which == "all" else [which]
    new, held = zip(*(look(page) for page in pages))
    out = {"new": [n for n in new if n], "held": [h for h in held if h]}
    for n in out["new"]:
        print(f"{n['page']}: build {n['build']} is cleared and new", file=sys.stderr)
    for h in out["held"]:
        print(f"{h['page']}: build {h['build']} is held, {h['why']}", file=sys.stderr)
    print(json.dumps(out))


if __name__ == "__main__":
    # The existing PR dry run uses this entry point. Exercise GitHub's
    # cross-repository review lookup there only, never in the publisher.
    if os.getenv("GITHUB_EVENT_NAME") == "pull_request" and os.getenv("GITHUB_JOB") == "dry-run":
        sample = cleared.gh("duffpowell-commits/hunter/pulls/64/reviews/6584616699")
        if not cleared.unedited_review(sample):
            sys.exit("STOP: could not verify the formal review through GitHub GraphQL")
        print("GraphQL verified unedited formal review hunter#64/6584616699", file=sys.stderr)
    main(sys.argv[1])
