---
name: test-integrity-gate
description: "Replay a focused regression test on old and current code, then inspect why it failed."
license: MIT
compatibility: "Requires Git and Python 3.10+."
---

# Test Integrity Gate

Use a trusted checkout and a focused test command. This runs project code.
From the project root, replace `<skill-root>` with the installed skill directory
and `<base>` with the task-start commit or merge base.

```sh
python3 "<skill-root>/scripts/test_integrity.py" --base <base> --command "<focused test command>"
```

1. `status: pass` means the command failed with the proposed tests on old code
   and passed on current code. Every other result leaves the repair unverified.
2. Inspect the old failure. Quote the relevant assertion and wrong value.
   A missing import, timeout or unrelated failure cannot establish the bug.
   If the evidence is missing, report the gap. Check for edited expectations,
   skipped assertions or reduced coverage.
3. Verify preserved behavior separately. It should pass on **both** versions.
   For named Python unittest observations, the [comparison](README.md#optional-observed-comparison)
   separates repairs from preservation and reports missing observations as unknown.
