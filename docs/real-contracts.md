# Test on real contracts

**Status: contracts chosen and answers checked, nothing scored yet.** The rules
below were written before any score.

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
