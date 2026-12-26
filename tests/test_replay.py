"""Exercise installed and source CLIs across independent processes."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ReplayTests(unittest.TestCase):
    def test_studies(self):
        script = Path(__file__).resolve().parents[1] / "examples/sales-decline/replay.py"
        env = os.environ.copy()
        if env.get("PYTHONPATH"):
            env["PYTHONPATH"] = os.pathsep.join(
                str(Path(p).resolve()) for p in env["PYTHONPATH"].split(os.pathsep)
            )
        with tempfile.TemporaryDirectory() as folder:
            for kind, finding in (
                ("eda", "iteration 2"),
                ("statistical", "p = 1"),
                ("predictive", "25.25 to 0.25"),
            ):
                with self.subTest(kind=kind):
                    root = Path(folder) / kind
                    out = subprocess.check_output(
                        [sys.executable, str(script), str(root), "--kind", kind], text=True, env=env
                    )
                    self.assertIn(finding, out)
                    self.assertIn("0 open checks", out)
                    self.assertEqual(4, len(list((root / ".agents/skills").glob("*/SKILL.md"))))
                    if kind == "eda":
                        self.assertIn("Revenue fell 25%", out)
                        self.assertIn("Decision: Compare matched", out)
                        self.assertFalse(any(root.rglob("registry.md")))
                    (root / "sales.csv").write_text("changed")
                    check = subprocess.run(
                        [sys.executable, "-m", "datasciencekit", "validate", "--json"],
                        cwd=root,
                        env=env,
                        text=True,
                        capture_output=True,
                    )
                    self.assertEqual(1, check.returncode)
                    self.assertIn("fingerprint mismatch", check.stdout)
