#!/usr/bin/env python3
"""Bounded validation retry loop (issue #250).

Runs a validation command, invokes a fixer command when validation fails, and
repeats up to ``--max-attempts`` times (default: 3). Stops early if the failure
set does not shrink between attempts, and refuses to mutate byte-identical
protected corpora (``research/poker-capstone/runs``, ``broken-variants``).

Usage:
    python3 tools/validation/auto-fix-loop.py \\
        --validate "ruff check ." \\
        --fix "ruff check --fix ." \\
        --max-attempts 3
"""

from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

PROTECTED_CORPUS_PARTS = (
    ("research", "poker-capstone", "runs"),
    ("broken-variants",),
)


@dataclass
class AttemptRecord:
    attempt: int
    returncode: int
    failure_lines: tuple[str, ...]
    fixed_invoked: bool = False


@dataclass
class LoopResult:
    passed: bool
    exit_code: int
    stop_reason: str
    attempts: list[AttemptRecord] = field(default_factory=list)


def is_protected_corpus(path: Path) -> bool:
    """Return True if path points inside a byte-identical protected corpus."""
    parts = path.parts
    for protected in PROTECTED_CORPUS_PARTS:
        plen = len(protected)
        for i in range(len(parts) - plen + 1):
            if parts[i : i + plen] == protected:
                return True
    return False


def _command_touches_protected_corpus(command: str) -> bool:
    """Check whether any token in a shell command targets a protected corpus."""
    for token in shlex.split(command):
        if token.startswith("-"):
            continue
        if is_protected_corpus(Path(token)):
            return True
    return False


def extract_failure_lines(stdout: str, stderr: str) -> tuple[str, ...]:
    """Normalize non-empty diagnostic lines from a failed validation run."""
    combined = f"{stdout}\n{stderr}"
    lines = sorted({line.strip() for line in combined.splitlines() if line.strip()})
    return tuple(lines)


def _default_runner(cmd: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        shlex.split(cmd),
        capture_output=True,
        text=True,
        check=False,
    )


def run_auto_fix_loop(
    validate_cmd: str,
    fix_cmd: str,
    max_attempts: int = 3,
    runner: Optional[Callable[[str], subprocess.CompletedProcess[str]]] = None,
) -> LoopResult:
    """Run validate -> fix -> validate up to ``max_attempts`` times.

    Stops early when:
    - validation exits 0 (success)
    - either command targets a protected byte-identical corpus (exit 2)
    - failure set does not shrink compared to the prior attempt (exit 1)
    - ``max_attempts`` fix rounds are exhausted without passing (exit 1)
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    if _command_touches_protected_corpus(validate_cmd) or _command_touches_protected_corpus(fix_cmd):
        return LoopResult(
            passed=False,
            exit_code=2,
            stop_reason="refused: target touches a protected byte-identical corpus",
        )

    exec_cmd = runner or _default_runner
    records: list[AttemptRecord] = []
    prev_failures: Optional[tuple[str, ...]] = None

    for attempt in range(1, max_attempts + 1):
        val = exec_cmd(validate_cmd)
        if val.returncode == 0:
            records.append(AttemptRecord(attempt=attempt, returncode=0, failure_lines=()))
            return LoopResult(
                passed=True,
                exit_code=0,
                stop_reason="validation passed",
                attempts=records,
            )

        failures = extract_failure_lines(val.stdout, val.stderr)
        if prev_failures is not None and len(failures) >= len(prev_failures):
            records.append(
                AttemptRecord(attempt=attempt, returncode=val.returncode, failure_lines=failures)
            )
            return LoopResult(
                passed=False,
                exit_code=1,
                stop_reason=(
                    f"stopped early on attempt {attempt}: no progress "
                    f"({len(prev_failures)} -> {len(failures)} failure lines)"
                ),
                attempts=records,
            )

        prev_failures = failures
        if attempt == max_attempts:
            records.append(
                AttemptRecord(attempt=attempt, returncode=val.returncode, failure_lines=failures)
            )
            return LoopResult(
                passed=False,
                exit_code=1,
                stop_reason=f"attempt cap reached ({max_attempts}) with {len(failures)} remaining failure line(s)",
                attempts=records,
            )

        exec_cmd(fix_cmd)
        records.append(
            AttemptRecord(
                attempt=attempt,
                returncode=val.returncode,
                failure_lines=failures,
                fixed_invoked=True,
            )
        )

    return LoopResult(
        passed=False,
        exit_code=1,
        stop_reason=f"attempt cap reached ({max_attempts})",
        attempts=records,
    )


def main(args: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bounded validation retry loop (validate -> fix -> re-validate)."
    )
    parser.add_argument("--validate", required=True, help="Validation command to run")
    parser.add_argument("--fix", required=True, help="Fixer command to run on failure")
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=3,
        help="Maximum validation attempts (default: 3)",
    )
    parsed = parser.parse_args(args)

    result = run_auto_fix_loop(
        validate_cmd=parsed.validate,
        fix_cmd=parsed.fix,
        max_attempts=parsed.max_attempts,
    )
    print(f"Auto-fix loop: {result.stop_reason} ({len(result.attempts)} attempt(s))")
    for rec in result.attempts:
        status = "PASS" if rec.returncode == 0 else f"FAIL ({len(rec.failure_lines)} lines)"
        fix_note = " -> ran fixer" if rec.fixed_invoked else ""
        print(f"  Attempt {rec.attempt}: {status}{fix_note}")
    return result.exit_code


if __name__ == "__main__":
    sys.exit(main())
