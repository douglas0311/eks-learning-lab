"""Sal's metrics: turn a results file into the numbers we track over time.

Reads the same results files as judge.py and applies the judge's rules. It needs
no AWS access: the groundedness number comes from a log that the LLM judge
already wrote (`run_llm_judge.py`), so everything here is reproducible offline.

Two quality numbers, reported separately (D14, D18):

  completeness   Did the system do what was asked? Complete classes: correct,
                 correct_decline, correct_partial. Everything else is not
                 complete (false refusal, gap note on a fully answerable
                 question, missing gap note, behavior mismatch, errors).
                 `needs_review` is counted as NOT complete, and it is also shown
                 on its own, with the upper bound if all of them were complete,
                 so nobody can hide a verdict behind it.
  groundedness   Share of responses with no unsupported or contradicted claim,
                 judged claim by claim by the LLM judge. A response that makes
                 no claims (a refusal) cannot contain an invented fact, so it
                 counts as grounded. Content answers with no judge verdict are
                 left out and reported, never counted as grounded.

Other metrics (all are rates over repetitions, because the system is not
deterministic even at temperature 0):

  completeness_per_question  same, but one vote per question (majority class)
  false_refusal_rate     leading refusals, over answerable responses (expected answer, correct_premise or partial)
  partial_handled_rate   answered the covered part and flagged the gap, over responses to "partial" questions
  over_flagging_rate     added a gap note to a fully answerable question, over those responses
  retrieval_hit_rate     all answer_facts inside the top-k chunks, over
                         answerable responses that have answer_facts
  error_rate             responses that failed (availability proxy)
  unstable_questions     questions whose repetitions did not all agree

Usage:
  python3 tools/metrics.py results.json [--eval-set PATH] [--llm-log LOG.jsonl]
  python3 tools/metrics.py new.json --compare old.json --llm-log new.jsonl --compare-llm-log old.jsonl
  python3 tools/metrics.py new.json --fail-under 0.85              # exit 1 if completeness is lower
  python3 tools/metrics.py new.json --llm-log LOG --fail-under-groundedness 0.98
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge import judge_all, retrieval_has_facts, summarise  # noqa: E402
from llm_judge import CONTENT_CLASSES  # noqa: E402
from load_results import load_eval_set, load_responses  # noqa: E402

COMPLETE = ("correct", "correct_decline", "correct_partial")
UNRESOLVED = ("needs_review",)
ANSWERABLE = ("answer", "correct_premise", "partial")
DEFAULT_EVAL = Path(__file__).resolve().parents[3] / "scripts/rag/eval/eval-set.json"
DEFAULT_JUDGE = "haiku"  # the primary judge (D13); the log may hold a second model too


def _rate(num: int, den: int) -> dict:
    return {"num": num, "den": den, "rate": (num / den) if den else None}


def load_llm_log(path: str, model_contains: str = DEFAULT_JUDGE) -> dict[str, dict]:
    """Verdicts of one judge model, by request id. The last line wins if a request was judged twice."""
    out: dict[str, dict] = {}
    for line in Path(path).read_text().splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        if model_contains and model_contains not in str(d.get("model_id", "")):
            continue
        if d.get("request_id"):
            out[d["request_id"]] = d
    return out


def compute(results_path: str, questions: dict[str, dict], only_qids: set[str] | None = None,
            llm: dict[str, dict] | None = None) -> dict:
    responses = [r for r in load_responses(results_path) if r.qid in questions]
    if only_qids is not None:
        responses = [r for r in responses if r.qid in only_qids]
    verdicts = judge_all(responses, questions)
    by_key = {(r.qid, r.rep): r for r in responses}
    total = len(verdicts)

    complete = sum(v.cls in COMPLETE for v in verdicts)
    unresolved = sum(v.cls in UNRESOLVED for v in verdicts)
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
    q_complete = sum(row["class"] in COMPLETE for row in per_q)
    unstable = [row["qid"] for row in per_q if len(row["counts"]) > 1]

    ground = _rate(0, 0)
    unjudged = None
    ungrounded_qids: list[str] = []
    if llm is not None:
        content = [v for v in verdicts if v.cls in CONTENT_CLASSES]
        found = {v.request_id: llm.get(v.request_id) for v in content}
        judged = [v for v in content if found[v.request_id] and found[v.request_id].get("ok")]
        bad = [v for v in judged if found[v.request_id].get("groundedness") == "ungrounded"]
        unjudged = len(content) - len(judged)
        den = total - unjudged
        ground = _rate(den - len(bad), den)
        ungrounded_qids = sorted({v.qid for v in bad})

    return {
        "results": Path(results_path).name,
        "responses": total,
        "questions": len(per_q),
        "completeness_per_response": _rate(complete, total),
        "completeness_per_question": _rate(q_complete, len(per_q)),
        "unresolved": _rate(unresolved, total),
        "completeness_upper_bound": _rate(complete + unresolved, total),
        "groundedness": ground,
        "groundedness_checked": llm is not None,
        "unjudged_content": unjudged,
        "ungrounded_questions": ungrounded_qids,
        "false_refusal_rate": _rate(false_ref, len(answerable)),
        "retrieval_hit_rate": _rate(hits, len(with_facts)),
        "error_rate": _rate(errors, total),
        "partial_handled_rate": _rate(handled, len(partial)),
        "over_flagging_rate": _rate(over_flagged, len(full)),
        "unstable_questions": unstable,
    }


ROWS = [
    ("Completeness per response", "completeness_per_response"),
    ("Completeness per question (majority)", "completeness_per_question"),
    ("  needs_review (counted as incomplete above)", "unresolved"),
    ("  completeness if all needs_review were complete", "completeness_upper_bound"),
    ("Groundedness (LLM judge, claim by claim)", "groundedness"),
    ("False refusals (answerable questions)", "false_refusal_rate"),
    ("Retrieval hit (facts in top-k)", "retrieval_hit_rate"),
    ("Errors", "error_rate"),
    ("Partial questions handled (answer + gap note)", "partial_handled_rate"),
    ("Gap note on fully answerable questions", "over_flagging_rate"),
]


def _fmt(m: dict, checked: bool = True) -> str:
    if not checked:
        return "n/a (no --llm-log)"
    return "n/a" if m["rate"] is None else f"{m['rate']:.1%} ({m['num']}/{m['den']})"


def render(metrics: dict, baseline: dict | None = None) -> str:
    head = f"{'Metric':<52}{metrics['results'][:32]:<34}"
    if baseline:
        head += f"{baseline['results'][:32]:<34}{'change':>8}"
    lines = [head, "-" * len(head)]
    for label, key in ROWS:
        gate = key != "groundedness"
        line = f"{label:<52}{_fmt(metrics[key], gate or metrics['groundedness_checked']):<34}"
        if baseline:
            a, b = metrics[key]["rate"], baseline[key]["rate"]
            delta = "n/a" if a is None or b is None else f"{(a - b) * 100:+.1f} pt"
            line += f"{_fmt(baseline[key], gate or baseline['groundedness_checked']):<34}{delta:>8}"
        lines.append(line)
    lines.append(f"{'Unstable questions':<52}{', '.join(metrics['unstable_questions']) or 'none'}")
    if baseline:
        lines.append(f"{'':<52}baseline: {', '.join(baseline['unstable_questions']) or 'none'}")
    if metrics["groundedness_checked"]:
        bad = ", ".join(metrics["ungrounded_questions"]) or "none"
        lines.append(f"{'Ungrounded questions':<52}{bad}")
        if metrics["unjudged_content"]:
            lines.append(f"WARNING: {metrics['unjudged_content']} content answers have no judge verdict "
                         "and are left out of groundedness.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Compute completeness and groundedness from a RAG results file.")
    p.add_argument("results")
    p.add_argument("--eval-set", default=str(DEFAULT_EVAL))
    p.add_argument("--compare", help="older results file to compare against (same questions only)")
    p.add_argument("--llm-log", help="JSONL written by run_llm_judge.py for this results file (adds groundedness)")
    p.add_argument("--compare-llm-log", help="same, for the --compare file")
    p.add_argument("--judge-model", default=DEFAULT_JUDGE, help="only use verdicts whose model id contains this text")
    p.add_argument("--json", help="write the metrics to this file")
    p.add_argument("--fail-under", type=float, help="exit 1 if completeness_per_response is below this (0-1)")
    p.add_argument("--fail-under-groundedness", type=float, help="exit 1 if groundedness is below this (0-1); needs --llm-log")
    a = p.parse_args(argv)
    if a.fail_under_groundedness is not None and not a.llm_log:
        p.error("--fail-under-groundedness needs --llm-log")

    questions = load_eval_set(a.eval_set)
    only = None
    if a.compare:  # compare like with like: only questions present in both files
        ids = lambda path: {r.qid for r in load_responses(path)}  # noqa: E731
        only = ids(a.results) & ids(a.compare)
    log = lambda path: load_llm_log(path, a.judge_model) if path else None  # noqa: E731
    current = compute(a.results, questions, only, log(a.llm_log))
    baseline = compute(a.compare, questions, only, log(a.compare_llm_log)) if a.compare else None

    print(render(current, baseline))
    if only is not None:
        print(f"\nCompared on {len(only)} questions present in both files.")
    if a.json:
        Path(a.json).write_text(json.dumps({"current": current, "baseline": baseline}, indent=1))
    failed = False
    if a.fail_under is not None:
        rate = current["completeness_per_response"]["rate"]
        if rate is None or rate < a.fail_under:
            print(f"\nFAIL: completeness {_fmt(current['completeness_per_response'])} is under {a.fail_under:.0%}")
            failed = True
    if a.fail_under_groundedness is not None:
        rate = current["groundedness"]["rate"]
        if rate is None or rate < a.fail_under_groundedness:
            print(f"\nFAIL: groundedness {_fmt(current['groundedness'])} is under {a.fail_under_groundedness:.0%}")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
