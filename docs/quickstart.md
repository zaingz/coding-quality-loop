# Quickstart

[Use the prompt](#a-no-install--drop-in-prompt) · [Project checks](#b-install-in-your-project) · [Upgrade](#upgrading-from-v7) · [Remove](#remove-the-installation)

## A. No install — drop-in prompt

1. Start with the bug as a person experienced it. Include the real input or call when you can.
2. Paste [the prompt](../README.md#try-it-on-one-task) below it.
3. Look at the evidence. Did the old code fail for the reason you expected? What kept working?

For example, “Two tabs retried checkout. I see one confirmation. Make sure we placed one order.”
A useful answer counts saved orders, repeats the original request, then shows a genuinely
new order can still be placed. A screenshot of one confirmation leaves the question open.

### Keep it handy

Choose one home. Merge the [Codex](../examples/codex/AGENTS.md) or
[Claude Code](../examples/claude-code/CLAUDE.md) text into your existing project
instructions, or save [SKILL.md](../SKILL.md) in a `coding-quality-loop` folder
in your agent’s skills directory. [Cursor](../examples/cursor/) and [Pi](../examples/pi/)
use the same prompt. No hooks or project records are required.

With Node.js 22+, `npx coding-quality-loop@8` prints the plain text. On macOS,
`npx coding-quality-loop@8 | pbcopy` copies it. Read the text before adding it
to a shared file. **Keep your existing instructions.**

## B. Install in your project

Only consider this if your team wants repeatable project checks. For a one-off
comparison of Python unittest results, [compare two commits](outcomes.md) without installing hooks.

Use Node.js 22+, Python 3.10+ and Git. From a clean project, preview one host.

```sh
npx coding-quality-loop@8 init --host codex --dry-run
```

Review the preview. If you want those files, run

```sh
npx coding-quality-loop@8 init --host codex
npx coding-quality-loop@8 check
```

- **Codex** gets a managed `AGENTS.md` section and project hooks. Review trust in `/hooks`.
- **Claude Code** uses `--host claude-code` for the [full skill](../hosts/claude-code/installed-skill.md), role files and project hooks.
- **Git** requires `npx coding-quality-loop@8 add git` for the staged check.
  Choosing `--host all` also includes Git, Droid and an example GitHub workflow.
  That workflow expects a committed task record even for a small change.

Check the diff and saved backups before committing anything. The installation check
verifies files and wiring. It cannot establish that your host trusts the hooks or that
a reviewer is available. The full workflow requires a fresh reviewer from a different
model family on medium and high risk work. See [review setup](cross-cli-recipe.md)
and [all hosts](guide.md#install--use-matrix).

## Upgrading from v7

Use `npx coding-quality-loop@8` to print the prompt. If your project depends on v7,
omitting `@8` can run the old installer and add a Git hook. Printing the prompt
leaves existing installations and hooks in place.

Update scripts that relied on automatic setup to use `init --host <host>` explicitly.
Options like `--yes` on their own now fail.

To update an existing installation, save local edits to managed files first.
Repeat the preview, install and check above for the hosts you use. Keep original
backups. If you want only the prompt, remove the old installation before adding the text.

## C. Install from source

From a reviewed CQL checkout, preview changes to a separate project.

```sh
python3 scripts/install.py --host codex --target /path/to/project --dry-run
```

Remove `--dry-run` to apply. Always specify the host and destination.
The Python installer defaults to all runtime hosts. [Dashboard](control-plane.md)
session recording requires separate setup.

## Remove the installation

From the installed project, save edits to managed files and keep the manifest and its backups.
Preview removal first. Restoration can overwrite changes to installed scripts.

```sh
npx coding-quality-loop@8 remove --dry-run
```

If the preview is right, run `npx coding-quality-loop@8 remove`. Inspect the diff,
your shared instructions and any retained backups. Check the next ordinary commit in
the same checkout. A fresh clone cannot tell you if a local Git hook stayed behind.

[Examples](../examples/) · [Release pinning](guide.md#release--pinning) · [What the checks enforce](guide.md#what-it-enforces-and-what-it-does-not)
