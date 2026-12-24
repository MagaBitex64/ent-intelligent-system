import json
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from core.ent_dataset import FEATURE_VERSION, build_official_result_features, build_subject_features
from core.ent_forecast import (chronological_partitions, conformal_radius, evaluate_later_cohort,
                               fit_ridge, forecast_subjects, load_forecast_artifact, predict, train_forecast)
from core.ent_preparation import build_preparation_plan


def synthetic_records(count=100):
    """Artificial records for code tests only, never model quality evidence."""
    rows = []
    for i in range(count):
        day = date(2024, 1, 1) + timedelta(days=i)
        for subject in ("mathematics", "informatics"):
            score = 10 + i % 30
            rows.append({"feature_version": FEATURE_VERSION, "student_pseudonym": f"fixture-{i}",
                         "sitting_date": day.isoformat(), "subject": subject,
                         "target_score": score + (i % 3 - 1),
                         "features": {"latest_mock_score": score,
                                      "mean_last_3_mock_scores": score + 1,
                                      "history_mock_count": 2}})
    return rows


class ForecastTests(unittest.TestCase):
    def test_training_and_later_evaluation(self):
        rows = synthetic_records()
        artifact, report = train_forecast(rows, label_source="synthetic_fixture_only")
        self.assertEqual(artifact["label_source"], "synthetic_fixture_only")
        self.assertEqual(set(artifact["subjects"]), {"mathematics", "informatics"})
        self.assertEqual(report["profile_test"]["count"], 15)
        self.assertIsNotNone(artifact["total_radius"])
        later = synthetic_records(110)
        monitored = evaluate_later_cohort(later, artifact)
        self.assertGreater(monitored["subjects"]["mathematics"]["count"], 0)
        self.assertIn("feature_shifts", monitored["subjects"]["mathematics"])

    def test_student_cannot_cross_time_partitions(self):
        rows = synthetic_records()
        rows[-1]["student_pseudonym"] = rows[0]["student_pseudonym"]
        parts = chronological_partitions(rows)
        memberships = [{r["student_pseudonym"] for r in part} for part in parts]
        self.assertTrue(all(not (a & b) for i, a in enumerate(memberships) for b in memberships[i + 1:]))
        self.assertNotIn("fixture-0", set.union(*memberships))

    def test_application_does_not_load_synthetic_model(self):
        artifact, _ = train_forecast(synthetic_records(), label_source="synthetic_fixture_only")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.json"
            path.write_text(json.dumps(artifact), encoding="utf-8")
            with patch.dict("os.environ", {"ENT_FORECAST_MODEL_PATH": str(path)}):
                model, status = load_forecast_artifact()
        self.assertIsNone(model)
        self.assertEqual(status, "incompatible")

    def test_ridge_missing_values_and_intervals(self):
        rows = synthetic_records(25)
        model = fit_ridge(rows[::2], "mathematics", 10)
        self.assertTrue(0 <= predict(model, {"latest_mock_score": 24}) <= 50)
        self.assertIsNone(predict(model, {}))
        self.assertIsNone(conformal_radius([1, 2, 3]))
        self.assertEqual(conformal_radius(range(10)), 9)

    def test_point_in_time_features_and_export(self):
        cutoff = date(2025, 5, 10)
        attempts = [{
            "status": "submitted", "combination": "infmat", "is_synthetic": False,
            "submitted_at": datetime(2025, 5, 9, 10, tzinfo=timezone.utc),
            "snapshot": {"exam_mode": "full", "questions": []},
            "scores_by_subject": {"mathematics": 31, "informatics": 27},
        }, {
            "status": "submitted", "combination": "infmat", "is_synthetic": False,
            "submitted_at": datetime(2025, 5, 10, 10, tzinfo=timezone.utc),
            "snapshot": {"exam_mode": "full", "questions": []},
            "scores_by_subject": {"mathematics": 50, "informatics": 50},
        }]
        features = build_subject_features(cutoff, attempts, [], [])
        self.assertEqual(features[0]["features"]["latest_mock_score"], 31)
        exported = build_official_result_features(
            {"student_id": 1, "sitting_date": cutoff, "mathematics_score": 32, "informatics_score": 28},
            attempts, [], [], "test-fixture-only")
        self.assertEqual(exported[0]["features"], features[0]["features"])
        self.assertEqual(exported[0]["target_score"], 32)

    def test_plan_respects_budget_and_no_unearned_interval(self):
        cutoff = date(2025, 5, 10)
        features = build_subject_features(cutoff, [], [], [])
        forecast = forecast_subjects(features)
        plan = build_preparation_plan(features, [], [], cutoff, 61, forecast, 70)
        self.assertEqual(sum(b["minutes"] for b in plan["blocks"]), 61)
        self.assertEqual(plan["readiness"], "insufficient_data")
        self.assertTrue(all(b["activity"] == "diagnostic" for b in plan["blocks"]))
        self.assertIsNone(forecast["total_interval"])

    def test_method_trend_is_observational_and_uses_active_minutes(self):
        cutoff = date(2025, 5, 10)
        features = build_subject_features(cutoff, [], [], [])
        sessions = [
            {"id": 1, "subject": "mathematics", "topic_code": "mathematics_01",
             "method": "retrieval_practice", "active_minutes": 20, "studied_on": date(2025, 5, 1)},
            {"id": 2, "subject": "mathematics", "topic_code": "mathematics_01",
             "method": "retrieval_practice", "active_minutes": 30, "studied_on": date(2025, 5, 3)},
        ]
        followups = [
            {"session_id": 1, "recorded_on": date(2025, 5, 1), "unseen_questions": True,
             "correct_count": 2, "question_count": 10},
            {"session_id": 2, "recorded_on": date(2025, 5, 3), "unseen_questions": True,
             "correct_count": 4, "question_count": 10},
        ]
        plan = build_preparation_plan(features, sessions, followups, cutoff, 60, forecast_subjects(features))
        self.assertEqual(plan["method_trends"][0]["observed_percentage_points_per_hour"], 40)
        self.assertEqual(plan["method_trends"][0]["active_minutes_between_checks"], 30)


if __name__ == "__main__":
    unittest.main()
