from __future__ import annotations

from pathlib import Path

from app.tools.detector import python
from app.models import DetectionResult
from app.tools.detector import javascript

# Java and C# detectors aren't implemented yet — the project starts with
# Python + JavaScript to get the full planner/execute/critic loop working
# end-to-end before adding more language specialists.
_LANGUAGE_DETECTORS = {
    "python": python.detect,
    "javascript": javascript.detect,
}


def detect(repo_path: str) -> DetectionResult:
    repo = Path(repo_path).resolve()
    if not repo.is_dir():
        raise ValueError(f"{repo_path} is not a directory")

    languages = {}
    for name, detector_fn in _LANGUAGE_DETECTORS.items():
        result = detector_fn(repo)
        if result is not None and result.files:
            languages[name] = result

    return DetectionResult(repo_path=str(repo), languages=languages)
