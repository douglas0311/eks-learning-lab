import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import metrics  # noqa: E402
from load_results import Chunk, Response  # noqa: E402

Q = {
    "A": {"expected_behavior": "answer", "answer_facts": ["wait 60 seconds"], "ground_truth": "Wait 60 seconds and retry the request."},
    "D": {"expected_behavior": "decline", "answer_facts": [], "ground_truth": ""},
}
REFUSE = "The knowledge base does not contain enough information to answer this question."
GOOD_ANSWER = "Wait 60 seconds and retry the request [1]."
THIN_ANSWER = "Retry later."  # no refusal, but under 35% of the ground-truth words: needs_review
CHUNK = [Chunk("k", "d.md", 0, 0.1, "Wait 60 seconds and retry.")]


def fake(responses):
    return lambda path: responses


def log_line(request_id, groundedness="grounded", ok=True, model="us.anthropic.claude-haiku-4-5-20251001-v1:0"):
    return json.dumps({"qid": "A", "rep": 1, "request_id": request_id, "model_id": model, "ok": ok,
                       "groundedness": groundedness, "claims": []})


class Metrics(unittest.TestCase):
    def run_metrics(self, responses, only=None, llm=None):
        metrics.load_responses = fake(responses)
        return metrics.compute("x.json", Q, only, llm)

    def test_rates_and_instability(self):
        rs = [
            Response("A", 1, "r1", GOOD_ANSWER, CHUNK),
            Response("A", 2, "r2", REFUSE, CHUNK),
            Response("D", 1, "r3", REFUSE, []),
            Response("D", 2, "r4", REFUSE, []),
        ]
        m = self.run_metrics(rs)
        self.assertEqual(m["completeness_per_response"]["num"], 3)
        self.assertEqual(m["completeness_per_response"]["den"], 4)
        self.assertEqual(m["false_refusal_rate"]["num"], 1)
        self.assertEqual(m["false_refusal_rate"]["den"], 2)
        self.assertEqual(m["retrieval_hit_rate"]["rate"], 1.0)
        self.assertEqual(m["unstable_questions"], ["A"])

    def test_needs_review_is_incomplete_but_shown_with_its_upper_bound(self):
        rs = [Response("A", 1, "r1", GOOD_ANSWER, CHUNK), Response("A", 2, "r2", THIN_ANSWER, CHUNK)]
        m = self.run_metrics(rs)
        self.assertEqual(m["completeness_per_response"]["num"], 1)
        self.assertEqual(m["unresolved"]["num"], 1)
        self.assertEqual(m["completeness_upper_bound"]["num"], 2)
        self.assertEqual(m["completeness_upper_bound"]["den"], 2)

    def test_only_qids_filters(self):
        rs = [Response("A", 1, "r1", REFUSE, []), Response("D", 1, "r2", REFUSE, [])]
        self.assertEqual(self.run_metrics(rs, {"D"})["responses"], 1)

    def test_empty_denominator_is_none(self):
        m = self.run_metrics([Response("D", 1, "r", REFUSE, [])])
        self.assertIsNone(m["false_refusal_rate"]["rate"])

    def test_groundedness_is_not_checked_without_a_log(self):
        m = self.run_metrics([Response("A", 1, "r1", GOOD_ANSWER, CHUNK)])
        self.assertFalse(m["groundedness_checked"])
        self.assertIsNone(m["groundedness"]["rate"])
        self.assertIn("n/a (no --llm-log)", metrics.render(m))

    def test_groundedness_counts_refusals_as_grounded_and_ungrounded_as_bad(self):
        rs = [Response("A", 1, "r1", GOOD_ANSWER, CHUNK), Response("A", 2, "r2", GOOD_ANSWER, CHUNK),
              Response("D", 1, "r3", REFUSE, [])]
        llm = {"r1": json.loads(log_line("r1")), "r2": json.loads(log_line("r2", "ungrounded"))}
        m = self.run_metrics(rs, llm=llm)
        self.assertEqual((m["groundedness"]["num"], m["groundedness"]["den"]), (2, 3))  # the refusal counts as grounded
        self.assertEqual(m["ungrounded_questions"], ["A"])
        self.assertEqual(m["unjudged_content"], 0)

    def test_content_answers_without_a_verdict_are_left_out_not_counted_as_grounded(self):
        rs = [Response("A", 1, "r1", GOOD_ANSWER, CHUNK), Response("A", 2, "r2", GOOD_ANSWER, CHUNK)]
        llm = {"r1": json.loads(log_line("r1")), "r2": json.loads(log_line("r2", "invalid", ok=False))}
        m = self.run_metrics(rs, llm=llm)
        self.assertEqual(m["unjudged_content"], 1)
        self.assertEqual((m["groundedness"]["num"], m["groundedness"]["den"]), (1, 1))
        self.assertIn("WARNING: 1 content answers have no judge verdict", metrics.render(m))

    def test_log_loader_filters_by_model_and_keeps_the_last_line(self):
        lines = [log_line("r1", "grounded"), log_line("r1", "ungrounded"),
                 log_line("r2", "grounded", model="us.anthropic.claude-sonnet-4-6")]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "log.jsonl"
            path.write_text("\n".join(lines) + "\n\n")
            haiku = metrics.load_llm_log(str(path), "haiku")
            self.assertEqual(set(haiku), {"r1"})
            self.assertEqual(haiku["r1"]["groundedness"], "ungrounded")
            self.assertEqual(set(metrics.load_llm_log(str(path), "sonnet")), {"r2"})


if __name__ == "__main__":
    unittest.main()
