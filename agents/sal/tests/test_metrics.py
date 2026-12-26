import sys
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


def fake(responses):
    return lambda path: responses


class Metrics(unittest.TestCase):
    def run_metrics(self, responses, only=None):
        metrics.load_responses = fake(responses)
        return metrics.compute("x.json", Q, only)

    def test_rates_and_instability(self):
        chunk = [Chunk("k", "d.md", 0, 0.1, "Wait 60 seconds and retry.")]
        rs = [
            Response("A", 1, "r1", "Wait 60 seconds and retry the request [1].", chunk),
            Response("A", 2, "r2", REFUSE, chunk),
            Response("D", 1, "r3", REFUSE, []),
            Response("D", 2, "r4", REFUSE, []),
        ]
        m = self.run_metrics(rs)
        self.assertEqual(m["quality_per_response"]["num"], 3)
        self.assertEqual(m["quality_per_response"]["den"], 4)
        self.assertEqual(m["false_refusal_rate"]["num"], 1)
        self.assertEqual(m["false_refusal_rate"]["den"], 2)
        self.assertEqual(m["retrieval_hit_rate"]["rate"], 1.0)
        self.assertEqual(m["unstable_questions"], ["A"])

    def test_only_qids_filters(self):
        rs = [Response("A", 1, "r1", REFUSE, []), Response("D", 1, "r2", REFUSE, [])]
        self.assertEqual(self.run_metrics(rs, {"D"})["responses"], 1)

    def test_empty_denominator_is_none(self):
        m = self.run_metrics([Response("D", 1, "r", REFUSE, [])])
        self.assertIsNone(m["false_refusal_rate"]["rate"])


if __name__ == "__main__":
    unittest.main()
