# Field guide

[Start here](quickstart.md) · [Compare outcomes](outcomes.md) · [All docs](README.md)

Use this guide when you need to know which checks run, how much work they add,
or how to configure a project. Run shell examples from the repository root
unless a step names a different directory.

- [Planning and review](#the-orchestrator-layer) · [The loop](#the-loop-visualized) · [Risk and cost](#ceremony-scales-with-risk)
- [Proof you can run](#proof-you-can-run) · [Evaluation results](#the-published-eval-runs) · [Enforcement and limits](#what-it-enforces-and-what-it-does-not)
- [Install by host](#install--use-matrix) · [Test integrity](#test-integrity) · [Commands](#optional-helper-commands)
- [Project memory](#project-memory) · [Control plane](#control-plane) · [FAQ](#faq) · [Release checklist](#release--pinning)

## The orchestrator layer

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/brand/orchestrator-dark.png">
  <img src="images/brand/orchestrator-light.png" width="830" alt="Orchestrator layer. The main session is the orchestrator: it sees the full skill, references and repo, owns task class, context map, contract, right-size rung, plan, model routing, verdict on findings and stop-if-unsafe, and runs frontier reasoning. It hands a brief to the implementer (strong code-specialized) and a brief to the reviewer (a different model family by default, fresh context, cannot be the implementer). Each worker sees a one-screen brief only: goal, contract slice, files, commands, done-check. No skill text, no references, no repository tour.">
</picture>

The main session is the **orchestrator**: it thinks hard and makes *every* decision — task class, context map, contract, right-size rung, plan, model routing, the verdict on findings, and the stop-if-unsafe call. Workers (the implementer and the reviewer) never see the skill: they receive a **brief, not context** — goal, contract slice, files, commands, done-check, one screen max. No skill text, no references, no repository tour.

The default pairs Claude Code for implementation with Codex for review.
A reviewer always starts with fresh context. See the [review rules](../SKILL.md#lifecycle)
for the narrow fallback when only one model family is available.

| | Orchestrator (main session) | Workers (implementer, reviewer) |
|---|---|---|
| Sees | full skill, references, repo | a one-screen brief only |
| Owns | every decision + the verdict | one narrow execution task |
| Model | frontier reasoning (plan/route) | implement on Claude Code · review on Codex (different family) |

See [`SKILL.md`](../SKILL.md#orchestrator-layer) for the canonical contract and [`references/agentic-orchestration.md`](../references/agentic-orchestration.md) for the orchestrator/worker topology.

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

The validation contract spans the `INTAKE` and `PLAN` sub-steps, both inside PLAN. Across tasks, durable lessons can persist in optional [per-project memory](#project-memory). See [`SKILL.md`](../SKILL.md#lifecycle) for the canonical version of this mapping.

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
python3 evals/run_control_evals.py                                                           # 9. control-plane add-on (in-repo checkout only; not in the npm tarball)
python3 bench/runner.py --mode fixture --seeds 1 --out /tmp/quality-loop-fixture-smoke.json  # 10. bench fixture smoke
```

Current result: **22/22 static** + **65/65 behavioral** + **33/33 memory** + **56/56 reality** + **30/30 routing** + **56/56 hook** = **262 gate cases** across the six core suites, plus **40 add-on cases** for the opt-in [control plane](#control-plane) (step 9 — the add-on ships in the repo checkout, not the npm tarball), re-run on every push by a dependency-free [GitHub Actions workflow](../.github/workflows/evals.yml).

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
python3 scripts/quality_loop.py verify .quality-loop/agent-record.json --red-green   # --base defaults to the merge-base with origin/main
# Overall: FAIL
# (expected — a freshly-initialized record has no evidence or review yet; verify lists exactly what to fill in)
```

---

## Ceremony scales with risk

A tiny task must **not** be forced through mission ceremony. A medium task must **not** ship without a contract and an independent review. Risk trumps size: any risk-boundary change is medium+ regardless of diff size. The task-class table (tiny → small → medium → mission) lives in [`docs/quickstart.md`](quickstart.md#which-class-is-my-task); the canonical definitions are in [`SKILL.md`](../SKILL.md).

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

The runtime entry points are `verify` (the umbrella: record gates + diff audit + evidence re-execution + AC coverage), `verify-gates`, `verify-gates --against-diff`, `check-record`, `diff-audit`, `run-evidence`, `attest-review`, `render-prompt`, and `scan-text --stdin`, pinned by [evals](../evals/). On Claude Code, the Stop hook runs the full `verify` umbrella (evidence re-execution included) at terminal statuses — fabricated pass rows no longer clear the local gate. For medium+ changes with proposed tests, a truthful-but-vacuous proving command is also caught when it passes against old source plus the new tests. The remaining honest caveat: when no test file changed, an allowlisted no-op can still re-execute and pass; >=3 criteria sharing one proving command also remains warn-only.

**Reviewer heterogeneity.** `check-config` now hard-fails when the implementer and fresh_reviewer resolve to the same model on medium+ tasks. **Tool-using evaluator.** The reviewer must execute tests and benchmarks when available, not just read the diff; the verdict records `ran_checks: true|false`. **Communication-bridge rule.** After the reviewer produces findings, the implementer filters them against the contract: in-scope findings become fix tasks, out-of-scope findings become follow-ups. This prevents review loops.

---

## Test integrity

For medium+ changes with proposed tests, `verify` now runs each acceptance
criterion's proving command against **old source plus the proposed tests**. The
command must fail there and pass on the current source. A hollow test that stays
green on both sides blocks the change.

Want only that gate? Install the standalone, zero-dependency skill:

```bash
npx skills add zaingz/coding-quality-loop --skill test-integrity-gate
```

Claude Code users can also install it from this repo's plugin marketplace:
`/plugin marketplace add zaingz/coding-quality-loop`, then
`/plugin install test-integrity-gate@coding-quality-loop`.

---

## Install & use matrix

Choose your host. Run installer commands in your project. See the [quickstart](quickstart.md) for setup and removal.

| Host | Install | Invoke |
|---|---|---|
| **Any host** (auto-detect) | `npx coding-quality-loop init` | follow the printed "Next steps" for your host |
| **Claude Code** (skill) | `npx coding-quality-loop init --host claude-code` | `claude "Use the coding-quality-loop skill to fix the failing test and open a PR."` |
| **Claude Code** (instructions only) | [Merge these instructions](../examples/claude-code/CLAUDE.md) into your project’s `CLAUDE.md` | Ask Claude Code to follow the loop. |
| **Codex** | `npx coding-quality-loop init --host codex` (ships `AGENTS.md` and hooks) | `codex "Follow the Coding Quality Loop in AGENTS.md to fix the bug."` |
| **Droid (Factory)** | `npx coding-quality-loop init --host droid` | [Use the role droids](../examples/droid/) |
| **Cursor** (instructions only) | [Rules example](../examples/cursor/) | `@coding-quality-loop fix the retry bug with verification evidence` |
| **Pi** (instructions only) | [Skill example](../examples/pi/) | `/skill:coding-quality-loop implement the change with a contract and independent review` |
| **Standalone / custom** | route each step from `assets/quality-loop.config.example.json` | follow [`examples/standalone/`](../examples/standalone/run-quality-loop.md) |

Cursor and Pi are no longer offered by the npm installer's host picker: they load the *instructions* but none of the hook runtime, so they get honest advisory-only labels instead of surface parity.

> The [npm installer](https://www.npmjs.com/package/coding-quality-loop) wraps
> [the Python installer](../scripts/install.py). Check the [release provenance](https://registry.npmjs.org/-/npm/v1/attestations/coding-quality-loop@6.9.0)
> for the GitHub Actions build that produced the tarball. See [Release & pinning](#release--pinning).

The matrix rows above are the full per-host install + invoke commands; copy-paste host files live in [`examples/`](../examples/).

<details>
<summary><strong>Host wiring and hooks</strong></summary>

From a CQL checkout, replace `/path/to/project` with your project directory.

```bash
python3 scripts/install.py --host all --target /path/to/project
```

This copies the stdlib Quality Loop runtime scripts, host hook shims, `.claude/settings.json`, `.codex/hooks.json`, read-only reviewer agents, pre-commit config, and an example GitHub workflow with backups. Claude Code and Codex hooks remain advisory unless the host trusts/enables them; git hooks and CI are the portable backstop.

Release 1.6 adds first-class host wiring without making any host mandatory:

- `hosts/claude-code/settings.json` wires `SessionStart`, `PreToolUse`, and `Stop` command hooks. Shims are stdlib Python and delegate to the core CLI.
- `.claude/agents/quality-loop-reviewer.md` and `.claude/agents/quality-loop-security-reviewer.md` are read-only reviewer subagents sourced from `references/reviewer-checklists.md`.
- `hosts/codex/hooks.json` uses Codex's current project hook schema. Codex still requires hook trust review in `/hooks`.
- `hosts/git/install-git-hooks.py` and `hosts/git/.pre-commit-config.yaml` provide the universal git backstop: staged `diff-audit` blocks secrets/test weakening.
- `action.yml` and `hosts/github/quality-loop-example.yml` provide CI wiring.
- `scripts/install.py` installs host wiring idempotently and prints what is enforced vs advisory.

**Config-based model routing** — the `model_routing` section in `quality-loop.config.json` maps each model class to a real model per host. `python3 scripts/quality_loop.py setup-models --host <host>` applies it: it rewrites `model:` frontmatter for Claude Code (`.claude/agents/*.md`) and Droid (`.factory/droids/*.md`), or prints the Codex `config.toml` / Pi `/model` settings to apply. Multi-host topologies are first-class: an `agents` entry may pin a role to another harness (`{"host": "codex", "class": "strong_reasoning"}`), `main_session` declares where the implementer runs, and one `setup-models` run applies every host — print hosts (codex, pi) are labeled `PRINT-ONLY — settings not applied or verified by CQL`. Reviewer independence is enforced on the resolved model **family** across hosts (`family` field or well-known prefix; unknown ids skip; `allow_same_family` is the explicit escape hatch). Three pre-validated variants along the intelligence↔cost dial ship in [`assets/routing/`](../assets/routing/). `brief` shows the active routing per host and flags drift on file hosts. Agent files ship with `model: inherit` so they are host-neutral at rest. Route reasoning effort at **`high`**: `check-config` rejects `xhigh`/`max` unless a model-class block sets `"allow_overthink": true`, because effort is per-step, not per-task endurance — above `high`, models overthink and overspend each step. See the [model capability glossary](../references/agentic-orchestration.md#model-capability-glossary) (intelligence / taste / cost, the effort ceiling, and the escalation policy) and [config-driven model setup](../references/agentic-orchestration.md#config-driven-model-setup).

One user's personal cross-CLI setup (an external harness that overrides CQL routing) is documented — labeled as exactly that — in [`docs/cross-cli-recipe.md`](cross-cli-recipe.md#one-users-setup-not-shipped-the-agent-os-override).

A repo can opt into required edit-before-plan blocking in the canonical root config, `quality-loop.config.json`:

```json
{"enforcement": "required"}
```

(`.quality-loop/config.json` still works as a fallback for one release, with a deprecation warning.)

</details>

### Three adoption levels

- **No install** — paste the [Minimal Drop-In Prompt](../assets/prompts/drop-in-prompt.md) or a host rule file. Zero scripts, zero config. Best for trying it on one task.
- **Install** — copy the skill folder so the agent pulls `references/`, `assets/`, and the state-record schema on demand via progressive disclosure. Best for repeated use.
- **Orchestrated** — adopt `assets/quality-loop.config.example.json` and route each step to a role-based agent profile. Best for multi-agent or production setups.

---

## What's in the box

A single Agent Skill package following the open [Agent Skills specification](https://agentskills.io/specification): `SKILL.md` at the root plus optional sibling folders. **Progressive disclosure** is the core mechanism: the agent always sees the frontmatter `name`/`description`, loads the full `SKILL.md` when relevant, and pulls references/assets/scripts only when a step needs them.

```text
coding-quality-loop/
├── SKILL.md            # the skill: when-to-use, lifecycle, task classes, roles, gates
├── assets/             # templates + schemas loaded on demand (contract, plan,
│                       #   completion record, progress, context map, record schema,
│                       #   config, per-role prompt cards)
├── references/         # deep-dive docs pulled only when needed (lifecycle, orchestration,
│                       #   reviewer checklists, tool contracts, philosophy,
│                       #   the memory contract, enforcement matrix)
├── examples/           # host-native copy-paste: claude-code, codex, droid, standalone,
│                       #   advisory rules for cursor/pi, a real walkthrough, + committed live evals
├── evals/              # offline eval cases + harness that prove the gates fire (repo only, not in the npm tarball)
├── scripts/            # quality_loop*.py — six stdlib-only modules, no third-party deps
│                       #   (quality_loop_control.py is the opt-in control-plane add-on)
└── .quality-loop/      # per-project lessons memory + progress (git-diffable; grows as the agent learns)
```

Minimum tool surface: read, search, edit, shell, run tests, `git diff` / branch / commit / PR. Useful extensions include repo-map generator, AST search, browser automation, GitHub CLI, issue tracker, CI logs, Sentry/Datadog logs, read-only DB access, design docs, and MCP connectors. MCP only when context lives outside the repo, changes frequently, or should be repeatable via a tool. Suggested tool contracts are in `references/tool-contracts.md`.

Medium/high-risk and long-running work maintains a compact state record. Tiny tasks may omit it when the handoff still includes contract, evidence, and risks. Use `assets/agent-record.schema.json` as the canonical schema. The medium paper trail is **four artifacts** (eval-pinned): `assets/contract.md`, `assets/plan.md`, `assets/completion-record.md`, and `assets/progress.md` — plus `assets/context-map.md` for EXPLORE and `assets/AGENTS.template.md` for Codex installs. Decisions are recorded inline in progress bullets; commands live in the record's `commands_run`.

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

One local dashboard to monitor, observe, and learn what the agents are doing — every session, every model call with **exact token counts**, tool calls, token spend, routing, and every loop artifact (records, reviews, findings, minimality decisions, plans, escalations, delegations, memory). Shipped in v4.3.0; v5.1.0 ("Audit Trail") made the *evidence* first-class; since v6.0.0 it is an **opt-in add-on**: a default install copies and wires none of it — install it from a repo checkout with `python3 scripts/install.py --with-control-plane` (the npm tarball does not ship the control module).

```bash
python3 scripts/install.py --with-control-plane  # opt in (repo checkout only)
python3 scripts/quality_loop.py control-index    # SQLite index from transcripts + CQL artifacts
python3 scripts/quality_loop.py control-serve    # dashboard at http://127.0.0.1:4477/
```

<img src="images/control-plane.png" alt="Control plane dashboard — Overview with session, model-call, and tool-call tiles, exact input/output/cache-read token tiles and an estimated-spend tile, a tokens-by-day input+output bar chart, and a per-model breakdown table (claude-opus-4-8, claude-sonnet-4-6) with calls, in/out tokens, cache read, and est. USD" width="900">

**v5.1.0 audit trail.** Delegation lineage is reconstructed at query time: the orchestrator appends one line per hand-off to `.quality-loop/delegations.jsonl`, and the index joins each to the role→session→tokens it actually ran in — nothing is stored as a join. Review **findings are first-class**, each carrying its own severity + text + reviewer, so the loop's most valuable proof is queryable, not just counted. A **per-task audit timeline** (`/api/task`, or the `control-report --task-id` CLI that prints the same bundle as markdown or JSON) ties findings, delegations, verdicts, minimality rung, and linked-session spend to the sessions that produced them. `/api/metrics` aggregates loop KPIs (evidence rate, escalations, repair attempts, verdict/severity/rung shares) live from the index. Tool-call targets are run through the memory redactor before storage, so a secret typed at the prompt becomes `[REDACTED]` even when it straddles the 200-char truncation. The revamped dashboard adds Delegations / Tasks / Metrics views alongside the existing ones.

<img src="images/control-plane-task-timeline.png" alt="Control plane task-audit view for task v5-docs-overhaul — header tiles for model calls, input/output tokens, findings (6), and delegations (3) over a single chronological timeline that interleaves delegations (implementer, validator, simplicity_reviewer), the minimal_new_code minimality rung, review findings by severity, and tool events: the per-task audit trail tying findings, delegations, verdicts, and spend to the sessions that produced them" width="900">

It is an **index over evidence, never a gate**: a disposable SQLite cache under `.quality-loop/control/` (self-gitignored, excluded from attestation) rebuilt from sources of truth — host transcripts and loop artifacts. Local-only by construction: stdlib `http.server` hard-bound to `127.0.0.1`, GET-only API, zero dependencies, no conversation bodies stored beyond a 160-char title line and truncated tool targets. Spend is reported in tokens; USD appears only if you supply your own `control_plane.prices` — no vendor price data ships. Opt-in hooks (`control_plane.enabled`) record session start/end and autostart the server; the ingest path always exits 0, so a broken observability plane can never break a session. **40 add-on cases** pin the whole surface (kept out of the core gate-case headline because the add-on is not installed by default). See [`docs/control-plane.md`](control-plane.md).

---

## FAQ

**Does this slow the agent down?** Only where slowness buys trust. Ceremony scales with risk: a typo runs the smallest possible loop with no mission artifacts; the full loop is reserved for work whose blast radius justifies it.

**Does it actually run my tests?** Yes, when you allowlist the exact recorded command. `verify` re-executes pass-labeled commands, and for medium+ changes with proposed tests it also requires the proving command to fail against old source plus those tests. It is not a sandbox or a replacement for CI; it runs repo-defined commands with your local permissions.

**Is the independent review really independent?** The checker enforces a distinct, named reviewer in fresh context who did not patch the code, and it rejects a same-family review when actual model-family evidence is recorded. A medium task may declare a loud `REVIEW NOT INDEPENDENT` fallback with a reason when only one family is available; high-risk work may not. Session identity and freshness are still self-attested, not cryptographic.

**Do I need the Python helper?** No. The loop works as pure instructions. The helper is an optional, stdlib-only accelerator for teams that want runnable record gates.

**Will it work with my agent?** If it loads `SKILL.md` or accepts a system prompt, yes. Claude Code, Codex, Droid, and standalone runtimes are covered with installable files; Cursor and Pi get advisory rules recipes (instructions without the hook runtime).

**Does it remember across sessions?** Optionally, yes. With [project memory](#project-memory) enabled, distilled lessons persist per-project and are recalled, budget-capped, at the start of the next task, so the agent stops relearning the same thing. It is advisory, stdlib-only by default, and redacts secrets before writing.

---

## Release & pinning

<details open>
<summary><strong>Treat skills like dependencies</strong></summary>

- **Inspect before you install.** Read `SKILL.md` and `scripts/quality_loop.py` — no hidden
  network access, no build step; the helper is stdlib-only.
- **Pin for team use.** Install from a tagged release or a pinned tree SHA, not a moving branch.
  The packaged version is in `SKILL.md` frontmatter (`metadata.version`) and [`CHANGELOG.md`](../CHANGELOG.md).
- **Standalone skill.** With GitHub CLI, use
  `gh skill install zaingz/coding-quality-loop skills/test-integrity-gate --pin v6.9.0 --agent codex --scope project`.
  Review the files before use. This installs the standalone reader. Use the
  npm or Python installer for project hooks.
- **Release checklist.** Match the npm version, root skill, marketplace,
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
