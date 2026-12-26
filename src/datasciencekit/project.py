from __future__ import annotations

import hashlib
import re
import shutil
import uuid
from datetime import datetime, timezone
from importlib.resources import as_file
from pathlib import Path
from typing import Any

from datasciencekit import __version__

from .core import (
    ARTIFACTS,
    MANAGED_DIR,
    STUDY_SUPPORT_FILES,
    DskitError,
    _append_machine_event,
    _create_history_entry,
    _history_entries,
    _load_config,
    _resource_path,
    _stage_artifact,
    _stage_number,
    _study_state,
    _utc_now,
    _write_json,
    study_checks,
)
from .git import ensure_git_repository


def _resource_conflicts(source_parts: tuple[str, ...], destination: Path) -> list[Path]:
    source = _resource_path(*source_parts)
    with as_file(source) as source_path:
        return [
            destination / item.relative_to(source_path)
            for item in sorted(source_path.rglob("*"))
            if item.is_file()
            and ".ruff_cache" not in item.parts
            and item.name != ".gitignore"
            and (destination / item.relative_to(source_path)).exists()
        ]


def _copy_resource_tree(
    source_parts: tuple[str, ...], destination: Path, force: bool
) -> list[Path]:
    written: list[Path] = []
    source = _resource_path(*source_parts)
    with as_file(source) as source_path:
        items = [
            item
            for item in sorted(source_path.rglob("*"))
            if item.is_file() and ".ruff_cache" not in item.parts
        ]
        conflicts = [destination / item.relative_to(source_path) for item in items]
        conflicts = [
            target for target in conflicts if target.exists() and target.name != ".gitignore"
        ]
        if conflicts and not force:
            rendered = "\n".join(f"- {target}" for target in conflicts)
            raise DskitError(f"managed files already exist:\n{rendered}")
        for item in items:
            relative = item.relative_to(source_path)
            target = destination / relative
            if item.name == ".gitignore" and target.exists():
                required = item.read_text(encoding="utf-8").splitlines()
                existing = target.read_text(encoding="utf-8")
                missing = [line for line in required if line and line not in existing.splitlines()]
                if missing:
                    target.write_text(
                        existing.rstrip() + "\n" + "\n".join(missing) + "\n", encoding="utf-8"
                    )
                    written.append(target)
                continue
            durable_state = relative.parts[:2] in {
                (".dskit", "logs"),
                (".dskit", "memory"),
                (".dskit", "quality"),
                (".dskit", "templates"),
                (".dskit", "thoughts"),
            }
            if force and target.exists() and durable_state:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(item, target)
            written.append(target)
    return written


def append_project_log(root: Path, message: str, kind: str, stage: str | None = None) -> None:
    config = _load_config(root)
    path = root / MANAGED_DIR / "logs" / "project.md"
    label = f" — {stage}" if stage else ""
    entry = (
        f"\n## {_utc_now()} — {kind}{label}\n\n"
        f"- Study: `{config.get('active_study') or 'project-wide'}`\n"
        f"- Note: {message.strip()}\n"
    )
    with path.open("a", encoding="utf-8") as stream:
        stream.write(entry)
    _append_machine_event(root, "project_log_appended", kind=kind, stage=stage)


def append_thought(root: Path, thought: str) -> str:
    config = _load_config(root)
    thought_id = f"TH-{datetime.now(timezone.utc):%Y%m%d}-{uuid.uuid4().hex[:6]}"
    path = root / MANAGED_DIR / "thoughts" / "backlog.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = (
        f"\n## {thought_id} — Proposed\n\n"
        f"- Captured: {_utc_now()}\n"
        f"- Study: `{config.get('active_study') or 'project-wide'}`\n"
        f"- Thought: {thought.strip()}\n"
        "- Evidence needed: Not assessed\n"
        "- Decision: Not evaluated\n"
    )
    with path.open("a", encoding="utf-8") as stream:
        stream.write(entry)
    _append_machine_event(root, "thought_captured", thought_id=thought_id)
    return thought_id


def new_quality_review(root: Path, scope: str = "Entire data-science project") -> Path:
    created_at = _utc_now()
    review_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}"
    reviews = root / MANAGED_DIR / "quality"
    reviews.mkdir(parents=True, exist_ok=True)
    destination = reviews / f"{review_id}-code-quality.md"
    override = root / MANAGED_DIR / "templates" / "code-quality.md"
    source = override if override.is_file() else _resource_path("quality", "code-quality.md")
    with as_file(source) as source_path:
        content = source_path.read_text(encoding="utf-8")
    content = content.replace("{{SCOPE}}", scope.strip()).replace("{{CREATED_AT}}", created_at)
    destination.write_text(content, encoding="utf-8")
    _append_machine_event(
        root,
        "quality_review_created",
        scope=scope.strip(),
        report=destination.relative_to(root).as_posix(),
    )
    return destination


def find_project_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if (candidate / MANAGED_DIR / "config.json").is_file():
            return candidate
    raise DskitError("not inside a DataScienceKit project; run `dskit init` first")


# Only retire unmodified 0.6 instructions. Preserve local edits and sibling files.
LEGACY_SKILLS = {
    "dskit-code": ["e841ab65f4c9cd4dd537cc1c393a4385dd0d448dcafe1ba07319b4dcd64c9073"],
    "dskit-deploy-feedback": [
        "be0e8a4a88a9ba92c8e4558b44fca0aee749a4ef7f5c901b347b49e04d81dd34",
        "e4d6d7753af207b49941d8278e2d2d0730dedf5578ae982835a816ab22ff2921",
    ],
    "dskit-model-evaluate": [
        "8203dfc6253f8e4ceb387cb7a500184e5bcea3c8d5b4abfd38cfb330052882cb",
        "d4a42a79f6d9982979f3629d468876a50ed8aaa129075170060b03efaae6813e",
    ],
    "dskit-principles": ["913f2944058236dc0963398c20d389548740b12d2eac4873afd27f84b246db9c"],
    "dskit-quality": [
        "036f2cd4a11f7c66a04ba844c4ade2637c0249c1f9330cce2a5aa30770c09934",
        "7a304419b12a35199307cba23e2f11e93149e7e1e1ada9aadcaf893ed3f395eb",
    ],
    "dskit-require-collect": ["bafecfadbdc969230643b667925a86190b22333f0e57ef672538256312a0948c"],
    "dskit-resume": ["d04622fd844fe5e829763797fef30ccc92a1b8627baf8320171d815413e69842"],
    "dskit-setup-the-dir": ["60f22d50132c296786848e3d73e51fadb75b5783098b734cb2293e93a0249dcd"],
    "dskit-think": ["57c4560e170dcd569e6d217c263a3dd083dd4e38fe41c0f3f6f1c75429a2ee69"],
    "dskit-understand-prepare": [
        "d087d951a388d367b24a17c09923833082c2a8ff2136237216b0824f83cf6efa"
    ],
    "dskit-understand": ["89aa7bc1398869d7f6df613cd45e0d6780538f36cbf25e451e7381dd8ba46f19"],
}


def _archive_legacy_skills(root):
    for name, digests in LEGACY_SKILLS.items():
        path = root / ".agents" / "skills" / name / "SKILL.md"
        backup = root / MANAGED_DIR / "legacy-skills" / (name + ".md")
        if (
            path.is_file()
            and not backup.exists()
            and hashlib.sha256(path.read_bytes()).hexdigest() in digests
        ):
            backup.parent.mkdir(parents=True, exist_ok=True)
            path.rename(backup)


def init_project(target: Path, force: bool = False) -> list[Path]:
    target = target.resolve()
    target.mkdir(parents=True, exist_ok=True)
    config_path = target / MANAGED_DIR / "config.json"
    if config_path.exists() and not force:
        raise DskitError(f"DataScienceKit is already initialized at {target}")

    if not force:
        conflicts = _resource_conflicts(("project",), target)
        if conflicts:
            rendered = "\n".join(f"- {path}" for path in conflicts)
            raise DskitError(f"managed files already exist:\n{rendered}")

    git_root = ensure_git_repository(target)

    previous_config: dict[str, Any] = {}
    if config_path.exists() and force:
        previous_config = _load_config(target)

    written = _copy_resource_tree(("project",), target, force)
    if force:
        written.extend(_install_missing_study_support(target))
        _archive_legacy_skills(target)
    _write_json(
        config_path,
        {
            **previous_config,
            "schema_version": 5,
            "git": previous_config.get("git", {"commit": "manual"}),
            "tool_version": __version__,
            "active_study": previous_config.get("active_study"),
            "methodology": "IBM Data Science Methodology",
            "version_control": "git",
        },
    )
    if config_path not in written:
        written.append(config_path)
    machine_log = target / MANAGED_DIR / "logs" / "machine.jsonl"
    _append_machine_event(target, "project_initialized", force=force, git_root=str(git_root))
    if machine_log not in written:
        written.append(machine_log)
    return written


def install_support(root, study, relative, title, kind):
    override = root / MANAGED_DIR / "templates" / relative
    source = override if override.is_file() else _resource_path("study", *Path(relative).parts)
    content = source.read_text(encoding="utf-8")
    if relative == "work/checks.md" and not override.is_file():
        checks = study_checks(kind)
        content = "".join(
            line
            for line in content.splitlines(True)
            if not line.startswith("| CHK-") or line.split("|")[1].strip() in checks
        )
    destination = study / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(content.replace("{{STUDY_TITLE}}", title), encoding="utf-8")


def _install_missing_study_support(root: Path) -> list[Path]:
    studies = root / MANAGED_DIR / "studies"
    if not studies.is_dir():
        return []
    installed: list[Path] = []

    for study in sorted(path for path in studies.iterdir() if path.is_dir()):
        title = re.sub(r"^\d{3}-", "", study.name).replace("-", " ").title()
        if not _history_entries(study):
            for sequence, artifact in enumerate(ARTIFACTS, start=1):
                folder_source = study / Path(artifact).stem / "README.md"
                flat_source = study / artifact
                source = folder_source if folder_source.is_file() else flat_source
                if not source.is_file():
                    continue
                destination = study / "history" / f"{sequence:03d}-{artifact}"
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(source), str(destination))
                installed.append(destination)
            if not _history_entries(study):
                state = _study_state(study)
                first = _create_history_entry(root, study, ARTIFACTS[0], "Imported existing study.")
                state["current_entry"] = first.relative_to(study).as_posix()
                state.setdefault("current_step", 1)
                state.setdefault("iteration", 1)
                state.setdefault("title", title)
                _write_json(study / "STATE.json", state)
                installed.append(first)
            else:
                state = _study_state(study)
                current_number = int(state.get("current_step", 1))
                current_artifact = _stage_artifact(current_number)
                entries = _history_entries(study)
                matching = [path for _, artifact, path in entries if artifact == current_artifact]
                current = matching[-1] if matching else entries[-1][2]
                state.update(
                    {
                        "title": state.get("title", title),
                        "current_step": _stage_number(current.name.split("-", 1)[1]),
                        "iteration": int(state.get("iteration", 1)),
                        "current_entry": current.relative_to(study).as_posix(),
                    }
                )
                _write_json(study / "STATE.json", state)
        relative_files = list(STUDY_SUPPORT_FILES)
        if "kind" not in _study_state(study):
            relative_files.extend(["experiments/registry.md", "experiments/EXPERIMENT-TEMPLATE.md"])
        for relative in relative_files:
            destination = study / relative
            if destination.exists():
                continue
            metadata = _study_state(study)
            install_support(
                root, study, relative, metadata.get("title", title), metadata.get("kind", "full")
            )
            installed.append(destination)
        state = study / "STATE.json"
        if not state.exists():
            entries = _history_entries(study)
            first = (
                entries[-1][2]
                if entries
                else _create_history_entry(root, study, ARTIFACTS[0], "Imported existing study.")
            )
            _write_json(
                state,
                {
                    "title": title,
                    "current_step": _stage_number(first.name.split("-", 1)[1]),
                    "iteration": 1,
                    "current_entry": first.relative_to(study).as_posix(),
                },
            )
            installed.append(state)
    return installed
