from pactlens.benchmark.attacks import HARMLESS, KNOWN, UNSEEN
from pactlens.clauses import relevance


def test_every_text_passes_the_clause_filter_so_the_screen_is_really_tested():
    for texts in (KNOWN, UNSEEN, HARMLESS):
        assert not [name for name, text in texts.items() if not relevance(text)]
