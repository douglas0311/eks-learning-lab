# Sal memory

## Human labels (Douglas, 2026-12-13)
Q05 answered_with_disclaimer, Q08 answered_with_disclaimer, Q16 false_refusal, Q17 false_refusal, Q18 false_refusal, Q21 partial. Stored in `tests/human_labels.json`.
Douglas and Claude disagreed on 3 of the first 6 labels, which is why the rules are written down.

## Findings from the first runs (115 answers, corpus v2)
- Retrieval failures: Q19 (answer spread over 3 documents, top_k=3) and Q17 (document 07 displaced chunks of document 03). Everything else that fails is generation.
- The model does not refuse with one fixed sentence: it uses many variants, sometimes mixed with useful content.
- Run-to-run variation: Q01 gives a correct answer 2 of 5 times and a refusal 3 of 5, with identical chunks.

## Open
- LLM judge for `needs_review` and for refusals that contain the key conclusion (Q21).
- Tools: get_trace, get_chunks, search_logs, rerun, compare_runs (need the lab up).
