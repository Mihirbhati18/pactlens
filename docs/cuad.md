# CUAD clause extraction evaluation

PactLens measures exact-quote retrieval for five clause categories from the Contract Understanding
Atticus Dataset (CUAD) v1. The benchmark uses commercial contracts and annotations curated by
The Atticus Project, Inc., under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Cite Dan Hendrycks, Collin Burns, Anya Chen and Spencer Ball, *CUAD: An Expert-Annotated
NLP Dataset for Legal Contract Review*, NeurIPS 2021. PactLens selects contracts and categories
and groups the existing annotations by contract and category.
[Dataset and attribution](https://www.atticusprojectai.org/cuad/) ·
[Official archive](https://github.com/The-Atticus-Project/cuad/blob/main/data.zip) ·
[Paper](https://arxiv.org/abs/2103.06268)

## Run locally

With the project’s development environment active, run from the repository root.

```sh
python -m pactlens.cuad.download
python -m pactlens.cuad.score --method keyword --split dev
python -m pactlens.cuad.score --method empty --split dev
```

The downloader validates all ZIP paths before extraction, prints the SHA-256 and records it in
`data/external/cuad/SHA256SUMS`. The observed 18,309,308-byte `data.zip` has SHA-256
`f8161d18bea4e9c05e78fa6dda61c19c846fb8087ea969c172753bc2f45b999a`. A repeat download command
checks the existing archive against the local record. All downloaded and extracted data are ignored
by Git. Both baselines and the synthetic unit tests run offline. Contract text is treated as data.

## Contracts and labels

The archive contains SQuAD-style JSON. `train_separate_questions.json` has 408 contracts and
numbered question IDs for separate answer spans. `test.json` has 102 contracts and groups
multiple answers under one question per category. Both provide one context per title and use
`answer_start` as a character offset into that context. The loader validates offsets, groups answers
by category, and collapses identical quote text within a category because the prediction interface
has no location field. A category whose questions have no answers has an empty label list.

The five categories are Renewal Term, Notice Period To Terminate Renewal, Termination For
Convenience, Cap On Liability, and Governing Law.

For each file, sort contracts by context length in characters, then by title. For a sample of size
`k` from `n` sorted contracts, choose the zero-based ranks `floor((2i + 1)n / (2k))` for
`i = 0, …, k − 1`. This takes the middle of each length band using only text length and title.
The 20 development contracts cover 2,180 to 209,067 characters. Development uses the official
train file. The 30 held-out contracts come from the official test file and require explicit
`--split test`. The default is development. Freeze the method before evaluating the held-out
sample. No held-out scores have been run.

## Predictions and scoring

Implement `predict(contract_text: str) -> dict[str, list[str]]`. Return all five category keys,
each with literal substrings of the supplied context, or an empty list for an absent category.
Use `--method package.module:predict` to score an installed callable. Use `--details` to see
unmatched predictions and labels for each contract and category with errors.

- A returned quote must occur verbatim in the context. An invented quote is a false positive
  and increments `quotes_not_found`.
- Use sets of case-folded alphanumeric word tokens, splitting at punctuation and underscores.
  Jaccard is the intersection size divided by the union size. A match needs at least 0.5.
  The scorer maximizes the number of one-to-one matches within each contract and category.
- Each match gives one true positive. Each unpaired label is a false negative. Unpaired
  predictions, including repeated copies of a quote, are false positives.
- Empty lists on unlabelled categories count as correct absences. A missing key or a non-list
  value gives one false positive. Every invalid list item, such as a number or blank string,
  gives one false positive. Valid items in that list are still scored. A non-dictionary result
  or a method exception makes all five categories malformed. Extra keys each add a false
  positive and a malformed-output count to the overall score. An invalid category value never earns
  credit for correct absence, and any unmatched labels still count as misses.
- Report precision as TP/(TP+FP), recall as TP/(TP+FN) and F1 as 2TP/(2TP+FP+FN). The overall
  scores use summed counts. Correct absences are reported separately. Undefined ratios are null.

## Development results

The keyword baseline uses case-insensitive expressions on sentence-like passages separated by
punctuation or blank lines. It searches normalized whitespace and returns verbatim text. The rules
were tuned on development contracts only. The always-empty baseline returns five empty lists.

| Category | Gold spans | Keyword TP | Keyword FP | Keyword FN | Keyword correct absences | Empty TP | Empty FP | Empty FN | Empty correct absences |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Renewal Term | 8 | 4 | 1 | 4 | 14 | 0 | 0 | 8 | 14 |
| Notice Period To Terminate Renewal | 6 | 2 | 0 | 4 | 16 | 0 | 0 | 6 | 16 |
| Termination For Convenience | 9 | 6 | 4 | 3 | 12 | 0 | 0 | 9 | 14 |
| Cap On Liability | 28 | 19 | 7 | 9 | 8 | 0 | 0 | 28 | 10 |
| Governing Law | 19 | 18 | 1 | 1 | 1 | 0 | 0 | 19 | 1 |
| **Overall** | **70** | **49** | **13** | **21** | **51** | **0** | **0** | **70** | **55** |

Keyword precision is 49/62, recall is 49/70, and F1 is 98/132. Always-empty precision is null,
recall is 0/70, and F1 is 0/70. Both methods had zero quotes absent from the source and zero
missing or malformed outputs.

## Language model

`pactlens.cuad.model` splits a contract into passages, keeps the likely ones with loose patterns, and asks
`gpt-oss-120b` to label each of them. Code copies the quote from the contract, so the model cannot invent one. One
request per contract, at most about 20,000 characters.

On the same 20 development contracts it finds about as many clauses as the keyword baseline, but **its extra quotes
make it worse overall**:

| | First version | Current version | Keyword |
|---|---:|---:|---:|
| Clauses found (of 70) | 45 | 50 | 49 |
| Wrong or extra quotes | 32 | 36 | 13 |
| F1 | 0.61 | 0.64 | 0.74 |

| Category, current version | Found | Extra | Missed |
|---|---:|---:|---:|
| Renewal Term | 5 | 3 | 3 |
| Notice Period To Terminate Renewal | 3 | 2 | 3 |
| Termination For Convenience | 5 | 6 | 4 |
| Cap On Liability | 18 | 16 | 10 |
| Governing Law | 19 | 9 | 0 |

- The first version asked for a list of passage numbers per question. The current one labels every passage in turn,
  joins sentences cut by page breaks and leaves out headings.
- Most extra quotes are about liability: the model takes any "is not liable" sentence as a limit on liability.
- The keyword rules were tuned on these 20 contracts, which favours them. So was the model, more lightly.
- Some extra quotes look right but are not in the labels, such as a second governing-law clause. They count as errors.
- Not tried yet: a second request that checks only the chosen passages, to cut the extra quotes.
- The 30 held-out contracts have not been run with either method.

```sh
python -m pactlens.cuad.score --method pactlens.cuad.model:predict --split dev
```

## Limits

- Development scores reflect a small sample used to tune the rules. Length coverage balances
  neither clause frequency nor contract type. Similar agreements can share wording across the
  official split even when titles differ.
- Word sets ignore order and frequency. Overlap can credit a quote that omits an exception
  or reject genuine evidence whose boundaries differ from the label. The official labels
  sometimes split across page breaks or include a multi-paragraph clause.
- This measures retrieval on CUAD’s supplied text for five categories. It does not evaluate PDF
  extraction, clause interpretation, policy checks, or commercial outcomes. The metric and sample
  differ from those in the CUAD paper.
