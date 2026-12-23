# Policy and cost engine

`assess(terms, policy)` checks extracted terms against company limits. It uses no model and no network.

| Rule | Passes when |
|---|---|
| `annual_cost` | Every contract year is within the budget |
| `annual_increase` | The largest allowed yearly increase is within the limit |
| `payment_days` | There are at least this many days to pay |
| `uptime` | The promised availability is at least this high |

Limits are inclusive. Each verdict is `pass`, `fail`, `unclear`, or `not_applicable` when the company has no
rule, with a reason and the pages behind it. The outcome is `fail` if any rule fails, `review` if anything is
unclear or suspicious text was found, and otherwise `pass`. A person still decides.

## Example

Budget ₹10,00,000 a year, subscription ₹9,00,000, increases of up to 5%, 36 months, and a compulsory
₹75,000 maintenance charge.

| Year | Cost | Budget |
|---|---:|---|
| 1 | ₹9,75,000 | Within |
| 2 | ₹10,20,000 | Over by ₹20,000 |
| 3 | ₹10,67,250 | Over by ₹67,250 |

Every term looks acceptable alone. The engine reports the first year over budget, the amount, and the highest
first-year price that would fit: just over ₹9,07,029 without the maintenance charge.

## Assumptions

- The supplier takes the full allowed increase every year, compounding. This is the worst case, not a forecast.
- Compulsory extra charges stay the same each year.
- A last part-year is charged by the month and compared with the full yearly budget.
- A missing term is never a pass. If the known costs alone are over budget, the result is still a fail. When
  the contract length is unknown, that check assumes at least one full year.
- Contracts of up to 12 months do not need a known increase.
- Taxes, usage charges, one-time fees and other currencies are not covered.

## How it is checked

It was written separately from the benchmark's answer key and gives the same verdicts and yearly costs on all
36 development contracts when it is given the labelled terms. That tests the rules, not the extraction. Tests
also cover limits, missing terms, part-years, rounding and 400 random deals with a fixed seed.
