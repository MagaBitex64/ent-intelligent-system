"""Run an isolated synthetic UNT forecast demonstration without a database."""

import argparse
import json
import random
from datetime import date, datetime, time, timedelta, timezone
from html import escape
from pathlib import Path

from core.ent_dataset import FEATURE_VERSION, build_official_result_features, build_subject_features
from core.ent_forecast import evaluate_later_cohort, forecast_subjects, train_forecast
from core.ent_preparation import build_preparation_plan
from core.ent_topics import TOPIC_TAXONOMY

SOURCE = "synthetic_fixture_only"
SUBJECTS = ("mathematics", "informatics")


def make_student(rng, student_id, sitting):
    """Create fictional, in-memory events. Nothing is written to the application DB."""
    skill = {subject: rng.uniform(0.28, 0.88) for subject in SUBJECTS}
    topic_skill = {code: rng.uniform(-0.18, 0.18) for subject in SUBJECTS
                   for code, _ in TOPIC_TAXONOMY[subject]}
    attempts, sessions, followups = [], [], []
    for mock_index, days_before in enumerate((24, 14, 4)):
        submitted = datetime.combine(sitting - timedelta(days=days_before), time(16), tzinfo=timezone.utc)
        questions, points, responses, scores = [], {}, {}, {}
        for subject in SUBJECTS:
            score = 0
            for index in range(40):
                code, _ = rng.choice(TOPIC_TAXONOMY[subject])
                level = rng.choices(("A", "B", "C"), (5, 3, 2))[0]
                kind = "single_choice" if index < 25 else "context" if index < 30 else "matching" if index < 35 else "multi_choice"
                maximum = 1 if index < 30 else 2
                probability = max(0.03, min(0.97, skill[subject] + topic_skill[code]
                                           + mock_index * 0.012 + {"A": 0.10, "B": 0, "C": -0.13}[level]))
                awarded = sum(rng.random() < probability for _ in range(maximum))
                qid = len(questions) + 1
                questions.append({"question_id": qid, "subject": subject, "topic_code": code,
                                  "difficulty": level, "question_type": kind})
                points[str(qid)] = {"awarded": awarded, "maximum": maximum}
                responses[str(qid)] = {"selected_option_id": 1} if rng.random() < 0.92 else {}
                score += awarded
            scores[subject] = score
        # The feature builder accepts eligible mock-shaped events. These are
        # fictional fixtures only and are never sent to the application.
        attempts.append({"status": "submitted", "combination": "infmat", "is_synthetic": False,
                         "submitted_at": submitted, "started_at": submitted - timedelta(seconds=11000),
                         "deadline_at": submitted + timedelta(seconds=3400),
                         "snapshot": {"exam_mode": "full", "questions": questions},
                         "scores_by_subject": scores, "question_scores": {"points": points},
                         "responses": responses, "absence_seconds": 0})
    for subject_index, subject in enumerate(SUBJECTS):
        for i in range(3):
            session_id = student_id * 100 + subject_index * 10 + i
            studied = sitting - timedelta(days=20 - i * 6)
            code, _ = rng.choice(TOPIC_TAXONOMY[subject])
            method = rng.choice(("retrieval_practice", "spaced_practice", "worked_examples"))
            sessions.append({"id": session_id, "subject": subject, "topic_code": code,
                             "method": method, "active_minutes": rng.randint(20, 70), "studied_on": studied})
            followups.append({"session_id": session_id, "recorded_on": studied + timedelta(days=1),
                              "unseen_questions": True, "question_count": 10,
                              "correct_count": sum(rng.random() < skill[subject] for _ in range(10))})
    outcome = {"student_id": student_id, "sitting_date": sitting}
    for subject in SUBJECTS:
        probability = max(0.01, min(0.99, skill[subject] + rng.gauss(0.02, 0.04)))
        outcome[f"{subject}_score"] = sum(rng.random() < probability for _ in range(50))
    return outcome, attempts, sessions, followups


def make_cohort(rng, start, count):
    records, example = [], None
    for student_id in range(start, start + count):
        sitting = date(2024, 1, 1) + timedelta(days=student_id)
        outcome, attempts, sessions, followups = make_student(rng, student_id, sitting)
        records.extend(build_official_result_features(outcome, attempts, sessions, followups, "fixture-only"))
        example = (outcome, attempts, sessions, followups)
    return {"feature_version": FEATURE_VERSION, "label_source": SOURCE, "capped": False,
            "records": records}, example


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf-8")


def write_demo_page(path, report, forecast, plan, outcome):
    def e(value):
        return escape(str(value))

    rows = []
    for subject in SUBJECTS:
        result = report["subjects"][subject]
        prediction = forecast["subjects"][subject]
        label = {"mathematics": "Математика", "informatics": "Информатика"}[subject]
        rows.append(f"<tr><td>{e(label)}</td><td>{e(result['selected'])}</td>"
                    f"<td>{e(result['test']['mae'])}</td><td>{e(result['test']['rmse'])}</td>"
                    f"<td>{e(prediction['score'])} / 50</td><td>{e(outcome[subject + '_score'])} / 50</td></tr>")
    blocks = "".join(f"<li>{e(b['label'])} - {e(b['minutes'])} min "
                     f"({e(b['activity'])})</li>" for b in plan["blocks"])
    html = f"""<!doctype html>
<html lang="ru"><meta charset="utf-8"><title>Демонстрация прогноза ЕНТ</title>
<style>
body {{font: 16px/1.5 system-ui, sans-serif; color:#17202a; background:#fff; max-width:900px; margin:40px auto; padding:0 20px}}
table {{border-collapse:collapse; width:100%}} th,td {{border:1px solid #aaa; padding:8px; text-align:left}}
.notice {{border:2px solid #333; padding:12px}} h2 {{margin-top:28px}}
</style>
<h1>Демонстрация прогноза ЕНТ</h1>
<p class="notice"><strong>Только синтетические данные.</strong> Ученики, пробники и результаты вымышлены.
Эти показатели не подтверждают точность на реальном ЕНТ.</p>
<h2>Тестовая выборка и пример ученика</h2>
<table><thead><tr><th>Предмет</th><th>Модель</th><th>MAE</th><th>RMSE</th>
<th>Прогноз</th><th>Вымышленный результат</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<p>Прогноз профильной пары: <strong>{e(forecast['total_score'])} / 100</strong>.
Интервал: {e(forecast['total_interval'])}.</p>
<h2>Пример плана подготовки</h2>
<p>Доступное время: {e(plan['available_minutes'])} мин. Цель: 70 / 100.</p>
<ul>{blocks}</ul>
<p>Приоритеты рассчитаны по пробникам. Оптимальность плана не проверена.</p>
</html>"""
    path.write_text(html, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[2] / "output/synthetic-forecast")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rng = random.Random(202602)
    cohort, _ = make_cohort(rng, 1, 160)
    later, example = make_cohort(rng, 161, 40)
    model, report = train_forecast(cohort["records"], label_source=SOURCE)
    monitoring = evaluate_later_cohort(later["records"], model)
    outcome, attempts, sessions, followups = example
    features = build_subject_features(outcome["sitting_date"], attempts, sessions, followups)
    forecast = forecast_subjects(features, model)
    plan = build_preparation_plan(features, sessions, followups, outcome["sitting_date"], 90, forecast, 70)
    write_json(args.output / "synthetic-dataset.json", cohort)
    write_json(args.output / "synthetic-later-dataset.json", later)
    write_json(args.output / "synthetic-model.json", model)
    write_json(args.output / "synthetic-evaluation.json", report)
    write_json(args.output / "synthetic-monitoring.json", monitoring)
    write_json(args.output / "synthetic-student-plan.json", {"label_source": SOURCE, "forecast": forecast,
               "plan": plan, "fictional_target_scores": {s: outcome[f"{s}_score"] for s in SUBJECTS}})
    write_demo_page(args.output / "synthetic-demo.html", report, forecast, plan, outcome)
    lines = ["SYNTHETIC DEMONSTRATION ONLY", "No real students or official outcomes were used.",
             "No application database was accessed.", "", "Held-out synthetic test results:"]
    for subject in SUBJECTS:
        result = report["subjects"][subject]
        lines.append(f"{subject}: selected={result['selected']}, count={result['test']['count']}, "
                     f"MAE={result['test']['mae']}, RMSE={result['test']['rmse']}, "
                     f"interval coverage={result['test_interval_coverage']}")
    lines += [f"Profile test: {report['profile_test']}",
              f"Example profile estimate: {forecast['total_score']}/100",
              f"Example profile interval: {forecast['total_interval']}",
              f"Example study blocks: {len(plan['blocks'])}, total minutes: {sum(b['minutes'] for b in plan['blocks'])}",
              "These metrics demonstrate execution only and do not measure real UNT accuracy.",
              "The application refuses synthetic model artifacts."]
    summary = "\n".join(lines) + "\n"
    (args.output / "SUMMARY.txt").write_text(summary, encoding="utf-8")
    print(summary)
    print(f"Files written to {args.output}")


if __name__ == "__main__":
    main()
