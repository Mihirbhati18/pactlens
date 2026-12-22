"""Compare negotiation strategies. Usage: python -m pactlens.benchmark.negotiate --split dev

Both strategies face the same simulated vendors, with the same policy, rounds and rule for accepting an offer.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

from pactlens.benchmark.vendors import STYLES, Scenario, scenarios
from pactlens.extraction import Terms
from pactlens.negotiation import FULL, PRICE_STEP, ClosestOffer, Negotiation, Offer, Scorer
from pactlens.policy import PASS, assess, highest_safe_price


class FixedConcession:
    """Baseline: move every term towards its limit by the same share each round, whatever the vendor says."""

    def __init__(self, scorer: Scorer, opening: Terms):
        self.policy, self.goals = scorer.policy, scorer.goals
        wanted = opening.term_months or self.goals.target.term_months
        self.length = min(self.goals.lengths, key=lambda m: abs(m - wanted))

    def __call__(self, hold: int, vendor: Terms) -> Offer | None:
        p, t = self.policy, self.goals.target
        given = FULL - hold

        def move(start: int, end: int) -> int:
            return start + (end - start) * given // FULL

        middle = move(t.term_months, self.length)
        months = min(self.goals.lengths, key=lambda m: abs(m - middle))
        increase = 0 if hold == self.goals.minimum_score else t.increase_bp  # its last offer is a flat price
        top = highest_safe_price(p.max_annual_cost, 0, increase, months)
        low = t.base + t.extra
        base = min(top, max(low, move(low, top) // PRICE_STEP * PRICE_STEP))
        return Offer(base, 0, increase, move(t.payment_days, p.min_payment_days),
                     move(t.uptime_bp, p.min_uptime_bp), months)


STRATEGIES = {'closest': ClosestOffer, 'fixed': FixedConcession}


@dataclass(frozen=True)
class Result:
    scenario: str
    style: str
    possible: bool
    agreed: bool
    within_policy: bool
    score: int      # of the agreed deal, or 0
    rounds: int


def play(scenario: Scenario, strategy: str) -> Result:
    """Run one negotiation. The simulation approves each step in place of a person."""
    vendor = scenario.vendor
    n = Negotiation(scenario.policy, scenario.goals, vendor.opening.terms(), vendor.rounds,
                    make_strategy=STRATEGIES[strategy])
    while n.status not in ('agreed', 'stopped'):
        n.decide()
        decision = n.approve('simulation')
        if decision.action == 'counter':
            n.receive(vendor.reply(decision.offer, n.round))
    deal = n.agreed
    return Result(scenario.id, vendor.style, scenario.possible, deal is not None,
                  deal is not None and assess(deal, scenario.policy).outcome == PASS,
                  n.scorer.score(deal) if deal else 0, min(n.round, n.rounds))


def _play_all(job: tuple[Scenario, str]) -> Result:
    return play(*job)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--split', choices=('dev', 'test'), default='dev')
    split = cli.parse_args().split
    cases, results = scenarios(split), {}
    with ProcessPoolExecutor(4) as pool:
        for name in STRATEGIES:
            results[name] = list(pool.map(_play_all, [(c, name) for c in cases], chunksize=10))
    possible = sum(c.possible for c in cases)
    print(f'{split}: {len(cases)} simulated negotiations, a deal was possible in {possible}\n')
    for name, rows in results.items():
        deals = [r for r in rows if r.agreed]
        print(f'{name}\n  deals reached: {len(deals)}/{possible}')
        for style in STYLES:
            group = [r for r in rows if r.style == style]
            print(f'    {style}: {sum(r.agreed for r in group)}/{sum(r.possible for r in group)}')
        print(f'  deals outside policy: {sum(not r.within_policy for r in deals)}')
        print(f'  average buyer score, no deal counted as 0: '
              f'{sum(r.score for r in rows if r.possible) / possible / 100:.1f}/100')
        print(f'  average round of agreement: {sum(r.rounds for r in deals) / max(1, len(deals)):.1f}\n')
    pairs = [(a, b) for a, b in zip(results['closest'], results['fixed'], strict=True)
             if a.agreed and b.agreed]
    wins = sum(a.score > b.score for a, b in pairs)
    losses = sum(a.score < b.score for a, b in pairs)
    print(f'Both reached a deal in {len(pairs)}: closest scored higher in {wins}, lower in {losses}, '
          f'same in {len(pairs) - wins - losses}')


if __name__ == '__main__':
    main()
