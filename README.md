<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/lockup-dark.png">
  <img src="docs/brand/lockup-light.png" width="370" alt="Coding Quality Loop">
</picture>

**Your agent fixed Undo. The message disappears. Did the other person’s phone still light up?**

Coding Quality Loop is a 47-word prompt for catching fixes that look right and still fail the user.

## Try it on one task

Paste this under a bug report in any coding agent. No setup needed.

```text
What wrong fix would pass the obvious
test? Pick a real example that exposes
it. At a cutoff, check just below,
exactly on it and just above.

Make the smallest safe change.
Show what failed before, what passes
now, what still works and what you
couldn't verify.
```

[Copy as plain text](https://raw.githubusercontent.com/zaingz/coding-quality-loop/main/assets/prompts/drop-in-prompt.md) · [Use it every day](#quickstart) · [Watch 58 seconds](#six-tests-pass-the-message-still-gets-through) · [More examples](examples/)

## How the loop works

Say you want ten seconds to undo a message. An agent can hide it from the chat
and still send the notification. The useful question is **what reached the recipient?**

Agree on the trade-off first. Here the sender accepts a ten-second delay on
ordinary messages. Now the agent can check both sides of the deadline.

| You tap Undo | What the recipient should get |
| --- | --- |
| 9.999 seconds | No message or notification, even on retry |
| 10.000 seconds | One message and one notification |
| 10.001 seconds | The same delivery, no duplicates |

Send a second message and leave it alone. If that one never arrives,
the first test could pass with a broken notification service.

## Six tests pass. The message still gets through.

https://github.com/user-attachments/assets/b9f695af-6204-439d-9abc-ebce5e13ba21

[Transcript and captions](media/explainer/) · [Receiver tests](examples/comparison/undo/test_messages.py) · [One-line fix](examples/comparison/undo/outbox.py)

## Run the demo

**Can you catch two more bugs without adding a test?** An invoice should round
once on the total, with half cents rounding up. These two checks pass.

| Invoice | Expected |
| --- | --- |
| 3.335 + 3.335 + 3.330 | 10.00 |
| 3.335 | 3.34 |

Yet a program that rounds every fraction up passes both. So does one that
rounds ties to the nearest even cent. Which two digits would you change?

<details>
<summary><strong>Reveal the two digits</strong></summary>

- Change the last line to **3.331**. The total is 10.001. Always rounding up charges 10.01 instead of 10.00.
- Change the single item to **3.325**. Ties to even gives 3.32 instead of 3.33.

Two checks now catch all three mistakes, including rounding each line separately.
Keep any original cases you’ve promised a customer. This exercise is about choosing examples.

</details>

Run the [two-digit experiment](examples/rounding.py) with Python 3.10+.

```sh
git clone --depth 1 https://github.com/zaingz/coding-quality-loop.git
cd coding-quality-loop
python3 -B examples/rounding.py
```

For the Undo story, run `python3 examples/comparison/demo.py` on macOS or Linux.
The [simulation](docs/outcomes.md) uses temporary Git projects. Watch the missing
check catch a preview at 10,000 ms, then see the fix hold through 13,000 ms.

## Quickstart

Keep the [prompt](#try-it-on-one-task) in your project’s `AGENTS.md` or `CLAUDE.md`,
save the [standalone skill](SKILL.md), or print the same text with Node.js 22+.

```sh
npx coding-quality-loop@8
```

**That’s enough for most fixes.** Save a regression test in your project if the bug could come back.

| When you need more | What to use |
| --- | --- |
| A teammate needs to rerun the same examples on two commits | [Compare Python unittest observations](docs/outcomes.md) |
| A costly mistake could slip through | [Have a fresh reviewer predict a failure](references/reviewer-checklists.md) |
| People keep skipping an agreed check | [Preview project hooks](docs/quickstart.md#b-install-in-your-project) and [review the costs](docs/guide.md#what-the-loop-costs) |

**Upgrading from v7?** The bare command now prints text and leaves your project alone.
Use `init` to install and `add git` to opt into the pre-commit hook. [Migration and removal](docs/quickstart.md)

## Contribute

What did your agent miss when every test passed? [Share a small example](https://github.com/zaingz/coding-quality-loop/issues/new?template=missed-case.md)
or [send the puzzle to a teammate](docs/launch-kit.md). Please use invented data.

[Guide](docs/) · [Evidence and limits](docs/comparison-verification.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT](LICENSE)

[![version](https://img.shields.io/badge/version-8.0.0-2A313B?style=flat-square&labelColor=0B0E13)](CHANGELOG.md)
[![evals](https://github.com/zaingz/coding-quality-loop/actions/workflows/evals.yml/badge.svg)](https://github.com/zaingz/coding-quality-loop/actions/workflows/evals.yml)
