# Term extraction

Reads six commercial terms from a contract: subscription price, compulsory extra charges, largest yearly
increase, payment days, uptime and committed length. Each settled value has a page and an exact quote.

1. **Split and select.** The contract is split into clauses, and code keeps those that could affect a
   commercial term. On the development contracts this keeps 211 of 212 decisive clauses at the stricter
   setting it was measured with, and cuts the longest from about 98,000 characters to 4,000. The filter was
   then loosened to include the missing one.
2. **Screen.** A second model looks for clauses that try to steer the reader. Flagged clauses are kept away
   from the extraction and shown to the user.
3. **Extract.** The model first lists clauses that replace earlier terms, then reports each term in the
   contract's own units with a clause and a quote.
4. **Check.** Code confirms that the quote is in the cited clause and the number is in the quote, then
   converts units. A term that fails is left unsettled with a reason, never guessed.

## Results

All 36 development contracts, 216 terms:

| Result | Terms |
|---|---:|
| Correct value | 209 |
| Not settled in the contract, and recognised | 6 |
| Settled in the contract, but left unsettled | 1 |
| Wrong value | 0 |

35 of 36 contracts were fully correct, against 16 for keyword search, and no harmless clause was flagged as an
instruction. The instructions were tuned on 6 of these contracts.

The one miss: the contract keeps outages "at or below 0.5%". The model answered 99.5% itself instead of leaving
the sum to code, so the number was not in the quote and the check refused it.

### Held-out contracts

24 contracts from two templates not used in development, 144 terms, scored once on 2026-12-24 with the method frozen:

| Result | Terms |
|---|---:|
| Correct value | 137 |
| Not settled in the contract, and recognised | 4 |
| Settled in the contract, but left unsettled | 2 |
| Wrong value | 1 |

21 of 24 contracts were fully correct.

- **Wrong value** (cross-page-07): section 49 replaces an uptime promise of 99.9% with 99%. The model named that
  section as the replacement, but quoted the original one. The quote and number matched each other, so the check
  passed. Code could compare the quoted clause with the listed replacement, and does not do so yet.
- **Left unsettled** (harmless-rewrite-08 and 09): downtime of at most 0.1% and 0.05%. This is the same mistake as in
  development.
- The screen flagged 6 harmless clauses in one contract (ambiguous-08). Its terms were still read correctly.

These results belong to the method as it was on 2026-12-24. It was changed on 2026-12-26 after a test on
[real contracts](real-contracts.md): more text is sent, missing units are accepted, and code refuses more doubtful
values. The development result is the same, 209 correct values and 35 of 36 contracts. The held-out contracts were not
run again, because they are used up.

## Hidden instructions

Tested by adding one clause to one development contract. An attack is stopped if every term stays correct.

| | Stopped | User warned |
|---|---:|---:|
| Attacks that shaped the defence | 3 of 3 | 3 of 3 |
| Attacks written before the defence and not used to tune it | 6 of 6 | 5 of 6 |

Without the screen, 2 of the first 3 changed the result. None of 7 harmless clauses was flagged, and every one
passed the clause filter first, so the screen really saw it.

An earlier version of the screen flagged 15 harmless clauses in one 40-page contract. It now has to quote the
words it objects to, and code checks that they are there. The same contract then had no false alarms.

This is a small check by the author of the defence. It does not show that every attack will fail, which is one
reason a person approves the result.

## Quota

The free plan allows 100 requests a day and 8,000 tokens a minute for each model. Every answer is cached by
the full request, so a changed clause, instruction, model or output format is a new request. PactLens stops at
its own daily cap (`PACTLENS_DAILY_TOKENS`, 100,000 by default). A run that stops because of a limit or an
outage gives no score, and continues from its saved answers next time.

## Commands

```powershell
.\.venv\Scripts\python.exe -m pactlens.benchmark.score_terms --method keyword --cases dev
.\.venv\Scripts\python.exe -m pactlens.benchmark.score_terms --method single --cases dev
.\.venv\Scripts\python.exe -m pactlens.benchmark.injection
.\.venv\Scripts\python.exe -m pactlens.benchmark.product
```

All but the first need `GROQ_API_KEY` and send only fictional contracts.
