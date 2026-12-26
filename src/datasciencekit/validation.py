from __future__ import annotations

import re
from pathlib import Path

from .context import project_status
from .core import (
    STUDY_SUPPORT_FILES,
    _markdown_rows,
    _todo_count,
)
from .evidence import integrity_errors
from .study import (
    study_checks,
)


def validate_project(root: Path, *, final: bool = True) -> list[str]:
    status = project_status(root)
    errors: list[str] = []
    if not status["version_control"].get("repository"):
        errors.append("Git version control is required")
    if not status["active_study"]:
        return [*errors, "no active study"]
    if status["active_study"]:
        study = root / status["active_study"]
        if not (study / "STATE.json").is_file():
            errors.append("missing study state")
        errors.extend(integrity_errors(root, _markdown_rows(study / "artifacts/manifest.md")))
        if (
            any((study / "experiments").glob("EXP-*.md"))
            and not (study / "experiments/registry.md").is_file()
        ):
            errors.append("missing experiment registry")
        if not final:
            current = status["current_step"]
            if not Path(current["path"]).is_file():
                errors.append("missing current study entry")
            for relative in STUDY_SUPPORT_FILES:
                if not (study / relative).is_file():
                    errors.append(f"missing continuity file: {relative}")
            for row in _markdown_rows(study / "work/checks.md"):
                if (
                    len(row) < 4
                    or row[2].lower() == "failed"
                    or (
                        row[2].lower() in {"passed", "not applicable"}
                        and (not row[3] or "[TODO" in row[3])
                    )
                ):
                    errors.append(f"failed or unsupported check: {row[0]}")
            return errors
    if not status["principles"]["complete"]:
        errors.append("project principles are incomplete")
    kind = status.get("kind", "full")
    for name, artifact in status["artifacts"].items():
        if not artifact["required"]:
            continue
        if artifact["todo_count"] == -1:
            errors.append(f"missing artifact: {name}")
        elif not artifact["complete"]:
            errors.append(f"incomplete artifact: {name} ({artifact['todo_count']} TODOs)")
    active = status["active_study"]
    study = root / active
    for relative in STUDY_SUPPORT_FILES:
        if not (study / relative).is_file():
            errors.append(f"missing continuity file: {relative}")

    plan = study / "work" / "plan.md"
    plan_rows = _markdown_rows(plan)
    if not plan_rows:
        errors.append("work plan has no durable work items")
    for row in plan_rows:
        if len(row) < 6:
            errors.append(f"malformed work-plan row: {row[0]}")
        elif row[1].lower() not in {"done", "abandoned"}:
            errors.append(f"open work item: {row[0]} ({row[1]})")
        elif "[TODO" in row[5]:
            errors.append(f"work item lacks evidence: {row[0]}")

    check_rows = {row[0]: row for row in _markdown_rows(study / "work" / "checks.md") if row}
    for check_id in sorted(study_checks(kind) | check_rows.keys()):
        row = check_rows.get(check_id)
        if row is None:
            errors.append(f"missing evidence gate: {check_id}")
        elif len(row) < 4:
            errors.append(f"malformed evidence gate: {check_id}")
        elif row[2].lower() not in {"passed", "not applicable"}:
            errors.append(f"unpassed evidence gate: {check_id} ({row[2]})")
        elif not row[3] or "[TODO" in row[3]:
            errors.append(f"evidence gate lacks evidence: {check_id}")

    experiment_rows = _markdown_rows(study / "experiments" / "registry.md")
    experiment_ids = [
        row[0] for row in experiment_rows if row and re.fullmatch(r"EXP-\d{3}", row[0])
    ]
    if not experiment_ids and kind != "eda":
        errors.append("no experiments recorded")
    for row in experiment_rows:
        if not row or not re.fullmatch(r"EXP-\d{3}", row[0]):
            continue
        experiment_id = row[0]
        if len(row) < 6:
            errors.append(f"malformed experiment registry row: {experiment_id}")
        elif row[1].lower() not in {"completed", "failed", "abandoned"}:
            errors.append(f"experiment is not finished: {experiment_id} ({row[1]})")
        elif any("[TODO" in cell for cell in row[2:]):
            errors.append(f"experiment registry row is incomplete: {experiment_id}")
        record = study / "experiments" / f"{experiment_id}.md"
        if not record.is_file():
            errors.append(f"missing experiment record: {experiment_id}")
        elif _todo_count(record) != 0:
            errors.append(f"incomplete experiment record: {experiment_id}")
    evaluation = Path(status["artifacts"]["08-evaluation.md"]["path"])
    evaluation_text = evaluation.read_text(encoding="utf-8") if evaluation.is_file() else ""
    if experiment_ids and not any(
        re.search(rf"\b{experiment_id}\b", evaluation_text) for experiment_id in experiment_ids
    ):
        errors.append("evaluation does not link a recorded experiment ID")

    manifest_rows = [
        row
        for row in _markdown_rows(study / "artifacts" / "manifest.md")
        if row and re.fullmatch(r"ART-\d{3}", row[0])
    ]
    if not manifest_rows:
        errors.append("no artifacts registered with provenance")
    for row in manifest_rows:
        if len(row) < 7 or any(not row[index] or "[TODO" in row[index] for index in (2, 3, 4)):
            errors.append(f"artifact lacks path, fingerprint, or source: {row[0]}")

    handoff = study / "HANDOFF.md"
    if handoff.is_file() and _todo_count(handoff) != 0:
        errors.append("handoff snapshot is incomplete")
    return errors
