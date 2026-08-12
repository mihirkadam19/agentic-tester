# testgen/critic/critic.py
from app.agents.base import BaseAgent
from app.models import CriticVerdict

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