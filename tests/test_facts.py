import pytest

from pactlens.benchmark.facts import Facts, Policy, commitments, verdicts, yearly_costs

LAKH = 100_000 * 100
POLICY = Policy(10 * LAKH, 500, 30, 9990)
DEAL = Facts(9 * LAKH, 0, 500, 30, 9990, 36)


def change(**values):
    return Facts(**{**DEAL.as_dict(), **values})


def test_returned_fee_breaks_budget_only_from_year_two():
    final = change(extra=75_000 * 100)
    assert yearly_costs(DEAL) == [900_000_00, 945_000_00, 992_250_00]
    assert yearly_costs(final) == [975_000_00, 1_020_000_00, 1_067_250_00]
    assert sum(yearly_costs(final)) - sum(yearly_costs(DEAL)) == 225_000_00
    assert verdicts(DEAL, POLICY)['annual_cost'] == 'pass'
    assert verdicts(final, POLICY)['annual_cost'] == 'fail'
    assert [t for t, s in commitments(DEAL, final).items() if s == 'changed'] == ['extra']


@pytest.mark.parametrize('base,verdict', [(907_029_00, 'pass'), (907_030_00, 'fail')])
def test_highest_safe_starting_price(base, verdict):
    assert verdicts(change(base=base), POLICY)['annual_cost'] == verdict


def test_missing_values_are_unclear_unless_already_over_budget():
    assert verdicts(change(extra=None), POLICY)['annual_cost'] == 'unclear'
    assert verdicts(change(extra=None, base=11 * LAKH), POLICY)['annual_cost'] == 'fail'
    assert verdicts(change(uptime_bp=None), POLICY)['uptime'] == 'unclear'


def test_limits_are_inclusive():
    assert set(verdicts(change(base=10 * LAKH, term_months=12), POLICY).values()) == {'pass'}
