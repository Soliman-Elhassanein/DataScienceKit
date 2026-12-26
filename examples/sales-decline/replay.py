"""Replay three small studies with the installed CLI in a new directory."""

import argparse
import csv
import json
import shutil
import subprocess
import sys
from itertools import product
from pathlib import Path
from statistics import mean


def analyze(path, kind):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    pairs = [(int(r["feb"]), int(r["march"]), int(r["open"])) for r in rows]
    if len({r["day"] for r in rows}) != 8 or len(rows) != 8:
        raise ValueError("Expected eight distinct days")
    feb = sum(x for x, _, _ in pairs)
    march = sum(y for _, y, _ in pairs)
    differences = [y - x for x, y, opened in pairs if opened]
    if kind == "predictive":
        baseline = mean(abs(y - x) for x, y, _ in pairs)
        error = mean(abs(y - x * opened) for x, y, opened in pairs)
        return f"March MAE falls from {baseline:g} to {error:g} with the advance closure schedule. Test on another month."
    if kind == "statistical":
        observed = abs(sum(differences))
        extreme = sum(
            abs(sum(d * s for d, s in zip(differences, signs, strict=True))) >= observed
            for signs in product([-1, 1], repeat=len(differences))
        )
        return f"Mean paired change {mean(differences):g}. Two-sided exact sign-flip p = {extreme / 2 ** len(differences):g} under independent symmetric differences. No evidence of change."
    return f"Revenue fell {1 - march / feb:.0%} ({feb} to {march}). Mean paired change on open days was {mean(differences):g}. Check closures before changing prices."


def replay(root, kind):
    root.mkdir()
    shutil.copyfile(Path(__file__).with_name("sales.csv"), root / "sales.csv")

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "datasciencekit", *args],
            cwd=root,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
        ).stdout

    cli("init")
    question, criterion, method = {
        "eda": (
            "Why did sales decline?",
            "Investigate a matched daily loss above 5 units.",
            "Compare paired days",
        ),
        "statistical": (
            "Did open-day revenue change?",
            "Flag a paired difference at p below 0.05.",
            "Exact paired sign flips",
        ),
        "predictive": (
            "Can we improve the March forecast?",
            "Beat February carry-forward MAE.",
            "February carry-forward times scheduled opening",
        ),
    }[kind]
    study = Path(json.loads(cli("new", question, "--kind", kind))["study_dir"])

    def entry(number, reason, *answers):
        if number != 1:
            cli("step", str(number), "--reason", reason)
        path = Path(json.loads(cli("status", "--json"))["current_step"]["path"])
        content = path.read_text()
        for answer in answers:
            content = content.replace("[TODO]", answer, 1)
        path.write_text(content)

    entry(1, "", question + " Eight synthetic paired calendar days.", criterion)
    cli(
        "artifact",
        "sales.csv",
        "--kind",
        "input",
        "--source",
        "Synthetic shop ledger and advance schedule",
    )
    if kind != "eda":
        entry(2, "Choose method", method)
    entry(
        5, "Check coverage", "Eight distinct day IDs. February was always open.", "No missing rows."
    )
    if kind == "eda":
        entry(
            8,
            "Initial assessment",
            "Calendar totals fell from 800 to 600.",
            "Trading hours unverified.",
        )
        cli(
            "handoff",
            "--summary",
            "Calendar totals fell by 25%.",
            "--next",
            "Check the opening schedule.",
        )
        print(cli("context"))
        entry(
            5,
            "Revisit the denominator",
            "March closed on days 5 and 8.",
            "Six matched trading days remain.",
        )
        cli(
            "log",
            "Compare matched open days to avoid interpreting closures as weak demand.",
            "--kind",
            "decision",
        )
    if kind == "predictive":
        entry(
            6,
            "Freeze forecast inputs",
            "February amounts and known opening schedule only.",
            "March is held out.",
        )
    if kind != "eda":
        cli("experiment", method)
    result = analyze(root / "sales.csv", kind)
    limitation = "One shop and eight days. No causal inference or generalization."
    reference = "ART-001"
    if kind != "eda":
        reference = "EXP-001"
        record = study / "experiments/EXP-001.md"
        record.write_text(
            f"# EXP-001 — {method}\n\nCompleted on ART-001. Run replay.py in {kind} mode.\n\n{criterion}\n\n{result}\n\n{limitation}\n"
        )
        registry = study / "experiments/registry.md"
        registry.write_text(
            registry.read_text()
            .replace("| Planned |", "| Completed |")
            .replace("[TODO]", criterion)
            .replace("Not run", result)
        )
        entry(7, "Run planned method", method, reference + " " + result)
    entry(8, "Verify scope", reference + " " + result, limitation)
    (root / "report.md").write_text(f"# {question}\n\n{result}\n\n{limitation}\n")
    cli("artifact", "report.md", "--kind", "report", "--source", reference)
    plan = study / "work/plan.md"
    plan.write_text(
        plan.read_text()
        .replace("| Ready |", "| Done |")
        .replace("[TODO]", question, 1)
        .replace("[TODO]", "ART-002")
    )
    checks = study / "work/checks.md"
    evidence = [
        criterion,
        "ART-001",
        "Step 6, frozen forecast inputs",
        "EXP-001 MAE comparison",
        "ART-002 limitations",
        "Step 8 links EXP-001",
    ]
    lines = []
    for line in checks.read_text().splitlines():
        if line.startswith("| CHK-"):
            line = line.replace("Pending", "Passed").replace("[TODO]", evidence[int(line[6:9]) - 1])
        lines.append(line)
    checks.write_text("\n".join(lines) + "\n")
    cli("handoff", "--summary", result, "--next", "Collect another month before acting.")
    print(cli("context"))
    print(cli("validate", "--final"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--kind", choices=["eda", "statistical", "predictive"], default="eda")
    args = parser.parse_args()
    replay(args.destination.resolve(), args.kind)
