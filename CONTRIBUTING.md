# Contributing

Explain which decision, reproducibility problem or handoff your change
improves. Include a small study that demonstrates it. See [scope](VISION.md).

Keep the CLI dependency-free. Preserve existing study data and command names.
For format changes, document migration and test an older project and a fresh
one. Avoid collecting information already available in project files.

Run from the repository root with Git, Python 3.10+ and uv.

```bash
uvx ruff@0.16.2 check .
uvx ruff@0.16.2 format --check .
PYTHONPATH=src python -m unittest discover -s tests -v
uv build --wheel
```

Use synthetic inputs only. For agent changes, try a fresh session without
chat history and check its next action against the actual study evidence.
