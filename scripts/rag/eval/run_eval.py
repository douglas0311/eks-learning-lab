#!/usr/bin/env python3
"""Run the eval set against the RAG query Lambda and save every response.

Each question is asked N times (the model is not fully deterministic even at
temperature 0). Every response is stored with its request_id, so an agent can
later trace a bad answer back to the TRACE line in CloudWatch.

This script does NOT judge answers. It only records what the system said.
The only derived field is `refusal_marker`: whether the answer contains the
system's refusal sentence. That is a hint, not a verdict: an answer can
contain the sentence and still be partly right (answer + contradictory
disclaimer).

Questions carry a `corpus` version. Version v1 needs documents 01-06 in the
index; v2 also needs 07. Ask only for what is actually uploaded.

Example:
    python run_eval.py --profile myprofile                  # corpus v1 questions
    python run_eval.py --corpus v2                          # all questions
    python run_eval.py --reps 1 --only Q16 Q07
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError

DEFAULT_FUNCTION = "rag-interview-lab-query"
REFUSAL_SENTENCE = "The knowledge base does not contain enough information"


CORPUS_ORDER = {"v1": 1, "v2": 2}


def load_questions(path: Path, only: list[str] | None, corpus: str = "v2") -> list[dict]:
    questions = json.loads(path.read_text(encoding="utf-8"))
    questions = [q for q in questions if CORPUS_ORDER[q.get("corpus", "v1")] <= CORPUS_ORDER[corpus]]
    if only:
        wanted = {q.upper() for q in only}
        questions = [q for q in questions if q["id"].upper() in wanted]
        missing = wanted - {q["id"].upper() for q in questions}
        if missing:
            raise SystemExit(f"Unknown question id(s): {', '.join(sorted(missing))}")
    return questions


def invoke_once(client, function: str, question: dict, rep: int, top_k: int, user_id: str, source_prefix: str | None) -> dict:
    payload = {"question": question["question"], "top_k": top_k, "user_id": user_id}
    if source_prefix is not None:
        payload["source_prefix"] = source_prefix
    started = datetime.now(timezone.utc)
    row = {"id": question["id"], "rep": rep, "asked_at": started.isoformat()}
    try:
        response = client.invoke(FunctionName=function, Payload=json.dumps(payload).encode())
        body = json.loads(response["Payload"].read())
        if "FunctionError" in response:
            row["error"] = f"FunctionError: {str(body)[:300]}"
            return row
        row.update(
            status=body.get("statusCode"),
            request_id=body.get("request_id"),
            answer=body.get("answer"),
            generation_status=body.get("generation_status"),
            retrieved=[
                {
                    "rank": i,
                    "distance": item.get("distance"),
                    "metadata": item.get("metadata", {}),
                }
                for i, item in enumerate(body.get("results", []), 1)
            ],
            error=body.get("error"),
        )
        row["refusal_marker"] = REFUSAL_SENTENCE in (row.get("answer") or "")
    except (ClientError, BotoCoreError, ValueError) as exc:
        row["error"] = f"{type(exc).__name__}: {exc}"[:300]
    return row


def summarize(rows: list[dict], questions: list[dict]) -> str:
    lines = [f"{'Q':<5}{'expected':<17}{'ok':>4}{'err':>5}{'refusal-marker':>16}"]
    for q in questions:
        mine = [r for r in rows if r["id"] == q["id"]]
        errors = sum(1 for r in mine if r.get("error"))
        refusals = sum(1 for r in mine if r.get("refusal_marker"))
        lines.append(f"{q['id']:<5}{q.get('expected_behavior', ''):<17}{len(mine) - errors:>4}{errors:>5}{f'{refusals}/{len(mine)}':>16}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--eval-set", type=Path, default=here / "eval-set.json")
    parser.add_argument("--function", default=DEFAULT_FUNCTION)
    parser.add_argument("--reps", type=int, default=5, help="times each question is asked (default 5)")
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--corpus", choices=sorted(CORPUS_ORDER), default="v1", help="highest corpus version uploaded (default v1)")
    parser.add_argument("--only", nargs="+", metavar="QID", help="run only these question ids")
    parser.add_argument("--user-id", default="baseline-run", help="label for this run; only its hash reaches the logs")
    parser.add_argument("--source-prefix", default=None, help="override the Lambda's default source_prefix ('' = whole index)")
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--out-dir", type=Path, default=here / "results")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--profile", default=None)
    args = parser.parse_args(argv)

    if args.reps < 1:
        parser.error("--reps must be at least 1")

    questions = load_questions(args.eval_set, args.only, args.corpus)
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    client = session.client("lambda")

    jobs = [(q, rep) for q in questions for rep in range(1, args.reps + 1)]
    print(f"Running {len(questions)} questions x {args.reps} reps = {len(jobs)} calls on {args.function}")
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(lambda job: invoke_once(client, args.function, job[0], job[1], args.top_k, args.user_id, args.source_prefix), jobs))

    if rows and all(r.get("error") for r in rows):
        print(f"All {len(rows)} calls failed; nothing saved. First error: {rows[0]['error']}", file=sys.stderr)
        print("Check the profile and region, and that the lab is deployed.", file=sys.stderr)
        return 2

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out = args.out_dir / f"baseline-{run_id}.json"
    out.write_text(
        json.dumps(
            {
                "run_id": run_id,
                "function": args.function,
                "corpus": args.corpus,
                "reps": args.reps,
                "top_k": args.top_k,
                "user_id_label": args.user_id,
                "questions": questions,
                "responses": rows,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(summarize(rows, questions))
    print(f"\nSaved: {out}")
    return 1 if any(r.get("error") for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
