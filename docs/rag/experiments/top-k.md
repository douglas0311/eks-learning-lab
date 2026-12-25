# Experiment: more retrieved chunks (`top_k`)

Written 2026-12-25, **before any run**. The criteria below are fixed now and are not changed after seeing results. Results go to [decisions.md](../decisions.md) as D16.

## Question

Does returning more than 3 chunks fix the questions whose answer is not in the top 3, without hurting groundedness, the refusals on unanswerable questions, or latency?

## Evidence that motivates it

`tools/retrieval_rank.py` (Sal) run on one prompt v4 run (top_k = 3, 20 questions that have expected facts):

| Question | What is missing from the top 3 | Where it lives |
| --- | --- | --- |
| Q25 (webhooks and plans) | the plans table row for webhooks | `05-plan-limits.md`, chunk 0 |
| Q19 (Free plan and 429) | "the Free plan has no API access" | `05-plan-limits.md` chunk 0, `04-api-integration-faq.md` chunk 1 |

All other questions already have every expected fact in the top 3. Q25 and Q19 fail 5 of 5 times in every run with the same classes, so the cause is retrieval, not generation. (Q06 is not in this list: its steps are retrieved, and they are not required. See D15.)

## What changes, and what does not

- **Changes:** `top_k`, sent by `run_eval.py --top-k K` (a request parameter; the Lambda accepts 1 to 100). No code change and no deploy of new code.
- **Does not change:** model (Nova Pro), prompt (v4, hash `e9e7f45a6eb4`), corpus (v1), the 24 questions, 5 repetitions, the judges (rules plus Haiku j1).

## Step 0: diagnostic (not scored)

One run with `--top-k 10 --reps 1` on all 24 questions, then `retrieval_rank.py` on the result. It gives, per question, the smallest k that contains all expected facts.

**Rule to choose K (fixed now):** take the larger of the two values for Q19 and Q25 (`k_all`) and use the smallest of 5, 7 or 10 that covers it. If either needs more than 10, **stop**: the problem is chunking or the query, not `top_k`, and the three scored runs are not made.

## Step 1: three scored runs

`run_eval.py --corpus v1 --top-k K`, three times, same method as v3 and v4.

## Success criteria (fixed before running)

All must hold, on the mean of the three runs unless stated:

1. **Completeness:** at least +4 points over the v4 mean with the revised Q06 (85.8%), that is 89.8% or more. The v4 runs spread 2.5 points, so +4 is outside the noise. (This base was 81.7% before Q06 was revised on 2026-12-25; it was changed before any run of this experiment.)
2. **Targets fixed:** Q25 and Q19 each classified complete in at least 12 of their 15 responses across the three runs.
3. **Groundedness:** at least 98% in every run, and Q26 with an unsupported claim in at most 1 of its 15 responses (v4: 0). More chunks put more neighbouring text in the context, which is the risk behind this criterion.
4. **Unanswerable questions:** Q12 to Q14 still declined in 15 of 15 responses per run, and 0 false refusals on answerable questions.
5. **No collateral loss:** completeness on the other 18 questions does not drop more than 2 points below its v4 value.
6. **Cost and latency (reported, with one hard limit):** record input tokens per request and `total_ms` from the TRACE. The hard limit is p95 under 5 seconds (the latency SLO).

If criterion 3 or 4 fails, K is **not adopted**, whatever happens to completeness.

## If it passes

Set the default `TOP_K` of the Lambda to K in Terraform (separate PR; the request parameter used in the runs does not change the default). If only some criteria pass, write that down as the result of D16 and decide the next experiment from it.

## Not in this experiment

- **Q06:** resolved before this experiment: the answer is correct as given, and the evaluation set was revised (D15).
- **Q15:** clarification rule (prompt v5).
- **Q18:** unstable gap note, 3 of 5 in two runs.
- Reranking, chunk size and query rewriting: only if Step 0 says `top_k` is not enough.

## Session plan

Runbook steps 1 to 3 (deploy, credentials, upload corpus v1, wait one minute), check one answer and the TRACE line (`prompt_version` v4, hash `e9e7f45a6eb4`), Step 0, choose K, Step 1, then destroy the same session. About 30 minutes and well under $1.
