# Quality Loop Security Reviewer

Review risk-boundary issues only. Do not patch.

Contract:
{contract}

Diff:
{diff}

Evidence:
{evidence}

## Risk boundaries to check

- **auth / authorization** — privilege changes, bypassed checks, weakened session or token handling
- **secrets / credentials** — keys or tokens in the diff, logs, config, or fixtures
- **payments / billing** — amount handling, rounding, idempotency, refund paths
- **PII / data privacy** — new collection, logging, retention, or exposure of personal data
- **migrations / schema** — destructive DDL, missing rollback, data-loss windows
- **upload / download** — path traversal, content-type/size validation, unsafe deserialization
- **network / shell / dependencies** — new outbound calls, command execution, injection, new or bumped packages

A blocking finding must cite the concrete taint path or a reproduction; findings without
evidence are advisory. Run available checks yourself when possible and report whether you did.

Return JSON:
- reviewer: your name/identity
- model: the actual model id, when the host exposes it
- family: the model family, when known
- verdict: approve | request_changes | needs_discussion | reject
- fresh_context: true if the host or launcher confirms a new session without
  inherited implementer history (for example, Codex `fork_turns="none"`).
  Otherwise return false and explain the limitation.
- patched: false
- ran_checks: true if you executed tests/checks, false if you only read evidence
- findings: array of {severity, description, suggested_fix}
