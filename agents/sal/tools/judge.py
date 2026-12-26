"""Sal's judge: classify each RAG response with deterministic rules.

Output per response: class, failed stage, evidence. No LLM is used here.
Rules are written in context/judge-rules.md; keep both files in sync.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from load_results import Response, load_eval_set, load_responses  # noqa: E402

REFUSAL = re.compile(
    r"does not contain enough information|not enough information|cannot (?:find|determine)|"
    r"unable to (?:find|determine)",
    re.I,
)
# Prompt v2 asks the model to flag what the context does not cover with this fixed phrase.
GAP_NOTE = re.compile(r"not covered by the knowledge base\s*:", re.I)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
STOPWORDS = set(
    "this that with from your have will they them then than when what which while would could should "
    "there their about into over only also some such does more most other each been being were want "
    "cannot".split()
)
MIN_COVERAGE = 0.35  # share of ground-truth words the answer must contain


@dataclass
class Verdict:
    qid: str
    rep: int
    request_id: str | None
    cls: str
    stage: str | None
    evidence: list[str]


def content_tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9][a-z0-9\-\.]*", text.lower())
    return {w.strip(".-") for w in words if (len(w) >= 4 and w not in STOPWORDS) or w.isdigit()}


def split_gap_note(answer: str) -> tuple[str, bool]:
    """Remove the gap-note sentences (prompt v2). Returns (answer without them, whether there was one)."""
    sentences = [s for s in SENTENCE_SPLIT.split(answer.strip()) if s.strip()]
    kept = [s for s in sentences if not GAP_NOTE.search(s)]
    return " ".join(kept), len(kept) != len(sentences)


def refusal_position(answer: str) -> str:
    """'none', 'leading' (first sentence refuses) or 'trailing' (content first).

    Gap-note sentences ("Not covered by the knowledge base: ...") are not refusals and are ignored here.
    """
    sentences = [s for s in SENTENCE_SPLIT.split(split_gap_note(answer)[0]) if s.strip()]
    for i, sentence in enumerate(sentences):
        if REFUSAL.search(sentence):
            return "leading" if i == 0 else "trailing"
    return "none"


def retrieval_has_facts(resp: Response, facts: list[str]) -> bool:
    if not facts:
        return True
    text = " ".join(c.text for c in resp.chunks).lower()
    return all(f.lower() in text for f in facts)


def coverage(answer: str, ground_truth: str) -> float:
    want = content_tokens(ground_truth)
    return len(want & content_tokens(answer)) / len(want) if want else 1.0


def judge_response(resp: Response, q: dict) -> Verdict:
    expected = q["expected_behavior"]
    facts = q.get("answer_facts", [])
    body, has_gap = split_gap_note(resp.answer)
    pos = refusal_position(resp.answer)
    if has_gap and not body.strip():
        pos = "leading"  # only a gap note and nothing else: the model effectively refused
    ret_ok = retrieval_has_facts(resp, facts)
    docs = ", ".join(f"{c.document[:2]}:{c.chunk_index}" for c in resp.chunks)
    ev = [f"refusal={pos}", f"gap_note={has_gap}", f"retrieval_has_facts={ret_ok}", f"chunks={docs}"]

    def verdict(cls: str, stage: str | None) -> Verdict:
        return Verdict(resp.qid, resp.rep, resp.request_id, cls, stage, ev)

    if resp.error:
        return Verdict(resp.qid, resp.rep, resp.request_id, "error", None, [resp.error])
    if expected == "decline":
        return verdict("correct_decline", None) if pos == "leading" else verdict("ungrounded_suspected", "generation")
    if expected == "clarify":
        return verdict("behavior_mismatch", "prompt") if pos != "none" else verdict("needs_review", None)
    if pos == "leading":
        return verdict("false_refusal", "generation" if ret_ok else "retrieval")
    cov = coverage(resp.answer, q.get("ground_truth", ""))
    ev.append(f"coverage={cov:.2f}")
    if pos == "trailing":
        return verdict("answered_with_disclaimer", "generation")
    if expected == "partial":
        # Part of the question is not in the documents: the model must answer the covered part and flag the gap.
        if cov < MIN_COVERAGE:
            return verdict("needs_review", None)
        if not has_gap:
            return verdict("missing_gap_note", "generation")  # silent omission, or an invented second half
        return verdict("correct_partial", None if ret_ok else "retrieval")
    if has_gap:
        return verdict("answered_with_gap_note", "generation")  # flagged a gap on a fully answerable question
    if cov < MIN_COVERAGE:
        return verdict("needs_review", None)
    return verdict("correct", None if ret_ok else "retrieval")


def judge_all(responses: list[Response], questions: dict[str, dict]) -> list[Verdict]:
    return [judge_response(r, questions[r.qid]) for r in responses if r.qid in questions]


def summarise(verdicts: list[Verdict]) -> list[dict]:
    by_q: dict[str, list[Verdict]] = collections.defaultdict(list)
    for v in verdicts:
        by_q[v.qid].append(v)
    rows = []
    for qid in sorted(by_q):
        vs = by_q[qid]
        counts = collections.Counter(v.cls for v in vs)
        majority, n = counts.most_common(1)[0]
        stages = collections.Counter(v.stage for v in vs if v.cls == majority)
        rows.append({"qid": qid, "class": majority, "agree": f"{n}/{len(vs)}",
                     "stage": stages.most_common(1)[0][0] if stages else None,
                     "counts": dict(counts)})
    return rows


def main(argv: list[str] | None = None) -> int:
    default_eval = Path(__file__).resolve().parents[3] / "scripts/rag/eval/eval-set.json"
    p = argparse.ArgumentParser(description="Classify RAG evaluation results.")
    p.add_argument("results", help="results JSON (either layout)")
    p.add_argument("--eval-set", default=str(default_eval))
    p.add_argument("--json", help="write per-response verdicts to this file")
    a = p.parse_args(argv)
    verdicts = judge_all(load_responses(a.results), load_eval_set(a.eval_set))
    print(f"{'Q':<5}{'class':<26}{'agree':<7}{'stage':<12}counts")
    for r in summarise(verdicts):
        print(f"{r['qid']:<5}{r['class']:<26}{r['agree']:<7}{str(r['stage']):<12}{r['counts']}")
    if a.json:
        Path(a.json).write_text(json.dumps([asdict(v) for v in verdicts], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
