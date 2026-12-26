"""Split a contract into clauses and pick the ones that can affect the commercial terms.

A 40-page contract does not fit in one request, so this decides what the model gets to see.
Anything missed here is lost, so it leans towards including too much.
"""
import re
from dataclasses import dataclass

from pactlens.evidence import norm

# The number is dropped from the text: models tend to miscopy it, which spoils an otherwise exact quote.
HEADING = re.compile(r'^(?:[A-Z][a-z]+ )?(?:[A-Z]{1,4}-)?\d+(?:\.\d+)*[.)]?\s+(?=[A-Z])')
NUMBER_WORDS = ('one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty|thirty|forty|'
                'forty-five|sixty|ninety')
AMOUNT = re.compile(r'(?:\b(?:INR|Rs\.?|USD|EUR|GBP)|[₹$€£])\s?\d|\d\s?%|\bper ?cent\b', re.I)
SENTENCE_END = re.compile(r'(?<=[.;:])\s+(?=[A-Z(])')
LONGEST = 1000  # characters in one clause. A longer one would push the others out of the request
BUDGET = 14_000  # characters in one request, within the free limit of 8,000 tokens a minute
SIGNALS = (  # pattern, weight
    (r'(?:INR|Rs\.?|₹|USD|\$)\s?\d', 4),
    (rf'\b(?:\d[\d.,]*|{NUMBER_WORDS})\s?(?:%|per ?cent)', 3),
    (rf'\b(?:\d+|{NUMBER_WORDS})\s(?:\w+\s)?(?:day|month|year)s?\b', 2),
    (r'\b(?:fees?|charges?|prices?|pricing|costs?|rates?|payable|'
     r'invoices?|billed|bill|paid|pay(?:ments?)?)\b', 2),
    (r'\b(?:increase|raise|rise|escalat\w+|index\w*|uplift|adjust\w*)\b', 2),
    (r'\b(?:availab\w+|uptime|downtime|outage|unavailab\w+|service level)\b', 1),
    (r'\b(?:must|obligatory|compulsory|mandatory|required to (?:buy|purchase)|condition of using)\b', 1),
    (r'\b(?:despite|notwithstanding|instead of|in place of|replace[sd]?|amended|prevails?|deviation|'
     r'no longer applies|supersede\w*)\b', 2),
    (r'\b(?:term|duration|committed period|initial period)\b', 1),
)


@dataclass(frozen=True)
class Clause:
    id: str
    page: int
    text: str


def _pieces(text: str) -> list[str]:
    """A long clause in pieces of whole sentences, so each quote is still inside one piece."""
    if len(text) <= LONGEST:
        return [text]
    pieces = ['']
    for sentence in SENTENCE_END.split(text):
        if pieces[-1] and len(pieces[-1]) + len(sentence) >= LONGEST:
            pieces.append('')
        pieces[-1] = f'{pieces[-1]} {sentence}'.strip()
    return pieces


def split_clauses(pages: list[str]) -> list[Clause]:
    """Start a clause at each numbered heading, or every few lines if there are none."""
    blocks = []
    for number, page in enumerate(pages, 1):
        lines = [norm(line) for line in page.splitlines() if norm(line)]
        starts = [i for i, line in enumerate(lines) if HEADING.match(line) and len(line) < 90]
        if not starts:
            starts = list(range(0, len(lines), 8))
        if starts and starts[0] != 0:
            starts.insert(0, 0)
        for a, b in zip(starts, [*starts[1:], len(lines)], strict=True):
            text = HEADING.sub('', norm(' '.join(lines[a:b])), count=1)
            blocks += [(number, piece) for piece in _pieces(text)]
    return [Clause(f'c{i}', page, text) for i, (page, text) in enumerate(blocks, 1)]


def relevance(text: str) -> int:
    return sum(weight for pattern, weight in SIGNALS if re.search(pattern, text, re.I))


def select(clauses: list[Clause], max_chars: int = BUDGET) -> list[Clause]:
    """The most relevant clauses that fit, returned in document order."""
    ranked = sorted((c for c in clauses if relevance(c.text)), key=lambda c: -relevance(c.text))
    chosen, size = set(), 0
    for clause in ranked:
        if size + len(clause.text) <= max_chars:
            chosen.add(clause.id)
            size += len(clause.text)
    return [c for c in clauses if c.id in chosen]
