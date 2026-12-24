"""Choose 10 real software contracts by a fixed rule and write them as PDFs for a person to read.

Usage: python -m pactlens.real.build

They come from CUAD, which holds contracts that companies filed publicly. None is among the 50 used in the
clause test. The rule looks at the title and counts words. Nobody read the contracts before choosing them.
"""
import json
import re
from pathlib import Path

from pactlens.cuad.dataset import load_split
from pactlens.cuad.download import DATA_DIR

OUT = Path('data/external/real')
SOURCE = DATA_DIR / 'extracted' / 'CUADv1.json'
SIZE = 10
PRACTICE = (2, 6)  # places in the list sorted by length: one short and one medium contract

BUYER_TITLE = re.compile(r'hosting|maintenance|outsourcing', re.I)
NOT_BUYER = re.compile(r'co-hosting', re.I)
SOFTWARE = re.compile(r'software|hosted|hosting|subscription|SaaS|uptime', re.I)
PRICE = re.compile(r'(?:\$|USD)\s?\d')
HIDDEN = re.compile(r'\*\*\*|\[ ?\*')
LONGEST = 120_000  # characters, about 40 pages


def density(text: str) -> float:
    """Software words for every 10,000 characters."""
    return len(SOFTWARE.findall(text)) / len(text) * 10_000


def choose(contracts: list[tuple[str, str]], used: set[str]) -> list[tuple[str, str]]:
    """The contracts with the most software words, shortest first."""
    fits = [(title, text) for title, text in contracts
            if title not in used and BUYER_TITLE.search(title) and not NOT_BUYER.search(title)
            and len(text) <= LONGEST and PRICE.search(text) and len(HIDDEN.findall(text)) <= 3]
    best = sorted(fits, key=lambda c: (-density(c[1]), c[0]))[:SIZE]
    return sorted(best, key=lambda c: (len(c[1]), c[0]))


def write_pdf(text: str, path: Path) -> None:
    from xml.sax.saxutils import escape

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate

    style = ParagraphStyle('body', fontName='Times-Roman', fontSize=11, leading=14.5, spaceAfter=5)
    story = [Paragraph(escape(' '.join(line.split())), style) for line in text.splitlines() if line.strip()]

    def footer(canvas, page) -> None:
        canvas.setFont('Times-Roman', 9)
        canvas.drawCentredString(297, 30, f'PDF page {page.page}')

    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=66, rightMargin=66, topMargin=56, bottomMargin=60,
                      invariant=1).build(story, footer, footer)


def main() -> None:
    data = json.loads(SOURCE.read_text(encoding='utf8'))['data']
    contracts = [(d['title'], d['paragraphs'][0]['context']) for d in data]
    used = {c.title for split in ('dev', 'test') for c in load_split(split)}
    OUT.mkdir(parents=True, exist_ok=True)
    rows, places = [], {'practice': 0, 'final': 0}
    for place, (title, text) in enumerate(choose(contracts, used)):
        split = 'practice' if place in PRACTICE else 'final'
        places[split] += 1
        name = f'{split}-{places[split]}'
        write_pdf(text, OUT / f'{name}.pdf')
        rows.append(dict(id=name, split=split, title=title, characters=len(text)))
    (OUT / 'contracts.json').write_text(json.dumps(rows, indent=1), encoding='utf8')
    for row in rows:
        print(f"{row['id']:12}{row['characters']:8}  {row['title']}")


if __name__ == '__main__':
    main()
