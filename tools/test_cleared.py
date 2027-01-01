#!/usr/bin/env python3
"""Tests for cleared.py and find_new.py with a pretend GitHub. Nothing leaves this machine. Last line: CLEARED TESTS PASS"""
import contextlib, io, json, os, sys
import cleared, find_new

HEAD, OLD, MERGE = "a" * 40, "b" * 40, "c" * 40
fails = 0


def check(name, got, want):
    global fails
    print("ok  " if got == want else "FAIL", name, "" if got == want else f"\n  got  {got}\n  want {want}")
    fails += got != want


def review(body, at, commit=HEAD, state="COMMENTED", number=555):
    return {"id": number, "body": body, "submitted_at": f"2027-01-01T{at}Z", "commit_id": commit, "state": state, "html_url": "r" + at, "user": {"login": "duffpowell-commits"}}


def comment(body, at, app="chatgpt-codex-connector"):
    return {"body": body, "created_at": f"2027-01-01T{at}Z", "updated_at": f"2027-01-01T{at}Z", "html_url": "c" + at, "user": {"login": "duffpowell-commits"},
            "performed_via_github_app": {"slug": app} if app else None}


CODEX = review("FRESH-EYES REVIEW: PASS aaaaaaa\n\nAll good.", "10:00:00")
VIG = comment(f"**Vig RELEASE PASS — B77 exact {HEAD}, review 555.** Movement and Continue work.", "11:00:00")
PULL = {"number": 7, "merged_at": "x", "merge_commit_sha": MERGE, "base": {"ref": "main"}, "head": {"sha": HEAD}}


def github(pulls=(PULL,), opened="claude", reviews=(CODEX,), comments=(VIG,), trees=("t", "t"), runs=(), up=()):
    def gh(path):
        if "/actions/artifacts?name=done-" in path:
            n = path.rsplit("-", 1)[1]
            return {"artifacts": [{"expired": e, "workflow_run": {"head_branch": b}} for m, e, b in up if str(m) == n]}
        if "/build.yml/runs" in path:
            return {"workflow_runs": [{"id": 100 + n, "run_number": n, "head_sha": sha} for n, sha in runs]}
        if path.endswith("/pulls"):
            return [p for p in pulls if p["merge_commit_sha"] in path or p.get("any")]
        if "/reviews" in path:
            return list(reviews)
        if path.endswith("/issues/7"):
            return {"performed_via_github_app": {"slug": opened} if opened else None}
        if "/issues/" in path:
            return list(comments)
        if "/git/commits/" in path:
            return {"tree": {"sha": trees[0] if HEAD in path else trees[1]}}
        raise AssertionError(path)
    cleared.gh = gh


def why(**kw):
    github(**kw)
    return cleared.cleared("x", MERGE)[1]


check("reviewed, played and merged", why(), "")
check("a push straight to main", why(pulls=()), "commit ccccccc isn't the merge of a pull request")
check("a commit from inside a pull request", why(pulls=[{**PULL, "merge_commit_sha": OLD, "any": 1}]), "commit ccccccc isn't the merge of a pull request")
check("a pull request that isn't merged", why(pulls=[{**PULL, "merged_at": None}]), "commit ccccccc isn't the merge of a pull request")
check("a merge into another branch", why(pulls=[{**PULL, "base": {"ref": "dev"}}]), "commit ccccccc isn't the merge of a pull request")
check("no review", why(reviews=()), "#7 has no review verdict on its final commit aaaaaaa")
check("a review of an older commit", why(reviews=[review(CODEX["body"], "10:00:00", OLD)]), "#7 has no review verdict on its final commit aaaaaaa")
check("a dismissed review", why(reviews=[{**CODEX, "state": "DISMISSED"}]), "#7 has no review verdict on its final commit aaaaaaa")
check("a pass that isn't the final one", why(reviews=[review("CODEX DELTA REVIEW: PASS aaaaaaa", "10:00:00")]), "#7 has no review verdict on its final commit aaaaaaa")
check("a hold after the pass", why(reviews=[CODEX, review("FRESH-EYES REVIEW: HOLD aaaaaaa", "12:00:00")]), "the last review verdict on #7 at aaaaaaa is HOLD")
check("a pass after the hold", why(reviews=[review("FRESH-EYES REVIEW: FAIL", "09:00:00"), CODEX]), "")
check("the other way Codex writes it", why(reviews=[review("FRESH-EYES PASS — FINAL — aaaaaaa / build 77", "10:00:00")]), "")
check("source pass, final gate on hold", why(reviews=[review("SCOPED REVIEW: PASS\nFINAL FRESH-EYES GATE: HOLD", "10:00:00")]), "the last review verdict on #7 at aaaaaaa is HOLD")
check("no play by Vig", why(comments=()), "#7 has no Vig release verdict on its final commit aaaaaaa")
check("Vig played an older commit", why(comments=[comment(VIG["body"].replace(HEAD, OLD), "11:00:00")]), "#7 has no Vig release verdict on its final commit aaaaaaa")
check("Vig names the commit only in short", why(comments=[comment("Vig PASS aaaaaaa", "11:00:00")]), "#7 has no Vig release verdict on its final commit aaaaaaa")
check("a pass that only covers a part", why(comments=[comment(f"Vig scoped PASS, icon only, exact {HEAD}, review 555", "11:00:00")]), "#7 has no Vig release verdict on its final commit aaaaaaa")
check("  and one after the release pass takes nothing back", why(comments=[VIG, comment(f"Vig scoped PASS, clip, {HEAD}", "12:00:00")]), "")
check("a release pass that doesn't name its review", why(comments=[comment(f"Vig RELEASE PASS {HEAD}", "11:00:00")]), "Vig's release pass on #7 doesn't name the review it goes by, 555")
check("a newer review than the one it names", why(reviews=[CODEX, review("FRESH-EYES REVIEW: PASS", "12:00:00", number=777)]), "Vig's release pass on #7 doesn't name the review it goes by, 777")
check("ChatGPT's own build", why(opened="chatgpt-codex-connector"), "#7 was opened through ChatGPT, so its own pass can't count as somebody else's")
check("a pull request opened by hand", why(opened=None), "#7 was opened through no known app, so a pass can't count as somebody else's")
check("somebody else writes about Vig", why(comments=[comment(f"Waiting for Vig's PASS at {HEAD}", "11:00:00")]), "#7 has no Vig release verdict on its final commit aaaaaaa")
check("Vig's hold after a pass", why(comments=[VIG, comment(f"**Vig scoped HOLD — exact {HEAD}.** Real progress, a PASS is near.", "12:00:00")]), "the last Vig release verdict on #7 at aaaaaaa is HOLD")
NO_VIG = "#7 has no Vig release verdict on its final commit aaaaaaa"
check("the builder writes Vig's pass itself", why(comments=[comment(VIG["body"], "11:00:00", "claude")]), NO_VIG)
check("Vig's pass typed by hand", why(comments=[comment(VIG["body"], "11:00:00", None)]), NO_VIG)
check("Vig's pass in a review, where GitHub doesn't say who wrote it", why(comments=(), reviews=[CODEX, review(VIG["body"], "11:00:00")]), NO_VIG)
check("Vig's comment changed afterwards", why(comments=[{**VIG, "updated_at": "2027-01-01T12:00:00Z"}]), "the last Vig release verdict on #7 at aaaaaaa is in a comment that was edited afterwards, so it needs a fresh one")
check("  and a fresh one clears it", why(comments=[{**VIG, "updated_at": "2027-01-01T12:00:00Z"}, comment(VIG["body"], "13:00:00")]), "")
check("the builder can't lift Vig's hold", why(comments=[comment(f"Vig HOLD {HEAD}", "11:00:00"), comment(VIG["body"], "12:00:00", "claude")]), "the last Vig release verdict on #7 at aaaaaaa is HOLD")
STRANGER = {"user": {"login": "somebody"}}
check("a stranger's review", why(reviews=[{**CODEX, **STRANGER}]), "#7 has no review verdict on its final commit aaaaaaa")
check("a stranger's play verdict", why(comments=[{**VIG, **STRANGER}]), "#7 has no Vig release verdict on its final commit aaaaaaa")
check("a stranger can't block a build either", why(reviews=[CODEX, {**review("FRESH-EYES REVIEW: FAIL", "13:00:00"), **STRANGER}]), "")
check("merged onto a newer main", why(trees=("t", "u")), "#7 was merged onto a newer main, so the merged code isn't exactly what was reviewed")

os.environ["GITHUB_REPOSITORY"] = "x/y"


def found(**kw):
    github(**kw)
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        find_new.main("lethemoor")
    got = json.loads(out.getvalue())
    return [n["build"] for n in got["new"]], [h["build"] for h in got["held"]]


OK, DIRECT = MERGE, "d" * 40
check("the newest cleared build goes up", found(runs=[(5, OK), (6, OK)]), ([6], []))
check("a newer build pushed straight to main is held, and no older one goes up instead", found(runs=[(6, DIRECT), (5, OK)]), ([], [6]))
check("a build that is up", found(runs=[(6, OK), (5, OK)], up=[(6, False, "main")]), ([], []))
check("a pull request can't say a build is up", found(runs=[(6, OK)], up=[(6, False, "x")]), ([6], []))
check("a note that expired", found(runs=[(6, OK)], up=[(6, True, "main")]), ([6], []))
check("no green build", found(), ([], [0]))
try:
    find_new.main("duff-quest")
    check("a game that isn't listed", "no stop", "stop")
except SystemExit as e:
    check("a game that isn't listed", str(e), "STOP: duff-quest has no complete line in games.txt")
if fails:
    sys.exit(f"{fails} CLEARED TESTS FAILED")
print("CLEARED TESTS PASS")
