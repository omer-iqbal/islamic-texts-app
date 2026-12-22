"""Checks the commits about to be pushed to GitHub (the public repository).

Run by `check.ps1 -Phone` just before it pushes `main`, and only after every
other step passed. Exit code 0 when the push may go ahead, 1 when it may not.

Refuses when, in the commits on `main` that `origin/main` doesn't have yet:
- an author or committer email is not a GitHub private address
  (`...@users.noreply.github.com`): the user's own address must stay private;
- a file is over 50 MB (GitHub warns at 50 MB and refuses over 100 MB).
Also refuses when this repository's `user.email` is not a private address,
and when `main` does not contain `origin/main` (the push would be refused).

Prints counts and paths only, never file contents.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PRIVATE_SUFFIX = "@users.noreply.github.com"
MAX_BYTES = 50 * 1024 * 1024


def git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8")
    if check and done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {done.stderr.strip()}")
    return done.stdout


def problems(repo: Path, branch: str = "main", remote: str = "origin/main", max_bytes: int = MAX_BYTES) -> tuple[int, list[str]]:
    """Returns (number of commits to push, problems found)."""
    found: list[str] = []
    email = git(repo, "config", "user.email", check=False).strip()
    if not email.endswith(PRIVATE_SUFFIX):
        found.append(f"user.email of this repository is not a GitHub private address: {email or '(none)'}")
    has_remote = git(repo, "rev-parse", "--verify", "--quiet", remote, check=False).strip() != ""
    if has_remote and subprocess.run(["git", "merge-base", "--is-ancestor", remote, branch], cwd=repo).returncode != 0:
        found.append(f"{branch} does not contain {remote}: the push would be refused")
    span = f"{remote}..{branch}" if has_remote else branch
    commits = [c for c in git(repo, "rev-list", span).split() if c]
    for line in git(repo, "log", "--format=%h %ae %ce", span).splitlines():
        short, *emails = line.split()
        bad = sorted({e for e in emails if not e.endswith(PRIVATE_SUFFIX)})
        if bad:
            found.append(f"commit {short}: email is not a GitHub private address: {', '.join(bad)}")
    if commits:
        objects = git(repo, "rev-list", "--objects", span, *[f"^{remote}"] if has_remote else [])
        paths = {}
        for line in objects.splitlines():
            sha, _, path = line.partition(" ")
            if path:
                paths[sha] = path
        if paths:
            sizes = subprocess.run(
                ["git", "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
                cwd=repo, input="\n".join(paths) + "\n", capture_output=True, text=True, check=True,
            ).stdout
            for line in sizes.splitlines():
                sha, kind, size = line.split()
                if kind == "blob" and int(size) > max_bytes:
                    found.append(f"file over {max_bytes // (1024 * 1024)} MB: {paths[sha]} ({int(size) // (1024 * 1024)} MB)")
    return len(commits), found


def main() -> int:
    repo = Path(__file__).resolve().parents[2]
    count, found = problems(repo)
    for p in found:
        print(("REFUSED: " + p).encode("ascii", "backslashreplace").decode("ascii"))
    print(f"commits to push: {count}; problems: {len(found)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
