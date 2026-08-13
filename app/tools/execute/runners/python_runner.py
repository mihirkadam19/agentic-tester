from __future__ import annotations

import re
import subprocess
from pathlib import Path

from app.models import ExecutionResult

_PASSED_RE = re.compile(r"(\d+) passed")
_FAILED_RE = re.compile(r"(\d+) failed")
_ERROR_RE = re.compile(r"(\d+) error")


def run(*, task_id: int, repo_path: str, test_path: str) -> ExecutionResult:
    full_test_path = str(Path(repo_path) / test_path)

    try:
        proc = subprocess.run(
            ["pytest", full_test_path, "-q", "--tb=line"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except FileNotFoundError as exc:
        return ExecutionResult(
            task_id=task_id,
            passed=0,
            failed=0,
            errors=1,
            failure_details=[f"toolchain error: pytest not found ({exc})"],
            raw_output=str(exc),
        )
    except subprocess.TimeoutExpired as exc:
        return ExecutionResult(
            task_id=task_id,
            passed=0,
            failed=0,
            errors=1,
            failure_details=["test run timed out after 120s"],
            raw_output=str(exc),
        )

    output = proc.stdout + "\n" + proc.stderr

    passed_match = _PASSED_RE.search(output)
    failed_match = _FAILED_RE.search(output)
    error_match = _ERROR_RE.search(output)

    failure_details = [
        line for line in output.splitlines() if "FAILED" in line or "ERROR" in line
    ]

    return ExecutionResult(
        task_id=task_id,
        passed=int(passed_match.group(1)) if passed_match else 0,
        failed=int(failed_match.group(1)) if failed_match else 0,
        errors=int(error_match.group(1)) if error_match else 0,
        failure_details=failure_details,
        raw_output=output,
    )
