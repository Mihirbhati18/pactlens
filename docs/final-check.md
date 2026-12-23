# Final contract check

Compares the final contract with the deal that was agreed, and answers three separate questions.

| Question | Example |
|---|---|
| Does the contract say what was agreed? | Maintenance was included, and is now ₹75,000 a year |
| Does it meet company policy in every year? | Year 2 is ₹20,000 over budget |
| What does the difference cost? | ₹2,25,000 over 36 months |

Each of the six terms gets one result:

| Result | Meaning |
|---|---|
| kept | Same value, whatever the wording |
| worse, better | Changed against or in favour of the buyer |
| different | The contract length changed. Whether that helps depends on the buyer |
| unclear | The final contract does not settle a term |
| not agreed | The agreed deal did not cover this term |

The recommendation is "do not approve" if a term is worse or different or a policy rule fails, "needs review"
if anything is better, unclear, not agreed or suspicious, and otherwise "matches the agreed deal". It also
drafts a message asking the vendor to correct what changed. It sends nothing.

## Try it

```powershell
.\.venv\Scripts\python.exe -m pactlens.check data/demo/final-contract.pdf data/demo/deal.json
```

This needs `GROQ_API_KEY` and sends the contract text to Groq, so use only fictional or public contracts.
Leave out `agreed` in the deal file to check a contract against policy alone.

## How it is checked

Given the labelled terms, it gives the labelled result for every term on all 12 development contracts that
have an agreed deal. That tests the comparison, not the extraction. The demo contract was also
run with the model reading it, and gave the three results in the first table. With the model
reading all 12, it caught every changed term (6 of 6) and wrongly flagged 1 of 66 kept terms, as unclear.
On the held-out contracts it caught 6 of 6 changed terms and wrongly flagged 2 of 42 kept terms, both as unclear.

## Limits

- Only six commercial terms are compared. Changes to liability, data protection, termination or renewal are
  not detected.
- The command reads agreed terms from a file. A finished negotiation can be passed to `final_check` in code.
- A contract that is only an image cannot be read.
