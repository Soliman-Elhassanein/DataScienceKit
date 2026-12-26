# Why did sales decline?

One synthetic shop reported 800 units of revenue in eight February days and
600 over eight March days. Should the shop change prices?

In sales.csv the two amount columns describe paired calendar days. February
was open throughout. The open column is March's advance schedule, with zero
for a closure. The example assumes the shop followed the schedule.

Run these commands from the repository root with Python 3.10+ and Git.
Each replay creates a new project and refuses to overwrite an existing directory.

```bash
uv run python examples/sales-decline/replay.py /tmp/shop-eda
uv run python examples/sales-decline/replay.py /tmp/shop-test --kind statistical
uv run python examples/sales-decline/replay.py /tmp/shop-forecast --kind predictive
```

Inspect report.md and .dskit/studies/ in the generated directories.
The script runs each command in a separate process, prints the saved context,
and checks final validation. It fills study records for this fixture only.

- **Explore.** The first evaluation uses calendar totals. A handoff sends
  the next session back to data understanding. Days 5 and 8 were closed.
  The remaining six pairs average 100 in both periods. Investigate closures
  before attributing the decline to prices.
- **Test.** Enumerate all 64 sign assignments of the six paired differences.
  The observed absolute mean is zero, so the two-sided p-value is 1.
  Independent symmetric differences are an assumption. This small sample
  cannot establish equivalence.
- **Forecast.** Compare February carry-forward with the same forecast set
  to zero on scheduled closures. March mean absolute error falls from 25.25
  to 0.25. That comparison depends on knowing the schedule in advance.

These are three demonstrations with the same data. The simulated holdout
does not establish performance on unseen shops or future months.
