"""Smallest top_k at which the facts a question needs appear in the retrieved chunks.

Read a run made with a large top_k (for example 10, one repetition is enough) and report, per
question, the smallest k such that the first k chunks contain (any / all) of the question's
`answer_facts`. Retrieval is deterministic, so one repetition is enough. This is a retrieval
diagnostic only: it says nothing about whether the model uses the chunks.

    python3 tools/retrieval_rank.py RESULTS.json [--eval-set PATH] [--max-k 10]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from load_results import Response, load_responses  # noqa: E402


def min_k(facts: list[str], chunk_texts: list[str]) -> tuple[int | None, int | None]:
    """Return (k_any, k_all): smallest k where at least one / every fact is in the first k chunks."""
    if not facts:
        return None, None
    k_any = k_all = None
    for k in range(1, len(chunk_texts) + 1):
        text = "\n".join(chunk_texts[:k])
        present = [f in text for f in facts]
        if k_any is None and any(present):
            k_any = k
        if k_all is None and all(present):
            k_all = k
    return k_any, k_all


def first_rep(responses: list[Response]) -> dict[str, Response]:
    out: dict[str, Response] = {}
    for r in responses:
        if r.error or not r.chunks:
            continue
        if r.qid not in out or r.rep < out[r.qid].rep:
            out[r.qid] = r
    return out


def diagnose(responses: list[Response], questions: dict[str, dict]) -> list[dict]:
    rows = []
    for qid, resp in sorted(first_rep(responses).items()):
        q = questions.get(qid)
        if not q:
            continue
        facts = q.get("answer_facts") or []
        k_any, k_all = min_k(facts, [c.text for c in resp.chunks])
        rows.append({"qid": qid, "facts": len(facts), "retrieved": len(resp.chunks), "k_any": k_any, "k_all": k_all})
    return rows


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("results")
    default_eval = Path(__file__).resolve().parents[3] / "scripts/rag/eval/eval-set.json"
    p.add_argument("--eval-set", default=str(default_eval))
    a = p.parse_args(argv)
    data = json.loads(Path(a.eval_set).read_text())
    items = data if isinstance(data, list) else data.get("questions", data)
    questions = {q["id"]: q for q in items}
    rows = diagnose(load_responses(a.results), questions)
    print(f"{'Q':<5}{'facts':>6}{'retrieved':>10}{'k_any':>7}{'k_all':>7}")
    for r in rows:
        if not r["facts"]:
            continue
        ka = r["k_any"] if r["k_any"] is not None else f">{r['retrieved']}"
        kl = r["k_all"] if r["k_all"] is not None else f">{r['retrieved']}"
        print(f"{r['qid']:<5}{r['facts']:>6}{r['retrieved']:>10}{ka!s:>7}{kl!s:>7}")
    missing = [r["qid"] for r in rows if r["facts"] and r["k_all"] is None]
    print("\nNot complete even at the largest k:", ", ".join(missing) if missing else "none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
