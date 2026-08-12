from __future__ import annotations

import json
from pathlib import Path

from app.models import Coverage, LanguageInfo, SourceFile

IGNORE_DIRS = {"node_modules", ".git", "dist", "build", ".next"}
SRC_EXTS = {".js", ".jsx", ".ts", ".tsx"}


def _detect_framework(repo: Path) -> str | None:
    pkg = repo / "package.json"
    if not pkg.exists():
        return None
    try:
        data = json.loads(pkg.read_text(errors="ignore"))
    except json.JSONDecodeError:
        return None
    deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
    if "vitest" in deps:
        return "vitest"
    if "jest" in deps:
        return "jest"
    if "mocha" in deps:
        return "mocha"
    return "jest"  # default assumption if package.json exists but no test dep found


def _is_test_file(path: Path) -> bool:
    name = path.name
    return ".test." in name or ".spec." in name


def _find_existing_test(source: Path, all_files: list[Path]) -> Path | None:
    stem = source.stem  # e.g. "auth" from "auth.js"
    for ext in SRC_EXTS:
        for marker in (".test", ".spec"):
            candidate_name = f"{stem}{marker}{ext}"
            for f in all_files:
                if f.name == candidate_name:
                    return f
    return None


def detect(repo: Path) -> LanguageInfo | None:
    pkg = repo / "package.json"
    if not pkg.exists():
        return None

    framework = _detect_framework(repo)
    if framework is None:
        return None

    all_src = [
        p
        for p in repo.rglob("*")
        if p.suffix in SRC_EXTS and not any(part in IGNORE_DIRS for part in p.parts)
    ]
    source_files = [p for p in all_src if not _is_test_file(p)]

    files: list[SourceFile] = []
    for src in source_files:
        existing = _find_existing_test(src, all_src)
        # Without executing the test suite we can't measure real coverage;
        # presence of a matching test file is treated as "full" for now,
        # absence as "none". Partial requires a coverage tool integration
        # (nyc/c8/istanbul) — left as a follow-up.
        coverage = Coverage.FULL if existing else Coverage.NONE
        files.append(
            SourceFile(
                path=str(src.relative_to(repo)),
                coverage=coverage,
                existing_test_path=str(existing.relative_to(repo)) if existing else None,
            )
        )

    return LanguageInfo(language="javascript", framework=framework, files=files)
