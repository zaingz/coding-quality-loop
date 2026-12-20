# Choose models for a project

Start with **balanced** when both tools are available. Choose models your account can
actually run. These are routing suggestions checked on 20 December 2026. They are
neither benchmarks nor guarantees about cost.

| Preset | Map | Plan | Implement in Claude Code | Review in Codex |
| --- | --- | --- | --- | --- |
| [balanced](balanced.json) | Haiku 5.5 | Opus 5.5 | Sonnet 5.5 | GPT-6.2 Sol |
| [max-intelligence](max-intelligence.json) | Sonnet 5.5 | Fable 5.2 | Fable 5.2 | GPT-6.3 Astra |
| [max-throughput](max-throughput.json) | Haiku 5.5 | Sonnet 5.5 | Sonnet 5.5 | GPT-6.1 Terra |

Confirm the exact IDs in the JSON against the [Claude catalog](https://platform.claude.com/docs/en/models/overview)
and [Codex catalog](https://developers.openai.com/codex/models/). The presets use low
effort for mapping and high for the remaining roles. Project routing caps effort at high.

## Apply a preset

1. Install the Claude Code and Codex integrations. If you have no project config, copy
   `assets/quality-loop.config.example.json` to `quality-loop.config.json`.
2. Replace the entire `model_routing` value in that file with the contents of one
   preset. Keep your project's other settings intact.
3. From the project root, check the pairing and preview the changes.

```sh
python3 scripts/quality_loop.py check-config quality-loop.config.json
python3 scripts/quality_loop.py setup-models --dry-run
```

Expect `verified (claude vs gpt)`. A skipped check means the declared models could
not establish independence. For a private model ID, declare its actual `family`.
The same family cannot review its own work.

4. Run `python3 scripts/quality_loop.py setup-models`. This updates the
   [Claude agent files](https://code.claude.com/docs/en/sub-agents#choose-a-model).
   Select the implementation model in the main Claude session yourself.
5. Save each printed [Codex agent](https://developers.openai.com/codex/agent-configuration/subagents/#custom-agents)
   in its indicated `.codex/agents/*.toml` file. The parent session controls permissions.
   Run review in a fresh, read-only session. Record the models actually used.

`python3 scripts/quality_loop.py brief` checks file-based routing for drift.
Printed settings remain unverified until you check them in the host.
