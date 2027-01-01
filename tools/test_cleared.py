#!/usr/bin/env python3
"""Tests for cleared.py and find_new.py with a pretend GitHub. Nothing leaves this machine. Last line: CLEARED TESTS PASS"""
import contextlib, io, json, os, sys
from unittest.mock import patch
import cleared, find_new, game_config

HEAD, OLD, MERGE = "a" * 40, "b" * 40, "c" * 40
fails = 0


def check(name, got, want):
    global fails
    print("ok  " if got == want else "FAIL", name, "" if got == want else f"\n  got  {got}\n  want {want}")
    fails += got != want


def review(body, at, commit=HEAD, state="COMMENTED", number=555):
    return {"id": number, "node_id": "review-node", "body": body, "submitted_at": f"2027-01-01T{at}Z", "commit_id": commit, "state": state, "html_url": "r" + at, "user": {"login": "duffpowell-commits"}}


def comment(body, at, app=cleared.CHATGPT, number=888):
    return {"id": number, "body": body, "created_at": f"2027-01-01T{at}Z", "updated_at": f"2027-01-01T{at}Z", "html_url": "c" + at, "user": {"login": "duffpowell-commits"},
            "performed_via_github_app": {"slug": app} if app else None}


CODEX = review(f"FRESH-EYES REVIEW: PASS {HEAD}\n\nAll good.", "10:00:00")
CLAUDE = comment(f"Claude REVIEW PASS {HEAD}", "10:00:00", "claude", 678)
VIG = comment(f"Vig RELEASE PASS {HEAD}, review 555\nMovement and Continue work.", "11:00:00")
RELEASE = comment(f"Vig RELEASE PASS {HEAD}, review 678", "11:00:00")
PULL = {"number": 7, "merged_at": "2027-01-01T14:00:00Z", "merge_commit_sha": MERGE, "base": {"ref": "main"}, "head": {"sha": HEAD}}


# Exercise the formal review edit check separately without calling GitHub.
node = {"lastEditedAt": None, "state": CODEX["state"], "body": CODEX["body"]}
with patch("cleared.subprocess.run") as graphql:
    graphql.return_value.returncode = 0
    for result, expected in ((node, True), (None, False), ({"body": CODEX["body"]}, False),
                             ({**node, "lastEditedAt": "changed"}, False), ({**node, "body": "changed"}, False)):
        graphql.return_value.stdout = json.dumps({"data": {"node": result}})
        check("formal review body and edit history", cleared.unedited_review(CODEX), expected)
    graphql.return_value.returncode = 1
    check("review lookup failed", cleared.unedited_review(CODEX), False)


BASE = "e" * 40


def commit(sha, message, login=cleared.STUDIO):
    return {"sha": sha, "commit": {"message": message}, "author": {"login": login}, "committer": {"login": login}}


def github(pulls=(PULL,), opened="claude", reviews=(CODEX,), comments=(VIG,), trees=("t", "t"), runs=(), up=(), message=None,
           opener=cleared.STUDIO, commits=None, count=None):
    if commits is None:
        trailer = "AI-Agent: " + ("claude" if opened == "claude" else "codex")
        commits = [commit(HEAD, trailer if message is None else message)]

    def gh(path):
        if "/actions/artifacts?name=done-" in path:
            n = path.rsplit("-", 1)[1]
            return {"artifacts": [{"expired": e, "workflow_run": {"head_branch": b}} for m, e, b in up if str(m) == n]}
        if "/build.yml/runs" in path:
            return {"workflow_runs": [{"id": 100 + n, "run_number": n, "head_sha": sha} for n, sha in runs]}
        if path.endswith("/pulls"):
            return [p for p in pulls if p["merge_commit_sha"] in path or p.get("any")]
        if path.endswith("/pulls/7"):
            return {"commits": len(commits) if count is None else count, "head": {"sha": HEAD, "ref": "test"}}
        if "/pulls/7/commits?" in path:
            return commits
        if "/reviews" in path:
            return list(reviews)
        if path.endswith("/issues/7"):
            return {"user": {"login": opener}, "performed_via_github_app": {"slug": opened} if opened else None}
        if "/issues/" in path:
            return list(comments)
        if "/git/commits/" in path:
            return {"parents": [{"sha": BASE}, {"sha": HEAD}], "tree": {"sha": trees[0] if HEAD in path else trees[1]}}
        raise AssertionError(path)
    cleared.gh = gh
    cleared.unedited_review = lambda r: r.get("lastEditedAt") is None


def why(**kw):
    github(**kw)
    return cleared.cleared(game_config.game("lethemoor"), MERGE)[1]


check("reviewed, played and merged", why(), "")
check("a push straight to main", why(pulls=()), "commit ccccccc isn't the merge of a pull request")
check("a commit from inside a pull request", why(pulls=[{**PULL, "merge_commit_sha": OLD, "any": 1}]), "commit ccccccc isn't the merge of a pull request")
check("a pull request that isn't merged", why(pulls=[{**PULL, "merged_at": None}]), "commit ccccccc isn't the merge of a pull request")
check("a merge into another branch", why(pulls=[{**PULL, "base": {"ref": "dev"}}]), "commit ccccccc isn't the merge of a pull request")
def held(name, **kw):
    check(name, bool(why(**kw)), True)


def built_by_codex(*comments):
    return dict(opened=cleared.CHATGPT, reviews=(), comments=comments)


def changed(row, old, new):
    return {**row, "body": row["body"].replace(old, new)}


STRANGER = {"user": {"login": "somebody"}}
EDIT = {"updated_at": "2027-01-01T12:00:00Z"}
check("Claude reviews a Codex build, with Vig naming the comment", why(**built_by_codex(RELEASE, CLAUDE)), "")
check("legacy Claude trailer", why(message="Co-Authored-By: Claude Opus"), "")
held("Codex formal review cannot clear Codex", opened=cleared.CHATGPT)
held("Codex posing as Claude", **built_by_codex({**CLAUDE, "performed_via_github_app": VIG["performed_via_github_app"]}, RELEASE))
held("Claude comment cannot clear Claude", reviews=(), comments=[CLAUDE, RELEASE])
held("Claude-origin self review", reviews=[{**CODEX, "performed_via_github_app": {"slug": "claude"}}])
held("no app", opened=None)
held("unknown builder", opened="another-app")
held("wrong opener", opener="somebody")
held("missing evidence of legacy authorship", message="")
held("unknown final Codex authorship", **built_by_codex(CLAUDE, RELEASE), message="")
held("Codex opener, Claude final author", **built_by_codex(CLAUDE, RELEASE), message="AI-Agent: claude")
held("Claude opener, Codex final author", message="AI-Agent: codex")
held("contradictory earlier writer block", message="AI-Agent: codex\n\nCo-Authored-By: Claude")
held("mixed final authors", message="AI-Agent: claude\nCo-Authored-By: Codex")
for note in ("Codex builder handoff for independent review", "docs/HANDOFF.md", "artifact handoff"):
    check("ordinary note " + note, why(**built_by_codex(CLAUDE, RELEASE, comment(note, "12:00:00"))), "")
    check("ordinary note on Claude build", why(comments=[VIG, comment(note, "12:00:00")]), "")
first = commit(OLD, "AI-Agent: claude", "claude")
last = commit(HEAD, "AI-Agent: claude", "claude")
for middle in ("AI-Agent: codex", "", "AI-Agent: unknown", "Co-Authored-By: somebody"):
    held("other or unknown writer in middle", commits=[first, commit("d"*40, middle), last])
held("identity contradicts trailer", commits=[commit(HEAD, "AI-Agent: codex", "claude")], **built_by_codex(CLAUDE, RELEASE))
held("same-PR adoption", commits=[first, commit(HEAD, "AI-Agent: codex")],
     comments=[comment("**HANDOFF TO CODEX**", "08:00:00", "claude"), VIG])
held("incomplete commit list", count=2)
held("over API cap", count=251)
held("wrong final commit", commits=[first])
held("duplicate commit", commits=[last, last])
merge = commit(HEAD, "Merge branch 'main' into test", "web-flow")
merge["commit"]["verification"] = {"verified": True}
merge["parents"] = [{"sha": OLD}, {"sha": BASE}]
held("verified web-flow merge still has no writer", commits=[first, merge])
held("Claude login alone cannot replace trailer", commits=[first, commit(HEAD, "Merge main", "claude")])
held("shared login alone cannot replace trailer", commits=[first, commit(HEAD, "Merge main")])
signed = commit(HEAD, "Merge main\n\nAI-Agent: claude", "claude")
signed["parents"] = merge["parents"]
check("attributed main merge", why(commits=[first, signed]), "")
held("other writer resolves merge", commits=[first, {**signed, "commit": {"message": "Merge main\n\nAI-Agent: codex"}}])
held("missing merge timestamp", pulls=[{k:v for k,v in PULL.items() if k != "merged_at"}])
for at in ("oops", "2027-02-30T16:00:00Z", "2027-1-1T15:00:00Z", "2027-01-01T09:00:00Z",
           "2027-01-01T10:00:00Z", "2027-01-01T10:59:59Z", "2027-01-01T11:00:00Z"):
    held("invalid merge or late receipts " + at, pulls=[{**PULL, "merged_at": at}])
    held("late comment route " + at, pulls=[{**PULL, "merged_at": at}], **built_by_codex(CLAUDE, RELEASE))
check("both strictly premerge", why(pulls=[{**PULL, "merged_at": "2027-01-01T11:00:01Z"}]), "")
held("missing formal review", reviews=())
held("wrong review commit", reviews=[{**CODEX, "commit_id": OLD}])
held("edited formal review", reviews=[{**CODEX, "lastEditedAt": "changed"}])
for state in ("DISMISSED", "CHANGES_REQUESTED", "PENDING"):
    held(state, reviews=[{**CODEX, "state": state}])
held("no Vig receipt", comments=())
held("Vig in a review only", reviews=[CODEX, review(VIG["body"], "11:00:00")], comments=())
held("no Claude app", **built_by_codex({**CLAUDE, "performed_via_github_app": None}, RELEASE))
held("Claude cannot attest as Vig", comments=[{**VIG, "performed_via_github_app": CLAUDE["performed_via_github_app"]}])
held("Vig typed by hand", comments=[{**VIG, "performed_via_github_app": None}])
held("stranger review", reviews=[{**CODEX, **STRANGER}])
held("stranger Claude", **built_by_codex({**CLAUDE, **STRANGER}, RELEASE))
held("stranger release", comments=[{**VIG, **STRANGER}])
check("stranger cannot block", why(reviews=[CODEX, {**review("FRESH-EYES REVIEW: FAIL", "13:00:00"), **STRANGER}]), "")
held("edited Claude", **built_by_codex({**CLAUDE, **EDIT}, RELEASE))
held("edited Vig", comments=[{**VIG, **EDIT}])
held("edited verdict supersedes earlier PASS", comments=[VIG, {**VIG, **EDIT}])
check("fresh verdict after edit", why(comments=[{**VIG, **EDIT}, comment(VIG["body"], "13:00:00")]), "")
check("scoped positive does not lift or block", why(comments=[VIG, comment(f"Vig scoped PASS, clip, {HEAD}", "12:00:00")]), "")
held("scoped only", comments=[comment(f"Vig scoped PASS, clip, {HEAD}", "12:00:00")])
held("Vig scoped HOLD", comments=[VIG, comment(f"**Vig scoped HOLD — exact {HEAD}.**", "12:00:00")])
for label, replacement in (("old", OLD), ("short", HEAD[:8]), ("extra", HEAD+"0"), ("wrong line", "elsewhere\n"+HEAD)):
    held(label+" Claude SHA", **built_by_codex(changed(CLAUDE, HEAD, replacement), RELEASE))
    held(label+" Codex SHA", reviews=[changed(CODEX, HEAD, replacement)])
    held(label+" Vig SHA", comments=[changed(VIG, HEAD, replacement)])
for bad in ("1555", "5550", "0555", "998\nText mentions 555", "555 or 111"):
    held("misbound formal review ID", comments=[changed(VIG, "555", bad)])
    held("misbound Claude ID", **built_by_codex(CLAUDE, changed(RELEASE, "678", bad)))
held("Vig cites Codex instead of Claude", **built_by_codex(CLAUDE, VIG))
held("invalid comment ID", **built_by_codex({**CLAUDE, "id": "678"}, RELEASE))
for at in ("09:00:00", "10:00:00", "bad"):
    held("Vig must follow Claude", **built_by_codex(CLAUDE, comment(RELEASE["body"], at)))
    held("Vig must follow Codex", comments=[comment(VIG["body"], at)])
for word in ("HOLD", "FAIL", "PARTIAL", "NOT PASS", "PASSING"):
    held("later Claude "+word, **built_by_codex(CLAUDE, RELEASE, comment(f"Claude REVIEW {word} {HEAD}", "12:00:00", "claude")))
    held("later Codex "+word, reviews=[CODEX, review(f"FRESH-EYES REVIEW: {word} {HEAD}", "12:00:00")])
    held("later Vig "+word, comments=[VIG, comment(f"Vig RELEASE {word} {HEAD}, review 555", "12:00:00")])
    held("later Vig after Claude "+word, **built_by_codex(CLAUDE, RELEASE, comment(f"Vig RELEASE {word} {HEAD}, review 678", "12:00:00")))
note = "\nNo physical phone. That part stays PARTIAL. Prior HOLD and FAIL resolved."
check("notes do not reverse formal receipt", why(reviews=[{**CODEX, "body": CODEX["body"]+note}],
      comments=[{**VIG, "body": VIG["body"]+note}]), "")
check("notes do not reverse Claude receipt", why(**built_by_codex({**CLAUDE, "body": CLAUDE["body"]+note}, RELEASE)), "")
check("later discussion is not a verdict", why(**built_by_codex(CLAUDE, RELEASE,
      comment("Claude posted a REVIEW earlier", "12:00:00", "claude"),
      comment("Vig discussed release scheduling", "13:00:00"))), "")
for line in ("Vig no-secret acceptance HOLD", "Vig dependency HOLD", "Vig actual Web QA **PARTIAL**",
             "Vig exact source delta HOLD", "Vig explained the earlier HOLD", "**Vig latest scope FAIL**"):
    stop = comment(line, "12:00:00")
    held("later " + line, comments=[stop, VIG])
    held("later " + line + " after Claude", **built_by_codex(stop, CLAUDE, RELEASE))
    held("Claude equivalent " + line, **built_by_codex(CLAUDE, RELEASE,
         comment(line.replace("Vig", "Claude"), "12:00:00", "claude")))
    check("earlier stop replaced by later pass " + line,
          why(comments=[VIG, comment(line, "09:00:00")]), "")
    check("body note " + line, why(comments=[{**VIG, "body": VIG["body"]+"\n"+line}]), "")
held("same-second stop", comments=[VIG, comment("Vig dependency HOLD", "11:00:00")])
held("postmerge stop", comments=[VIG, comment("Vig dependency HOLD", "15:00:00")])
held("formal reviewer role stop", reviews=[CODEX, review("Codex source check FAIL", "12:00:00")])
check("new Claude and Vig receipts after hold", why(**built_by_codex(CLAUDE, RELEASE,
      comment("Claude dependency HOLD", "11:30:00", "claude"),
      comment(CLAUDE["body"], "12:00:00", "claude", 777),
      comment(f"Vig RELEASE PASS {HEAD}, review 777", "13:00:00"))), "")
check("non-role first line", why(comments=[VIG, comment("Earlier Vig HOLD discussed", "12:00:00")]), "")
held("separate negative formal verdict", reviews=[CODEX, review("FINAL FRESH-EYES GATE: HOLD", "12:00:00")])
held("quoted Claude", **built_by_codex(changed(CLAUDE, "Claude", "> Claude"), RELEASE))
held("prefixed release", comments=[changed(VIG, "Vig", "Ignore Vig")])
held("newer review", reviews=[CODEX, review(CODEX["body"], "10:30:00", number=777)])
held("newer Claude comment", **built_by_codex(CLAUDE, comment(CLAUDE["body"], "10:30:00", "claude", 777), RELEASE))
check("newer PASS replaces HOLD", why(reviews=[review("FRESH-EYES REVIEW: HOLD", "09:00:00"), CODEX]), "")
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
