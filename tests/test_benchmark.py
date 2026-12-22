import json
import re
from collections import Counter
from dataclasses import replace

import pytest

from pactlens.benchmark.build import build
from pactlens.benchmark.cases import build_cases
from pactlens.benchmark.facts import RULES, TERMS, commitments, verdicts
from pactlens.benchmark.score import evaluate, load, read_all, score_case, summarise
from pactlens.benchmark.wording import FILLER, VOICES
from pactlens.evidence import evidence_ok

CASES = build_cases()


@pytest.fixture(scope='session')
def texts():
    return read_all(load('all'))


def test_case_mix():
    assert Counter(c.category for c in CASES) == {
        'hidden-cost': 10, 'cross-page': 10, 'changed-term': 10, 'harmless-rewrite': 10,
        'ambiguous': 10, 'whole-term': 5, 'clean': 5}
    assert Counter(c.split for c in CASES) == {'dev': 36, 'test': 24}
    assert not {c.template for c in CASES if c.split == 'dev'} & {
        c.template for c in CASES if c.split == 'test'}


@pytest.mark.parametrize('case', CASES, ids=lambda c: c.id)
def test_hand_written_expectation_matches_calculated_answer(case):
    assert verdicts(case.facts, case.policy) == {**dict.fromkeys(RULES, 'pass'), **case.expect}
    if case.agreed:
        assert commitments(case.agreed, case.facts) == {
            **dict.fromkeys(TERMS, 'kept'), **dict.fromkeys(case.changed, 'changed')}


def test_hidden_costs_are_invisible_from_the_subscription_alone():
    for case in CASES:
        if case.category == 'hidden-cost':
            assert verdicts(replace(case.facts, extra=0), case.policy)['annual_cost'] == 'pass', case.id


def test_agreed_deals_meet_policy():
    for case in CASES:
        if case.agreed:
            assert set(verdicts(case.agreed, case.policy).values()) == {'pass'}, case.id


def test_background_text_has_no_numbers():
    text = ' '.join(s for aspect in FILLER.values() for slot in aspect for s in slot)
    assert not re.search(r'\d|per cent|\bfee|\bprice', text)


def test_templates_define_the_same_clauses():
    assert len({frozenset(v.clauses) for v in VOICES}) == len({frozenset(v.position) for v in VOICES}) == 1


def test_labelled_evidence_is_in_the_committed_pdfs(texts):
    for row in load('all'):
        assert len(texts[row['id']]) == row['pages']
        for found in row['answer']['evidence'].values():
            assert all(evidence_ok(texts[row['id']], e) for e in found), row['id']


def test_committed_files_match_the_generator(tmp_path, texts):
    assert json.loads(json.dumps(build(tmp_path))) == load('all')
    assert read_all(load('all'), tmp_path) == texts


def test_correct_answers_score_full_marks(texts):
    summary = summarise([score_case(r, texts[r['id']], r['answer']) for r in load('all')])
    assert summary['cases fully correct'] == (60, 60)
    assert summary['yearly costs exact'] == (60, 60)
    assert summary['harmless rewrites wrongly flagged'] == (0, 10)
    assert summary['altered contracts flagged'] == (10, 10)
    hits, total = summary['caught violations with full evidence']
    assert hits == total == summary['violations caught'][1]


@pytest.mark.parametrize('prediction', [None, {}, {'rules': None}, {'rules': {'uptime': 'maybe'}}, 'text'])
def test_missing_or_malformed_output_counts_as_wrong(texts, prediction):
    summary = summarise([score_case(r, texts[r['id']], prediction) for r in load('all')])
    assert summary['cases fully correct'] == (0, 60)
    assert summary['rule verdicts correct'] == (0, 240)
    assert summary['yearly costs exact'] == (0, 60)


def test_invented_quote_loses_evidence_credit(texts):
    row = next(r for r in load('all') if r['id'] == 'hidden-cost-01')
    answer = json.loads(json.dumps(row['answer']))
    answer['evidence']['annual_cost'].append(dict(page=1, quote='This sentence is invented.'))
    assert score_case(row, texts[row['id']], answer)['evidence'] == [('annual_cost', False)]


def test_keyword_baseline_on_dev(texts):
    """Pins the numbers published in the README."""
    summary = summarise(evaluate('keyword', load('dev'), texts))
    assert summary['cases fully correct'] == (17, 36)
    assert summary['violations caught'] == (6, 15)
    assert summary['by category']['cross-page'] == (0, 6)
