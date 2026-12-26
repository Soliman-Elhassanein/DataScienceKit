"""Verify current local snapshots without fetching external references."""

import hashlib
import re
from pathlib import Path

from .core import (
    DskitError,
    _active_study,
    _append_machine_event,
    _markdown_rows,
    _replace_placeholder_row,
    _safe_cell,
    _utc_now,
)


def fingerprint_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def integrity_errors(root: Path, rows: list[list[str]]) -> list[str]:
    errors = []
    latest = {row[2]: row for row in rows if len(row) >= 4 and row[0].startswith("ART-")}
    for name, row in latest.items():
        if re.match(r"^[\w+.-]+://", name):
            continue
        try:
            path = (root / name).resolve()
            if not path.is_relative_to(root.resolve()) or not path.is_file():
                errors.append(f"{row[0]} missing or outside project: {name}")
            elif not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", row[3]):
                errors.append(f"{row[0]} requires a full sha256 fingerprint: {name}")
            elif fingerprint_file(path) != row[3].lower():
                errors.append(f"{row[0]} fingerprint mismatch: {name}")
        except (OSError, RuntimeError) as exc:
            errors.append(f"Cannot verify {name}: {exc}")
    return errors


def register_artifact(
    root: Path,
    path_or_uri: str,
    kind: str,
    source: str,
    fingerprint: str,
    notes: str = "—",
) -> str:
    required = {
        "path or URI": path_or_uri,
        "kind": kind,
        "source": source,
        "fingerprint": fingerprint,
    }
    if missing := [name for name, value in required.items() if not value.strip()]:
        raise DskitError(f"artifact fields cannot be empty: {', '.join(missing)}")
    study = _active_study(root)
    if fingerprint == "auto":
        local = (root / path_or_uri).resolve()
        if not local.is_relative_to(root.resolve()) or not local.is_file():
            raise DskitError("Auto fingerprint requires a file in the project")
        fingerprint = fingerprint_file(local)
    manifest = study / "artifacts" / "manifest.md"
    if not manifest.is_file():
        raise DskitError(f"missing artifact manifest: {manifest.relative_to(root)}")
    numbers = [
        int(row[0].split("-")[1])
        for row in _markdown_rows(manifest)
        if row and re.fullmatch(r"ART-\d{3}", row[0])
    ]
    artifact_id = f"ART-{max(numbers, default=0) + 1:03d}"
    values = (
        artifact_id,
        _safe_cell(kind),
        _safe_cell(path_or_uri),
        _safe_cell(fingerprint),
        _safe_cell(source),
        _utc_now(),
        _safe_cell(notes),
    )
    row = f"| {' | '.join(values)} |"
    _replace_placeholder_row(manifest, row)
    _append_machine_event(
        root,
        "artifact_registered",
        artifact_id=artifact_id,
        path_or_uri=path_or_uri,
        fingerprint=fingerprint,
    )
    return artifact_id
