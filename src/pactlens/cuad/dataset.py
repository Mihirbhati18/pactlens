"""Load CUAD's official QA splits and choose contracts by length rank."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .download import DATA_DIR

CATEGORIES = (
    "Renewal Term",
    "Notice Period To Terminate Renewal",
    "Termination For Convenience",
    "Cap On Liability",
    "Governing Law",
)
SPLITS = {"dev": ("train_separate_questions.json", 20), "test": ("test.json", 30)}


@dataclass(frozen=True)
class Contract:
    title: str
    text: str
    spans: dict[str, tuple[str, ...]]


def read_contracts(path: Path, *, separate_questions: bool) -> list[Contract]:
    records = json.loads(path.read_text(encoding="utf-8"))["data"]
    contracts = []
    titles = set()
    for record in records:
        title = record["title"]
        if title in titles:
            raise ValueError(f"Duplicate CUAD title: {title!r}")
        titles.add(title)
        paragraph, = record["paragraphs"]
        text = paragraph["context"]
        labels: dict[str, list[str]] = {}
        for qa in paragraph["qas"]:
            prefix, _, category = qa["id"].rpartition("__")
            if prefix != title:
                raise ValueError(f"Unexpected CUAD question ID: {qa['id']!r}")
            if separate_questions:
                category = re.sub(r"_\d+$", "", category)
            if category not in CATEGORIES:
                continue
            spans = labels.setdefault(category, [])
            answers = qa["answers"]
            if qa["is_impossible"] != (not answers):
                raise ValueError(f"Inconsistent CUAD answer status: {qa['id']!r}")
            for answer in answers:
                start, quote = answer["answer_start"], answer["text"]
                if not quote.strip() or start < 0 or text[start:start + len(quote)] != quote:
                    raise ValueError(f"Invalid CUAD span offset: {qa['id']!r} at {start}")
                spans.append(quote)
        if missing := set(CATEGORIES) - labels.keys():
            raise ValueError(f"Missing CUAD categories for {title!r}: {sorted(missing)}")
        spans_by_category = {cat: tuple(dict.fromkeys(labels[cat])) for cat in CATEGORIES}
        contracts.append(Contract(title, text, spans_by_category))
    return contracts


def select_contracts(contracts: list[Contract], size: int) -> list[Contract]:
    """Take the midpoint rank of each equal-width band in the length-sorted list."""
    if not 0 < size <= len(contracts):
        raise ValueError(f"Cannot select {size} contracts from {len(contracts)} available.")
    ranked = sorted(contracts, key=lambda contract: (len(contract.text), contract.title))
    return [ranked[(2 * index + 1) * len(ranked) // (2 * size)] for index in range(size)]


def load_split(split: str = "dev", dataset_dir: Path = DATA_DIR / "extracted") -> list[Contract]:
    filename, size = SPLITS[split]
    path = dataset_dir / filename
    if not path.is_file():
        raise FileNotFoundError(f"Missing {path}. Run python -m pactlens.cuad.download first.")
    return select_contracts(read_contracts(path, separate_questions=(split == "dev")), size)
