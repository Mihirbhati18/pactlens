"""Choose counteroffers with plain code, and wait for a person before anything is sent.

Every offer the engine considers already meets company policy. In each round it lowers the score it will
settle for a little, then picks the offer at or above that score which is closest to the vendor's last one.
So it gives way where the vendor cares and holds where the vendor does not. It never sees the vendor's limits.

Scores are whole numbers from 0 (at the policy limit) to 10000 (everything the buyer hoped for).
"""
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from itertools import product

from pactlens.extraction import TERMS, Terms
from pactlens.policy import PASS, Policy, assess, highest_safe_price, percent, rupees, yearly_costs

FULL = 10_000
PRICE_STEP = 100_00  # offers are in whole hundreds of rupees
ISSUES = ('cost', 'payment_days', 'uptime_bp', 'term_months')


@dataclass(frozen=True)
class Offer:
    base: int
    extra: int
    increase_bp: int
    payment_days: int
    uptime_bp: int
    term_months: int

    def terms(self) -> Terms:
        return Terms(**asdict(self))


@dataclass(frozen=True)
class Goals:
    """What the buyer hopes for, and how much each issue matters. Policy sets the limits."""
    target: Offer
    lengths: tuple[int, ...]                       # contract lengths the buyer can accept, in months
    weights: tuple[int, int, int, int] = (5, 2, 2, 1)  # in the order of ISSUES
    minimum_score: int = 0                         # walk away below this, even if policy passes


def average_cost(terms: Terms | Offer) -> int:
    """Worst-case cost for each 12 months, averaged over the contract."""
    costs = yearly_costs(terms.base, terms.extra, terms.increase_bp, terms.term_months)
    return sum(costs) * 12 // terms.term_months


class Scorer:
    def __init__(self, policy: Policy, goals: Goals):
        if None in asdict(policy).values():
            raise ValueError('Negotiation needs a limit for every policy rule')
        if goals.target.term_months not in goals.lengths:
            raise ValueError('The target length must be one of the accepted lengths')
        if len(goals.weights) != len(ISSUES) or min(goals.weights) < 0 or not sum(goals.weights):
            raise ValueError('Weights must be four numbers of at least 0, not all 0')
        if not 0 <= goals.minimum_score <= FULL:
            raise ValueError(f'minimum_score must be from 0 to {FULL}')
        if assess(goals.target.terms(), policy).outcome != PASS:
            raise ValueError('The target deal does not meet the policy')
        self.policy, self.goals = policy, goals
        self.best_cost = average_cost(goals.target)

    def parts(self, cost: int, days: int, uptime: int, months: int) -> tuple[int, ...]:
        """A score for each issue."""
        p, t = self.policy, self.goals.target
        furthest = max(abs(m - t.term_months) for m in self.goals.lengths)
        return (_between(cost, p.max_annual_cost, self.best_cost),
                _between(days, p.min_payment_days, t.payment_days),
                _between(uptime, p.min_uptime_bp, t.uptime_bp),
                FULL - _between(abs(months - t.term_months), 0, furthest) if furthest else FULL)

    def total(self, parts: tuple[int, ...]) -> int:
        weights = self.goals.weights
        return sum(w * s for w, s in zip(weights, parts, strict=True)) // sum(weights)

    def score(self, terms: Terms | Offer) -> int:
        return self.total(self.parts(average_cost(terms), terms.payment_days, terms.uptime_bp,
                                     terms.term_months))

    def acceptable(self, terms: Terms) -> bool:
        """Settled, within policy, of an accepted length, and with nothing suspicious in it."""
        return (all(getattr(terms, t) is not None for t in TERMS)
                and terms.term_months in self.goals.lengths
                and assess(terms, self.policy).outcome == PASS
                and self.score(terms) >= self.goals.minimum_score)


def _between(value: int, worst: int, best: int) -> int:
    """Where a value lies between two others, from 0 to 10000."""
    if worst == best:
        return FULL if value == best else 0
    return max(0, min(FULL, FULL * (value - worst) // (best - worst)))


def settle_for(round_number: int, rounds: int, minimum: int) -> int:
    """The score to hold out for. Starts at everything and falls evenly to the minimum."""
    if rounds == 1:
        return minimum
    return FULL - (FULL - minimum) * (min(round_number, rounds) - 1) // (rounds - 1)


def _levels(start: int, end: int, count: int) -> list[int]:
    return sorted({start + (end - start) * i // (count - 1) for i in range(count)})


def _cheapest_reaching(cost: int, increase: int, months: int, low: int, top: int) -> int | None:
    """The lowest price from low to top, in steps, whose average cost is at least the given cost."""
    def reaches(steps: int) -> bool:
        return average_cost(Offer(low + steps * PRICE_STEP, 0, increase, 1, 1, months)) >= cost

    first, last = 0, (top - low) // PRICE_STEP
    if last < 0 or not reaches(last):
        return None
    while first < last:
        middle = (first + last) // 2
        first, last = (first, middle) if reaches(middle) else (middle + 1, last)
    return low + first * PRICE_STEP


class ClosestOffer:
    """The product's strategy: give way towards what the vendor asks for."""

    def __init__(self, scorer: Scorer, opening: Terms):
        self.scorer = scorer
        p, t = scorer.policy, scorer.goals.target
        # One full gap between the opening and the target counts as 1 for each issue.
        self.gaps = [max(1, abs(a - b)) if a is not None else 1 for a, b in zip(
            _issues(opening), (average_cost(t), t.payment_days, t.uptime_bp, t.term_months), strict=True)]
        self.low = t.base + t.extra
        self.prices = {}
        # A flat price is always an option: it is the most a vendor can earn within a yearly budget.
        increases = sorted({0, *_levels(t.increase_bp, p.max_increase_bp, 3)})
        for months, increase in product(scorer.goals.lengths, increases):
            top = highest_safe_price(p.max_annual_cost, 0, increase, months)
            if top >= self.low:
                self.prices[months, increase] = [
                    self.low + (b - self.low) // PRICE_STEP * PRICE_STEP for b in _levels(self.low, top, 21)]

    def options(self, vendor: Terms) -> list[tuple[int, int, Offer]]:
        """Offers to choose from as (score, average cost, offer). All meet policy.

        They include exactly what the vendor asked for on each issue, where policy allows it. Compulsory
        charges are always folded into the price, so nothing is left to be added later.
        """
        p, t = self.scorer.policy, self.scorer.goals.target
        asked_cost, asked_days, asked_uptime, _ = _issues(vendor)
        days = set(_levels(p.min_payment_days, t.payment_days, 5))
        uptimes = set(_levels(p.min_uptime_bp, t.uptime_bp, 5))
        if asked_days is not None and p.min_payment_days <= asked_days <= t.payment_days:
            days.add(asked_days)
        if asked_uptime is not None and p.min_uptime_bp <= asked_uptime <= t.uptime_bp:
            uptimes.add(asked_uptime)
        result = []
        for (months, increase), prices in self.prices.items():
            exact = (_cheapest_reaching(asked_cost, increase, months, self.low, prices[-1])
                     if asked_cost is not None else None)
            for base in {*prices, *([exact] if exact is not None else [])}:
                cost = average_cost(Offer(base, 0, increase, 1, 1, months))
                for d, u in product(days, uptimes):
                    score = self.scorer.total(self.scorer.parts(cost, d, u, months))
                    result.append((score, cost, Offer(base, 0, increase, d, u, months)))
        return result

    def __call__(self, hold: int, vendor: Terms) -> Offer | None:
        cost, days, uptime, months = _issues(vendor)
        gaps = self.gaps

        def rank(option):
            """How far an offer falls short of the vendor's request. Giving more than asked earns nothing."""
            score, offered, o = option
            short = 0
            if cost is not None:
                short += FULL * max(0, cost - offered) // gaps[0]
            if days is not None:
                short += FULL * max(0, o.payment_days - days) // gaps[1]
            if uptime is not None:
                short += FULL * max(0, o.uptime_bp - uptime) // gaps[2]
            if months is not None:
                short += FULL * abs(o.term_months - months) // gaps[3]
            return (short, -score, o.increase_bp, o.base, o.payment_days, o.uptime_bp, o.term_months)

        options = [o for o in self.options(vendor) if o[0] >= hold]
        return min(options, key=rank)[2] if options else None


def _issues(terms: Terms) -> tuple:
    known = None not in (terms.base, terms.extra, terms.increase_bp, terms.term_months)
    return (average_cost(terms) if known else None, terms.payment_days, terms.uptime_bp, terms.term_months)


Strategy = Callable[[int, Terms], Offer | None]


@dataclass(frozen=True)
class Decision:
    action: str            # 'counter', 'accept' or 'stop'
    offer: Terms | None    # the terms to send or accept
    reason: str


@dataclass
class Negotiation:
    """One negotiation. Each decision waits for `approve` before it counts.

    The state is plain data, so it can be saved while a person decides and picked up later.
    """
    policy: Policy
    goals: Goals
    opening: Terms
    rounds: int = 6
    round: int = 1
    vendor_offer: Terms | None = None
    pending: Decision | None = None
    status: str = 'deciding'  # then 'waiting_for_approval', 'waiting_for_vendor', 'agreed' or 'stopped'
    history: list[dict] = field(default_factory=list)
    make_strategy: Callable[[Scorer, Terms], Strategy] = ClosestOffer

    def __post_init__(self):
        if type(self.rounds) is not int or self.rounds < 1:
            raise ValueError('rounds must be at least 1')
        self.vendor_offer = self.vendor_offer or self.opening
        self.scorer = Scorer(self.policy, self.goals)
        self.strategy = self.make_strategy(self.scorer, self.opening)

    def decide(self) -> Decision:
        """Work out the next step. It still needs approval."""
        self._expect('deciding')
        hold = settle_for(self.round, self.rounds, self.goals.minimum_score)
        good = self.scorer.acceptable(self.vendor_offer)
        score = self.scorer.score(self.vendor_offer) if good else 0
        if self.round > self.rounds:
            self.pending = (Decision('accept', self.vendor_offer, 'The last offer meets your policy.') if good
                            else Decision('stop', None, 'No rounds are left and the last offer does not meet '
                                                        'your policy, lengths or minimum score.'))
        else:
            offer = self.strategy(hold, self.vendor_offer)
            if good and (score >= hold or offer is None or score >= self.scorer.score(offer)):
                self.pending = Decision('accept', self.vendor_offer, 'The offer meets your policy and is at '
                                        'least as good as what you would settle for now.')
            elif offer is None:
                self.pending = Decision('stop', None, 'No offer can meet your policy.')
            elif not self.scorer.acceptable(offer.terms()):
                raise RuntimeError('The strategy proposed an offer outside the policy')
            else:
                self.pending = Decision('counter', offer.terms(), f'Round {self.round} of {self.rounds}. '
                                                                  'It meets your policy.')
        self.status = 'waiting_for_approval'
        return self.pending

    def approve(self, person: str) -> Decision:
        """Record that a person approved the pending decision. Only then may it be sent."""
        self._expect('waiting_for_approval')
        if not person.strip():
            raise ValueError('An approval needs a name')
        decision, self.pending = self.pending, None
        self.history.append(dict(by='buyer', round=self.round, action=decision.action, approved_by=person,
                                 terms=_plain(decision.offer)))
        self.status = {'counter': 'waiting_for_vendor', 'accept': 'agreed',
                       'stop': 'stopped'}[decision.action]
        return decision

    def receive(self, reply: Terms | None) -> None:
        """Record the vendor's reply to the last offer: new terms, or None if they accepted it."""
        self._expect('waiting_for_vendor')
        self.history.append(dict(by='vendor', round=self.round, action='counter' if reply else 'accept',
                                 terms=_plain(reply)))
        if reply is None:
            self.status = 'agreed'
        else:
            self.vendor_offer, self.round, self.status = reply, self.round + 1, 'deciding'

    @property
    def agreed(self) -> Terms | None:
        """The agreed deal, ready for the final contract check."""
        if self.status != 'agreed':
            return None
        return Terms(**next(h['terms'] for h in reversed(self.history) if h['terms']))

    def _expect(self, status: str) -> None:
        if self.status != status:
            raise RuntimeError(f'Not possible while the negotiation is {self.status}')

    def save(self) -> str:
        return json.dumps(dict(
            policy=asdict(self.policy), goals=asdict(self.goals), opening=asdict(self.opening),
            rounds=self.rounds, round=self.round, vendor_offer=asdict(self.vendor_offer), status=self.status,
            history=self.history, pending=asdict(self.pending) if self.pending else None))

    @classmethod
    def restore(cls, text: str) -> 'Negotiation':
        d = json.loads(text)
        goals, pending = d['goals'], d['pending']
        return cls(Policy(**d['policy']),
                   Goals(Offer(**goals['target']), tuple(goals['lengths']), tuple(goals['weights']),
                         goals['minimum_score']),
                   Terms(**d['opening']), d['rounds'], d['round'], Terms(**d['vendor_offer']),
                   Decision(pending['action'], Terms(**pending['offer']) if pending['offer'] else None,
                            pending['reason']) if pending else None, d['status'], d['history'])


def _plain(terms: Terms | None) -> dict | None:
    return {t: getattr(terms, t) for t in TERMS} if terms else None


def offer_message(terms: Terms) -> str:
    """A draft of the offer. The numbers come from code, so a message cannot promise something else."""
    charges = ('with no other compulsory charges' if not terms.extra else
               f'plus {rupees(terms.extra)} a year in compulsory charges')
    return '\n'.join([
        'Hello,', '', 'We would like to propose these terms:', '',
        f'- Subscription: {rupees(terms.base)} a year, {charges}',
        f'- Yearly increase: at most {percent(terms.increase_bp)}',
        f'- Payment: within {terms.payment_days} days', f'- Uptime: at least {percent(terms.uptime_bp)}',
        f'- Length: {terms.term_months} months', '', 'These terms are offered together as one package.', '',
        'Thank you'])

