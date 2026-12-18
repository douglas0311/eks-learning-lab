# Lessons learned: week 1, observability and first measurements

Written 2026-12-18. This is a debrief of the first phase of the [roadmap](roadmap.md): what we built, what we measured, what we got wrong on the way, and what we decided.

## What we did

- Wrote the SLOs and the logging design ([slos.md](observability/slos.md), [logging-design.md](observability/logging-design.md)).
- Added to the TRACE line: `input_tokens`, `output_tokens`, `prompt_version`, `prompt_sha256_12` and `stage_status`. A test pins each prompt version to its hash, so editing the prompt without bumping the version fails the tests.
- Built `sal metrics`, a reproducible table of quality, false refusals, retrieval hit, errors and unstable questions for any results file.
- Deployed the lab, checked the new fields in real logs, ran the v1 evaluation six times, and destroyed the lab.

## What we measured

Six runs of corpus v1 (20 questions, 5 repetitions each), same system and same code:

| Metric | Min | Mean | Max | Std dev |
| --- | --- | --- | --- | --- |
| Quality per response | 51% | 52.3% | 54% | 1.5 |
| Quality per question (majority) | 50% | 51.7% | 60% | 4.1 |
| False refusals on answerable questions | 39% | 41.2% | 42% | 1.4 |
| Retrieval hit | 94% | 93.8% | 94% | 0.0 |

Real usage from one run of 100 queries: about 467 input tokens and 51 output tokens per query on average. The Lambda alone took a median of 663 ms and a 95th percentile of 877 ms. User-perceived latency (API Gateway) is not measured yet.

## Lessons

### 1. Retrieval is deterministic; generation is not

- **Retrieval:** for all 20 questions the same chunks came back in the same order in all 30 responses (6 runs, 5 repetitions).
- **Generation:** with temperature 0 and identical chunks, 13 of 20 questions produced more than one answer text. Only 4 questions (Q01, Q04, Q08, Q17) changed class. The other 16 never did.
- **We first got this backwards.** The failure and the variation both live in generation. The problem is not "caused" by determinism.
- **Consequence:** compare classes, never answer text. Measure rates over repetitions, not single answers.

### 2. The deterministic retrieval is expected here, and it is a limitation to state, not a finding

The corpus is seven documents and one question at a time. With so few documents there is almost no competition between similar chunks. We would not assume the same in a corpus of thousands of documents, or after index changes, without measuring again. Mention it with that context.

### 3. The main failure is false refusals, not retrieval

About 41% of answers to answerable questions refuse even though the right chunks were retrieved. Retrieval returned the needed facts about 94% of the time. The one clear retrieval failure is Q19, whose answer is spread over three documents while we retrieve three chunks.

### 4. Use quality per response as the metric, not the majority vote

The majority-vote version moved up to 10 points between runs because one question flipping changes the total by 5 points. Quality per response moved 3 points.

### 5. Do not pick a CI threshold before measuring variation

Six runs gave a spread of 3 points. The open proposal in [slos.md](observability/slos.md): fail below the baseline mean minus three standard deviations (about 48%), and fail if any of the 16 stable questions changes class. Six runs are a start, not certainty.

### 6. Change one thing at a time

Decision: improve the prompt first (v2) and leave `top_k` alone until that is measured. If both change together, we cannot tell which one helped. Refining the wording of the instructions is different from removing a safety rule: the rule "do not invent" stays.

### Mistakes and surprises along the way

- A workflow run that looks green can be a plan: the default action is `plan`, which creates nothing. The deploy summary must say `ACTION: deploy`.
- `--dry-run` on the uploader shows what would be uploaded and uploads nothing.
- The TRACE is written by the query Lambda (`rag-interview-lab-query`), not by the ingestor.
- CloudWatch Logs Insights is now inside Log Analytics (Logs, then Log Analytics) in the console.
- Counting events across log streams can double count; deduplicate by `request_id`.
- A run's file name carries the time it was saved, not the time it started.
- Judge limits: `correct` is a word-overlap heuristic, and refusal detection is a regex on one sentence. A rewritten prompt that phrases refusals differently can slip past it.

## Decisions

1. Latency SLI is user-perceived latency (API Gateway `Latency`), with the Lambda `total_ms` as a diagnostic.
2. Quality is measured offline now, with Sal.
3. No CI threshold until variation is known; proposal recorded, not final.
4. Prompt v2 first, one change at a time; `top_k` stays at 3 for now.
5. The agent loop stays autonomous only for read-only work; a person approves anything with effects.

## Next

- Prompt v2: success means false refusals below 39%, quality per response above 54%, Q12 to Q14 still declined 5 of 5, and no new `ungrounded_suspected`. At least three v2 runs against the six v1 runs.
- Update Sal's judge so partial-coverage answers are not counted as correct without checking.
- Dashboard (latency, errors, tokens, cost) and SLIs in CloudWatch. Cost per question needs the current prices of Nova Micro and Titan.
