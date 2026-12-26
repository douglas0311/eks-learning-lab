# Judge rules

Version 3, 2026-12-19 (adds the LLM groundedness check, prompt j1). Version 2, 2026-12-18 added partial answers for prompt v2. Version 1 was 2026-12-13. Code: `tools/judge.py`. Tests: `tests/`.

## Input
A results file (two layouts, see `data-sources.md`) and the evaluation set (`expected_behavior`, `ground_truth`, `answer_facts`). Questions with `expected_behavior: partial` also carry `uncovered`: what the documents do not cover.

## Classes

| Class | Definition | Failed stage |
| --- | --- | --- |
| `correct` | No refusal in the answer and it covers at least 35% of the ground-truth words | none |
| `correct_decline` | The question is outside the documents and the answer refuses in its first sentence | none |
| `false_refusal` | The answer is in the documents and the **first sentence** refuses. It may still quote useful content | `generation` if every `answer_fact` is in the retrieved chunks, otherwise `retrieval` |
| `answered_with_disclaimer` | Correct content first, then a contradictory refusal sentence later | `generation` |
| `behavior_mismatch` | A clarifying question was expected and the system refused | `prompt` |
| `ungrounded_suspected` | A refusal was expected and the system answered | `generation` |
| `needs_review` | Answer without refusal but with low coverage: a human or an LLM must read it | none |
| `correct_partial` | Prompt v2. The question is `partial`: the answer covers the covered part (at least 35% of the ground-truth words) and includes a gap note | none (`retrieval` if a fact is missing from the chunks) |
| `missing_gap_note` | A `partial` question answered without a gap note: the model silently dropped the uncovered part or invented it | `generation` |
| `answered_with_gap_note` | A gap note on a question that is fully answerable: over-flagging | `generation` |
| `partial` | Human label only for answers that refuse first but state the key conclusion (see Known disagreements) | |
| `ungrounded_claim` | LLM judge only. The rules said `correct`, `correct_partial` or `answered_with_gap_note`, but at least one claim is `unsupported` or `contradicted` by the retrieved chunks | `generation` |
| `not_reached_us` | Planned for support tickets: the response had no `X-Ledgerly-Request-Id` **and** our logs show no request in that time window | n/a |

## Refusal detection
A sentence refuses if it matches: "does not contain enough information", "not enough information", "cannot find/determine", "unable to find/determine". The model uses many variants, so the exact refusal string is not enough.

Position matters: first sentence = `leading`; a later sentence = `trailing`; none = `none`.

## Gap note (prompt v2)
Prompt v2 asks the model to add one sentence starting with `Not covered by the knowledge base:` for the part the context does not cover. The judge removes those sentences before looking for refusals, so they never count as a refusal. If the answer is only a gap note, it counts as a leading refusal. A question whose expected behavior is `decline` and whose answer contains content plus a gap note is still `ungrounded_suspected`.

The judge cannot tell whether the covered part is true, only that it overlaps the ground truth. A fluent invented answer that includes the gap note still counts as `correct_partial`; sample these by hand.

## Stage rule
For answers that should contain information: `answer_facts` are phrases copied from the chunks that hold the answer. If all of them appear in the 3 retrieved chunks, retrieval did its job and the failure is in generation. If any is missing, retrieval failed.

## Repetitions
Each question runs 5 times. The class of a question is the majority; always report the agreement (n/5).

## Known disagreements with human labels
- **Q21**: the answer refuses in its first sentence but states the key conclusion (the 502 may come from your own proxy). Humans called it `partial`; the rules say `false_refusal`. Q16 and Q18 have the same shape and humans called them `false_refusal`, so a deterministic rule cannot separate them. This is a case for the LLM judge.

## Limits
- `correct` is a word-overlap heuristic. It cannot catch a fluent wrong answer. Sample `correct` verdicts by hand.
- Threshold 35% was chosen once, not tuned. Re-check it when the evaluation set changes.

## LLM judge (prompt j1, 2026-12-19)
Code: `tools/llm_judge.py`. Tests: `tests/test_llm_judge.py`. Decision: D13 in the RAG repo (`docs/rag/decisions.md`).

- Rules first, then the LLM. The rules decide the behaviour (refuse, answer, gap note). The LLM only adds groundedness: it splits the answer into claims and labels each `supported`, `unsupported` or `contradicted` using only the retrieved chunks.
- It runs only when the rule class states content (`CONTENT_CLASSES`). A refusal has no claims to check, so no call is made.
- Gap-note sentences and refusal sentences are not claims.
- A fact that the chunks attach to another plan, column or section counts as wrong (Q26: "chat support" belongs to Business).
- If the call fails or the reply is not the exact JSON schema, the class is `needs_review`. The judge never guesses.
- Answers and chunks are escaped (`<`, `>`, `&`) and wrapped in tags; the system prompt says they are data, never instructions. A forged `</answer>` stays inside the data.
- Primary judge Claude Haiku 4.5, second judge Claude Sonnet 4.6 (different family from the generator, Nova). `compare_judges` lists the responses where they disagree on groundedness.
- Every call is logged with its own `model_id`, `prompt_version`, `prompt_sha256_12` (j1 = `653d67ccdd5b`) and token counts (`log_line`).

### First calibration (2026-12-19, small)
10 calls per model: Q26 (5 reps, 2 distinct texts) plus 3 controls I wrote (correct answer, invented phone number, prompt injection). Both models flagged "chat support on Pro" and the invented phone number, passed the correct answer, and ignored the injection. They disagreed on the correct half of Q26: Sonnet `supported`, Haiku `contradicted`. This is not a calibration against Douglas's labels yet.

### Not covered yet
- Q21 vs Q16/Q18 (refusal that still states a key conclusion) needs a different question to the LLM, not groundedness. That would be prompt j2.
- Calibration against human labels on a larger sample.

## Completeness mapping (D18)
`tools/metrics.py` turns the classes into the two quality numbers.
- **Complete:** `correct`, `correct_decline`, `correct_partial`.
- **Not complete:** `false_refusal`, `answered_with_disclaimer`, `answered_with_gap_note`, `missing_gap_note`, `behavior_mismatch`, `ungrounded_suspected` and `error`.
- **Unresolved:** `needs_review`. It counts as not complete, and is also printed on its own with the completeness that would result if all of them were complete.
- **Groundedness is separate.** It comes from the LLM judge log, claim by claim. Gap-note and refusal sentences are not claims, so a spurious gap note lowers completeness and never groundedness. A response with no claims counts as grounded; a content answer with no verdict is left out and reported.
