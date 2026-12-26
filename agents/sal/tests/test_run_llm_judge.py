import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import run_llm_judge as run  # noqa: E402
from load_results import Chunk, Response  # noqa: E402

CH = [Chunk("k1", "05-plans.md", 0, 0.1, "Pro: Email, 2 business days. Business: Email and chat, 4 hours.")]
Q = {"Q26": {"question": "Pro support?", "expected_behavior": "answer", "answer_facts": ["2 business days"],
             "ground_truth": "Pro support is email with a response in 2 business days."}}
GOOD = json.dumps({"claims": [{"text": "x", "status": "supported", "chunks": [1], "note": ""}]})
ANS = "Pro support is email with a response in 2 business days [1]."


def resp(rep, answer=ANS):
    return Response("Q26", rep, f"rid{rep}", answer, CH)


class Plan(unittest.TestCase):
    def test_refusals_and_gap_only_need_no_call(self):
        items = run.plan([resp(1), resp(2, "The knowledge base does not contain enough information."),
                          resp(3, "Not covered by the knowledge base: x.")], Q)
        self.assertEqual([i[3] for i in items], [True, False, False])

    def test_identical_answers_count_once(self):
        items = run.plan([resp(1), resp(2), resp(3, ANS + " Also true.")], Q)
        self.assertEqual(run.unique_calls(items), 2)

    def test_estimate_prices_haiku_only(self):
        self.assertIn("$", run.estimate(100, run.HAIKU))
        self.assertIn("not verified", run.estimate(100, run.SONNET))


class Run(unittest.TestCase):
    def files(self, d, responses):
        res = Path(d) / "r.json"
        res.write_text(json.dumps({"responses": [{"id": r.qid, "rep": r.rep, "request_id": r.request_id, "answer": r.answer,
                                                  "retrieved": [{"key": c.key, "metadata": {"document_name": c.document, "chunk_index": c.chunk_index, "chunk_text": c.text}} for c in r.chunks]}
                                                 for r in responses]}))
        ev = Path(d) / "e.json"
        ev.write_text(json.dumps({"questions": [dict(id="Q26", **Q["Q26"])]}))
        return str(res), str(ev)

    def test_dedupes_calls_and_logs_cached(self):
        calls = []

        def client(model_id, request):
            calls.append(model_id)
            return GOOD, {"inputTokens": 800, "outputTokens": 100}

        with tempfile.TemporaryDirectory() as d:
            res, ev = self.files(d, [resp(1), resp(2), resp(3)])
            log = Path(d) / "l.jsonl"
            code = run.main([res, "--eval-set", ev, "--log", str(log)], client_factory=lambda: client)
            lines = [json.loads(x) for x in log.read_text().splitlines()]
        self.assertEqual((code, len(calls), len(lines)), (0, 1, 3))
        self.assertEqual([x["cached"] for x in lines], [False, True, True])
        self.assertEqual(sum(x["input_tokens"] for x in lines), 800)

    def test_dry_run_calls_nothing(self):
        def client(model_id, request):
            raise AssertionError("must not be called")

        with tempfile.TemporaryDirectory() as d:
            res, ev = self.files(d, [resp(1)])
            code = run.main([res, "--eval-set", ev, "--dry-run"], client_factory=lambda: client)
        self.assertEqual(code, 0)

    def test_max_calls_stops_before_any_call(self):
        def client(model_id, request):
            raise AssertionError("must not be called")

        with tempfile.TemporaryDirectory() as d:
            res, ev = self.files(d, [resp(1), resp(2, ANS + " More."), resp(3, ANS + " Other.")])
            code = run.main([res, "--eval-set", ev, "--max-calls", "2", "--log", str(Path(d) / "l")], client_factory=lambda: client)
        self.assertEqual(code, 2)

    def test_three_failures_in_a_row_abort(self):
        n = []

        def client(model_id, request):
            n.append(1)
            raise RuntimeError("AccessDenied")

        with tempfile.TemporaryDirectory() as d:
            res, ev = self.files(d, [resp(i, ANS + f" v{i}") for i in range(1, 7)])
            code = run.main([res, "--eval-set", ev, "--log", str(Path(d) / "l")], client_factory=lambda: client)
        self.assertEqual((code, len(n)), (3, 3))

    def test_refuses_without_a_profile(self):
        with tempfile.TemporaryDirectory() as d:
            res, ev = self.files(d, [resp(1)])
            import os
            old = os.environ.pop("AWS_PROFILE", None)
            try:
                code = run.main([res, "--eval-set", ev, "--profile", ""])
            finally:
                if old:
                    os.environ["AWS_PROFILE"] = old
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
