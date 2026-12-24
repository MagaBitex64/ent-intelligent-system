"""Transparent study planning from observed evidence, without causal gain claims."""

from datetime import timedelta

from core.ent_forecast import SUBJECTS
from core.ent_topics import TOPIC_TAXONOMY

METHODS = ("retrieval_practice", "spaced_practice", "worked_examples", "video_lesson",
           "reading_notes", "mixed_practice", "other")


def build_preparation_plan(feature_rows, sessions, followups, as_of, available_minutes, forecast, target=None):
    if not 15 <= available_minutes <= 240:
        raise ValueError("Available study time must be between 15 and 240 minutes")
    if target is not None and not 0 <= target <= 100:
        raise ValueError("Target must be between 0 and 100")
    features = {row["subject"]: row["features"] for row in feature_rows}
    observed, unknown = [], []
    for subject in SUBJECTS:
        for order, (code, label) in enumerate(TOPIC_TAXONOMY[subject]):
            accuracy = features[subject].get(f"topic_{code}_accuracy")
            count = features[subject].get(f"topic_{code}_question_count", 0)
            item = {"subject": subject, "topic_code": code, "label": label,
                    "observed_accuracy": accuracy, "question_count": count}
            if accuracy is None or not count:
                unknown.append((order, subject, item))
            else:
                observed.append((accuracy, -count, order, subject, item))
    observed.sort(key=lambda item: item[:-1])
    unknown.sort(key=lambda item: (item[0], item[1]))
    candidates = [item[-1] for item in observed] + [item[-1] for item in unknown]
    block_count = min(4, available_minutes // 15, len(candidates))
    base, extra = divmod(available_minutes, block_count)
    blocks = []
    for i, topic in enumerate(candidates[:block_count]):
        diagnostic = topic["observed_accuracy"] is None or not topic["question_count"]
        blocks.append({**topic, "minutes": base + int(i < extra),
                       "activity": "diagnostic" if diagnostic else "retrieval_practice",
                       "followup": "Check with new questions and revisit the topic later."})

    cutoff = as_of - timedelta(days=30)
    recent_sessions = {int(s["id"]): s for s in sessions
                       if cutoff <= s["studied_on"] < as_of and s["subject"] in SUBJECTS}
    method_stats = {method: {"sessions": 0, "minutes": 0, "unseen_correct": 0, "unseen_questions": 0}
                    for method in METHODS}
    for session in recent_sessions.values():
        if session["method"] in method_stats:
            stats = method_stats[session["method"]]
            stats["sessions"] += 1
            stats["minutes"] += int(session["active_minutes"] or 0)
    for followup in followups:
        session = recent_sessions.get(int(followup["session_id"]))
        if (session and session["method"] in method_stats and followup["unseen_questions"]
                and cutoff <= followup["recorded_on"] < as_of):
            stats = method_stats[session["method"]]
            stats["unseen_correct"] += int(followup["correct_count"] or 0)
            stats["unseen_questions"] += int(followup["question_count"] or 0)
    for stats in method_stats.values():
        n = stats["unseen_questions"]
        stats["observed_accuracy"] = round(stats["unseen_correct"] / n, 4) if n else None

    # Compare first and last unseen checks for a topic and method. These
    # observations are not estimates of the causal effect of a method.
    checks = {}
    for followup in followups:
        session = recent_sessions.get(int(followup["session_id"]))
        if (not session or not followup["unseen_questions"] or session["method"] not in method_stats
                or not cutoff <= followup["recorded_on"] < as_of
                or not any(code == session["topic_code"] for code, _ in TOPIC_TAXONOMY[session["subject"]])):
            continue
        key = (session["subject"], session["topic_code"], session["method"])
        day = followup["recorded_on"]
        daily = checks.setdefault(key, {}).setdefault(day, [0, 0])
        daily[0] += int(followup["correct_count"] or 0)
        daily[1] += int(followup["question_count"] or 0)
    trends = []
    for (subject, code, method), days in checks.items():
        dates = sorted(day for day, counts in days.items() if counts[1] > 0)
        if len(dates) < 2:
            continue
        first, last = dates[0], dates[-1]
        minutes = sum(int(s["active_minutes"] or 0) for s in recent_sessions.values()
                      if s["subject"] == subject and s["topic_code"] == code and s["method"] == method
                      and first < s["studied_on"] <= last)
        if not minutes:
            continue
        first_rate = days[first][0] / days[first][1]
        last_rate = days[last][0] / days[last][1]
        label = next(label for topic_code, label in TOPIC_TAXONOMY[subject] if topic_code == code)
        trends.append({"subject": subject, "topic_code": code, "label": label, "method": method,
                       "first_questions": days[first][1], "last_questions": days[last][1],
                       "active_minutes_between_checks": minutes,
                       "observed_percentage_points_per_hour": round((last_rate - first_rate) * 100 * 60 / minutes, 2)})

    readiness = "target_not_set"
    if target is not None:
        bounds = forecast.get("total_interval")
        score = forecast.get("total_score")
        if score is None:
            readiness = "insufficient_data"
        elif not bounds:
            readiness = "baseline_only"
        elif bounds[0] >= target:
            readiness = "interval_above_target"
        elif bounds[1] < target:
            readiness = "interval_below_target"
        else:
            readiness = "interval_overlaps_target"
    return {"blocks": blocks, "available_minutes": available_minutes,
            "strongest_observed_topics": [item[-1] for item in sorted(observed, key=lambda item: (-item[0], *item[1:-1]))[:3]],
            "weakest_observed_topics": [item[-1] for item in observed[:3]],
            "method_trends": sorted(trends, key=lambda item: (item["subject"], item["topic_code"], item["method"])),
            "method_observations": method_stats, "target": target, "readiness": readiness,
            "planning_method": "Observed topic accuracy, then diagnostic topics. Time is divided equally.",
            "mock_guidance": "Complete a full mock to establish a baseline." if not any(
                f.get("history_mock_count", 0) for f in features.values()) else
                "Use a new full mock after reviewing the plan to update the estimate.",
            "limitations": "Method observations do not establish causal gains or an optimal study schedule."}
