# PactLens

[![CI](https://github.com/Mihirbhati18/pactlens/actions/workflows/ci.yml/badge.svg)](https://github.com/Mihirbhati18/pactlens/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Vendors can agree to one thing and send a contract that says another. PactLens catches it and shows what it costs.**

**[Try the live demo](https://pactlens-demo.onrender.com)**: open the sample deal, no sign-up. It runs on a free host, so
the first visit can take about a minute.

It is for small companies that buy software without a legal team: check a SaaS contract against company
policy, negotiate what fails, then verify that the final contract keeps every agreed term.

![The final check: a compulsory charge agreed as none is now ₹75,000 a year](docs/images/final-check.jpg)

> **Status: stage 6 of 7.** The final score is in and the demo is live, with the sample deal only. Uploads are off
> there. To check other contracts, run it yourself with one Docker command.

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

Final score on 24 held-out contracts. They use templates the method was never tuned on, and were scored once,
after the method was frozen:

| | PactLens | Keyword search |
|---|---:|---:|
| Cases fully correct | 21/24 | 10/24 |
| Policy violations caught | 9/10 | 2/10 |
| Passing rules wrongly failed | 0/81 | 3/81 |
| Unclear terms recognised | 5/5 | 5/5 |
| Agreed terms that changed, caught | 6/6 | 2/6 |
| Harmless rewrites wrongly flagged | 2/4 | 3/4 |

On the 36 development contracts it got 35 fully correct, against 17 for keyword search.

**What it got wrong**

- **One violation was missed.** A later section lowered uptime from 99.9% to 99%. The model listed that section as
  a replacement but still reported the old number, and no check compares the two.
- **Two harmless rewrites were sent for review.** The contracts limit downtime to 0.1% and 0.05%. The model did the
  subtraction itself, and the check refused a number that is not in the quote.

These are known problems and are not fixed yet. A fix has to be tested on new contracts, because these 24 have now
been seen.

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
2. Term extraction with evidence. On real contracts from [CUAD](docs/cuad.md) the model does worse than keyword search so far
3. ✅ Policy rules and whole-term cost
4. ✅ Final contract check
5. Counteroffer engine and simulated vendors. Still to do: comparison with a model choosing the offers
6. ✅ Web app
7. Access control and live demo. Still to do: demo video

## Limits

- The benchmark contracts are fictional, and the results do not carry over to real ones. In a small test on
  [8 real contracts](docs/real-contracts.md), PactLens found 7 of 11 printed numbers and could not read 2 contracts.
  The causes were fixed afterwards, but no new real contracts have been scored since.
- The 21/24 above was measured before those fixes. On the 36 development contracts the result did not change.
- Only six commercial terms are checked. Changes to liability, data protection or termination are not.
- Contract text is sent to an AI provider. Use only fictional or public contracts.
- Scanned PDFs are not supported.
- PactLens supports a human decision and is not legal advice.

## Documentation

[Architecture](docs/architecture.md) · [Decisions log](docs/decisions.md) · [Benchmark](docs/benchmark.md) ·
[Extraction](docs/extraction.md) · [Real contracts](docs/real-contracts.md) · [Policy](docs/policy.md) · [Final check](docs/final-check.md) ·
[Negotiation](docs/negotiation.md) · [Web app](docs/web.md) · [CUAD](docs/cuad.md) · [Pilot](docs/pilot.md)

## Author

Mihir Bhati ([@Mihirbhati18](https://github.com/Mihirbhati18)) · [MIT License](LICENSE)
