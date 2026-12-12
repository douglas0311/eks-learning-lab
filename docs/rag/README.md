# RAG lab and troubleshooting agent

A hands-on project: build a small RAG system on AWS, measure how it fails, and then build an agent that investigates bad answers and tells me which stage failed (retrieval or generation).

The lab is destroyed after every working session. Source documents and Terraform state are preserved; vectors are not (see [pipeline.md](pipeline.md)).

## Documents

| Document | What it holds |
| --- | --- |
| [pipeline.md](pipeline.md) | How the deployed pipeline works and how to run the GitHub Actions workflow |
| [decisions.md](decisions.md) | Decision log: what was chosen, why, and what was rejected |
| [eval-baseline.md](eval-baseline.md) | Baseline run of the evaluation set, findings and open hypotheses |
| [agent-design.md](agent-design.md) | Design of the investigation agent: judge rules, tools, output |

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

1. Run the **RAG Lab** workflow with `action = deploy` (branch `main`).
2. Re-upload the six corpus v1 documents (`scripts/rag/eval/corpus/v1/`) to `labs/ledgerly/`. Destroying the runtime deletes the vectors, so ingestion must run again.
3. Run `scripts/rag/eval/run_eval.py` (corpus v1) and commit the JSON it writes to `scripts/rag/eval/results/`.
4. Upload document 07 from `corpus/v2/` and run again with `--corpus v2`.
5. When finished, run the workflow with `action = destroy` and `confirm_destroy = rag-interview`.
