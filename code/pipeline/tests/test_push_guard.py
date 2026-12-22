"""Tests for push_guard.py, on throwaway git repositories with made-up files.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import push_guard  # noqa: E402

PRIVATE = "1+someone@users.noreply.github.com"
PERSONAL = "someone@example.com"


class Guard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Someone")
        self.git("config", "user.email", PRIVATE)
        self.commit("a.txt", "first", PRIVATE)
        self.git("update-ref", "refs/remotes/origin/main", "main")  # as if pushed

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args: str, email: str | None = None) -> str:
        env = None
        if email:
            env = dict(os.environ, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_EMAIL=email)
        return subprocess.run(["git", *args], cwd=self.repo, capture_output=True, text=True, check=True, env=env).stdout

    def commit(self, name: str, text: str, email: str, size: int = 0) -> None:
        path = self.repo / name
        path.write_bytes(text.encode() + b"x" * size)
        self.git("add", name)
        self.git("commit", "-q", "-m", f"add {name}", email=email)

    def check(self, **kw):
        return push_guard.problems(self.repo, **kw)

    def test_nothing_to_push(self):
        self.assertEqual(self.check(), (0, []))

    def test_private_commits_pass(self):
        self.commit("b.txt", "second", PRIVATE)
        self.assertEqual(self.check(), (1, []))

    def test_personal_email_refused(self):
        self.commit("b.txt", "second", PERSONAL)
        count, found = self.check()
        self.assertEqual(count, 1)
        self.assertEqual(len(found), 1)  # one line per commit, for author and committer
        self.assertIn(PERSONAL, found[0])

    def test_personal_repo_email_refused(self):
        self.git("config", "user.email", PERSONAL)
        _, found = self.check()
        self.assertTrue(any("user.email" in p for p in found))

    def test_large_file_refused(self):
        self.commit("big.bin", "big", PRIVATE, size=2048)
        _, found = self.check(max_bytes=1024)
        self.assertEqual(len(found), 1)
        self.assertIn("big.bin", found[0])

    def test_large_file_already_pushed_is_not_counted(self):
        self.commit("big.bin", "big", PRIVATE, size=2048)
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.commit("c.txt", "third", PRIVATE)
        self.assertEqual(self.check(max_bytes=1024), (1, []))

    def test_diverged_refused(self):
        self.commit("b.txt", "local", PRIVATE)
        self.git("update-ref", "refs/remotes/origin/main", "main~1")
        self.git("checkout", "-q", "-b", "other", "main~1")
        self.commit("r.txt", "remote", PRIVATE)
        self.git("update-ref", "refs/remotes/origin/main", "other")
        self.git("checkout", "-q", "main")
        _, found = self.check()
        self.assertTrue(any("does not contain" in p for p in found))

    def test_first_push_checks_every_commit(self):
        self.git("update-ref", "-d", "refs/remotes/origin/main")
        self.commit("b.txt", "second", PERSONAL)
        count, found = self.check()
        self.assertEqual(count, 2)
        self.assertEqual(len(found), 1)


if __name__ == "__main__":
    unittest.main()
