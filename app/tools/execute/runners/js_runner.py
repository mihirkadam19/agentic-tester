from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from app.models import ExecutionResult

# npx/npm/yarn ship as .cmd shims on Windows. CreateProcess (what subprocess
# uses when shell=False) can't exec .cmd/.bat files directly — only cmd.exe
# can — so this call needs shell=True there, even though the same list-style
# call works fine everywhere else. A bare `subprocess.run(["npx", ...])`
# raises FileNotFoundError on Windows even when npx is genuinely on PATH.
_IS_WINDOWS = os.name == "nt"


def run(*, task_id: int, repo_path: str, test_path: str) -> ExecutionResult:
    full_test_path = str(Path(repo_path) / test_path)

    try:
        proc = subprocess.run(
            ["npx", "jest", full_test_path, "--json", "--silent"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=120,
            shell=_IS_WINDOWS,
        )
    except FileNotFoundError as exc:
        return ExecutionResult(
            task_id=task_id,
            passed=0,
            failed=0,
            errors=1,
            failure_details=[f"toolchain error: npx/jest not found ({exc})"],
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

    raw_output = proc.stdout + "\n" + proc.stderr

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return ExecutionResult(
            task_id=task_id,
            passed=0,
            failed=0,
            errors=1,
            failure_details=["could not parse jest output — toolchain likely broken"],
            raw_output=raw_output,
        )

    failure_details: list[str] = []
    for suite in data.get("testResults", []):
        for assertion in suite.get("assertionResults", []):
            if assertion.get("status") == "failed":
                failure_details.append(
                    f"{suite.get('name')}::{assertion.get('fullName')}: "
                    + " | ".join(assertion.get("failureMessages", []))
                )

    return ExecutionResult(
        task_id=task_id,
        passed=data.get("numPassedTests", 0),
        failed=data.get("numFailedTests", 0),
        errors=data.get("numFailedTestSuites", 0) if not data.get("success", False) and not data.get("numFailedTests", 0) else 0,
        failure_details=failure_details,
        raw_output=raw_output,
    )
