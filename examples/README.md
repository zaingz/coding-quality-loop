# What would fool the obvious test?

Start with [one prompt](../README.md#try-it-on-one-task). These are invented examples.
Try naming the wrong fix before you open each answer.

<details>
<summary><strong>Phone</strong> · Both the confirmation and the next question are on the page. Can the person continue?</summary>

The confirmation could push the reply control offscreen. Open a small phone viewport
after sign-in. Before clicking or scrolling, check the notice and first question are
visible together. Enter an answer with the keyboard open and confirm it is saved.
A test that clicks first may scroll the problem away.

</details>

<details>
<summary><strong>Retries</strong> · Two tabs, one confirmation. How many orders did we place?</summary>

A view can hide duplicate rows. Lose the response **after** the first save. Retry
the same draft from both tabs, then reopen. Expect the original order number and
one stored order. A new draft with the same items should produce a new order.

[Download the checkout puzzle](https://github.com/zaingz/coding-quality-loop/releases/download/v8.0.0/CQL.html)
and open it offline. Switch from **Right away** to **After a restart**. Which fix would you ship?

</details>

<details>
<summary><strong>Dashboard</strong> · All five rows are there. Can anyone compare them?</summary>

A new row starts on cycle 0. The reference is already on cycle 17. Scheduling
both at the same time still leaves the measurements in different groups. Verify
a fresh result from the same cycle on the live grid. Leave rows with existing
measurements alone, even one still on cycle 0.

</details>

<details>
<summary><strong>Removal</strong> · A clean clone works. Can an existing contributor still commit?</summary>

A local Git hook can outlive its script. Install the old version in a disposable
checkout. Upgrade, remove it, then make an ordinary commit there. Verify any
original hook still runs and your own changes to project instructions survived.

</details>

For a spelling fix, read the diff and stop.

## An invoice that’s off by one cent

Try the [puzzle](../README.md#the-two-digit-puzzle) with Python 3.10+ from the CQL checkout.

```sh
python3 -B examples/rounding.py
```

Two original checks catch one of three wrong rules. Change two digits and the
same number of checks catches all three. Both sets accept the intended rule.

To fix the original calculation yourself, work in a disposable copy.

```sh
work=$(mktemp -d)
cp -R examples/comparison/invoice "$work/invoice"
cd "$work/invoice"
python3 -m unittest -v test_invoice
```

Expect one failure. **10.01** should be **10.00**, while **3.34** stays **3.34**.
Change `invoice.py`, rerun and check that **3.325** rounds to **3.33**.

[One-line fix](comparison/) · [Tests](comparison/invoice/test_invoice.py) · [Sample handoff](walkthrough/)

## A message that should never arrive

Use Git and Python 3.10+ on macOS or Linux. From the CQL checkout run

```sh
python3 examples/comparison/demo.py
```

The same application runs twice. In `missed` nobody looks for a push after Undo.
In `leak` the recipient records the preview. In `fixed` only uncancelled messages
get through. Whether people can find Undo still needs a person to try it.

[Agreement](comparison/undo/.quality-loop/expectations.json) · [Delivery code](comparison/undo/outbox.py) · [Receiver tests](comparison/undo/test_messages.py)

## Two changes that work apart and fail together

In that same run, one branch speeds up notifications. Another extends Undo.
Each passes alone. Combine them and someone can cancel a message at five seconds
that the recipient already saw at two. See `combined` and `resolved`. Run with
`--later` to read the full reports and see what happens when the owner changes a rule.

[Keep the projects](../docs/outcomes.md#try-a-real-change) · [Timing tests](comparison/queue/test_queue_policy.py) · [Project setup](../docs/quickstart.md) · [Share an example](../CONTRIBUTING.md)
