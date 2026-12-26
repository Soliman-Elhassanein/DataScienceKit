---
name: dskit-review
description: Audit an existing DataScienceKit analysis for scientific validity or reproducibility.
---

# Review

Follow .dskit/AGENT_GUIDE.md once initialized.

Run `dskit validate --json`. Inspect the relevant records and code.
Trace each claim back to source data and rerun feasible checks. Examine
selection, missingness, joins, leakage, uncertainty, baseline choice, and
causal assumptions where relevant. Prioritize findings by effect on the decision.
Cite evidence paths, distinguish failed checks from unknowns and give the next
test. Keep review-only requests read-only.
