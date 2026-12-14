"""Regression tests for the pre-push gate (#244)."""

import importlib.util
import re
import subprocess
from pathlib import Path
from types import ModuleType
from typing import Dict, List, Optional, Tuple

import pytest

import yaml


REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_local_validation() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "local_validation", REPO_ROOT / "tools" / "validation" / "local-validation.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_pre_commit_config_excludes_byte_identical_corpora() -> None:
    cfg = yaml.safe_load((REPO_ROOT / ".pre-commit-config.yaml").read_text())
    pattern = cfg.get("exclude")
    assert pattern, "Top-level exclude must be configured in .pre-commit-config.yaml"
    rx = re.compile(pattern)
    assert rx.search("research/poker-capstone/runs/model-a/foo.py")
    assert rx.search("research/poker-capstone/broken-variants/leaky-hole-cards/server/app/main.py")
    assert not rx.search("research/poker-capstone/harness/runner.py")
    # every exclusion must match at least one tracked file, so a wrong path
    # (e.g. a root-level broken-variants/) cannot silently exclude nothing
    tracked = subprocess.check_output(["git", "ls-files"], cwd=REPO_ROOT, text=True).splitlines()
    for corpus in ("research/poker-capstone/runs/", "research/poker-capstone/broken-variants/"):
        matching = [f for f in tracked if f.startswith(corpus)]
        assert matching, f"no tracked files under {corpus}"
        assert all(rx.search(f) for f in matching)


def test_check_pre_commit_hooks_is_non_mutating_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load_local_validation()
    validator = mod.ValidationRunner(verbose=False)
    captured = {}

    def fake_run(
        cmd: List[str], description: str = "", env: Optional[Dict[str, str]] = None
    ) -> Tuple[int, str, str]:
        captured["cmd"] = cmd
        captured["env"] = env
        return 0, "", ""

    monkeypatch.setattr(validator, "run_command", fake_run)
    assert validator.check_pre_commit_hooks() is True
    assert captured["cmd"] == ["pre-commit", "run", "--all-files"]
    skipped = set(captured["env"].get("SKIP", "").split(","))
    for hook in ("trailing-whitespace", "end-of-file-fixer", "pretty-format-json", "black"):
        assert hook in skipped


def test_tracked_shebang_scripts_are_executable() -> None:
    """Regression check: every tracked shebang script outside excluded corpora is 100755."""
    out = subprocess.check_output(["git", "ls-files", "-s"], cwd=REPO_ROOT, text=True)
    non_executable = []
    for line in out.splitlines():
        mode, _sha, rest = line.split(" ", 2)
        rel_path = rest.split("\t", 1)[1]
        if rel_path.startswith(("research/poker-capstone/runs/", "research/poker-capstone/broken-variants/")):
            continue
        full_path = REPO_ROOT / rel_path
        if mode == "100644" and full_path.is_file():
            with full_path.open("rb") as fh:
                if fh.read(2) == b"#!":
                    non_executable.append(rel_path)
    assert non_executable == [], f"Non-executable shebang files: {non_executable}"
