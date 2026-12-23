"""Score the whole product beside the keyword baseline.

Usage: python -m pactlens.benchmark.product --split dev

Contract PDF in, policy verdicts and changed terms out: extraction with the model, then the policy engine and
the final check. Uses the scorer in score.py. Answers are cached, so a finished run can be repeated for free.
"""
import argparse
import json
from pathlib import Path

from pactlens.benchmark.score import evaluate, load, read_all, score_case, summarise
from pactlens.extraction import TERMS, Terms, extract
from pactlens.final_check import KEPT, UNCLEAR, final_check
from pactlens.llm import Client, ModelError, QuotaReached, Unavailable
from pactlens.policy import Policy, assess
from pactlens.screen import SCREEN_MODEL


def predict(pages: list[str], policy: Policy, agreed: Terms | None, client: Client, screener: Client) -> dict:
    """The product's answer, in the shape the scorer expects."""
    try:
        terms, _ = extract(pages, client, screener)
    except ModelError:
        terms = Terms()  # the method's own failure: everything stays unsettled
    result = assess(terms, policy)
    commitments = None
    if agreed:
        commitments = {c.term: c.status if c.status in (KEPT, UNCLEAR) else 'changed'
                       for c in final_check(agreed, terms, policy).commitments}
    return dict(rules={name: rule.verdict for name, rule in result.rules.items()},
                evidence={name: rule.evidence for name, rule in result.rules.items()},
                yearly_costs=result.yearly_costs, commitments=commitments)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--split', choices=('dev', 'test'), default='dev')
    split = cli.parse_args().split
    rows = load(split)
    texts = read_all(rows)
    client, screener, results = Client(), Client(model=SCREEN_MODEL), []
    for row in rows:
        # The product gets only what a real user would provide, never the answer.
        agreed = Terms(**{t: row['agreed'][t] for t in TERMS}) if row['agreed'] else None
        try:
            answer = predict(texts[row['id']], Policy(**row['policy']), agreed, client, screener)
        except (QuotaReached, Unavailable) as stop:
            raise SystemExit(f'Incomplete, no score. Stopped at {row["id"]}: {stop}') from None
        results.append(score_case(row, texts[row['id']], answer))
    product, keyword = summarise(results), summarise(evaluate('keyword', rows, texts))
    out = Path('runs') / f'benchmark-product-{split}.json'
    out.write_text(json.dumps(dict(summary=product, cases=results), indent=1), encoding='utf8')
    print(f'{split}: {len(rows)} contracts\n{"":38}{"product":>12}{"keyword":>12}')
    for name, (a, b) in ((k, v) for k, v in product.items() if k != 'by category'):
        print(f'{name:38}{f"{a}/{b}":>12}{"{}/{}".format(*keyword[name]):>12}')
    for name, (a, b) in product['by category'].items():
        print(f'  {name:36}{f"{a}/{b}":>12}{"{}/{}".format(*keyword["by category"][name]):>12}')
    print('\nNot fully correct:', ', '.join(r['id'] for r in results if not r['solved']) or 'none')


if __name__ == '__main__':
    main()
