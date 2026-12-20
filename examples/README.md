# Examples

[Project](../README.md) · [Quickstart](../docs/quickstart.md) · [How the report works](../docs/outcomes.md)

Run these examples from a checkout of Coding Quality Loop. They use Git and Python 3.10+
on macOS or Linux. You can follow the results without a coding agent.

## A message that should never arrive

Undo succeeds on the sender’s screen. Did a preview reach the recipient?

```sh
python3 examples/comparison/demo.py
```

Follow the first three versions in the output. In `missed`, the test checks that the
server accepted Undo. In `leak`, the same application sends a notification and the new
receiver check catches it. In `fixed`, only the uncancelled message gets through.

[What we agreed](comparison/undo/.quality-loop/expectations.json) · [Delivery code](comparison/undo/outbox.py) · [Receiver tests](comparison/undo/test_messages.py)

## Two changes that work apart and fail together

Keep reading the same run. One branch speeds up notifications. Another extends Undo.
Each passes on its own. Merge them and a user can cancel a message at five seconds
that the recipient already saw at two. Look for `combined` and `resolved`.

[Inspect the two branches](../docs/outcomes.md#try-a-real-change) · [Read the timing tests](comparison/queue/test_queue_policy.py)

## An invoice that’s off by one cent

Try this one if you want to make the fix yourself. Run these tests in a scratch
copy so you can freely edit the calculation.

```sh
work=$(mktemp -d)
cp -R examples/comparison/invoice "$work/invoice"
cd "$work/invoice"
python3 -m unittest -v test_invoice
```

Expect one failure. The three lines add up to **10.00**, but rounding each line
before adding them produces **10.01**. Keep the single-item price at **3.34**.
Change `invoice.py` in the scratch copy, then rerun the last command. Both tests
should pass.

[See the one-line fix](comparison/) · [Inspect the tests](comparison/invoice/test_invoice.py) · [Read a sample review](walkthrough/)

## Bring the loop into your project

- **Project instructions** · [Claude Code](claude-code/CLAUDE.md) · [Codex](codex/AGENTS.md) · [Droid](droid/)
- **Editor rules** · [Cursor](cursor/) · [Pi](pi/)
- **Your own tools** · [Standalone workflow](standalone/run-quality-loop.md) · [GitHub Action](../hosts/github/quality-loop-example.yml)

For project hooks and local checks, use the [installer](../docs/quickstart.md#b-install-in-your-project).
