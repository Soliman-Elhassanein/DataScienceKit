from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from .core import (
    DskitError,
)


def _run_git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=False,
        capture_output=True,
        text=True,
    )


def ensure_git_repository(root: Path) -> Path:
    if shutil.which("git") is None:
        raise DskitError("Git is required for every DataScienceKit project but was not found")
    existing = _run_git(root, "rev-parse", "--show-toplevel")
    if existing.returncode == 0:
        return Path(existing.stdout.strip()).resolve()
    initialized = _run_git(root, "init", "-b", "main")
    if initialized.returncode != 0:
        detail = initialized.stderr.strip() or initialized.stdout.strip()
        raise DskitError(f"could not initialize Git version control: {detail}")
    return root.resolve()


def version_control_status(root: Path) -> dict[str, Any]:
    if shutil.which("git") is None:
        return {"system": "git", "available": False, "repository": False}
    repository = _run_git(root, "rev-parse", "--show-toplevel")
    if repository.returncode != 0:
        return {"system": "git", "available": True, "repository": False}
    branch = _run_git(root, "branch", "--show-current")
    changes = _run_git(root, "status", "--short")
    return {
        "system": "git",
        "available": True,
        "repository": True,
        "root": str(Path(repository.stdout.strip()).resolve()),
        "branch": branch.stdout.strip() or None,
        "dirty": bool(changes.stdout.strip()),
        "change_count": len(changes.stdout.splitlines()),
    }
