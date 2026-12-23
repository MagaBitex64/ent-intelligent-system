"""Aggregate observed topic results from completed mock snapshots."""

import json

from core.ent_rules import COMBINATIONS, SUBJECT_LABELS
from core.ent_topics import TOPIC_TAXONOMY, public_taxonomy, topic_is_valid


def decoded(value):
    return json.loads(value) if isinstance(value, str) else value


def build_topic_analytics(rows):
    """Aggregate rows ordered by submission time, oldest first."""
    subjects = ("mathematics", "informatics")
    totals = {subject: {"earned": 0.0, "possible": 0.0, "tagged_questions": 0,
                        "all_questions": 0, "untagged_questions": 0,
                        "topics": {code: {"earned": 0.0, "possible": 0.0,
                                          "question_exposures": 0, "attempt_ids": set()}
                                   for code, _ in TOPIC_TAXONOMY[subject]}}
              for subject in subjects}
    attempt_ids = set()
    score_history = {subject: [] for subject in subjects}

    for row in rows:
        attempt = dict(row)
        snapshot = decoded(attempt.get("snapshot")) or {}
        if not isinstance(snapshot, dict):
            continue
        attempt_ids.add(attempt["id"])
        attempt_scores = decoded(attempt.get("scores_by_subject")) or {}
        if not isinstance(attempt_scores, dict) or not attempt_scores:
            profile_subjects = COMBINATIONS.get(attempt.get("combination"), [])
            attempt_scores = {
                profile_subjects[0]: float(attempt.get("subject1_score") or 0),
                profile_subjects[1]: float(attempt.get("subject2_score") or 0),
            } if len(profile_subjects) == 2 else {}
        for subject in subjects:
            if subject in attempt_scores:
                score_history[subject].append({
                    "attempt_id": attempt["id"],
                    "submitted_at": attempt.get("submitted_at"),
                    "score": float(attempt_scores[subject]),
                })
        ledger = decoded(attempt.get("question_scores")) or {}
        points_by_question = ledger.get("points", {}) if isinstance(ledger, dict) else {}
        if not isinstance(points_by_question, dict):
            points_by_question = {}

        for question in snapshot.get("questions", []):
            subject = question.get("subject")
            if subject not in totals:
                continue
            subject_stats = totals[subject]
            subject_stats["all_questions"] += 1
            question_id = str(question.get("question_id", ""))
            result = points_by_question.get(question_id)
            if isinstance(result, dict) and result.get("awarded") is not None and result.get("maximum") is not None:
                earned, possible = float(result["awarded"]), float(result["maximum"])
            elif question.get("legacy_points_earned") is not None and question.get("max_points") is not None:
                earned, possible = float(question["legacy_points_earned"]), float(question["max_points"])
            else:
                # Historical snapshots without a score ledger are not guessed.
                continue

            topic_code = question.get("topic_code")
            if not topic_is_valid(subject, topic_code):
                subject_stats["untagged_questions"] += 1
                continue

            subject_stats["tagged_questions"] += 1
            subject_stats["earned"] += earned
            subject_stats["possible"] += possible
            topic_stats = subject_stats["topics"][topic_code]
            topic_stats["earned"] += earned
            topic_stats["possible"] += possible
            topic_stats["question_exposures"] += 1
            topic_stats["attempt_ids"].add(attempt["id"])

    result_subjects = []
    for subject in subjects:
        summary = totals[subject]
        topic_rows = []
        for order, (code, label) in enumerate(TOPIC_TAXONOMY[subject], start=1):
            stats = summary["topics"][code]
            topic_rows.append({
                "code": code, "label": label, "order": order,
                "earned_points": round(stats["earned"], 2),
                "possible_points": round(stats["possible"], 2),
                "observed_percentage": round(stats["earned"] / stats["possible"] * 100, 1)
                    if stats["possible"] else None,
                "question_exposures": stats["question_exposures"],
                "attempts_with_data": len(stats["attempt_ids"]),
            })
        result_subjects.append({
            "subject": subject, "label": SUBJECT_LABELS[subject],
            "earned_points": round(summary["earned"], 2),
            "possible_points": round(summary["possible"], 2),
            "observed_percentage": round(summary["earned"] / summary["possible"] * 100, 1)
                if summary["possible"] else None,
            "tagged_questions": summary["tagged_questions"],
            "all_questions": summary["all_questions"],
            "untagged_questions": summary["untagged_questions"],
            "tag_coverage_percentage": round(summary["tagged_questions"] / summary["all_questions"] * 100, 1)
                if summary["all_questions"] else 0,
            "topics": topic_rows,
        })

    latest_scores = {}
    recent_ranges = {}
    for subject in subjects:
        history = score_history[subject]
        latest = history[-1] if history else None
        recent = [item["score"] for item in history[-3:]]
        latest_scores[subject] = round(latest["score"], 1) if latest else None
        recent_ranges[subject] = {
            "mock_count": len(recent),
            "minimum": round(min(recent), 1) if recent else None,
            "maximum": round(max(recent), 1) if recent else None,
        }

    return {
        "scope": {"combination": "infmat", "subjects": list(subjects), "max_score": 100},
        "completed_full_attempts": len(attempt_ids),
        "forecast_baseline": {
            "method": "latest_full_mock",
            "subject_scores": latest_scores,
            "total_score": round(sum(value for value in latest_scores.values() if value is not None), 1)
                if any(value is not None for value in latest_scores.values()) else None,
            "recent_three_mock_ranges": recent_ranges,
            "official_outcome_calibrated": False,
            "interpretation": "Базовая оценка равна результату последнего полного пробника. Это ориентир по пробнику, а не проверенный прогноз официального ЕНТ.",
        },
        "subjects": result_subjects,
        "interpretation": "Фактическая точность по размеченным вопросам завершённых пробников; это не прогноз официального ЕНТ.",
        "taxonomy": public_taxonomy(),
    }
