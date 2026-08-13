from __future__ import annotations

import os
from pathlib import Path

from app.agents.base import BaseAgent
from app.agents.codegen_utils import strip_code_fence
from app.models import DetectionResult, Task, TaskStatus


class PythonTestAgent(BaseAgent):
    SYSTEM_PROMPT = (
        "You are a Python test-writing agent. Given a source file's path, its "
        "content, and the test framework already used in this repo, write a "
        "complete, runnable test file. Use pytest-style bare `assert` "
        "statements and fixtures if the repo's framework is pytest, or "
        "unittest.TestCase style if it's unittest. Mock external dependencies "
        "with unittest.mock (or pytest-mock's `mocker` fixture if the repo "
        "already depends on it). Cover the public functions/classes in the "
        "file with realistic cases, including at least one edge case per "
        "function. Import the module under test by its bare module name (as "
        "if it were in the same directory) — the test runner adds the "
        "source directory to sys.path for you, so no relative-path gymnastics "
        "are needed. Output ONLY the test file source code — no explanation, "
        "no markdown code fences."
    )


def _test_path_for(repo: Path, output_dir: str, source_path: Path) -> Path:
    rel_source = source_path.relative_to(repo)
    target_dir = repo / output_dir / rel_source.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir / f"test_{rel_source.stem}.py"


def _syspath_shim(test_path: Path, source_path: Path) -> str:
    rel = os.path.relpath(source_path.parent, test_path.parent)
    return (
        "import os\n"
        "import sys\n"
        f"sys.path.insert(0, os.path.join(os.path.dirname(__file__), {rel!r}))\n\n"
    )


def python_agent_node(state: dict) -> dict:
    task = Task(**state["current_task"])
    repo = Path(state["repo_path"])
    source_path = repo / task.file
    source_code = source_path.read_text(errors="ignore")

    detected = DetectionResult(**state["detected"])
    framework = detected.languages["python"].framework

    prompt = (
        f"Repo test framework: {framework}\n"
        f"Source file path (relative to repo root): {task.file}\n\n"
        f"--- Source file content ---\n{source_code}\n"
    )

    generated = PythonTestAgent().run(prompt)
    body = strip_code_fence(generated)

    output_dir = state.get("output_dir") or "testgen"
    test_path = _test_path_for(repo, output_dir, source_path)
    test_source = _syspath_shim(test_path, source_path) + body
    test_path.write_text(test_source, encoding="utf-8")
    rel_test_path = str(test_path.relative_to(repo))

    for t in state["plan"]["tasks"]:
        if t["id"] == task.id:
            t["generated_test_path"] = rel_test_path
            t["status"] = TaskStatus.IN_PROGRESS.value
            break

    state["current_task"]["generated_test_path"] = rel_test_path
    state["current_task"]["status"] = TaskStatus.IN_PROGRESS.value
    return state
