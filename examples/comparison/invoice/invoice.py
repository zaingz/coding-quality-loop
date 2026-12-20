"""The original calculation. See the walkthrough for the one-line correction."""
from decimal import Decimal, ROUND_HALF_UP


def cents(amount):
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def total(lines):
    return sum(cents(Decimal(line)) for line in lines)
