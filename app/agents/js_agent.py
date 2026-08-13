from __future__ import annotations

import os
from pathlib import Path

from app.agents.base import BaseAgent
from app.agents.codegen_utils import strip_code_fence
from app.models import DetectionResult, Task, TaskStatus


class JSTestAgent(BaseAgent):
    SYSTEM_PROMPT = (
        "You are a JavaScript/TypeScript test-writing agent. Given a source "
        "file's path, its content, and the test framework already used in "
        "this repo (jest, vitest, or mocha), write a complete, runnable test "
        "file using that framework's syntax and assertion style. Mock "
        "external dependencies with jest.mock (or the vitest/mocha "
        "equivalent). Cover the exported functions/classes with realistic "
        "cases, including at least one edge case per export. Match the "
        "module system (ESM vs CommonJS) of the source file, but import the "
        "module under test using EXACTLY the relative import path given to "
        "you in the prompt — the test file does not live next to the source "
        "file, so any other relative path will be wrong. Output ONLY the "
        "test file source code — no explanation, no markdown code fences."
    )


def _test_path_for(repo: Path, output_dir: str, source_path: Path) -> Path:
    rel_source = source_path.relative_to(repo)
    target_dir = repo / output_dir / rel_source.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir / f"{rel_source.stem}.test{source_path.suffix}"


def _relative_import_specifier(test_path: Path, source_path: Path) -> str:
    rel = os.path.relpath(source_path.with_suffix(""), test_path.parent)
    rel = rel.replace(os.sep, "/")
    if not rel.startswith("."):
        rel = "./" + rel
    return rel


def js_agent_node(state: dict) -> dict:
    task = Task(**state["current_task"])
    repo = Path(state["repo_path"])
    source_path = repo / task.file
    source_code = source_path.read_text(errors="ignore")

    detected = DetectionResult(**state["detected"])
    framework = detected.languages["javascript"].framework

    output_dir = state.get("output_dir") or "testgen"
    test_path = _test_path_for(repo, output_dir, source_path)
    import_specifier = _relative_import_specifier(test_path, source_path)

    prompt = (
        f"Repo test framework: {framework}\n"
        f"Source file path (relative to repo root): {task.file}\n"
        f"Relative import path to use for the module under test: {import_specifier}\n\n"
        f"--- Source file content ---\n{source_code}\n"
    )

    generated = JSTestAgent().run(prompt)
    test_source = strip_code_fence(generated)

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
