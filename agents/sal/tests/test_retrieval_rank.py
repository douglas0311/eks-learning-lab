import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from load_results import Chunk, Response  # noqa: E402
import retrieval_rank as rr  # noqa: E402


def chunk(text):
    return Chunk(key="k", document="d.md", chunk_index=0, distance=0.1, text=text)


class MinKTests(unittest.TestCase):
    def test_fact_in_first_chunk(self):
        self.assertEqual(rr.min_k(["alpha"], ["has alpha", "x"]), (1, 1))

    def test_all_facts_need_more_chunks_than_any(self):
        self.assertEqual(rr.min_k(["alpha", "beta"], ["alpha", "x", "beta"]), (1, 3))

    def test_fact_never_found(self):
        self.assertEqual(rr.min_k(["gamma"], ["a", "b"]), (None, None))

    def test_no_facts_means_not_applicable(self):
        self.assertEqual(rr.min_k([], ["a"]), (None, None))

    def test_facts_split_across_chunk_boundary_are_not_joined(self):
        # each chunk is searched joined by a newline, so a fact cannot span two chunks by accident
        self.assertEqual(rr.min_k(["ab"], ["a", "b"]), (None, None))


class DiagnoseTests(unittest.TestCase):
    def test_uses_first_repetition_and_skips_errors(self):
        rs = [
            Response("Q1", 2, "r2", "ans", [chunk("zzz")]),
            Response("Q1", 1, "r1", "ans", [chunk("x"), chunk("needle")]),
            Response("Q2", 1, None, "", [], error="boom"),
        ]
        rows = rr.diagnose(rs, {"Q1": {"answer_facts": ["needle"]}, "Q2": {"answer_facts": ["a"]}})
        self.assertEqual(rows, [{"qid": "Q1", "facts": 1, "retrieved": 2, "k_any": 2, "k_all": 2}])


if __name__ == "__main__":
    unittest.main()
