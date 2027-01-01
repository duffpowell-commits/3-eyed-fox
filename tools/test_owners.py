#!/usr/bin/env python3
"""Repository routing tests. No GitHub, itch or publishing access."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch, call

import build_site
import cleared
import find_new
import game_config

HERE = Path(__file__).resolve().parent
ROW = "alpha | a | x | web | apk | any | one | fixture-studio"
FULL = "fixture-studio/a"


class Owners(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = self.root / "games.txt"
        self.cfg.write_text(ROW + "\n")
        self.tools = self.root / "tools"
        self.tools.mkdir()
        for name in ("game_config.py", "game.sh", "fetch_build.sh"):
            shutil.copy(HERE / name, self.tools)

    def shell(self, *args):
        return subprocess.run(args, cwd=self.root, text=True, capture_output=True,
                              env={"PATH": str(self.tools) + os.pathsep + os.environ["PATH"]})

    def test_defaults(self):
        self.cfg.write_text(ROW + "\nbeta | b | y | web | apk | clean | -\n")
        with patch.object(game_config, "CONFIG", self.cfg):
            self.assertEqual(game_config.game("beta").github, game_config.DEFAULT_OWNER + "/b")
            with patch.object(game_config, "DEFAULT_OWNER", "second-studio"):
                self.assertEqual(game_config.game("beta").github, "second-studio/b")
                self.assertEqual(game_config.game("alpha").github, FULL)
                self.assertEqual(cleared.STUDIO, "duffpowell-commits")

    def test_site_discovery_and_receipt(self):
        with patch.object(game_config, "CONFIG", self.cfg), patch.object(cleared, "gh") as gh:
            self.assertEqual(build_site.games(), [("alpha", FULL, "one")])
            gh.return_value = {"workflow_runs": []}
            find_new.look(game_config.game("alpha"))
            gh.assert_called_once_with(FULL + "/actions/workflows/build.yml/runs?branch=main&event=push&status=success&per_page=20")
            gh.reset_mock()
            sha = "c" * 40
            repo = {"full_name": FULL}
            gh.side_effect = [{"repository": repo, "head_repository": repo, "head_sha": sha}, []]
            self.assertIsNone(cleared.check_run("alpha", 77)[0])
            self.assertEqual(gh.call_args_list, [call(FULL + "/actions/runs/77"), call(FULL + "/commits/" + sha + "/pulls")])
            gh.side_effect = [{"repository": repo, "head_repository": {"full_name": "other/a"}}]
            self.assertIn("does not belong", cleared.check_run("alpha", 77)[1])
            impostor = {"user": {"login": "fixture-studio"}, "body": "Claude REVIEW PASS " + sha}
            trusted = {"user": {"login": "duffpowell-commits"}}
            self.assertEqual(cleared.studio([impostor, trusted]), [trusted])

    def test_check_and_fetch(self):
        listing = self.shell("python3", "tools/game_config.py", "--list")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertEqual(listing.stdout, "alpha fixture-studio/a\n")
        workflow = (HERE.parent / ".github/workflows/check.yml").read_text()
        self.assertIn("python3 tools/game_config.py --list | while read -r game github; do", workflow)
        url = 'repos/$github/actions/workflows/build.yml/runs?branch=main&event=push&status=success&per_page=10'
        self.assertIn('gh api "' + url + '"', workflow)
        self.assertEqual(url.replace("$github", listing.stdout.split()[1]),
                         "repos/fixture-studio/a/actions/workflows/build.yml/runs?branch=main&event=push&status=success&per_page=10")
        fake = self.tools / "gh"
        fake.write_text('#!/bin/sh\nprintf "%s\\n" "$2" > request\nexit 7\n')
        fake.chmod(0o755)
        result = self.shell("tools/fetch_build.sh", "alpha", "77", "out")
        self.assertEqual(result.returncode, 7, result.stderr)
        self.assertEqual((self.root / "request").read_text(), "repos/fixture-studio/a/actions/runs/77\n")
        self.assertEqual(self.shell("tools/game.sh", "alpha", "repo").stdout, "a\n")
        self.assertFalse((self.root / "out").exists())

    def test_reject_before_output(self):
        duplicates = [ROW, ROW.replace("alpha", "beta").replace("one", "two").replace("fixture-studio", "Fixture-Studio"),
                      ROW.replace("alpha", "beta").replace(" | a |", " | b |")]
        invalid = [ROW + " | extra"]
        for bad in ("", "../org", "a/b", "a:b", "-a", "a-", "a--b", "x"*40, "$(touch sentinel)", "a b"):
            invalid.append(ROW.replace("fixture-studio", bad))
        for bad in ("..", "a/b", "-test", "a.git", "x?ref=y", "x;touch sentinel", "x"*101, "a\\b"):
            invalid.append(ROW.replace(" | a |", f" | {bad} |"))
        for bad in ("../alpha", "all", "$(touch sentinel)", "a b", "alpha\tb"):
            invalid.append(ROW.replace("alpha", bad))
        # Keep the valid prefix disjoint so each rejection tests the bad field itself.
        prefix = "gamma | g | z | web | apk | clean | three"
        with patch.object(game_config, "CONFIG", self.cfg):
            with self.assertRaises(SystemExit):
                game_config.game("missing")
            for start, cases in ((ROW, duplicates), (prefix, invalid)):
                for line in cases:
                    with self.subTest(line=line), self.assertRaises(SystemExit):
                        self.cfg.write_text(start + "\n" + line + "\n")
                        game_config.games()
            self.cfg.write_text(ROW + "\n" + ROW.replace(" | a |", " | b |").replace("one", "two"))
            result = self.shell("python3", "tools/game_config.py", "--list")
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertFalse((self.root / "sentinel").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
