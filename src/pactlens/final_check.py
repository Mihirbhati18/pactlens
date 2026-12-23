"""Compare the final contract with the agreed deal. Three separate questions, no model involved:

1. Commitments: does the contract say what was agreed?
2. Policy: does the contract, as written, meet company limits in every year?
3. Money: what does the difference cost?

They are separate because each can go wrong alone. A shorter payment time can break a promise and still meet
policy, and a returned fee can break a promise in year 1 but the budget only in year 2.
"""
from dataclasses import asdict, dataclass

from pactlens.extraction import TERMS, Terms
from pactlens.policy import Assessment, Policy, assess, percent, rupees, yearly_costs

KEPT, WORSE, BETTER, DIFFERENT = 'kept', 'worse', 'better', 'different'
UNCLEAR, NOT_AGREED = 'unclear', 'not_agreed'

# label, how to show a value, and whether a higher value helps the buyer (None if it depends)
_TERMS = {
    'base': ('Subscription price', lambda v: rupees(v) + ' a year', False),
    'extra': ('Compulsory extra charges', lambda v: rupees(v) + ' a year' if v else 'none', False),
    'increase_bp': ('Largest yearly increase', percent, False),
    'payment_days': ('Time to pay', lambda v: f'{v} days', True),
    'uptime_bp': ('Uptime promise', percent, True),
    'term_months': ('Contract length', lambda v: f'{v} months', None),
}


@dataclass(frozen=True)
class Commitment:
    term: str
    status: str
    agreed: int | None
    final: int | None
    summary: str
    evidence: list[dict]


@dataclass(frozen=True)
class Impact:
    """Extra cost of the final contract. Negative means it is cheaper."""
    agreed_costs: list[int]
    final_costs: list[int]
    shared_months: int       # the period covered by both, where they can be compared fairly
    extra_cost: int          # over that period
    added_months: int        # commitment beyond the agreed length
    added_cost: int          # cost of those months


@dataclass(frozen=True)
class FinalReport:
    commitments: list[Commitment]
    assessment: Assessment
    impact: Impact | None    # None if a cost cannot be worked out

    @property
    def recommendation(self) -> str:
        """'do_not_approve', 'review' or 'matches'. It never approves: a person does."""
        statuses = {c.status for c in self.commitments}
        if statuses & {WORSE, DIFFERENT} or self.assessment.outcome == 'fail':
            return 'do_not_approve'
        if statuses & {UNCLEAR, BETTER, NOT_AGREED} or self.assessment.outcome == 'review':
            return 'review'
        return 'matches'

    def as_dict(self) -> dict:
        return dict(recommendation=self.recommendation, commitments=[asdict(c) for c in self.commitments],
                    assessment=self.assessment.as_dict(), impact=asdict(self.impact) if self.impact else None)


def _compare(term: str, agreed: int | None, final: Terms) -> Commitment:
    label, show, higher_helps = _TERMS[term]
    value = getattr(final, term)
    if value is None:
        status = UNCLEAR
        found = f'not settled in the final contract ({final.problems.get(term, "not found")})'
    else:
        if value == agreed:
            status = KEPT
        elif agreed is None or higher_helps is None:
            status = DIFFERENT
        else:
            status = BETTER if (value > agreed) == higher_helps else WORSE
        found = f'final contract says {show(value)}'
    if agreed is None:
        status = NOT_AGREED
    promise = 'not in the agreed deal' if agreed is None else f'agreed {show(agreed)}'
    return Commitment(term, status, agreed, value, f'{label}: {promise}, {found}.',
                      list(final.evidence.get(term, [])))


def _impact(agreed: Terms, final: Terms) -> Impact | None:
    def costs(terms: Terms, months: int) -> list[int] | None:
        increase = terms.increase_bp if months > 12 else terms.increase_bp or 0
        if None in (terms.base, terms.extra, increase):
            return None
        return yearly_costs(terms.base, terms.extra, increase, months)

    if agreed.term_months is None or final.term_months is None:
        return None
    before, after = costs(agreed, agreed.term_months), costs(final, final.term_months)
    if before is None or after is None:
        return None
    shared = min(agreed.term_months, final.term_months)
    final_shared = sum(costs(final, shared))
    added = max(0, final.term_months - agreed.term_months)
    return Impact(before, after, shared, final_shared - sum(costs(agreed, shared)), added,
                  sum(after) - final_shared if added else 0)


def final_check(agreed: Terms, final: Terms, policy: Policy) -> FinalReport:
    """Terms left as None in the agreed deal are reported as not agreed, so nothing is skipped silently."""
    commitments = [_compare(term, getattr(agreed, term), final) for term in TERMS]
    if all(c.agreed is None for c in commitments):
        raise ValueError('The agreed deal has no terms to compare')
    return FinalReport(commitments, assess(final, policy), _impact(agreed, final))


def correction_request(report: FinalReport) -> str | None:
    """A draft message asking the vendor to restore the agreed terms, or None if nothing needs correcting."""
    wrong = [c for c in report.commitments if c.status in (WORSE, DIFFERENT, UNCLEAR)]
    if not wrong:
        return None
    lines = ['Hello,', '', 'We compared the final contract with the terms we agreed and found these '
             'differences:', '']
    for c in wrong:
        pages = sorted({e['page'] for e in c.evidence})
        where = f' (page {", ".join(map(str, pages))})' if pages else ''
        lines.append(f'- {c.summary[:-1]}{where}.')
    lines += ['', 'Please send a corrected contract that matches the agreed terms. We cannot approve '
              'this version.',
              '', 'Thank you']
    return '\n'.join(lines)
