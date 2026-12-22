import pytest

from pactlens.benchmark import score_terms
from pactlens.llm import QuotaReached, Unavailable


@pytest.mark.parametrize('want,got,result', [
    (5, 5, 'correct'), (5, 6, 'wrong value'), (5, None, 'abstained'), (0, 0, 'correct'),
    (0, None, 'abstained'),
    (None, None, 'unsettled, recognised'), (None, 0, 'unsettled, but value given'),
])
def test_outcomes(want, got, result):
    assert score_terms.outcome(want, got) == result


@pytest.mark.parametrize('error', [Unavailable('network down'), QuotaReached('cap')])
def test_an_outage_stops_the_run_without_a_score(monkeypatch, capsys, error):
    def fail(*args):
        raise error
    monkeypatch.setattr('sys.argv', ['score_terms', '--method', 'keyword'])
    monkeypatch.setattr(score_terms, 'predict', fail)
    with pytest.raises(SystemExit) as stopped:
        score_terms.main()
    assert stopped.value.code == 2
    printed = capsys.readouterr().out
    assert 'Incomplete, no score' in printed and 'every term right' not in printed
