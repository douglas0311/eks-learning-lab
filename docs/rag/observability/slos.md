# Service level objectives (SLOs)

Written 2026-12-17. Updated 2026-12-25: the quality SLO is split in two (see Decisions 4 and 5).

## Terminology

| Term | Meaning here |
| --- | --- |
| SLI (service level indicator) | A measured number, for example "share of queries that returned without error" |
| SLO (service level objective), also "meta" | The target for an SLI over a window, for example 99% over 30 days |
| Error budget | What the SLO allows to fail: 100% minus the SLO. At 99%, the budget is 1% of queries |
| Threshold | The point where an alert fires. It is not the SLO: a threshold warns before the SLO is lost |
| Burn rate | How fast the error budget is being spent. Alerts on burn rate warn early without paging for every single error |

## The SLOs, in priority order

| # | SLO | Why this position |
| --- | --- | --- |
| 1 | **Groundedness:** 98% of answers contain no claim that is unsupported or contradicted by the retrieved chunks, on the golden set *(proposed target, to confirm with v4 data)* | A fast but wrong answer is worse than a slow and correct one. This is the SLO that protects the user from false information, so it is the strictest |
| 2 | **Completeness:** 90% of answers respond to what was asked, with no false refusal and no "not covered" note about something the question did not ask | An answer can be true and still unhelpful or confusing. Important, but it does not mislead |
| 3 | **Availability:** 99% of queries return without error | Error budget is 1%. If it is spent, changes stop until the system is stable |
| 4 | **Latency:** 95% of answers in under 5 seconds, as the user sees it (API Gateway `Latency`) | Matters, but only after the answer is right and the service is up |

Groundedness and completeness together replace the single "quality" SLO of 2026-12-17. Both are release gates measured on the golden set (see caveat 1).

## Four-layer architecture

1. **Raw logs:** one structured JSON line per request (see [logging-design.md](logging-design.md)).
2. **SLI:** metrics derived from the logs (error rate, latency percentiles, refusal rate, tokens).
3. **SLO:** each SLI evaluated over a window (for example 30 days) with its error budget.
4. **Alerts on burn rate:** warn when the budget is being spent too fast.

In the lab all four layers live in CloudWatch: logs, then metrics, then CloudWatch SLOs.

## Decisions (2026-12-17)

1. **Latency SLI is user-perceived latency.** The SLI is the API Gateway `Latency` metric (request in, response out), p95 under 5 seconds. The Lambda `total_ms` in the TRACE stays as a diagnostic: if the SLI is breached, comparing the two shows whether the time is lost inside the Lambda or on the way. Real browser latency (CloudWatch Synthetics or RUM) is left for the incidents weeks. Cold starts affect p95, so they are expected to show up here.
2. **Quality is measured offline from now on.** Each evaluation run is scored with Sal (`tools/metrics.py`), so by weeks 3 and 4 there is a history of real numbers instead of guesses. Tracked metrics: quality per response, quality per question (majority), false refusals on answerable questions, retrieval hit rate, errors, and unstable questions.
3. **No CI threshold until we know the run-to-run variation.** The system is not deterministic even at temperature 0 (for example Q01 gives different answers with identical chunks). The gate threshold will come from repeating the baseline several times and measuring how much quality moves between runs, not from a number chosen in advance.

4. **Quality is split in two: groundedness and completeness (2026-12-25).** One number hid which problem was failing: an invented fact and an unneeded "not covered" note counted the same. Now:
   - **Groundedness:** the share of responses where no claim is `unsupported` or `contradicted` against the retrieved chunks. It is judged claim by claim by the LLM judge (see D13 and D14 in [decisions.md](../decisions.md)). Declines and refusals have no claims, so they count as grounded. It carries the most weight.
   - **Completeness:** the share of responses that answer what was asked, with no false refusal and no spurious gap note. This is what the rule-based judge measured as "quality" until now. It does not check groundedness.
   - Reading the two together: high groundedness with low completeness means the system is safe but unhelpful; the opposite means it is helpful but invents things.
5. **First measurement of both (Nova Pro, prompt v3, three runs of 120 responses, 2026-12-18 data, judged 2026-12-25).**

| Metric | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| Groundedness | 95.8% (115/120) | 95.8% (115/120) | 95.8% (115/120) |
| Completeness | 65% (78/120) | 68% (82/120) | 64% (77/120) |

   - **All groundedness failures are Q26** (the answer adds chat support to the Pro plan, which belongs to Business): 5 of 5 responses in each run. No other question had an unsupported or contradicted claim.
   - Completeness failures are mostly spurious gap notes (Q05, Q06, Q16, Q18, Q19, Q25), plus Q15 (needs a clarifying question) and retrieval on Q25.
   - Targets: groundedness is 2 points under its proposed 98% and fails on one question; completeness is about 25 points under 90%. The next experiment (prompt v4) attacks completeness; Q26 is a separate fix.
   - `tools/metrics.py` computes this split since 2026-12-26 (D18). The figures above were first derived from the judge class counts, and the tool reproduces them.
6. **Second measurement: prompt v4 (2026-12-25).** Same model (Nova Pro), same 24 questions, corpus v1, three runs of 120 responses, judged with the rule judge plus the LLM judge. Counted as complete: `correct`, `correct_decline` and `correct_partial`; not complete: gap notes on answerable questions, `needs_review` and `behavior_mismatch`.

| Metric | v3 (3 runs) | **v4 (3 runs)** |
| --- | --- | --- |
| Groundedness | 95.8%, 95.8%, 95.8% | **100%, 100%, 100%** (0 unsupported claims in 360 responses) |
| Completeness (original evaluation set) | 65%, 68%, 64% (mean 65.7%) | **81%, 81%, 83%** (mean 81.7%) |
| Completeness (Q06 revised) | 65%, 68%, 66% (mean 66.4%) | **85%, 85%, 88%** (mean 85.8%) |
| Responses with a spurious gap note | 37, 33, 36 | 13, 13, 10 |

   - After the Q06 revision (the question only asks whether permissions are the cause, so the next steps are not required; see D15), completeness is about 4 points under the 90% target (it was about 24 under with v3). Groundedness is above its proposed 98%, with the limits listed in caveat 3.
   - What still fails, the same in all three runs: Q19 and Q25 (gap note), Q15 (`behavior_mismatch`), Q18 (gap note in 3 of 5 responses in two runs). Q25 and Q19 are retrieval problems (the chunk with the answer is not in the top 3) and need a different experiment than a prompt change; Q06 is not retrieval, the steps are retrieved but not used (see D15 in [decisions.md](../decisions.md)).
7. **Third measurement: `top_k` = 7 (2026-12-25), not adopted.** Same prompt (v4), model and questions, three runs. Groundedness 99.2%, 99.2% and 100%; completeness 86.7%, 88.3% and 87.5% with the rule judge (about 90.8% if the Q25 answers that the rule judge could not decide are counted as correct, which a person confirmed). It fixed Q25 and broke Q19 (false refusals, 12 of 15), so the default stays at `top_k` = 3 (see D16 in [decisions.md](../decisions.md)). Latency at `top_k` = 7: p95 1.39 s, well under the 5 s objective.

8. **Live SLIs measured for the first time (2026-12-26, prompt v4, Nova Pro).** The dashboard `rag-interview-lab` was deployed with the lab, fed with the evaluation set (120 requests straight to the Lambda) and 48 requests through the public API, and every number was cross-checked against CloudWatch. See D19 in [decisions.md](../decisions.md).

| SLI | Measured | SLO | Note |
| --- | --- | --- | --- |
| Availability (API Gateway) | 49 requests, 0 errors of type 5XX or 4XX | 99% | Reads well, but 49 requests cannot show that the SLO holds |
| Latency (API Gateway) | p50 0.70 s, p95 1.34 s | p95 under 5 s | Same limit on the sample size |
| Time per stage in the Lambda (p95, 169 requests) | embedding 141 ms, retrieval 178 ms, **generation 935 ms**, total 1135 ms | none | Generation is by far the slowest stage. Stage p95 values do not add up to the total |
| Tokens (169 requests, all prompt v4) | 135,640 in, 6,855 out; average 803 in, 41 out | none | Answers are short, which keeps generation time low |

   - **Two traffic sources.** The panels built from the TRACE line count all 169 requests; the API Gateway panels count only the 49 that went through the public API. Both are right; read each panel with its source in mind.
   - **Not measured here:** groundedness and completeness. They stay offline (Sal), as caveat 1 says.

### Baseline numbers (Sal v1 judge, 5 repetitions per question, top_k = 3)

| Metric | 2026-12-13, corpus v1 (6 docs) | 2026-12-13, corpus v2 (7 docs) |
| --- | --- | --- |
| Quality per response | 53% (53/100) | 44% (51/115) |
| Same, questions Q01 to Q20 only | 53% | 46% |
| False refusals on answerable questions | 41% | 53% |
| Retrieval hit (facts in top 3) | 94% | 89% |
| Unstable questions | Q01, Q08, Q17 | Q01, Q04 |

Reading: adding document 07 lowered quality by 7 points on the same 20 questions. Retrieval is not the main bottleneck; the model refusing or hedging when the chunks are right is.

### Run-to-run variation (2026-12-18, six runs of corpus v1)

Same system, same corpus, same code, 5 repetitions per question, 20 questions each. One run is from 2026-12-13 and five from 2026-12-18.

| Metric | Min | Mean | Max | Std dev |
| --- | --- | --- | --- | --- |
| Quality per response | 51% | 52.3% | 54% | 1.5 |
| Quality per question (majority vote) | 50% | 51.7% | 60% | 4.1 |
| False refusals on answerable questions | 39% | 41.2% | 42% | 1.4 |
| Retrieval hit | 94% | 93.8% | 94% | 0.0 |

- **Retrieval is deterministic.** For all 20 questions the same chunks came back in the same order in all 30 responses.
- **Generation is not.** At temperature 0, 13 of 20 questions produced more than one distinct answer text, with the same chunks. Only 4 questions (Q01, Q04, Q08, Q17) changed class; the other 16 never did.
- **Quality per response is the stable metric.** The majority-vote version swings up to 10 points because one question flipping changes the total by 5 points.
- **Open proposal for the CI gate (not decided):** fail when quality per response drops below the baseline mean minus three standard deviations (about 48%), and also fail when any of the 16 stable questions changes class. Six runs are enough to start, not to be sure; revisit the number after more runs.

## Caveats to resolve

These came up while writing this document. They do not change the order of the SLOs, but they change how each one is measured.

1. **The quality SLO is not like the other two.** Availability and latency are measured on live traffic. A golden set is a fixed list of questions, so "90% on the golden set" is a **release gate** (CI blocks a worse change), not a 30-day production SLI with burn rate. Measuring quality in production needs sampled live answers judged by Sal or an LLM, or user feedback. Partly decided: quality is measured offline now (see Decisions); production sampling is still open.
2. **The baseline is far from the target.** On 2026-12-13, with the deterministic judge (Sal v1) and corpus v2, 10 of 23 questions had a correct or correctly declined majority answer (about 43%). Full baseline numbers are in Decisions above. An SLO of 90% is a target to reach, not a level the system holds today. Until it is reached, track it as a target with milestones, not as an alerting SLO.
3. **Groundedness is now measured, with limits.** Resolved in part on 2026-12-25 with an LLM judge (Claude Haiku 4.5, prompt j1) that checks each claim against the chunks (see Decision 5). Limits: it was validated on nine simple tampered answers and on three real runs, not on subtle paraphrases; the judge and the generator are different families, but both judges tried so far are Claude. Calibration against more human labels is still open.
4. **Low traffic makes percentages noisy.** With a few dozen requests per day, one error is several percent. Use a long window or synthetic traffic (the evaluation set) to get meaningful numbers.
5. **Which latency?** Resolved, see Decisions above: user-perceived latency through API Gateway, with `total_ms` for diagnosis.
