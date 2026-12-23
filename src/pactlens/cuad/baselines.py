"""Offline reference methods for CUAD clause retrieval."""

import re

from .dataset import CATEGORIES

BOUNDARY = re.compile(r"""(?<=[.!?])\s+(?=[A-Z0-9("'“])|\n[^\S\n]*\n""")
RULES = {
    "Renewal Term": (
        r"\bautomatic(?:ally)?\s+renew\w*\b|\brenew\w*\s+automatic(?:ally)?\b",
        r"\brenew\w*\b.{0,60}\b(?:successive|additional|consecutive)\b",
        r"\boption to (?:continue|extend)\b.{0,100}\b(?:successive|additional|consecutive)\b",
    ),
    "Notice Period To Terminate Renewal": (
        r"(?=.*\bnotice\b)(?=.*\b(?:days?|months?|years?)\b)"
        r"(?=.*\b(?:renew\w+|extension|expir\w+|end of (?:the )?(?:term|period))\b)"
        r"(?=.*\b(?:prior to|before|renew\w+)\b).*\b(?:terminat\w+|non[- ]renew\w*|not renew)\b",
    ),
    "Termination For Convenience": (
        r"\b(?:may(?: also)? terminate|right to terminate|may be terminated)\b.{0,140}"
        r"\b(?:for convenience|at any time|without cause|with or without cause|for any reason|"
        r"for no reason|without (?:stating|giving) (?:a |any )?reason)\b",
        r"\b(?:may|right to)\b.{0,40}\b(?:at any time|in (?:its|their) sole discretion)"
        r"\b.{0,60}\bterminate\b",
    ),
    "Cap On Liability": (
        r"\bliabilit\w+\b.{0,160}\b(?:not exceed|limited to|shall not be greater|capped at)\b",
        r"\b(?:in no event|under no circumstances)\b.{0,140}\b(?:liab(?:le|ility)|damages)\b",
        r"\b(?:sole and exclusive|sole|exclusive) remed(?:y|ies)\b",
        r"\b(?:not (?:be )?liable|neither party shall be liable)\b.{0,120}\b(?:damages|loss(?:es)?)\b",
        r"\bwaives?\b.{0,100}\b(?:punitive|consequential|exemplary)\b.{0,80}\bdamages\b",
        r"\b(?:entire liability|cumulative maximum)\b",
    ),
    "Governing Law": (
        r"\b(?:governed by|construed in accordance with|interpreted in accordance with)\b"
        r".{0,125}\blaws?\b",
    ),
}
PATTERNS = {
    category: re.compile("|".join(rules), re.IGNORECASE)
    for category, rules in RULES.items()
}


def always_empty(contract_text: str) -> dict[str, list[str]]:
    return {category: [] for category in CATEGORIES}


def keyword(contract_text: str) -> dict[str, list[str]]:
    """Return each sentence-like passage that matches a category's keyword rules."""
    predictions = always_empty(contract_text)
    seen = {category: set() for category in CATEGORIES}
    for passage in BOUNDARY.split(contract_text):
        quote = passage.strip()
        searchable = " ".join(quote.split())
        for category, pattern in PATTERNS.items():
            if quote not in seen[category] and pattern.search(searchable):
                predictions[category].append(quote)
                seen[category].add(quote)
    return predictions
