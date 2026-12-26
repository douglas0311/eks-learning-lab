"""Run Sal's rules, then the LLM groundedness judge, over a results file.

Safe by design:
- It refuses to run unless an AWS profile is named (--profile or AWS_PROFILE) and that profile is the
  sal-judge user. This stops it from silently using an admin profile.
- --dry-run counts the calls and estimates the cost without calling anything.
- Identical answers to the same question with the same chunks are judged once (temperature 0 makes
  repetitions identical), and the result is reused.
- It stops if more calls are needed than --max-calls, and after 3 failed calls in a row.
"""
from __future__ import annotations

import argparse
import collections
import dataclasses
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge import judge_response  # noqa: E402
from llm_judge import (CONTENT_CLASSES, PROMPT_VERSION, bedrock_client, combine, compare_judges,  # noqa: E402
                       has_content, judge_claims, log_line)
from load_results import load_eval_set, load_responses  # noqa: E402

HAIKU = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
SONNET = "us.anthropic.claude-sonnet-4-6"
REQUIRED_IDENTITY = "user/sal-judge"
EST_IN, EST_OUT = 830, 130  # tokens per call, measured on 10 calls on 2026-12-19
PRICE_PER_M = {HAIKU: (1.10, 5.50)}  # USD in/out, from the Bedrock console; other models: not verified
MAX_CONSECUTIVE_FAILURES = 3


def cache_key(question: str, resp) -> str:
    raw = json.dumps([question, resp.answer, [c.key for c in resp.chunks]])
    return hashlib.sha256(raw.encode()).hexdigest()


def plan(responses, questions):
    """(response, question, rule verdict, needs_llm) for every response that has a question."""
    items = []
    for r in responses:
        q = questions.get(r.qid)
        if not q:
            continue
        rule = judge_response(r, q)
        needs = rule.cls in CONTENT_CLASSES and not r.error and bool(r.chunks) and has_content(r.answer)
        items.append((r, q, rule, needs))
    return items


def unique_calls(items) -> int:
    return len({cache_key(q["question"], r) for r, q, _, needs in items if needs})


def estimate(n_calls: int, model: str) -> str:
    tin, tout = n_calls * EST_IN, n_calls * EST_OUT
    price = PRICE_PER_M.get(model)
    cost = f"about ${tin * price[0] / 1e6 + tout * price[1] / 1e6:.2f}" if price else "price not verified"
    return f"{n_calls} calls, ~{tin:,} input and ~{tout:,} output tokens, {cost}"


def run_model(items, model: str, client, log):
    """Judge every response that needs it with one model. Returns (verdicts by (qid, rep), aborted)."""
    done: dict[str, object] = {}
    out, fails = {}, 0
    for r, q, _, needs in items:
        if not needs:
            continue
        key = cache_key(q["question"], r)
        if key in done:
            v = dataclasses.replace(done[key], qid=r.qid, rep=r.rep, request_id=r.request_id,
                                    input_tokens=0, output_tokens=0)
            cached = True
        else:
            v = judge_claims(r, q["question"], model, client)
            done[key] = v
            cached = False
            fails = fails + 1 if (not v.ok and (v.error or "").startswith("call failed")) else 0
        out[(r.qid, r.rep)] = v
        d = json.loads(log_line(v))
        d["cached"] = cached
        log.write(json.dumps(d, ensure_ascii=False) + "\n")
        log.flush()
        if fails >= MAX_CONSECUTIVE_FAILURES:
            return out, True
    return out, False


def identity_ok(profile: str, region: str) -> tuple[bool, str]:
    import boto3  # noqa: PLC0415
    arn = boto3.Session(profile_name=profile, region_name=region).client("sts").get_caller_identity()["Arn"]
    return arn.endswith(REQUIRED_IDENTITY), arn.split(":")[-1]


def report(items, llm: dict) -> None:
    rows = collections.defaultdict(collections.Counter)
    bad = {}
    for r, q, rule, needs in items:
        final = combine(rule, llm.get((r.qid, r.rep)))
        rows[r.qid][f"{rule.cls}->{final.cls}" if final.cls != rule.cls else rule.cls] += 1
        if final.cls == "ungrounded_claim":
            bad.setdefault(r.qid, [e for e in final.evidence if e.startswith(("unsupported", "contradicted"))])
    print(f"{'Q':<5}classes")
    for qid in sorted(rows):
        print(f"{qid:<5}{dict(rows[qid])}")
    for qid, claims in sorted(bad.items()):
        print(f"\n{qid} claims the chunks do not support:")
        for c in claims[:4]:
            print(f"  - {c}")


def main(argv=None, client_factory=None) -> int:
    default_eval = Path(__file__).resolve().parents[3] / "scripts/rag/eval/eval-set.json"
    p = argparse.ArgumentParser(description="Sal: rules + LLM groundedness judge.")
    p.add_argument("results")
    p.add_argument("--eval-set", default=str(default_eval))
    p.add_argument("--model", default=HAIKU)
    p.add_argument("--second-model", help="optional second judge, for example Sonnet")
    p.add_argument("--profile", default=os.environ.get("AWS_PROFILE"))
    p.add_argument("--region", default="us-east-1")
    p.add_argument("--max-calls", type=int, default=150, help="most model calls per judge model")
    p.add_argument("--qids", help="comma-separated question ids to judge, for example Q26,Q05")
    p.add_argument("--log", default="logs/llm-judge.jsonl")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)

    items = plan(load_responses(a.results), load_eval_set(a.eval_set))
    if a.qids:
        keep = set(a.qids.split(","))
        items = [i for i in items if i[0].qid in keep]
    models = [a.model] + ([a.second_model] if a.second_model else [])
    n = unique_calls(items)
    print(f"{len(items)} responses, {sum(1 for i in items if i[3])} need the LLM judge, prompt {PROMPT_VERSION}")
    for m in models:
        print(f"  {m}: {estimate(n, m)}")
    if a.dry_run:
        return 0
    if n > a.max_calls:
        print(f"Stopping: {n} calls needed, --max-calls is {a.max_calls}. Raise it on purpose if that is right.")
        return 2
    if client_factory is None:
        if not a.profile:
            print("Stopping: name the AWS profile (AWS_PROFILE=sal-judge or --profile sal-judge).")
            return 2
        ok, who = identity_ok(a.profile, a.region)
        if not ok:
            print(f"Stopping: this profile is '{who}', not '{REQUIRED_IDENTITY}'. Sal never runs with another identity.")
            return 2
        client_factory = lambda: bedrock_client(a.region, a.profile)  # noqa: E731
    client = client_factory()

    Path(a.log).parent.mkdir(parents=True, exist_ok=True)
    results = {}
    with open(a.log, "a") as log:
        for m in models:
            results[m], aborted = run_model(items, m, client, log)
            if aborted:
                print(f"Stopped: {MAX_CONSECUTIVE_FAILURES} failed calls in a row with {m}. See {a.log}.")
                return 3
    billed = {m: sum(v.input_tokens for v in r.values()) for m, r in results.items()}
    print(f"\nPrimary judge: {models[0]}. Input tokens billed: {billed}. Log: {a.log}")
    report(items, results[models[0]])
    if len(models) == 2:
        diff = compare_judges(list(results[models[0]].values()), list(results[models[1]].values()))
        print(f"\nThe two judges disagree on {len(diff)} responses: {diff[:10]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
