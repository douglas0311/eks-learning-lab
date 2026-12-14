# Evaluation results

Raw responses of the evaluation runs. One file per run.

| File | Corpus | Questions | Repetitions | Notes |
| --- | --- | --- | --- | --- |
| `baseline-v1-20261213T223436Z.json` | v1 (documents 01 to 06) | 20 | 5 | First baseline. 36 vectors in the index |
| `baseline-v2-20261213T224109Z.json` | v2 (documents 01 to 07) | 23 | 5 | Adds document 07. 41 vectors in the index |

## Format of these two files

They were produced by calling the query Lambda directly (not with `run_eval.py`), with `top_k=3`, `user_id=baseline-run` and the default `source_prefix`.

```json
{ "corpus": "v1", "top_k": 3, "reps": 5, "rows": [ { "id": "Q01", "rep": 1, "body": { "request_id": "...", "answer": "...", "results": [ { "key": "...", "distance": 0.05, "metadata": { "document_name": "...", "chunk_index": 2, "chunk_text": "..." } } ], "generation_status": "completed" } } ] }
```

Files written by `run_eval.py` have a different layout (`responses` with `retrieved`). The agent's judge must read both.

## Findings

See [eval-baseline.md](../../../../docs/rag/eval-baseline.md).
