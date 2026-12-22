# PactLens

[![CI](https://github.com/Mihirbhati18/pactlens/actions/workflows/ci.yml/badge.svg)](https://github.com/Mihirbhati18/pactlens/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Vendors can agree to one thing and send a contract that says another. PactLens is being built to catch it and show what it costs.**

It is for small companies that buy software without a legal team: check a SaaS contract against company
policy, negotiate what fails, then verify that the final contract keeps every agreed term.

> **Status: stage 1 of 7.** The benchmark, scorer and baselines work. The product itself is not built yet.

## The problem in one example

A company agrees to ₹9,00,000 a year with maintenance included and increases of up to 5%. Its budget is
₹10,00,000 a year. The final contract quietly adds a ₹75,000 maintenance charge on a later page.

| Year | Agreed | Final contract | Budget |
|---|---:|---:|---|
| 1 | ₹9,00,000 | ₹9,75,000 | Within |
| 2 | ₹9,45,000 | ₹10,20,000 | **Over** |
| 3 | ₹9,92,250 | ₹10,67,250 | **Over** |

Year 1 looks fine, so a quick check misses it. Over three years it costs ₹2,25,000 extra.

## What works today

- **60 labelled contracts**, 7 to 40 pages, with hidden charges, terms replaced on later pages, broken
  promises, vague wording, and harmless rewrites that should not raise an alarm
- **A scorer** that separates missed violations from false alarms and checks the cited evidence
- **A quote check** that rejects "INR 80" when the contract says "INR 800,000"

## Baseline to beat

Development split, 36 cases. The other 24 are held out, and no method has been run on them yet.

| | Keyword search | Approve everything |
|---|---:|---:|
| Cases fully correct | 17/36 | 11/36 |
| Violations caught | 6/15 | 0/15 |
| Hidden-cost cases correct | 1/6 | 1/6 |
| Cross-page cases correct | 0/6 | 1/6 |
| Harmless rewrites wrongly flagged | 5/6 | 0/6 |

Approving everything still gets 122 of 144 individual verdicts right, so accuracy alone is not reported as a
result. These are baseline scores on synthetic contracts, not product performance.

## Quick start

Python 3.10 or newer. No API key needed.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pactlens.benchmark.score
```

On Linux or macOS, use `.venv/bin/python`.

## Roadmap

1. ✅ Benchmark, scorer and baselines
2. Term extraction with evidence, also tested on real contracts from [CUAD](https://www.atticusprojectai.org/cuad/)
3. Policy rules, whole-term cost and cross-page search
4. Final contract check
5. Counteroffer engine and simulated vendors
6. Web app
7. Deployment and demo

## Limits

The contracts are fictional and generated from five templates, so results will not transfer directly to real
ones. Scanned PDFs are not supported. PactLens supports a human decision and is not legal advice.

## Documentation

[Architecture](docs/architecture.md) · [Benchmark](docs/benchmark.md) · [Decisions log](docs/decisions.md) · [Extraction pilot](docs/pilot.md)

## Author

Mihir Bhati ([@Mihirbhati18](https://github.com/Mihirbhati18)) · [MIT License](LICENSE)
