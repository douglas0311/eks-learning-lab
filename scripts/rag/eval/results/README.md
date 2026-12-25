# Evaluation results

Raw responses of the evaluation runs. One file per run.

| File | Corpus | Questions | Repetitions | Notes |
| --- | --- | --- | --- | --- |
| `baseline-v1-20261213T223436Z.json` | v1 (documents 01 to 06) | 20 | 5 | First baseline. 36 vectors in the index |
| `baseline-v2-20261213T224109Z.json` | v2 (documents 01 to 07) | 23 | 5 | Adds document 07. 41 vectors in the index |
| `baseline-20261218T174409Z.json` | v1 | 20 | 5 | Repeat of the v1 baseline on 2026-12-18, run with `run_eval.py` (runbook step 4). First run with the TRACE fields for tokens and prompt version. 37 vectors (36 plus the smoke vector) |
| `baseline-v1-20261218T174759Z.json` | v1 | 20 | 5 | Second repeat on 2026-12-18, a few minutes later, same lab and same code, by direct Lambda invocation. Shows run-to-run variation |
| `baseline-v1-20261218T175843Z.json`, `...175844Z.json`, `...175845Z.json` | v1 | 20 | 5 each | Three more repeats, same lab and code, by direct Lambda invocation. The timestamp in the name is when the file was saved, not when the run started (all three ran within a minute) |
| `baseline-20261218T214720Z.json` | v1 | 24 | 5 | Nova Micro, prompt v1 (no "Not covered" notes in any response). Run with `run_eval.py` on 2026-12-18, after the 20-question repeats. First v1 baseline that includes Q24 to Q27, so it is the like-for-like comparison for the files below |
| `nova-micro-prompt-v1-q24-q27-3runs-20261218.json` | v1 | 4 (Q24 to Q27) | 5 x 3 runs | Nova Micro, prompt v1. Compound questions only, three runs of five repetitions (60 responses). Each row carries a `run` number |
| `nova-micro-prompt-v2-20261218.json` | v1 | 24 | 5 | Nova Micro, prompt v2 (the fixed-phrase text). Direct invocation |
| `nova-micro-prompt-v3-20261218.json` | v1 | 24 | 5 | Nova Micro, prompt v3 (gap note scoped to what the question asks) |
| `nova-pro-prompt-v3-run1-20261218.json`, `...run2...`, `...run3...` | v1 | 24 | 5 each | Nova Pro, prompt v3, three runs |
| `baseline-20261225T193816Z.json`, `...T193934Z.json`, `...T194012Z.json` | v1 | 24 | 5 each | Nova Pro, **prompt v4** (`e9e7f45a6eb4`), three consecutive runs on 2026-12-25 with `run_eval.py --corpus v1`, same lab and code. The Lambda logs showed 363 requests with `prompt_version` v4 and that hash (360 from the runs plus 3 manual checks). Like-for-like with the three prompt v3 Nova Pro files above. These files carry no prompt metadata, so the prompt version is recorded here |
| `baseline-20261225T220835Z.json` | v1 | 24 | 1 | **Diagnostic, not scored.** Nova Pro, prompt v4, `top_k` = 10, one repetition (step 0 of [the top_k experiment](../../../../docs/rag/experiments/top-k.md)). Used to find the rank of the chunks that Q19 and Q25 need. Run with `run_eval.py --corpus v1 --top-k 10 --reps 1` |
| `baseline-20261225T222220Z.json`, `...T222301Z.json`, `...T222411Z.json` | v1 | 24 | 5 each | Nova Pro, prompt v4, **`top_k` = 7**, three consecutive runs on 2026-12-25 with `run_eval.py --corpus v1 --top-k 7`. The Lambda logs showed 360 requests with `top_k=7` and prompt v4 (`e9e7f45a6eb4`). Result in D16: not adopted |

## Format of the direct-invocation files

The files from 2026-12-13 and the `baseline-v1-20261218T17...` files were produced by calling the query Lambda directly (not with `run_eval.py`), with `top_k=3`, `user_id=baseline-run` and the default `source_prefix`.

```json
{ "corpus": "v1", "top_k": 3, "reps": 5, "rows": [ { "id": "Q01", "rep": 1, "body": { "request_id": "...", "answer": "...", "results": [ { "key": "...", "distance": 0.05, "metadata": { "document_name": "...", "chunk_index": 2, "chunk_text": "..." } } ], "generation_status": "completed" } } ] }
```

Files written by `run_eval.py` have a different layout (`responses` with `retrieved`). The agent's judge must read both.

The files whose names start with `nova-` use the same layout as the direct-invocation files, plus top-level metadata: `prompt_version`, `prompt_sha256_12`, `generation_model` and a short `note`. Prompt hashes: v1 `a12e5116b070`, v2 `bfdbc27f7836`, v3 `7766f9c83dcb`, v4 `e9e7f45a6eb4`.

## Findings

See [eval-baseline.md](../../../../docs/rag/eval-baseline.md).
