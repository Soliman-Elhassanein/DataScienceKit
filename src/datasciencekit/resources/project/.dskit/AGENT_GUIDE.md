# Continue a study with any agent

Run `dskit context` and `git status --short --branch`. Confirm the question,
iteration, warnings and next action. Read the current entry from `dskit status --json`
and only the supporting evidence needed to check the claim. If files changed,
reconcile the saved action with the evidence before continuing.

Use the existing layout. Create data/raw, data/interim, data/processed, src,
notebooks, reports or tests only as needed. Leave existing inputs in place.
Keep private data and credentials out of commits and reports.

## Study protocol

- Define the question, population, decision and success criteria. Record assumptions
  and exclusions using `dskit log --kind decision "Reason and consequence"`.
- Explore provenance and data quality. Register inputs and outputs with
  `dskit artifact PATH --kind KIND --source SOURCE`. Use immutable paths for distinct versions.
- Analyze with reproducible code. For formal attempts run `dskit experiment TITLE`
  before analysis and update both the record and registry, including failures.
- Verify uncertainty, alternative explanations and applicable checks in work/checks.md.
  Link actual evidence. Preserve failed attempts. Never fill a field just to pass.
- Deliver findings, limitations and decisions. Use steps 9 and 10 for adoption and feedback.
  End sessions with `dskit handoff --summary TEXT --next ACTION --blockers TEXT`.

Use `dskit step N --reason TEXT` to append each relevant stage. Complete the new
history entry. A backward step begins a new iteration. Revisit affected conclusions.
Update work/plan.md as work finishes. Run `dskit validate` during work and
`dskit validate --final` for completion. These checks cannot establish scientific validity.

## Git

Read git.commit in .dskit/config.json. Manual mode leaves changes for review.
In auto mode, when authorized, run relevant checks, stage only your changes,
inspect the staged diff and commit coherent work. Never push without permission.

## Executable experiments

For scored studies set --metric and --direction together at study creation.
Use the directory returned by `dskit experiment TITLE --json` or an existing
trial handed to you. Never allocate a second ID for the same attempt.
Implement run.py, configure config.json and run in a pinned environment.
Include preprocessing, dataset fingerprint, split identifier and environment
as strings in results.json, plus the planned metric and finite score for
scored work. Register outputs, update the Markdown trial record and registry,
and check the completed result with `dskit result EXP-NNN --json`.
