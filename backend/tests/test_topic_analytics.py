import json
import unittest

from core.ent_topics import TOPIC_TAXONOMY, public_taxonomy, topic_is_valid
from core.topic_analytics import build_topic_analytics


def attempt(attempt_id, score, questions, points):
    return {
        "id": attempt_id,
        "combination": "infmat",
        "scores_by_subject": {"mathematics": score, "informatics": score + 1},
        "snapshot": json.dumps({"questions": questions}),
        "question_scores": json.dumps({"points": points}),
    }


class TopicAnalyticsTests(unittest.TestCase):
    def test_taxonomy_is_ordered_and_subject_specific(self):
        taxonomy = public_taxonomy()
        self.assertEqual(len(taxonomy["mathematics"]), 18)
        self.assertEqual(len(taxonomy["informatics"]), 13)
        for subject, topics in taxonomy.items():
            codes = [topic["code"] for topic in topics]
            self.assertEqual(len(codes), len(set(codes)))
            self.assertEqual([topic["order"] for topic in topics], list(range(1, len(codes) + 1)))
            self.assertTrue(all(topic_is_valid(subject, code) for code in codes))
        self.assertFalse(topic_is_valid("mathematics", "informatics_01"))
        self.assertEqual(set(taxonomy), set(TOPIC_TAXONOMY))

    def test_partial_points_coverage_and_missing_history(self):
        questions = [
            {"question_id": 1, "subject": "mathematics", "topic_code": "mathematics_01"},
            {"question_id": 2, "subject": "mathematics", "topic_code": "mathematics_01"},
            {"question_id": 3, "subject": "mathematics", "topic_code": "informatics_01"},
            {"question_id": 4, "subject": "mathematics", "topic_code": "mathematics_02"},
        ]
        points = {
            "1": {"awarded": 1, "maximum": 2},
            "2": {"awarded": 1, "maximum": 1},
            "3": {"awarded": 1, "maximum": 1},
        }
        result = build_topic_analytics([attempt(1, 20, questions, points)])
        math = result["subjects"][0]
        self.assertEqual(math["all_questions"], 4)
        self.assertEqual(math["tagged_questions"], 2)
        self.assertEqual(math["untagged_questions"], 1)
        self.assertEqual(math["tag_coverage_percentage"], 50.0)
        self.assertEqual(math["observed_percentage"], 66.7)
        self.assertEqual(math["topics"][0]["question_exposures"], 2)
        self.assertEqual(math["topics"][0]["attempts_with_data"], 1)
        self.assertIsNone(math["topics"][1]["observed_percentage"])

    def test_baseline_uses_latest_and_range_uses_last_three(self):
        rows = [attempt(i, score, [], {}) for i, score in enumerate([5, 20, 30, 25], 1)]
        result = build_topic_analytics(rows)
        baseline = result["forecast_baseline"]
        self.assertEqual(baseline["subject_scores"], {"mathematics": 25, "informatics": 26})
        self.assertEqual(baseline["total_score"], 51)
        self.assertEqual(baseline["recent_three_mock_ranges"]["mathematics"],
                         {"mock_count": 3, "minimum": 20, "maximum": 30})
        self.assertFalse(baseline["official_outcome_calibrated"])

    def test_empty_history_does_not_invent_scores(self):
        result = build_topic_analytics([])
        self.assertEqual(result["completed_full_attempts"], 0)
        self.assertIsNone(result["forecast_baseline"]["total_score"])
        self.assertIsNone(result["subjects"][0]["observed_percentage"])


if __name__ == "__main__":
    unittest.main()
