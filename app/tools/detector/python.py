from __future__ import annotations

import re
from pathlib import Path

from app.models import Coverage, LanguageInfo, SourceFile

IGNORE_DIRS = {".venv", "venv", "__pycache__", ".git", "node_modules", "build", "dist"}


def _manifest_text(repo: Path) -> str:
    chunks = []
    for name in ("pyproject.toml", "requirements.txt", "setup.py"):
        p = repo / name
        if p.exists():
            chunks.append(p.read_text(errors="ignore"))
    return "\n".join(chunks)


def _detect_framework(repo: Path) -> str:
    text = _manifest_text(repo).lower()
    if "pytest" in text:
        return "pytest"
    if "unittest" in text:
        return "unittest"
    # default: pytest is the de facto standard if nothing else is declared
    return "pytest"


def _is_test_file(path: Path) -> bool:
    name = path.name
    return name.startswith("test_") or name.endswith("_test.py")


def _find_existing_test(source: Path, all_py_files: list[Path]) -> Path | None:
    stem = source.stem
    candidates = {f"test_{stem}.py", f"{stem}_test.py"}
    for f in all_py_files:
        if f.name in candidates:
            return f
    return None


def detect(repo: Path) -> LanguageInfo | None:
    has_manifest = any(
        (repo / name).exists() for name in ("pyproject.toml", "requirements.txt", "setup.py")
    )
    all_py = [
        p
        for p in repo.rglob("*.py")
        if not any(part in IGNORE_DIRS for part in p.parts)
    ]
    if not has_manifest and not all_py:
        return None

    framework = _detect_framework(repo)
    source_files = [p for p in all_py if not _is_test_file(p)]

    files: list[SourceFile] = []
    for src in source_files:
        existing = _find_existing_test(src, all_py)
        if existing is None:
            coverage = Coverage.NONE
        else:
            # Heuristic: a test file with fewer than 2 lines mentioning
            # the source module's public functions is "partial". A full
            # AST-based coverage check would replace this later.
            src_functions = len(re.findall(r"^def (\w+)", src.read_text(errors="ignore"), re.M))
            test_text = existing.read_text(errors="ignore")
            covered = len(re.findall(r"^def test_", test_text, re.M))
            coverage = Coverage.FULL if covered >= max(src_functions, 1) else Coverage.PARTIAL

        files.append(
            SourceFile(
                path=str(src.relative_to(repo)),
                coverage=coverage,
                existing_test_path=str(existing.relative_to(repo)) if existing else None,
            )
        )

    return LanguageInfo(language="python", framework=framework, files=files)
