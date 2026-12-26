# Decision log

Each entry records what was decided, why, and what was left out. Status is `Accepted`, `Proposed` or `Parked`.

## D1. Markdown and PDF ingestion, heading-based chunks
- **Status:** Accepted
- **Decision:** Support `.pdf` and `.md`. PDFs use a fixed 800/200 character window. Markdown is split by `##` heading; each chunk is prefixed `Title > Heading`; long sections are split on paragraph boundaries at 1000 characters.
- **Why:** Small, self-describing chunks are cheaper to send to the model and easier to diagnose. 1000 characters also keeps the metadata under the 2 KB filterable-metadata limit of classic S3 Vectors indexes (the chunk text is stored as metadata).
- **Cost of the choice:** Neighbouring sections can look alike. Error codes 502, 503 and 504 produce near-identical chunks and act as distractors for each other.

## D2. TRACE logging in the query Lambda
- **Status:** Accepted
- **Decision:** Every request emits one `TRACE` JSON line: `request_id`, timestamp, hashed question and user, stage, outcome, per-stage timings, retrieved chunks, and whether the model declined. With `LOG_TRACE=true` it also logs the question, chunk text and answer (lab data only).
- **Why:** The agent needs evidence. Each troubleshooting need maps to a field (see [agent-design.md](agent-design.md)). Hashing keeps user and question identifiable across requests without storing them.

## D3. Corpus isolation by key prefix
- **Status:** Accepted
- **Decision:** The query Lambda applies an S3 Vectors `$startsWith` pre-filter on `source_key`. Default prefix `labs/ledgerly/` (Terraform `default_source_prefix`); a request may override it with `source_prefix` (empty string = whole index).
- **Why:** The index also holds vectors from older documents. Filtering on `labs/` alone was not enough because the old PDFs live under the same prefix. Deleting an S3 object does not delete its vectors (the ingestor only reacts to object creation), so stale vectors stay until a destroy or an explicit delete.
- **Also:** Success responses now include `request_id`, so a result can be traced to its log line.

## D4. Leave the Q16 prompt unfixed as the baseline
- **Status:** Accepted
- **Decision:** The grounded system prompt is not edited until the agent has diagnosed Q16. Then the fix is applied and the evaluation is re-run to measure before and after.
- **Why:** A fix without a baseline cannot be shown to work.

## D5. Repeat every question five times
- **Status:** Accepted
- **Decision:** `run_eval.py` asks each question N times (default 5) and stores every response.
- **Why:** Even at temperature 0 the model is not fully deterministic. One run per question can hide a failure rate: in the baseline, Q01 failed once in five.

## D6. Destroy after every session
- **Status:** Accepted
- **Decision:** The lab is destroyed when work stops. The destroy keeps source documents and state, and empties the vector bucket (`force_destroy = true`).
- **Consequence:** Documents must be re-uploaded after the next deploy to trigger ingestion.

## D7. The agent runs on the local machine first
- **Status:** Accepted
- **Decision:** A Python CLI, with a simple local GUI to try it. Running it as a Lambda is the more elegant end state and comes later.
- **Why:** Fastest to iterate, no extra infrastructure, nothing to pay for while it is idle.

## D8. Judge: rules first, an LLM only for doubtful cases
- **Status:** Accepted
- **Decision:** Deterministic rules classify what they can; an LLM judge handles answers the rules cannot decide, such as a correct answer followed by a contradictory disclaimer.
- **Why:** Rules are free, repeatable and explainable. See the open problem at chunk level in [agent-design.md](agent-design.md).
- **Principle:** the agent must reach the evidence by itself (chunk text, variant questions, logs). If a person has to open the logs and resolve each case, the person is the agent. The agent diagnoses and recommends; a person approves and applies any fix.

## D9. Two corpus versions, uploaded in stages
- **Status:** Accepted
- **Decision:** The corpus has a `v1` (documents 01 to 06) and a `v2` (adds document 07, errors behind a customer's own proxy or gateway). Each question in `eval-set.json` carries a `corpus` field. The baseline runs on v1; v2 is uploaded afterwards.
- **Why:** In the first baseline every refusal was a generation failure and retrieval never failed, so the agent's retrieval branch had nothing to diagnose. Document 07 and the new questions (vocabulary gap, answer spread over several chunks, typos, near-duplicate chunks) are designed to stress retrieval. Document 07 also changes the retrieval competition for Q16 and Q17, so uploading it later keeps the v1 baseline comparable.
- **Open:** whether the new questions actually fail retrieval is unknown until they run. They are hypotheses.

## D10. Chunk-level facts in the evaluation set
- **Status:** Accepted
- **Decision:** Every question has `answer_facts`: phrases that the chunks holding the answer must contain. Retrieval is judged correct when each fact appears in at least one retrieved chunk. All facts were checked against the chunker output.
- **Why:** It turns the chunk-level check into a plain substring test.

## D11. OpenSearch comparison pipeline and branded UI
- **Status:** Parked
- **Decision:** Do not design or cost the OpenSearch pipeline yet. The UI should later match the style (font, colours) of the author's small business.
- **Why:** Keep discipline: finish measuring the current pipeline first.

## D12. Generation model: Nova Pro with prompt v3
- **Status:** Accepted (supersedes Nova Micro as the generation model)
- **Context:** With Nova Micro and prompt v1, 41% of answerable questions were falsely refused even though retrieval had found the right chunks (6 runs, 20 questions, 5 repetitions each). Retrieval was stable across runs; generation was not, even at temperature 0. We changed one thing at a time.
- **What we tried, in order (24 questions, 5 repetitions, same corpus, same retrieval). On the original 20 questions alone, the v1 baseline averaged about 52% quality and 41% false refusals over six runs:**

| Step | Model | Prompt | Quality per response | False refusals | Gap note on already-complete answers |
| --- | --- | --- | --- | --- | --- |
| Baseline | Nova Micro | v1 | 46% | 43% | none (feature did not exist) |
| Prompt fix | Nova Micro | v2a (fixed phrase `Not covered by the knowledge base:`) | 37% | 0% | 67% |
| Prompt fix, scoped | Nova Micro | v3 (note only for what the question asked) | 39% | 6% | 63% |
| Model change | **Nova Pro** | **v3** | **64%, 65%, 68%** (3 runs) | **0%** | **37% to 41%** |

- **Decision:** Generate with `us.amazon.nova-pro-v1:0` and prompt v3 (`prompt_sha256_12` `7766f9c83dcb`). The model is a Terraform variable limited to the verified Nova profiles (Micro, Lite, Pro), and the IAM policy lists the exact destination models for each profile.
- **Why:** The prompt-only path reached its limit on Nova Micro. v2a removed the false refusals but made the model append a "not covered" note to almost every answer, and tightening the rule (v3) barely changed that. Changing only the model, with the prompt untouched, gave +26 points of quality and cut the over-flagging. The three Nova Pro runs spread over 4 points (64 to 68), narrow enough to start thinking about a CI threshold.
- **Cost of the choice:** Nova Pro is roughly 23 times more expensive per token than Nova Micro (list prices checked on 2026-12-18 from third-party sources, to be confirmed on the AWS pricing page). One 120-response run costs about $0.07, so the lab budget does not change.
- **Raw data:** [`scripts/rag/eval/results/`](../../scripts/rag/eval/results/README.md); the analysis is in [eval-baseline.md](eval-baseline.md).
- **Not solved by this decision:**
  - Q26 (Pro-plan support): the model mixes the Business column into the Pro answer in 15 of 15 responses (it adds chat support, which Pro does not have). The rule-based judge scores these as correct because the expected fact is present. Only a judge that checks each claim against the chunks can see it (see D13).
  - Residual gap notes (37% to 41%), mostly on Q05, Q06, Q16, Q18 and Q19.
  - Q15 ("It does not work, what do I do?"): the answer is a dump of unrelated fixes instead of a clarifying question. A clarification rule is still to be written.
- **Method note:** Q24 to Q27 are compound questions added for this experiment (two fully answerable, two partly answerable). Q25 fails retrieval whatever the model (the plans table is never in the top 3), so `top_k` or query decomposition is the next retrieval experiment.

## D13. Judge model: Claude Haiku (with a second Claude judge), and one model per role
- **Status:** Accepted, with a condition (see "Access")
- **Context:** The rule-based judge measures word overlap with the expected answer. It misses a true fact placed next to an invented one (D12, Q26), and it cannot tell whether every claim in an answer is supported by the retrieved chunks. D8 already reserves an LLM for the cases the rules cannot decide.
- **Decision:**
  1. The rules stay as the first filter (free, repeatable, explainable). A Claude model judges only what the rules cannot decide, and checks groundedness claim by claim against the retrieved chunks.
  2. **Primary judge:** Claude Haiku. **Second judge:** Claude Sonnet, used to measure disagreement with the primary judge and with the human labels.
  3. The judge never belongs to the same model family as the generator.
- **One model per role.** This project already runs more than one model, and each has a different job:

| Role | Model | What it does | Where it is billed |
| --- | --- | --- | --- |
| System under test (the RAG) | Amazon Nova Pro | Generates the answers that are measured | AWS Bedrock |
| Judge | Claude Haiku (primary), Claude Sonnet (second opinion) | Decides whether an answer is correct and grounded | AWS Bedrock |
| Orchestrator and analyst | Claude, in the working conversation | Runs experiments, reads results, proposes changes; a person approves | Outside the lab account |

- **Why Claude Haiku:** (a) a judge from another family than the generator avoids a model grading its own style, a known risk with LLM-as-judge setups; (b) it is cheap, so the judge can run on every response of every run; (c) the team already knows Claude's behaviour; (d) a second, stronger Claude judge lets us measure judge reliability instead of assuming it.
- **Alternatives considered:**
  - Nova Pro as judge: same model as the generator, so a self-preference risk and nothing to learn about independence.
  - Nova Premier: same family as the generator and the most expensive Nova option.
  - A single judge: nothing to compare against, so its errors would be invisible.
  - Claude Opus: no clear benefit for this task over Sonnet, and more expensive. Not tested.
- **Access (verified 2026-12-18 with a minimal request on this account, region us-east-1):** the newest models are listed as active inference profiles but are not available to this account (Claude Haiku 5.5, Sonnet 5, Sonnet 5.5, Opus 4.7, 4.8 and 5 returned `AccessDeniedException`). Available: **Claude Haiku 4.5** (`us.anthropic.claude-haiku-4-5-20251001-v1:0`), **Claude Sonnet 4.6** (`us.anthropic.claude-sonnet-4-6`), Opus 4.5 and 4.6. So the judges start on Haiku 4.5 and Sonnet 4.6. Moving to the 5.5 generation becomes a model-version change, and judge results from different versions must not be compared without re-calibrating. **Correction (2026-12-19):** the Claude calls actually failed on this account with "Model use case details have not been submitted" until the one-time Anthropic use-case form was filed in the Bedrock console (it is per account, and in the legacy console UI it appears as a modal). After it was filed on 2026-12-19, Haiku 4.5 and Sonnet 4.6 worked. The "verified 2026-12-18" statement above was wrong.
- **Estimated cost** (assumes about 1,500 input and 200 output tokens per judgement; list prices from third-party sources, not yet checked on the AWS page): Haiku 4.5 about $0.30 per 120 judgements; Sonnet 4.6 about $0.90. A full session stays under a few dollars.
- **Conditions before trusting the judge:**
  1. Calibrate against the human labels already made (agreement and each disagreement read by hand).
  2. Compare Haiku against Sonnet and review where they differ.
  3. Run it on Q26: the judge must flag "chat support on the Pro plan" as unsupported by the chunks.
- **Operating requirements (the multi-model part):** every judge call is logged with its own `model_id`, judge prompt version and hash, input and output tokens, so that cost per role and judge drift can be audited. A change in the judge model or prompt is a new version, not an edit.
- **Open:** how often to re-run the calibration; whether a disagreement between judges should block a CI gate or only raise a review item.

- **Status of the conditions (2026-12-25):**
  1. Calibration against human labels: partial. The LLM judge was run on three Nova Pro runs and agreed with the rule judge everywhere except Q26. Calibration against the six labelled questions (Q05, Q08, Q16, Q17, Q18, Q21) with the LLM judge is still to do.
  2. Haiku against Sonnet: done on run 1 (105 responses judged by both): 0 disagreements. Both are Claude, so a shared blind spot is still possible.
  3. Q26: done. The judge flags "chat support with a response time of 4 hours" as contradicted (it belongs to the Business column) in 15 of 15 responses.

## D14. Quality is reported as two metrics: groundedness and completeness
- **Status:** Accepted (2026-12-25). Targets are proposals until v4 data exists.
- **Context:** The single "quality" number mixed two different failures. The LLM judge (D13) showed that Nova Pro invents or misattributes a fact in only one question (Q26), while the larger gap to the 90% target comes from correct answers carrying a spurious "Not covered by the knowledge base:" note, from Q15 (no clarifying question) and from Q25 (retrieval).
- **Decision:**
  1. **Groundedness** (no unsupported or contradicted claim, judged claim by claim) and **completeness** (answers what was asked, no false refusal, no spurious gap note) are reported separately. Groundedness has the higher weight and the stricter target (proposed 98%); completeness keeps 90%.
  2. The rule-based judge keeps measuring completeness. The LLM judge measures groundedness and only runs on answers that have content.
  3. `tools/metrics.py` will report both numbers; until then they are derived from the judge class counts. (Done: see D18.)
- **Why:** An invented fact misleads the user; an unneeded note only confuses. Separate numbers show which one fails and let each be fixed and gated on its own. A single combined number would also hide a regression in one behind an improvement in the other.
- **First numbers (Nova Pro, prompt v3, 3 runs):** groundedness 95.8% in all three runs (only Q26 fails); completeness 65%, 68%, 64%. Details in [slos.md](observability/slos.md).
- **Evidence that the LLM judge works:**
  - **Real runs:** 315 judge calls on three runs, 0 invalid replies. Haiku and Sonnet disagreed on 0 of 105 responses (run 1).
  - **Tampered answers:** 11 answers built from real ones (`tests/adversarial/` in Sal): 9 had one fact changed (a number, a menu, a file name, an invented command, an invented integration, a value from another plan), 2 were left untouched as controls. The judge flagged all 9 (as `contradicted` or `unsupported`, matching the type of change), including the plan-attribution case (Business rate limit written under Pro), and did not flag either control.
  - **The rule judge cannot do this:** it classified all 9 tampered answers as correct, because the expected words are still there.
- **Limits of the evidence:** nine cases is a smoke test, not a detection rate. The changes were visible (a number, a menu); a paraphrase that changes the meaning without touching a figure is untested. Both judges are Claude. The test must be extended before groundedness is used as a CI gate.
- **Open:**
  - Whether a correct answer with a spurious gap note should count against groundedness (current answer: no, only against completeness).
  - Exact class mapping for completeness (how `correct_partial` on compound questions counts).
  - A judge from another family, and subtler tampered cases (j2).
  - CI thresholds: groundedness run-to-run spread is 0 in three runs, which is not enough runs to set a gate.

## D15. Prompt v4: examples and an ask-count rule for gap notes
- **Status:** Accepted (2026-12-25). Prompt hash `e9e7f45a6eb4`.
- **Context:** With prompt v3 and Nova Pro, 33 to 37 of 120 responses per run were correct answers followed by a "Not covered by the knowledge base:" note about something the question did not ask (Q05, Q06, Q16, Q18, Q19, and part of Q02, Q11, Q20). The v3 rule ("never add that sentence for a topic the question did not ask about") was already written, so a stronger rule alone was unlikely to help.
- **Decision (options A and B together, one prompt change):**
  1. **Stop rule:** if the context fully answers the question, give the answer and stop. No note, no suggestion to look elsewhere, no remark about what else the knowledge base might contain.
  2. **Ask-count rule:** before answering, identify the separate things the question asks for (without writing that list). Add the note only when one of those things is not answered by the context, and name only that thing.
  3. **Three invented examples** from a made-up product, not from the evaluation set (two where nothing is added after a complete answer, one where a two-part question gets a note for the missing part). Using evaluation questions as examples would have measured memorisation.
- **Alternative left for later (option C):** return the answer as structured output and let the code build the note, so the model no longer decides. It costs a code change, more tokens and a citation re-check, so it is only worth it if v4 had failed.
- **Success criteria, fixed before running:** completeness at least +8 points over v3 (about 72% or more on average of three runs); groundedness not below the v3 figure; 0% false refusals on answerable questions; Q26 and Q27 keep their note; no internal list leaked into answers.
- **Result (three runs, Nova Pro, corpus v1, 24 questions x 5):**

| | v3 | v4 |
| --- | --- | --- |
| Completeness (original evaluation set) | 65%, 68%, 64% (mean 65.8%) | 81%, 81%, 83% (mean 81.7%) |
| Completeness (Q06 revised, see below) | 65%, 68%, 66% (mean 66.4%) | 85%, 85%, 88% (mean 85.8%) |
| Groundedness | 95.8% in all three | 100% in all three |
| Spurious gap notes | 37, 33, 36 | 13, 13, 10 |

  All five criteria were met on the original evaluation set. Completeness gained about 16 points, twice the minimum (about 19 points after the Q06 revision).
- **Not expected:** Q26 stopped mixing in the Business plan's chat support (0 of 15 responses mention chat, against 15 of 15 with v3). v4 was not designed for it. A likely cause is the stop rule and the example that says not to mention other plans, but this was not isolated, so treat it as an observation.
- **Still failing, same in all three runs:**
  - Q19: the answer does not say the Free plan has no API; it adds a note about the Free plan limit. The chunks that state it (`05-plan-limits.md` chunk 0 and `04-api-integration-faq.md` chunk 1) are not in the top 3, so this is also retrieval.
  - Q25: the plans table (`05-plan-limits.md`, chunk 0) is not in the top 3 chunks; the three retrieved chunks are all from `04-api-integration-faq.md`. Retrieval.
  - Q06 (resolved as an evaluation-set problem, 2026-12-25): the answer says only "permission problems are reported as 403, never as a 5XX". The chunk with the steps (`03-error-codes.md`, chunk 9) is in the top 3, so it is not retrieval; v4 answers the question as asked (is it permissions?). The evaluation set expected the next steps too (request ID, status page, retry, contact Support). **Decision (Douglas): the answer is correct as given.** The ground truth and expected facts of Q06 were revised (a `note` field in the evaluation set records why) and both v3 and v4 were re-scored with the revised set. This was decided after seeing the results, so it is recorded here: it moves the v4 completeness mean from 81.7% to 85.8% and the v3 mean from 65.8% to 66.4%, and the original figures are kept in the table above.
  - Q15: the answer is now only a "not covered" note instead of a dump of fixes. Both versions fail; neither asks what is not working. A clarification rule is still to be written.
  - Q18: gap note in 3 of 5 responses in two runs, none in the third.
- **Method and evidence that v4 was running:** the lab was deployed from `main` with the v4 code, the corpus v1 was uploaded, and `run_eval.py --corpus v1` was run three times in a row. The Lambda logs showed 363 requests with `prompt_version` v4 and `prompt_sha256_12` `e9e7f45a6eb4`. The LLM judge (Haiku, prompt j1) ran 111 calls with 0 invalid replies, at about $0.2. The lab was destroyed afterwards and checked in all regions. Raw data: [`scripts/rag/eval/results/`](../../scripts/rag/eval/results/README.md).
- **Limits:** three runs of one change, so the size of the gain is reliable but the cause of each effect is not isolated. The groundedness figure depends on a judge validated on simple tampered answers (D14). The invented examples may need rewriting if the corpus changes domain.
- **Next, one change at a time:**
  1. More retrieved chunks (`top_k`): Q25 and Q19 both need `05-plan-limits.md` chunk 0, which the top 3 misses. Design and pre-registered criteria in [experiments/top-k.md](experiments/top-k.md).
  2. A clarification rule for Q15 (prompt v5).

## D16. More retrieved chunks (`top_k` = 7): not adopted
- **Status:** Rejected (2026-12-25). The default stays `top_k` = 3. Design, amendment and criteria: [experiments/top-k.md](experiments/top-k.md), written and merged before any scored run.
- **Context:** After D15, the two questions that still fail for retrieval reasons are Q25 and Q19: the chunk they need (`05-plan-limits.md` chunk 0, the plans table) is not in the top 3. Everything else already has its expected facts in the top 3.
- **Decision:** Keep `top_k` = 3. K = 7 fixed one question and broke another, and the hard rule in the criteria says a false-refusal regression is not paid for by a completeness gain.
- **Step 0 (diagnostic, `top_k` = 10, 1 repetition):** the plans table is at rank 6 for Q25 and rank 7 for Q19; the FAQ sentence "the Free plan has no API access" is not in the top 10 for Q19. The literal rule ("stop if either needs more than 10") was corrected by an amendment before the scored runs (the Q19 facts are two wordings of the same information); K = 7 was the smallest of 5, 7 and 10 that covers both.
- **Result (three runs, Nova Pro, prompt v4, corpus v1, `top_k` = 7, revised evaluation set):**

| Criterion (fixed before running) | Result | Met |
| --- | --- | --- |
| 1. Completeness at least 89.8% | 86.7%, 88.3%, 87.5% (mean 87.5%) with the rule judge; 90.8% if the Q25 `needs_review` answers are counted as correct (see below) | No with the rules, yes after the human label |
| 2. Q25 and Q19 each complete in at least 12 of 15 | Q25: 14 of 15 after the human label (12 `needs_review`, 2 correct, 1 gap note); **Q19: 0 of 15** | **No** |
| 3. Groundedness at least 98% per run, Q26 clean | 99.2%, 99.2%, 100%; Q26 had no unsupported claim | Yes |
| 4. 0 false refusals on answerable questions, Q12 to Q14 declined | Q12 to Q14: 15 of 15 per run. **Q19: 12 false refusals (4 per run)** | **No (hard rule)** |
| 5. Other questions lose no more than 2 points | The 22 questions that are not Q19 or Q25: 94.8% against 93.6% with `top_k` = 3 | Yes |
| 6. p95 under 5 s (reported) | p50 0.76 s, p95 1.39 s, max 2.0 s at `top_k` = 7; mean input tokens 1,137 per request (1,403 at `top_k` = 10) | Yes |

- **What happened:**
  - **Q25 is fixed.** With the plans table in the context it answers "Ledgerly supports webhooks [1]. The Pro and Business plans include webhooks [6]." in every repetition. The rule judge marks it `needs_review` because the ground truth is much longer than what the question asks (it also explains how to register a webhook). Human label (Douglas, 2026-12-25): the answer is correct and complete for the question asked. The evaluation set was not changed; the label is recorded here and in the figures above.
  - **Q19 got worse.** With 3 chunks it gave the 429 steps plus a gap note; with 7 chunks, 12 of the 15 responses (4 of 5 in every run) were the full refusal "The knowledge base does not contain enough information", although the chunk with the 429 steps and the table row `API access | No` were in the context. Two responses (one in each of two runs) also said the Free plan has an API rate limit, which the judge flagged as contradicted. More context did not give the model more certainty on a question with a false premise; it gave it more conflicting material.
  - **Unplanned:** Q18 was complete in 15 of 15 responses (with `top_k` = 3 and prompt v4 it had a gap note in 3 of 5 in two runs). Not isolated; an observation.
- **Lesson:** Retrieval fixed what was a retrieval problem (Q25) and exposed a generation problem that retrieval had hidden (Q19, false premise). The hard rule worked as intended: without it, the +2 to +5 points of completeness (depending on the human label) would have been read as a win while a question went from a note to a full refusal.
- **Limits:** three runs of one parameter change. The human label on Q25 and the earlier one on Q06 show the rule judge's word-overlap coverage penalising correct short answers; this is the reason to build a completeness judge with a model (not done here; it needs its own validation). The criteria text says "the other 18 questions"; the correct count is 22 (24 minus Q19 and Q25).
- **Next, one change at a time:**
  1. A completeness judge with a model for the `needs_review` cases, validated with human labels (Q06 and Q25 already have one) and with answers altered on purpose, and prompt-versioned like j1.
  2. Q19 as a generation problem: how to answer a question with a false premise whose key fact is a negative ("the Free plan has no API"). It needs the table row in the context, so any prompt change must be tested together with the retrieval it depends on.
  3. Q15 (clarification rule, prompt v5).
  4. Retrieval alternatives only if still needed: re-ranking or query rewriting, since the needed chunk is at rank 6 or 7, not far from the top.

## D17. The destroy removes the source bucket too (`destroy-all`)
- **Status:** Accepted (2026-12-25), proposed by Douglas.
- **Context:** The lab is destroyed after every session, but the source bucket lived in its own stack (`infra/rag-data`) and survived `destroy` on purpose, "to preserve source documents". The runbook uploads corpus v1 from the repo in every session anyway, so keeping the bucket saved nothing, left a resource alive, and the versioning kept adding a version for each upload (19 objects, 72 versions on 2026-12-25).
- **Decision:** Add `force_destroy` to the `knowledge_base` module (default false, set to true only in `infra/rag-data`) and a new `destroy-all` action in the RAG Lab workflow. `destroy` keeps its old behavior. `destroy-all` destroys the runtime first (it owns the bucket notification), then the source bucket, and checks that the state is empty and the bucket is gone.
- **Why it applies the configuration before destroying:** `force_destroy` is stored in the state. A bucket created before this change has no `true` there, so a plain destroy of a non-empty versioned bucket would fail. The apply stores it first.
- **Risk:** deleting every version is permanent. It is acceptable because the corpus lives in the repo (`scripts/rag/eval/corpus/`). The Terraform state bucket is not touched.
- **Addendum (2026-12-25), the first `destroy-all` failed with a 403.** The CI role had no permission to list or delete object versions (`s3:ListBucketVersions`, `s3:GetObjectVersion`, `s3:DeleteObjectVersion`). The runtime was destroyed, but the bucket stack stopped halfway: Terraform had already removed versioning, the public access block and the encryption settings from the state, and the bucket stayed alive with its versions (79 versions and 5 delete markers). A plain `plan` did not catch it, because `plan` never calls `ListObjectVersions`.
- **Fix:** two statements limited to the source bucket in `iam/rag-actions-additions.json`, one new case in `scripts/rag/check-permissions.py`, and a preflight step in the workflow that calls `list-object-versions` before anything is destroyed. The re-run of `destroy-all` finished clean: bucket gone, state empty.
- **Limit of the preflight:** it proves that listing works, not that deleting works. If the delete permission is ever removed, the failure would still appear in the middle of the run.
- **Lesson:** a destructive action must be tested with the same API calls it will use, and its permissions checked before the first real run. The action is safe to repeat, so the half-finished state was recovered by running it again.

## D18. `metrics.py` reports completeness and groundedness; the completeness judge with a model (c1) is postponed
- **Status:** Accepted (2026-12-26). The trigger for building c1 is a proposal.
- **Context:** D14 split quality into groundedness and completeness, but `tools/metrics.py` still printed one "quality" number and the two figures were derived by hand from class counts. D14 left two questions open (how `correct_partial` counts; whether a spurious gap note counts against groundedness), and D16 proposed a completeness judge with a model for the `needs_review` cases.
- **Decision:**
  1. `metrics.py` reports both numbers. **Completeness** is the share of responses in `correct`, `correct_decline` and `correct_partial` (the same definition as the old "quality", so history stays comparable). **Groundedness** is the share of responses with no unsupported or contradicted claim, read from the LLM judge log (`--llm-log`) and matched by request id. A response that makes no claims (a refusal) counts as grounded. A content answer with no judge verdict is left out and a warning is printed; it is never counted as grounded.
  2. `needs_review` counts as incomplete and is also shown on its own, with the completeness that would result if all of them were complete (the upper bound).
  3. The two open questions of D14 are closed: `correct_partial` counts as complete, and gap-note and refusal sentences are not claims (see `agents/sal/context/judge-rules.md`), so a spurious gap note counts against completeness only.
  4. c1 is postponed (below).
- **Check:** the tool reproduces the numbers already published, from the real results and judge logs.

| Runs | Completeness | Groundedness |
| --- | --- | --- |
| v3, prompt v3 (D14) | 65.0%, 68.3%, 65.8% | 95.8%, 95.8%, 95.8% |
| v4, prompt v4 (D15) | 85.0%, 85.0%, 87.5% | 100%, 100%, 100% |
| `top_k` = 7 (D16) | 86.7%, 88.3%, 87.5% | 99.2%, 99.2%, 100% |

- **Why c1 is postponed:** `needs_review` is the only class it would judge, and there are few of them: 0 in the three v4 runs with the current evaluation set, 12 in the `top_k` = 7 runs (all Q25, which already has a human label) and 15 in the v3 runs (all Q15, a question that expects a clarifying question). The upper bound shows the most c1 could change: 0 points on v4 and at most 4.2 points on any single run of the other two. Validating it (30 or more altered answers plus human labels, as D16 describes) costs more than the answers it would judge.
- **What this does not say:** Q06 also had 5 `needs_review` per run in v4 until the evaluation-set revision of D15. That revision is documented as made after seeing the results, and it is the reason today's v4 count is 0. A judge with a model would have settled Q06 without touching the evaluation set. This is the argument for building c1 later, not for forgetting it.
- **Trigger (proposed):** build c1 the next time an experiment produces `needs_review` answers that need a human label that does not exist yet (so far Q06 and Q25), or when prompt v5 with the clarification rule lands, because a clarifying question is something the word-overlap rules cannot classify. Its criteria are written down before it runs, as in D16.
- **Limits:** groundedness needs a judge log, and a log needs AWS and Bedrock, so this number cannot gate CI yet. The limits of D14 still apply: both judges are Claude, the generator is Nova Pro, and the tampered-answer test is a smoke test.

## D19. Live SLIs from API Gateway and the TRACE line; burn-rate alarms without notifications
- **Status:** Accepted (2026-12-26). The alarms are written and not yet tested in a deployed lab.
- **Context:** the SLOs of `slos.md` needed measured SLIs. Availability and latency are defined as what the user sees, quality is measured offline by Sal.
- **Decision:**
  1. **Availability and latency come from API Gateway metrics** (`Count`, `5XXError`, `Latency`), because they are the user-visible numbers. The Lambda `total_ms` stays as a diagnostic.
  2. **Outcome counts come from five metric filters on the TRACE line** (completed, declined, skipped, truncated, error). A metric filter can only count lines here: the Lambda log line has a text prefix before the JSON, so it cannot read a number from it. Its pattern was checked with `TestMetricFilter` on sample lines before the first deploy.
  3. **Tokens and time per stage come from Logs Insights widgets** that parse the TRACE line. No change to the handler. EMF (metrics written by the Lambda itself) is kept as the next option if this proves too limited.
  4. **Two alarms:** a fast-burn alarm on availability (5XX rate above 14.4% over one hour, ignored below 20 requests, since one error in a handful of requests would otherwise look like a disaster) and a p95 latency alarm (above 5000 ms for three 5-minute periods). A slow-burn alarm is left out on purpose: the lab is destroyed after each session, so it could never be shown to work. **They have no notification action** (no SNS topic yet); their state shows on the dashboard.
  5. **Cost is not on the dashboard** until the model price is verified from a source.
- **Check (2026-12-26):** the first deploy failed with `AccessDenied` on `PutMetricFilter` and `PutDashboard`, because the CI role policy (installed by hand from `iam/rag-actions-additions.json`) did not include them. After the policy was updated the deploy worked, and the numbers on the dashboard matched an independent query: 49 API requests (48 from the script plus the smoke test), 169 TRACE lines (120 from the evaluation set plus 49), 0 errors.
- **Limits:** with 49 requests the percentages say that the pipeline works, not that the SLO holds. The dashboard and the alarms exist only while the lab is deployed. Quality stays offline.
- **Lesson:** a new kind of Terraform resource needs its permissions in the CI role before the first deploy. `scripts/rag/check-permissions.py` simulates a fixed list of actions, and the list had no metric filters, dashboards or alarms, so nothing warned before the deploy. Cases for them were added.

