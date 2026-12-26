from __future__ import annotations

import re
from importlib.resources import as_file
from pathlib import Path
from typing import Any

from .core import (
    ARTIFACTS,
    MANAGED_DIR,
    PROFILES,
    STUDY_SUPPORT_FILES,
    DskitError,
    _active_study,
    _append_machine_event,
    _create_history_entry,
    _load_config,
    _replace_placeholder_row,
    _resource_path,
    _safe_cell,
    _stage_artifact,
    _stage_label,
    _study_state,
    _utc_now,
    _write_json,
)
from .core import (
    study_checks as study_checks,
)
from .project import (
    append_project_log,
    install_support,
)
from .trials import scaffold


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:60].rstrip("-") or "study"


def new_study(
    root: Path,
    title: str,
    kind: str = "eda",
    *,
    metric: str | None = None,
    direction: str | None = None,
) -> Path:
    if (metric is None and direction is not None) or (
        metric is not None and (not metric.strip() or direction not in {"min", "max"})
    ):
        raise DskitError("Supply --metric and --direction together")
    if kind not in PROFILES or not title.strip():
        raise DskitError("Provide a study title and supported kind")
    studies = root / MANAGED_DIR / "studies"
    studies.mkdir(parents=True, exist_ok=True)
    existing_numbers = []
    for path in studies.iterdir():
        match = re.match(r"^(\d{3})-", path.name)
        if path.is_dir() and match:
            existing_numbers.append(int(match.group(1)))
    number = max(existing_numbers, default=0) + 1
    study = studies / f"{number:03d}-{_slugify(title)}"
    if study.exists():
        raise DskitError(f"study already exists: {study}")
    study.mkdir()

    for relative in STUDY_SUPPORT_FILES:
        install_support(root, study, relative, title.strip(), kind)

    _write_json(
        study / "STATE.json",
        {
            "kind": kind,
            "metric": metric,
            "direction": direction,
            "title": title.strip(),
            "current_step": 1,
            "iteration": 1,
        },
    )
    first = _create_history_entry(root, study, ARTIFACTS[0], "Study created.")
    state = _study_state(study)
    state["current_entry"] = first.relative_to(study).as_posix()
    _write_json(study / "STATE.json", state)

    config = _load_config(root)
    config["active_study"] = study.relative_to(root).as_posix()
    _write_json(root / MANAGED_DIR / "config.json", config)
    _append_machine_event(
        root, "study_created", title=title.strip(), study=study.relative_to(root).as_posix()
    )
    append_project_log(root, f"Created and activated study: {title.strip()}", "study")
    return study


def new_experiment(root: Path, title: str) -> Path:
    if not title.strip():
        raise DskitError("experiment title cannot be empty")
    study = _active_study(root)
    experiments = study / "experiments"
    experiments.mkdir(parents=True, exist_ok=True)
    registry = experiments / "registry.md"
    if not registry.exists():
        if any(experiments.glob("EXP-*.md")):
            raise DskitError("Restore the missing registry before adding another experiment")
        source = root / MANAGED_DIR / "templates/experiments/registry.md"
        if not source.exists():
            source = _resource_path("study", "experiments", "registry.md")
        registry.write_text(
            source.read_text(encoding="utf-8").replace(
                "{{STUDY_TITLE}}", _study_state(study).get("title", study.name)
            ),
            encoding="utf-8",
        )
    numbers = [
        int(match.group(1))
        for path in experiments.glob("EXP-*.md")
        if (match := re.match(r"EXP-(\d{3})\.md$", path.name))
    ]
    experiment_id = f"EXP-{max(numbers, default=0) + 1:03d}"
    destination = experiments / f"{experiment_id}.md"
    template = experiments / "EXPERIMENT-TEMPLATE.md"
    if not template.is_file():
        template = root / MANAGED_DIR / "templates/experiments/EXPERIMENT-TEMPLATE.md"
    if not template.is_file():
        template = _resource_path("study", "experiments", "EXPERIMENT-TEMPLATE.md")
    with as_file(template) as source_path:
        content = source_path.read_text(encoding="utf-8")
    content = (
        content.replace("{{EXPERIMENT_ID}}", experiment_id)
        .replace("{{EXPERIMENT_TITLE}}", title.strip())
        .replace("{{CREATED_AT}}", _utc_now())
    )
    scaffold(root, study, experiment_id, title.strip())
    destination.write_text(content, encoding="utf-8")
    registry = experiments / "registry.md"
    if not registry.is_file():
        raise DskitError(f"missing experiment registry: {registry.relative_to(root)}")
    row = (
        f"| {experiment_id} | Planned | {_safe_cell(title)} | [TODO] | Not run | "
        f"[{experiment_id}.md]({experiment_id}.md) |"
    )
    _replace_placeholder_row(registry, row)
    _append_machine_event(
        root,
        "experiment_created",
        experiment_id=experiment_id,
        record=destination.relative_to(root).as_posix(),
    )
    return destination


def set_current_step(root: Path, number: int, reason: str) -> dict[str, Any]:
    if not reason.strip():
        raise DskitError("a reason is required for every step transition")
    artifact = _stage_artifact(number)
    study = _active_study(root)
    state = _study_state(study)
    previous = int(state.get("current_step", 1))
    iteration = int(state.get("iteration", 1)) + (number < previous)
    entry = _create_history_entry(root, study, artifact, reason)
    state.update(
        {
            "current_step": number,
            "iteration": iteration,
            "current_entry": entry.relative_to(study).as_posix(),
            "updated_at": _utc_now(),
        }
    )
    _write_json(study / "STATE.json", state)
    _append_machine_event(
        root,
        "step_changed",
        history_entry=entry.relative_to(study).as_posix(),
        from_step=previous,
        to_step=number,
        reason=reason.strip(),
    )
    append_project_log(root, reason.strip(), "iteration", _stage_label(artifact))
    return {"step": number, "label": _stage_label(artifact), "iteration": iteration}


def activate_study(root: Path, study_name: str) -> Path:
    studies = root / MANAGED_DIR / "studies"
    candidates = [path for path in studies.iterdir() if path.is_dir()] if studies.is_dir() else []
    matches = [
        path for path in candidates if path.name == study_name or path.name.startswith(study_name)
    ]
    if not matches:
        raise DskitError(f"study not found: {study_name}")
    if len(matches) > 1:
        raise DskitError(f"study name is ambiguous: {study_name}")
    study = matches[0]
    config = _load_config(root)
    config["active_study"] = study.relative_to(root).as_posix()
    _write_json(root / MANAGED_DIR / "config.json", config)
    _append_machine_event(root, "study_activated", study=study.relative_to(root).as_posix())
    return study
