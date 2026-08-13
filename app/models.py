from __future__ import annotations

from enum import Enum
from pydantic import BaseModel, Field

class Coverage(str, Enum):
    NONE = "none"
    PARTIAL = "partial"
    FULL = "full"


class SourceFile(BaseModel):
    path: str  # relative to repo root
    coverage: Coverage
    existing_test_path: str | None = None


class LanguageInfo(BaseModel):
    language: str  # "python" | "java" | "csharp" | "javascript"
    framework: str  # e.g. "pytest", "junit5", "xunit", "jest"
    files: list[SourceFile]


class DetectionResult(BaseModel):
    repo_path: str
    languages: dict[str, LanguageInfo]

    def total_files_needing_tests(self) -> int:
        return sum(
            1
            for lang in self.languages.values()
            for f in lang.files
            if f.coverage != Coverage.FULL
        )


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    NEEDS_REVIEW = "needs_review"          # isolated-surprise: real bug found
    SKIPPED_ENV_ERROR = "skipped_env_error"  # systemic-surprise: toolchain broken
    BLOCKED = "blocked"                     # systemic-surprise: depends on a broken file
    DONE = "done"


class Task(BaseModel):
    id: int
    file: str                 # path relative to repo root, from DetectionResult
    language: str              # "python" | "javascript" | "java" | "csharp"
    agent: str                 # "PythonTestAgent" | "JSTestAgent" | ...
    status: TaskStatus = TaskStatus.PENDING
    notes: str | None = None   # Critic/Planner annotations (e.g. "blocked: imports auth.py")
    generated_test_path: str | None = None  # filled in by the specialist after writing tests


class TaskPlan(BaseModel):
    tasks: list[Task] = Field(default_factory=list)

    def next_pending(self) -> Task | None:
        return next((t for t in self.tasks if t.status == TaskStatus.PENDING), None)

    def remaining(self) -> list[Task]:
        return [t for t in self.tasks if t.status == TaskStatus.PENDING]


class ExecutionResult(BaseModel):
    """What the Execute node produces — normalized across all language test runners."""
    task_id: int
    passed: int
    failed: int
    errors: int
    failure_details: list[str] = Field(default_factory=list)
    raw_output: str = ""


class Verdict(str, Enum):
    EXPECTED = "expected"                    # passed, or a fixable bad test
    ISOLATED_SURPRISE = "isolated_surprise"   # real bug found, no impact on other tasks
    SYSTEMIC_SURPRISE = "systemic_surprise"   # affects remaining tasks — triggers replan


class CriticVerdict(BaseModel):
    task_id: int
    verdict: Verdict
    reasoning: str
    # Only populated when verdict is SYSTEMIC_SURPRISE — tells the Planner
    # what to reconsider (e.g. "auth.py is broken, 5 remaining files import it")
    systemic_note: str | None = None