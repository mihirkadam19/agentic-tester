# testgen/critic/critic.py
from __future__ import annotations

from pathlib import Path

from app.agents.base import BaseAgent
from app.models import CriticVerdict, ExecutionResult, Task, TaskPlan, TaskStatus, Verdict


class CriticAgent(BaseAgent):
    SYSTEM_PROMPT = (
        "You review the result of a generated test run. Classify it as one of: "
        "'expected' (tests pass, or a test failed only because it was badly "
        "written — bad assertion, wrong mock target), 'isolated_surprise' "
        "(a test correctly failed because it exposed a real bug in the source "
        "file, but this has no bearing on other files still queued), or "
        "'systemic_surprise' (the failure implies something about the "
        "*remaining, not-yet-run* tasks should change — e.g. the broken file "
        "is imported by other queued files, or the language toolchain itself "
        "failed to run at all). Only use systemic_surprise when you can name "
        "what should change about tasks that haven't run yet — if you can't, "
        "it's isolated_surprise at most."
    )
    OUTPUT_SCHEMA = CriticVerdict


_STATUS_BY_VERDICT = {
    Verdict.EXPECTED: TaskStatus.DONE,
    Verdict.ISOLATED_SURPRISE: TaskStatus.NEEDS_REVIEW,
    Verdict.SYSTEMIC_SURPRISE: TaskStatus.BLOCKED,
}


def _format_critic_input(
    task: Task, execution_result: ExecutionResult, test_source: str
) -> str:
    lines = [
        f"Task: file={task.file} language={task.language}",
        f"Generated test file: {task.generated_test_path}",
        "",
        "--- Generated test source ---",
        test_source or "(test source unavailable)",
        "",
        "--- Execution result ---",
        f"passed={execution_result.passed} failed={execution_result.failed} "
        f"errors={execution_result.errors}",
        "failure_details:",
        *(execution_result.failure_details or ["(none)"]),
        "",
        "--- raw output ---",
        execution_result.raw_output,
    ]
    return "\n".join(lines)


def critic_node(state: dict) -> dict:
    task = Task(**state["current_task"])
    execution_result = ExecutionResult(**state["last_execution_result"])

    test_source = ""
    if task.generated_test_path:
        test_file = Path(state["repo_path"]) / task.generated_test_path
        if test_file.exists():
            test_source = test_file.read_text(errors="ignore")

    verdict: CriticVerdict = CriticAgent().run(
        _format_critic_input(task, execution_result, test_source)
    )
    state["last_verdict"] = verdict.model_dump()

    new_status = _STATUS_BY_VERDICT[verdict.verdict]
    plan = TaskPlan(**state["plan"])
    for t in plan.tasks:
        if t.id == task.id:
            t.status = new_status
            t.notes = verdict.systemic_note or verdict.reasoning
            break
    state["plan"] = plan.model_dump()
    state["current_task"] = None

    return state
