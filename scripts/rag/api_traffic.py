#!/usr/bin/env python3
"""Send the evaluation questions through the PUBLIC API (CloudFront, then API Gateway, then the Lambda).

run_eval.py calls the Lambda directly, so its traffic never reaches API Gateway and the availability and
latency panels of the dashboard stay empty. This script fills them. It does not judge or save anything.

Example (the URL is in the summary of the deploy run, it changes with every deploy):
    python3 scripts/rag/api_traffic.py --url https://dxxxxxxxx.cloudfront.net
"""
import argparse
import json
import statistics
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--url", required=True, help="site URL, without /api/query")
parser.add_argument("--rounds", type=int, default=2, help="times each question is sent (default 2)")
parser.add_argument("--workers", type=int, default=3)
parser.add_argument("--corpus", choices=["v1", "v2"], default="v1", help="highest corpus uploaded (default v1)")
parser.add_argument("--eval-set", type=Path, default=Path(__file__).parent / "eval" / "eval-set.json")
args = parser.parse_args()

order = {"v1": 1, "v2": 2}
questions = [q["question"] for q in json.loads(args.eval_set.read_text()) if order[q.get("corpus", "v1")] <= order[args.corpus]]
questions *= args.rounds
endpoint = args.url.rstrip("/") + "/api/query"


def ask(question):
    started = time.time()
    request = urllib.request.Request(endpoint, json.dumps({"question": question}).encode(), {"Content-Type": "application/json"})
    try:
        code = urllib.request.urlopen(request, timeout=40).status
    except urllib.error.HTTPError as error:
        code = error.code
    except Exception:
        code = "fail"
    return code, time.time() - started


with ThreadPoolExecutor(args.workers) as pool:
    results = list(pool.map(ask, questions))
codes = {}
for code, _ in results:
    codes[code] = codes.get(code, 0) + 1
latencies = sorted(seconds for _, seconds in results)
print("requests:", len(results), "status codes:", codes)
print("client-side latency p50 %.1fs  p95 %.1fs" % (statistics.median(latencies), latencies[max(int(len(latencies) * 0.95) - 1, 0)]))
