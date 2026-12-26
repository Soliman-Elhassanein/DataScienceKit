from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .core import (
    ARTIFACTS,
    MANAGED_DIR,
    REQUIRED_CHECKS,
    STAGE_NAMES,
    DskitError,
    _active_study,
    _append_machine_event,
    _history_entries,
    _load_config,
    _markdown_rows,
    _stage_artifact,
    _stage_label,
    _stage_number,
    _study_state,
    _todo_count,
    _utc_now,
)
from .evidence import integrity_errors
from .git import _run_git, version_control_status
from .project import (
    append_project_log,
)
from .study import (
    PROFILES,
)


def write_handoff(root: Path, summary: str, next_action: str, blockers: str = "None known") -> Path:
    if not summary.strip() or not next_action.strip():
        raise DskitError("handoff summary and next action cannot be empty")
    study = _active_study(root)
    status = project_status(root)
    git = status["version_control"]
    revision = _run_git(root, "rev-parse", "HEAD")
    commit = revision.stdout.strip() if revision.returncode == 0 else "unborn branch"
    next_stage = status["next_stage"]["name"] if status["next_stage"] else "Required steps complete"
    current_stage = status["current_step"]["label"]
    continuity = status.get("continuity", {})
    recent_experiment = continuity.get("latest_experiment") or "None recorded"
    decisions = _recent_decisions(root, status["active_study"])
    evidence = (
        "\n".join(f"- {note}" for note in decisions) or "See history/ and artifacts/manifest.md."
    )
    content = f"""# Handoff — {study.name}

- Updated: {_utc_now()}
- Git base commit: {commit}
- Study entry: {_study_state(study).get("current_entry")}
- Git branch: {git.get("branch") or "unborn branch"}
- Working tree at handoff: {"dirty" if git.get("dirty") else "clean"}
- Current IBM stage: {current_stage}
- Next IBM stage: {next_stage}

## Current state

{summary.strip()}

## Decisions and evidence

{evidence}

## Blockers and unknowns

{blockers.strip()}

## Open work and checks

- Open work items: {continuity.get("open_work", 0)}
- Unpassed evidence gates: {continuity.get("open_checks", len(REQUIRED_CHECKS))}

## Most recent experiment

{recent_experiment}

## Exact next action

{next_action.strip()}
"""
    destination = study / "HANDOFF.md"
    destination.write_text(content, encoding="utf-8")
    _append_machine_event(root, "handoff_written", handoff=destination.relative_to(root).as_posix())
    append_project_log(root, summary.strip(), "handoff", current_stage)
    return destination


def project_status(root: Path) -> dict[str, Any]:
    config = _load_config(root)
    principles = root / MANAGED_DIR / "memory" / "principles.md"
    result: dict[str, Any] = {
        "project_root": str(root),
        "tool_version": config.get("tool_version"),
        "principles": {
            "path": str(principles),
            "complete": _todo_count(principles) == 0,
            "todo_count": _todo_count(principles),
        },
        "active_study": config.get("active_study"),
        "methodology": config.get("methodology"),
        "project_log": str(root / MANAGED_DIR / "logs" / "project.md"),
        "machine_log": str(root / MANAGED_DIR / "logs" / "machine.jsonl"),
        "thoughts": str(root / MANAGED_DIR / "thoughts" / "backlog.md"),
        "quality_reviews": [],
        "version_control": version_control_status(root),
        "artifacts": {},
        "continuity": {},
        "current_step": None,
        "next_stage": None,
    }
    active = config.get("active_study")
    if active:
        study = root / active
        state = _study_state(study)
        kind = state.get("kind", "full")
        if kind not in PROFILES:
            raise DskitError(f"Unknown study kind: {kind}")
        result["kind"] = kind
        result["metric"] = state.get("metric")
        result["direction"] = state.get("direction")
        result["title"] = state.get("title", study.name)
        current_number = int(state.get("current_step", 1))
        current_artifact = _stage_artifact(current_number)
        current_path = study / state.get("current_entry", "")
        result["current_step"] = {
            "number": current_number,
            "name": STAGE_NAMES[current_artifact],
            "label": _stage_label(current_artifact),
            "path": str(current_path),
            "iteration": int(state.get("iteration", 1)),
        }
        latest = {}
        for _, artifact, path in _history_entries(study):
            # Returning to an earlier step supersedes downstream conclusions.
            latest = {name: previous for name, previous in latest.items() if name < artifact}
            latest[artifact] = path
        for artifact in ARTIFACTS:
            path = latest.get(artifact, study / "history" / artifact)
            count = _todo_count(path)
            result["artifacts"][artifact] = {
                "stage": STAGE_NAMES[artifact],
                "required": _stage_number(artifact) in PROFILES[kind][0] or artifact in latest,
                "path": str(path),
                "complete": count == 0,
                "todo_count": count,
            }
            if (
                result["next_stage"] is None
                and count != 0
                and (_stage_number(artifact) in PROFILES[kind][0] or artifact in latest)
            ):
                result["next_stage"] = {
                    "name": STAGE_NAMES[artifact],
                    "artifact": artifact,
                    "path": str(path),
                }
        plan_rows = _markdown_rows(study / "work" / "plan.md")
        check_rows = _markdown_rows(study / "work" / "checks.md")
        experiment_rows = _markdown_rows(study / "experiments" / "registry.md")
        artifact_rows = _markdown_rows(study / "artifacts" / "manifest.md")
        experiment_ids = [row[0] for row in experiment_rows if re.fullmatch(r"EXP-\d{3}", row[0])]
        result["continuity"] = {
            "handoff": str(study / "HANDOFF.md"),
            "work_plan": str(study / "work" / "plan.md"),
            "checks": str(study / "work" / "checks.md"),
            "experiment_registry": str(study / "experiments" / "registry.md"),
            "artifact_manifest": str(study / "artifacts" / "manifest.md"),
            "history": str(study / "history"),
            "open_work": sum(
                len(row) > 1 and row[1].lower() not in {"done", "abandoned"} for row in plan_rows
            ),
            "open_checks": sum(
                len(row) > 2 and row[2].lower() not in {"passed", "not applicable"}
                for row in check_rows
            ),
            "experiment_count": len(experiment_ids),
            "latest_experiment": experiment_ids[-1] if experiment_ids else None,
            "registered_artifact_count": sum(
                bool(row) and re.fullmatch(r"ART-\d{3}", row[0]) is not None
                for row in artifact_rows
            ),
        }
    quality_dir = root / MANAGED_DIR / "quality"
    if quality_dir.is_dir():
        result["quality_reviews"] = [
            path.relative_to(root).as_posix()
            for path in sorted(quality_dir.glob("*-code-quality.md"))
        ]
    return result


def _recent_decisions(root, active):
    path = root / MANAGED_DIR / "logs/project.md"
    if not path.is_file():
        return []
    log_lines = path.read_text(encoding="utf-8").splitlines()
    return [
        block.split("- Note: ", 1)[1].strip()
        for block in "\n".join(log_lines).split("\n## ")
        if " — decision" in block.split("\n")[0]
        and "- Note: " in block
        and f"- Study: `{active}`" in block
    ][-3:]


def project_context(root: Path) -> dict[str, Any]:
    status = project_status(root)
    log_path = root / MANAGED_DIR / "logs" / "project.md"
    log_lines = log_path.read_text(encoding="utf-8").splitlines() if log_path.is_file() else []
    status["recent_project_log"] = log_lines[-24:]
    studies = root / MANAGED_DIR / "studies"
    status["studies"] = (
        sorted(path.name for path in studies.iterdir() if path.is_dir()) if studies.is_dir() else []
    )
    handoff = status.get("continuity", {}).get("handoff")
    status["handoff_snapshot"] = (
        Path(handoff).read_text(encoding="utf-8") if handoff and Path(handoff).is_file() else None
    )
    snapshot = status["handoff_snapshot"] or ""
    warnings = []
    status["warnings"] = warnings
    status["decisions"] = _recent_decisions(root, status["active_study"])
    if status["active_study"]:
        study = root / status["active_study"]
        warnings.extend(integrity_errors(root, _markdown_rows(study / "artifacts/manifest.md")))
        entry = re.search(r"^- Study entry: (.+)$", snapshot, re.M)
        if entry and entry[1] != _study_state(study).get("current_entry"):
            warnings.append("Study advanced since handoff. Recheck the saved next action.")
        commit = re.search(r"^- Git base commit: ([a-f0-9]{40,64})$", snapshot, re.M)
        if (
            commit
            and _run_git(
                root, "diff", "--quiet", commit[1], "--", ".", ":(exclude).dskit/**"
            ).returncode
        ):
            warnings.append("Tracked files differ from the handoff base. Review changes.")
    return status


def print_context(context):
    step = context["current_step"]
    if not step:
        print('No active study. Run dskit new "Your question"')
        return
    phase = (
        "Define",
        "Define",
        "Explore",
        "Explore",
        "Explore",
        "Analyze",
        "Analyze",
        "Verify",
        "Deliver",
        "Deliver",
    )[step["number"] - 1]
    print(f"{context['title']} | {phase} | {step['label']} | iteration {step['iteration']}")
    git = context["version_control"]
    print(f"Git {git.get('branch')} ({'dirty' if git.get('dirty') else 'clean'})")
    for warning in context["warnings"]:
        print(f"Warning: {warning}")
    snapshot = context["handoff_snapshot"] or ""
    sections = dict(re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", snapshot, re.M | re.S))
    for key, label in [
        ("Current state", "Summary"),
        ("Blockers and unknowns", "Blockers"),
        ("Exact next action", "Next"),
    ]:
        value = sections.get(key, "").strip()
        if value and "[TODO" not in value:
            print(f"{label}: {value}")
        elif label == "Next":
            print(f"No handoff yet. Review {step['path']}")
    for decision in context["decisions"]:
        print(f"Decision: {decision}")
    info = context["continuity"]
    print(
        f"Evidence: {info['registered_artifact_count']} artifacts, {info['experiment_count']} experiments, {info['open_checks']} open checks"
    )


def _print_status(status: dict[str, Any]) -> None:
    principles = status["principles"]
    marker = "complete" if principles["complete"] else f"{principles['todo_count']} TODOs"
    print(f"Project: {status['project_root']}")
    print(f"Principles: {marker}")
    print(f"Active study: {status['active_study'] or 'none'}")
    version_control = status["version_control"]
    if version_control.get("repository"):
        branch = version_control.get("branch") or "unborn branch"
        state = "dirty" if version_control.get("dirty") else "clean"
        print(f"Version control: Git ({branch}, {state})")
    else:
        print("Version control: REQUIRED — Git repository not found")
    if status["current_step"]:
        current = status["current_step"]
        print(f"Current step: {current['label']} (iteration {current['iteration']})")
    if status["next_stage"]:
        print(f"Next incomplete stage: {status['next_stage']['name']}")
    continuity = status.get("continuity", {})
    if continuity:
        print(
            "Continuity: "
            f"{continuity['open_work']} open work, "
            f"{continuity['open_checks']} open gates, "
            f"{continuity['experiment_count']} experiments, "
            f"{continuity['registered_artifact_count']} registered artifacts"
        )
    for artifact in status["artifacts"].values():
        if artifact["todo_count"] == -1:
            if not artifact["required"]:
                continue
            marker = "missing"
        elif artifact["complete"]:
            marker = "complete"
        else:
            marker = f"{artifact['todo_count']} TODOs"
        print(f"  {artifact['stage']}: {marker}")
