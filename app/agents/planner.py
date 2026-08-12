# testgen/planner/planner.py
from app.agents.base import BaseAgent
from app.models import TaskPlan  # Pydantic schema from earlier

class PlannerAgent(BaseAgent):
    SYSTEM_PROMPT = (
        "You are a planning agent for an automated test-writing system. "
        "Given detected languages, frameworks, and per-file coverage status, "
        "produce an ordered list of tasks. Prioritize zero-coverage files over "
        "partially-covered ones. Order files within a language so that files "
        "with fewer internal dependencies come first."
    )
    OUTPUT_SCHEMA = TaskPlan