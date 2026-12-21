# Coding Quality Loop

[Install the skill](https://github.com/zaingz/coding-quality-loop#user-content-quickstart) for
everyday use or [see the full harness](https://github.com/zaingz/coding-quality-loop#user-content-full-harness)
for repeatable checks and independent review. To try the idea once, paste this
under a bug report in any coding agent.

```text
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
```

To print the same prompt in a terminal, use Node.js 22+.

```sh
npx coding-quality-loop@8
```

No project setup, Python, Git, or model account required to print it.
[Try the two-digit puzzle](https://github.com/zaingz/coding-quality-loop#user-content-the-two-digit-puzzle)
or [watch Undo fail](https://github.com/zaingz/coding-quality-loop#user-content-six-tests-pass-the-message-still-gets-through).

**Upgrading from v7?** The bare command used to start setup. Scripts that
install CQL must now say `init`. For the Git pre-commit hook, opt in with
`add git`. Running the prompt leaves existing installations alone.

## When a teammate needs to rerun your evidence

For projects with [agreed Python unittest examples](https://github.com/zaingz/coding-quality-loop/blob/main/docs/outcomes.md),
compare two commits without installing any hooks. This runs project code.
Use a disposable checkout with reviewed tests, synthetic data and no credentials.

```sh
npx coding-quality-loop@8 compare --base origin/main
```

Check each reported outcome. Missing observations stay unknown.
The report is advisory.

## When your team wants hooks

Use Python 3.10+, Git and a clean project. Preview the changes first.

```sh
npx coding-quality-loop@8 init --host codex --dry-run
npx coding-quality-loop@8 init --host codex
npx coding-quality-loop@8 check
```

Choose `claude-code` for Claude Code. Review your changes, the hook permissions
and [reviewer setup](https://github.com/zaingz/coding-quality-loop/blob/main/docs/quickstart.md)
before committing. To add the Git hook separately, use `npx coding-quality-loop@8 add git`.

To uninstall, preview with `npx coding-quality-loop@8 remove --dry-run`, then
run it without `--dry-run`. Keep recorded backups and save any local changes
to installed scripts first. Removal can restore backups over your edits.

[All commands](https://github.com/zaingz/coding-quality-loop/blob/main/docs/guide.md)
· [Examples](https://github.com/zaingz/coding-quality-loop/tree/main/examples)
· [MIT](https://github.com/zaingz/coding-quality-loop/blob/main/LICENSE)
