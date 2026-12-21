---
name: coding-quality-loop
description: "Use when changing behavior or fixing a bug to catch a plausible wrong fix and verify what must keep working."
license: MIT
metadata:
  author: zaingz
  version: "8.0.0"
---

What wrong fix
would pass the
obvious test?
Pick a real example
that exposes it.

At a cutoff, check
just below,
exactly on it
and just above.

Make the smallest
safe change.
Show what failed
before, what passes
now, what still
works and what you
couldn't verify.
