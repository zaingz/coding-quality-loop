# Quickstart

[Try a prompt](#a-no-install--drop-in-prompt) · [Install in your project](#b-install-in-your-project) · [Install from source](#c-install-from-source) · [Uninstall](#remove-the-installation)

Want to see a failure first? [Run the Undo demo](../README.md#run-the-demo) or
[fix a one-cent invoice error](../examples/#an-invoice-thats-off-by-one-cent).
The examples live in this repository. The installer leaves them out of your project.

## A. No install — drop-in prompt

For a single bug, use the [short prompt](../README.md#try-it-on-one-task).
For a larger change, paste these instructions alongside your issue.

```text
Follow the Coding Quality Loop for this task.

1. Agree on the goal, constraints and risk. Give one concrete
   example of success and one behavior that must stay the same.
2. Trace the relevant files, callers and tests. Ask me about
   unresolved decisions that affect users.
3. Plan the smallest safe change, a check for each example
   and a way to undo the change.
4. Reuse existing code where possible. Keep the diff focused.
5. Run the checks. For a fix, show the failure on the old
   code and the passing result on the new code.
6. Have a separate reviewer check the diff against the examples
   in a fresh session. Say if that review was unavailable.
7. Report the commands, results, gaps, risks and rollback steps.
```

A prompt gives your agent the instructions. Install the project files below
to run the checks and connect your host's hooks.

## B. Install in your project

Use Node.js 22+, Python 3.10+ and Git. Start in a clean project so you can
review the install as a separate change. Preview the files first if you like.

```sh
npx coding-quality-loop init --dry-run
```

Run the installer, select your host and decide whether to add a Git pre-commit check.

```sh
npx coding-quality-loop init
```

Verify the project files and hooks against the installation manifest.

```sh
npx coding-quality-loop check
```

- **Claude Code** gets the skill, reviewer agents and project hooks.
- **Codex** gets an `AGENTS.md` section and project hooks. Review hook trust in `/hooks`.
- **Droid** gets role instructions. The default pairing for implementation and review
  uses Claude Code and Codex. [Cursor](../examples/cursor/) and [Pi](../examples/pi/)
  have instructions only.

Review the changes and commit the install separately. Follow the printed
setup steps to choose models available to you. For Claude Code or Codex,
copy the example only if you don't already have a project config.

```sh
cp -n assets/quality-loop.config.example.json quality-loop.config.json
```

For independent review, use the [two-host setup](../assets/routing/README.md).
Replace the entire `model_routing` section with `assets/routing/balanced.json`.
After installing both hosts, check that you see `verified (claude vs gpt)`.

```sh
python3 scripts/quality_loop.py check-config quality-loop.config.json
python3 scripts/quality_loop.py setup-models --dry-run
python3 scripts/quality_loop.py setup-models
```

Claude Code updates its project agent files. Select the implementation model in
your Claude session and save the printed Codex roles in the indicated TOML files.

Start a fresh session. Pick a bug in your project and ask the agent to follow
Coding Quality Loop. Use the [invoice conversation](#30-second-demo) as a guide.
See the [installer commands](../packages/npm/), [all host options](guide.md#install--use-matrix)
and [release pinning](guide.md#release--pinning) for team use.

## C. Install from source

From a reviewed checkout of Coding Quality Loop, point the Python installer
at your project. Use its absolute path in place of `/path/to/project`.

```sh
python3 scripts/install.py --host codex --target /path/to/project --dry-run
python3 scripts/install.py --host codex --target /path/to/project
```

Choose `--host claude-code` for Claude Code or `--host all` to include every runtime
integration. Run the [dashboard](control-plane.md) on demand with
`npx coding-quality-loop@7.0.0 dashboard`. To install automatic session hooks,
use `--with-control-plane` from a source checkout and enable them in the config.

## Remove the installation

For an npm install, run this from the same project root.

```sh
npx coding-quality-loop remove
```

Review the changes with `git status` and `git diff`. The installer tracks the files
and hooks it added. A configuration file you created yourself can remain.

## Check a sample record

From the CQL checkout, run the recorded [invoice walkthrough](../examples/walkthrough/)
through the checks.

```sh
python3 scripts/quality_loop.py verify-gates examples/walkthrough/agent-record.json
```

Expect exit code 0 for the record. To see the actual totals change,
[run the invoice tests](../examples/comparison/).

## 30-second demo

```text
user: Fix invoice totals that round each line item instead of once at the total.
agent: Contract: round once at the total, preserve per-line display, no new deps, high risk.
agent: Context map: src/billing/invoice.py, tests/test_invoice.py, caller api/invoice.py.
agent: Minimality: one localized change to the summation; no money library.
agent: Diff: invoice.py + regression test.
agent: Evidence: new test fails on base with the double-rounding error; passes on HEAD; targeted suite green.
reviewer: Fresh-context review approves against the contract; no API or dependency change.
agent: PR: summary, files changed, evidence table, risk note, rollback: revert this diff.
```

## Which class is my task?

The loop scales ceremony to risk. Match your work to the smallest class that is safe:

| Class | Looks like | Process |
|---|---|---|
| **Tiny** | Typo, copy, one-line config, obvious test update | Inspect, edit, smallest check. No mission artifacts. |
| **Small** | Local bug, one module, low risk | Quick context map, mini spec, minimal fix, targeted test. |
| **Medium** | Multiple files, a feature, a migration, auth/payment/data risk | Contract, plan, right-size gate, independent review, completion record. |
| **Mission** | Multi-day, multi-module, multi-repo, uncertain architecture | Orchestrator + workers + validators + milestones + shared artifacts. |

A tiny task must **not** be forced through mission ceremony. A medium task must **not**
ship without a contract and an independent review. Risk trumps size: any risk-boundary
change is medium+ regardless of diff size, and the detected-risk floor (`verify-gates`)
refuses to let a task self-downgrade around auth, payments, migrations, crypto, or PII.

## Next

- Read [`docs/architecture.md`](architecture.md) for how the pieces fit.
- Read [`SKILL.md`](../SKILL.md) for the full skill body.
- Read [`docs/comparison.md`](comparison.md) if you want to compare to superpowers,
  addyosmani/agent-skills, or ponytail before adopting.
- Run [Proof you can run](guide.md#proof-you-can-run) on a clean checkout.
