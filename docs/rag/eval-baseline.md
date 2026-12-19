# Baseline evaluation, run 1

## Setup
- **Date:** 2026-12-08
- **System:** query Lambda `rag-interview-lab-query`; Titan Embed Text V2 (1024 dimensions, cosine); Nova Micro (`us.amazon.nova-micro-v1:0`), temperature 0; `top_k = 3`; source prefix `labs/ledgerly/`.
- **Corpus:** six Markdown documents for a fictional SaaS ("Ledgerly"), 36 chunks: install guide, uninstall guide, error codes, API and integrations FAQ, plan limits, refund policy.
- **Questions:** 17, each asked 5 times (85 calls, no errors). Every call returned a `request_id`.
- **Prompt:** the original grounded prompt, deliberately not modified (decision D4).

## Corpus versions
This baseline ran on corpus v1 and the 17 original questions. The evaluation set now has 23 questions: Q18 to Q23 were added afterwards to stress retrieval and are not part of this run. See [decisions.md](decisions.md), D9.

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

## Offline chunk check
The chunker is deterministic, so the chunks of the deployed index can be rebuilt locally from the six documents and compared with what each question retrieved. For every question that failed 5/5 on a refusal, the chunk with the answer was in the top 3:

| Question | Retrieved (document 03 unless noted) | Chunk that answers it | In top 3? |
| --- | --- | --- | --- |
| Q06 | 0, 2, 9 | 0 ("permission problems are reported as 403, never as a 5XX error") and 9 (general 5XX steps) | Yes, both |
| Q07 | 2, 1, 9 | 2 (403 Forbidden: role does not allow the action) | Yes, rank 1 |
| Q11 | 06: 0, 1, 2 | 06 chunk 0 (monthly plans: refund within 7 days only) | Yes, rank 1 |
| Q16 | 7, 8, 6 | 7 (503: overloaded or maintenance, check the status page) | Yes, rank 1 |

All four are therefore generation failures, not retrieval failures. Together with the disclaimers on Q05 and Q08 and the single refusal on Q01, six of 17 questions are affected by how the model uses the grounded prompt. Retrieval is not the bottleneck in this corpus.

## Open hypotheses
| Question | Hypothesis | Source | How to test |
| --- | --- | --- | --- |
| Q06 | The question mixes server errors (5XX) with permission errors (4XX/403) and carries a false premise. The model must deny the premise, and the prompt forbids unsupported recommendations. | Author | Re-ask as "I get a 5XX, what is happening with the server?" and as "I get a 4XX, is something wrong with my user?" and compare |
| Q06 | The chunk with the general 5XX steps may not be in the top 3. | Claude | **Refuted** by the offline chunk check: chunks 0 and 9 were both retrieved. |
| Q11 | The refund chunk is rank 1 (confirmed), but the question needs a rule applied to a number (20 days against a 7-day window). | Claude | Try a variant that states the rule, such as "is a refund possible after 7 days?" |

Q06 does not show that a document-level check is insufficient (the claim made earlier in this log): here the document-level and chunk-level checks agree. The chunk-level check is still the safer rule, because a document can contribute a chunk that does not hold the answer.

## Runs since the first baseline (2026-12-13 to 2026-12-18)
The first baseline above has 17 questions on Nova Micro. Later runs added questions and changed the prompt and then the model. The raw files are in [`scripts/rag/eval/results/`](../../scripts/rag/eval/results/README.md). The decision that came out of them is [D12](decisions.md).

### Like-for-like comparison, 24 questions, 5 repetitions each
Same corpus (v1), same retrieval (`top_k = 3`), judged by the same rule-based judge (Sal, rules version 2).

| Model | Prompt | Quality per response | False refusals | "Not covered" note on already-complete answers | Partial questions handled |
| --- | --- | --- | --- | --- | --- |
| Nova Micro | v1 | 46% | 43% | 0% | 0 of 10 |
| Nova Micro | v2 | 37% | 0% | 67% | 0 of 10 |
| Nova Micro | v3 | 39% | 6% | 63% | 5 of 10 |
| Nova Pro | v3, run 1 | 65% | 0% | 41% | 10 of 10 |
| Nova Pro | v3, run 2 | 68% | 0% | 37% | 10 of 10 |
| Nova Pro | v3, run 3 | 64% | 0% | 40% | 10 of 10 |

Retrieval hit is 90% in every run (it does not depend on the prompt or the model). Q12 to Q14 (questions the documents cannot answer) are declined correctly in 5 of 5 responses in every run.

### Run-to-run variation
- Nova Micro, prompt v1, original 20 questions, six runs: quality per response 51% to 54% (mean 52.3%), false refusals 39% to 42%, retrieval hit 93.8% on average.
- Nova Pro, prompt v3, 24 questions, three runs: quality per response 64% to 68% (mean 66%). With three runs this is an indication, not a confidence interval.

### Compound questions Q24 to Q27 on the v1 prompt
| Question | What happened with prompt v1 |
| --- | --- |
| Q24 (install on macOS and check the connection) | The answer is correct in every run, but 10 of 15 responses add a contradictory "not enough information" sentence at the end |
| Q25 (webhooks and which plans include them) | Retrieval returns three chunks from the API document and never the plans table, so the plans half cannot be answered in any run |
| Q26 (Pro support and a phone number) | Reports that the phone number is missing, but 3 of 15 add chat support, which belongs to the Business plan |
| Q27 (restore an invoice and a customer) | 13 of 15 responses refuse completely instead of answering the invoice half |

### Known limits of these numbers
- The judge compares word overlap with the expected answer and looks for the refusal and gap-note sentences. It cannot see a true fact placed next to an invented one. On Q26, Nova Pro answers with email support and a response time of 2 business days (correct) in 14 of 15 responses, and adds chat support (wrong for the Pro plan) in all 15. The judge scores them as correct. A judge that checks each claim against the retrieved chunks is the next step (see [D13](decisions.md)).
- The question set is small (24) and the documents are fictional. The numbers compare configurations with each other; they do not predict production quality.
- Q15 ("It does not work, what do I do?") is still answered with an unrelated list of fixes. There is no clarification behaviour.
