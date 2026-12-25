# RAG lab and troubleshooting agent

A hands-on project: build a small RAG system on AWS, measure how it fails, and then build an agent that investigates bad answers and tells me which stage failed (retrieval or generation).

The lab is destroyed after every working session. The Terraform state is always preserved. With `destroy-all` the source bucket is destroyed too; with `destroy` only the runtime is, and the source documents stay (see [pipeline.md](pipeline.md)).

## Documents

| Document | What it holds |
| --- | --- |
| [pipeline.md](pipeline.md) | How the deployed pipeline works and how to run the GitHub Actions workflow |
| [decisions.md](decisions.md) | Decision log: what was chosen, why, and what was rejected |
| [eval-baseline.md](eval-baseline.md) | Baseline run of the evaluation set, findings and open hypotheses |
| [agent-design.md](agent-design.md) | Design of the investigation agent: judge rules, tools, output |
| [runbook.md](runbook.md) | Step-by-step checklist for one lab session (deploy, upload, evaluate, destroy) |
| [roadmap.md](roadmap.md) | The 12-week plan with a checklist of deliverables |
| [lessons-week-1.md](lessons-week-1.md) | Debrief of week 1: what we measured, lessons learned and decisions |
| [observability/slos.md](observability/slos.md) | The three SLOs, why this order, error budget, four-layer architecture |
| [observability/logging-design.md](observability/logging-design.md) | Request ID and the fields logged per stage |

## Stages

| # | Stage | Status |
| --- | --- | --- |
| 1 | Fictional SaaS documentation ("Ledgerly") and a 17-question evaluation set | Done |
| 2 | Pipeline upgrades: Markdown ingestion, heading-based chunks, TRACE logs | Done |
| 3 | Deploy and ingest | Done |
| 4 | Corpus isolation with a `source_prefix` filter | Done |
| 5 | Baseline: 17 questions x 5 repetitions | Done (first-pass classification by hand) |
| 6 | Build the agent: judge, tools, diagnosis report | Next |
| 7 | Diagnose Q16 (left unfixed on purpose) | Planned |
| 8 | Fix the prompt, re-run, compare before and after | Planned |
| 9 | Second pipeline on OpenSearch for comparison; branded UI | Parked |

## How to resume a session

Follow the [runbook](runbook.md).
