# Architecture

Status: the benchmark, extraction, policy engine, final check and negotiation engine are built. The
held-out contracts are scored, see the README. The web app runs in containers. A
demo with the sample deal is at https://pactlens-demo.onrender.com.

```mermaid
flowchart TD
    A[Contract PDF] --> B[Pages and clauses]
    B --> C[Hidden instruction screen, then term extraction]
    C --> D[Evidence check: quote is on the page]
    D --> E[Policy rules and whole-term cost]
    E --> F[Counteroffer engine]
    F <--> G[Simulated vendor]
    F --> H[Human approval]
    H --> I[Agreed terms]
    J[Final contract PDF] --> K[Final check]
    I --> K
    K --> L[Commitment, budget and cost report]
    M[60-case benchmark] -.scores.-> E
    M -.scores.-> K
```

**The main rule:** a language model may read clauses and write messages. Code checks the evidence, does the
arithmetic, applies the policy and chooses offers. A person approves.

| Path | Purpose |
|---|---|
| `src/pactlens/evidence.py` | Read PDFs and verify quotes |
| `src/pactlens/clauses.py` | Split a contract and select relevant clauses |
| `src/pactlens/screen.py` | Keep hidden instructions away from the extraction |
| `src/pactlens/extraction.py` | Read terms and verify them, see [extraction.md](extraction.md) |
| `src/pactlens/llm.py` | Cached, capped model client |
| `src/pactlens/policy.py` | Policy rules and yearly cost, see [policy.md](policy.md) |
| `src/pactlens/final_check.py` | Compare the final contract with the agreed deal, see [final-check.md](final-check.md) |
| `src/pactlens/negotiation.py` | Counteroffers and approvals, see [negotiation.md](negotiation.md) |
| `src/pactlens/web/` | API, job queue, worker and sample deal, see [web.md](web.md) |
| `web/` | React site |
| `src/pactlens/check.py` | Command that checks a contract PDF |
| `src/pactlens/cuad/` | Scoring on real contracts, see [cuad.md](cuad.md) |
| `src/pactlens/real/` | Chooses real contracts for a test, see [real-contracts.md](real-contracts.md) |
| `src/pactlens/benchmark/facts.py` | Answer-key arithmetic, kept apart from the product |
| `src/pactlens/benchmark/cases.py` | The 60 case definitions |
| `src/pactlens/benchmark/wording.py` | Contract language for the 5 templates |
| `src/pactlens/benchmark/build.py` | Generates PDFs and `cases.json` |
| `src/pactlens/benchmark/vendors.py` | Simulated vendors and scenarios |
| `src/pactlens/benchmark/negotiate.py` | Compares negotiation strategies |
| `src/pactlens/benchmark/demo.py` | Generates the demo contract |
| `src/pactlens/benchmark/baseline.py` | Reference methods to beat |
| `src/pactlens/benchmark/product.py` | Scores the whole product beside the baseline |
| `src/pactlens/benchmark/score.py` | Scoring |
| `src/pactlens/pilot/` | Earlier sentence-level extraction pilot, see [pilot.md](pilot.md) |
