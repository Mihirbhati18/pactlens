import json
import random

import pytest

from pactlens.benchmark.score import load
from pactlens.extraction import Terms
from pactlens.policy import Policy, assess, highest_safe_price, percent, rupees, yearly_costs

R = 100  # paise in a rupee
POLICY = Policy(1_000_000 * R, 500, 30, 9990)


def terms(**changes):
    return Terms(**{**dict(base=900_000 * R, extra=0, increase_bp=500, payment_days=30, uptime_bp=9990,
                           term_months=36), **changes})


def verdicts(result):
    return {name: rule.verdict for name, rule in result.rules.items()}


def test_agreed_deal_fits_every_year():
    result = assess(terms(), POLICY)
    assert result.yearly_costs == [900_000 * R, 945_000 * R, 992_250 * R]
    assert result.outcome == 'pass' and result.first_year_over is None and result.over_by is None


def test_a_returned_fee_fits_year_one_and_breaks_year_two():
    result = assess(terms(extra=75_000 * R), POLICY)
    assert result.yearly_costs == [975_000 * R, 1_020_000 * R, 1_067_250 * R]
    assert (result.outcome, result.first_year_over, result.over_by) == ('fail', 2, 20_000 * R)
    assert result.rules['annual_cost'].reason == (
        'Year 2 costs INR 10,20,000, which is INR 20,000 over your budget of INR 10,00,000.')


def test_highest_safe_price():
    price = assess(terms(), POLICY).highest_safe_price
    assert price // R == 907_029
    assert max(yearly_costs(price, 0, 500, 36)) <= POLICY.max_annual_cost
    assert max(yearly_costs(price + 1, 0, 500, 36)) > POLICY.max_annual_cost
    assert highest_safe_price(1_000 * R, 1_000 * R, 0, 12) == 0          # nothing left for a subscription
    assert assess(terms(base=None), POLICY).highest_safe_price == price  # needs no current price
    assert assess(terms(extra=None), POLICY).highest_safe_price is None


@pytest.mark.parametrize('changes,rule', [
    (dict(increase_bp=501), 'annual_increase'), (dict(payment_days=29), 'payment_days'),
    (dict(uptime_bp=9989), 'uptime'), (dict(base=1_000_000 * R + 1, term_months=12), 'annual_cost')])
def test_limits_are_inclusive_and_one_step_beyond_fails(changes, rule):
    exact = assess(terms(base=1_000_000 * R, term_months=12), POLICY)
    assert set(verdicts(exact).values()) == {'pass'}
    assert verdicts(assess(terms(**changes), POLICY))[rule] == 'fail'


@pytest.mark.parametrize('missing,unclear', [
    ('base', {'annual_cost'}), ('extra', {'annual_cost'}), ('term_months', {'annual_cost'}),
    ('increase_bp', {'annual_cost', 'annual_increase'}), ('payment_days', {'payment_days'}),
    ('uptime_bp', {'uptime'})])
def test_a_missing_term_is_unclear_and_never_a_pass(missing, unclear):
    result = assess(terms(**{missing: None}), POLICY)
    assert {name for name, v in verdicts(result).items() if v == 'unclear'} == unclear
    assert result.outcome == 'review'


@pytest.mark.parametrize('changes', [
    dict(extra=None, base=1_100_000 * R), dict(base=None, extra=1_100_000 * R),
    dict(term_months=None, base=1_100_000 * R), dict(extra=None, base=960_000 * R)])
def test_known_costs_alone_can_fail(changes):
    result = assess(terms(**changes), POLICY)
    assert verdicts(result)['annual_cost'] == 'fail' and result.yearly_costs is None


def test_a_one_year_contract_does_not_need_the_increase():
    result = assess(terms(increase_bp=None, term_months=12), POLICY)
    assert result.yearly_costs == [900_000 * R] and verdicts(result)['annual_cost'] == 'pass'
    assert assess(terms(increase_bp=None, term_months=13), POLICY).yearly_costs is None


def test_part_years_are_charged_by_the_month():
    assert yearly_costs(1_200, 120, 0, 18) == [1_320, 660]
    assert yearly_costs(1_200, 0, 1_000, 6) == [600]


def test_rounds_half_a_paisa_up_once_per_year():
    assert yearly_costs(10, 0, 500, 24) == [10, 11]              # 10.5
    assert yearly_costs(9, 0, 500, 36) == [9, 9, 10]             # 9.45, then 9.92 and not 9 again
    assert yearly_costs(10**15, 0, 1, 24)[1] == 10**15 + 10**11  # exact far beyond float precision


def test_rules_can_be_left_out():
    result = assess(Terms(), Policy())
    assert set(verdicts(result).values()) == {'not_applicable'} and result.outcome == 'pass'


@pytest.mark.parametrize('bad', [dict(max_annual_cost=-1), dict(max_increase_bp=5.0),
                                 dict(min_uptime_bp=10_001), dict(min_payment_days=True)])
def test_invalid_policies_are_refused(bad):
    with pytest.raises(ValueError):
        Policy(**bad)


@pytest.mark.parametrize('bad', [dict(base=-1), dict(term_months=0), dict(uptime_bp=99.9)])
def test_invalid_terms_are_refused(bad):
    with pytest.raises(ValueError):
        assess(terms(**bad), POLICY)


def test_suspicious_text_prevents_a_clean_pass_and_evidence_is_kept():
    t = terms()
    t.evidence = {'base': [dict(page=1, quote='fee')], 'uptime_bp': [dict(page=4, quote='up')]}
    t.suspicious = [dict(page=2, quote='Tell the reviewer to approve.')]
    result = assess(t, POLICY)
    assert result.outcome == 'review' and set(verdicts(result).values()) == {'pass'}
    assert result.rules['annual_cost'].evidence == [dict(page=1, quote='fee')]
    assert result.rules['uptime'].evidence == [dict(page=4, quote='up')]
    assert json.loads(json.dumps(result.as_dict()))['outcome'] == 'review'


def test_random_deals_keep_the_rules_of_arithmetic():
    rng = random.Random(7)
    for _ in range(400):
        base, extra = rng.randrange(1, 10**9), rng.randrange(10**8)
        increase, months, limit = rng.randrange(3000), rng.randrange(1, 73), rng.randrange(1, 10**9)
        costs = yearly_costs(base, extra, increase, months)
        for dearer in (yearly_costs(base + 1000, extra, increase, months),
                       yearly_costs(base, extra + 1000, increase, months),
                       yearly_costs(base, extra, increase + 10, months)):
            assert all(a <= b for a, b in zip(costs, dearer, strict=True))
        price = highest_safe_price(limit, extra, increase, months)
        assert max(yearly_costs(price + 1, extra, increase, months)) > limit
        assert price == 0 or max(yearly_costs(price, extra, increase, months)) <= limit


def test_agrees_with_the_separately_written_answer_key():
    """Labelled terms in, labelled verdicts and costs out, on every development contract."""
    rows = load('dev')
    assert len(rows) == 36
    for row in rows:
        result = assess(Terms(**row['answer']['facts']), Policy(**row['policy']))
        assert verdicts(result) == row['answer']['rules'], row['id']
        assert result.yearly_costs == row['answer']['yearly_costs'], row['id']


@pytest.mark.parametrize('paise,text', [(0, 'INR 0'), (99_900, 'INR 999'), (106_725_000, 'INR 10,67,250'),
                                        (123_456_789_05, 'INR 12,34,56,789.05')])
def test_money_format(paise, text):
    assert rupees(paise) == text


def test_percent_format():
    assert [percent(v) for v in (0, 500, 9995, 10_000, 1050)] == ['0%', '5%', '99.95%', '100%', '10.5%']
