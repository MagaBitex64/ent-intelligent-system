"""Train from the approved diploma JSON export. Run from backend/."""

import argparse
import json
from pathlib import Path

from core.ent_forecast import train_forecast


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="Local diploma dataset JSON export")
    parser.add_argument("--model", type=Path, required=True, help="Output model JSON")
    parser.add_argument("--report", type=Path, required=True, help="Output evaluation JSON")
    args = parser.parse_args()
    if len({p.resolve() for p in (args.dataset, args.model, args.report)}) != 3:
        parser.error("Dataset, model and report paths must be different")
    try:
        data = json.loads(args.dataset.read_text(encoding="utf-8"))
        if data.get("capped"):
            parser.error("Export was capped. Obtain a complete approved cohort before training.")
        if data.get("label_source") != "student_reported_unverified":
            parser.error("Expected the application export with its label source.")
        model, report = train_forecast(data["records"])
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.error(str(exc))
    args.model.write_text(json.dumps(model, ensure_ascii=True, allow_nan=False, indent=2), encoding="utf-8")
    args.report.write_text(json.dumps(report, ensure_ascii=True, allow_nan=False, indent=2), encoding="utf-8")
    print(f"Model written to {args.model}; evaluation written to {args.report}")


if __name__ == "__main__":
    main()
