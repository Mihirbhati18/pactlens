# Decisions log

What was chosen, what else was considered, and why. Newest stage first.

## Stage 7: launch

| Decision | Alternatives | Why |
|---|---|---|
| A secret cookie for each browser | Accounts with passwords | Visitors can try it at once, and there are no passwords or emails to protect |
| Let everyone upload 2 short contracts a day, 10 in total | Only the sample, or an access code | With uploads closed the site looked static, and most visitors would not have a code. A code is still possible |
| A public server refuses uploads unless a setting allows them | Allow them | A forgotten setting should fail safe |
| Limit visitors by cookie, and everyone by a total | Limit by internet address | Colleges and offices share one address. Clearing cookies gets past the first limit but not the total |
| Upload limits counted in the database | The token log on disk | A free host loses its files on restart, which would reset the limit |
| Replay saved model answers for the sample | Call the model each time, or save the finished result | Costs no quota, and the PDF reading and evidence checks still run for real |
| The worker can run inside the web server | A second service | Free hosts run one process. The queue is the same, so a separate worker still works |
| Sleep until an upload or a due retry | Check every second | Constant checks would keep a hosted database awake and use up its free hours |

**What went wrong**

- The benchmark contracts are short, so nobody noticed that a long contract was cut to a few clauses. The test on
  [real contracts](real-contracts.md) showed it.
- The first repair changed the instructions to the model as well. Development fell from 35 to 30 of 36 contracts, and
  two missing prices were reported as no charge. It was rejected, the old instructions came back, and the checks were
  moved into code.
- The usage log did not count answers the provider refused, so the daily cap was too generous.
- The first live version never looked at the currency, so $50,000 would have been compared with a budget of ₹50,000.
  Amounts must now be in rupees, or they are reported as not settled. Every benchmark contract was in rupees, so no
  test could show this.
- The running-server test took 33 seconds on Windows, because `localhost` tries IPv6 first and waits. With
  `127.0.0.1` it takes 4.

## Stage 6: web app

| Decision | Alternatives | Why |
|---|---|---|
| Job queue in PostgreSQL with leases | Celery and Redis, or reading inside the request | Reading can take minutes. One small table gives retries and recovery without another service |
| Waiting for quota does not count as a failed attempt | Give up after three tries | The daily limit is normal on a free plan, not a fault |
| Version number on each negotiation | Last write wins | A double click or a second tab cannot approve twice |
| Save terms, work out reports when asked | Save reports | A saved report could disagree with the current rules |
| Show the page text with the quoted clause marked | Show the PDF itself | The reader sees at once what the result is based on |
| Server also serves the built site | A separate web server | One address, so no cross-site access has to be allowed |

**What went wrong**

- Windows blocked the driver's bundled library. On Windows the app uses the library that comes with PostgreSQL.
- Error text from a failed read was lost before it was saved, because Python clears the exception variable. The
  linter found it before the first run.
- The first layout put the negotiation above the findings it depends on.

## Stage 5: negotiation

| Decision | Alternatives | Why |
|---|---|---|
| Code chooses the offer | Let a language model choose | A model can be talked past a limit. Code cannot offer something outside policy |
| Pick the offer nearest the vendor's request, at a score the buyer accepts | Move every term a little each round | Gives way only where the vendor asks |
| Plain saved state for approvals | LangGraph | The flow is one loop with five states. A framework would add a dependency and save no code |
| Vendors have private limits the engine never receives | Share them | The result would mean nothing otherwise |
| Report how many deals were possible | Report only the share that agreed | In some scenarios the limits do not overlap, and no deal is the right answer |
| Fold compulsory charges into the price | Negotiate them separately | A separate fee is the thing that tends to come back |

**What went wrong**

- The first version missed 4 of 167 possible deals. Its last offer could fall just short of the vendor's
  request, although policy allowed the full amount. It now always considers the exact request.
- It never offered a flat price, which is the most a vendor can earn within a yearly budget. Adding that found
  the last missed deal.
- The baseline lacked the flat price too and looked worse than it should, missing 4 deals. With it, both
  strategies reach every possible deal, so the engine's advantage is better deals, not more deals.

## Stage 4: final contract check

| Decision | Alternatives | Why |
|---|---|---|
| Three separate answers: promises, policy, money | One score or one verdict | Each can go wrong alone. A shorter payment time can break a promise and still meet policy |
| Compare terms, not wording | Text diff, or ask a model whether two contracts match | A rewrite with the same meaning should not raise an alarm, and a small number on a new page should |
| Read the whole final contract again | Check only the changed pages | A change on one page can replace a term on another |
| Cost difference over the months both deals cover, extra months apart | Compare the totals | A longer contract always costs more in total, which would look like a price rise |
| Terms missing from the agreed deal are shown and need review | Skip them | A new charge could hide in a term nobody wrote down |
| The best result is "matches the agreed deal", never "approved" | Approve automatically | A person decides |

**What went wrong**

- The first draft skipped terms the agreed deal did not mention, so a new charge there would have gone unreported.
- Three of nine deliberate mistakes in the code passed the first tests. The tests were made stricter.

## Stage 3: policy and cost

| Decision | Alternatives | Why |
|---|---|---|
| Check every contract year, assuming the full increase | Check the first year, or each term alone | A deal can fit in year 1 and break the budget later |
| Exact fractions, rounded once per year | Floating point, or rounding each year's price before the next increase | Repeated rounding drifts, and a budget limit is exact |
| Find the highest safe price by search | Rearrange the formula | It reuses the cost function, so the two cannot disagree about rounding or part-years |
| A missing term gives "unclear", unless known costs already fail | Treat missing as zero, or always unclear | Zero hides costs. Always unclear would hide a certain failure |
| Write it apart from the answer key | Share the code | A shared mistake would score as correct |

## Stage 2: extraction

| Decision | Alternatives | Why |
|---|---|---|
| Send selected clauses, not the whole contract | Whole document, fixed-size chunks | A 40-page contract does not fit the free limit of 8,000 tokens a minute |
| Model reports the contract's own units, code converts | Let the model convert | Unit conversion is arithmetic, and code can check a number only if it appears in the quote |
| Failed checks give "unsettled" | Keep the value with a low score | A missing value sends a person to look. A wrong one does not |
| Cache by the full request | Cache by clause text | The same clause can mean something else beside different clauses |
| An outage stops the run | Count it as a wrong answer | A dropped connection says nothing about the method |
| Screen for hidden instructions in a separate step on another model | Trust the prompt, keyword list, ready-made guard model | See below |

**What went wrong**

- The model copied clauses exactly but garbled their numbers, so good quotes were rejected. Clause numbers
  are no longer sent.
- It missed a later clause that replaced the payment period. It now has to list replacements first.
- It skipped a compulsory service that had no stated price, which made its cost look like zero. The
  instruction now covers anything the customer has to take, priced or not.
- Two of three hidden instructions changed the result, although the prompt said to ignore them. The quote
  check could not help, because the fake sentence really was in the contract. A ready-made guard model
  (`llama-prompt-guard-2-86m`) flagged only 2 of 9 attack texts at a 0.5 threshold, so it was not used.

## Stage 1: benchmark

| Decision | Alternatives | Why |
|---|---|---|
| Build the benchmark before the product | Build first, test later | Without a score there is no way to tell whether a change helped |
| Generate contracts from known facts | Label real contracts by hand | The right answer is certain, and rare traps can be included on purpose. The cost is realism, so CUAD will test extraction on real contracts |
| Split by template, 3 for development and 2 held out | Split cases at random | Cases from one template share wording, so a random split would leak it |
| Write each expected verdict by hand and also calculate it | Trust the calculation | Two independent sources have to agree, which catches a wrong label |
| Keep the answer key's arithmetic apart from the product's | Share one module | A shared bug would score itself as correct |
| Whole paise and basis points | Floating point | Budget limits are exact, so rounding errors would change verdicts |
| Report violations caught and false alarms, not accuracy | One accuracy number | Approving everything already gets 122 of 144 development verdicts right |
| Count missing output as wrong | Skip it | Skipping would reward a method that fails on hard cases |

**What went wrong**

- The pilot's quote check used a plain substring match, so "INR 80" was accepted as a quote from a
  contract that says "INR 800,000", and "5%" from one that says "15%". It now matches whole tokens.
- In the first design of the hidden-cost cases, yearly increases alone would have broken the budget. A method could have been right for the wrong reason. The subscription alone now
  always fits the budget, and a test enforces it.
- The first keyword baseline split sentences badly and got 87 of 144 verdicts. A weak baseline makes
  any result look good, so it was repaired and now gets 124.

## Planned, not built

- **PostgreSQL job queue instead of Celery and Redis.** The load is small and it is one less service.
  Jobs need leases, retries and duplicate prevention so that a crashed worker loses nothing.
- **Cache keys include related clauses, prompt, model and schema versions.** The same clause can mean
  something different when a definition elsewhere changes.
- **Final contracts always get a full analysis.** Rechecking only changed text can miss a definition
  that changes the meaning of clauses that look the same.
- **pgvector only if keyword search is not enough,** decided by a measured comparison.

## Extraction pilot

**Why start with one sentence per field?** It isolates retrieval mistakes before policy logic. The trade-off is incomplete evidence when several passages jointly define a term. The Harbor subscription and its maintenance supplement require separate extraction before any total-cost claim.

**Why a deterministic baseline?** It is repeatable without an account. The actual AI comparator is the first live pass. The second pass costs an additional inference per contract. Retain it only if measured benefit justifies that cost.

**Why separate citation checks from support?** A court location looks like a jurisdiction but might not state governing law. An exact quote can still be wrong for the question. Compare raw and checked predictions on the same calls. Rejected predictions become abstentions.

**Why pypdf?** It reads these text PDFs without an external binary. The baseline sentence heuristic expects the included layout. Scans, columns and OCR remain outside the pilot.

**Next milestone.** Inspect the five live cases, extend to unseen layouts and multiple evidence spans, then validate typed values and monetary units before implementing any budget checks. Add a fresh full analysis of the revised agreement against approved terms in the product demo. Do not market this pilot as a working negotiation or legal service.
