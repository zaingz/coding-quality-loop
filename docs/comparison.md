# How much CQL do I need?

Start with the [prompt](../README.md#try-it-on-one-task) and the tests your
project already has. Before adding anything else, name a mistake that could
still get through and show how the extra step catches it.

| Problem | Smallest useful step | When to stop |
| --- | --- | --- |
| The obvious test accepts a wrong fix | Change one input that separates two answers. | The check rejects the wrong fix and accepts the intended one. |
| The same bug can come back | Keep the example as an ordinary regression test. | A teammate can rerun it without your chat. |
| You keep typing the same request | Save [one file](../SKILL.md) or [add the text to your instructions](quickstart.md). | There is one copy you maintain. |
| A reviewer shares your blind spot | Give a fresh reviewer the original request and a decision. Ask for one failure to try before showing your patch. | You checked the risk or named the gap. |
| People disagree about what two revisions actually did | Compare [named Python unittest observations](outcomes.md). | Both sides are visible for the behavior you care about. Missing evidence stays open. |
| The same agreed check keeps getting skipped or a review goes stale | Try [project checks](quickstart.md#b-install-in-your-project) in a disposable checkout. | The correct change passes, the known mistake fails for the right reason and removal works. |

## One skill install

In a fresh Git project we gave a Codex agent this request followed by the
[README setup prompt](../README.md#quickstart).

> The score badge should change to Advanced when the score reaches ten, but I still see Beginner. Fix it.

The Python function returned `Beginner` for `score <= 10` and `Advanced`
otherwise. The existing test checked scores 1 and 20. Both passed.
The agent installed the [v8.0.0 skill](https://github.com/zaingz/coding-quality-loop/blob/v8.0.0/SKILL.md)
in `.agents/skills/coding-quality-loop/`, added a boundary test and changed
`<= 10` to `< 10`. We compared the installed file byte for byte with the
release and reran the test against all three rules below.

| Beginner when | 9 | 10 | 11 | New test |
| --- | --- | --- | --- | --- |
| `score <= 10` (original) | Beginner | **Beginner** | Advanced | Fails at 10 |
| `score < 9` (changes too early) | **Advanced** | Advanced | Advanced | Fails at 9 |
| `score < 10` (fix) | Beginner | Advanced | Advanced | Passes |

This was one setup trial on an invented example. It checked the label function
only. There was no visual interface or run without the skill for comparison.

## Evidence you can reproduce

**Choosing inputs.** Run `python3 -B examples/rounding.py`. The first pair of
checks rejects one of three deliberately wrong rules. The second rejects all
three. Both accept the intended calculation. This shows what the examples
distinguish. It says nothing about how often an agent will think of them.

**Checking the reason.** A missing import on the old build can fail a command
before it reaches an assertion. The [standalone checker](../skills/test-integrity-gate/)
reports the change in exit codes. The [comparison](outcomes.md) asks for the old
value as well. Run this example from the checkout.

```sh
python3 evals/run_delivery_evals.py Delivery.test_exit_codes_do_not_establish_the_cause
```

**Checking the result.** Run `python3 examples/comparison/demo.py`. The
first two revisions use the same application code. Adding a receiver check
turns a missing observation into a visible failure. The last revision fixes
delivery. Whether people can find Undo still needs human judgment.

**Checking the cost.** In a [six-run exercise with v6.2](../bench/results/micro-bugfix-live-2026-07-21.json),
all six solutions passed the same checks. Median cost on that task was $0.30
without the full workflow and $2.28 with it. Those numbers describe one older
task. They cannot predict your cost on v8. [Study status](../bench/comparison/)

## Try this in a review

Pick a change with an agreed outcome. Save the example before showing anyone
the implementation. Try the project’s normal process, then the extra step.
Record which decision changed, the observed failure and the time spent.
Keep a check that catches a consequential mistake. Drop work that only repeats
the same evidence. Keep your team’s existing release and safety requirements.

[Earlier comparison with other skills](https://github.com/zaingz/coding-quality-loop/blob/5bf7f32033297bfa86853d78cfff010aea34978f/docs/comparison.md) · [Historical verification](comparison-verification.md) · [Full workflow](guide.md)
