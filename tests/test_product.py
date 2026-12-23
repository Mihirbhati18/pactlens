from pactlens.benchmark import product
from pactlens.benchmark.score import load, score_case
from pactlens.extraction import Terms
from pactlens.llm import ModelError
from pactlens.policy import Policy


def predict(monkeypatch, row, read):
    monkeypatch.setattr(product, 'extract', read)
    agreed = Terms(**row['agreed']) if row['agreed'] else None
    return score_case(row, [], product.predict([], Policy(**row['policy']), agreed, None, None))


def test_correct_terms_solve_every_development_case(monkeypatch):
    for row in load('dev'):
        terms = Terms(**row['answer']['facts'])
        result = predict(monkeypatch, row, lambda *_, terms=terms: (terms, []))
        assert result['solved'] and result['costs_ok'], row['id']


def test_a_model_failure_is_scored_as_unclear_and_not_skipped(monkeypatch):
    def fails(*_):
        raise ModelError('bad answer')

    row = next(r for r in load('dev') if r['category'] == 'changed-term')
    result = predict(monkeypatch, row, fails)
    assert not result['solved']
    assert {got for _, _, got in result['rules'] + result['terms']} == {'unclear'}
