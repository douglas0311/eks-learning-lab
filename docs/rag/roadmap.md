# Roadmap: from RAG lab to an operated AI system (12 weeks)

Written 2026-12-17.

## Goal

Take this RAG lab as close to production as a lab allows, and become the person who operates, monitors and secures AI agents (AgentOps and LLMOps). The gap to close: hands-on operational experience with LLM systems, plus some theory (fine-tuning, Tree of Thoughts, temperature by task type).

## How we work

- At least 1 hour a day, 2 hours when possible. Format: 45 minutes of practice, 15 minutes of theory.
- Progress is measured by deliverables, not by weeks. A week can take longer.
- The lab is destroyed at the end of every session. Exception: some weeks (for example incidents) keep it up, with a budget alarm in AWS.
- Every week (Mondays): one LinkedIn post (what I broke, how I detected it, what I learned).
- Each session follows [runbook.md](runbook.md); each decision is logged in [decisions.md](decisions.md).

## Plan and deliverables

### Weeks 1 and 2: observability
Theory: fine-tuning vs RAG vs prompting.

- [x] Request ID per query (in the response and in every log line)
- [x] One structured TRACE line per request, with timings per stage and retrieved chunks
- [x] Add input and output tokens, and the prompt version, to the TRACE (code done 2026-12-18, deployed) (see [observability/logging-design.md](observability/logging-design.md))
- [x] Dashboard: latency, errors, tokens, stage timings (2026-12-26, see [D19](decisions.md)); cost is pending a verified model price
- [x] SLOs written down ([observability/slos.md](observability/slos.md))
- [ ] SLIs computed in CloudWatch and SLOs evaluated there (availability and latency SLIs measured 2026-12-26; burn-rate alarms written but not yet tested in a deployed lab; quality stays offline, see D19)
- [ ] Traces with OpenTelemetry (ADOT layer on Lambda) and X-Ray: a timeline of embedding, retrieval and generation

### Weeks 3 and 4: evals in CI
Theory: evaluation metrics, LLM-as-a-judge.

- [ ] Golden set: the evaluation set with the correct chunks marked per question (today: 23 questions, `answer_facts` mark chunk-level facts)
- [ ] precision@k, recall@k and groundedness computed automatically
- [ ] GitHub Actions blocks a change that makes quality worse

### Weeks 5 and 6: governance
Theory: chain-of-thought, Tree of Thoughts, parameters (such as temperature) by task type.

- [ ] Prompt and model version stored in Git, with version pinning
- [ ] Canary between two prompt versions
- [ ] Rollback

### Weeks 7 and 8: incidents
- [ ] Break things on purpose: failing ingestion, an outdated document, a prompt that makes things worse, throttling (429)
- [ ] Detect each one with an alarm
- [ ] One post-mortem per incident

### Weeks 9 and 10: security
- [ ] A document with a hidden prompt injection, and the guardrail that stops it
- [ ] Least privilege in IAM
- [ ] Audit logs

### Weeks 11 and 12: agents
- [ ] Sal (judge) and Elias (support) with human in the loop
- [ ] Minimum permissions per agent
- [ ] A trace per step and a cost cap

## What already exists

| Item | Where |
| --- | --- |
| Pipeline, TRACE, `source_prefix` filter | `modules/knowledge_base_query/`, [pipeline.md](pipeline.md) |
| 23-question evaluation set and two baselines | `scripts/rag/eval/`, [eval-baseline.md](eval-baseline.md) |
| Sal: rules judge, LLM groundedness judge, metrics | [`agents/sal/`](../../agents/sal/) |
| Design of the investigation agent | [agent-design.md](agent-design.md) |
