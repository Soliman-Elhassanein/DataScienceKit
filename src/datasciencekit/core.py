from __future__ import annotations

import contextlib
import json
import re
from datetime import datetime, timezone
from importlib.resources import as_file, files
from pathlib import Path
from typing import Any

from datasciencekit import __version__

MANAGED_DIR = ".dskit"
ARTIFACTS = (
    "01-business-understanding.md",
    "02-analytic-approach.md",
    "03-data-requirements.md",
    "04-data-collection.md",
    "05-data-understanding.md",
    "06-data-preparation.md",
    "07-modeling.md",
    "08-evaluation.md",
    "09-deployment.md",
    "10-feedback.md",
)

STUDY_SUPPORT_FILES = (
    "HANDOFF.md",
    "work/plan.md",
    "work/checks.md",
    "artifacts/manifest.md",
)

REQUIRED_CHECKS = {
    "CHK-001": "Business success threshold declared",
    "CHK-002": "Data snapshot fingerprint recorded",
    "CHK-003": "Leakage audit completed",
    "CHK-004": "Baseline evaluated",
    "CHK-005": "Uncertainty reported",
    "CHK-006": "Evaluation links experiment IDs",
    "CHK-007": "Deployment owner named",
    "CHK-008": "Feedback plan defined",
}

STAGE_NAMES = {
    artifact: name
    for artifact, name in zip(
        ARTIFACTS,
        (
            "Business Understanding",
            "Analytic Approach",
            "Data Requirements",
            "Data Collection",
            "Data Understanding",
            "Data Preparation",
            "Modeling",
            "Evaluation",
            "Deployment",
            "Feedback",
        ),
        strict=True,
    )
}


class DskitError(RuntimeError):
    """A user-facing CLI error."""


def _resource_path(*parts: str):
    return files("datasciencekit").joinpath("resources", *parts)


def _stage_number(artifact: str) -> int:
    return int(Path(artifact).stem.split("-", 1)[0])


def _stage_artifact(number: int) -> str:
    if number < 1 or number > len(ARTIFACTS):
        raise DskitError("step must be an integer from 1 through 10")
    try:
        return ARTIFACTS[number - 1]
    except IndexError as exc:
        raise DskitError("step must be an integer from 1 through 10") from exc


def _stage_label(artifact: str) -> str:
    return f"{_stage_number(artifact):02d} — {STAGE_NAMES[artifact]}"


def _study_state(study: Path) -> dict[str, Any]:
    path = study / "STATE.json"
    if not path.is_file():
        return {"current_step": 1, "iteration": 1}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DskitError(f"cannot read study state: {exc}") from exc


def _history_entries(study: Path) -> list[tuple[int, str, Path]]:
    history = study / "history"
    if not history.is_dir():
        return []
    entries: list[tuple[int, str, Path]] = []
    for path in history.glob("*.md"):
        match = re.fullmatch(r"(\d{3})-(\d{2}-.+\.md)", path.name)
        if match and match.group(2) in ARTIFACTS:
            entries.append((int(match.group(1)), match.group(2), path))
    return sorted(entries)


def _create_history_entry(root: Path, study: Path, artifact: str, reason: str) -> Path:
    entries = _history_entries(study)
    sequence = max((entry[0] for entry in entries), default=0) + 1
    title = _study_state(study).get("title") or study.name
    overrides = root / MANAGED_DIR / "templates"
    source = (
        overrides / artifact
        if (overrides / artifact).is_file()
        else _resource_path("study", artifact)
    )
    with as_file(source) as source_path:
        template = source_path.read_text(encoding="utf-8")
    content = template.replace("{{STUDY_TITLE}}", str(title))
    metadata = (
        f"<!-- History entry: {sequence:03d}; IBM step: {_stage_number(artifact):02d}; "
        f"Created: {_utc_now()}; Reason: {_safe_cell(reason)} -->\n\n"
    )
    destination = study / "history" / f"{sequence:03d}-{artifact}"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(metadata + content, encoding="utf-8")
    return destination


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _append_machine_event(root: Path, event: str, **details: Any) -> None:
    config_path = root / MANAGED_DIR / "config.json"
    active_study = None
    if config_path.is_file():
        with contextlib.suppress(OSError, json.JSONDecodeError):
            active_study = json.loads(config_path.read_text(encoding="utf-8")).get("active_study")
    payload = {
        "timestamp": _utc_now(),
        "event": event,
        "tool_version": __version__,
        "active_study": active_study,
        "details": details,
    }
    path = root / MANAGED_DIR / "logs" / "machine.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(payload, sort_keys=True) + "\n")


def _load_config(root: Path) -> dict[str, Any]:
    try:
        return json.loads((root / MANAGED_DIR / "config.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DskitError(f"cannot read {MANAGED_DIR}/config.json: {exc}") from exc


def _active_study(root: Path) -> Path:
    active = _load_config(root).get("active_study")
    if not active:
        raise DskitError('no active study; run `dskit new "STUDY TITLE"`')
    study = root / active
    if not study.is_dir():
        raise DskitError(f"active study does not exist: {active}")
    return study


def _markdown_rows(path: Path) -> list[list[str]]:
    if not path.is_file():
        return []
    rows: list[list[str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or re.match(r"^\|[-:| ]+\|$", line):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells and cells[0] not in {"ID", "[TODO]"}:
            rows.append(cells)
    return rows


def _safe_cell(value: str) -> str:
    return " ".join(value.strip().replace("|", "/").splitlines())


def _replace_placeholder_row(path: Path, row: str) -> None:
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()
    replaced = False
    output: list[str] = []
    for line in lines:
        if not replaced and line.startswith("| [TODO]"):
            output.append(row)
            replaced = True
        else:
            output.append(line)
    if not replaced:
        output.append(row)
    path.write_text("\n".join(output) + "\n", encoding="utf-8")


def _todo_count(path: Path) -> int:
    if not path.is_file():
        return -1
    text = path.read_text(encoding="utf-8")
    return text.count("[TODO") if text.strip() else 1


PROFILES = {
    "eda": ((1, 5, 8), (1, 2, 5)),
    "statistical": ((1, 2, 5, 7, 8), (1, 2, 5, 6)),
    "predictive": ((1, 2, 5, 6, 7, 8), (1, 2, 3, 4, 5, 6)),
    "full": (tuple(range(1, 11)), tuple(range(1, 9))),
}


def study_checks(kind):
    return {f"CHK-{number:03d}" for number in PROFILES[kind][1]}
