"""Fail if any commit's author or committer is not a no-reply address, or a commit message
starts with a banned word ("fix", "wip", "update").

Allowed: the owner's GitHub no-reply address, and GitHub's own web-flow committer
(noreply@github.com), which GitHub uses when a pull request is merged on the website.

Usage: python scripts/check_commits.py [revision-range]   (default: all of HEAD's history)
"""

from __future__ import annotations

import re
import subprocess
import sys

OWNER_NOREPLY = "296997766+tomblackman22-lgtm@users.noreply.github.com"
ALLOWED = {OWNER_NOREPLY, "noreply@github.com"}
BANNED_START = re.compile(r"^(fix|wip|update)\b", re.I)
SEP = "\x1f"


def commits(rev: str) -> list[tuple[str, str, str, str]]:
    fmt = SEP.join(["%H", "%ae", "%ce", "%s"])
    out = subprocess.run(["git", "log", f"--format={fmt}", rev], capture_output=True, text=True, check=True).stdout
    return [tuple(line.split(SEP)) for line in out.splitlines() if line]


def problems(rows) -> list[str]:
    bad = []
    for sha, ae, ce, subj in rows:
        if ae not in ALLOWED:
            bad.append(f"{sha[:7]}: author email is not a no-reply address")
        if ce not in ALLOWED:
            bad.append(f"{sha[:7]}: committer email is not a no-reply address")
        if BANNED_START.match(subj):
            bad.append(f"{sha[:7]}: message starts with a banned word: {subj!r}")
    return bad


def main(argv: list[str]) -> int:
    rows = commits(argv[0] if argv else "HEAD")
    bad = problems(rows)
    for b in bad:
        print(b)
    print(f"check_commits: {len(rows)} commits, {len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
