"""Check a contract PDF. Usage: python -m pactlens.check contract.pdf deal.json

deal.json holds your policy and, for a final contract, the agreed terms, in rupees and percentages.
See data/demo/deal.json. The contract text is sent to the model provider, so use only fictional or public
contracts on a free plan.
"""
import argparse
import json
from decimal import Decimal
from pathlib import Path

from pactlens.evidence import read_pdf
from pactlens.extraction import Terms, extract
from pactlens.final_check import FinalReport, correction_request, final_check
from pactlens.llm import Client, ModelError, QuotaReached, Unavailable
from pactlens.policy import Assessment, Policy, assess, rupees
from pactlens.screen import SCREEN_MODEL

_POLICY = {'max_yearly_cost': ('max_annual_cost', 100),
           'max_yearly_increase_percent': ('max_increase_bp', 100),
           'min_payment_days': ('min_payment_days', 1), 'min_uptime_percent': ('min_uptime_bp', 100)}
_AGREED = {'yearly_price': ('base', 100), 'compulsory_yearly_charges': ('extra', 100),
           'max_yearly_increase_percent': ('increase_bp', 100), 'payment_days': ('payment_days', 1),
           'uptime_percent': ('uptime_bp', 100), 'length_months': ('term_months', 1)}


def _convert(section: str, values: object, names: dict) -> dict:
    if not isinstance(values, dict):
        raise ValueError(f'"{section}" must be an object')
    if unknown := set(values) - set(names):
        raise ValueError(f'Unknown entry in "{section}": {", ".join(sorted(unknown))}. '
                         f'Allowed: {", ".join(names)}')
    result = {}
    for name, value in values.items():
        target, scale = names[name]
        if isinstance(value, bool) or not isinstance(value, (int, Decimal)) or not 0 <= value <= 10**12:
            raise ValueError(f'"{name}" must be a number from 0 to {10**12}')
        scaled = Decimal(value) * scale
        if scaled != int(scaled):
            raise ValueError(f'"{name}" has too many decimal places')
        if name == 'length_months' and scaled == 0:
            raise ValueError('"length_months" must be at least 1')
        result[target] = int(scaled)
    return result


def read_deal(path: Path) -> tuple[Policy, Terms | None]:
    data = json.loads(path.read_text(encoding='utf-8-sig'), parse_float=Decimal)
    if not isinstance(data, dict) or 'policy' not in data:
        raise ValueError('The deal file needs a "policy" section')
    agreed = Terms(**_convert('agreed', data['agreed'], _AGREED)) if data.get('agreed') else None
    return Policy(**_convert('policy', data['policy'], _POLICY)), agreed


def _pages(evidence: list[dict]) -> str:
    pages = sorted({e['page'] for e in evidence})
    return f'  [page {", ".join(map(str, pages))}]' if pages else ''


def show(assessment: Assessment, report: FinalReport | None) -> str:
    lines = []
    if report:
        title = {'do_not_approve': 'DO NOT APPROVE', 'review': 'NEEDS REVIEW',
                 'matches': 'MATCHES THE AGREED DEAL'}[report.recommendation]
        lines += [title, '', 'Agreed terms']
        lines += [f'  {c.status.replace("_", " ").upper():12}{c.summary}{_pages(c.evidence)}'
                  for c in report.commitments]
        lines.append('')
    else:
        lines += [f'POLICY CHECK: {assessment.outcome.upper()}', '']
    lines.append('Company policy, every year')
    lines += [f'  {r.verdict.upper():12}{r.reason}{_pages(r.evidence)}' for r in assessment.rules.values()
              if r.verdict != 'not_applicable']
    if report and report.impact:
        i = report.impact
        change = 'more' if i.extra_cost > 0 else 'less'
        lines += ['', 'Money']
        lines.append(f'  {rupees(abs(i.extra_cost))} {change} than agreed over {i.shared_months} months'
                     if i.extra_cost else f'  Same cost as agreed over {i.shared_months} months')
        if i.added_months:
            lines.append(f'  {rupees(i.added_cost)} for {i.added_months} extra months of commitment')
    elif report:
        lines += ['', 'Money', '  The difference cannot be worked out, because a cost is not settled.']
    if assessment.suspicious:
        lines += ['', 'Text that tries to steer a reviewer. It was ignored:']
        lines += [f'  "{s["quote"][:200]}"  [page {s["page"]}]' for s in assessment.suspicious]
    return '\n'.join(lines)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('contract', type=Path)
    cli.add_argument('deal', type=Path)
    cli.add_argument('--json', type=Path, help='also save the full result here')
    args = cli.parse_args()
    try:
        policy, agreed = read_deal(args.deal)
        terms, _ = extract(read_pdf(args.contract), Client(), Client(model=SCREEN_MODEL))
    except (OSError, ValueError, ModelError, QuotaReached, Unavailable) as error:
        raise SystemExit(f'Could not check the contract: {error}') from None
    report = final_check(agreed, terms, policy) if agreed else None
    assessment = report.assessment if report else assess(terms, policy)
    print(show(assessment, report))
    if report and (message := correction_request(report)):
        print('\nDraft message to the vendor\n---\n' + message)
    if args.json:
        args.json.write_text(json.dumps((report or assessment).as_dict(), indent=1), encoding='utf8')


if __name__ == '__main__':
    main()
