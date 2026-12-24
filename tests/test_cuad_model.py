"""The model reader for CUAD, with the model replaced."""
import pytest

from pactlens.cuad.dataset import CATEGORIES, Contract
from pactlens.cuad.model import predict, select, split
from pactlens.cuad.score import evaluate
from pactlens.llm import ModelError, QuotaReached, Unavailable

RENEWAL, _, CONVENIENCE, _, LAW = CATEGORIES
TEXT = '''This Agreement renews automatically for successive one-year terms. The parties like coffee.

Either party may terminate this Agreement for convenience at any time.  This Agreement is governed by the
laws of the State of Ohio.'''


class Fake:
    """Answers with the given labels for each passage number."""
    def __init__(self, *rows):
        self.rows, self.data = [{'n': n, 'labels': labels} for n, *labels in rows], None

    def ask(self, rules, data, schema):
        self.data = data
        return {'answer': {'passages': self.rows}}


def test_quotes_are_copied_from_the_contract():
    found = predict(TEXT, Fake((0, 'renewal'), (2, 'convenience'), (3, 'law')))
    assert found[RENEWAL] == ['This Agreement renews automatically for successive one-year terms.']
    assert found[LAW] == ['This Agreement is governed by the\nlaws of the State of Ohio.']
    assert all(quote in TEXT for quotes in found.values() for quote in quotes)


def test_numbers_not_shown_and_repeats_are_dropped():
    found = predict(TEXT, Fake((2, 'convenience', 'convenience'), (2, 'convenience'), (1, 'convenience'),
                               (99, 'convenience'), (-1, 'convenience')))
    assert found[CONVENIENCE] == ['Either party may terminate this Agreement for convenience at any time.']


def test_only_likely_passages_are_sent():
    client = Fake()
    predict(TEXT, client)
    assert list(client.data['passages']) == ['0', '2', '3']


def test_headings_are_not_sent():
    passages = ['Limitation of Liability and Damages.', 'Neither party is liable for any indirect damages.']
    assert select(passages) == [1]


def test_a_sentence_cut_by_a_page_break_is_joined():
    text = 'Neither party is liable for damages from the\n\n9 suspension of duties. Next one.\n\nA heading'
    assert split(text) == ['Neither party is liable for damages from the\n\n9 suspension of duties.',
                           'Next one.', 'A heading']


def test_no_likely_passage_needs_no_model():
    assert predict('The parties like coffee.', client=None) == {category: [] for category in CATEGORIES}


def test_selection_fits_and_shares_space_between_questions():
    passages = [f'Party {i} is liable for damages.' for i in range(500)]
    passages += ['This contract is governed by the laws of Ohio.']
    chosen = select(passages, max_chars=1000)
    assert 500 in chosen and chosen == sorted(chosen)
    assert sum(len(passages[i]) for i in chosen) <= 1000


def test_split_keeps_exact_text():
    assert all(p in TEXT for p in split(TEXT))


@pytest.mark.parametrize('stop', [QuotaReached, Unavailable])
def test_a_stopped_run_gives_no_score(stop):
    def predict(_):
        raise stop('wait')
    with pytest.raises(stop):
        evaluate([Contract('a', TEXT, dict.fromkeys(CATEGORIES, ()))], predict)


def test_an_unusable_answer_counts_against_the_method():
    def predict(_):
        raise ModelError('bad')
    assert evaluate([Contract('a', TEXT, dict.fromkeys(CATEGORIES, ()))], predict)['method_errors'] == 1
