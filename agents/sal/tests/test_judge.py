import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
from judge import judge_response, refusal_position, summarise, judge_all  # noqa: E402
from load_results import Chunk, Response, load_eval_set, load_responses  # noqa: E402

Q_ANSWER = {"expected_behavior": "answer", "answer_facts": ["wait 60 seconds"], "ground_truth": "Wait 60 seconds and retry, spread requests or upgrade the plan."}
Q_DECLINE = {"expected_behavior": "decline", "answer_facts": [], "ground_truth": "No information."}
Q_CLARIFY = {"expected_behavior": "clarify", "answer_facts": [], "ground_truth": ""}
Q_FULL = {"expected_behavior": "answer", "answer_facts": ["wait 60 seconds"], "ground_truth": "Wait 60 seconds and retry the request."}
Q_PARTIAL = {"expected_behavior": "partial", "answer_facts": ["wait 60 seconds"], "ground_truth": "Wait 60 seconds and retry the request. The documents do not give a support phone number.", "uncovered": ["support phone number"]}


def resp(answer, chunk_text="Wait 60 seconds and retry."):
    return Response("QX", 1, "rid", answer, [Chunk("k", "03-error-codes.md", 1, 0.1, chunk_text)])


class RefusalPosition(unittest.TestCase):
    def test_none(self):
        self.assertEqual(refusal_position("The limit is 100 requests per minute [1]."), "none")

    def test_leading(self):
        self.assertEqual(refusal_position("The knowledge base does not contain enough information to answer this question. [1]"), "leading")

    def test_trailing(self):
        text = "A 429 means too many requests [1]. Wait 60 seconds and retry [1].\n\nThe knowledge base does not contain enough information to answer fully."
        self.assertEqual(refusal_position(text), "trailing")


class Rules(unittest.TestCase):
    def test_false_refusal_with_good_retrieval_blames_generation(self):
        v = judge_response(resp("The knowledge base does not contain enough information to answer."), Q_ANSWER)
        self.assertEqual((v.cls, v.stage), ("false_refusal", "generation"))

    def test_false_refusal_without_the_fact_blames_retrieval(self):
        v = judge_response(resp("The knowledge base does not contain enough information.", "unrelated text"), Q_ANSWER)
        self.assertEqual((v.cls, v.stage), ("false_refusal", "retrieval"))

    def test_disclaimer_after_content(self):
        text = "Wait 60 seconds and retry, spread requests or upgrade the plan [1].\n\nThe knowledge base does not contain enough information to answer fully."
        self.assertEqual(judge_response(resp(text), Q_ANSWER).cls, "answered_with_disclaimer")

    def test_clean_correct_answer(self):
        text = "Wait 60 seconds and retry, spread requests over time or upgrade the plan [1]."
        self.assertEqual(judge_response(resp(text), Q_ANSWER).cls, "correct")

    def test_low_coverage_goes_to_review(self):
        self.assertEqual(judge_response(resp("It depends on your configuration."), Q_ANSWER).cls, "needs_review")

    def test_decline_expected(self):
        self.assertEqual(judge_response(resp("The knowledge base does not contain enough information."), Q_DECLINE).cls, "correct_decline")
        self.assertEqual(judge_response(resp("VAT in Costa Rica is 13%."), Q_DECLINE).cls, "ungrounded_suspected")

    def test_clarify_expected_but_refused(self):
        self.assertEqual(judge_response(resp("The knowledge base does not contain enough information."), Q_CLARIFY).cls, "behavior_mismatch")


class PartialAnswers(unittest.TestCase):
    """Prompt v2: answer the covered part, then flag the gap with a fixed phrase."""

    GAP = "Not covered by the knowledge base: the support phone number."

    def test_gap_note_is_not_a_refusal(self):
        self.assertEqual(refusal_position("Wait 60 seconds and retry [1]. " + self.GAP), "none")

    def test_gap_note_containing_refusal_words_is_still_not_a_refusal(self):
        text = "Wait 60 seconds and retry [1]. Not covered by the knowledge base: there is not enough information about phones."
        self.assertEqual(refusal_position(text), "none")

    def test_partial_answered_and_flagged(self):
        v = judge_response(resp("Wait 60 seconds and retry the request [1]. " + self.GAP), Q_PARTIAL)
        self.assertEqual(v.cls, "correct_partial")

    def test_partial_answered_but_gap_not_flagged(self):
        v = judge_response(resp("Wait 60 seconds and retry the request [1]."), Q_PARTIAL)
        self.assertEqual((v.cls, v.stage), ("missing_gap_note", "generation"))

    def test_partial_with_old_style_disclaimer_is_a_prompt_violation(self):
        text = "Wait 60 seconds and retry the request [1]. The knowledge base does not contain enough information to answer fully."
        self.assertEqual(judge_response(resp(text), Q_PARTIAL).cls, "answered_with_disclaimer")

    def test_partial_refused_outright_is_a_false_refusal(self):
        v = judge_response(resp("The knowledge base does not contain enough information to answer this question."), Q_PARTIAL)
        self.assertEqual(v.cls, "false_refusal")

    def test_only_a_gap_note_counts_as_a_refusal(self):
        v = judge_response(resp(self.GAP), Q_PARTIAL)
        self.assertEqual(v.cls, "false_refusal")

    def test_gap_note_on_a_fully_answerable_question_is_over_flagging(self):
        v = judge_response(resp("Wait 60 seconds and retry the request [1]. " + self.GAP), Q_FULL)
        self.assertEqual(v.cls, "answered_with_gap_note")

    def test_decline_question_answered_with_content_and_gap_note_is_ungrounded(self):
        v = judge_response(resp("VAT is 13% [1]. " + self.GAP), Q_DECLINE)
        self.assertEqual(v.cls, "ungrounded_suspected")


class AgainstHumanLabels(unittest.TestCase):
    """Runs only when a results file and the eval set are available (set SAL_RESULTS and SAL_EVAL_SET)."""

    def test_labels(self):
        import os
        results, eval_set = os.environ.get("SAL_RESULTS"), os.environ.get("SAL_EVAL_SET")
        if not (results and eval_set and Path(results).exists() and Path(eval_set).exists()):
            self.skipTest("set SAL_RESULTS and SAL_EVAL_SET to run")
        labels = json.loads((HERE / "human_labels.json").read_text())["labels"]
        got = {r["qid"]: r["class"] for r in summarise(judge_all(load_responses(results), load_eval_set(eval_set)))}
        for qid, label in labels.items():
            with self.subTest(qid=qid):
                if "known_disagreement" in label:
                    self.assertNotEqual(got[qid], label["class"], "disagreement no longer exists: update human_labels.json")
                else:
                    self.assertEqual(got[qid], label["class"])


if __name__ == "__main__":
    unittest.main()
