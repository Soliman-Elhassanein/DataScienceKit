"""Verify current local snapshots without fetching external references."""

import hashlib
import re
from pathlib import Path


def fingerprint(path: Path) -> str:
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
            elif fingerprint(path) != row[3].lower():
                errors.append(f"{row[0]} fingerprint mismatch: {name}")
        except (OSError, RuntimeError) as exc:
            errors.append(f"Cannot verify {name}: {exc}")
    return errors
