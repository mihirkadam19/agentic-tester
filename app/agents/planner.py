# testgen/planner/planner.py
from __future__ import annotations

from typing import Callable

from app.agents.base import BaseAgent
from app.models import DetectionResult, Task, TaskPlan, TaskStatus

_AGENT_BY_LANGUAGE = {"python": "PythonTestAgent", "javascript": "JSTestAgent"}


class PlannerAgent(BaseAgent):
    SYSTEM_PROMPT = (
        "You are a planning agent for an automated test-writing system. "
        "Given detected languages, frameworks, and per-file coverage status, "
        "produce an ordered list of tasks. Prioritize zero-coverage files over "
        "partially-covered ones. Order files within a language so that files "
        "with fewer internal dependencies come first."
    )
    OUTPUT_SCHEMA = TaskPlan


def _format_initial_input(detected: DetectionResult) -> str:
    lines = [f"Repo: {detected.repo_path}", ""]
    for lang, info in detected.languages.items():
        lines.append(f"Language: {lang} (framework: {info.framework})")
        for f in info.files:
            lines.append(f"  - {f.path} [coverage: {f.coverage.value}]")
    lines.append("")
    lines.append(
        "Produce a TaskPlan. For each file needing tests (coverage != full), "
        "create a Task with a sequential integer id starting at 1, the file "
        "path, its language, and the agent name for that language taken from "
        f"this mapping: {_AGENT_BY_LANGUAGE}."
    )
    return "\n".join(lines)


def _format_replan_input(
    systemic_note: str, remaining: list[Task], detected: DetectionResult
) -> str:
    lines = [
        "A systemic issue was found while executing the previous plan:",
        systemic_note or "(no note provided)",
        "",
        "Remaining, not-yet-run tasks (reconsider order, skip, or add tasks as "
        "needed in light of the issue above):",
    ]
    for t in remaining:
        lines.append(f"  - id={t.id} file={t.file} language={t.language}")
    lines.append("")
    lines.append(
        "Produce an updated TaskPlan containing only the tasks that should "
        "still run. Task ids can be anything — they will be renumbered."
    )
    return "\n".join(lines)


def make_planner_node(on_plan_ready: Callable[[TaskPlan], None] | None = None):
    """Builds the planner node. `on_plan_ready` fires once, after the initial
    plan is produced (not on replans), so the CLI can print a preview."""

    def planner_node(state: dict) -> dict:
        detected = DetectionResult(**state["detected"])
        agent = PlannerAgent()
        existing_plan = state.get("plan") or {}
        is_initial = not existing_plan.get("tasks")

        if is_initial:
            plan: TaskPlan = agent.run(_format_initial_input(detected))
            for i, t in enumerate(plan.tasks, start=1):
                t.id = i
            state["plan"] = plan.model_dump()
            if on_plan_ready is not None:
                on_plan_ready(plan)
        else:
            plan = TaskPlan(**existing_plan)
            remaining = plan.remaining()
            verdict = state.get("last_verdict") or {}
            systemic_note = verdict.get("systemic_note") or verdict.get("reasoning", "")

            new_partial: TaskPlan = agent.run(
                _format_replan_input(systemic_note, remaining, detected)
            )
            next_id = max((t.id for t in plan.tasks), default=0) + 1
            for t in new_partial.tasks:
                t.id = next_id
                next_id += 1

            finalized = [t for t in plan.tasks if t.status != TaskStatus.PENDING]
            plan.tasks = finalized + new_partial.tasks
            state["plan"] = plan.model_dump()

        return state

    return planner_node


planner_node = make_planner_node()
