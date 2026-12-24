# Negotiation

Chooses counteroffers with plain code. A person approves every step, and nothing is sent automatically.

1. **Limits.** Every offer it considers already meets company policy in every contract year.
2. **Score.** An offer scores 100 if it gives the buyer everything it hoped for and 0 at the policy limits.
   Cost, payment time, uptime and length count by weights the buyer sets.
3. **Hold.** The score it will settle for falls evenly from 100 to the buyer's minimum over the rounds.
4. **Choose.** Among offers at or above that score, it picks the one that falls least short of what the vendor
   last asked for. So it gives way where the vendor asks and holds where the vendor does not.
5. **Accept.** It accepts an offer that meets policy and is as good as what it would settle for now. An offer
   with an unsettled term, or with text that tries to steer a reviewer, is never accepted.

Compulsory charges are always folded into the price, so an offer leaves no separate fee to grow later. The
agreed deal goes straight into the [final contract check](final-check.md).

`Negotiation` in `src/pactlens/negotiation.py` waits for `approve(name)` after each decision. `save()` and
`restore()` keep the state while a person decides.

## Comparison on simulated vendors

200 development scenarios, 6 rounds each. A deal was possible in 167. The baseline moves every term towards
its limit by the same share each round, with the same limits, vendors and rule for accepting.

| | This engine | Fixed concessions |
|---|---:|---:|
| Deals reached, of those possible | 167/167 | 167/167 |
| Deals outside policy | 0 | 0 |
| Average buyer score, of 100 | 36.0 | 17.1 |
| Average round of agreement | 5.2 | 5.5 |

The engine's deal scored higher in 113 scenarios, lower in 16 and the same in 38. The engine was improved on
these same scenarios, so they are not a final result.

**Final result.** 200 held-out scenarios, run once on 2026-12-24 with the engine unchanged. A deal was possible in 166.

| | This engine | Fixed concessions |
|---|---:|---:|
| Deals reached, of those possible | 166/166 | 166/166 |
| Deals outside policy | 0 | 0 |
| Average buyer score, of 100 | 36.4 | 19.1 |
| Average round of agreement | 5.2 | 5.4 |

The engine's deal scored higher in 103, lower in 13 and the same in 50. The held-out scenarios use the same three
kinds of simulated vendor with new numbers, so this does not show how it would do against real vendors.

```powershell
.\.venv\Scripts\python.exe -m pactlens.benchmark.negotiate
```

## Limits

- The vendors are simple rules written by the author of the engine: one gives way evenly, one gives way first
  on what it cares about least, and one holds out until late. They say nothing about real vendors.
- Scores depend on the weights and hopes the buyer enters.
- A comparison with a language model choosing the offers has not been run yet.
- Only the six commercial terms are negotiated.
