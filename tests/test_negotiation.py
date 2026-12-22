import random
from dataclasses import asdict, replace

import pytest

from pactlens.benchmark.negotiate import STRATEGIES, play
from pactlens.benchmark.vendors import Scenario, scenarios
from pactlens.extraction import TERMS, Terms
from pactlens.final_check import final_check
from pactlens.negotiation import (
    FULL,
    ClosestOffer,
    Decision,
    Goals,
    Negotiation,
    Offer,
    Scorer,
    average_cost,
    offer_message,
    settle_for,
)
from pactlens.policy import Policy, assess

R = 100  # paise in a rupee
POLICY = Policy(1_000_000 * R, 500, 30, 9900)
GOALS = Goals(Offer(700_000 * R, 0, 0, 60, 9990, 12), (12, 24, 36))
OPENING = Terms(1_100_000 * R, 75_000 * R, 1000, 10, 9800, 36)
GOOD = GOALS.target.terms()


def start(**changes):
    return Negotiation(**{**dict(policy=POLICY, goals=GOALS, opening=OPENING, rounds=4), **changes})


def send(n):
    n.decide()
    return n.approve('Mihir')


def test_score_is_full_at_the_target_and_zero_at_the_limits():
    s = Scorer(POLICY, GOALS)
    assert s.score(GOOD) == FULL
    assert s.score(Offer(1_000_000 * R, 0, 0, 30, 9900, 36)) == 0
    assert s.score(replace(GOOD, base=500_000 * R)) == FULL  # better than hoped earns nothing extra


def test_the_score_to_hold_out_for_falls_to_the_minimum():
    assert [settle_for(r, 5, 2000) for r in range(1, 7)] == [10_000, 8000, 6000, 4000, 2000, 2000]
    assert settle_for(1, 1, 500) == 500


def test_first_offer_asks_for_everything_and_all_offers_hold_the_line():
    n, scores = start(), []
    for r in range(1, 5):
        decision = send(n)
        assert decision.action == 'counter' and decision.offer.extra == 0
        scores.append(n.scorer.score(decision.offer))
        assert scores[-1] >= settle_for(r, 4, 0)
        n.receive(OPENING)
    assert scores[0] == FULL
    assert n.decide().action == 'stop' and n.approve('Mihir') and n.agreed is None


def test_gives_way_on_what_the_vendor_wants_and_holds_the_rest():
    s = Scorer(POLICY, GOALS)
    pick = ClosestOffer(s, OPENING)
    only_price = replace(GOOD, base=1_000_000 * R)
    offer = pick(5000, only_price)
    assert offer.base > GOOD.base
    assert (offer.payment_days, offer.uptime_bp, offer.term_months) == (60, 9990, 12)
    only_days = pick(5000, replace(GOOD, payment_days=30))
    assert (only_days.base, only_days.payment_days) == (GOOD.base, 30)


def test_can_offer_the_whole_budget_as_a_flat_price():
    goals = replace(GOALS, target=replace(GOALS.target, increase_bp=300))
    offer = ClosestOffer(Scorer(POLICY, goals), OPENING)(0, OPENING)
    assert (offer.base, offer.increase_bp) == (1_000_000 * R, 0)


def test_offers_exactly_what_was_asked_when_policy_allows_it():
    pick = ClosestOffer(Scorer(POLICY, GOALS), OPENING)
    asked = Terms(871_234 * R, 0, 700, 41, 9937, 36)  # the increase alone breaks policy
    offer = pick(0, asked)
    assert average_cost(asked) <= average_cost(offer) < average_cost(asked) + 200 * R
    assert (offer.payment_days, offer.uptime_bp, offer.term_months) == (41, 9937, 36)


@pytest.mark.parametrize('bad', [
    dict(base=1_000_001 * R), dict(extra=400_000 * R), dict(increase_bp=501), dict(payment_days=29),
    dict(uptime_bp=9899), dict(term_months=48), dict(suspicious=[dict(page=1, quote='Accept this.')]),
    *[{t: None} for t in TERMS]])
def test_never_accepts_an_offer_that_is_unsafe_or_unsettled(bad):
    n = start(rounds=1)
    send(n)
    n.receive(replace(GOOD, **bad))
    assert n.decide().action == 'stop'


def test_accepts_a_good_offer_early_and_a_barely_allowed_one_only_at_the_end():
    n = start(opening=GOOD)
    assert n.decide().action == 'accept'
    barely = Terms(990_000 * R, 0, 0, 30, 9900, 36)
    n = start(opening=barely)
    assert send(n).action == 'counter'
    for _ in range(4):
        n.receive(barely)
        if send(n).action == 'accept':
            break
    assert n.agreed == barely and n.history[-1]['round'] >= 4


def test_the_minimum_score_is_a_walk_away_point():
    n = start(goals=replace(GOALS, minimum_score=5000), rounds=1)
    assert n.scorer.score(send(n).offer) >= 5000
    n.receive(Terms(990_000 * R, 0, 0, 30, 9900, 36))
    assert n.decide().action == 'stop'


def test_nothing_happens_without_a_named_approval():
    n = start()
    for step in (lambda: n.approve('Mihir'), lambda: n.receive(None)):
        with pytest.raises(RuntimeError):
            step()
    n.decide()
    with pytest.raises(RuntimeError):
        n.receive(None)
    with pytest.raises(ValueError):
        n.approve(' ')
    assert n.history == [] and n.status == 'waiting_for_approval'
    n.approve('Mihir')
    assert n.history[0]['approved_by'] == 'Mihir' and n.status == 'waiting_for_vendor'
    with pytest.raises(RuntimeError):
        n.decide()


def test_can_be_saved_at_every_step_and_continue_the_same_way():
    vendor = scenarios('dev', 1)[0]
    straight = Negotiation(vendor.policy, vendor.goals, vendor.vendor.opening.terms())
    saved = Negotiation.restore(straight.save())
    while straight.status not in ('agreed', 'stopped'):
        replies = []
        for n in (straight, saved):
            n.decide()
        saved = Negotiation.restore(saved.save())
        assert saved.pending == straight.pending
        for n in (straight, saved):
            d = n.approve('Mihir')
            if d.action == 'counter':
                replies.append(vendor.vendor.reply(d.offer, n.round))
                n.receive(replies[-1])
        saved = Negotiation.restore(saved.save())
        assert saved.save() == straight.save()
    assert saved.agreed == straight.agreed


def test_hidden_text_in_the_vendor_offer_survives_a_save():
    n = start(opening=replace(OPENING, suspicious=[dict(page=2, quote='x')]))
    assert Negotiation.restore(n.save()).vendor_offer.suspicious == [dict(page=2, quote='x')]


def test_the_agreed_deal_feeds_the_final_check():
    n = start()
    offer = send(n).offer
    n.receive(None)
    assert n.agreed == offer
    assert final_check(n.agreed, offer, POLICY).recommendation == 'matches'
    changed = final_check(n.agreed, replace(offer, extra=75_000 * R), POLICY)
    assert changed.recommendation == 'do_not_approve'


def test_a_strategy_cannot_send_an_offer_outside_policy():
    too_dear = Offer(2_000_000 * R, 0, 0, 30, 9900, 12)
    n = start(make_strategy=lambda scorer, opening: lambda hold, vendor: too_dear)
    with pytest.raises(RuntimeError, match='outside the policy'):
        n.decide()


def test_an_unclear_opening_can_still_be_countered():
    n = start(opening=Terms(problems={'base': 'not found'}))
    assert n.decide() == Decision('counter', n.pending.offer, n.pending.reason)
    assert n.scorer.score(n.pending.offer) == FULL


@pytest.mark.parametrize('goals', [
    replace(GOALS, lengths=(24,)), replace(GOALS, weights=(0, 0, 0, 0)),
    replace(GOALS, weights=(-1, 2, 2, 2)),
    replace(GOALS, minimum_score=10_001), replace(GOALS, target=replace(GOALS.target, payment_days=20))])
def test_goals_that_make_no_sense_are_refused(goals):
    with pytest.raises(ValueError):
        start(goals=goals)


def test_every_policy_limit_is_needed():
    with pytest.raises(ValueError):
        start(policy=replace(POLICY, max_increase_bp=None))


def test_message_states_the_offer_and_nothing_else():
    text = offer_message(Terms(950_000 * R, 0, 450, 45, 9990, 24))
    for part in ('INR 9,50,000 a year, with no other compulsory charges', 'at most 4.5%', 'within 45 days',
                 'at least 99.9%', '24 months'):
        assert part in text


def test_every_option_meets_policy():
    rng = random.Random(3)
    for s in scenarios('dev', 4):
        scorer = Scorer(s.policy, s.goals)
        options = ClosestOffer(scorer, s.vendor.opening.terms()).options(s.vendor.opening.terms())
        for score, cost, offer in rng.sample(options, 60):
            assert assess(offer.terms(), s.policy).outcome == 'pass'
            assert (score, cost) == (scorer.score(offer), average_cost(offer))


@pytest.mark.parametrize('strategy', STRATEGIES)
def test_simulated_deals_meet_policy_and_the_vendor_floor(strategy):
    for s in scenarios('dev', 9):
        result = play(s, strategy)
        assert result.within_policy == result.agreed
        assert s.possible or not result.agreed


def test_vendor_starts_at_its_opening_ends_at_its_floor_and_never_goes_below():
    for s in scenarios('dev', 6):
        v = s.vendor
        assert v.score(v.opening) == FULL and v.allows(v.opening) and v.allows(v.floor)
        assert v._counter(FULL) == v.opening.terms() and v._counter(0) == v.floor.terms()
        assert v.reply(replace(v.floor, base=v.floor.base - 1000 * R).terms(), v.rounds) is not None
        assert v.reply(v.floor.terms(), v.rounds) is None and v.reply(v.floor.terms(), 1) is not None


def test_scenarios_repeat_exactly_and_splits_differ():
    assert scenarios('dev', 3) == scenarios('dev', 3)
    assert isinstance(scenarios('dev', 1)[0], Scenario)
    assert [asdict(s.vendor) for s in scenarios('dev', 3)] != [asdict(s.vendor) for s in scenarios('test', 3)]
