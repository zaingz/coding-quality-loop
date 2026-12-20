# Quickstart

[Try a prompt](#a-no-install--drop-in-prompt) · [Install in your project](#b-install-in-your-project) · [Install from source](#c-install-from-source)

Want to see a failure first? From a clone of this repo on Linux or macOS,
run `python3 examples/comparison/demo.py --later` with Git and Python 3.10+.
The [Undo walkthrough](outcomes.md) explains each result and how to keep
the temporary projects. For a smaller example, [try the invoice bug](../examples/comparison/).

## A. No install — drop-in prompt

Copy this into your agent's system prompt, project instructions, or the top of your
`CLAUDE.md` / `AGENTS.md` / `.cursor/rules`:

```text
Follow the Coding Quality Loop for this task.

1. Write a task contract: goal, acceptance criteria, constraints, risk tier.
2. Map only the files, callers, and tests relevant to the change. Not the whole tree.
3. Pick the smallest safe rung; briefly say what larger rungs you rejected and why.
4. Plan the diff, the verification commands, and the rollback.
5. Implement the smallest reviewable slice. No new dependencies unless the contract asks for it.
6. Verify: run the checks, record the exact commands and outputs. Prefer a failing-then-passing test.
7. Independent review: a distinct reviewer, fresh context, checks the diff against the contract.
8. Ship: a completion record with evidence table, risk note, rollback line.

Ship the smallest correct change with verifiable evidence, not the biggest possible diff.
```

Then prompt: *"Use the Coding Quality Loop to fix the invoice rounding bug and open a PR."*

A prompt gives your agent the instructions. Install the project files below
to run the checks and connect your host's hooks.

## B. Install in your project

Use Node.js 18+, Python 3.10+ and Git. Start in a clean project so you can
review the install as a separate change. Preview the files first if you like.

```sh
npx coding-quality-loop init --dry-run
```

Run the installer, select your host and decide whether to add a Git pre-commit
check. Verify the files against the install manifest.

```sh
npx coding-quality-loop init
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

Set `model_routing.host` in the config to `claude-code` or `codex`.
Run the matching command. Claude Code updates project agent files.
Codex prints settings for you to review and apply.

```sh
python3 scripts/quality_loop.py setup-models --host claude-code
# or
python3 scripts/quality_loop.py setup-models --host codex
```

Start a fresh session and give the agent a [small task](#30-second-demo).
To remove the install, run `npx coding-quality-loop remove` and review the changes.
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
integration. The [control plane](control-plane.md) needs a source checkout and
`--with-control-plane`. The npm package excludes it and the evaluation suites.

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
