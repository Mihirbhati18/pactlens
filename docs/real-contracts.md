# Test on real contracts

**Status: contracts chosen, answers being written, nothing scored yet.** The rules below were written before any score.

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

Mihir reads each contract and writes down six terms with the page and the sentence: price, compulsory extra charges,
largest yearly increase, days to pay, uptime promise and contract length. Each is a number, "not in contract" or
"unclear". The answers are written before PactLens reads a final contract.

## Score

1. PactLens may be changed after reading the 2 practice contracts.
2. Then it reads the 8 final contracts once, and the result is published whatever it is.
3. A term is correct if both give the same number, or if both say there is no definite number.
4. A definite number where the answer has none, or a different number, counts as wrong. No number where the answer
   has one counts as missed. These are reported apart, because a wrong number is worse than a missing one.
5. An answer found to be mistaken may be corrected only by checking the contract, and each correction is listed.

Amounts are compared in the currency of the contract. In the product, a price in another currency is never compared
with a rupee budget.

## Limits

- 8 contracts are too few for a percentage. The result is a count.
- They are from 1997 to 2018, and older than most software contracts today.
- One person writes the answers, and nobody checks them independently.
- The filings are public, so the model may have seen them in training.
