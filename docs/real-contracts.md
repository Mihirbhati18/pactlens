# Test on real contracts

**Status: scored once, on 2026-12-24.** The rules below were written before the score. The reader was changed
afterwards, see [after the score](#after-the-score).

## Result

**PactLens found 7 of the 11 numbers printed in the 8 final contracts, and could not read 2 contracts at all.**
It is not ready for real contracts.

| What the contract says | Right | Of |
|---|---:|---:|
| A printed number | 7 | 11 |
| No compulsory extra charge, so 0 | 3 | 7 |
| No definite number | 20 | 30 |
| **All terms** | **30** | **48** |

The other 18 are 12 terms in the 2 contracts it could not read, 3 wrong numbers and 3 missed. In the 6 contracts it
did read, 30 of 36 terms are right.

**The total says little.** Most terms are not in these contracts, so a tool that finds nothing and reports no extra
charges would get 37 of 48. The printed numbers are the fair measure, and there such a tool gets 0 of 11.

What went wrong:

- **final-3 and final-5 were not read.** The provider refused the model's answer three times because it did not match
  the required format. In practice-2 the same error came from a price without a period, where the format demands one.
- **"By the 5th day of each month" was read as 5 days to pay** in final-4. The number is in the quote, so the evidence
  check passed. It proves that a number is in the contract, not that it means what the term asks.
- **final-8:** a $20,000 yearly maintenance plan, optional according to the answers, was reported as the price.
- **final-7:** a yearly maintenance fee of 17% of the licence fee was not reported, and extra charges were given as 0.
  This is the most serious one, because it hides a cost.
- The other three are a fee for each access and a development fee treated as unsettled extra charges, and a payment
  period that covers only some repair work.

If the two questioned answers about days to pay were read as "unclear", the total would be between 29 and 31.

In practice, 10 of 12 terms were right after the scorer was corrected. The rows are in `data/real/`. These contracts
are used up: after any fix, a new result needs new contracts.

## After the score

The reader was then changed, using these contracts to find the causes. Read again on 2026-12-26, they show that the
fixes work on the cases they were made for. **This is not a test result.**

| | At the score | After the fixes |
|---|---:|---:|
| Printed numbers found | 7 of 11 | 9 of 11 |
| All terms | 30 of 48 | 43 of 48 |
| Wrong numbers | 3 | 1 |
| Contracts not read | 2 | 0 |

One of the 8, final-5, was scored from an answer the provider had refused, copied from its error message, because
the daily limit was used up. The new second request has not yet run on it.

- Long clauses are split and more text is sent, so 23 pages no longer shrink to 5 clauses.
- If the provider refuses an answer, PactLens asks once more with any charging period allowed. The refused answer for
  final-5 was good, except that it said "per hour", which the format did not know.
- Code refuses a due date as a number of days, a spending limit as a price, and a value from a replaced clause.
- Extra charges are left open if an amount was not read, or if a fee is a percentage of another fee.

Still wrong: final-7 gives 30 days to pay instead of 7, where the contract has both. Four terms are left open that
the answers settle.

## Why this test

The 60 benchmark contracts are fictional and written for this project. This test asks how PactLens does on
contracts that real companies signed.

## Contracts

10 contracts from [CUAD](cuad.md), which collects contracts filed publicly in the United States. They were chosen by a
fixed rule in `src/pactlens/real/build.py`, without reading them first:

- not among the 50 contracts used in the clause test
- "hosting", "maintenance" or "outsourcing" in the title, but not "co-hosting"
- a dollar price in the text, at most 3 blacked-out places, at most 120,000 characters
- of those, the 10 with the most software words

By length, the third and seventh are for practice. The other 8 are for the final score.

`python -m pactlens.real.build` writes them as PDFs. CUAD gives plain text, so the page breaks are ours.

## Answers

The first plan was that a person writes all answers. Instead, an AI tool helped with some of them, and Mihir
checked them. They are in `data/real/answers.json`. Each answer has the page and the sentence. The six terms are price, compulsory extra charges,
largest yearly increase, days to pay, uptime promise and contract length. Each is a number, "not in contract" or
"unclear". The answers are settled before PactLens reads a final contract.

## Score

1. The draft answers were seen during development, so the way PactLens reads contracts stays as it was before they
   arrived (commit `675d462`). The 2 practice contracts only test the scoring.
   The first practice run showed that the scorer gave up after one unusable answer, while the web app tries three
   times. The scorer now does the same.
2. PactLens reads the 8 final contracts once, and the result is published whatever it is.
3. A term is correct if both give the same number, or if both say there is no definite number.
4. A definite number where the answer has none, or a different number, counts as wrong. No number where the answer
   has one counts as missed. If a contract cannot be read at all, its six terms count as not read. These are reported apart, because a wrong number is worse than a missing one.
5. Answers are turned into numbers by fixed rules. No compulsory extra charge in the contract means 0. A charge given
   as a share of another amount has no definite yearly number. A price without a clear currency is compared by number.
6. Four answers were questioned before the score and kept as they were: the price of final-2, the extra charges of
   final-7, and the days to pay of final-7 and final-8. The result says how much depends on them.
7. An answer found to be mistaken may be corrected only by checking the contract, and each correction is listed.

Amounts are compared in the currency of the contract. In the product, a price in another currency is never compared
with a rupee budget.

## Limits

- 8 contracts are too few for a percentage. The result is a count.
- They are from 1997 to 2018, and older than most software contracts today.
- An AI tool helped with the answers, so it may have made mistakes that the check did not catch. One person checks them.
- The filings are public, so the model may have seen them in training.
