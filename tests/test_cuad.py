import io
import stat
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo

import pytest

from pactlens.cuad import dataset
from pactlens.cuad.baselines import always_empty, keyword
from pactlens.cuad.dataset import CATEGORIES, Contract, load_split, read_contracts, select_contracts
from pactlens.cuad.download import URL, download, extract_zip
from pactlens.cuad.score import evaluate, match_spans

FIXTURES = Path(__file__).parent / "data" / "cuad"
RENEWAL, NOTICE, _, _, LAW = CATEGORIES


@pytest.fixture
def contract() -> Contract:
    return read_contracts(FIXTURES / "train_separate_questions.json", separate_questions=True)[0]


def perfect(contract):
    return {category: list(spans) for category, spans in contract.spans.items()}


def test_both_official_layouts_and_default_split(monkeypatch, contract):
    monkeypatch.setitem(dataset.SPLITS, "dev", ("train_separate_questions.json", 1))
    monkeypatch.setitem(dataset.SPLITS, "test", ("test.json", 1))
    assert load_split(dataset_dir=FIXTURES) == [contract]
    assert load_split("test", FIXTURES) == [contract]
    assert len(contract.spans[RENEWAL]) == 2
    assert contract.spans[NOTICE] == ()


def test_perfect_and_absent(contract):
    report = evaluate([contract], lambda _: perfect(contract))
    assert report["by_category"][RENEWAL]["tp"] == 2
    assert report["by_category"][NOTICE]["f1"] is None
    assert report["overall"] == {
        "tp": 3, "fp": 0, "fn": 0, "correct_absent": 3, "quotes_not_found": 0,
        "missing_output": 0, "malformed_output": 0, "precision": 1, "recall": 1, "f1": 1,
    }
    empty = evaluate([contract], always_empty)["overall"]
    assert (empty["tp"], empty["fp"], empty["fn"], empty["correct_absent"]) == (0, 0, 3, 3)
    assert (empty["precision"], empty["recall"], empty["f1"]) == (None, 0, 0)


def test_matching_at_half_and_resolves_competing_matches():
    assert match_spans(["red blue"], ("red",)) == {0: 0}
    assert match_spans(["red green blue"], ("red",)) == {}
    assert match_spans(["red blue", "red"], ("red", "blue")) == {0: 1, 1: 0}


def test_duplicate_and_invented_quotes(contract):
    output = perfect(contract)
    output[RENEWAL].extend([output[RENEWAL][0], "This agreement renews annually!"])
    report = evaluate([contract], lambda _: output, details=True)
    row = report["by_category"][RENEWAL]
    assert (row["tp"], row["fp"], row["fn"], row["quotes_not_found"]) == (2, 2, 0, 1)
    assert report["errors"][0]["false_positives"] == output[RENEWAL][2:]


def test_malformed_fields_are_errors_even_for_absent_clauses(contract):
    output = perfect(contract)
    del output[RENEWAL]
    output[NOTICE] = None
    output[LAW].extend([" ", 9])
    output["unexpected"] = []
    report = evaluate([contract], lambda _: output)
    counts = report["overall"]
    assert (counts["tp"], counts["fn"], counts["fp"], counts["correct_absent"]) == (1, 2, 5, 2)
    assert (counts["missing_output"], counts["malformed_output"], counts["quotes_not_found"]) == (1, 4, 0)
    assert report["invalid_contract_outputs"] == report["unexpected_fields"] == 1


def test_non_dict_and_failed_method(contract):
    malformed = evaluate([contract], lambda _: None)
    assert malformed["overall"]["malformed_output"] == 5
    assert malformed["overall"]["correct_absent"] == 0

    def fail_once(text):
        if text == contract.text:
            raise RuntimeError("fixture failure")
        return always_empty(text)

    second = Contract("Second", "Other text", {category: () for category in CATEGORIES})
    report = evaluate([contract, second], fail_once)
    counts = report["overall"]
    assert report["contracts"] == 2
    assert report["method_errors"] == 1
    assert (counts["tp"], counts["fp"], counts["fn"], counts["correct_absent"]) == (0, 5, 3, 5)


def test_selection_is_independent_of_input_order_and_covers_length_bands():
    contracts = [Contract(f"{i:02d}", "x" * (i // 2), {}) for i in range(80)]
    for size in (20, 30):
        first = select_contracts(contracts, size)
        second = select_contracts(list(reversed(contracts)), size)
        assert first == second
        assert len({c.title for c in first}) == size
        assert len(first[0].text) < 3
        assert len(first[-1].text) > 36
    assert [c.title for c in select_contracts(contracts, 20)] == [f"{i:02d}" for i in range(2, 80, 4)]


@pytest.mark.parametrize("name", ["../oops", r"sub\..\oops", "/outside", "C:/outside", "x:stream", "CON"])
def test_unsafe_paths_are_rejected_before_any_file_is_extracted(tmp_path, name):
    archive = tmp_path / "data.zip"
    target = tmp_path / "extracted"
    with ZipFile(archive, "w") as bundle:
        bundle.writestr("safe.json", "{}")
        bundle.writestr(name, "escape")
    with pytest.raises(ValueError, match="Unsafe ZIP member"):
        extract_zip(archive, target)
    assert not target.exists()


def test_symlinks_are_rejected(tmp_path):
    archive = tmp_path / "data.zip"
    link = ZipInfo("link")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    with ZipFile(archive, "w") as bundle:
        bundle.writestr(link, "../outside")
    with pytest.raises(ValueError, match="Unsafe ZIP member"):
        extract_zip(archive, tmp_path / "extracted")


def test_download_records_hash_and_reuses_existing_archive(tmp_path, monkeypatch):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as bundle:
        bundle.writestr("nested/test.json", "{}")
    data = buffer.getvalue()
    calls = []

    def open_fixture(url, *, timeout):
        calls.append((url, timeout))
        return io.BytesIO(data)

    monkeypatch.setattr("pactlens.cuad.download.urlopen", open_fixture)
    target = tmp_path / "cuad"
    digest = sha256(data).hexdigest()
    assert download(target) == download(target) == digest
    assert calls == [(URL, 60)]
    assert (target / "SHA256SUMS").read_text() == f"{digest}  data.zip\n"
    assert (target / "extracted/nested/test.json").read_text() == "{}"
    (target / "data.zip").write_bytes(b"mismatch")
    with pytest.raises(ValueError, match="recorded SHA-256"):
        download(target)


def test_keyword_returns_exact_quotes():
    text = "This agreement automatically\nrenews each year. This agreement is governed by New York law."
    output = keyword(text)
    assert set(output) == set(CATEGORIES)
    assert output[RENEWAL] == ["This agreement automatically\nrenews each year."]
    assert output[LAW] == ["This agreement is governed by New York law."]
    assert output[NOTICE] == []
