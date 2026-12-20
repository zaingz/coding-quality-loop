<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/brand/header-dark.png">
  <source media="(max-width: 600px)" srcset="docs/brand/header-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/brand/readme-hero-dark.png">
  <img src="docs/images/brand/readme-hero-light.png" width="830" alt="Coding Quality Loop. Did we deliver the intended behavior and preserve what matters? Each promise gets a verdict.">
</picture>

[![version](https://img.shields.io/badge/version-6.9.0-2A313B?style=flat-square&labelColor=0B0E13)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-2A313B?style=flat-square&labelColor=0B0E13)](LICENSE)
[![evals](https://github.com/zaingz/coding-quality-loop/actions/workflows/evals.yml/badge.svg)](https://github.com/zaingz/coding-quality-loop/actions/workflows/evals.yml)

**Agree first. Build small. Prove it.**

Coding Quality Loop is an open-source skill for **Claude Code** and **Codex**.
You agree on what should change and what must keep working. Your agent makes
a small change and shows which promises the tests actually checked.

[Quickstart](#quickstart) · [Watch 58s](#six-tests-pass-the-message-still-gets-through) · [Run the demo](#run-the-demo) · [Docs](docs/) · [Examples](examples/) · [Contribute](CONTRIBUTING.md)

## Six tests pass. The message still gets through.

You ask for ten seconds to undo a message. You tap Undo with a millisecond
to spare. The chat stays empty, but the preview lights up the other phone.

https://github.com/user-attachments/assets/b9f695af-6204-439d-9abc-ebce5e13ba21

[Transcript and captions](media/explainer/) · [Read the report](docs/outcomes.md) · [Inspect the example](examples/comparison/undo/)

## Quickstart

Run this in your project with Node.js 18+, Python 3.10+ and Git.

```sh
npx coding-quality-loop init
```

Choose your host and follow the printed setup steps. Review the files and hooks before committing.
Try a request like this on the [invoice example](examples/comparison/).

> Use Coding Quality Loop to fix invoice rounding. Round once on the total.
> Keep single-item totals unchanged. Show me a test that fails before the fix.

A typo gets a quick check. This billing fix gets a plan and an independent review.
When the agent adds a regression test, [`verify`](docs/guide.md#test-integrity) runs it
against the old code too. A test that passes both times can’t demonstrate the fix.

[Preview or skip installation](docs/quickstart.md) · [All hosts](docs/guide.md#install--use-matrix) · [npm](https://www.npmjs.com/package/coding-quality-loop) · [Standalone test check](skills/test-integrity-gate/)

## Run the demo

From a clone of this repo on Linux or macOS, run the example with Git and
Python 3.10+. It uses temporary projects and needs no model or account.

```sh
cd examples/comparison
python3 demo.py --later
```

| Verdict | Evidence for Undo |
| --- | --- |
| □ **Unknown** | All six tests passed. None checked push after Undo. |
| ⊠ **Contradicted** | A new check caught the preview at 10 seconds. |
| ■ **Supported** | After the fix, no preview arrived through 13 seconds. Ordinary messages still arrived once. |
| ◇ **Decision needed** | Would people find Undo more easily with a countdown or a list of pending messages? |

**Unknown is not a pass.** The optional [`compare` report](docs/outcomes.md)
currently reads observations from Python `unittest`. It leaves the merge decision to you.

## Resources

**How it works** · [Philosophy](references/philosophy.md) · [Skill](SKILL.md) · [Field guide](docs/guide.md) · [FAQ](docs/guide.md#faq)

**Evidence** · [Checks and limits](docs/guide.md#what-it-enforces-and-what-it-does-not) · [Results](docs/guide.md#the-published-eval-runs) · [Costs](docs/guide.md#what-the-loop-costs) · [Study status](bench/comparison/)

**Project** · [Roadmap](ROADMAP.md) · [Releases](https://github.com/zaingz/coding-quality-loop/releases) · [Security](SECURITY.md) · [Brand kit](docs/brand/)

Found a case where the tests passed and the behavior was wrong?
[Share a small example](https://github.com/zaingz/coding-quality-loop/issues) or [send a fix](CONTRIBUTING.md).
