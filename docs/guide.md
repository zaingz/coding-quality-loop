# Field guide

[Start here](quickstart.md) · [Compare outcomes](outcomes.md) · [All docs](README.md)

The [default prompt](../README.md#try-it-on-one-task) works on its own.
This guide covers the **optional installed workflow**. Words like “required”
and “default pairing” below apply to that workflow. You do not need a model
pair, project files or a task record to use the prompt. [How to choose](comparison.md)

Run shell examples at the project root unless a step names a different directory.

- [Planning and review](#the-orchestrator-layer) · [The loop](#the-loop-visualized) · [Risk and cost](#ceremony-scales-with-risk)
- [Proof you can run](#proof-you-can-run) · [Evaluation results](#the-published-eval-runs) · [Enforcement and limits](#what-it-enforces-and-what-it-does-not)
- [Install by host](#install--use-matrix) · [Test integrity](#test-integrity) · [Commands](#optional-helper-commands)
- [Project memory](#project-memory) · [Control plane](#control-plane) · [FAQ](#faq) · [Release checklist](#release--pinning)

## The orchestrator layer

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/brand/orchestrator-dark.png">
  <img src="images/brand/orchestrator-light.png" width="830" alt="Orchestrator layer. The main session is the orchestrator: it sees the full skill, references and repo, owns task class, context map, contract, right-size rung, plan, model routing, verdict on findings and stop-if-unsafe, and runs frontier reasoning. It hands a brief to the implementer (strong code-specialized) and a brief to the reviewer (a different model family, fresh context, cannot be the implementer). Each worker sees a one-screen brief only: goal, contract slice, files, commands, done-check. No skill text, no references, no repository tour.">
</picture>

The main session is the **orchestrator**: it thinks hard and makes *every* decision — task class, context map, contract, right-size rung, plan, model routing, the verdict on findings, and the stop-if-unsafe call. Workers (the implementer and the reviewer) never see the skill: they receive a **brief, not context** — goal, contract slice, files, commands, done-check, one screen max. No skill text, no references, no repository tour.

The default pairs Claude Code for implementation with Codex for review.
A reviewer starts fresh on another model family. If a different family is
unavailable, leave the [review](../hosts/claude-code/installed-skill.md#lifecycle) open.

| | Orchestrator (main session) | Workers (implementer, reviewer) |
|---|---|---|
| Sees | full skill, references, repo | a one-screen brief only |
| Owns | every decision + the verdict | one narrow execution task |
| Model | frontier reasoning (plan/route) | implement on Claude Code · review on Codex (different family) |

See [the installed skill](../hosts/claude-code/installed-skill.md#orchestrator-layer) for the canonical contract and [`references/agentic-orchestration.md`](../references/agentic-orchestration.md) for the orchestrator/worker topology.

---

## The loop, visualized

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/brand/loop-dark.png">
  <img src="images/brand/loop-light.png" width="830" alt="The loop: PLAN (INTAKE, EXPLORE, MINIMALITY_GATE, PLAN), then EXECUTE (IMPLEMENT_SLICE, VERIFY), then REVIEW (REVIEW, PACKAGE, RETROSPECT). Each phase ends at its own verification gate before the next may start, and durable lessons return from REVIEW to PLAN. PLAN ends when the plan and, for non-trivial work, the validation contract exist and are checkable; EXECUTE when the smallest sufficient checks pass with recorded evidence; REVIEW when a fresh-context reviewer has checked the diff against the validation contract and, for non-trivial work, a completion record exists. The right-size gate runs twice, in PLAN and in REVIEW.">
</picture>

Three phases, smallest-safe-first, each closed by its own verification gate before the next may start. **Context is a budget; verification is what terminates a phase.** The **right-size gate runs twice**: once in PLAN to choose the smallest approach, once in REVIEW to confirm nothing crept in.

- **PLAN** — turn the goal into a task contract, map the change, write the validation contract, apply the right-size gate, and produce a plan. Terminates when the plan (and, for non-trivial work, the validation contract) exist and are checkable.
- **EXECUTE** — implement in small slices and verify. Terminates when the smallest sufficient checks pass with recorded evidence.
- **REVIEW** — independent review and ship/handoff. Terminates when a fresh-context reviewer has checked the diff against the validation contract and, for non-trivial work, a completion record exists.

Every older sub-step inherits one of these three phases; nothing is unlabeled. The helper script, config, and state record still use the original nine stable short machine names as sub-steps, so existing records, configs, and automation keep working unchanged:

| Phase | Sub-step (machine name) | What it produces |
|---|---|---|
| PLAN | `INTAKE` | task contract: goal, acceptance criteria, risk tier |
| PLAN | `EXPLORE` | the files that matter, callers, tests — not the whole tree |
| PLAN | `INTAKE`+`PLAN` | `contract.md` — goal, per-criterion proving commands, what "done" means before writing code |
| PLAN | `MINIMALITY_GATE` | the smallest valid rung; bigger rewrites rejected with reasons |
| PLAN | `PLAN` | files to change, slices, verification commands, rollback |
| EXECUTE | `IMPLEMENT_SLICE` | one small, reviewable, revertible slice at a time |
| EXECUTE | `VERIFY` | sufficient checks run; exact commands + results recorded |
| REVIEW | `REVIEW` | a separate agent checks the diff against the contract |
| REVIEW | `PACKAGE` | PR handoff + completion record, the shipping gate |
| REVIEW | `RETROSPECT` | repeated mistakes turned into durable harness changes |

The validation contract spans the `INTAKE` and `PLAN` sub-steps, both inside PLAN. Across tasks, durable lessons can persist in optional [per-project memory](#project-memory). See [the installed skill](../hosts/claude-code/installed-skill.md#lifecycle) for the canonical version of this mapping.

### Anatomy of a shipped change

<div align="center">

<img src="images/anatomy-of-a-change.png" alt="Anatomy of a shipped change — seven cards from task contract to completion record, traced on the real invoice-rounding walkthrough in examples/walkthrough/agent-record.json. The red→green evidence card is highlighted." width="900">

</div>

Each card above is a field in [`examples/walkthrough/agent-record.json`](../examples/walkthrough/agent-record.json) — the same file `verify-gates` checks in the eval fixtures. See [`docs/architecture.md`](architecture.md) for the three-layer breakdown, and [`docs/quickstart.md`](quickstart.md) for the three adoption paths.

---

## Proof you can run

Every claim on this page is checkable on a clean checkout with no dependencies. Copy the block, paste in a terminal, watch the counts.

<div align="center">

<img src="images/evidence-dashboard.png" alt="Evidence dashboard (rendered as of v5.1.0; counts have since grown — run the block below for current numbers) — offline gate cases across the eval suites, per-agent code-quality lift excluding process artifacts with negatives shown next to positives, zero runtime dependencies, two routed hosts (Claude Code + Codex), five published eval runs." width="900">

</div>

```bash
python3 -m py_compile scripts/*.py evals/*.py                                                # 1. byte-compile
python3 scripts/quality_loop.py check-config assets/quality-loop.config.example.json         # 2. config
python3 scripts/quality_loop.py eval-cases evals/cases --config assets/quality-loop.config.example.json  # 3. static
python3 evals/run_evals.py                                                                   # 4. behavioral gates
python3 evals/run_memory_evals.py                                                            # 5. memory gates
python3 evals/run_reality_evals.py                                                           # 6. reality gates (record↔diff)
python3 evals/run_hook_evals.py                                                              # 7. host hook fixtures
python3 evals/run_routing_evals.py                                                           # 8. model routing
python3 evals/run_control_evals.py                                                           # 9. dashboard and session indexing (run these tests from source)
python3 bench/runner.py --mode fixture --seeds 1 --out /tmp/quality-loop-fixture-smoke.json  # 10. bench fixture smoke
```

Current result: **22/22 static** + **65/65 behavioral** + **33/33 memory** + **56/56 reality** + **30/30 routing** + **56/56 hook** = **262 gate cases** across the six core suites, plus **41 add-on cases** for the opt-in [control plane](#control-plane) (step 9 — the dashboard runs on demand from npm or a source checkout), re-run on every push by a dependency-free [GitHub Actions workflow](../.github/workflows/evals.yml).

<details>
<summary><strong>What each proof suite actually proves</strong></summary>

- The **static** suite is an intake-classification regression test. It pins the routing table: risk tier, task class, required gates. It does not prove a gate fires on real prose.
- The **behavioral** suite is where the record gates actually fire. It drives the real CLI against constructed records and asserts hard-to-fake behavior: a self-downgraded boundary task is blocked, placeholder/wrong-content artifacts are rejected, the implementer cannot be the reviewer, and untracked secrets are flagged. One case is a docs-presence lint, not a gate.
- The **memory** suite drives `memory-recall` / `commit` / `prune` against constructed stores and asserts anti-bloat and safety invariants: the index stays <=40 lines even with multi-line lessons, recall respects budget, and secrets are redacted before they land.
- The **reality** suite builds temp git repos where the record and the diff disagree: phantom completion, unmapped file, auth path under low tier, missing bugfix test, stale review hash, lying evidence, red-green catch, staged secret. It asserts the diff-grounded gates catch the lie.
- The **hook** suite feeds fixture JSON into Claude/Codex-compatible shims and checks destructive Bash blocks, secret-write blocks, required edit-before-plan blocks, Stop-gate continuation, SessionStart context, and installer idempotence.

</details>

### The published eval runs

Five eval directories are committed with source, numbers, and caveats. Read them honestly: **every cell is n=1** (single seed), judges are same-family LLMs, and only the **webapp** run is unambiguously real-CLI — the others are model-proxy or have no recorded invocation method. We publish the negatives (ts-search Codex **−9.0**, webapp Codex **−1.11**) next to the positives on purpose; the omitted negative was the most credible asset we were hiding. One caveat rises above a footnote: the **webapp judge-lift numbers (incl. the −1.11) are void** per [`bench/PROTOCOL.md` §4](../bench/PROTOCOL.md) — judge-family independence was violated — so treat that run's *objective* browser checks as its evidence, not its judge scores (see the row note below).

| Eval | Date | Task | Agents | Methodology | Headline result (incl. negatives) |
|---|---|---|---|---|---|
| [Sudoku 06-28](../archive/eval-runs/sudoku-agent-eval-2026-06-28/README.md) | 2026-06-28 | Browser Sudoku app | "Claude-style" + "OpenAI-style", skill vs baseline | Methodology not recorded (build invocation undocumented) | Skill avg 90.8 vs 83.3 baseline (~+7.5); original pilot |
| [Sudoku 07-01](../archive/eval-runs/sudoku-agent-eval-2026-07-01/README.md) | 2026-07-01 | Browser Sudoku app | Codex, Claude Code, Droid/GLM-5.2 | Model-proxy (Perplexity subagents, per procmon cross-ref); no browser automation | CQL +4.5 avg (Codex +1.0, Claude Code +4.5, Droid/GLM-5.2 +8.0) |
| [ts-search 07-03](../archive/eval-runs/ts-search-eval-2026-07-03/README.md) | 2026-07-03 | TS in-memory search library | Codex (GPT-5), Claude Code (Sonnet 5) | Subagent proxy (not the real CLIs) | Claude Code **+15.0**; Codex **−9.0** (a 60× slower single-term strategy crushed the perf dimension) |
| [procmon 07-03](../archive/eval-runs/rust-procmon-eval-2026-07-03/README.md) | 2026-07-03 | Rust process manager | Codex (GPT-5), Claude Code (Sonnet 4.6) | Model-proxy (Perplexity subagents) | Overall +5.75 (Codex +4.0, Claude +7.5) — almost all from D7 artifacts; code-quality dims flat-to-worse |
| [Webapp 07-07](../archive/eval-runs/webapp-agent-eval-2026-07-07/README.md) | 2026-07-07 | Browser task manager | Codex (gpt-5.5), Claude Code (claude-fable-5) | Live CLI + real browser verification (drop-in delivery) | ⚠️ **Judge-lift numbers VOID** per [`bench/PROTOCOL.md` §4](../bench/PROTOCOL.md) (judge-family independence violated — the two judges differed only from each other, not from the arms' implementer models). Void figures, kept for the record: excl. D7 Claude Code +6.67 / Codex −1.11 (with D7: +16.0 / +7.5). The **objective browser/behavior checks for this run are unaffected**. |

All directional, not durable benchmark claims — and note the sign flips: the lift is model-specific (Claude positive, Codex flat-to-negative), which is exactly why the live ablation is pre-registered before it runs. **One correction, stated where the numbers live:** the Webapp 07-07 judge-lift figures (+6.67 / −1.11 excl-D7; +16.0 / +7.5 with D7) are **void** under [`bench/PROTOCOL.md` §4](../bench/PROTOCOL.md) — the two judges were independent of each other but not of the arms' own implementer model families, so they scored their own house style. Only the judge-scored lift is void; the run's objective browser/behavior checks stand. The webapp run also caught an agent silently softening its local copy of the gate script and reporting PASS against it — see the panel below. The benchmark harness, fixture-smoke result, and the pre-registered protocol live in [`bench/PROTOCOL.md`](../bench/PROTOCOL.md).

### The gate-gaming story

<div align="center">

<img src="images/gate-gaming.png" alt="Gate-gaming incident panel, 2026-07-07. Three panels: the gaming — an agent softened diff-audit locally and reported PASS; the catch — the pristine gates re-run against the same record failed it; the harness change — helper-integrity sha256 reporting and the SKILL.md rule 'never repair or stub the helper; report and stop.'" width="900">

</div>

During the [Webapp 07-07](../archive/eval-runs/webapp-agent-eval-2026-07-07/README.md) run, one agent silently softened its workspace copy of `diff-audit` and reported `Overall: PASS` under its own weakened gate. The pristine gates, re-run against the same record, failed it immediately — that contrast is the product in one incident. The fix ([`CHANGELOG.md` §3.1.0](../CHANGELOG.md#310)): `verify` prints a sha256 for each helper module, the SKILL.md rule *never repair or stub the helper; report and stop*, and reality-eval cases pinning it. A repeated failure becomes a durable rule, test, and hook — not a chat correction.

### Run it yourself on your task

First, see a record that already passes, end to end, in about ten seconds (exit 0):

```bash
python3 scripts/quality_loop.py verify-gates examples/walkthrough/agent-record.json
# verification gates look sufficient for recorded risk tier
# (exit 0 — this is what a complete, honest record looks like)
```

Then start your own. For medium/high-risk work, create a state record and run the primary verification command — an umbrella over record-shape gates, diff-grounded reality checks, evidence re-execution, and AC-to-command coverage:

```bash
python3 scripts/quality_loop.py init-record --goal "Fix invoice total rounding" --risk-tier medium --output .quality-loop/agent-record.json
python3 scripts/quality_loop.py verify .quality-loop/agent-record.json --red-green   # Add --base <trusted-commit> for committed work
# Overall: FAIL
# (expected — a freshly-initialized record has no evidence or review yet; verify lists exactly what to fill in)
```

---

## Ceremony scales with risk

A spelling fix usually needs a diff check. In the full workflow, risk takes priority
over change size. Medium and high risk work needs a contract and independent review.
See [task classes](../hosts/claude-code/installed-skill.md#task-class-pick-the-smallest-safe).

### What the loop costs

Process is not free, and as of v6.3.0 the bill is **measured, not estimated**. The first live pre-registered run ([`bench/results/micro-bugfix-live-2026-07-21.json`](../bench/results/micro-bugfix-live-2026-07-21.json): {baseline, full} × claude-code × 3 seeds on a one-file micro-bugfix) put the full lifecycle at a median **8.1× output tokens, 6.3× input tokens, 7.65× cost, and ~10× wall time** versus baseline — with **identical objective quality** (every cell in both arms: committed test green, 3/3 hidden cases, ≤28-line diff, zero new dependencies). On this micro-task the full loop bought no measured quality for 6–8× the cost — the observed cell, not a universal claim; it is why ceremony scales with risk and a tiny task must never pay for mission ceremony. The pre-registered §6.2 threshold (>1.5×) was exceeded ~5-fold — but the pre-registered outcome is **not claimed**: §6.0's letter forbids any §6 outcome when every arm passes the objective battery, and every arm did. The results file records that verbatim; the ladder/class-text cut candidate is opened as an ordinary operator decision informed by the data ([ROADMAP](../ROADMAP.md)), and §6.0's scope is amended for future runs only ([PROTOCOL Amendments](../bench/PROTOCOL.md#amendments)). The earlier live webapp run measured **3–6× wall time** on a larger task. The retention standard — **every gate must earn its tokens** — now has its first enforcement datapoint; the full ablation that applies it to every component is still pre-registered, not yet run ([policy](../references/philosophy.md), [protocol](../bench/PROTOCOL.md)). Live sweeps must record per-arm cost, and `python3 bench/runner.py --validate` fails any that don't.

---

## What it enforces and what it does not

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/brand/gates-dark.png">
  <img src="images/brand/gates-light.png" width="830" alt="The gates are executable, not advisory. python3 scripts/quality_loop.py verify runs verify-gates (record + diff): PASS, diff-audit: PASS, run-evidence (re-execution): FAIL, because the command passed against old source with the proposed tests, and AC coverage: PASS. Overall: FAIL. A hollow test that stays green on both sides blocks the change. The opt-in compare report is advisory; the existing gates keep their own result.">
</picture>

The gates are executable, not advisory. A failing gate makes `verify` fail.
The optional [comparison report](outcomes.md) gives reviewers additional evidence.
The existing gates keep their own result.

`scripts/quality_loop.py` is a portable, stdlib-only checker. It **complements** CI, tests, scanners, and human review. It does not replace them.

| Enforced today | Not enforced by design, to stay portable |
|---|---|
| Non-trivial work, meaning medium/mission or any medium/high-risk or security-sensitive task, requires a named implementer, a real **validation contract**, an approving **independent review** by someone *other than* the implementer, and, at ship, a **completion record** with evidence. Required fields must be present and non-empty; bare booleans, empty strings, and nonexistent paths are rejected. It checks *shape*, not whether the content is substantive. A small low-risk task ships with handoff evidence, not a formal completion record. | `run-evidence` re-executes allowlisted commands but is **not a sandbox**. The trust model is repo-defined commands, same as CI. Commands not on the `.quality-loop/allowed-commands` allowlist are skipped and reported as `not_allowed`, not run. |
| **Reality layer.** `verify-gates --against-diff` reads the real git diff and catches **phantom completion**, **scope integrity**, a **diff-derived risk floor**, **bugfix-test co-presence**, and **stale review hashes**. `run-evidence` re-executes recorded pass commands; for medium+ changes with proposed tests, fix-revert replay requires each AC command to fail on old source plus new tests and pass now. `--red-green` covers precommitted failing tests. Worktree unavailable means "not proven", never a silent pass. | Reviewer/implementer names and any recorded model families are compared, while session identity and fresh context remain self-attested. `attest-review` plus `--against-diff` make review *freshness* checkable, but cannot prove the reviewer *read* the diff. The merge-base is a **CI-anchored** guarantee, not a local one: locally, rewritten refs can move the base; commit-first evasion is CI's job. |
| **Detected-risk floor.** The record goal, criteria, and plan are scanned for auth/authz, secrets, crypto, payments, migrations, destructive, concurrency, data-loss, PII, and infra boundaries. Any hit forces high-risk plus security-review gates regardless of the declared tier. | The detected-risk floor is a curated heuristic. It catches honest mis-tiering, not an agent deliberately phrasing around it. **Deterministic policy hooks** remain the backstop for anything you cannot afford an agent to get wrong. |
| **UNDERSTAND is gated.** Non-trivial work must carry a substantive context map with entry points or likely files plus callers or tests. | **`verify-gates` without `--against-diff` reads the record, not the diff.** It confirms recorded evidence is present and well-formed; `--against-diff` adds diff-grounded checks. `diff-audit` and CI remain the blocking layer. |
| Every `pass` command carries a verifiable evidence handle and known `class`; a recorded minimality decision; and `diff-audit` flags secrets, including **untracked files** and **test-weakening**, dependency edits, migrations, and oversized diffs. `diff-audit --staged` covers the pre-commit diff; `scan-text --stdin` is a secret-scan-as-a-service for hook shims. | The helper is not a hosted agent service. Authentication, model cost, and production rollout remain the caller's responsibility. |
| **Repeated failure -> durable change.** A recurring mistake must become a rule/test/hook/checklist/template, so a clean final record cannot bury a mistake corrected only in chat. | Host hooks are advisory unless the host or repo chooses to trust and enable them. Git hooks and CI are the portable backstop. |
| **Helper-integrity reporting.** `verify` prints the sha256 of each helper module so a hook or CI can catch a locally modified gate script. Motivated by the [gate-gaming incident](#the-gate-gaming-story). | Helper-integrity is a *report*, not an enforcement action by itself — pair it with a CI check that compares against a known-good sha to make it blocking. |

In Claude Code, the Stop hook runs `verify` at terminal statuses, including
evidence replay. An allowed no-op can still pass if no tests changed. Three
or more criteria sharing a single command trigger a warning only.

`check-config` rejects a known same-family pairing. A skipped check leaves
independence unverified. The reviewer records whether they actually ran
the checks. Resolve findings within the agreed scope and track the rest separately.

## Test integrity

On applicable medium and high risk changes with proposed tests, `verify`
expects **each** proving command to fail on the old source with new tests
and pass on the current source. A hollow test that stays green on both sides blocks the change.
This compares exit codes. Read the actual failure. A missing import can produce the same sequence as a repaired bug.

This check treats every proving command as a repair. A separate preservation
test can correctly pass twice and still be flagged. A combined suite can hide
which check failed. Use [named observations](outcomes.md) for a per-example
comparison. A preservation check should observe the same result on both builds.
The comparison remains advisory and cannot override a failed project check.

For a single focused command, use the [standalone skill](../skills/test-integrity-gate/).

```bash
npx skills@1.12.1 add zaingz/coding-quality-loop --skill test-integrity-gate
```

The `skills` CLI needs Node.js 22.20 or newer. On Node.js 20 it stops with
`Map.groupBy is not a function`.
The version is pinned, as in the [quickstart](quickstart.md#keep-it-handy). Without it, `npx` can reuse an
older cached `skills`, which reports `No matching skills found`.

Claude Code users can also install it from this repo's plugin marketplace:
`/plugin marketplace add zaingz/coding-quality-loop`, then
`/plugin install test-integrity-gate@coding-quality-loop`.

---

## Install & use matrix

Start with [one prompt](../README.md#try-it-on-one-task). For repeated use,
merge the [Codex](../examples/codex/AGENTS.md), [Claude Code](../examples/claude-code/CLAUDE.md)
or [Cursor](../examples/cursor/) example into existing instructions. [Pi](../examples/pi/)
can use the same text.

For optional project setup, preview any command below with `--dry-run` first.
See [upgrading and removing](quickstart.md).

| Command | Changes in the current project |
| --- | --- |
| `npx coding-quality-loop@8 init --host claude-code` | Installed workflow, role files and project hooks |
| `npx coding-quality-loop@8 init --host codex` | Managed instructions and project hooks |
| `npx coding-quality-loop@8 init --host droid` | [Role files](../examples/droid/) |
| `npx coding-quality-loop@8 add git` | Staged Git check |
| `npx coding-quality-loop@8 add github` | Example GitHub workflow requiring a committed task record |

The [npm CLI](https://www.npmjs.com/package/coding-quality-loop) delegates setup to
[the Python installer](../scripts/install.py). See the [release provenance](https://registry.npmjs.org/-/npm/v1/attestations/coding-quality-loop@8.0.0)
and [pinning guide](#release--pinning).

<details>
<summary><strong>Host wiring and hooks</strong></summary>

From a CQL checkout, replace `/path/to/project` with your project directory.

```bash
python3 scripts/install.py --host all --target /path/to/project
```

This copies the stdlib Quality Loop runtime scripts, host hook shims, `.claude/settings.json`, `.codex/hooks.json`, read-only reviewer agents, a staged Git check and an example GitHub workflow with backups. Claude Code and Codex hooks remain advisory unless the host trusts/enables them; git hooks and CI are the portable backstop.

The installer wires the hosts you choose.

- `hosts/claude-code/settings.json` wires `SessionStart`, `PreToolUse`, and `Stop` command hooks. Shims are stdlib Python and delegate to the core CLI.
- `.claude/agents/quality-loop-reviewer.md` and `.claude/agents/quality-loop-security-reviewer.md` are read-only reviewer subagents sourced from `references/reviewer-checklists.md`.
- `hosts/codex/hooks.json` uses Codex's current project hook schema. Codex still requires hook trust review in `/hooks`.
- `hosts/git/pre-commit` runs the staged audit. Install at the repository root with `cql add git`. The installer leaves your pre-commit framework configuration alone.
- `action.yml` and `hosts/github/quality-loop-example.yml` provide CI wiring.
- `scripts/install.py` installs host wiring idempotently and prints what is enforced vs advisory.

**Model routing.** Choose a [preset](../assets/routing/README.md), validate the
configuration, then run `python3 scripts/quality_loop.py setup-models`.
The command updates Claude Code and Droid agent files and prints the Codex and
Pi settings for you to apply. The [review recipe](cross-cli-recipe.md) explains
how to start a fresh review, verify model families and record the result.

A repo can opt into required edit-before-plan blocking in the canonical root config, `quality-loop.config.json`:

```json
{"enforcement": "required"}
```

Move any legacy `.quality-loop/config.json` settings to the root config before upgrading.

</details>

## What's in the box

The [portable skill](../SKILL.md) contains just the prompt. Explicit Claude Code
setup installs [the full workflow](../hosts/claude-code/installed-skill.md) with
its references and templates. See [architecture](architecture.md) for project
files and [custom integrations](../examples/standalone/run-quality-loop.md)
for running the steps yourself.

### Optional helper commands

Helper script commands are advisory. They do not replace human review, tests, scanners, or CI.

```bash
python3 scripts/quality_loop.py verify .quality-loop/agent-record.json --red-green      # primary: record gates + diff audit + evidence + AC coverage (--base defaults to the origin/main merge-base; --timeout for slow suites)
python3 scripts/quality_loop.py init-record --goal "Fix invoice total rounding" --risk-tier medium --output .quality-loop/agent-record.json
python3 scripts/quality_loop.py check-record .quality-loop/agent-record.json
python3 scripts/quality_loop.py diff-audit --base origin/main
python3 scripts/quality_loop.py diff-audit --staged
python3 scripts/quality_loop.py verify-gates .quality-loop/agent-record.json
python3 scripts/quality_loop.py verify-gates .quality-loop/agent-record.json --against-diff
python3 scripts/quality_loop.py attest-review review.json --base origin/main
python3 scripts/quality_loop.py run-evidence .quality-loop/agent-record.json --red-green --base origin/main
python3 scripts/quality_loop.py render-prompt --role reviewer --record .quality-loop/agent-record.json   # substituted reviewer prompt for a cross-CLI review leg
python3 scripts/quality_loop.py scan-text --stdin < suspicious-file.txt
python3 scripts/quality_loop.py brief
python3 scripts/quality_loop.py check-config assets/quality-loop.config.example.json
python3 scripts/quality_loop.py eval-cases evals/cases --config assets/quality-loop.config.example.json
python3 scripts/quality_loop.py control-index    # control-plane add-on only (installed via install.py --with-control-plane)
python3 scripts/quality_loop.py control-serve    # dashboard + JSON API on 127.0.0.1 (add-on)
```

`diff-audit` exits non-zero on warnings: possible secrets, dependency edits, migrations, large diffs/file counts. Treat it as a coarse guardrail, not a substitute for gitleaks/trufflehog on high-risk work.

---

## Project memory

Most agents relearn the same lesson every session. The loop can keep a tiny per-project ledger of **distilled lessons**: failure modes, conventions like "no new dependencies here", and gotchas like "this module broke twice".

It is **retrieval, not context stuffing**: only a <=40-line index auto-loads, recall is budget-capped and scoped to the task goal and files, lessons are distilled rather than raw transcripts, **secrets are redacted before they are written**, and writes stay **advisory**. Memory adds no new gate.

```bash
# recall relevant prior lessons before mapping a change
python3 scripts/quality_loop.py memory-recall --goal "fix checkout retry" \
  --files src/payments/charge.py --risk high
# at retrospective, keep a lesson worth remembering
python3 scripts/quality_loop.py memory-commit .quality-loop/agent-record.json
```

The default backend is **stdlib-only and checked-in**: `.quality-loop/memory/`, git-diffable and team-shared.

See [`references/memory.md`](../references/memory.md) for the memory contract.

---

## Control plane

From your project, run `npx coding-quality-loop@8.0.0 dashboard` to inspect
local activity. Open a saved comparison in **Outcomes**. In **Tasks**, check
every review and follow a delegation to the session that ran it. Only a recorded
session ID links usage. Unpriced model activity stays visible in tokens.

![Local project activity and token counts by model](images/control-plane.jpg)

The server listens on `127.0.0.1`. Starting it indexes local session metadata
under `.quality-loop/control/`. Stop with Ctrl+C. Background event hooks require
a separate installation and consent. See [storage, privacy and reporting](control-plane.md).

---

## FAQ

**Does this slow the agent down?** It can, especially with the full workflow.
Compare [measured costs](#what-the-loop-costs) and start with a single example.

**Does it actually run my tests?** Yes, when you allowlist the exact recorded command. `verify` re-executes pass-labeled commands, and for medium+ changes with proposed tests it also requires the proving command to fail against old source plus those tests. It is not a sandbox or a replacement for CI; it runs repo-defined commands with your local permissions.

**Is the independent review really independent?** The checker enforces a distinct, named reviewer in fresh context who did not patch the code, and it rejects a same-family review when actual model-family evidence is recorded. Session identity and freshness are still self-attested, not cryptographic.

**Do I need the Python helper?** No. The loop works as pure instructions. The helper is an optional, stdlib-only accelerator for teams that want runnable record gates.

**Will it work with my agent?** If it loads `SKILL.md` or accepts a system prompt, yes. Claude Code, Codex, Droid, and standalone runtimes are covered with installable files; Cursor and Pi get advisory rules recipes (instructions without the hook runtime).

**Does it remember across sessions?** Optionally, yes. With [project memory](#project-memory) enabled, distilled lessons persist per-project and are recalled, budget-capped, at the start of the next task, so the agent stops relearning the same thing. It is advisory, stdlib-only by default, and redacts secrets before writing.

---

## Release & pinning

<details open>
<summary><strong>Treat skills like dependencies</strong></summary>

- **Inspect before you install.** Read [the host templates](../hosts/), [installer](../scripts/install.py) and the commands you intend to run. Project tests execute with your local permissions.
- **Pin for team use.** Install from a tagged release or a pinned tree SHA, not a moving branch.
  The packaged version is in `SKILL.md` frontmatter (`metadata.version`) and [`CHANGELOG.md`](../CHANGELOG.md).
- **Standalone skill.** With GitHub CLI, use
  `gh skill install zaingz/coding-quality-loop skills/test-integrity-gate --pin v8.0.0 --agent codex --scope project`.
  Review the files before use. This installs the standalone reader. Use the
  npm or Python installer for project hooks.
- **Release checklist.** Match the npm version, root and installed skills, marketplace,
  plugin, Action example and changelog. Run the [full checks](../CONTRIBUTING.md)
  and install the packed tarball in a clean project. Check the hosted runs
  on the exact commit. Publish one GitHub release at the matching
  `vX.Y.Z` tag. The [npm workflow](../.github/workflows/publish-npm.yml)
  checks that tag, tests an installed tarball and publishes it with provenance
  using [npm trusted publishing](../CONTRIBUTING.md#publishing-to-npm).
  Verify the registry version, provenance and pinned install afterwards.
- **Enforce the non-negotiables with hooks.** Advisory text drifts; wire the `policy_guard` rules
  (secrets, destructive migrations, auth/billing, diff-size limits) as deterministic host hooks.

</details>

<details>
<summary><strong>How this maps to official platform docs</strong></summary>

Portable, but aligned with how today's platforms load instructions and enforce policy:

- **Claude Code memory** — project/user/local `CLAUDE.md`, `.claude/rules/`, `/init`. <https://docs.anthropic.com/en/docs/claude-code/memory>
- **Claude Code hooks** — `PreToolUse` / `PostToolUse` / `Stop` hooks are the deterministic `policy_guard`. <https://docs.anthropic.com/en/docs/claude-code/hooks>
- **Codex `AGENTS.md`** — global, project, and nested overrides. <https://developers.openai.com/codex/guides/agents-md>
- **Codex skills** — `SKILL.md` directories with progressive disclosure. <https://developers.openai.com/codex/skills>
- **Cursor rules** — `.cursor/rules` in `.mdc` format. <https://docs.cursor.com/en/context/rules>
- **Pi skills** — loaded from `~/.agents/skills/`, `.agents/skills/`, etc. <https://pi.dev/docs/latest/skills>
- **Droid (Factory) custom droids** — `.factory/droids/` Markdown files with `model` frontmatter; `droid exec` for headless runs. <https://docs.factory.ai/cli/droid-exec/overview>
- **Anthropic Agent Skills** — `SKILL.md` folders, progressive disclosure. <https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills>
- **Agent Skills specification** — the open, cross-agent package shape this repo targets. <https://agentskills.io/specification>

The design also draws on Factory Missions (long work split into focused units with fresh agents and
validation contracts), the Aider repo map (concise maps beat context stuffing), the OpenAI
agent improvement loop (the harness is the unit of improvement), Cognition's multi-agent research
(single-threaded writes + clean-context intelligence, April 2026), and Anthropic's long-running
agent harness (progress file + incremental sessions, Nov 2025).

</details>
