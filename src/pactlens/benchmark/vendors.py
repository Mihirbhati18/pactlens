"""Simulated vendors with private limits, for testing negotiation strategies.

They are simple rules written for this benchmark. They are not evidence of how real vendors behave.
"""
import random
from dataclasses import dataclass

from pactlens.extraction import Terms
from pactlens.negotiation import FULL, Goals, Offer, average_cost
from pactlens.policy import Policy

R = 100  # paise in a rupee
STYLES = ('even', 'trader', 'late')


@dataclass(frozen=True)
class Vendor:
    """Private: the buyer's code only ever sees the terms this vendor sends."""
    opening: Offer
    floor: Offer                    # the least it would take on every issue
    weights: tuple[int, int, int, int]
    # 'even' gives way on everything together, 'trader' first on what it cares about least,
    # and 'late' is a trader that holds out until the end.
    style: str
    rounds: int

    def _shares(self, offer: Terms | Offer) -> list[int]:
        """For each issue, 10000 at its opening and 0 at its floor. Negative is below the floor."""
        a, b = self.opening, self.floor
        pairs = ((average_cost(offer), average_cost(a), average_cost(b)),
                 (offer.payment_days, a.payment_days, b.payment_days),
                 (offer.uptime_bp, a.uptime_bp, b.uptime_bp),
                 (offer.term_months, a.term_months, b.term_months))
        return [FULL if best == worst and value == best else -1 if best == worst
                else FULL * (value - worst) // (best - worst) for value, best, worst in pairs]

    def allows(self, offer: Terms | Offer) -> bool:
        return min(self._shares(offer)) >= 0

    def score(self, offer: Terms | Offer) -> int:
        shares = [min(FULL, s) for s in self._shares(offer)]
        return sum(w * s for w, s in zip(self.weights, shares, strict=True)) // sum(self.weights)

    def _holds(self, round_number: int) -> int:
        """The score it wants in a round, reaching 0 in the last one."""
        used = FULL * round_number // self.rounds
        return FULL - (used * used // FULL if self.style == 'late' else used)

    def _counter(self, hold: int) -> Terms:
        shares = [hold] * 4
        if self.style != 'even':
            shares, spare = [FULL] * 4, (FULL - hold) * sum(self.weights)
            for i in sorted(range(4), key=lambda i: self.weights[i]):
                cut = min(FULL, spare // self.weights[i])
                shares[i] -= cut
                spare -= cut * self.weights[i]

        def at(name: str, share: int) -> int:
            best, worst = getattr(self.opening, name), getattr(self.floor, name)
            return worst + (best - worst) * share // FULL

        months = min((self.opening.term_months, self.floor.term_months),
                     key=lambda m: abs(m - at('term_months', shares[3])))
        return Terms(at('base', shares[0]), at('extra', shares[0]), at('increase_bp', shares[0]),
                     at('payment_days', shares[1]), at('uptime_bp', shares[2]), months)

    def reply(self, offer: Terms, round_number: int) -> Terms | None:
        """None to accept, or a counteroffer."""
        hold = self._holds(round_number)
        return None if self.allows(offer) and self.score(offer) >= hold else self._counter(hold)


@dataclass(frozen=True)
class Scenario:
    id: str
    policy: Policy
    goals: Goals
    vendor: Vendor

    @property
    def possible(self) -> bool:
        """Whether any deal within the buyer's policy is also within the vendor's limits."""
        p = self.policy
        return any(self.vendor.allows(Offer(p.max_annual_cost, 0, 0, p.min_payment_days, p.min_uptime_bp, m))
                   for m in self.goals.lengths)


def scenarios(split: str, count: int = 200, rounds: int = 6) -> list[Scenario]:
    """Random situations. The held-out split is for one final comparison, not for tuning."""
    result = []
    for n in range(count):
        rng = random.Random(f'pactlens-{split}-{n}')
        budget = rng.randrange(400, 5001, 50) * 1000 * R
        policy = Policy(budget, rng.choice((400, 500, 600, 800)), rng.choice((15, 30)),
                        rng.choice((9900, 9950)))
        target = Offer(budget * rng.randrange(60, 81) // 100, 0, rng.choice((0, 200, 300)),
                       rng.choice((45, 60)), rng.choice((9990, 9995)), 12)
        goals = Goals(target, (12, 24, 36), tuple(rng.randrange(1, 6) for _ in range(4)))
        opening = Offer(budget * rng.randrange(95, 126) // 100, budget * rng.choice((0, 5, 10)) // 100,
                        rng.choice((500, 800, 1000, 1200)), rng.choice((7, 10, 15)),
                        rng.choice((9800, 9900)), 36)
        floor = Offer(budget * rng.randrange(70, 106) // 100, 0, rng.choice((0, 300, 500)),
                      rng.choice((30, 30, 45, 60)), rng.choice((9950, 9950, 9990)),
                      rng.choice((12, 24, 36)))
        vendor = Vendor(opening, floor, tuple(rng.randrange(1, 6) for _ in range(4)), STYLES[n % 3], rounds)
        result.append(Scenario(f'{split}-{n + 1:03d}', policy, goals, vendor))
    return result
