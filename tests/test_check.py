import json
from pathlib import Path

import pytest

from pactlens import check
from pactlens.benchmark.demo import FINAL
from pactlens.clauses import select, split_clauses
from pactlens.evidence import read_pdf
from pactlens.extraction import Terms

DEMO = Path('data/demo')


def write(tmp_path, data):
    path = tmp_path / 'deal.json'
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding='utf8')
    return path


def test_demo_deal_is_converted_exactly():
    policy, agreed = check.read_deal(DEMO / 'deal.json')
    assert (policy.max_annual_cost, policy.min_uptime_bp) == (1_000_000_00, 9990)
    assert agreed == Terms(900_000_00, 0, 500, 30, 9990, 36)


@pytest.mark.parametrize('data', [
    '[]', '{}', '{not json', {'policy': []}, {'policy': {'max_cost': 1}},
    {'policy': {'max_yearly_cost': '5'}},
    {'policy': {'max_yearly_cost': -1}}, {'policy': {'max_yearly_cost': True}},
    {'policy': {'min_payment_days': 1.5}}, {'policy': {'min_uptime_percent': 101}},
    {'policy': {}, 'agreed': {'length_months': 0}},
    '{"policy": {"max_yearly_cost": NaN}}', '{"policy": {"max_yearly_cost": 1e999999999}}'])
def test_bad_deal_files_are_refused(tmp_path, data):
    with pytest.raises(ValueError):
        check.read_deal(write(tmp_path, data))


class DemoModel:
    """Stands in for the model: quotes the real clauses of the demo contract."""
    def __init__(self, model=None):
        pass

    def ask(self, system, data, schema):
        if 'suspicious' in schema['properties']:
            return dict(answer={'suspicious': []}, usage={}, cached=False)

        def cite(quote, **values):
            clause = next(c for c, text in data['clauses'].items() if quote in text)
            return dict(status='stated', clause=clause, quote=quote, **values)

        care = cite('INR 75,000 per year', amount=75000, per='year')
        care.pop('status')
        return dict(usage={}, cached=False, answer=dict(
            replacements=[], subscription=cite('INR 900,000 per year', amount=900000, per='year'),
            other_charges=[dict(name='maintenance', compulsory=True, **care)],
            increase=cite('no more than 5%', percent=5), payment=cite('within 30 days', days=30),
            uptime=cite('at least 99.9%', percent=99.9, measures='available'),
            length=cite('36 months', number=36, unit='months')))


def run(monkeypatch, *args):
    monkeypatch.setattr(check, 'Client', DemoModel)
    monkeypatch.setattr('sys.argv', ['check', *map(str, args)])
    check.main()


def test_demo_contract_from_pdf_to_report(monkeypatch, capsys, tmp_path):
    saved = tmp_path / 'report.json'
    run(monkeypatch, DEMO / 'final-contract.pdf', DEMO / 'deal.json', '--json', saved)
    out = capsys.readouterr().out
    assert out.startswith('DO NOT APPROVE')
    assert 'Year 2 costs INR 10,20,000, which is INR 20,000 over' in out
    assert 'INR 2,25,000 more than agreed over 36 months' in out
    assert 'Draft message to the vendor' in out
    assert json.loads(saved.read_text(encoding='utf8'))['impact']['extra_cost'] == 225_000_00


def test_without_an_agreed_deal_only_policy_is_checked(monkeypatch, capsys, tmp_path):
    deal = json.loads((DEMO / 'deal.json').read_text(encoding='utf8'))
    run(monkeypatch, DEMO / 'final-contract.pdf', write(tmp_path, {'policy': deal['policy']}))
    out = capsys.readouterr().out
    assert out.startswith('POLICY CHECK: FAIL') and 'Agreed terms' not in out


def test_a_missing_file_gives_a_short_error(monkeypatch):
    with pytest.raises(SystemExit, match='Could not check the contract'):
        run(monkeypatch, 'nowhere.pdf', DEMO / 'deal.json')


def test_the_demo_charge_reaches_the_model():
    pages = read_pdf(DEMO / 'final-contract.pdf')
    assert FINAL.extra == 75_000_00
    assert any('INR 75,000 per year' in c.text for c in select(split_clauses(pages)))
