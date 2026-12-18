# Logging design

Written 2026-12-17. Goal: from one request ID, see the whole story of a question, to diagnose failures and also quality problems:

- low similarity scores point to bad retrieval;
- an old source document points to an ingestion problem;
- a change of model or prompt version points to a regression;
- a sudden rise in "not enough information" answers points to retrieval first.

## Request ID

The query Lambda assigns a unique `request_id` to every question. It travels through every stage, appears in every log line, and is returned in the response (success and error). It is the key for searching logs and for the support flow ("send us the request ID").

## Fields per stage

"Today" refers to `modules/knowledge_base_query/function/handler.py` at the time of writing.

| Stage | Wanted | Today | Gap |
| --- | --- | --- | --- |
| Common | `request_id`, timestamp, outcome | `request_id`, `ts`, `outcome`, `stage` (where it ended), `total_ms`, `top_k`, `source_prefix`, `question_sha256_12`, `user_sha256_12` | none |
| Embedding | duration, status, error | `timings_ms.embedding`, `embedding_model`; `error_code` on failure | an explicit per-stage status |
| Retrieval | duration, number of chunks, chunk ids, source document, score per chunk | `timings_ms.retrieval`; `retrieved[]` with `rank`, `key`, `distance`, `document_name`, `heading`, `chunk_index`, `chunk_chars` | `distance` is not a similarity score (see below); no chunk count field (it is the length of `retrieved`) |
| Generation | duration, input tokens, output tokens, model version, prompt version, declined flag | `timings_ms.generation`, `generation_model`, `generation_stop_reason`, `model_declined` | **input and output tokens, prompt version** |

### Distance and similarity

The index uses cosine distance: lower is closer, 0 is identical. A similarity score is the opposite direction, roughly `1 - distance`. The TRACE stores the distance. Dashboards and alerts must use one convention and name it.

## Design choice: one line per request

The Lambda writes **one aggregated TRACE line per request** (all stages in one JSON object), plus the existing readable log line at the start of each stage.

| Option | Good | Weak |
| --- | --- | --- |
| One aggregated line (today) | One query shows the full story; easy to count and compare | If the process is killed in the middle (a hard timeout), the line may never be written |
| One line per stage | Survives a crash; the last line shows where it stopped | Needs a join by `request_id` to see the whole request |

Today's readable per-stage lines (`Embedding generated | request_id=...`) already cover the crash case. Keep both unless an experiment shows the aggregated line is lost in practice.

## Privacy

The question, the chunk text and the answer are logged only when `LOG_TRACE=true`. Otherwise the TRACE has ids, hashes, ranks, distances and timings. The user id is never logged; a 12-character hash is enough to count distinct users.

## Week 1 changes (to do)

- [ ] Read `usage` (input and output tokens) from the model response and add `input_tokens`, `output_tokens` to the TRACE.
- [ ] Add `prompt_version` (a constant next to `SYSTEM_PROMPT`) to the TRACE.
- [ ] Add a stage status to each stage in the TRACE.
- [ ] Offline tests for the new fields.
