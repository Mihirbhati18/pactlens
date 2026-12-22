"""Read contracts and check that quoted evidence is really on the cited page."""
import re
from pathlib import Path

from pypdf import PdfReader


def norm(text: str) -> str:
    """Collapse whitespace, so a line wrap in the PDF does not break a match."""
    return ' '.join(text.split())


def read_pdf(path: Path) -> list[str]:
    pages = [p.extract_text() or '' for p in PdfReader(path).pages]
    if not pages or any(not norm(p) for p in pages):
        raise ValueError('Empty or unreadable page. Text PDFs only.')
    return pages


def contains_quote(page_text: str, quote: str) -> bool:
    """Match on whole tokens.

    A plain substring test accepts "INR 80" for "INR 800,000" and "5%" for "15%".
    The character on each side must not continue a word or a number.
    """
    quote = norm(quote)
    if not quote:
        return False
    pattern = r'(?<!\w)(?<!\d[.,])' + re.escape(quote) + r'(?!\w)(?![.,]\d)(?!%)'
    return re.search(pattern, norm(page_text)) is not None


def evidence_ok(pages: list[str], finding: object) -> bool:
    """True if the finding cites a real page and its quote is on that page."""
    if not isinstance(finding, dict):
        return False
    page, quote = finding.get('page'), finding.get('quote')
    return (type(page) is int and 1 <= page <= len(pages)
            and isinstance(quote, str) and contains_quote(pages[page - 1], quote))
