"""Public integration contract for experiment consumers."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from datasciencekit.cli import init_project, new_experiment, new_study
from datasciencekit.core import DskitError
from datasciencekit.trials import result_summary


class TrialTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        init_project(self.root)

    def test_scoring_and_integrity(self):
        study = new_study(self.root, "Scored", metric="mae", direction="min")
        new_experiment(self.root, "Mean")
        folder = self.root / "experiments/EXP-001"
        config = json.loads((folder / "config.json").read_text())
        self.assertEqual((config["metric"], config["direction"]), ("mae", "min"))
        with self.assertRaisesRegex(DskitError, "not a completed"):
            result_summary(self.root, "EXP-001")
        registry = study / "experiments/registry.md"
        registry.write_text(registry.read_text().replace("| Planned |", "| Completed |"))
        runner = folder / "run.py"
        runner.write_text(
            runner.read_text().replace(
                'raise NotImplementedError("Implement this experiment\'s analysis")',
                'return dict(score=0,preprocessing="none",dataset="fixed",split="all",environment="stdlib")',
            )
        )
        subprocess.run([sys.executable, str(runner)], check=True, cwd=self.root)
        result = result_summary(self.root, "EXP-001")
        self.assertEqual(result["score"], 0)
        self.assertEqual(len(result["files"]), 3)
        runner.write_text("# changed")
        self.assertNotEqual(result_summary(self.root, "EXP-001")["files"], result["files"])
        path = folder / "results.json"
        for override in (dict(score=float("nan")), dict(metric="wrong"), dict(preprocessing="")):
            path.write_text(
                json.dumps(dict(result, preprocessing="none", environment="stdlib") | override)
            )
            with self.assertRaises(DskitError):
                result_summary(self.root, "EXP-001")

    def test_studies_never_overwrite_trials(self):
        with self.assertRaises(DskitError):
            new_study(self.root, "Incomplete", metric="error")
        first = new_study(self.root, "First")
        folder = self.root / "experiments/EXP-001"
        folder.mkdir(parents=True)
        (folder / "run.py").write_text("existing")
        with self.assertRaisesRegex(DskitError, "already exists"):
            new_experiment(self.root, "First trial")
        self.assertFalse((first / "experiments/EXP-001.md").exists())
        second = new_study(self.root, "Second")
        new_experiment(self.root, "Second trial")
        self.assertTrue((self.root / "experiments" / second.name / "EXP-001/run.py").exists())
        self.assertEqual((folder / "run.py").read_text(), "existing")
