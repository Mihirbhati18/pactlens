"""Score an exact-quote prediction method against CUAD."""

import argparse
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from importlib import import_module

from pactlens.llm import QuotaReached, Unavailable

from .dataset import CATEGORIES, SPLITS, Contract, load_split

Predictor = Callable[[str], dict[str, list[str]]]
WORD = re.compile(r"[^\W_]+")


@dataclass
class Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    correct_absent: int = 0
    quotes_not_found: int = 0
    missing_output: int = 0
    malformed_output: int = 0

    def report(self) -> dict[str, int | float | None]:
        return {
            **asdict(self),
            "precision": ratio(self.tp, self.tp + self.fp),
            "recall": ratio(self.tp, self.tp + self.fn),
            "f1": ratio(2 * self.tp, 2 * self.tp + self.fp + self.fn),
        }


@dataclass(frozen=True)
class Result:
    counts: Counts
    false_positives: list[str]
    false_negatives: list[str]


def ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def words(text: str) -> set[str]:
    return set(WORD.findall(text.casefold()))


def match_spans(predictions: list[str], labels: tuple[str, ...]) -> dict[int, int]:
    """Return a maximum one-to-one matching, keyed by label index."""
    label_words = [words(quote) for quote in labels]
    edges = []
    for prediction in predictions:
        tokens = words(prediction)
        edges.append([
            index for index, expected in enumerate(label_words)
            if 2 * len(tokens & expected) >= len(tokens | expected)
        ])

    matched: dict[int, int] = {}

    def augment(prediction: int, visited: set[int]) -> bool:
        for label in edges[prediction]:
            if label in visited:
                continue
            visited.add(label)
            if label not in matched or augment(matched[label], visited):
                matched[label] = prediction
                return True
        return False

    for prediction in range(len(predictions)):
        augment(prediction, set())
    return matched


def score_category(text: str, labels: tuple[str, ...], output: object, category: str) -> Result:
    counts = Counts()
    eligible = []
    false_positives = []
    if not isinstance(output, dict):
        counts.malformed_output += 1
    elif category not in output:
        counts.missing_output += 1
    elif not isinstance(quotes := output[category], list):
        counts.malformed_output += 1
    else:
        counts.correct_absent = int(not labels and not quotes)
        seen = set()
        for quote in quotes:
            if not isinstance(quote, str) or not WORD.search(quote):
                counts.malformed_output += 1
                continue
            if quote not in text:
                counts.quotes_not_found += 1
                false_positives.append(quote)
            elif quote in seen:
                false_positives.append(quote)
            else:
                eligible.append(quote)
                seen.add(quote)

    matched = match_spans(eligible, labels)
    matched_predictions = set(matched.values())
    false_positives.extend(quote for index, quote in enumerate(eligible) if index not in matched_predictions)
    false_negatives = [quote for index, quote in enumerate(labels) if index not in matched]
    counts.tp = len(matched)
    counts.fp = len(false_positives) + counts.missing_output + counts.malformed_output
    counts.fn = len(false_negatives)
    return Result(counts, false_positives, false_negatives)


def evaluate(contracts: Iterable[Contract], predict: Predictor, *, details: bool = False) -> dict:
    per_category = {category: Counts() for category in CATEGORIES}
    extra_fields = method_errors = malformed_contracts = count = 0
    errors = []
    for contract in contracts:
        count += 1
        try:
            output = predict(contract.text)
        except (QuotaReached, Unavailable):
            raise  # says nothing about the method, so there is no score
        except Exception:
            # A failed call is wrong for every category. Continue scoring the other contracts.
            output = None
            method_errors += 1
        extras = len(output.keys() - set(CATEGORIES)) if isinstance(output, dict) else 0
        extra_fields += extras
        invalid = bool(extras)
        for category, aggregate in per_category.items():
            result = score_category(contract.text, contract.spans[category], output, category)
            counts = result.counts
            invalid |= bool(counts.missing_output or counts.malformed_output)
            for name, value in asdict(counts).items():
                setattr(aggregate, name, getattr(aggregate, name) + value)
            if details and (counts.fp or counts.fn):
                errors.append({"contract": contract.title, "category": category, **asdict(result)})
        malformed_contracts += invalid

    total = Counts(**{
        name: sum(getattr(counts, name) for counts in per_category.values()) for name in asdict(Counts())
    })
    total.fp += extra_fields
    total.malformed_output += extra_fields
    report = {
        "contracts": count,
        "by_category": {category: counts.report() for category, counts in per_category.items()},
        "overall": total.report(),
        "unexpected_fields": extra_fields,
        "invalid_contract_outputs": malformed_contracts,
        "method_errors": method_errors,
    }
    if details:
        report["errors"] = errors
    return report


def main() -> None:
    from .baselines import always_empty, keyword

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--method", required=True, help="keyword, empty, or an installed module:predict")
    parser.add_argument("--split", choices=SPLITS, default="dev")
    parser.add_argument("--details", action="store_true", help="Include unmatched quotes and labels")
    args = parser.parse_args()

    methods = {"keyword": keyword, "empty": always_empty}
    if args.method in methods:
        predict = methods[args.method]
    else:
        module, _, name = args.method.partition(":")
        if not module or not name:
            parser.error("--method must be keyword, empty, or module:predict")
        predict = getattr(import_module(module), name, None)
        if not callable(predict):
            parser.error(f"{args.method} is not callable")

    try:
        report = evaluate(load_split(args.split), predict, details=args.details)
    except (QuotaReached, Unavailable) as stop:
        raise SystemExit(f"Incomplete, no score. {stop}") from None
    print(json.dumps({"method": args.method, "split": args.split, **report}, indent=2))


if __name__ == "__main__":
    main()
