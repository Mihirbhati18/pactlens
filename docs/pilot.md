# PactLens · Stage 1

A small, runnable test of evidence extraction for English SaaS agreements. It selects one complete source sentence per field or abstains. All five contracts are fictional, two pages each, with a shared layout. These development results are not CUAD, production, long-document or LLM results. Do not use them as resume performance claims.

## Windows PowerShell · from the extracted project folder

Use Python 3.12. Offline commands make no AI calls. Installation needs package access.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe pilot.py
```

On Linux/macOS use python3.12 -m venv .venv then substitute .venv/bin/python for the Windows executable. Run from this directory. The five sample PDFs are included. To regenerate after editing fixtures/source.txt run python make_samples.py. Revisit labels whenever you change any sentence order.

## Optional model experiment

One provider, Groq, using openai/gpt-oss-20b with strict structured output. The live run sends all five sample documents as text to an external provider. Only use these fictional inputs. Confirm free account limits before running. No credentials belong in source control or chat.

PowerShell 7, in the same folder after the setup above:

```powershell
$env:GROQ_API_KEY = Read-Host 'Groq API key' -MaskInput
try { .\.venv\Scripts\python.exe pilot.py --live } finally { Remove-Item Env:GROQ_API_KEY }
```

The first pass is the single-prompt baseline. The second pass sees the same PDF text and the first draft, and checks for overrides, exceptions, unrelated evidence and missed fields. Each pass is evaluated with and without the same code filter. Up to ten initial requests. Server errors stop the run. Rerun to resume from completed calls, or move runs/cache outside the project to force fresh responses. Cached usage and latency describe the original call. Check cached before adding token counts. Results are in runs/live.json. A mock tests client behavior only. A live call was not made in the build environment.

Inspect calls, then metrics.single_raw, single_checked, reviewed_raw, and reviewed_checked. Inspect rows to diagnose differences. Failures must stay visible. A blank quote rejection is not a successful extraction. If using a previously populated directory, check timestamps after errors because older results remain.

## Offline result · exact evidence sentence

| Field | Gold positives | TP | FP | FN | F1 |
|---|---:|---:|---:|---:|---:|
| Renewal | 4 | 3 | 1 | 1 | 75.0% |
| Non-renewal notice | 3 | 1 | 3 | 2 | 28.6% |
| Termination for convenience | 3 | 2 | 2 | 1 | 57.1% |
| Liability cap | 3 | 3 | 1 | 0 | 85.7% |
| Governing law | 4 | 4 | 1 | 0 | 88.9% |
| Base price | 4 | 3 | 1 | 1 | 75.0% |
| Payment deadline | 5 | 5 | 0 | 0 | 100% |
| Price escalation | 4 | 3 | 2 | 1 | 66.7% |
| **Micro total** | **30** | **24** | **11** | **6** | **73.85%** |

The keyword baseline takes the first matching sentence from each fixture. All 35 returned quotes appear on their cited pages, including 11 wrong selections. The filter alone does not improve this baseline. For example, the Harbor order has a one-time setup amount before the subscription fee. The Quartz order has a rider replacing the 3% ceiling with 6%. Juniper has a service-change deadline distinct from the renewal deadline.

Full offline scores and raw evidence are in docs/offline-reference.json. Runs generate runs/offline.json or runs/live.json. The 11 unit tests cover label alignment, edge cases, mocked requests and caching, and regression counts. If adding cases update the regression test.

## Labels and scoring

The answer key lists IDs page.section in FIELDS order from extraction.py. Null means no supported answer under the given field definition. Each slot is scored by PDF, field, physical page and sentence, collapsing whitespace only. A wrong sentence in a positive slot is both a false positive and a false negative. Correct nulls earn no F1 points. Missing quote rate uses returned predictions as its denominator. Also track coverage and recall to catch models that abstain excessively. F1 is 2TP / (2TP + FP + FN). Undefined ratios are null.

The metric tests exact sentence retrieval. Shorter valid quotations, alternate supporting evidence and paraphrases may score as errors. A genuine quotation does not verify a model's interpretation. To claim a drop in unsupported answers, independently label support for each claim including exceptions on held-out examples and report changes in coverage. No normalized price or policy calculation is scored yet.

## Scope for the next benchmark

Map the first five fields to CUAD's Renewal Term, Notice Period To Terminate Renewal, Termination For Convenience, Cap On Liability and Governing Law. Use CUAD's own annotated spans for those, with an explicit multiple-span metric. Do not pool this pilot's exact-sentence numbers with CUAD. Hand-label recurring price, payment deadline and escalation separately. Keep contracts related by template or revision together. Freeze prompts before testing. Keep fallback cases, harmless rewrites, no-answer cases and 40-page contracts in the larger benchmark.

## Container

```sh
docker build -t pactlens:pilot .
docker run --rm pactlens:pilot
```

Docker builds run tests. The default container prints offline scores. Local Python writes the permanent JSON on the host. The GitHub workflow builds and runs the offline container with no model secrets. Docker and GitHub-hosted CI remain unverified until run in those environments.

## References

- [CUAD paper, full category list](https://arxiv.org/pdf/2103.06268)
- [CUAD dataset](https://www.atticusprojectai.org/cuad/)
- [Groq structured outputs](https://console.groq.com/docs/structured-outputs)
- [Groq limits](https://console.groq.com/docs/rate-limits)
