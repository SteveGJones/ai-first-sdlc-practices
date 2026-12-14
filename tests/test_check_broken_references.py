"""Tests for tools/validation/check-broken-references.py."""

import importlib.util
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parent.parent / "tools" / "validation" / "check-broken-references.py"
SPEC = importlib.util.spec_from_file_location("check_broken_references", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


def test_markdown_link_is_extracted() -> None:
    content = "See [missing doc](docs/does-not-exist.md) and [bare](missing.md#section)."
    refs = set(MOD.extract_references(content, ".md"))
    assert "docs/does-not-exist.md" in refs
    assert "missing.md" in refs


def test_bare_filenames_and_code_spans_are_ignored() -> None:
    content = (
        "Mention log.md in prose, `one.md` and `vendor/own.md` in code spans,\n"
        "and ```\n[ignored](in-fence.md)\n``` in a fenced code block.\n"
    )
    refs = MOD.extract_references(content, ".md")
    assert refs == []


def test_python_strings_and_docstrings_are_ignored() -> None:
    content = '"""Docstring mentioning security-team.yaml and old-team.yaml."""\nNAME = "missing.md"\n'
    refs = MOD.extract_references(content, ".py")
    assert refs == []


def test_deliberately_broken_markdown_link_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "good.md").write_text("# Good\n", encoding="utf-8")
    (tmp_path / "README.md").write_text(
        "Valid: [ok](good.md)\nBroken: [bad](nonexistent-target.md)\nCode: `also-ignored.md`\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    rc = MOD.find_broken_references(strict=True)
    out = capsys.readouterr().out
    assert rc == 1
    assert "BROKEN: README.md:2 -> nonexistent-target.md" in out
    assert "also-ignored.md" not in out
