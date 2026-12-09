"""The scan scripts. Test strings are assembled at run time so this file passes its own scan."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


personal = load("check_personal")
commits = load("check_commits")
AT = "@"


def test_personal_email_flagged_noreply_allowed():
    assert personal.scan_text("contact jane.doe" + AT + "gmail.com", [])
    assert not personal.scan_text("x" + AT + "users.noreply.github.com and y" + AT + "example.com", [])


def test_windows_user_path_flagged():
    for p in ["C:" + "\\" + "Users" + "\\" + "someone", "c:/" + "Users/someone", "D:" + "\\\\" + "Users" + "\\\\x"]:
        assert personal.scan_text(p, []), p
    assert not personal.scan_text("see users/guide.md", [])


def test_owner_patterns_whole_word_case_sensitive_and_not_echoed():
    hits = personal.scan_text("Worked at Acmecorp last year", ["Acmecorp"])
    assert hits == ["owner-supplied pattern"]
    assert not personal.scan_text("acmecorporate", ["Acmecorp"])
    assert not personal.scan_text("the acmecorp spelling in ordinary prose", ["Acmecorp"])


def test_require_patterns_fails_without_secret(monkeypatch):
    monkeypatch.delenv("PERSONAL_PATTERNS", raising=False)
    assert personal.main(["--require-patterns", __file__]) == 1


def test_commit_checks():
    ok = commits.OWNER_NOREPLY
    rows = [
        ("a" * 40, ok, ok, "Add loader"),
        ("b" * 40, ok, "noreply" + AT + "github.com", "Merge pull request #1"),
        ("c" * 40, "me" + AT + "gmail.com", ok, "Add thing"),
        ("d" * 40, ok, ok, "fix typo"),
        ("e" * 40, ok, ok, "WIP: half done"),
    ]
    bad = commits.problems(rows)
    assert len(bad) == 3
    assert any("author" in b and b.startswith("ccccccc") for b in bad)
    assert sum("banned" in b for b in bad) == 2


def test_repo_itself_is_clean():
    assert personal.main([]) == 0
