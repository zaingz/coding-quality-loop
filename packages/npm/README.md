# Coding Quality Loop

A short prompt for your coding agent. Try it on a bug where the obvious fix
could still leave the user stuck.

```sh
npx coding-quality-loop@8
```

Copy the output into your request. With Node.js 22+, this prints plain text.
No project setup, Python, Git, or model account required. You can also
[copy the prompt directly](https://github.com/zaingz/coding-quality-loop#try-it-on-one-task).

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
