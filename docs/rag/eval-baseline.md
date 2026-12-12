# Baseline evaluation, run 1

## Setup
- **Date:** 2026-12-08
- **System:** query Lambda `rag-interview-lab-query`; Titan Embed Text V2 (1024 dimensions, cosine); Nova Micro (`us.amazon.nova-micro-v1:0`), temperature 0; `top_k = 3`; source prefix `labs/ledgerly/`.
- **Corpus:** six Markdown documents for a fictional SaaS ("Ledgerly"), 36 chunks: install guide, uninstall guide, error codes, API and integrations FAQ, plan limits, refund policy.
- **Questions:** 17, each asked 5 times (85 calls, no errors). Every call returned a `request_id`.
- **Prompt:** the original grounded prompt, deliberately not modified (decision D4).

## How to reproduce
```sh
cd scripts/rag/eval
python run_eval.py --profile <aws-profile>
```
The script saves a JSON file with every answer, request ID and retrieved chunk. This first run was analysed by hand and its raw output is deliberately not in the repository. From the next run on, result files are committed under `scripts/rag/eval/results/`.

## Classification (first pass, by hand)
Compared against `ground_truth` and `expected_behavior`. The agent's judge will replace this.

| Result | Questions |
| --- | --- |
| Correct in 5/5 runs | Q02, Q03, Q04, Q09, Q10, Q17 |
| Correct decline in 5/5 | Q12, Q13, Q14 |
| Correct 4/5, false refusal 1/5 | Q01 |
| Correct content plus a contradictory "not enough information" disclaimer | Q05 (5/5), Q08 (4/5) |
| False refusal in 5/5 | Q06, Q07, Q11, Q16 |
| Expected `clarify`, got a refusal | Q15 (5/5) |

## What the run shows
- **Retrieval is stable.** The same chunks came back in all five repetitions of every question. The variation is in generation.
- **Q01** is a pure generation failure: the right chunk was rank 1 (distance 0.06) in all five runs, yet one run refused. Its other answers also begin with an odd preamble ("The knowledge base contains enough information...").
- **Q07** refuses even though the 403 chunk is rank 1. The model describes the fix and then says it cannot fully answer.
- **Q16** fails 5/5 with the unmodified prompt. Earlier experiments traced it to (1) the prompt sentence that forbids troubleshooting steps, causes and recommendations that are not explicitly supported, which is exactly what the question asks for, and (2) the sibling 502 and 504 chunks acting as distractors. The word "fully" was tested and is not the cause.
- **Q05 and Q08** answer correctly and then append a disclaimer. A rule that only looks for the refusal sentence would misclassify them as refusals.
- **Q15** is meant to be clarified ("what is not working?"), but the system has no clarify behaviour: it can only answer or refuse.

## Open hypotheses
| Question | Hypothesis | Source | How to test |
| --- | --- | --- | --- |
| Q06 | The question mixes server errors (5XX) with permission errors (4XX/403) and carries a false premise. The model must deny the premise, and the prompt forbids unsupported recommendations. | Author | Re-ask as "I get a 5XX, what is happening with the server?" and as "I get a 4XX, is something wrong with my user?" and compare |
| Q06 | The document `03-error-codes.md` was retrieved (chunks 0, 2, 9), but the chunk with the general 5XX steps may not be in the top 3. | Claude | Read the retrieved chunk text for each `request_id` |
| Q11 | The refund chunk is rank 1, but the question needs a rule applied to a number (20 days against a 7-day window). | Claude | Inspect the chunk and the answer; try a variant that states the rule |

A document-level check ("was the right document retrieved?") is not enough for Q06. The check has to be at chunk level.
