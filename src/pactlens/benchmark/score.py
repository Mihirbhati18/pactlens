"""Score a method. Usage: python -m pactlens.benchmark.score --method keyword

A prediction is a dict with rules, yearly_costs, commitments and evidence, in the same shape
as the answer in cases.json. Missing or malformed parts count as wrong, never as skipped.
The held-out split needs --split test, so nobody tunes against it by accident.
"""
import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from pactlens.benchmark.baseline import METHODS
from pactlens.benchmark.facts import RULES, TERMS, Facts, Policy
from pactlens.evidence import contains_quote, evidence_ok, read_pdf

BASE = Path('data/benchmark')


def load(split: str, base: Path = BASE) -> list[dict]:
    rows = json.loads((base / 'cases.json').read_text(encoding='utf8'))
    return [r for r in rows if split == 'all' or r['split'] == split]


def read_all(rows: list[dict], base: Path = BASE, workers: int = 4) -> dict[str, list[str]]:
    with ProcessPoolExecutor(workers) as pool:
        pages = pool.map(read_pdf, [base / r['pdf'] for r in rows], chunksize=4)
        return {r['id']: p for r, p in zip(rows, pages, strict=True)}


def evidence_complete(pages: list[str], needed: list[dict], cited: object) -> bool:
    """Every decisive clause is cited, and every citation is really on its page."""
    if not isinstance(cited, list) or not all(evidence_ok(pages, c) for c in cited):
        return False
    return all(any(c['page'] == n['page'] and (contains_quote(c['quote'], n['quote'])
                                               or contains_quote(n['quote'], c['quote'])) for c in cited)
               for n in needed)


def score_case(row: dict, pages: list[str], prediction: object) -> dict:
    p = prediction if isinstance(prediction, dict) else {}
    answer = row['answer']
    parts = {k: p.get(k) if isinstance(p.get(k), dict) else {} for k in ('rules', 'commitments', 'evidence')}
    rules = [(rule, answer['rules'][rule], parts['rules'].get(rule, 'missing')) for rule in RULES]
    terms = [(t, answer['commitments'][t], parts['commitments'].get(t, 'missing'))
             for t in TERMS] if row['agreed'] else []
    return dict(
        id=row['id'], category=row['category'], rules=rules, terms=terms,
        solved=all(a == b for _, a, b in rules + terms),
        costs_ok='yearly_costs' in p and p['yearly_costs'] == answer['yearly_costs'],
        evidence=[(rule, evidence_complete(pages, answer['evidence'][rule], parts['evidence'].get(rule)))
                  for rule, want, got in rules if want == got == 'fail'])


def summarise(results: list[dict]) -> dict:
    pairs = Counter((a, b) for r in results for _, a, b in r['rules'])
    terms = Counter((a, b) for r in results for _, a, b in r['terms'])

    def count(counter, want=None, got=None):
        return sum(n for (a, b), n in counter.items() if want in (None, a) and got in (None, b))

    changed = [r for r in results if r['category'] == 'changed-term']
    harmless = [r for r in results if r['category'] == 'harmless-rewrite']

    def flagged(r):
        return any(b != 'kept' for _, _, b in r['terms'])

    categories = sorted({r['category'] for r in results})
    cited = [ok for r in results for _, ok in r['evidence']]
    return {
        'cases fully correct': (sum(r['solved'] for r in results), len(results)),
        'rule verdicts correct': (sum(n for (a, b), n in pairs.items() if a == b), count(pairs)),
        'violations caught': (pairs['fail', 'fail'], count(pairs, 'fail')),
        'violations wrongly passed': (pairs['fail', 'pass'], count(pairs, 'fail')),
        'passing rules wrongly failed': (pairs['pass', 'fail'], count(pairs, 'pass')),
        'unclear terms recognised': (pairs['unclear', 'unclear'], count(pairs, 'unclear')),
        'changed terms caught': (terms['changed', 'changed'], count(terms, 'changed')),
        'kept terms wrongly flagged': (count(terms, 'kept') - terms['kept', 'kept'], count(terms, 'kept')),
        'altered contracts flagged': (sum(map(flagged, changed)), len(changed)),
        'harmless rewrites wrongly flagged': (sum(map(flagged, harmless)), len(harmless)),
        'yearly costs exact': (sum(r['costs_ok'] for r in results), len(results)),
        'caught violations with full evidence': (sum(cited), len(cited)),
        'by category': {c: (sum(r['solved'] for r in results if r['category'] == c),
                            sum(r['category'] == c for r in results)) for c in categories},
    }


def evaluate(method: str, rows: list[dict], texts: dict[str, list[str]]) -> list[dict]:
    results = []
    for row in rows:
        # The method gets only what a real user would provide, never the answer.
        agreed = Facts(**row['agreed']) if row['agreed'] else None
        prediction = METHODS[method](texts[row['id']], Policy(**row['policy']), agreed)
        results.append(score_case(row, texts[row['id']], prediction))
    return results


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--method', choices=[*METHODS, 'all'], default='all')
    cli.add_argument('--split', choices=['dev', 'test', 'all'], default='dev')
    args = cli.parse_args()
    rows = load(args.split)
    texts = read_all(rows)
    names = list(METHODS) if args.method == 'all' else [args.method]
    Path('runs').mkdir(exist_ok=True)
    summaries = {}
    for name in names:
        results = evaluate(name, rows, texts)
        summaries[name] = summarise(results)
        out = Path('runs') / f'benchmark-{name}-{args.split}.json'
        out.write_text(json.dumps(dict(summary=summaries[name], cases=results), indent=1), encoding='utf8')
    print(f'{len(rows)} cases, split: {args.split}\n')
    print(f'{"":38}' + ''.join(f'{n:>14}' for n in names))

    def line(label, values):
        print(f'{label:38}' + ''.join(f'{f"{a}/{b}":>14}' for a, b in values))

    for key in summaries[names[0]]:
        if key != 'by category':
            line(key, [summaries[n][key] for n in names])
    print('\nCases fully correct by category')
    for c in summaries[names[0]]['by category']:
        line('  ' + c, [summaries[n]['by category'][c] for n in names])


if __name__ == '__main__':
    main()
