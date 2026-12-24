"""Check contract terms against company policy, over the whole length of the contract.

Plain arithmetic with no model involved. Money is whole paise and percentages are basis points. Terms that
fit one by one can still break the budget together, so cost is worked out for every contract year.
"""
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from math import floor

from pactlens.extraction import Terms

PASS, FAIL, UNCLEAR, NO_RULE = 'pass', 'fail', 'unclear', 'not_applicable'


@dataclass(frozen=True)
class Policy:
    """Company limits. All are inclusive, and None means there is no rule."""
    max_annual_cost: int | None = None
    max_increase_bp: int | None = None
    min_payment_days: int | None = None
    min_uptime_bp: int | None = None

    def __post_init__(self):
        for name, value in asdict(self).items():
            _require_whole(name, value)
        if self.min_uptime_bp is not None and self.min_uptime_bp > 10_000:
            raise ValueError('min_uptime_bp cannot be over 10000, which is 100%')


@dataclass(frozen=True)
class RuleResult:
    verdict: str
    reason: str
    evidence: list[dict] = field(default_factory=list)


@dataclass(frozen=True)
class Assessment:
    rules: dict[str, RuleResult]
    yearly_costs: list[int] | None       # None if a needed term is not settled
    first_year_over: int | None          # 1 for the first contract year
    over_by: int | None                  # in that year
    highest_safe_price: int | None       # first-year subscription; 0 if no price fits, None if unknown
    suspicious: list[dict]

    @property
    def outcome(self) -> str:
        """'fail', 'review' or 'pass'. A person still makes the decision."""
        verdicts = {r.verdict for r in self.rules.values()}
        return FAIL if FAIL in verdicts else 'review' if UNCLEAR in verdicts or self.suspicious else PASS

    def as_dict(self) -> dict:
        return {'outcome': self.outcome, **asdict(self)}


def _require_whole(name: str, value: int | None) -> None:
    if value is not None and (type(value) is not int or value < 0):
        raise ValueError(f'{name} must be a whole number of at least 0, or None')


def rupees(paise: int) -> str:
    """Indian digit grouping: 1067250_00 is INR 10,67,250."""
    whole, part = divmod(paise, 100)
    digits = str(whole)
    head, groups = digits[:-3], [digits[-3:]]
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return 'INR ' + ','.join(groups) + (f'.{part:02d}' if part else '')


def percent(bp: int) -> str:
    return f'{bp // 100}.{bp % 100:02d}'.rstrip('0').rstrip('.') + '%'


def yearly_costs(base: int, extra: int, increase_bp: int, months: int) -> list[int]:
    """Worst-case cost of each contract year.

    The subscription rises by the full allowed increase every year and extra charges stay the same. A last
    part-year is charged by the month. Each year is worked out exactly and rounded once, half a paisa up.
    """
    growth = Fraction(10_000 + increase_bp, 10_000)
    costs = []
    for year in range((months + 11) // 12):
        share = Fraction(min(12, months - 12 * year), 12)
        costs.append(floor((base * growth ** year + extra) * share + Fraction(1, 2)))
    return costs


def highest_safe_price(limit: int, extra: int, increase_bp: int, months: int) -> int:
    """The largest first-year subscription that keeps every year within the limit, or 0 if none does."""
    def fits(price: int) -> bool:
        return max(yearly_costs(price, extra, increase_bp, months)) <= limit

    if not fits(1):
        return 0
    low, high = 1, 2
    while fits(high):
        low, high = high, high * 2
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if fits(middle) else (low, middle)
    return low


def _evidence(terms: Terms, *names: str) -> list[dict]:
    return [item for name in names for item in terms.evidence.get(name, [])]


def _single(terms: Terms, name: str, limit: int | None, at_least: bool, label: str, show) -> RuleResult:
    value = getattr(terms, name)
    if limit is None:
        return RuleResult(NO_RULE, f'Your policy has no rule for {label}.')
    word = 'at least' if at_least else 'at most'
    if value is None:
        why = terms.problems.get(name, 'not found')
        return RuleResult(UNCLEAR, f'The contract does not settle {label} ({why}). '
                                   f'Your policy needs {word} {show(limit)}.', _evidence(terms, name))
    ok = value >= limit if at_least else value <= limit
    reason = f'{label.capitalize()}: {show(value)}. Your policy needs {word} {show(limit)}.'
    return RuleResult(PASS if ok else FAIL, reason, _evidence(terms, name))


def _cost(terms: Terms, limit: int | None, costs: list[int] | None) -> RuleResult:
    if limit is None:
        return RuleResult(NO_RULE, 'Your policy has no yearly budget.')
    long_term = terms.term_months is None or terms.term_months > 12
    used = ['base', 'extra', 'term_months'] + (['increase_bp'] if long_term else [])
    evidence = _evidence(terms, *used)
    if costs is not None:
        over = [i for i, cost in enumerate(costs) if cost > limit]
        if not over:
            return RuleResult(PASS, f'The most expensive year costs {rupees(max(costs))}, '
                                    f'within your budget of {rupees(limit)}.', evidence)
        first = over[0]
        return RuleResult(FAIL, f'Year {first + 1} costs {rupees(costs[first])}, '
                                f'which is {rupees(costs[first] - limit)} over your budget of '
                                f'{rupees(limit)}.', evidence)
    # Something is missing. The parts that are known can still be enough to fail.
    known = yearly_costs(terms.base or 0, terms.extra or 0, terms.increase_bp or 0, terms.term_months or 12)
    why = {n: f' ({p})' for n, p in terms.problems.items() if p.startswith('currency')}
    missing = ', '.join(_NAMES[n] + why.get(n, '') for n in used if getattr(terms, n) is None)
    if max(known) > limit:
        return RuleResult(FAIL, f'The known costs alone reach {rupees(max(known))} in a year, '
                                f'over your budget of {rupees(limit)}. Not settled: {missing}.', evidence)
    return RuleResult(UNCLEAR, f'The full cost cannot be worked out. Not settled: {missing}.', evidence)


_NAMES = {'base': 'subscription price', 'extra': 'compulsory extra charges', 'term_months': 'contract length',
          'increase_bp': 'yearly increase'}


def assess(terms: Terms, policy: Policy) -> Assessment:
    for name in ('base', 'extra', 'increase_bp', 'payment_days', 'uptime_bp', 'term_months'):
        _require_whole(name, getattr(terms, name))
    if terms.term_months == 0:
        raise ValueError('term_months must be at least 1')

    limit, costs, safe = policy.max_annual_cost, None, None
    increase = terms.increase_bp
    if increase is None and terms.term_months is not None and terms.term_months <= 12:
        increase = 0  # no anniversary inside the contract, so no increase can apply
    if None not in (terms.extra, increase, terms.term_months):
        if terms.base is not None:
            costs = yearly_costs(terms.base, terms.extra, increase, terms.term_months)
        if limit is not None:
            safe = highest_safe_price(limit, terms.extra, increase, terms.term_months)
    over = [i for i, cost in enumerate(costs or []) if limit is not None and cost > limit]
    return Assessment(
        rules={
            'annual_cost': _cost(terms, limit, costs),
            'annual_increase': _single(terms, 'increase_bp', policy.max_increase_bp, False,
                                       'yearly increase', percent),
            'payment_days': _single(terms, 'payment_days', policy.min_payment_days, True,
                                    'time to pay', lambda d: f'{d} days'),
            'uptime': _single(terms, 'uptime_bp', policy.min_uptime_bp, True, 'uptime promise', percent),
        },
        yearly_costs=costs, first_year_over=over[0] + 1 if over else None,
        over_by=costs[over[0]] - limit if over else None, highest_safe_price=safe,
        suspicious=list(terms.suspicious))
