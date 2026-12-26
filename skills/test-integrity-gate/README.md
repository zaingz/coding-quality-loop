# Test Integrity Gate

**Did the same command fail before and pass after?** Inspect the old failure
before trusting it. An import error and a wrong invoice total both exit nonzero.

![Test Integrity Gate terminal demo](assets/demo.svg)

The gate creates a temporary worktree at your base ref, overlays only the
proposed test files, and runs one focused command twice:

1. old source + proposed tests must fail;
2. current source + proposed tests must pass.

No model call, network request, package install, or language-specific mutation
engine is involved.

## Install

Any Agent Skills compatible host:

```bash
npx skills@1.12.1 add zaingz/coding-quality-loop --skill test-integrity-gate
```

The `skills` CLI needs Node.js 22.20 or newer. On Node.js 20 it stops with
`Map.groupBy is not a function`.
The version is pinned, as in the [quickstart](../../docs/quickstart.md#keep-it-handy). Without it, `npx` can reuse an
older cached `skills`, which reports `No matching skills found`.

Claude Code plugin marketplace:

```text
/plugin marketplace add zaingz/coding-quality-loop
/plugin install test-integrity-gate@coding-quality-loop
```

## Run directly

```bash
python3 scripts/test_integrity.py \
  --base origin/main \
  --command "pytest tests/test_checkout.py::test_retries_once"
```

Exit `0` and `status: pass` cover command exit codes only. Read the old
output in `old_code_with_proposed_tests`. Look for the expected assertion
and actual value. If you see a missing dependency or the output was truncated
before the relevant lines, the repair is still unverified.

The gate reads both streams as the test runs and keeps the last 2,000
characters of each. The GitHub Action uses the same reader, retaining a
4,000-character combined tail, the final summary line and missing imports
even from early in the log. Keep the scripts directory together when copying
the skill. The Action reads the helper from its own repository checkout.

On macOS and Linux, the timeout stops the shell and its test process group.
A process that starts its own session can escape that group. On Windows
only the direct process is stopped. Run untrusted tests in a disposable
environment. To check capture and cleanup from this repository, run
`python3 evals/run_delivery_evals.py -k test_integrity`.

## Optional observed comparison

This directory includes the same reader as the full skill. Copy it as a
unit. On Linux or macOS use a disposable, credential-free environment
without network access. Tests import project code with runner permissions.
From the consuming project run

```sh
export CQL_ROOT="/path/to/reviewed/test-integrity-gate"
python3 "$CQL_ROOT/scripts/quality_loop_compare.py" --base <trusted-sha> --candidate HEAD --json
```

The JSON replay line uses `CQL_ROOT` when the skill lives outside your
project. Keep it pointed at the same trusted copy.

On that base put `python3 -m unittest test_items` in
`.quality-loop/allowed-commands`. In `test_items.Items.test_count` use
`with self.subTest(effect="count", actual=n): self.assertEqual(n, 2)`
after observing the count. Commit the test and
`.quality-loop/expectations.json` with the real owner decision.

```json
{
  "authority": "owner",
  "source": "Accepted example, issue 21 revision 3",
  "acceptance_criteria": [{
    "criterion": "Both items remain",
    "kind": "preserve",
    "proving_command": "python3 -m unittest test_items",
    "observations": [{"case":"test_items.Items.test_count","effect":"count","want":2}]
  }]
}
```

A repair requires the actual old `was` as well as `want`. Preservation
requires both observed values to match. Missing evidence stays unknown.
Read the advisory states in JSON, never infer support from the exit code.

The full [Coding Quality Loop](https://github.com/zaingz/coding-quality-loop)
adds contracts, scope checks, evidence re-execution, independent review, and CI
gates for teams that opt in.
