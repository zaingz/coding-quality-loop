# Architecture

[Use the prompt](../README.md#try-it-on-one-task) · [Choose a check](comparison.md) · [Installed workflow](guide.md)

## Three layers

### 1. The prompt

The [plain text](../assets/prompts/drop-in-prompt.md) is the complete default.
The [portable skill](../SKILL.md) wraps it in discovery metadata.
The [npm CLI](../packages/npm/src/cli.mjs) reads it from the package without
probing a host, starting Python or touching the project. The [delivery tests](../evals/run_delivery_evals.py)
check every copy, including the public README and editor examples.

No agent, record, project discovery or Git history is needed to print it.
Your own agent and tests do the work. If a teammate needs to compare observed
results across commits, [comparison](outcomes.md) also runs without hooks.

### 2. Executable gates

The optional `scripts/quality_loop.py` CLI uses only the Python standard library. It checks records, diffs and commands. You still decide whether each example measures the right behavior.

Core commands and edit hooks skip the optional dashboard import. To check,
run `python3 -X importtime scripts/quality_loop.py scan-text --stdin </dev/null`
in a full checkout. The import trace should omit `quality_loop_control`.
Top-level `--help` still lists the installed dashboard commands.

| Command | What it enforces |
|---|---|
| `verify-gates` | Reads the state record. Confirms every recorded field is present, well-formed, and non-empty. Rejects bare booleans, empty strings, and nonexistent paths. At medium+ risk, every acceptance criterion must be an object whose `proving_command` matches a pass-labeled recorded command; `blocked` command rows need a non-empty `reason`. Blocking findings print as `error:`, advisories as `note:`. |
| `verify-gates --against-diff` | Adds diff-grounded checks against the real `git diff`: phantom completion, scope integrity, diff-derived risk floor, bugfix-test co-presence, net test-declaration/assertion loss, and stale review hashes. |
| `verify` | Checks record, diff, command results and criterion coverage. A named `--base` must resolve. [Automatic selection](../references/tool-contracts.md) keeps committed work visible. An invalid base stops replay. |
| `diff-audit` | Scans the diff (or `--staged` for pre-commit) for possible secrets, dependency edits, migrations, oversized changes, and test weakening. Flags untracked files too. |
| `run-evidence` | Re-executes recorded pass commands from the record's allowlist. `--red-green` replays a red_green command in a worktree at base and HEAD. Replay drains both pipes within the command deadline, discards stdout and reports status, timeout and a redacted tail from the last 2,000 characters of stderr. A timeout stops the process group on macOS and Linux and the direct process on Windows. A deliberately detached process can survive. Check with `python3 evals/run_reality_evals.py`. |
| `attest-review` | Embeds a recomputed diff hash so a review verdict cannot silently outlast the diff it approved. |
| `render-prompt` | Renders `assets/prompts/reviewer.md` or `security-reviewer.md` with `{contract}`/`{diff}`/`{evidence}` substituted from a record — pipe its stdout to the reviewing CLI. |
| `scan-text --stdin` | Secret-scan-as-a-service, for hook shims and paste boxes. |
| `check-record` | Structural lint of a state record against `assets/agent-record.schema.json`. The record's state machine is the `status` field; a legacy `phase` field is tolerated and ignored. |
| `check-config` | Structural lint of the root `quality-loop.config.json` against `assets/quality-loop.config.schema.json`, including reviewer family heterogeneity. |
| `eval-cases` | Runs offline eval cases that pin task-class, risk-tier, gate, security-reviewer, completion-record, and right-size-gate logic. |
| `memory-recall` / `memory-commit` / `memory-prune` / `memory-status` | Read-only budget-capped lesson recall, distillation with provenance and `--outcome` feedback, and store housekeeping. |
| `init-record` / `brief` / `setup-models` | Housekeeping and reporting. `init-record` scaffolds the record and the run-evidence allowlist. |
| `control-index` / `control-serve` / `control-status` / `control-stop` / `control-ingest` / `control-report` | The opt-in control-plane add-on (`install.py --with-control-plane`). Registered only when `quality_loop_control.py` is present; absent from `--help` otherwise. |

These commands are **portable and stdlib-only**. They complement CI, tests, scanners, and
human review; they do not replace them. The runtime dependency count is zero.

On Claude Code, the **Stop hook runs the `verify` umbrella** (evidence re-execution and
AC coverage included) when the record is at a terminal status (`package`/`done`);
non-terminal dirty-tree stops run `verify-gates --against-diff`. The PreToolUse hook
denies direct edits to gate scripts, hook wiring, config and install manifest.
The active
record is deliberately not edit-denied — the lifecycle mutates it continuously; its
integrity comes from the freshness hash, `verify`'s re-execution, and the CI anchor.

### 3. Multi-agent roles (the loop)

The loop narrative groups work into three phases — **PLAN → EXECUTE → REVIEW** — each closed by its own verification gate before the next may start. The phases are presentation; the enforced state machine is the record's `status` field walking the nine sub-steps (`INTAKE`, `EXPLORE`, `MINIMALITY_GATE`, `PLAN`, `IMPLEMENT_SLICE`, `VERIFY`, `REVIEW`, `PACKAGE`, `RETROSPECT`), which stay valid as machine names in every record and config. Each step can run as a different agent, model, or tool profile, mapped by **role** rather than vendor:

<div align="center">
<img src="images/art/loop-phases.png" alt="The loop — a circular flow through PLAN, EXECUTE, and REVIEW, each closed by a check-mark gate." width="420">
</div>

The canonical role table (responsibilities, profile mapping, independence) lives in
[`references/agentic-orchestration.md` §Role architecture](../references/agentic-orchestration.md#role-architecture).

Start simple: **one implementer + one independent validator + deterministic policy hooks.**
Add specialists only when risk justifies the coordination cost.

## The state record

Non-trivial work carries a small JSON record that flows through the state machine and
gets checked at each gate. Its shape is pinned by [`assets/agent-record.schema.json`](../assets/agent-record.schema.json); the canonical worked example — a complete record that passes `check-record` and `verify-gates` on a clean checkout — is [`examples/walkthrough/agent-record.json`](../examples/walkthrough/agent-record.json).

The review verdict enum is pinned to `approve | request_changes | needs_discussion |
reject`, and `ran_checks` records whether the reviewer actually executed checks.

The record is not a document written for humans; it is the substrate the gates check
against. The four-artifact paper trail for the human-authored parts — `contract.md`,
`plan.md`, `completion-record.md`, `progress.md` (plus `context-map.md` for EXPLORE) —
lives under `assets/`.

## Host integrations

Host setup is explicit. Templates live under `hosts/`, separate from any local
settings. The Claude installer copies [the full workflow](../hosts/claude-code/installed-skill.md)
to the target as `SKILL.md` with its references. The repository root skill stays short.

The same package drops cleanly into every major agent host:

| Host | Load surface | Enforced via |
|---|---|---|
| **Claude Code** | `.claude/skills/coding-quality-loop/` or `~/.claude/skills/` | Skill loader + `.claude/settings.json` hooks (`SessionStart`, `PreToolUse`, `Stop`) |
| **Codex** | Managed section in `AGENTS.md` | `.codex/hooks.json` after user trust |
| **Droid (Factory)** | `.factory/droids/*.md` | Custom droids per role |
| **Cursor** (advisory rules only, no runtime) | `.cursor/rules/*.mdc` | Rule loader; no hooks |
| **Pi** (advisory rules only, no runtime) | `~/.agents/skills/` or in-repo `.agents/skills/` | Skill loader + `/model` per role; no hooks |
| **Standalone** | `assets/quality-loop.config.example.json` | `scripts/quality_loop.py` gates |

Install from the target project root with `npx coding-quality-loop@8 init`.
The installer tracks files and hook groups in `.quality-loop/install-manifest.json`.
Use `npx coding-quality-loop check` to verify them and `npx coding-quality-loop remove`
to undo the installation. The [local dashboard](control-plane.md) runs on demand
with `npx coding-quality-loop dashboard`. Automatic event recording requires
the source installer and project consent.

## Data flow

The three phases group the nine sub-steps like this:

```mermaid
flowchart LR
  A[User goal] --> P{{PLAN<br/>INTAKE · EXPLORE · MINIMALITY_GATE · PLAN}}
  P -->|verify| E{{EXECUTE<br/>IMPLEMENT_SLICE · VERIFY}}
  E -->|verify| R{{REVIEW<br/>REVIEW · PACKAGE · RETROSPECT}}
  R -. lessons .-> A
  E --> G{{policy_guard<br/>hooks fire?}}
  G -- block --> E
```

Zooming into the sub-steps within each phase:

```mermaid
flowchart LR
  A[User goal] --> B[INTAKE<br/>task contract]
  B --> C[EXPLORE<br/>context map]
  C --> D[MINIMALITY_GATE<br/>smallest rung]
  D --> E[PLAN<br/>slices + evidence]
  E --> F[IMPLEMENT_SLICE<br/>diff + tests]
  F --> G[VERIFY<br/>run + record evidence]
  G --> H{{policy_guard<br/>hooks fire?}}
  H -- pass --> I[REVIEW<br/>fresh context, distinct model]
  H -- block --> F
  I --> J[PACKAGE<br/>completion record + PR]
  J --> K[RETROSPECT<br/>durable harness change]
  K -. lessons .-> B
```

The **right-size gate runs twice**: once at `MINIMALITY_GATE` to pick the smallest
approach, and again at `PACKAGE` (via `verify-gates --against-diff`) to confirm nothing
crept in. Minimal diff is not minimal architecture: collapsing a multi-feature medium
task into one monolithic file is under-fanned modularity, not minimality.

The `verify` umbrella command closes each phase with the smallest sufficient check:
record-shape gates, diff-grounded reality checks, evidence re-execution, and
AC-to-command coverage. It fails if any constituent section fails and always emits a
single unified report.

## Memory (optional)

If enabled, a tiny per-project ledger of distilled lessons is recalled at `INTAKE` and
committed at `RETROSPECT`. See [`references/memory.md`](../references/memory.md) for the
contract; [`docs/memory.md`](memory.md) for a quick visual overview.

## What is portable, what is host-specific

| Portable | Host-specific |
|---|---|
| `SKILL.md`, `references/`, `assets/`, `examples/` | `.claude/settings.json`, `hosts/codex/hooks.json`, `.factory/droids/*.md` |
| `scripts/quality_loop.py` (stdlib only, no host imports) | `scripts/install.py --host <name>` per-host wiring |
| The state-record schema and gate CLI | Native subagent invocations, host-specific model IDs |
| Git hooks (`hosts/git/`) and CI (`action.yml`, via the `verify` umbrella) | Host session lifecycle hooks |

The design goal is that the same skill works everywhere; the gates work the same way
everywhere; and if a host disappears tomorrow, the loop still ships changes.

## Related

- [Full workflow](../hosts/claude-code/installed-skill.md) — task classes, roles and gates
- [`references/lifecycle.md`](../references/lifecycle.md) — step-by-step operating model
- [`references/agentic-orchestration.md`](../references/agentic-orchestration.md) — role → host wiring
- [`references/philosophy.md`](../references/philosophy.md) — why the loop looks like this
- [`docs/comparison.md`](comparison.md) — which checks to use and why
