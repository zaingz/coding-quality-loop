<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/brand/header-dark.png">
  <source media="(max-width: 600px)" srcset="docs/brand/header-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/brand/readme-hero-dark.png">
  <img src="docs/images/brand/readme-hero-light.png" width="830" alt="Coding Quality Loop. Did we deliver the intended behavior and preserve what matters? Each promise gets a verdict.">
</picture>

[![version](https://img.shields.io/badge/version-7.0.0-2A313B?style=flat-square&labelColor=0B0E13)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-2A313B?style=flat-square&labelColor=0B0E13)](LICENSE)
[![evals](https://github.com/zaingz/coding-quality-loop/actions/workflows/evals.yml/badge.svg)](https://github.com/zaingz/coding-quality-loop/actions/workflows/evals.yml)

**Coding Quality Loop** is an open-source skill for developers using **Claude Code** or **Codex**.

Agree on what should change and what must keep working. Your agent makes the smallest
safe change and shows you what it checked, what failed and what’s still unknown.

[Try a prompt](#try-it-on-one-task) · [Install](#quickstart) · [Watch 58s](#six-tests-pass-the-message-still-gets-through) · [Run the demo](#run-the-demo) · [Examples](examples/) · [Docs](docs/)

## Six tests pass. The message still gets through.

You ask for ten seconds to undo a message. You tap Undo with a millisecond to spare.
The chat stays empty. The other person’s phone lights up with a preview of your message.

https://github.com/user-attachments/assets/b9f695af-6204-439d-9abc-ebce5e13ba21

[Transcript and captions](media/explainer/) · [Read the walkthrough](docs/outcomes.md) · [Inspect the tests](examples/comparison/undo/test_messages.py)

## How the loop works

A second agent can review every line of code and still make the same wrong assumption
about what you meant.

**1. Agree first.** Walk through an example before choosing how to build it.

> If we send the notification right away, the recipient can read a message you take back.
> Can we delay delivery by ten seconds, even for messages you don’t undo?

**2. Build small.** You accept the delay. The fix changes
[one condition](examples/comparison/undo/outbox.py) so cancellation covers both chat and push.

**3. Prove it.** Check what reaches the recipient. Send another message without cancelling
it and make sure it arrives exactly once. Otherwise, a broken notification system could
look like a perfect Undo feature.

For consequential changes, a [fresh reviewer](references/reviewer-checklists.md) checks
the work against the original examples. You decide what ships.

## Run the demo

The demo simulates chat and push delivery in temporary Git repositories.
You need Git and Python 3.10+ on macOS or Linux. No agent, account or API key required.

```sh
git clone --depth 1 https://github.com/zaingz/coding-quality-loop.git
cd coding-quality-loop
python3 examples/comparison/demo.py
```

The output is long. Each version gets a label line, such as `missed = bf36d1e40`.
Its result is on a later line that ends in the verdict, such as `f3fe52e3f → bf36d1e40 · unknown`.
Read those lines for `missed`, `leak` and `fixed` first. The hashes change on every run.
After that, the demo runs a second example with four more versions.

**Compare `missed` and `leak`.** They run identical application code. Only the tests change.
The optional [`compare` report](docs/outcomes.md) gives each agreed behavior its own verdict.
**Unknown is not a pass.**

| Verdict | After Undo at 9,999 ms |
| --- | --- |
| □ **Unknown** | Six tests pass in `missed`. None checks for a push notification after Undo. |
| ⊠ **Contradicted** | In `leak`, the new check catches a preview at 10,000 ms. |
| ■ **Supported** | In `fixed`, no preview arrives through 13,000 ms. Ordinary messages arrive once. |
| ◇ **Decision needed** | Can people find Undo when they return to the conversation? |

The server tests can’t answer the last question. Even in `fixed`, the overall verdict
is **decision needed**.

<details>
<summary><strong>See all seven promises across the three versions</strong></summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/brand/diagram-dark.png">
  <img src="docs/images/brand/diagram-light.png" width="830" alt="Undo comparison. The push check goes from unknown to contradicted to supported. The timing rule also fails once the receiver is checked. Chat, ordinary delivery, immediate notices and the time remaining hold across all three versions. Discoverability stays open.">
</picture>

[Read the agreement](examples/comparison/undo/.quality-loop/expectations.json) · [Keep and inspect the demo repositories](docs/outcomes.md#try-a-real-change)

</details>

## Try it on one task

Paste this after a bug report in your next agent session. No installation needed.

```text
Before you edit, show me
a case that fails today.
What must keep working?
How will we check both?

Ask about any trade-offs.
Make the smallest safe fix.
Show the same test failing
before and passing after.
What’s still unknown?
```

<details>
<summary><strong>See a one-cent billing fix</strong></summary>

The customer expects an invoice rounded once on the total. The existing code rounds each line first.

| Invoice lines | Before | After |
| --- | --- | --- |
| 3.335 + 3.335 + 3.330 | 10.01 | **10.00** |
| 3.335 | 3.34 | **3.34** |

The first invoice catches the bug. The second checks that a single item keeps its price.
The fix moves the existing rounding function outside the sum.

[Run the two tests](examples/#an-invoice-thats-off-by-one-cent) · [Read a sample handoff](examples/walkthrough/)

</details>

<details>
<summary><strong>Reviewing a pull request? Try this in a fresh session.</strong></summary>

Give the reviewer the original request and the proposed change.

```text
Read the request first.
How could this pass every
test and fail the user?

Now review the diff.
What would catch that bug?
Run the check if you can.
What did you find?
What remains uncertain?
Leave the code unchanged.
```

[Review checklist](references/reviewer-checklists.md) · [Review an existing change](docs/outcomes.md#use-on-a-team)

</details>

**Why install it?** The prompt gives your agent instructions. The skill adds checks you can run.
For consequential fixes with new tests, [`verify`](docs/guide.md#test-integrity) runs
the proposed tests against the old code too. If the same check passes both times,
verification fails.

## Quickstart

Start in a clean Git project with Node.js 22+ and Python 3.10+.
Upgrading from 6.x? [Read the migration steps](CHANGELOG.md#700) first.
[Preview the files](docs/quickstart.md#b-install-in-your-project) or run the installer.

```sh
npx coding-quality-loop init
```

Choose your coding agent and whether to add a Git pre-commit check.

- **Claude Code** gets the skill, reviewer agents and project hooks.
- **Codex** gets instructions in `AGENTS.md` and project hooks. Review hook trust in `/hooks`.

Run `npx coding-quality-loop check` to verify the installation. Review and commit
the setup separately, follow the
[model setup steps](docs/quickstart.md#b-install-in-your-project) and start a fresh session.
Ask your agent to use Coding Quality Loop on a bug in your project.

[All supported tools](docs/guide.md#install--use-matrix) · [Install from source](docs/quickstart.md#c-install-from-source) · [npm](https://www.npmjs.com/package/coding-quality-loop) · [Uninstall](docs/quickstart.md#remove-the-installation)

Run `npx coding-quality-loop dashboard` to inspect local sessions and review
a saved comparison under **Outcomes**. The [dashboard](docs/control-plane.md)
indexes project activity on this machine. Stop it with Ctrl+C.

## Before you adopt it

A typo gets a quick check. A local bug gets a targeted test. A one-line change to
what a customer pays or can access gets a plan and a separate review.

<details>
<summary><strong>How much does the full loop cost?</strong></summary>

In [one six-run experiment](bench/results/micro-bugfix-live-2026-07-21.json) with v6.2.0,
the median cost of fixing a single-file bug rose from $0.30 to $2.28 with the full loop.
Both approaches passed the same tests. That’s one small task, and a good reason to
keep simple fixes simple. [What we measured](docs/guide.md#what-the-loop-costs)

</details>

<details>
<summary><strong>Do I need both Claude Code and Codex?</strong></summary>

You can start with either. The default pairing uses Claude Code to implement and Codex
to review. Medium- and high-risk changes require a reviewer from a different model family.
[Review rules](SKILL.md#lifecycle) · [Set up both tools](docs/cross-cli-recipe.md)

</details>

<details>
<summary><strong>Does my project have to use Python?</strong></summary>

The skill uses your project’s own test commands. Python runs the local helpers.
The optional `compare` report currently reads only observations you name in Python `unittest` tests.
[Report limits](docs/outcomes.md) · [Example projects](examples/)

</details>

<details>
<summary><strong>Can I use just the check for weak tests?</strong></summary>

Yes. For a bug fix, a new regression test should fail on the old code and pass on
the fix. If it passes on both, it can’t demonstrate the repair.

[Standalone test check](skills/test-integrity-gate/) · [How replay works](docs/guide.md#test-integrity)

</details>

## Resources

**Learn** · [Philosophy](references/philosophy.md) · [Skill](SKILL.md) · [Field guide](docs/guide.md) · [GitHub Action](hosts/github/quality-loop-example.yml) · [FAQ](docs/guide.md#faq)

**Evaluate** · [Checks and limits](docs/guide.md#what-it-enforces-and-what-it-does-not) · [Results](docs/guide.md#the-published-eval-runs) · [Costs](docs/guide.md#what-the-loop-costs) · [Study status](bench/comparison/)

**Project** · [Roadmap](ROADMAP.md) · [Releases](https://github.com/zaingz/coding-quality-loop/releases) · [Security](SECURITY.md) · [Brand kit](docs/brand/) · [MIT license](LICENSE)

## Contribute

Have you seen an agent pass every test and still get the behavior wrong?
[Share a small example](https://github.com/zaingz/coding-quality-loop/issues/new) with
the request, what the tests checked and what the user actually saw.
A failing example is a useful contribution on its own.

[Contribution guide](CONTRIBUTING.md) · [Open issues](https://github.com/zaingz/coding-quality-loop/issues)
