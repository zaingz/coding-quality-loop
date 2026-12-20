# Implement in Claude Code and review in Codex

Use the [balanced preset](../assets/routing/README.md) to plan with Opus,
implement with Sonnet and review with Sol. The setup command configures roles.
You still start each session and decide which commands can run.

## Before editing

Agree on one observable outcome and a case that must stay unchanged.
For costly changes, ask the reviewer to predict a failure before seeing the diff.
Share the task and evidence with them. Keep the implementer's chat private.

## Check the change

Run the project's checks. Record the commands and results in
`.quality-loop/agent-record.json`. From the project root, render the review packet
against a trusted base. Replace `origin/main` if the target branch differs.

```sh
python3 scripts/quality_loop.py render-prompt --role reviewer \
  --record .quality-loop/agent-record.json --base origin/main
```

Read the packet before sharing it with a model. If the content may be sent to Codex,
start a fresh review and supply the approved packet on standard input.

```sh
codex exec --ephemeral --sandbox read-only --model gpt-6.2-sol -
```

Use `--role security-reviewer` in the rendering step for a separate risk review
when required. [Codex custom agents inherit their parent session's permissions](https://developers.openai.com/codex/agent-configuration/subagents/).
Select the read-only sandbox on the session itself.

## Decide

- Check the actual model ID, verdict, findings and whether the reviewer ran checks.
  A successful command alone says nothing about approval.
- Address blocking findings, repeat checks and review the final diff again.
- Record the review and run `python3 scripts/quality_loop.py verify .quality-loop/agent-record.json --base origin/main`.
  Keep a missing review visible. Changing hosts cannot make one model family independent of itself.
