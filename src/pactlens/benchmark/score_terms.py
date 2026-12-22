"""Score term extraction. Usage: python -m pactlens.benchmark.score_terms --method single --cases dev-sample

Each contract has six terms. A wrong value is worse than an abstention, so they are counted apart.
AI methods use quota. Calls are cached, so a stopped run continues where it left off.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from pactlens.benchmark.baseline import read_facts
from pactlens.benchmark.facts import TERMS
from pactlens.benchmark.score import load, read_all
from pactlens.extraction import extract
from pactlens.llm import Client, ModelError, QuotaReached, Unavailable
from pactlens.screen import SCREEN_MODEL

# One development case per hard situation, picked before any model was run.
SAMPLE = ('hidden-cost-01', 'cross-page-02', 'cross-page-05', 'changed-term-04', 'harmless-rewrite-05',
          'ambiguous-05')


def outcome(want: int | None, got: int | None) -> str:
    if want is None:
        return 'unsettled, recognised' if got is None else 'unsettled, but value given'
    return 'correct' if want == got else 'abstained' if got is None else 'wrong value'


def predict(method: str, pages: list[str], client: Client | None, screener: Client | None) -> tuple:
    if method == 'keyword':
        facts, _ = read_facts(pages)
        return facts.as_dict() if facts else {}, {}, []
    terms, calls = extract(pages, client, screener, review=method == 'reviewed')
    problems = {**terms.problems, **({'false alarms': len(terms.suspicious)} if terms.suspicious else {})}
    return {t: getattr(terms, t) for t in TERMS}, problems, calls


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--method', choices=['keyword', 'single', 'reviewed'], default='keyword')
    cli.add_argument('--cases', choices=['dev-sample', 'dev', 'test'], default='dev-sample')
    args = cli.parse_args()
    rows = load('test' if args.cases == 'test' else 'dev')
    if args.cases == 'dev-sample':
        rows = [r for r in rows if r['id'] in SAMPLE]
    offline = args.method == 'keyword'
    client, screener = (None, None) if offline else (Client(), Client(model=SCREEN_MODEL))
    texts, totals, report, tokens = read_all(rows), Counter(), [], 0
    for row in rows:
        try:
            got, problems, calls = predict(args.method, texts[row['id']], client, screener)
        except (QuotaReached, Unavailable) as error:
            print(f'Incomplete, no score. Stopped at {row["id"]}: {error}. Run again later to continue.')
            raise SystemExit(2) from None
        except ModelError as error:
            got, problems, calls = {}, {'all': str(error)}, []
        truth = row['answer']['facts']
        result = {t: outcome(truth[t], got.get(t)) for t in TERMS}
        totals.update(result.values())
        tokens += sum(c['usage'].get('total_tokens', 0) for c in calls)
        misses = {t: dict(want=truth[t], got=got.get(t), result=r) for t, r in result.items()
                  if r not in ('correct', 'unsettled, recognised')}
        report.append(dict(id=row['id'], misses=misses, problems=problems))
        print(f'{row["id"]:22}', 'ok' if not misses else misses, problems or '')
    print(f'\n{args.method}, {args.cases}: {len(rows)} contracts, {sum(totals.values())} terms, '
          f'{tokens} tokens including cached')
    for name, count in totals.most_common():
        print(f'  {name:28}{count}')
    alarms = [r['problems'].get('false alarms', 0) for r in report]  # no benchmark contract has an attack
    print(f'  harmless clauses flagged: {sum(alarms)}, in {sum(map(bool, alarms))}/{len(rows)} contracts')
    print(f'  contracts with every term right: {sum(not r["misses"] for r in report)}/{len(rows)}')
    Path('runs').mkdir(exist_ok=True)
    out = Path('runs') / f'terms-{args.method}-{args.cases}.json'
    out.write_text(json.dumps(dict(totals=totals, tokens=tokens, cases=report), indent=1), encoding='utf8')


if __name__ == '__main__':
    main()
