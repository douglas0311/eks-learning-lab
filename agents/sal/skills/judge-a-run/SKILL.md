---
name: judge-a-run
description: Classify a RAG evaluation results file and report class, failed stage and evidence per question.
---

1. Ask which results file and which evaluation set to use if Douglas did not say.
2. Run `python3 tools/judge.py <results.json> --eval-set <eval-set.json> --json <out.json>`.
3. Show the table (question, class, agreement n/5, stage, counts).
4. For `needs_review` and for questions with agreement below 5/5, read the answers and say what you see. Do not guess.
5. Compare against `tests/human_labels.json` if the run contains labelled questions, and list every disagreement.
6. Write anything worth remembering in `memory/MEMORY.md`.
