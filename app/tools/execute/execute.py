from __future__ import annotations

from app.models import ExecutionResult
from app.tools.execute.runners import js_runner, python_runner

_RUNNERS = {"python": python_runner.run, "javascript": js_runner.run}


def execute(state: dict) -> dict:
    task = state["current_task"]
    runner = _RUNNERS[task["language"]]
    result: ExecutionResult = runner(
        task_id=task["id"],
        repo_path=state["repo_path"],
        test_path=task["generated_test_path"],
    )
    state["last_execution_result"] = result.model_dump()
    return state
