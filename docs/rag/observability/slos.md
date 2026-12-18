# Service level objectives (SLOs)

Written 2026-12-17.

## Terminology

| Term | Meaning here |
| --- | --- |
| SLI (service level indicator) | A measured number, for example "share of queries that returned without error" |
| SLO (service level objective), also "meta" | The target for an SLI over a window, for example 99% over 30 days |
| Error budget | What the SLO allows to fail: 100% minus the SLO. At 99%, the budget is 1% of queries |
| Threshold | The point where an alert fires. It is not the SLO: a threshold warns before the SLO is lost |
| Burn rate | How fast the error budget is being spent. Alerts on burn rate warn early without paging for every single error |

## The three SLOs, in priority order

| # | SLO | Why this position |
| --- | --- | --- |
| 1 | **Quality:** 90% of answers are correct and grounded (supported by the retrieved chunks) on the golden set | A fast but wrong answer is worse than a slow and correct one |
| 2 | **Availability:** 99% of queries return without error | Error budget is 1%. If it is spent, changes stop until the system is stable |
| 3 | **Latency:** 95% of answers in under 5 seconds | Matters, but only after the answer is right and the service is up |

## Four-layer architecture

1. **Raw logs:** one structured JSON line per request (see [logging-design.md](logging-design.md)).
2. **SLI:** metrics derived from the logs (error rate, latency percentiles, refusal rate, tokens).
3. **SLO:** each SLI evaluated over a window (for example 30 days) with its error budget.
4. **Alerts on burn rate:** warn when the budget is being spent too fast.

In the lab all four layers live in CloudWatch: logs, then metrics, then CloudWatch SLOs.

## Caveats to resolve

These came up while writing this document. They do not change the order of the SLOs, but they change how each one is measured.

1. **The quality SLO is not like the other two.** Availability and latency are measured on live traffic. A golden set is a fixed list of questions, so "90% on the golden set" is a **release gate** (CI blocks a worse change), not a 30-day production SLI with burn rate. Measuring quality in production needs sampled live answers judged by Sal or an LLM, or user feedback. Decision pending.
2. **The baseline is far from the target.** On 2026-12-13, with the deterministic judge (Sal v1) and corpus v2, 10 of 23 questions had a correct or correctly declined majority answer (about 43%). An SLO of 90% is a target to reach, not a level the system holds today. Until it is reached, track it as a target with milestones, not as an alerting SLO.
3. **"Grounded" is not measured yet.** Sal v1 checks refusals and word overlap with the expected answer. Groundedness (every claim supported by the chunks) needs a judge that compares answer and chunks. This is week 3 and 4 work.
4. **Low traffic makes percentages noisy.** With a few dozen requests per day, one error is several percent. Use a long window or synthetic traffic (the evaluation set) to get meaningful numbers.
5. **Which latency?** The SLI could be the Lambda duration (`total_ms` in the TRACE) or what the user sees through CloudFront and API Gateway. The first is available today; the second needs more instrumentation.
