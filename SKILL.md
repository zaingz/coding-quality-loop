---
name: coding-quality-loop
description: "Use when changing behavior or fixing a bug to choose a revealing example and verify the result where the user experiences it."
license: MIT
metadata:
  author: zaingz
  version: "8.0.0"
---

Find one real example where two
plausible solutions disagree.
Use my request to decide what should
happen. Ask if a trade-off is open.

Make the smallest safe change.
Check what the user gets and what
must keep working. For a bug, show
the same check fail for the right
reason before the fix and pass after.

Show expected vs actual and what
you couldn't verify.
