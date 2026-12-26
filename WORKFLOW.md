# Working with studies

Use Git and Python 3.10 or newer. The CLI finds the project from any
subdirectory. Artifact paths are relative to the project root.

## Choose a study

| Kind | Required steps | Evidence checks | Experiment |
| --- | --- | --- | --- |
| eda (default) | 1, 5, 8 | Decision threshold, snapshot, uncertainty | Optional |
| statistical | 1, 2, 5, 7, 8 | Above plus experiment linkage | Required |
| predictive | 1, 2, 5, 6, 7, 8 | Above plus leakage and baseline | Required |
| full | 1 through 10 | Above plus adoption owner and feedback | Required |

Run `dskit new "Question" --kind predictive` to create and activate a study.
Use `dskit context --json` to see available studies and
`dskit activate 001-study-name` to switch. Each study owns its history.

## Advance only when needed

| Phase | IBM steps |
| --- | --- |
| Define | 1 Business understanding, 2 Analytic approach |
| Explore | 3 Data requirements, 4 Collection, 5 Understanding |
| Analyze | 6 Preparation, 7 Modeling |
| Verify | 8 Evaluation |
| Deliver | 9 Deployment, 10 Feedback |

Run `dskit step 5 --reason "Check missing values before modeling"`.
Fill the current entry identified by `dskit status --json`. Extra steps
are allowed. Complete any you start. Going backwards increases the iteration
and supersedes downstream entries without deleting them. Revisit affected
checks and experiments before drawing a new conclusion.

## Save evidence

1. Register each significant input and output. For example,
   `dskit artifact data/raw/sales.csv --kind input --source "Shop export"`
   computes SHA-256 automatically. Version paths when older snapshots matter.
2. Before an experiment, run `dskit experiment "Paired comparison"`. Complete
   the generated record and update its row in experiments/registry.md.
   Keep failed attempts. Cite the experiment ID in the current evaluation.
3. In work/plan.md, record the work item, status and evidence. In
   work/checks.md, link the evidence for each passed check. Give a reason and
   owner for any inapplicable check. Preserve table headers and column order.
4. Run `dskit log --kind decision "Choice and rationale"` and save a handoff
   with `dskit handoff --summary "Finding" --next "Action" --blockers "Unknowns"`.
   The snapshot includes up to three recent study decisions.

Optional commands `dskit thought "Idea"` and `dskit quality` create a backlog
entry and code review template on demand. Run `dskit --help` for all commands.

## Understand validation

- `dskit validate` checks Git, current state, support files, failed or
  unsupported check rows and local artifact integrity. Open work is expected.
- `dskit validate --final` adds completion checks for the active study,
  including templates, work items, evidence gates, experiments and handoff.
  Both accept `--json`. Exit codes are 0 for success, 1 for validation
  findings and 2 for CLI usage or project errors.
- The latest registration per local path is checked against a full
  `sha256:` digest. Keep files within the project. Remote URIs require
  an explicit `--fingerprint VALUE` and are never downloaded or verified.
- Context warns about changed study entries, local evidence and tracked
  changes outside .dskit relative to a recorded Git base. Review dirty
  or untracked files separately. An unborn branch has no base to compare.
  A warning is a prompt to inspect the evidence. The CLI cannot evaluate
  scientific validity or detect an unsupported claim in free text.

## File format and upgrades

Schema 5 uses .dskit/config.json for the active relative study path, Git
policy and tool version. Each studies/NNN-name/STATE.json contains the title,
kind, current_step, iteration and current_entry. History uses sequential
NNN-SS-name.md entries. HANDOFF.md is replaceable. Decision logs, experiment
records and artifacts/manifest.md preserve the evidence trail. Keep the
generated section names and table columns. Project-local templates in
.dskit/templates/ override packaged study templates for future entries.

To upgrade from 0.6, save your work, reinstall the CLI with
`uv tool install --force git+https://github.com/Soliman-Elhassanein/DataScienceKit.git`,
run `dskit init --force` at the project root and inspect the Git diff.
Restart your agent session. The upgrade refreshes the guide and current
skills. It archives recognized unmodified 0.6 skills in .dskit/legacy-skills/
and leaves customized retired skills active for review. Existing project
memory, logs and templates remain in place. Older studies without a kind
retain full requirements. Legacy flat stages migrate when no history exists.

Update completion jobs to use `validate --final`. For earlier abbreviated
fingerprints, verify the original file before registering its full digest.
Check existing policies for old commit instructions. The default agent
policy is manual. Set `"git": {"commit": "auto"}` in config.json to ask an
authorized agent to commit checked changes. This setting guides agents only.

If interrupted, inspect `dskit status --json`, history and the last handoff.
Restore missing evidence from a trusted snapshot. Use `init --force` for
missing support templates, then check the recovered content and revalidate.
Templates cannot restore lost findings.

## Executable trials and integration

Set a study's scoring target with `dskit new "Forecast" --kind predictive
--metric mae --direction min`. Omit both scoring flags for unscored work.

`dskit experiment "Seasonal baseline" --json` creates a trial and returns
its local `id`, absolute working `directory` and Markdown `record` path.
Use the returned directory. The first study uses experiments/EXP-NNN,
and later studies include their study name under experiments/ to avoid ID
collisions. Existing directories are never overwritten.

Implement evaluate() in run.py. Record settings in config.json. Return
nonempty strings for preprocessing, dataset fingerprint (`dataset`), split
identifier (`split`) and environment. Return a finite numeric `score` for
scored work. The starter writes results.json using the configured metric.
Keep the registry and trial record current and register significant outputs.

For a completed trial, `dskit result EXP-001 --json` returns id, status,
metric, direction, score, dataset, split and a files map of project-relative
paths to current SHA-256 fingerprints for run.py, config.json and results.json.
Consumers can save that snapshot and request it again to detect changes.
This is a read-only check of one trial. Use `dskit validate --final --json`
separately to validate the whole study.
