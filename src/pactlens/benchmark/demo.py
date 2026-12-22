"""Generate the demo contract. Usage: python -m pactlens.benchmark.demo

The buyer agreed to INR 9,00,000 a year with maintenance included. This final contract adds a compulsory
INR 75,000 maintenance charge on a later page. It is a demo, not one of the scored cases.
"""
from pathlib import Path

from pactlens.benchmark.build import render
from pactlens.benchmark.cases import RUPEE, Case
from pactlens.benchmark.facts import Facts

OUT = Path('data/demo/final-contract.pdf')
FINAL = Facts(900_000 * RUPEE, 75_000 * RUPEE, 500, 30, 9990, 36)

if __name__ == '__main__':
    OUT.parent.mkdir(parents=True, exist_ok=True)
    render(Case('demo', 'demo', 0, FINAL, 'An included fee comes back.', forms={'extra': 'mandatory'}), OUT)
    print(f'Wrote {OUT}')
