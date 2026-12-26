from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable
from pathlib import Path

from datasciencekit import __version__

from .context import _print_status, print_context, project_context, project_status, write_handoff
from .core import ARTIFACTS as ARTIFACTS
from .core import STUDY_SUPPORT_FILES as STUDY_SUPPORT_FILES
from .core import (
    DskitError,
)
from .evidence import register_artifact
from .git import version_control_status
from .project import (
    append_project_log,
    append_thought,
    find_project_root,
    init_project,
    new_quality_review,
)
from .study import (
    PROFILES,
    activate_study,
    new_experiment,
    new_study,
    set_current_step,
)
from .trials import result_summary, trial_directory
from .validation import validate_project


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dskit",
        description="Artifact-driven workflows for reproducible data science.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init", help="initialize a project and install agent skills")
    init.add_argument("path", nargs="?", default=".")
    init.add_argument(
        "--force", action="store_true", help="replace only DataScienceKit-managed files"
    )

    new = subparsers.add_parser("new", help="create and activate a study")
    new.add_argument("title")
    new.add_argument("--metric")
    new.add_argument("--direction", choices=("min", "max"))
    new.add_argument("--kind", choices=PROFILES, default="eda")

    activate = subparsers.add_parser("activate", help="make an existing study active")
    activate.add_argument("study")

    step = subparsers.add_parser(
        "step", help="set the active numbered IBM step and record the transition"
    )
    step.add_argument("number", type=int, choices=range(1, 11))
    step.add_argument("--reason", required=True)

    status = subparsers.add_parser("status", help="show workflow artifact status")
    status.add_argument("--json", action="store_true", dest="as_json")

    context = subparsers.add_parser(
        "context", help="show durable context for a new agent or session"
    )
    context.add_argument("--full", action="store_true")
    context.add_argument("--json", action="store_true", dest="as_json")

    log = subparsers.add_parser("log", help="append a human-readable project log entry")
    log.add_argument("message")
    log.add_argument(
        "--kind", default="progress", choices=("decision", "progress", "finding", "handoff")
    )
    log.add_argument("--stage")

    thought = subparsers.add_parser(
        "thought", help="capture a possible future improvement without committing to it"
    )
    thought.add_argument("text")

    quality = subparsers.add_parser("quality", help="start a data-science code-quality review")
    quality.add_argument("--scope", default="Entire data-science project")
    quality.add_argument("--json", action="store_true", dest="as_json")

    experiment = subparsers.add_parser("experiment", help="create a durable experiment record")
    experiment.add_argument("title")
    experiment.add_argument("--json", action="store_true", dest="as_json")
    result = subparsers.add_parser(
        "result", help="Inspect a completed experiment and compute current fingerprints"
    )
    result.add_argument("trial")
    result.add_argument("--json", action="store_true", dest="as_json")

    artifact = subparsers.add_parser("artifact", help="register an output and its provenance")
    artifact.add_argument("path_or_uri")
    artifact.add_argument("--kind", required=True)
    artifact.add_argument("--source", required=True)
    artifact.add_argument("--fingerprint", default="auto")
    artifact.add_argument("--notes", default="—")

    handoff = subparsers.add_parser("handoff", help="write the active study handoff snapshot")
    handoff.add_argument("--summary", required=True)
    handoff.add_argument("--next", required=True, dest="next_action")
    handoff.add_argument("--blockers", default="None known")

    validate = subparsers.add_parser("validate", help="check that required artifacts are complete")
    validate.add_argument("--final", action="store_true")
    validate.add_argument("--json", action="store_true", dest="as_json")
    return parser


def run(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    if args.command == "init":
        target = Path(args.path)
        written = init_project(target, args.force)
        print(f"Initialized DataScienceKit in {target.resolve()}")
        print(f"Version control: Git ({version_control_status(target)['root']})")
        print(
            f"Installed {len(written)} managed files. Start with $dskit-start or dskit new 'Your question'."
        )
        return 0

    root = find_project_root()
    if args.command == "new":
        study = new_study(root, args.title, args.kind, metric=args.metric, direction=args.direction)
        print(json.dumps({"project_root": str(root), "study_dir": str(study)}, indent=2))
        return 0
    if args.command == "activate":
        study = activate_study(root, args.study)
        print(f"Active study: {study.relative_to(root).as_posix()}")
        return 0
    if args.command == "step":
        transition = set_current_step(root, args.number, args.reason)
        print(f"Current step: {transition['label']} (iteration {transition['iteration']})")
        return 0
    if args.command == "status":
        status = project_status(root)
        if args.as_json:
            print(json.dumps(status, indent=2))
        else:
            _print_status(status)
        return 0
    if args.command == "context":
        context = project_context(root)
        if args.as_json:
            print(json.dumps(context, indent=2))
        else:
            print_context(context)
            if not args.full:
                return 0
            _print_status(context)
            print("\nRecent project log:")
            print("\n".join(context["recent_project_log"]) or "No entries")
        return 0
    if args.command == "log":
        append_project_log(root, args.message, args.kind, args.stage)
        print("Project log updated.")
        return 0
    if args.command == "thought":
        thought_id = append_thought(root, args.text)
        print(f"Captured {thought_id} in .dskit/thoughts/backlog.md")
        return 0
    if args.command == "quality":
        report = new_quality_review(root, args.scope)
        payload = {"project_root": str(root), "report": str(report), "scope": args.scope}
        if args.as_json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"Quality review created: {report.relative_to(root).as_posix()}")
        return 0
    if args.command == "experiment":
        record = new_experiment(root, args.title)
        directory = trial_directory(root, record.parent.parent, record.stem)
        if args.as_json:
            print(json.dumps(dict(id=record.stem, directory=str(directory), record=str(record))))
        else:
            print(f"Experiment created: {record.relative_to(root).as_posix()}")
            print(f"Working directory: {directory}")
        return 0
    if args.command == "result":
        print(json.dumps(result_summary(root, args.trial), indent=None if args.as_json else 2))
        return 0
    if args.command == "artifact":
        artifact_id = register_artifact(
            root,
            args.path_or_uri,
            args.kind,
            args.source,
            args.fingerprint,
            args.notes,
        )
        print(f"Registered {artifact_id} in the active study artifact manifest.")
        return 0
    if args.command == "handoff":
        handoff = write_handoff(root, args.summary, args.next_action, args.blockers)
        print(f"Handoff written: {handoff.relative_to(root).as_posix()}")
        return 0
    if args.command == "validate":
        errors = validate_project(root, final=args.final)
        if args.as_json:
            print(json.dumps({"valid": not errors, "errors": errors}, indent=2))
        elif errors:
            print("Validation failed:")
            for error in errors:
                print(f"- {error}")
        else:
            print("Requested structural and local integrity checks passed.")
        return 1 if errors else 0
    raise AssertionError(f"unhandled command: {args.command}")


def main(argv: Iterable[str] | None = None) -> int:
    try:
        return run(argv)
    except DskitError as exc:
        print(f"dskit: {exc}", file=sys.stderr)
        return 2
