import json

import pytest

from pactlens.evidence import read_pdf
from pactlens.extraction import TERMS
from pactlens.llm import ModelError
from pactlens.real import score
from pactlens.real.build import LONGEST, SIZE, choose, write_pdf
from pactlens.real.score import ANSWERS, expected, outcome

GOOD = 'The hosting fee is $500 per month. '


def test_the_rule_keeps_unused_software_contracts_with_a_visible_price():
    pool = [
        ('A HOSTING AGREEMENT', GOOD),
        ('B HOSTING AGREEMENT', GOOD),                              # already used in the clause test
        ('C SUPPLY AGREEMENT', GOOD),                               # not a software title
        ('D CO-HOSTING AGREEMENT', GOOD),
        ('E HOSTING AGREEMENT', 'The hosting fee is agreed later.'),
        ('F HOSTING AGREEMENT', GOOD + '[***] ' * 4),               # hidden prices
        ('G HOSTING AGREEMENT', GOOD * (LONGEST // len(GOOD) + 1)),
    ]
    assert [title for title, _ in choose(pool, {'B HOSTING AGREEMENT'})] == ['A HOSTING AGREEMENT']


def test_the_most_software_like_contracts_win_and_are_sorted_by_length():
    pool = [(f'{i:02} MAINTENANCE AGREEMENT', 'software $5 ' + 'word ' * i) for i in range(1, 15)]
    assert [title[:2] for title, _ in choose(pool[::-1], set())] == [f'{i:02}' for i in range(1, SIZE + 1)]


def test_the_pdf_keeps_the_text(tmp_path):
    write_pdf('Fees & charges <monthly>\n\nThe fee is $4,000 per month.', tmp_path / 'a.pdf')
    text = ' '.join(read_pdf(tmp_path / 'a.pdf')[0].split())
    assert 'Fees & charges <monthly> The fee is $4,000 per month.' in text


@pytest.mark.parametrize('term, item, value', [
    ('base', dict(answer='Stated', number=450, unit='USD a month'), 5_400_00),
    ('base', dict(answer='Stated', number=24502, unit='USD a year'), 24_502_00),
    ('base', dict(answer='Stated', number=175, unit='other money', quote='$175 per month'), 2_100_00),
    ('base', dict(answer='Not in contract'), None),
    ('extra', dict(answer='Not in contract'), 0),
    ('extra', dict(answer='Stated', number=0, unit='other money'), 0),
    ('extra', dict(answer='Stated', number=17, unit='%'), None),
    ('extra', dict(answer='Unclear'), None),
    ('increase_bp', dict(answer='Stated', number=5, unit='%'), 500),
    ('uptime_bp', dict(answer='Stated', number=99, unit='%'), 9900),
    ('payment_days', dict(answer='Stated', number=30, unit='days'), 30),
    ('term_months', dict(answer='Stated', number=1, unit='years'), 12),
])
def test_answers_become_the_units_of_the_product(term, item, value):
    assert expected(term, item) == value


def test_every_saved_answer_can_be_scored():
    answers = json.loads(ANSWERS.read_text(encoding='utf8'))
    assert len(answers) == SIZE and all(set(c['answers']) == set(TERMS) for c in answers.values())
    for contract in answers.values():
        for term, item in contract['answers'].items():
            expected(term, item)


def test_wrong_and_missing_numbers_are_counted_apart():
    assert [outcome(*pair) for pair in ((5, 5), (None, None), (5, None), (5, 6), (None, 6))] == [
        'correct number', 'correctly left open', 'missed', 'wrong number', 'wrong number']


@pytest.mark.parametrize('failures, works', [(0, True), (2, True), (3, False)])
def test_a_contract_is_tried_three_times(monkeypatch, failures, works):
    calls = []

    def extract(*args, **kwargs):
        calls.append(kwargs)
        if len(calls) <= failures:
            raise ModelError('unusable')
        return 'terms', []

    monkeypatch.setattr(score, 'extract', extract)
    if works:
        assert score.read([], None, None) == 'terms' and len(calls) == failures + 1
    else:
        with pytest.raises(ModelError):
            score.read([], None, None)
        assert len(calls) == 3
