# DataScienceKit

Pick up an analysis in a fresh session with its decisions and evidence intact.
DataScienceKit stores a study in Markdown and JSON alongside your work.
Use it with a person, a coding agent or both. It needs Python 3.10+ and Git.

```text
$ dskit context
Why did sales decline? | Verify | 08 — Evaluation | iteration 2
Git main (dirty)
Summary: Revenue fell 25% (800 to 600). Mean paired change on open days was 0. Check closures before changing prices.
Blockers: None known
Next: Collect another month before acting.
Decision: Compare matched open days to avoid interpreting closures as weak demand.
Evidence: 2 artifacts, 0 experiments, 0 open checks
```

[Replay this study](examples/sales-decline/) · [Purpose and scope](VISION.md) · [Workflow and upgrades](WORKFLOW.md)

## Start in your project directory

```bash
uv tool install git+https://github.com/Soliman-Elhassanein/DataScienceKit.git
dskit init
dskit new "Why did revenue drop in March?"
dskit context
```

Initialization keeps your working layout, creates a Git repository if needed,
and adds ignore rules for data/ and generated events. Check the rules against
your project before staging files. The CLI never commits or pushes.

Open the history entry shown in context. Fill in the decision, population
and success criterion. Record important choices and leave a next action.

```bash
dskit log --kind decision "Use revenue per trading day because opening hours changed."
dskit handoff --summary "Calendar totals fell." --next "Check the March schedule."
dskit validate
```

In another session, run `dskit context` again. Use `--full` for detailed
stage status and recent logs or `--json` for integration.

## Work with an agent

Any agent can read `.dskit/AGENT_GUIDE.md`. Codex users can start a fresh
session after initialization to discover four project skills.

| Skill | When to use it |
| --- | --- |
| `$dskit-start` | Frame a question and inspect existing files |
| `$dskit-work` | Resume saved work and advance the analysis |
| `$dskit-review` | Audit claims against evidence and code |
| `$dskit-finish` | Write the report and check readiness |

Start with exploration. For formal studies choose `dskit new "Question" --kind statistical`,
`predictive` or `full`. Finish with `dskit validate --final`.
Validation checks records and local file integrity. Scientific review still
requires judgment about methods, assumptions and uncertainty.

The workflow groups the [IBM Data Science Methodology](https://developer.ibm.com/blogs/following-the-data-science-methodology/)
into Define, Explore, Analyze, Verify and Deliver. This independent project
has no affiliation with IBM.
