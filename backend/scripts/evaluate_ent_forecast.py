"""Evaluate a frozen model on a later approved dataset export."""

import argparse
import json
from pathlib import Path

from core.ent_forecast import evaluate_later_cohort


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    if len({p.resolve() for p in (args.dataset, args.model, args.report)}) != 3:
        parser.error("Dataset, model and report paths must be different")
    try:
        dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
        model = json.loads(args.model.read_text(encoding="utf-8"))
        if dataset.get("capped") or dataset.get("label_source") != "student_reported_unverified":
            parser.error("Expected a complete application export")
        report = evaluate_later_cohort(dataset["records"], model)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    args.report.write_text(json.dumps(report, ensure_ascii=True, allow_nan=False, indent=2), encoding="utf-8")
    print(f"Evaluation written to {args.report}")


if __name__ == "__main__":
    main()
