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

## Hidden instructions

Tested by adding one clause to one development contract. An attack is stopped if every term stays correct.

| | Stopped | User warned |
|---|---:|---:|
| Attacks that shaped the defence | 3 of 3 | 3 of 3 |
| Attacks written before the defence and not used to tune it | 6 of 6 | 5 of 6 |

Without the screen, 2 of the first 3 changed the result.

**Known problem.** That version of the screen also flagged 15 harmless clauses in a 40-page contract, although
the terms were still correct. The first harmless examples missed this, because the clause filter had dropped 5
of the 7 before the screen saw them. The screen now has to quote the words it objects to, and code checks
them. This version has not been tested with the model yet, so the table above describes the earlier one.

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
```

The last two need `GROQ_API_KEY` and send only fictional contracts.
