from pactlens.evidence import read_pdf
from pactlens.real.build import LONGEST, SIZE, choose, write_pdf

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
