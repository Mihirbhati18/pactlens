# Architecture

Status: stage 1 is built. Everything marked *planned* does not exist yet.

```mermaid
flowchart TD
    A[Contract PDF] --> B[Pages and clauses]
    B --> C[Term extraction, planned]
    C --> D[Evidence check: quote is on the page]
    D --> E[Policy rules and whole-term cost, planned]
    E --> F[Counteroffer engine, planned]
    F <--> G[Simulated vendor, planned]
    F --> H[Human approval, planned]
    H --> I[Saved commitments, planned]
    J[Final contract PDF] --> K[Final check, planned]
    I --> K
    K --> L[Commitment, budget and cost report, planned]
    M[60-case benchmark] -.scores.-> E
    M -.scores.-> K
```

**The main rule:** a language model may read clauses and write messages. Code checks the evidence, does the
arithmetic, applies the policy and chooses offers. A person approves.

| Path | Purpose |
|---|---|
| `src/pactlens/evidence.py` | Read PDFs and verify quotes |
| `src/pactlens/benchmark/facts.py` | Answer-key arithmetic, kept apart from the product |
| `src/pactlens/benchmark/cases.py` | The 60 case definitions |
| `src/pactlens/benchmark/wording.py` | Contract language for the 5 templates |
| `src/pactlens/benchmark/build.py` | Generates PDFs and `cases.json` |
| `src/pactlens/benchmark/baseline.py` | Reference methods to beat |
| `src/pactlens/benchmark/score.py` | Scoring |
| `src/pactlens/pilot/` | Earlier sentence-level extraction pilot, see [pilot.md](pilot.md) |
