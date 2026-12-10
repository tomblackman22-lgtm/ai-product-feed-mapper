"""Fail if any tracked file contains personal details.

Checks:
1. Any email address not on the allow-list (catches a personal address without naming it here).
2. Windows user-profile paths.
3. Owner-supplied literal patterns (e.g. an employer's name) from the PERSONAL_PATTERNS
   environment variable, one per line, matched as whole words and case-sensitively, so a
   company name that is also an ordinary word only matches in the owner's exact spelling.
   In CI the patterns come from an encrypted repository secret, so they never appear in the repo.

Usage: python scripts/check_personal.py [--require-patterns] [--history] [paths...]

--history checks every file version and every commit message in the whole git history instead of
the working tree, so something removed in a later commit still fails.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ALLOWED_EMAIL = re.compile(
    r"(@users\.noreply\.github\.com|^noreply@github\.com|^noreply@anthropic\.com"
    r"|@example\.(com|org|net)|@[a-z0-9.-]+\.test)$",
    re.I,
)
# Built so this file does not match itself: drive letter, colon, slash(es), "Users", slash.
WIN_PATH = re.compile(r"\b[A-Za-z]:(\\\\|\\|/)+" + "Us" + r"ers(\\\\|\\|/)", re.I)


def tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, check=True).stdout
    return [p for p in out.split("\0") if p]


def history_texts() -> list[tuple[str, str]]:
    """Every distinct file version and every commit message in the history, as (label, text)."""
    git = ["git", "-c", "core.quotepath=off"]
    objs = subprocess.run([*git, "rev-list", "--objects", "--all"], capture_output=True, text=True, check=True)
    out = []
    for line in objs.stdout.splitlines():
        sha, _, path = line.partition(" ")
        if not path:
            continue
        kind = subprocess.run([*git, "cat-file", "-t", sha], capture_output=True, text=True, check=True).stdout.strip()
        if kind != "blob":
            continue
        data = subprocess.run([*git, "cat-file", "blob", sha], capture_output=True, check=True).stdout
        try:
            out.append((f"{path}@{sha[:7]}", data.decode("utf-8")))
        except UnicodeDecodeError:
            continue
    log = subprocess.run([*git, "log", "--all", "--format=%H%x00%B%x00"], capture_output=True, text=True, check=True)
    parts = log.stdout.split("\0")
    for sha, body in zip(parts[0::2], parts[1::2], strict=False):
        out.append((f"commit {sha.strip()[:7]} message", body))
    return out


def scan_text(text: str, patterns: list[str]) -> list[str]:
    hits = []
    for m in EMAIL.finditer(text):
        if not ALLOWED_EMAIL.search(m.group(0)):
            hits.append("email address not on the allow-list")
    if WIN_PATH.search(text):
        hits.append("Windows user path")
    for p in patterns:
        if re.search(r"(?<![A-Za-z0-9])" + re.escape(p) + r"(?![A-Za-z0-9])", text):
            hits.append("owner-supplied pattern")  # never echo the pattern itself
    return hits


def main(argv: list[str]) -> int:
    require = "--require-patterns" in argv
    history = "--history" in argv
    paths = [a for a in argv if not a.startswith("--")] or tracked_files()
    patterns = [p.strip() for p in os.environ.get("PERSONAL_PATTERNS", "").splitlines() if p.strip()]
    if require and not patterns:
        print("check_personal: PERSONAL_PATTERNS is empty; add the repository secret.")
        return 1
    if not patterns:
        print("check_personal: note: no PERSONAL_PATTERNS set locally; checking emails and paths only.")
    bad = 0
    if history:
        texts = history_texts()
    else:
        texts = []
        for path in paths:
            try:
                texts.append((path, open(path, encoding="utf-8").read()))
            except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError):
                continue
    for path, text in texts:
        for line_no, line in enumerate(text.splitlines(), 1):
            for h in scan_text(line, patterns):
                print(f"{path}:{line_no}: {h}")
                bad += 1
    print(f"check_personal: {len(texts)} {'history items' if history else 'files'}, {bad} finding(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
