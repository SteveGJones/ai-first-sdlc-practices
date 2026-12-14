"""Tests for tools/validation/auto-fix-loop.py (issue #250)."""

import importlib.util
import subprocess
import sys
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parent.parent / "tools" / "validation" / "auto-fix-loop.py"
SPEC = importlib.util.spec_from_file_location("auto_fix_loop", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
MOD = importlib.util.module_from_spec(SPEC)
sys.modules["auto_fix_loop"] = MOD
SPEC.loader.exec_module(MOD)


def _proc(rc: int, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=rc, stdout=stdout, stderr=stderr)


def test_passes_after_shrinking_failures() -> None:
    responses = [
        _proc(1, "err1\nerr2\n"),  # validate 1
        _proc(0),                  # fix 1
        _proc(1, "err2\n"),        # validate 2 (shrank: 2 -> 1)
        _proc(0),                  # fix 2
        _proc(0, ""),              # validate 3 (pass)
    ]
    calls: list[str] = []

    def fake_runner(cmd: str) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        return responses.pop(0)

    res = MOD.run_auto_fix_loop("val", "fix", max_attempts=3, runner=fake_runner)
    assert res.passed is True
    assert res.exit_code == 0
    assert len(res.attempts) == 3
    assert calls == ["val", "fix", "val", "fix", "val"]


def test_stops_early_on_no_progress() -> None:
    responses = [
        _proc(1, "err1\nerr2\n"),  # validate 1
        _proc(0),                  # fix 1
        _proc(1, "err1\nerr2\n"),  # validate 2 (no shrink)
    ]
    calls: list[str] = []

    def fake_runner(cmd: str) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        return responses.pop(0)

    res = MOD.run_auto_fix_loop("val", "fix", max_attempts=5, runner=fake_runner)
    assert res.passed is False
    assert res.exit_code == 1
    assert "no progress" in res.stop_reason
    assert len(res.attempts) == 2
    assert calls == ["val", "fix", "val"]


def test_stops_at_attempt_cap() -> None:
    responses = [
        _proc(1, "e1\ne2\ne3\n"),
        _proc(0),
        _proc(1, "e1\ne2\n"),
    ]

    res = MOD.run_auto_fix_loop("val", "fix", max_attempts=2, runner=lambda _: responses.pop(0))
    assert res.passed is False
    assert res.exit_code == 1
    assert "attempt cap reached" in res.stop_reason
    assert len(res.attempts) == 2


def test_refuses_protected_corpus() -> None:
    called = False

    def fake_runner(_: str) -> subprocess.CompletedProcess[str]:
        nonlocal called
        called = True
        return _proc(0)

    res = MOD.run_auto_fix_loop(
        "ruff check research/poker-capstone/runs/model-a",
        "ruff check --fix research/poker-capstone/runs/model-a",
        runner=fake_runner,
    )
    assert res.passed is False
    assert res.exit_code == 2
    assert not called


def test_stops_when_fixer_mutates_protected_corpus() -> None:
    responses = [_proc(1, "e1\ne2\n"), _proc(0)]
    snapshots = iter(["clean", "dirty"])
    calls: list[str] = []

    def fake_runner(cmd: str) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        return responses.pop(0)

    res = MOD.run_auto_fix_loop(
        "val", "fix", max_attempts=3, runner=fake_runner, corpus_snapshot=lambda: next(snapshots)
    )
    assert res.passed is False
    assert res.exit_code == 2
    assert "protected" in res.stop_reason
    assert calls == ["val", "fix"]


def test_refuses_protected_corpus_given_as_option_value() -> None:
    res = MOD.run_auto_fix_loop(
        "lint --path=research/poker-capstone/runs/model-a",
        "fix",
        runner=lambda _: _proc(0),
    )
    assert res.exit_code == 2


def test_missing_executable_is_a_failure_not_a_crash() -> None:
    proc = MOD._default_runner("definitely-not-a-real-command-xyz --flag")
    assert proc.returncode == 127
