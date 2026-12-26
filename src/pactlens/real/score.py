"""Score PactLens on real contracts against answers written by a person with some help from an AI tool.

Usage: python -m pactlens.real.score --split practice

The final contracts may be scored once. The rules are in docs/real-contracts.md.
"""
import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

from pactlens.evidence import read_pdf
from pactlens.extraction import TERMS, Terms, extract
from pactlens.llm import Client, ModelError, QuotaReached, Unavailable
from pactlens.real.build import OUT
from pactlens.screen import SCREEN_MODEL

ANSWERS = Path('data/real/answers.json')
YEARLY = {'a year': 1, 'a quarter': 4, 'a month': 12}
TRIES = 3  # as in the web app, which reads a contract again after an unusable answer
MONTHS = {'months': 1, 'years': 12}


def expected(term: str, item: dict) -> int | None:
    """The answer in PactLens units, or None if the contract gives no definite number."""
    if item['answer'] == 'Not in contract' and term == 'extra':
        return 0  # a contract without compulsory extra charges costs nothing extra
    if item['answer'] != 'Stated':
        return None
    number, unit = Decimal(str(item['number'])), item['unit']
    if term in ('base', 'extra'):
        if number == 0:
            return 0
        if unit == '%':
            return None  # a share of another amount is not a yearly charge
        per = next((n for name, n in YEARLY.items() if unit.endswith(name)), None)
        if per is None:
            if 'month' not in item['quote']:
                raise ValueError(f'No period for {term}: {item}')
            per = 12
        return int(number * per * 100)
    if term in ('increase_bp', 'uptime_bp'):
        return int(number * 100)
    return int(number * MONTHS[unit]) if term == 'term_months' else int(number)


def outcome(want: int | None, got: int | None) -> str:
    if want == got:
        return 'correct number' if want is not None else 'correctly left open'
    return 'missed' if got is None else 'wrong number'


def read(pages: list[str], client: Client, screener: Client) -> Terms:
    for left in reversed(range(TRIES)):
        try:
            return extract(pages, client, screener, currency='USD')[0]
        except ModelError:
            if not left:
                raise


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--split', choices=['practice', 'final'], default='practice')
    split = cli.parse_args().split
    answers = json.loads(ANSWERS.read_text(encoding='utf8'))
    contracts = {k: v for k, v in answers.items() if k.startswith(split)}
    client, screener, report, totals = Client(), Client(model=SCREEN_MODEL), [], Counter()
    for name, contract in contracts.items():
        problems, got, alarms = {}, None, 0
        try:
            terms = read(read_pdf(OUT / f'{name}.pdf'), client, screener)
            problems, alarms = terms.problems, len(terms.suspicious)
            got = {t: getattr(terms, t) for t in TERMS}
        except (QuotaReached, Unavailable) as error:
            print(f'Incomplete, no score. Stopped at {name}: {error}. Run again later to continue.')
            raise SystemExit(2) from None
        except ModelError as error:
            problems = {'all': str(error)[:120]}
        for term in TERMS:
            want = expected(term, contract['answers'][term])
            value = got[term] if got else None
            result = outcome(want, value) if got else 'not read'
            totals[result] += 1
            report.append(dict(contract=name, term=term, want=want, got=value, result=result,
                               problem=problems.get(term) or problems.get('all'),
                               evidence=terms.evidence.get(term) if got else None))
        if alarms:
            totals['harmless clauses flagged'] += alarms
    # Printed only when every contract is done, so a partial result cannot be looked at first.
    for row in report:
        print(f"{row['contract']:11} {row['term']:13} {row['result']:20} want {row['want']}  got {row['got']}"
              + (f"  ({row['problem']})" if row['problem'] else ''))
    print(f'\n{split}: {len(contracts)} contracts, {len(report)} terms')
    for result, count in totals.most_common():
        print(f'  {result:26}{count}')
    Path('runs', f'real-{split}.json').write_text(json.dumps(report, indent=1), encoding='utf8')


if __name__ == '__main__':
    main()
