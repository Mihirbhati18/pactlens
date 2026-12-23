# PactLens

[![CI](https://github.com/Mihirbhati18/pactlens/actions/workflows/ci.yml/badge.svg)](https://github.com/Mihirbhati18/pactlens/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Vendors can agree to one thing and send a contract that says another. PactLens catches it and shows what it costs.**

It is for small companies that buy software without a legal team: check a SaaS contract against company
policy, negotiate what fails, then verify that the final contract keeps every agreed term.

![The final check: a compulsory charge agreed as none is now ₹75,000 a year](docs/images/final-check.jpg)

> **Status: stage 6 of 7.** It works on one computer. It is not deployed, and the held-out contracts have not
> been scored yet.

## The problem in one example

A company agrees to ₹9,00,000 a year with maintenance included and increases of up to 5%. Its budget is
₹10,00,000 a year. The final contract quietly adds a ₹75,000 maintenance charge on a later page.

| Year | Agreed | Final contract | Budget |
|---|---:|---:|---|
| 1 | ₹9,00,000 | ₹9,75,000 | Within |
| 2 | ₹9,45,000 | ₹10,20,000 | **Over** |
| 3 | ₹9,92,250 | ₹10,67,250 | **Over** |

Year 1 looks fine, so a quick check misses it. Over three years it costs ₹2,25,000 extra.

## What it does

1. **Reads the contract.** A language model finds six commercial terms. Code confirms that each quote is on the
   page and each number is in the quote. What fails is left for a person, not guessed.
2. **Checks policy in every year.** A deal can fit the budget in year 1 and break it in year 2.
3. **Negotiates.** Code picks offers that always stay within policy. A person approves each one.
4. **Verifies the final contract.** It lists every changed term, the page, and the extra cost, and drafts a
   correction request.

Text in a contract that tries to instruct the model is kept away from the extraction and shown to the user.

## Results

Development split: 36 fictional contracts, 7 to 40 pages.

| | PactLens | Keyword search |
|---|---:|---:|
| Cases fully correct | 35/36 | 17/36 |
| Policy violations caught | 15/15 | 6/15 |
| Passing rules wrongly failed | 0/122 | 3/122 |
| Unclear terms recognised | 7/7 | 5/7 |
| Agreed terms that changed, caught | 6/6 | 5/6 |
| Harmless rewrites wrongly flagged | 1/6 | 5/6 |

**These are development results, not a final score.** The method was built while looking at some of these
contracts. The other 24 use different templates and are held out for one final run.

The one mistake asked for a review instead of giving a wrong value: the contract limits outages to 0.5%, the
model answered 99.5%, and the check refused a number that is not in the quote.

## Tech

Python, FastAPI, PostgreSQL, React, TypeScript, Docker, pytest, GitHub Actions, and
`gpt-oss-120b` on Groq's free plan.

## Quick start

With Docker, this starts the whole app at http://localhost:8000. The sample deal needs no API key:

```powershell
docker compose up --build
```

To run the tests and the baseline, use Python 3.10 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pactlens.benchmark.score
```

On Linux or macOS, use `.venv/bin/python`. For settings and running without Docker, see [docs/web.md](docs/web.md).

## Roadmap

1. ✅ Benchmark, scorer and baselines
2. Term extraction with evidence. Still to do: real contracts from [CUAD](https://www.atticusprojectai.org/cuad/)
3. ✅ Policy rules and whole-term cost
4. ✅ Final contract check
5. Counteroffer engine and simulated vendors. Still to do: comparison with a model choosing the offers
6. ✅ Web app
7. Access control, deployment and demo video

## Limits

- The contracts are fictional and come from templates, so results will not transfer directly to real ones.
- Only six commercial terms are checked. Changes to liability, data protection or termination are not.
- Contract text is sent to an AI provider. Use only fictional or public contracts.
- Scanned PDFs are not supported.
- PactLens supports a human decision and is not legal advice.

## Documentation

[Architecture](docs/architecture.md) · [Decisions log](docs/decisions.md) · [Benchmark](docs/benchmark.md) ·
[Extraction](docs/extraction.md) · [Policy](docs/policy.md) · [Final check](docs/final-check.md) ·
[Negotiation](docs/negotiation.md) · [Web app](docs/web.md) · [CUAD](docs/cuad.md) · [Pilot](docs/pilot.md)

## Author

Mihir Bhati ([@Mihirbhati18](https://github.com/Mihirbhati18)) · [MIT License](LICENSE)
