from pactlens.benchmark.score import BASE, load
from pactlens.clauses import LONGEST, select, split_clauses
from pactlens.evidence import contains_quote, read_pdf


def test_splits_on_numbered_headings_and_keeps_pages():
    pages = ['Acme | Terms\n1. Fees\nThe fee is INR 500 per year.\n2. Payment\nPay within\n30 days.',
             'Article 3 Term\nThe term is 12 months.']
    clauses = split_clauses(pages)
    assert [(c.page, c.text) for c in clauses] == [
        (1, 'Acme | Terms'), (1, 'Fees The fee is INR 500 per year.'),
        (1, 'Payment Pay within 30 days.'), (2, 'Term The term is 12 months.')]


def test_text_without_headings_is_still_covered():
    lines = [f'line {i} of the text' for i in range(20)]
    assert ' '.join(c.text for c in split_clauses(['\n'.join(lines)])) == ' '.join(lines)


def test_selection_respects_the_limit_and_document_order():
    clauses = split_clauses(
        ['1. Zebra\nNothing here.\n2. Fee\nPay INR 900 per year.\n3. Rate\nUp to 5% per year.'])
    assert [c.id for c in select(clauses)] == ['c2', 'c3']
    assert [c.id for c in select(clauses, max_chars=30)] == ['c2']


def test_selected_clauses_keep_all_decisive_evidence_in_the_longest_contract():
    row = next(r for r in load('dev') if r['id'] == 'hidden-cost-02')
    pages = read_pdf(BASE / row['pdf'])
    chosen = select(split_clauses(pages))
    assert sum(len(c.text) for c in chosen) < sum(map(len, pages)) / 5
    for found in row['answer']['evidence'].values():
        for e in found:
            assert any(c.page == e['page'] and contains_quote(c.text, e['quote']) for c in chosen)


def test_a_long_clause_is_split_between_sentences():
    sentences = [f'The customer pays INR {i} per year for part {i}.' for i in range(100)]
    clauses = split_clauses(['1. Fees\n' + '\n'.join(sentences)])
    assert len(clauses) > 1 and all(len(c.text) <= LONGEST for c in clauses)
    assert ' '.join(c.text for c in clauses) == 'Fees ' + ' '.join(sentences)
    assert all(any(s in c.text for c in clauses) for s in sentences)
