"""Run this file in a pinned environment after implementing evaluate()."""

import json
from pathlib import Path


def evaluate(config):
    # Return preprocessing, dataset, split and environment strings.
    # For a scored study, also return the numeric score for config["metric"].
    raise NotImplementedError("Implement this experiment's analysis")


if __name__ == "__main__":
    folder = Path(__file__).resolve().parent
    config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    result = evaluate(config)
    if config["metric"]:
        result["metric"] = config["metric"]
    (folder / "results.json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n", encoding="utf-8"
    )
