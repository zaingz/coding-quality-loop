"""Two examples, two changed digits. Run with python3 -B examples/rounding.py."""
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_UP

from comparison.invoice.invoice import cents, total


def once(lines, rounding):
    return sum(map(Decimal, lines)).quantize(Decimal("0.01"), rounding)


rules = {
    "Round each line": total,
    "Ties to even": lambda lines: once(lines, ROUND_HALF_EVEN),
    "Always round up": lambda lines: once(lines, ROUND_UP),
    "Half up on total": lambda lines: cents(sum(map(Decimal, lines))),
}


def compare(last, single, expected):
    basket = ["3.335", "3.335", last]
    print(f"3.335 + 3.335 + {last} and {single} alone")
    print(f"{'Expected':<19}{'10.00':>5}   {expected}")
    caught = []
    for name, calculate in rules.items():
        amounts = calculate(basket), calculate([single])
        passed = amounts == (Decimal("10.00"), Decimal(expected))
        print(f"{name:<19}{amounts[0]:>5}   {amounts[1]}   {'pass' if passed else 'fail'}")
        if not passed:
            caught.append(name)
    return caught


if __name__ == "__main__":
    original = compare("3.330", "3.335", "3.34")
    print()
    changed = compare("3.331", "3.325", "3.33")
    print(f"\nWrong rules caught with two checks: {len(original)}/3 → {len(changed)}/3")
