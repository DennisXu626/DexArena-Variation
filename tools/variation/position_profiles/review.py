"""Read the checked fixed requests supplied with each family PR."""
import csv
import json
from pathlib import Path


def evidence_directory(family):
    return Path(__file__).resolve().parents[3] / "docs/variation/position_profiles" / family


def select_point(args, parser):
    if args.case is not None:
        if args.point is not None:
            parser.error("Choose one of --case and --point")
        # Keep the historical alias replayable without counting the same pose twice.
        if args.family == "furniture" and args.stage == "InsertRail" and args.case == "furniture-insert-far-717":
            args.case = "stage-rail"
        with (evidence_directory(args.family) / "operator_points.csv").open(encoding="utf-8", newline="") as f:
            row = next((r for r in csv.DictReader(f) if r["case"] == args.case and r["stage"] == args.stage
                        and args.profile in r["profiles"].split()), None)
        if row is None:
            parser.error(f"No review case {args.case!r} for {args.family} {args.profile} {args.stage}")
        args.point = json.loads(row["point_json"])
        if args.seed is None:
            args.seed = int(row["seed"])
    if args.seed is None:
        args.seed = 17
