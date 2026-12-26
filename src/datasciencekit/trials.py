"""Executable trial files and the public result summary."""

import json
import math
import re
import tempfile
from pathlib import Path

from .core import (
    DskitError,
    _active_study,
    _markdown_rows,
    _resource_path,
    _study_state,
    _write_json,
)
from .evidence import fingerprint_file


def trial_directory(root: Path, study: Path, trial: str) -> Path:
    # Keep the first study at the short path. IDs restart for each additional study.
    parent = root / "experiments"
    if not study.name.startswith("001-"):
        parent /= study.name
    return parent / trial


def scaffold(root: Path, study: Path, trial: str, title: str) -> None:
    folder = trial_directory(root, study, trial)
    if folder.exists():
        raise DskitError(f"Experiment directory already exists: {folder}")
    folder.parent.mkdir(parents=True, exist_ok=True)
    state = _study_state(study)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        staging = Path(tmp) / trial
        staging.mkdir()
        _write_json(
            staging / "config.json",
            dict(
                title=title, seed=42, metric=state.get("metric"), direction=state.get("direction")
            ),
        )
        (staging / "run.py").write_bytes(_resource_path("starter.py").read_bytes())
        staging.rename(folder)


def result_summary(root: Path, trial: str) -> dict:
    study = _active_study(root)
    rows = _markdown_rows(study / "experiments/registry.md")
    matching = [row for row in rows if row and row[0] == trial]
    if (
        not re.fullmatch(r"EXP-\d{3}", trial)
        or len(matching) != 1
        or len(matching[0]) < 2
        or matching[0][1].lower() != "completed"
    ):
        raise DskitError(f"{trial} is not a completed DataScienceKit experiment")
    folder = trial_directory(root, study, trial)
    state = _study_state(study)
    metric = state.get("metric")
    try:
        results = json.loads((folder / "results.json").read_text(encoding="utf-8"))
        files = {
            path.relative_to(root).as_posix(): fingerprint_file(path)
            for path in (folder / "run.py", folder / "config.json", folder / "results.json")
        }
    except (OSError, ValueError) as exc:
        raise DskitError(f"Cannot read {trial} evidence: {exc}") from exc
    if not isinstance(results, dict):
        raise DskitError("Expected a JSON object in results.json")
    for key in ("preprocessing", "dataset", "split", "environment"):
        if not isinstance(results.get(key), str) or not results[key].strip():
            raise DskitError(f"Missing result detail: {key}")
    score = results.get("score")
    if metric and (
        results.get("metric") != metric
        or type(score) not in (int, float)
        or not math.isfinite(score)
    ):
        raise DskitError("Expected a finite score for the planned metric")
    return dict(
        id=trial,
        status="completed",
        metric=metric,
        direction=state.get("direction"),
        score=score if metric else None,
        dataset=results["dataset"],
        split=results["split"],
        files=files,
    )
