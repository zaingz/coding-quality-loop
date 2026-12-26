# Local dashboard

In the project you want to inspect, start the server and open the address it prints.

```sh
npx coding-quality-loop@8.0.0 dashboard
```

The default is [127.0.0.1:4477](http://127.0.0.1:4477/). Use `--port 4478` to
change it. Ctrl+C stops the foreground server. Starting the dashboard explicitly
indexes this project even when background hooks are off. It never changes
a verdict or approves a release.

The server uses the numeric loopback address directly, so a slow hostname
lookup cannot delay startup. `python3 evals/run_control_evals.py` checks
the bind with name resolution disabled and verifies the health endpoint.

![Project activity, daily tokens and each model’s share of output](images/control-plane.jpg)

The screenshots use synthetic activity. The comparison comes from the
[Undo demo](outcomes.md#try-a-real-change).

## Recreate the Undo report

From a CQL checkout on macOS or Linux with Git, Python 3.10+ and Node.js 22+,
run this in a terminal. The demo creates disposable projects and installs
the helpers in those copies. The dashboard indexes the example project.

```sh
work=$(mktemp -d)
python3 examples/comparison/demo.py --out "$work/demo"
cd "$work/demo/undo"
echo "$work/demo/undo.json"
npx coding-quality-loop@8 dashboard
```

Open the address printed by the last command. Choose **Outcomes → Open report**
and select the `undo.json` path printed above it. On macOS press **⌘⇧G**
in the file picker to paste the path. The first comparison shows the preview
at 10,000 ms. Expand the same row in the second comparison to see no push
through 13,000 ms. Stop the server with Ctrl+C.

## Open an outcome report

In a disposable project with a [pinned agreement](outcomes.md), choose a trusted
base and run the reviewed checks without credentials. The comparison executes
project code and requires Git, Python 3.10+ and POSIX process groups.

```sh
npx coding-quality-loop@8.0.0 compare --base origin/main --output ../review.json
```

In **Outcomes**, choose **Open report** and select `review.json`. The report
stays in the tab. Reading it runs no commands and uploads nothing. Clear the
report or reload to discard it. A file can be edited. Check the revision IDs
and replay from trusted source before relying on it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/control-plane-outcomes-dark.jpg">
  <img src="images/control-plane-outcomes.jpg" width="830" alt="A push at 10,000 ms contradicts the promise even though chat cancellation worked.">
</picture>

## Trace a task

**Tasks** combines the live `.quality-loop/agent-record.json` and archived
`docs/records/*.json` by task ID. Archived status takes precedence. Open a task
to see the plan, findings, reviews and sessions in time order. Independent
and security verdicts remain separate, including when they disagree.

![Undo task with a blocking finding and two different reviews](images/control-plane-task-timeline.jpg)

**Delegations** reads [one JSON line per hand-off](../references/agentic-orchestration.md)
from `.quality-loop/delegations.jsonl`. Record the full worker `session_id`.
A missing ID or a session outside the index stays unlinked. A follow-up in
the same session counts usage once, against the first hand-off. Use distinct
sessions to attribute spend to distinct tasks.

![Delegations with recorded session links](images/control-plane-delegations.jpg)

**Metrics** aggregates recorded commands, reviews, findings, repair attempts
and escalations. Repair totals sum the `repair_attempts` field on task records.
Attempts listed in escalations stay separate. A command count alone cannot establish whether the checks
passed or exercised the intended behavior.

![Recorded evidence, reviews, findings and usage by role](images/control-plane-metrics.jpg)

**Model routing** shows the [declared roles](../assets/routing/README.md) and
flags missing or mismatched role files for file-based hosts. Apply Codex
settings manually. Check the session to see which model actually ran.

## Read token and cost totals

The index reads Claude Code and Codex transcripts for this project, including
linked worktrees. Droid wrapper runs are events with no token counts.
To keep memory use down, the index processes one line at a time and leaves
an unfinished line for the next refresh. For other projects' Codex files,
it checks only the session header and a short prefix for changes. Linking
a worktree or explicitly indexing all projects rechecks which files belong.
Older indexes could skip messages added while another project was out of
scope. On upgrade, the index rereads each previously indexed Codex file
once when it next comes into scope.

Synthetic messages and repeated Codex cumulative counts add no usage. Input
excludes cache reads and writes. For example, 12,000 Codex input tokens with
4,000 reads and 7,000 writes leave 1,000 ordinary input tokens.

No prices ship with CQL. Set `control_plane.prices` in `quality-loop.config.json`
by **exact model ID** in USD per million tokens. This example uses fictional
rates for the calculation above plus 200 output tokens.

```json
{
  "gpt-6.2-sol": {
    "input_per_mtok": 10,
    "output_per_mtok": 20,
    "cache_read_per_mtok": 1,
    "cache_creation_per_mtok": 15
  }
}
```

The estimate is $0.123. Omit a rate for any category in use and the affected
row and combined total have no dollar estimate. Zero is a valid rate.
Incomplete transcripts, context reuse and host accounting can affect totals.
Consult your provider for billing.

## Local storage and privacy

- The server binds only to `127.0.0.1` and accepts local Host headers. The API
  is read-only. Any process with local access to the port can read it.
  Avoid forwarding it to other machines.
- The SQLite index in `.quality-loop/control/` writes its own `.gitignore`.
  It can include titles, paths, tool targets, findings, plans and brief summaries.
  Recognized secrets in tool targets are redacted before truncation.
  Inspect screenshots and reports before sharing. Keep sensitive material out
  of records and the delegation ledger.
- `control_plane.retention_days` defaults to 90. Indexing prunes dated rows,
  leaving source files intact. Upgrading from schema 8 preserves hook events
  and rereads available Codex usage. Other incompatible caches export events
  to `events-backup-schema<N>.jsonl` before rebuilding. Back up events before
  deleting an index. Transcripts cannot recreate them.
- `init` does not enable collection. For automatic session events, install
  from source with `python3 scripts/install.py --host claude-code --with-control-plane --target /path/to/project`
  or choose Codex. Set `control_plane.enabled` in the project config. Set
  `autostart` to start the server on session start. Event logging failures
  do not block a session. Check `ingest-errors.log` for diagnostics.

## Inspect and verify

In a source checkout or a project with the dashboard installed, run
`python3 scripts/quality_loop.py` followed by one of these commands.

| Command | Result |
|---|---|
| `control-index` | Refresh the index. Only use `--all-projects` if you intend to mix project data. |
| `control-serve` | Run the dashboard and JSON API. |
| `control-status --json` | Check database path, counts, zero-usage warnings and server state. |
| `control-stop` | Stop the running server. |
| `control-report --task-id ID` | Inspect a task timeline. Add `--json` for structured output. |
| `control-report --review-yield` | Count findings and resolutions from live and archived records. |
| `control-report --arm-costs --since TS` | Export session tokens and durations after an ISO timestamp. |

GET endpoints include `/healthz`, `/api/overview`, `/api/sessions?limit=`,
`/api/session?id=`, `/api/spend?by=model|day|session|agent`, `/api/records`,
`/api/memory`, `/api/events?limit=`, `/api/routing`, `/api/delegations`,
`/api/task?task_id=` and `/api/metrics`. Run `python3 evals/run_control_evals.py`
from the checkout to reproduce the **41 add-on cases**.
