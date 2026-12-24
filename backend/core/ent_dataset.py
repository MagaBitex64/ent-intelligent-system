"""Leakage-conscious, pseudonymized feature construction for official ENT outcomes."""

import hashlib
import hmac
import math
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from core.ent_rules import COMBINATIONS
from core.ent_topics import TOPIC_TAXONOMY, topic_is_valid

FEATURE_VERSION = "ent-infmat-features-v1"
KAZAKHSTAN_TIME = ZoneInfo("Asia/Qyzylorda")


def student_pseudonym(student_id: int, secret: str) -> str:
    """Stable keyed identifier for grouping repeat sittings without exporting account IDs."""
    return hmac.new(secret.encode(), f"ent-student:{student_id}".encode(), hashlib.sha256).hexdigest()


def _json(value):
    if isinstance(value, str):
        import json
        return json.loads(value)
    return value


def _local_date(value):
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.date()
        return value.astimezone(KAZAKHSTAN_TIME).date()
    return value


def _ratio(earned: float, possible: float):
    return round(earned / possible, 6) if possible > 0 else None


def _is_answered(response):
    if not isinstance(response, dict):
        return False
    return (response.get("selected_option_id") is not None
            or bool(response.get("selected_option_ids"))
            or bool(response.get("matching_answer")))


def _trend(values):
    """Least-squares points-per-mock slope, with no fitted cohort coefficients."""
    if len(values) < 2:
        return None
    xs = list(range(len(values)))
    x_bar = sum(xs) / len(xs)
    y_bar = sum(values) / len(values)
    denominator = sum((x - x_bar) ** 2 for x in xs)
    return round(sum((x - x_bar) * (y - y_bar) for x, y in zip(xs, values)) / denominator, 6)


def build_subject_features(sitting_date, attempts, study_sessions, followups):
    """Build subject features using only events before the exclusive cutoff date.

    Inputs are already restricted to the consenting student in the caller.
    Synthetic variants, incomplete-mode attempts, and attempts on/after the
    official sitting's local date are excluded again here defensively.
    """
    cutoff_at = datetime.combine(sitting_date, time.min, tzinfo=KAZAKHSTAN_TIME)
    mock_history = {"mathematics": [], "informatics": []}
    for raw_attempt in attempts:
        attempt = dict(raw_attempt)
        snapshot = _json(attempt.get("snapshot")) or {}
        if not isinstance(snapshot, dict) or attempt.get("status") != "submitted":
            continue
        if attempt.get("combination") != "infmat" or attempt.get("is_synthetic"):
            continue
        if snapshot.get("exam_mode", "full") != "full":
            continue
        submitted_at = attempt.get("submitted_at")
        if not isinstance(submitted_at, datetime) or submitted_at >= cutoff_at:
            continue
        scores = _json(attempt.get("scores_by_subject")) or {}
        if not isinstance(scores, dict) or not scores:
            pair = COMBINATIONS.get(attempt.get("combination"), [])
            scores = {
                pair[0]: float(attempt.get("subject1_score") or 0),
                pair[1]: float(attempt.get("subject2_score") or 0),
            } if len(pair) == 2 else {}
        ledger = _json(attempt.get("question_scores")) or {}
        points = ledger.get("points", {}) if isinstance(ledger, dict) else {}
        if not isinstance(points, dict):
            points = {}
        responses = _json(attempt.get("responses")) or {}
        if not isinstance(responses, dict):
            responses = {}
        questions = snapshot.get("questions", [])
        started_at = attempt.get("started_at")
        deadline_at = attempt.get("deadline_at")
        duration = (deadline_at - started_at).total_seconds() if isinstance(deadline_at, datetime) and isinstance(started_at, datetime) else float(snapshot.get("duration_seconds") or 0)
        elapsed = None
        if duration > 0 and isinstance(started_at, datetime):
            wall_seconds = (submitted_at - started_at).total_seconds()
            elapsed = max(0.0, wall_seconds - float(attempt.get("absence_seconds") or 0))
        for subject in mock_history:
            if subject not in scores:
                continue
            subject_questions = [q for q in questions if q.get("subject") == subject]
            max_points = 0.0
            earned_points = 0.0
            groups = {}
            for question in subject_questions:
                qid = str(question.get("question_id", ""))
                score = points.get(qid)
                if not isinstance(score, dict) or score.get("awarded") is None or score.get("maximum") is None:
                    continue
                earned = float(score["awarded"])
                possible = float(score["maximum"])
                if possible <= 0:
                    continue
                max_points += possible
                earned_points += earned
                dimensions = [
                    ("format", question.get("question_type")),
                    ("difficulty", question.get("difficulty")),
                ]
                topic = question.get("topic_code")
                if topic_is_valid(subject, topic):
                    dimensions.append(("topic", topic))
                for dimension, code in dimensions:
                    if not code:
                        continue
                    key = (dimension, str(code))
                    group = groups.setdefault(key, [0.0, 0.0, 0])
                    group[0] += earned
                    group[1] += possible
                    group[2] += 1
            mock_history[subject].append({
                "submitted_at": submitted_at,
                "score": float(scores[subject]),
                "groups": groups,
                "question_count": len(subject_questions),
                "response_count": sum(1 for q in subject_questions if _is_answered(responses.get(str(q.get("question_id"))))),
                "time_used_ratio": min(1.0, elapsed / duration) if elapsed is not None else None,
                "earned_points": earned_points,
                "possible_points": max_points,
            })

    sessions = []
    for raw_session in study_sessions:
        session = dict(raw_session)
        studied_on = _local_date(session.get("studied_on"))
        if studied_on is not None and studied_on < sitting_date:
            sessions.append(session)
    sessions_by_id = {int(session["id"]): session for session in sessions}
    followups_by_session = {}
    for raw_followup in followups:
        followup = dict(raw_followup)
        recorded_on = _local_date(followup.get("recorded_on"))
        session_id = int(followup.get("session_id"))
        if session_id in sessions_by_id and recorded_on is not None and recorded_on < sitting_date:
            followups_by_session.setdefault(session_id, []).append(followup)

    rows = []
    for subject in ("mathematics", "informatics"):
        history = sorted(mock_history[subject], key=lambda item: item["submitted_at"])
        latest = history[-1] if history else None
        recent = history[-3:]
        recent_scores = [item["score"] for item in recent]
        features = {
            "history_mock_count": len(history),
            "latest_mock_score": latest["score"] if latest else None,
            "mean_last_3_mock_scores": round(sum(recent_scores) / len(recent_scores), 6) if recent_scores else None,
            "std_last_3_mock_scores": round(math.sqrt(sum((x - sum(recent_scores) / len(recent_scores)) ** 2 for x in recent_scores) / len(recent_scores)), 6) if recent_scores else None,
            "score_trend_points_per_mock_last_3": _trend(recent_scores),
            "latest_mock_answered_ratio": round(latest["response_count"] / latest["question_count"], 6) if latest and latest["question_count"] else None,
            "latest_mock_time_used_ratio": latest["time_used_ratio"] if latest else None,
            "latest_mock_tagged_points_ratio": _ratio(latest["earned_points"], latest["possible_points"]) if latest else None,
        }
        for dimension in ("format", "difficulty", "topic"):
            codes = set()
            for mock in history:
                codes.update(code for dim, code in mock["groups"] if dim == dimension)
            if dimension == "topic":
                codes.update(code for code, _ in TOPIC_TAXONOMY[subject])
            for code in sorted(codes):
                selected = latest["groups"].get((dimension, code)) if latest else None
                prefix = {"format": "format", "difficulty": "difficulty", "topic": "topic"}[dimension]
                features[f"{prefix}_{code}_accuracy"] = _ratio(selected[0], selected[1]) if selected else None
                features[f"{prefix}_{code}_question_count"] = selected[2] if selected else 0

        cutoff_30d = sitting_date - timedelta(days=30)
        subject_sessions = [s for s in sessions if s.get("subject") == subject and cutoff_30d <= _local_date(s.get("studied_on")) < sitting_date]
        features["study_minutes_last_30d"] = sum(int(s.get("active_minutes") or 0) for s in subject_sessions)
        features["study_sessions_last_30d"] = len(subject_sessions)
        for method in ("retrieval_practice", "spaced_practice", "worked_examples", "video_lesson", "reading_notes", "mixed_practice", "other"):
            features[f"study_minutes_method_{method}_last_30d"] = sum(int(s.get("active_minutes") or 0) for s in subject_sessions if s.get("method") == method)
        selected_session_ids = {int(s["id"]) for s in subject_sessions}
        unseen_counts = [0, 0]
        for session_id in selected_session_ids:
            session = sessions_by_id[session_id]
            if not topic_is_valid(subject, session.get("topic_code")):
                continue
            for followup in followups_by_session.get(session_id, []):
                if not followup.get("unseen_questions") or _local_date(followup.get("recorded_on")) < cutoff_30d:
                    continue
                unseen_counts[0] += int(followup.get("correct_count") or 0)
                unseen_counts[1] += int(followup.get("question_count") or 0)
        features["unseen_followup_accuracy_last_30d"] = _ratio(unseen_counts[0], unseen_counts[1])
        features["unseen_followup_question_count_last_30d"] = unseen_counts[1]
        for topic_code, _ in TOPIC_TAXONOMY[subject]:
            topic_sessions = [s for s in subject_sessions if s.get("topic_code") == topic_code]
            features[f"study_minutes_topic_{topic_code}_last_30d"] = sum(int(s.get("active_minutes") or 0) for s in topic_sessions)
            topic_correct = topic_total = 0
            for session in topic_sessions:
                for followup in followups_by_session.get(int(session["id"]), []):
                    if (followup.get("unseen_questions")
                            and cutoff_30d <= _local_date(followup.get("recorded_on")) < sitting_date):
                        topic_correct += int(followup.get("correct_count") or 0)
                        topic_total += int(followup.get("question_count") or 0)
            features[f"unseen_followup_accuracy_topic_{topic_code}_last_30d"] = _ratio(topic_correct, topic_total)
            features[f"unseen_followup_question_count_topic_{topic_code}_last_30d"] = topic_total

        rows.append({"subject": subject, "features": features})
    return rows


def build_official_result_features(outcome, attempts, study_sessions, followups, secret: str):
    """Attach outcome labels to point-in-time features for research export."""
    sitting_date = outcome["sitting_date"]
    cutoff_at = datetime.combine(sitting_date, time.min, tzinfo=KAZAKHSTAN_TIME)
    pseudonym = student_pseudonym(int(outcome["student_id"]), secret)
    targets = {"mathematics": "mathematics_score", "informatics": "informatics_score"}
    return [
        {
            "feature_version": FEATURE_VERSION,
            "student_pseudonym": pseudonym,
            "sitting_date": sitting_date.isoformat(),
            "feature_cutoff_at": cutoff_at.isoformat(),
            "subject": row["subject"],
            "target_score": int(outcome[targets[row["subject"]]]),
            "features": row["features"],
        }
        for row in build_subject_features(sitting_date, attempts, study_sessions, followups)
    ]
