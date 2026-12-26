"""Sal's metrics: turn a results file into the numbers we track over time.

Reads the same results files as judge.py, applies the judge's rules, and
prints one small table. No LLM and no AWS access: it is reproducible offline.

Metrics (all are rates over repetitions, because the system is not
deterministic even at temperature 0):

  quality_per_response   correct + correct_decline, over all responses
  quality_per_question   same, but one vote per question (majority class)
  false_refusal_rate     leading refusals, over answerable responses (expected answer, correct_premise or partial)
  partial_handled_rate   answered the covered part and flagged the gap, over responses to "partial" questions
  over_flagging_rate     added a gap note to a fully answerable question, over those responses
  retrieval_hit_rate     all answer_facts inside the top-k chunks, over
                         answerable responses that have answer_facts
  error_rate             responses that failed (availability proxy)
  unstable_questions     questions whose repetitions did not all agree

Usage:
  python3 tools/metrics.py results.json [--eval-set PATH] [--only-common-with OTHER.json]
  python3 tools/metrics.py new.json --compare old.json
  python3 tools/metrics.py new.json --fail-under 0.45      # exit 1 if quality is lower
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge import judge_all, retrieval_has_facts, summarise  # noqa: E402
from load_results import load_eval_set, load_responses  # noqa: E402

GOOD = ("correct", "correct_decline", "correct_partial")
ANSWERABLE = ("answer", "correct_premise", "partial")
DEFAULT_EVAL = Path(__file__).resolve().parents[3] / "scripts/rag/eval/eval-set.json"


def _rate(num: int, den: int) -> dict:
    return {"num": num, "den": den, "rate": (num / den) if den else None}


def compute(results_path: str, questions: dict[str, dict], only_qids: set[str] | None = None) -> dict:
    responses = [r for r in load_responses(results_path) if r.qid in questions]
    if only_qids is not None:
        responses = [r for r in responses if r.qid in only_qids]
    verdicts = judge_all(responses, questions)
    by_key = {(r.qid, r.rep): r for r in responses}

    good = sum(v.cls in GOOD for v in verdicts)
    errors = sum(v.cls == "error" for v in verdicts)

    answerable = [v for v in verdicts if questions[v.qid]["expected_behavior"] in ANSWERABLE]
    false_ref = sum(v.cls == "false_refusal" for v in answerable)

    with_facts = [v for v in answerable if questions[v.qid].get("answer_facts") and v.cls != "error"]
    hits = sum(retrieval_has_facts(by_key[(v.qid, v.rep)], questions[v.qid]["answer_facts"]) for v in with_facts)

    partial = [v for v in verdicts if questions[v.qid]["expected_behavior"] == "partial"]
    handled = sum(v.cls == "correct_partial" for v in partial)
    full = [v for v in verdicts if questions[v.qid]["expected_behavior"] in ("answer", "correct_premise")]
    over_flagged = sum(v.cls == "answered_with_gap_note" for v in full)

    per_q = summarise(verdicts)
    q_good = sum(row["class"] in GOOD for row in per_q)
    unstable = [row["qid"] for row in per_q if len(row["counts"]) > 1]

    return {
        "results": Path(results_path).name,
        "responses": len(verdicts),
        "questions": len(per_q),
        "quality_per_response": _rate(good, len(verdicts)),
        "quality_per_question": _rate(q_good, len(per_q)),
        "false_refusal_rate": _rate(false_ref, len(answerable)),
        "retrieval_hit_rate": _rate(hits, len(with_facts)),
        "error_rate": _rate(errors, len(verdicts)),
        "partial_handled_rate": _rate(handled, len(partial)),
        "over_flagging_rate": _rate(over_flagged, len(full)),
        "unstable_questions": unstable,
    }


ROWS = [
    ("Quality per response", "quality_per_response"),
    ("Quality per question (majority)", "quality_per_question"),
    ("False refusals (answerable questions)", "false_refusal_rate"),
    ("Retrieval hit (facts in top-k)", "retrieval_hit_rate"),
    ("Errors", "error_rate"),
    ("Partial questions handled (answer + gap note)", "partial_handled_rate"),
    ("Gap note on fully answerable questions", "over_flagging_rate"),
]


def _fmt(m: dict) -> str:
    return "n/a" if m["rate"] is None else f"{m['rate']:.0%} ({m['num']}/{m['den']})"


def render(metrics: dict, baseline: dict | None = None) -> str:
    head = f"{'Metric':<48}{metrics['results'][:32]:<34}"
    if baseline:
        head += f"{baseline['results'][:32]:<34}{'change':>8}"
    lines = [head, "-" * len(head)]
    for label, key in ROWS:
        line = f"{label:<48}{_fmt(metrics[key]):<34}"
        if baseline:
            a, b = metrics[key]["rate"], baseline[key]["rate"]
            delta = "n/a" if a is None or b is None else f"{(a - b) * 100:+.0f} pt"
            line += f"{_fmt(baseline[key]):<34}{delta:>8}"
        lines.append(line)
    lines.append(f"{'Unstable questions':<48}{', '.join(metrics['unstable_questions']) or 'none'}")
    if baseline:
        lines.append(f"{'':<48}baseline: {', '.join(baseline['unstable_questions']) or 'none'}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Compute quality metrics from a RAG results file.")
    p.add_argument("results")
    p.add_argument("--eval-set", default=str(DEFAULT_EVAL))
    p.add_argument("--compare", help="older results file to compare against (same questions only)")
    p.add_argument("--json", help="write the metrics to this file")
    p.add_argument("--fail-under", type=float, help="exit 1 if quality_per_response is below this (0-1)")
    a = p.parse_args(argv)

    questions = load_eval_set(a.eval_set)
    only = None
    if a.compare:  # compare like with like: only questions present in both files
        ids = lambda path: {r.qid for r in load_responses(path)}  # noqa: E731
        only = ids(a.results) & ids(a.compare)
    current = compute(a.results, questions, only)
    baseline = compute(a.compare, questions, only) if a.compare else None

    print(render(current, baseline))
    if only is not None:
        print(f"\nCompared on {len(only)} questions present in both files.")
    if a.json:
        Path(a.json).write_text(json.dumps({"current": current, "baseline": baseline}, indent=1))
    if a.fail_under is not None:
        rate = current["quality_per_response"]["rate"]
        if rate is None or rate < a.fail_under:
            print(f"\nFAIL: quality {_fmt(current['quality_per_response'])} is under {a.fail_under:.0%}")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
