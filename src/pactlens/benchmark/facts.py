"""The answer key's own arithmetic.

Money is whole paise and percentages are basis points (5% = 500), so nothing depends on
floating point. None means the contract does not settle the value.
Keep this separate from the product's policy engine: a shared bug would hide itself.
"""
from dataclasses import asdict, dataclass

RULES = ('annual_cost', 'annual_increase', 'payment_days', 'uptime')
TERMS = ('base', 'extra', 'increase_bp', 'payment_days', 'uptime_bp', 'term_months')


@dataclass(frozen=True)
class Policy:
    max_annual_cost: int
    max_increase_bp: int
    min_payment_days: int
    min_uptime_bp: int


@dataclass(frozen=True)
class Facts:
    base: int                  # recurring subscription, first year
    extra: int | None          # mandatory yearly charges outside the subscription, fixed for the term
    increase_bp: int | None    # highest yearly increase on the subscription
    payment_days: int | None
    uptime_bp: int | None
    term_months: int

    def as_dict(self) -> dict:
        return asdict(self)


def yearly_costs(f: Facts) -> list[int] | None:
    """Worst-case cost of each contract year, or None if a needed value is missing."""
    if f.extra is None or f.increase_bp is None:
        return None
    if f.term_months % 12:
        raise ValueError('Benchmark terms are whole years')
    costs = []
    for year in range(f.term_months // 12):
        scale = 10_000 ** year
        grown = (f.base * (10_000 + f.increase_bp) ** year + scale // 2) // scale
        costs.append(grown + f.extra)
    return costs


def verdicts(f: Facts, p: Policy) -> dict[str, str]:
    def rule(value, ok):
        return 'unclear' if value is None else 'pass' if ok(value) else 'fail'

    costs = yearly_costs(f)
    if costs is None and f.base + (f.extra or 0) > p.max_annual_cost:
        cost = 'fail'  # the known part alone is already over budget
    else:
        cost = rule(costs, lambda c: max(c) <= p.max_annual_cost)
    return {
        'annual_cost': cost,
        'annual_increase': rule(f.increase_bp, lambda v: v <= p.max_increase_bp),
        'payment_days': rule(f.payment_days, lambda v: v >= p.min_payment_days),
        'uptime': rule(f.uptime_bp, lambda v: v >= p.min_uptime_bp),
    }


def commitments(agreed: Facts, final: Facts) -> dict[str, str]:
    """Compare agreed terms with the final contract. A change in either direction is a change."""
    a, b = agreed.as_dict(), final.as_dict()
    return {t: 'unclear' if b[t] is None else 'kept' if a[t] == b[t] else 'changed' for t in TERMS}
