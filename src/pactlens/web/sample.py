"""The sample deal: a vendor's first contract, a practice vendor, and a final contract that breaks a promise.

Usage: python -m pactlens.web.sample  (writes the first contract PDF)
"""
import shutil
from pathlib import Path

from pactlens.benchmark.vendors import Vendor
from pactlens.negotiation import Goals, Offer
from pactlens.policy import Policy

R = 100  # paise in a rupee
DEMO = Path('data/demo')
FIRST, FINAL = DEMO / 'first-contract.pdf', DEMO / 'final-contract.pdf'
TRY = DEMO / 'payroll-agreement.pdf'  # for visitors who want to try an upload, see payroll.py
ANSWERS = DEMO / 'answers'  # the model's saved answers for both contracts
NAME = 'Sample: support desk software'
ROUNDS = 5
POLICY = Policy(1_000_000 * R, 500, 30, 9990)
GOALS = Goals(Offer(800_000 * R, 0, 0, 60, 9995, 24), (24, 36))
OPENING = Offer(1_020_000 * R, 75_000 * R, 1000, 10, 9900, 36)
AGREED = Offer(900_000 * R, 0, 500, 30, 9990, 36)  # what the negotiation should end with

# The vendor settles in the round before the buyer's last decision, on the deal in the README.
VENDOR = Vendor(OPENING, AGREED, (5, 2, 2, 1), 'even', ROUNDS - 1)


def save_answers(cache: Path = Path('runs') / 'cache') -> None:
    """Put the saved answers in the cache, so opening the sample never uses the AI limit.

    Only the model call is replayed. Reading the PDF and checking the evidence still run every time.
    """
    cache.mkdir(parents=True, exist_ok=True)
    for answer in ANSWERS.glob('*.json'):
        if not (cache / answer.name).exists():
            shutil.copyfile(answer, cache / answer.name)


def main() -> None:
    from pactlens.benchmark.build import render
    from pactlens.benchmark.cases import Case
    from pactlens.benchmark.facts import Facts

    facts = Facts(OPENING.base, OPENING.extra, OPENING.increase_bp, OPENING.payment_days, OPENING.uptime_bp,
                  OPENING.term_months)
    render(Case('demo-first', 'demo', 0, facts, 'The first contract.', forms={'extra': 'mandatory'}), FIRST)
    print(f'Wrote {FIRST}')


if __name__ == '__main__':
    main()
