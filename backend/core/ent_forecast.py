"""UNT profile-score model fitting, evaluation and point-in-time inference."""

import math
import json
import os
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path

from core.ent_dataset import FEATURE_VERSION
from core.ent_topics import TOPIC_TAXONOMY

MODEL_VERSION = "ent-profile-forecast-v1"
SUBJECTS = ("mathematics", "informatics")
ALPHAS = (1.0, 10.0, 100.0)
COVERAGE = 0.90


def _clip(value):
    return max(0.0, min(50.0, float(value)))


def _number(value):
    if isinstance(value, (float, int)) and math.isfinite(value):
        return float(value)
    return None


def feature_names(subject):
    names = [
        "latest_mock_score", "mean_last_3_mock_scores",
        "std_last_3_mock_scores", "score_trend_points_per_mock_last_3",
        "latest_mock_answered_ratio", "latest_mock_time_used_ratio",
        "latest_mock_tagged_points_ratio", "history_mock_count",
        "study_minutes_last_30d", "study_sessions_last_30d",
        "unseen_followup_accuracy_last_30d", "unseen_followup_question_count_last_30d",
    ]
    for code, _ in TOPIC_TAXONOMY[subject]:
        names.extend((f"topic_{code}_accuracy", f"topic_{code}_question_count"))
    return names


def _vector(features, names):
    return [_number(features.get(name)) for name in names]


def _solve(matrix, values):
    """Solve the positive definite ridge normal equations by elimination."""
    a = [list(row) + [value] for row, value in zip(matrix, values)]
    n = len(a)
    for i in range(n):
        pivot = max(range(i, n), key=lambda j: abs(a[j][i]))
        a[i], a[pivot] = a[pivot], a[i]
        if abs(a[i][i]) < 1e-12:
            raise ValueError("Singular regression matrix")
        for j in range(i + 1, n):
            factor = a[j][i] / a[i][i]
            if factor:
                for k in range(i, n + 1):
                    a[j][k] -= factor * a[i][k]
    result = [0.0] * n
    for i in range(n - 1, -1, -1):
        result[i] = (a[i][n] - sum(a[i][j] * result[j] for j in range(i + 1, n))) / a[i][i]
    return result


def fit_ridge(rows, subject, alpha):
    if not rows or alpha <= 0:
        raise ValueError("Ridge requires records and a positive regularization value")
    names = feature_names(subject)
    vectors = [_vector(row["features"], names) for row in rows]
    means, scales = [], []
    for column in zip(*vectors):
        observed = [v for v in column if v is not None]
        mean = statistics.fmean(observed) if observed else 0.0
        scale = math.sqrt(statistics.fmean((v - mean) ** 2 for v in observed)) if observed else 0.0
        means.append(mean)
        scales.append(scale if scale > 1e-9 else 1.0)
    missing_rates = [statistics.fmean(v is None for v in column) for column in zip(*vectors)]
    x = [_standardize(vector, means, scales, missing_rates) for vector in vectors]
    y_mean = statistics.fmean(row["target_score"] for row in rows)
    size = len(x[0])
    matrix = [[sum(row[i] * row[j] for row in x) + (alpha if i == j else 0.0)
               for j in range(size)] for i in range(size)]
    rhs = [sum(row[i] * (record["target_score"] - y_mean) for row, record in zip(x, rows))
           for i in range(size)]
    return {"kind": "ridge", "names": names, "means": means, "scales": scales, "missing_rates": missing_rates,
            "intercept": y_mean, "coefficients": _solve(matrix, rhs), "alpha": alpha}


def _standardize(vector, means, scales, missing_rates):
    # Missing values are imputed with training means. Indicators retain missingness.
    return [(v - mean) / scale if v is not None else 0.0
            for v, mean, scale in zip(vector, means, scales)] + [
                float(v is None) - rate for v, rate in zip(vector, missing_rates)]


def predict(model, features):
    kind = model["kind"]
    latest = _number(features.get("latest_mock_score"))
    if latest is None:
        return None
    if kind == "latest":
        return _clip(latest)
    if kind == "mean3":
        mean = _number(features.get("mean_last_3_mock_scores"))
        return _clip(mean if mean is not None else latest)
    if kind != "ridge":
        raise ValueError("Unknown model kind")
    vector = _standardize(_vector(features, model["names"]), model["means"], model["scales"], model["missing_rates"])
    return _clip(model["intercept"] + sum(v * c for v, c in zip(vector, model["coefficients"])))


def error_metrics(pairs):
    """Pairs contain (prediction, observed score); bias is prediction minus outcome."""
    errors = [prediction - actual for prediction, actual in pairs if prediction is not None]
    if not errors:
        return {"count": 0, "mae": None, "rmse": None, "bias": None, "large_error_rate": None}
    return {"count": len(errors), "mae": round(statistics.fmean(abs(e) for e in errors), 4),
            "rmse": round(math.sqrt(statistics.fmean(e * e for e in errors)), 4),
            "bias": round(statistics.fmean(errors), 4),
            "large_error_rate": round(statistics.fmean(abs(e) >= 10 for e in errors), 4)}


def conformal_radius(errors, coverage=COVERAGE):
    """Finite-sample absolute-residual quantile; None when calibration is too small."""
    values = sorted(abs(e) for e in errors)
    rank = math.ceil((len(values) + 1) * coverage)
    return values[rank - 1] if 0 < rank <= len(values) else None


def interval(score, radius, maximum=50):
    if score is None or radius is None:
        return None
    return [round(max(0.0, score - radius), 1), round(min(float(maximum), score + radius), 1)]


def chronological_partitions(records):
    """Split by sitting date and discard students crossing partition boundaries."""
    dates = sorted({row["sitting_date"] for row in records})
    if len(dates) < 4:
        raise ValueError("At least four distinct sitting dates are required")
    n = len(dates)
    cut1 = max(1, min(n - 3, int(n * 0.55)))
    cut2 = max(cut1 + 1, min(n - 2, int(n * 0.70)))
    cut3 = max(cut2 + 1, min(n - 1, int(n * 0.85)))
    date_group = {day: 0 if i < cut1 else 1 if i < cut2 else 2 if i < cut3 else 3
                  for i, day in enumerate(dates)}
    student_groups = defaultdict(set)
    for row in records:
        student_groups[row["student_pseudonym"]].add(date_group[row["sitting_date"]])
    groups = [[], [], [], []]
    for row in records:
        group = date_group[row["sitting_date"]]
        if len(student_groups[row["student_pseudonym"]]) == 1:
            groups[group].append(row)
    return groups


def train_forecast(records, label_source="student_reported_unverified"):
    """Select on validation, calibrate separately, and report untouched test results."""
    if label_source not in ("student_reported_unverified", "synthetic_fixture_only"):
        raise ValueError("Unsupported label source")
    seen = set()
    valid = []
    for row in records:
        if row.get("feature_version") != FEATURE_VERSION or row.get("subject") not in SUBJECTS:
            raise ValueError("Unsupported feature version or subject")
        date.fromisoformat(row["sitting_date"])
        key = (row["student_pseudonym"], row["sitting_date"], row["subject"])
        if key in seen:
            raise ValueError("Duplicate student, sitting and subject")
        seen.add(key)
        if not isinstance(row["target_score"], (int, float)) or not 0 <= row["target_score"] <= 50:
            raise ValueError("Target scores must be between 0 and 50")
        if _number(row["features"].get("latest_mock_score")) is not None:
            valid.append(row)
    partitions = chronological_partitions(valid)
    artifact = {"model_version": MODEL_VERSION, "feature_version": FEATURE_VERSION,
                "nominal_coverage": COVERAGE, "subjects": {}, "label_source": label_source}
    report = {"partition_counts": [], "excluded_rows": len(records) - sum(map(len, partitions)),
              "label_source": artifact["label_source"], "subjects": {}}
    predictions = {}
    test_predictions = {}
    for subject in SUBJECTS:
        train, validation, calibration, test = [
            [row for row in part if row["subject"] == subject] for part in partitions
        ]
        counts = [len(part) for part in (train, validation, calibration, test)]
        if any(count < minimum for count, minimum in zip(counts, (20, 8, 10, 10))):
            raise ValueError(f"Insufficient disjoint chronological records for {subject}: {counts}")
        report["partition_counts"].append({"subject": subject, "train": counts[0],
                                            "validation": counts[1], "calibration": counts[2], "test": counts[3]})
        candidates = [{"kind": "latest"}, {"kind": "mean3"}]
        candidates += [fit_ridge(train, subject, alpha) for alpha in ALPHAS]
        def metrics(model, rows):
            return error_metrics([(predict(model, r["features"]), r["target_score"]) for r in rows])
        validation_metrics = [metrics(model, validation) for model in candidates]
        best = min(range(len(candidates)), key=lambda i: validation_metrics[i]["mae"])
        best_ridge_index = min(range(2, len(candidates)), key=lambda i: validation_metrics[i]["mae"])
        ridge_final = fit_ridge(train + validation, subject, candidates[best_ridge_index]["alpha"])
        chosen = candidates[best]
        if chosen["kind"] == "ridge":
            chosen = ridge_final
        residuals = [r["target_score"] - predict(chosen, r["features"]) for r in calibration]
        radius = conformal_radius(residuals)
        artifact["subjects"][subject] = {"model": chosen, "radius": radius, "calibration_count": len(residuals)}
        artifact["subjects"][subject]["reference"] = {
            key: {"mean": statistics.fmean(values), "std": statistics.pstdev(values)}
            for key in feature_names(subject)
            if len(values := [v for r in train if (v := _number(r["features"].get(key))) is not None]) >= 2
        }
        test_pairs = [(predict(chosen, r["features"]), r["target_score"]) for r in test]
        coverage = statistics.fmean(abs(p - y) <= radius for p, y in test_pairs) if radius is not None else None
        widths = [bounds[1] - bounds[0] for p, _ in test_pairs if (bounds := interval(p, radius))]
        report["subjects"][subject] = {
            "selected": chosen["kind"], "alpha": chosen.get("alpha"),
            "validation_candidates": [{"kind": c["kind"], "alpha": c.get("alpha"), **m}
                                      for c, m in zip(candidates, validation_metrics)],
            "test": metrics(chosen, test), "test_latest_baseline": metrics({"kind": "latest"}, test),
            "test_mean3_baseline": metrics({"kind": "mean3"}, test),
            "test_ridge": {"alpha": ridge_final["alpha"], **metrics(ridge_final, test)},
            "test_interval_coverage": coverage,
            "test_mean_interval_width": statistics.fmean(widths) if widths else None,
        }
        predictions[subject] = {(r["student_pseudonym"], r["sitting_date"]): (predict(chosen, r["features"]), r["target_score"])
                                for r in calibration}
        test_predictions[subject] = {
            (r["student_pseudonym"], r["sitting_date"]): (predict(chosen, r["features"]), r["target_score"])
            for r in test
        }
    common = set(predictions[SUBJECTS[0]]) & set(predictions[SUBJECTS[1]])
    total_errors = [sum(predictions[s][key][1] - predictions[s][key][0] for s in SUBJECTS) for key in common]
    artifact["total_radius"] = conformal_radius(total_errors)
    artifact["total_calibration_count"] = len(total_errors)
    artifact["calibration_last_date"] = max(r["sitting_date"] for r in partitions[2])
    artifact["evaluation_after"] = max(r["sitting_date"] for part in partitions for r in part)
    common_test = set(test_predictions[SUBJECTS[0]]) & set(test_predictions[SUBJECTS[1]])
    total_pairs = [(sum(test_predictions[s][key][0] for s in SUBJECTS),
                    sum(test_predictions[s][key][1] for s in SUBJECTS)) for key in common_test]
    radius = artifact["total_radius"]
    report["profile_test"] = {**error_metrics(total_pairs),
        "interval_coverage": statistics.fmean(abs(p - y) <= radius for p, y in total_pairs)
            if total_pairs and radius is not None else None}
    return artifact, report


def forecast_subjects(feature_rows, artifact=None):
    """Return a baseline when no fitted artifact is available."""
    compatible = (isinstance(artifact, dict) and artifact.get("model_version") == MODEL_VERSION
                  and artifact.get("feature_version") == FEATURE_VERSION)
    results = {}
    for row in feature_rows:
        subject, features = row["subject"], row["features"]
        entry = artifact.get("subjects", {}).get(subject) if compatible else None
        model = entry["model"] if entry else {"kind": "latest"}
        score = predict(model, features)
        radius = entry.get("radius") if entry else None
        results[subject] = {"score": round(score, 1) if score is not None else None,
                            "interval": interval(score, radius), "method": model["kind"],
                            "calibration_count": entry.get("calibration_count", 0) if entry else 0}
    scores = [results[s]["score"] for s in SUBJECTS]
    total = round(sum(scores), 1) if all(v is not None for v in scores) else None
    return {"subjects": results, "total_score": total,
            "total_interval": interval(total, artifact.get("total_radius") if compatible else None, 100),
            "nominal_coverage": artifact.get("nominal_coverage") if compatible else None,
            "officially_validated": False}


def load_forecast_artifact():
    """Load an explicitly configured local model, or retain the mock baseline."""
    path = os.environ.get("ENT_FORECAST_MODEL_PATH", "").strip()
    if not path:
        return None, "not_configured"
    try:
        artifact = json.loads(Path(path).read_text(encoding="utf-8"))
        if artifact["model_version"] != MODEL_VERSION or artifact["feature_version"] != FEATURE_VERSION:
            return None, "incompatible"
        if artifact.get("label_source") != "student_reported_unverified":
            return None, "incompatible"
        for subject in SUBJECTS:
            model = artifact["subjects"][subject]["model"]
            if model["kind"] not in ("latest", "mean3", "ridge"):
                return None, "incompatible"
            if model["kind"] == "ridge":
                n = len(model["names"])
                if (len(model["means"]) != n or len(model["scales"]) != n
                        or len(model["missing_rates"]) != n or len(model["coefficients"]) != 2 * n):
                    return None, "incompatible"
        return artifact, "loaded"
    except (OSError, ValueError, KeyError, TypeError):
        return None, "unavailable"


def evaluate_later_cohort(records, artifact):
    """Monitor a later labeled cohort without fitting or selecting a model."""
    if artifact.get("model_version") != MODEL_VERSION or artifact.get("feature_version") != FEATURE_VERSION:
        raise ValueError("Incompatible model or feature version")
    cutoff = artifact.get("evaluation_after", artifact["calibration_last_date"])
    report = {"label_source": artifact.get("label_source"), "after": cutoff,
              "note": "Student overlap with the original cohort must be checked separately.", "subjects": {}}
    for subject in SUBJECTS:
        rows = [r for r in records if r.get("subject") == subject and r.get("feature_version") == FEATURE_VERSION
                and r["sitting_date"] > cutoff and _number(r["features"].get("latest_mock_score")) is not None]
        entry = artifact["subjects"][subject]
        pairs = [(predict(entry["model"], r["features"]), r["target_score"]) for r in rows]
        radius = entry.get("radius")
        shifts = {}
        for key, reference in entry.get("reference", {}).items():
            values = [v for r in rows if (v := _number(r["features"].get(key))) is not None]
            if values and reference["std"] > 0:
                shifts[key] = {"count": len(values),
                               "standardized_mean_shift": round((statistics.fmean(values) - reference["mean"]) / reference["std"], 4)}
        report["subjects"][subject] = {
            **error_metrics(pairs),
            "interval_coverage": statistics.fmean(abs(p - y) <= radius for p, y in pairs)
                if pairs and radius is not None else None,
            "feature_shifts": shifts,
        }
    return report
