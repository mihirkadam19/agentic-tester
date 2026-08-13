from __future__ import annotations

from app.models import TaskPlan, Verdict


def route_after_critic(state: dict) -> str:
    verdict = state["last_verdict"]["verdict"]
    if verdict == Verdict.SYSTEMIC_SURPRISE.value:
        return "replan"
    plan = TaskPlan(**state["plan"])
    return "continue" if plan.remaining() else "done"
