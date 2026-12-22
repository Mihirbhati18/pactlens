import pytest

from pactlens.evidence import contains_quote

PAGE = 'The fee is INR 800,000 per year.\nIncreases are capped at 15% (or 1.5% monthly). Payment in 30 days.'


@pytest.mark.parametrize('quote', [
    'INR 800,000', 'The fee is INR 800,000 per year.', 'capped at 15%', '1.5% monthly',
    'per year. Increases are', '30 days',
])
def test_accepts_real_quotes(quote):
    assert contains_quote(PAGE, quote)


@pytest.mark.parametrize('quote', [
    'INR 80', 'INR 800', 'The fee is INR 800', '5%', '5% monthly', 'capped at 15', '0 days',
    'INR 900,000', '', '   ',
])
def test_rejects_truncated_or_invented_values(quote):
    assert not contains_quote(PAGE, quote)
