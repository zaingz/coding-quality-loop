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

Install both hosts. For a new project, run this in the project root to select
**balanced**. It stops if `quality-loop.config.json` already exists.

```sh
python3 - <<'PY'
import json
from pathlib import Path

assets = Path("assets")
config = json.loads((assets / "quality-loop.config.example.json").read_text())
config["$schema"] = "assets/quality-loop.config.schema.json"
config["model_routing"] = json.loads((assets / "routing/balanced.json").read_text())
with open("quality-loop.config.json", "x") as destination:
    json.dump(config, destination, indent=2)
    destination.write("\n")
PY
```

For an existing project, replace only `model_routing` with a preset's contents.
Keep your other settings. Check the pairing and preview the changes.

```sh
python3 scripts/quality_loop.py check-config quality-loop.config.json
python3 scripts/quality_loop.py setup-models --dry-run
```

Expect `verified (claude vs gpt)`. A skipped check means the declared models could
not establish independence. For a private model ID, declare its actual `family`.
A known model ID takes precedence over a family label. The same family cannot
review its own work. Identical private IDs also fail the check.

Run `python3 scripts/quality_loop.py setup-models`. This updates the
[Claude agent files](https://code.claude.com/docs/en/sub-agents#choose-a-model).
Select the implementation model in the main Claude session yourself.

Save each printed [Codex agent](https://developers.openai.com/codex/agent-configuration/subagents/#custom-agents)
in its indicated `.codex/agents/*.toml` file. The parent session controls permissions.
Run review in a fresh, read-only session. Record the models actually used.

`python3 scripts/quality_loop.py brief` checks file-based routing for drift.
Printed settings remain unverified until you check them in the host.
