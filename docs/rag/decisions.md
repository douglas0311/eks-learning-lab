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
