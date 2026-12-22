<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/lockup-dark.png">
  <img src="docs/brand/lockup-light.png" width="410" alt="Coding Quality Loop">
</picture>

**What wrong fix would pass the obvious test?**

Coding Quality Loop (CQL) is a skill for coding agents. It asks your agent
to expose a bad fix with a real example, make the smallest safe change and
show what still works.

[Try the prompt](#try-it-on-one-task) on one bug. [Install the skill](#quickstart)
for everyday work. Use the [full harness](#full-harness) when a team needs to
rerun the checks and review the change.

<img src="media/terminal/demo.gif" width="768" alt="Terminal recording. python3 -B examples/rounding.py shows two checks catching 1 of 3 wrong rounding rules, then two changed digits catching 3 of 3. python3 examples/comparison/demo.py shows the Undo preview check as unknown when missed, contradicted by a preview at 10,000 ms, and supported after the fix. Merging two passing changes is contradicted by a preview at 2,000 ms.">

### Try it without installing

Both demos above are real runs. They need Git and Python 3.10+. No model,
account or network after the clone.

```sh
git clone --depth 1 https://github.com/zaingz/coding-quality-loop.git
cd coding-quality-loop
python3 -B examples/rounding.py
python3 examples/comparison/demo.py
```

No terminal handy? Open a Codespace with your GitHub account. It runs both
demos once the container starts.

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/zaingz/coding-quality-loop?quickstart=1)

[What the output means](#run-the-demo) · [How the recording was made](media/terminal/)

**All six tests say Undo works. Why did the other phone light up?**

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/images/brand/undo-mobile-dark.png">
  <source media="(max-width: 600px)" srcset="docs/images/brand/undo-mobile-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/brand/undo-dark.png">
  <img src="docs/images/brand/undo-light.png" width="830" alt="Undo simulation. Checking chat passes 302 of 302 sequences but leaves push notifications unknown. Checking push on the same code passes 30 of 302 and contradicts the promise. After the fix, 302 of 302 pass with push verified.">
</picture>

The first two rows run identical application code. When two of the six tests
start watching for notifications after Undo, **272 of 302 simulated sequences
fail**. [One line fixes delivery](#how-the-loop-works).

[Run the demo](#run-the-demo) · [Watch 58 seconds](#six-tests-pass-the-message-still-gets-through) · [See the dashboard](#what-a-reviewer-sees) · [Evidence](#what-the-evidence-tells-us)

## Quickstart

Paste this after your bug report in **Codex** or **Claude Code**. The skill
saves the prompt in your project so you can call it by name next time.

```
Install the skill
coding-quality-loop
by zaingz on GitHub.
Save only the root
SKILL.md at v8.0.0 in
this project's skills
folder. Keep existing
files and hooks
intact. Read it and
use it on my request.
```

Next time, start your request with `$coding-quality-loop` in Codex or
`/coding-quality-loop` in Claude Code.

**What to expect.** In a [first run with Codex](docs/comparison.md#one-skill-install),
a badge was supposed to change at 10 points. The original test checked 1 and 20.
The agent tried 9, 10 and 11, exposed the mistake at 10 and fixed it.

[Inspect the skill](SKILL.md) · [Install from a terminal](docs/quickstart.md#keep-it-handy) · [Cursor](examples/cursor/) · [Pi](examples/pi/)

### Try it on one task

<details>
<summary><strong>Copy the 47-word prompt</strong> · Any coding agent, no setup</summary>

Paste this below your request. These are the same instructions the skill saves.

```text
What wrong fix
would pass the
obvious test?
Pick a real example
that exposes it.

At a cutoff, check
just below,
exactly on it
and just above.

Make the smallest
safe change.
Show what failed
before, what passes
now, what still
works and what you
couldn't verify.
```

[Plain text](https://raw.githubusercontent.com/zaingz/coding-quality-loop/main/assets/prompts/drop-in-prompt.md) · Print with `npx coding-quality-loop@8` on Node.js 22+.

</details>

## How the loop works

> Give me ten seconds to undo a message.

Hiding the bubble passes a screen test. You can still read the message on the
other phone’s lock screen. So we agree to delay ordinary messages by ten
seconds and test **what reaches the recipient**.

| When you tap Undo | What should arrive |
| --- | --- |
| 9.999 seconds | Nothing, even if the delivery job retries |
| 10.000 seconds | One message and one notification |
| 10.001 seconds | The same delivery, no duplicates |

Now send another message and leave it alone. **That one must arrive.**
Otherwise a broken notification service could pass the first check.

The [receiver test](examples/comparison/undo/test_messages.py) caught a preview
at 10,000 ms, one millisecond after Undo. The fix makes both delivery channels
respect the cancellation.

```diff
- if key in self.cancelled and channel == "chat":
+ if key in self.cancelled:
      continue
```

### Six tests pass. The message still gets through.

https://github.com/user-attachments/assets/b9f695af-6204-439d-9abc-ebce5e13ba21

[Transcript and captions](media/explainer/) · [Try the offline checkout puzzle](https://github.com/zaingz/coding-quality-loop/releases/download/v8.0.0/CQL.html) · [More examples](examples/)

## Full harness

The harness adds checks that run in your project. Suppose two tabs retry
checkout. One confirmation on screen can hide two orders in the database.

- **Plan** what to prove. Retrying the same order should return its original ID. A new order with the same items should get a new ID.
- **Execute** the change. Count saved orders before and after the fix. Record the commands so CQL can replay them.
- **Review** the patch. Medium and high risk changes require a fresh reviewer from a different model family. CQL flags stale approvals.

**Would the new test pass on the broken code?** A check for `len(orders) > 0`
would. For a fix like this, CQL [replays the test command](docs/guide.md#test-integrity)
on the old code. If the command passes on both versions, verification fails.
Checking `len(orders) == 1` exposes the duplicate.

[Project hooks](docs/quickstart.md#b-install-in-your-project) run checks as you work.
The [GitHub Action](hosts/github/quality-loop-example.yml) checks the record on pull requests.

### What a reviewer sees

The [local dashboard](docs/control-plane.md) opens an optional report comparing
what Python `unittest` observed on two commits. In the Undo demo, the claim
about chat is **supported** and the claim about notifications is **contradicted**.
Missing evidence stays **unknown**. The report reserves **decision needed**
for questions like “Can people find Undo when they return?”

<a href="https://raw.githubusercontent.com/zaingz/coding-quality-loop/main/docs/images/control-plane-outcomes.jpg" title="Open the full-size dashboard screenshot">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/control-plane-outcomes-dark.jpg">
  <img src="docs/images/control-plane-outcomes.jpg" width="830" alt="CQL Outcomes report. Undo at 9,999 ms stopped chat but a push arrived at 10,000 ms. Ordinary messages still arrived once. Finding Undo after returning remains an open question.">
</picture>
</a>

[Open this report locally](docs/control-plane.md#recreate-the-undo-report) · [Compare your own commits](docs/outcomes.md#use-on-a-team)

<details>
<summary><strong>Explore the dashboard</strong> · Task history, reviews, agent handoffs and usage</summary>

The report above comes from the runnable Undo example. These dashboard screenshots use synthetic activity.

**Follow one change.** The task timeline keeps the blocking finding visible even when two reviewers disagree.

![Task timeline showing the plan, the queued preview finding and both reviewers’ decisions](docs/images/control-plane-task-timeline.jpg)

**See who did what.** Trace a handoff from the original brief to the worker session.

![Delegations with worker roles and linked sessions](docs/images/control-plane-delegations.jpg)

**Track usage.** See daily input and output tokens and each model’s share.

![Dashboard overview with token activity over fourteen days, model calls and cache usage](docs/images/control-plane.jpg)

**Inspect review activity.** Compare recorded commands, findings and repairs across tasks.

![Metrics for recorded checks, reviews, findings and usage by role](docs/images/control-plane-metrics.jpg)

[Open your own reports and configure local indexing](docs/control-plane.md)

</details>

### Set up the harness

From a clean Git project with Node.js 22+ and Python 3.10+, preview the changes
first. Substitute `claude-code` for `codex` to use Claude Code.

```sh
npx coding-quality-loop@8 init --host codex --dry-run
```

If the preview looks right, install and verify the files.

```sh
npx coding-quality-loop@8 init --host codex
npx coding-quality-loop@8 check
```

Review the diff, enable the [hooks you trust](docs/quickstart.md#b-install-in-your-project)
and confirm your [reviewer is available](docs/cross-cli-recipe.md). The Git
pre-commit hook is a separate opt-in.

**Upgrading from v7?** Keep `@8` in the command. An unpinned `npx` can run a local v7 installer and add a Git hook.
[Upgrade](docs/quickstart.md#upgrading-from-v7) · [Uninstall](docs/quickstart.md#remove-the-installation)

## Run the demo

**Two changes pass separately. Would you merge them?** One sends previews faster.
The other gives you longer to undo. In the merged version the recipient sees
the preview at two seconds. The app accepts Undo at five, marked by the vertical
line. The simulation watches for deliveries through 18 seconds.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/images/brand/merge-mobile-dark.png">
  <source media="(max-width: 600px)" srcset="docs/images/brand/merge-mobile-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/brand/merge-dark.png">
  <img src="docs/images/brand/merge-light.png" width="830" alt="In an 18-second simulation the vertical line marks Undo at 5 seconds. Faster push delivers at 2 seconds and refuses Undo. Longer Undo accepts it with no push. Merging both delivers at 2 seconds and accepts Undo anyway. The fix accepts Undo with no push.">
</picture>

Reproduce both simulations on macOS or Linux with Git and Python 3.10+.
The demo builds temporary repositories. No model or account required.

```sh
git clone --depth 1 https://github.com/zaingz/coding-quality-loop.git
cd coding-quality-loop
python3 examples/comparison/demo.py
```

Look for `missed → unknown`, `leak → contradicted` and `fixed → supported`
on the preview check. [Keep the reports](docs/outcomes.md#try-a-real-change)
to inspect every result. The comparison is advisory. You decide whether to merge.

### The two-digit puzzle

Round once on the invoice total, with half cents rounding up. These two checks
catch a program that rounds each line separately. Two other wrong rules pass.

| Invoice | Expected |
| --- | --- |
| 3.335 + 3.335 + 3.330 | 10.00 |
| 3.335 | 3.34 |

**Can you catch all three mistakes by changing just two digits?**

<details>
<summary>Reveal the answer</summary>

- Change the last line to **3.331**. Always rounding up now charges 10.01 instead of 10.00.
- Change the single item to **3.325**. Ties to even gives 3.32 instead of 3.33.

Both pairs accept the intended rule. The second catches all three wrong ones.
Keep any customer cases you already promised to support.

</details>

Run `python3 -B examples/rounding.py` from the checkout. [Read the experiment](examples/rounding.py)

## Check a pull request

Do a pull request's new tests fail on the code from before the change? If
they pass there too, they do not prove the change. This GitHub Action checks.
It copies the PR's test files and pytest settings onto the base commit, runs
the changed test files there and at the PR head, and writes a job summary per
changed test. It is advisory unless you set `fail-on-non-discriminating: "true"`.

```yaml
name: test integrity
on: pull_request
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: zaingz/coding-quality-loop/.github/actions/test-integrity@main
        with:
          python-version: "3.12"
          install-command: python -m pip install . pytest
          test-command: python -m pytest
```

Python and pytest only for now. The action runs the PR's code, so use it on a
runner without secrets. In a private repository, add `fetch-depth: 0` under
`with:`. With `persist-credentials: false` the action cannot fetch the base
commit otherwise. A failure on the old code can have the wrong cause,
such as a missing fixture, so read it. [How it works](.github/actions/test-integrity/check_pr_tests.py)

On [starlette#3628](https://github.com/Kludex/starlette/pull/3628) the PR's
test file and pytest settings give `6 failed, 57 passed, 2 xfailed` on the old
code and `63 passed, 2 xfailed` on the PR. [Full output](docs/studies/2026-12-agent-pr-tests/repro/action_starlette_3628.output.txt)

## What the evidence tells us

In a [replay of 12 selected open-source changes](bench/comparison/curator/README.md#native-replay),
all 159 selected checks passed on the proposed versions. Four changes had
known later corrections. We deliberately included those cases to study what
passing tests can miss. [The study](bench/comparison/) hasn’t measured how
often CQL changes a reviewer’s decision.

**Is the harness worth it for a small fix?** In [six runs of one bug fix on
v6.2](bench/results/micro-bugfix-live-2026-07-21.json), all solutions passed the
same checks. Median cost was $0.30 without the harness and $2.28 with it.
That’s one older task. [Costs and limits](docs/comparison.md)

## Contribute

What did your agent miss when every test passed? [Share a small example](https://github.com/zaingz/coding-quality-loop/issues/new?template=missed-case.md)
or [send a puzzle to a teammate](docs/launch-kit.md). Please use invented data.

[Guide](docs/) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT](LICENSE)

[![version](https://img.shields.io/badge/version-8.0.0-2A313B?style=flat-square&labelColor=0B0E13)](CHANGELOG.md)
[![evals](https://github.com/zaingz/coding-quality-loop/actions/workflows/evals.yml/badge.svg)](https://github.com/zaingz/coding-quality-loop/actions/workflows/evals.yml)
