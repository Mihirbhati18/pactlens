# Benchmark

60 fictional SaaS contracts, 7 to 40 pages, each with one deliberate situation and a known answer.

| Category | Cases | What it tests |
|---|---:|---|
| `hidden-cost` | 10 | A compulsory charge sits far from the price. In 2 cases the total still fits the budget |
| `cross-page` | 10 | A later page replaces an earlier term. In 2 cases the replacement is better |
| `changed-term` | 10 | The final contract differs from the agreed deal |
| `harmless-rewrite` | 10 | Same deal, different words, such as a monthly price or "forty-five days" |
| `ambiguous` | 10 | A value is vague or missing, so the right answer is "unclear" |
| `whole-term` | 5 | Price and increase each pass, but together break the budget later |
| `clean` | 5 | Everything passes |

Some traps have a harmless outcome on purpose. Otherwise a method could fail every contract that has an
exception and still look good.

## What a method receives and returns

It receives the page texts, the company policy and, for the 20 final-contract cases, the agreed terms.
It returns:

- `rules`: `pass`, `fail` or `unclear` for `annual_cost`, `annual_increase`, `payment_days`, `uptime`
- `yearly_costs`: worst-case cost of each contract year in paise, or null if it cannot be known
- `commitments`: `kept`, `changed` or `unclear` for each agreed term
- `evidence`: the pages and quotes behind each rule verdict

`annual_cost` checks every year of the term: the subscription grows by the maximum allowed increase, and
compulsory charges are added.

## Rules for using it

- Tune only on the 36 development cases. The 24 held-out cases use two other templates and need
  `--split test`. Run them once a method is finished, and report every run.
- Report counts, such as 9 of 10. With 10 cases, one miss moves a percentage by 10 points.
- `caught violations with full evidence` needs every decisive clause cited and no invented quote.

## Limits

- The contracts are synthetic and share a pool of background text. Real contracts are messier, and the
  commercial clauses here are easier to spot than they would be in practice.
- 60 cases from 5 templates are not 60 independent samples.
- The same author wrote the templates and the methods, so the held-out split shows generalisation to new
  wording by that author, not to real vendors.
- No tables, scans, multiple columns, taxes, currencies other than INR, or part-year terms.
- Results here say nothing about legal quality or real savings.

Rebuild with `python -m pactlens.benchmark.build`. A test checks that the committed files match it.
