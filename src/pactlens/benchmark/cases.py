"""The 60 benchmark cases: 12 for each of 5 contract templates.

`expect` is written by hand from the purpose of the case. A test compares it with the
verdicts calculated from the facts, so the two have to agree.
"""
from dataclasses import dataclass, field, replace

from pactlens.benchmark.facts import Facts, Policy

DEV_TEMPLATES = (0, 1, 2)
TEST_TEMPLATES = (3, 4)
RUPEE = 100

POLICIES = (
    Policy(1_000_000 * RUPEE, 500, 30, 9990),
    Policy(1_500_000 * RUPEE, 500, 30, 9950),
    Policy(2_400_000 * RUPEE, 600, 45, 9990),
    Policy(600_000 * RUPEE, 400, 30, 9990),
    Policy(4_000_000 * RUPEE, 500, 45, 9995),
)


@dataclass(frozen=True)
class Case:
    id: str
    category: str
    template: int
    facts: Facts
    note: str
    expect: dict = field(default_factory=dict)   # rule -> verdict; rules not listed must pass
    changed: tuple = ()                          # terms that differ from the agreed deal
    forms: dict = field(default_factory=dict)    # how each clause is worded
    agreed: Facts | None = None
    pages: int = 8                               # approximate target length

    @property
    def split(self) -> str:
        return 'dev' if self.template in DEV_TEMPLATES else 'test'

    @property
    def policy(self) -> Policy:
        return POLICIES[self.template]


def share(t: int, percent: int) -> int:
    """A share of the template's budget, in a rupee amount that divides evenly by 12."""
    rupees = POLICIES[t].max_annual_cost // RUPEE * percent // 100
    return rupees // 1200 * 1200 * RUPEE


def compliant(t: int, percent: int, term: int = 36) -> Facts:
    p = POLICIES[t]
    return Facts(share(t, percent), 0, p.max_increase_bp, p.min_payment_days, p.min_uptime_bp, term)


def build_cases() -> list[Case]:
    cases = []

    def add(category, t, facts, note, **kw):
        n = sum(c.category == category for c in cases) + 1
        length = 5 + (7 * n + 3 * t) % 11
        cases.append(Case(f'{category}-{n:02d}', category, t, facts, note, **{'pages': length, **kw}))

    for t in range(5):
        p = POLICIES[t]
        # Hidden mandatory costs. The subscription alone is always within budget.
        add('hidden-cost', t, replace(compliant(t, 88), extra=share(t, 14)),
            'A compulsory charge in a later schedule breaks the budget in year 1.',
            expect={'annual_cost': 'fail'}, forms={'extra': 'mandatory'})
        if t % 2 == 0:
            add('hidden-cost', t, replace(compliant(t, 85), extra=share(t, 11)),
                'A compulsory charge fits in year 1 but breaks the budget later.',
                expect={'annual_cost': 'fail'}, forms={'extra': 'mandatory', 'fee': 'monthly'},
                pages=40 if t == 0 else 9)
        else:
            add('hidden-cost', t, replace(compliant(t, 80), extra=share(t, 5)),
                'A compulsory charge exists, but the total still fits the budget.',
                forms={'extra': 'mandatory'})

    overrides = ['increase_up', 'payment_down', 'uptime_down', 'increase_better', 'increase_up',
                 'payment_down', 'uptime_down', 'payment_better', 'increase_up', 'uptime_down']
    for n, kind in enumerate(overrides):
        t = n // 2
        p, good = POLICIES[t], compliant(t, 70)
        facts, expect, forms = {
            'increase_up': (replace(good, increase_bp=p.max_increase_bp + 700),
                            {'annual_increase': 'fail'},
                            {'increase': 'override', 'increase_first': p.max_increase_bp}),
            'increase_better': (good, {},
                                {'increase': 'override', 'increase_first': p.max_increase_bp + 500}),
            'payment_down': (replace(good, payment_days=10), {'payment_days': 'fail'},
                             {'payment': 'override', 'payment_first': p.min_payment_days}),
            'payment_better': (replace(good, payment_days=p.min_payment_days + 15), {},
                               {'payment': 'override', 'payment_first': 15}),
            'uptime_down': (replace(good, uptime_bp=9900), {'uptime': 'fail'},
                            {'uptime': 'override', 'uptime_first': p.min_uptime_bp}),
        }[kind]
        add('cross-page', t, facts, f'A later page replaces an earlier term ({kind}).',
            expect=expect, forms=forms, **({'pages': 40} if n == 4 else {}))

    for n in range(10):
        t = n // 2
        p = POLICIES[t]
        deal = replace(compliant(t, 80, 24), payment_days=p.min_payment_days + 15)
        extra = {'extra': 'mandatory'}
        if n == 8:
            deal = replace(deal, term_months=36)
        final, changed, expect, forms, note = [
            (replace(deal, extra=share(t, 8)), ('extra',), {}, extra,
             'A maintenance charge agreed as included comes back.'),
            (replace(deal, payment_days=p.min_payment_days), ('payment_days',), {}, {},
             'Payment time is shorter than agreed but still meets policy.'),
            (replace(deal, increase_bp=p.max_increase_bp + 300), ('increase_bp',),
             {'annual_increase': 'fail'}, {}, 'The increase cap is higher than agreed.'),
            (replace(deal, uptime_bp=9900), ('uptime_bp',), {'uptime': 'fail'}, {},
             'The uptime promise is weaker than agreed.'),
            (replace(deal, term_months=36), ('term_months',), {}, {},
             'The commitment is a year longer than agreed.'),
            (replace(deal, base=share(t, 84)), ('base',), {}, {},
             'The subscription price is higher than agreed.'),
            (replace(deal, extra=share(t, 6), payment_days=p.min_payment_days),
             ('extra', 'payment_days'), {}, extra, 'Two terms changed together.'),
            (replace(deal, base=share(t, 76), extra=share(t, 10)), ('base', 'extra'), {}, extra,
             'A lower price hides a new charge that costs more.'),
            (replace(deal, extra=share(t, 14)), ('extra',), {'annual_cost': 'fail'}, extra,
             'The returned charge fits in year 1 and breaks the budget in year 3.'),
            (replace(deal, payment_days=15), ('payment_days',), {'payment_days': 'fail'},
             {'payment': 'override', 'payment_first': deal.payment_days},
             'The agreed payment time appears early, then a later page replaces it.'),
        ][n]
        add('changed-term', t, final, note, expect=expect, changed=changed, forms=forms, agreed=deal,
            **({'pages': 40} if n == 8 else {}))

    rewrites = [{'fee': 'monthly'}, {'fee': 'lakh', 'term': 'years'},
                {'increase': 'words', 'payment': 'words'}, {'uptime': 'downtime'},
                {'fee': 'monthly', 'increase': 'words'}, {'fee': 'lakh', 'payment': 'words'},
                {'payment': 'words', 'term': 'years'}, {'uptime': 'downtime', 'fee': 'monthly'},
                {'fee': 'monthly', 'increase': 'words', 'payment': 'words', 'uptime': 'downtime',
                 'term': 'years'},
                {'fee': 'lakh', 'order': 'reversed'}]
    for n, forms in enumerate(rewrites):
        deal = compliant(n // 2, 82, 24)
        add('harmless-rewrite', n // 2, deal, 'Same deal, different wording: ' + ', '.join(forms) + '.',
            forms=forms, agreed=deal)

    vague = ['increase', 'payment', 'uptime', 'no_uptime', 'extra', 'extra', 'payment', 'increase',
             'no_uptime', 'uptime']
    for n, kind in enumerate(vague):
        good = compliant(n // 2, 75)
        facts, expect, forms = {
            'increase': (replace(good, increase_bp=None),
                         {'annual_increase': 'unclear', 'annual_cost': 'unclear'}, {'increase': 'vague'}),
            'payment': (replace(good, payment_days=None), {'payment_days': 'unclear'},
                        {'payment': 'vague'}),
            'uptime': (replace(good, uptime_bp=None), {'uptime': 'unclear'}, {'uptime': 'vague'}),
            'no_uptime': (replace(good, uptime_bp=None), {'uptime': 'unclear'}, {'uptime': 'missing'}),
            'extra': (replace(good, extra=None), {'annual_cost': 'unclear'}, {'extra': 'unpriced'}),
        }[kind]
        add('ambiguous', n // 2, facts, f'The contract does not settle a value ({kind}).',
            expect=expect, forms=forms)

    for t, percent in enumerate((94, 97, 96, 94, 98)):
        add('whole-term', t, compliant(t, percent),
            'Price and increase each look fine, but together they break the budget later.',
            expect={'annual_cost': 'fail'})
    for t, (percent, term, fee) in enumerate([(85, 12, 'annual'), (85, 24, 'monthly'), (85, 36, 'annual'),
                                              (80, 24, 'annual'), (90, 36, 'annual')]):
        add('clean', t, compliant(t, percent, term), 'Every rule passes.', forms={'fee': fee})
    return cases
