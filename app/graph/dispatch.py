from __future__ import annotations

from app.models import TaskPlan, TaskStatus


def dispatch_node(state: dict) -> dict:
    plan = TaskPlan(**state["plan"])
    task = plan.next_pending()

    if task is not None:
        task.status = TaskStatus.IN_PROGRESS
        for t in plan.tasks:
            if t.id == task.id:
                t.status = TaskStatus.IN_PROGRESS
                break
        state["plan"] = plan.model_dump()

    state["current_task"] = task.model_dump() if task else None
    return state


def route_to_specialist(state: dict) -> str:
    task = state.get("current_task")
    if task is None:
        return "done"
    return "python_agent" if task["agent"] == "PythonTestAgent" else "js_agent"
