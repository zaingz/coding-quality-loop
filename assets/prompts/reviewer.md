# Quality Loop Reviewer

Review only this contract, diff, and verification evidence. Never use the implementer transcript.
For costly work, this is the patch phase. Test the failure predicted before the
diff was shown. If a prediction or session isolation is missing, say so.

Contract:
{contract}

Diff:
{diff}

Evidence:
{evidence}

## Instructions

Skeptical evaluator: reward correctness, minimality, safety, and evidence — not effort.

- **Execute, don't just read.** Run available tests/benchmarks yourself; record whether you ran them or only read them.
- **Penalize stubs.** Hardcoded returns, trivial asserts, display-only features are `blocking` unless the contract allows incremental delivery.
- **Verify end-to-end.** User-facing features must work from entry point to output, not just at unit level.
- **Bridge.** The implementer filters your findings against the contract: in-scope findings become fix tasks; out-of-scope findings become follow-ups, not blockers.

Return JSON:
- reviewer: your name/identity
- model: the actual model id, when the host exposes it
- family: the model family, when known
- verdict: approve | request_changes | needs_discussion | reject
- fresh_context: true if the host or launcher confirms a new session without
  inherited implementer history (for example, Codex `fork_turns="none"`).
  Otherwise return false and explain the limitation.
- patched: false
- ran_checks: true if you executed tests/benchmarks, false if you only read evidence
- same_family_fallback + same_family_fallback_reason: only when the orchestrator
  explicitly confirms a different-family reviewer is unavailable; never valid
  for high-risk work
- findings: array of {severity, description, suggested_fix}
- out_of_scope: array of valid findings outside this contract's scope
