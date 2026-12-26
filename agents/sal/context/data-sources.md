# Data sources

Repo root (this agent lives in `agents/sal/` of the same repo, so these paths are relative to the repo root):

| What | Path |
| --- | --- |
| Evaluation set (23 questions, ground truth, `answer_facts`) | `scripts/rag/eval/eval-set.json` |
| Results of each run | `scripts/rag/eval/results/*.json` |
| Corpus | `scripts/rag/eval/corpus/v1/`, `v2/` |

## Layout A (runs made with the AWS sandbox)
`{"corpus", "top_k", "reps", "rows": [{"id", "rep", "body": {"request_id", "answer", "results": [{"key", "distance", "metadata": {"document_name", "chunk_index", "chunk_text"}}]}}]}`

## Layout B (`run_eval.py`)
`{"questions": [...], "responses": [{"id", "rep", "request_id", "answer", "retrieved": [{"rank", "distance", "metadata"}], "error"}]}`

`tools/load_results.py` reads both.
