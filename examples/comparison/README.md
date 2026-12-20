# A manual merge decision first

Run `python3 examples/comparison/demo.py --later` from the CQL checkout
for the [Undo, combined-build and later-revision walkthrough](../../docs/outcomes.md).

The person reading the invoice expects to pay the sum of the lines, rounded
once. Keep decimal half-up rounding. A single line must keep its old price.
Use three lines because the disagreement disappears on the one-line control.

| Input | Original | Agreed | What would change the decision? |
| --- | --- | --- | --- |
| 3.335, 3.335, 3.330 | 10.01 | 10.00 | A different failure on old code leaves the repair unverified. |
| 3.335 | 3.34 | 3.34 | A difference on either build contradicts preservation. |

Copy `invoice/` including its hidden directory to a scratch folder. From that
folder run the following ordinary tests before and after changing the last
line of `invoice.py` to `return cents(sum(Decimal(line) for line in lines))`.

```sh
python3 -m unittest test_invoice
python3 -m unittest test_invoice.Invoice.test_multi
python3 -m unittest test_invoice.Invoice.test_single
```

Expect failure, failure, success on the original and three successes after
the change. Inspect the actual numbers. A different calculation that produces
both totals remains eligible. These examples say nothing about tax or currency.
