# Coding Quality Loop (Droid)

For the prompt alone, use [the plain text](../../assets/prompts/drop-in-prompt.md)
in your request. The role files here are **optional**. They do not install
Claude Code or Codex hooks or verify reviewer independence.

## Install

From your project root, review `npx coding-quality-loop@8 init --host droid --dry-run`.
Remove `--dry-run` to install the role files.

## Role wiring

The main session is the **implementer** (single-threaded writes). Read-only
roles run as separate droids with fresh context:

| Role | Droid | Model class | When |
|---|---|---|---|
| context mapper | `quality-loop-context-mapper` | cheap/fast | EXPLORE |
| planner | `quality-loop-planner` | strong-reasoning | MINIMALITY_GATE + PLAN |
| reviewer | `quality-loop-reviewer` | strong-reasoning (fresh session) | REVIEW |
| security reviewer | `quality-loop-security-reviewer` | strong-reasoning (fresh session) | risk boundaries only |

## Model routing

Each droid ships with `model: inherit` (host-neutral at rest). To wire real
models, fill the `model_routing` section in `quality-loop.config.json` and run:

```bash
python3 scripts/quality_loop.py setup-models --host droid
```

This rewrites each droid's `model:` frontmatter to the configured Factory model
id from your Factory model picker (or `custom:<id>` for your own provider) and sets `reasoningEffort:` (`low`/`medium`/`high`) where configured. The
`assets/quality-loop.config.example.json` profiles are the canonical
role-to-model-class mapping; the droid frontmatter is the Droid-native
expression of the same routing data. Run `brief` to see the active routing and
detect drift.
