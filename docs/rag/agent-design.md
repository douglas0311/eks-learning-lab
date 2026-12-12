# Investigation agent: design

Status: **proposed**. Nothing here is built yet.

## Goal
Given a bad answer, find out which stage failed and why, using evidence, and say how confident the diagnosis is.

## RAG pipeline versus agent
The RAG pipeline always runs the same steps in the same order. The agent runs a loop: it decides what to look at next from what it has found. Q16 may need only the retrieval record; Q06 may need chunk text, a re-run with a variant question and the logs.

```
question -> think -> call a tool -> read result -> need more evidence? -> yes: loop / no: report
```

## Failure taxonomy
| Class | Meaning |
| --- | --- |
| `correct` | Answer matches the ground truth and is grounded in the chunks |
| `correct_decline` | The answer is not in the documents and the system declined |
| `false_refusal` | The answer is in the documents, the system declined |
| `answered_with_disclaimer` | Correct content followed by a contradictory refusal |
| `ungrounded` | The system answered with content that is not in the retrieved chunks |
| `incorrect` | The answer contradicts the documents |
| `behavior_mismatch` | Wrong behaviour for the question type, such as a refusal where a clarifying question was expected |

Failed stage: `retrieval`, `generation`, `prompt` or `corpus`.

## Judge
Deterministic rules first.

| Condition | Verdict |
| --- | --- |
| Expected to answer; the answer-bearing chunk is not in the top 3 | `retrieval` failure |
| Expected to answer; the chunk is present; the answer is only the refusal sentence | `false_refusal`, `generation` |
| Expected to decline and the system declined | `correct_decline` |
| Expected to decline and the system answered | `ungrounded` |
| Expected `clarify` and the system refused | `behavior_mismatch` |
| Answer plus a refusal sentence | doubtful, send to the LLM judge |

The LLM judge handles doubtful cases and compares the answer with `ground_truth`.

**Chunk-level check.** "The right document was retrieved" is not the same as "the right chunk was retrieved". The rule checks the chunk text against key facts of the ground truth. Planned: add an `answer_facts` list to each entry of `eval-set.json` (phrases that an answer-bearing chunk must contain), so the check is a plain substring test. In the baseline, document-level and chunk-level checks gave the same verdict for every refusal. The chunk text comes from `get_chunks`, which reads it from the index.

## Planned tools
| Tool | Purpose |
| --- | --- |
| `get_trace(request_id)` | Fetch the TRACE line for one request from CloudWatch Logs |
| `get_chunks(request_id)` | Return the retrieved chunks with text, rank and distance. Reads the chunk keys from the TRACE and the text from the index (`GetVectors`), so it does not depend on `LOG_TRACE` |
| `search_logs(window, question_hash, user_hash)` | Find related requests |
| `rerun(question, variant)` | Ask a variant question to test a hypothesis |
| `compare_runs(run_a, run_b)` | Compare two evaluation runs, before and after a fix |

## Troubleshooting needs mapped to TRACE fields
| Need | Field |
| --- | --- |
| When did it happen | `ts` |
| Is the same question repeated | `question_sha256_12` |
| How many users are affected | `user_sha256_12` |
| Follow one request end to end | `request_id` |
| Retrieval or generation | `retrieved[]`, `timings_ms`, `model_declined`, `stage`, `outcome` |

## Output of a diagnosis
Failed stage, class, evidence (request IDs and chunk ranks), confidence, hypotheses ruled out, and a recommended fix.

## Where it runs
Locally first: a Python CLI that calls Bedrock with tools and reads CloudWatch Logs, plus a simple local GUI. A Lambda version comes later.

## Backlog
- Stop `run_eval.py` with a clear message when every call fails, instead of saving a file of errors.
- Investigate why the deploy smoke test fails after the prefix change; the deployed system itself worked when tested.
- Delete vectors when an S3 object is removed (handle `ObjectRemoved`).
- Mark `chunk_text` as non-filterable metadata; this needs the index to be recreated.
- Add a clarify behaviour so Q15 can pass.
