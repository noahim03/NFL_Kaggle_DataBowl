"""Rebuild the WR study from the official input files."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import time

import pandas as pd

from .data import build_features, find_data_dir
from .direction import run_direction_audit
from .figures import make_figures
from .modeling import run_models
from .reporting import write_report
from .validation import run_validation
from .review import run_review
from .robustness import run_robustness


def aggregate_evidence(work, features, validation, models, robustness):
    """Keep the evidence behind the article available after notebook cleanup.

    Only named aggregate summaries enter this file. Player rows, folds, paths
    and track caches stay in the private local workspace.
    """
    evidence = {"extraction": features, "validation": validation,
                "evaluation": models, "robustness": robustness}
    for folder in ["models", "sensitivity_no_game_geometry"]:
        evidence[folder] = {}
        for table in ["model_metrics", "model_improvements", "class_holdout_metrics",
                      "class_holdout_improvements"]:
            df = pd.read_csv(work / "outputs" / folder / f"{table}.csv")
            if {"game_id", "nfl_id", "play_id", "display_name"}.intersection(df.columns):
                raise ValueError("Individual records may not be included in aggregate evidence.")
            evidence[folder][table] = df.to_dict("records")
    destination = work / "outputs/diagnostics/aggregate_evidence.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n")


def run_study(data_dir=None, work_dir=Path("."), *, seed=2027, force=False):
    """Run extraction, checks, grouped evaluation, sensitivity and reporting.

    Only the filtered raw-frame cache is reused, after input hashes and route
    keys match. Features, fits and figures are always rebuilt. The sensitivity
    removes all NFL cut-execution covariates, keeping outcomes and folds fixed.
    """
    start = time.monotonic()
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    source = find_data_dir(data_dir)
    print("Extracting and auditing Combine/NFL movement...", flush=True)
    features = build_features(source, work, force=force)
    validation = run_validation(work, seed=seed)
    plays = pd.read_parquet(work / "data/derived/analysis_plays.parquet")
    print("Fitting models with held-out players...", flush=True)
    models = run_models(plays, work / "outputs/models", seed=seed, check_uncentered=True)
    print("Checking sensitivity to NFL geometry adjustment...", flush=True)
    omitted = ["game_entry_speed", "game_turn_angle", "break_depth"]
    sensitivity = run_models(plays.drop(columns=omitted),
                             work / "outputs/sensitivity_no_game_geometry", seed=seed)
    # Fixed empty feature columns in the shared preprocessor are constants;
    # their centered contribution is zero. No outcome/sample is changed.
    sensitivity["omitted_nfl_covariates"] = omitted
    sensitivity["status_note"] = "Post-review sensitivity; specified after first primary results."
    (work / "outputs/sensitivity_no_game_geometry/model_summary.json").write_text(
        json.dumps(sensitivity, indent=2, allow_nan=False) + "\n")
    print("Running fixed robustness checks and building movement review...", flush=True)
    robustness = run_robustness(work, seed=seed)
    review = run_review(work)
    run_direction_audit(work, seed=seed)
    aggregate_evidence(work, features, validation, models, robustness)
    print("Drawing eight figures and writing the report...", flush=True)
    figures = make_figures(work)
    report = write_report(work, figures)
    versions = {name: importlib.metadata.version(name) for name in
                ["numpy", "pandas", "scipy", "scikit-learn", "matplotlib", "pyarrow"]}
    code_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in sorted(Path(__file__).parent.glob("*.py"))}
    summary = {"seed": seed, "python": platform.python_version(),
               "versions": versions, "code_sha256": code_hashes,
               "algorithm": features["algorithm"], "model_status": models["status"],
               "samples": validation["samples"], "report": report,
               "robustness_status": robustness["status"], "review": review,
               "elapsed_seconds": round(time.monotonic() - start, 1),
               "publication": "Manual publication by the user; no publishing action requested."}
    (work / "outputs/run_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(f"Complete: {report['words']} words, {report['figures']} figures.", flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, help="Directory containing the eight required official CSVs")
    parser.add_argument("--work-dir", type=Path, default=Path("."), help="Writable output root")
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--force", action="store_true", help="Rescan raw NFL CSVs instead of using a verified frame cache")
    args = parser.parse_args()
    run_study(args.data_dir, args.work_dir, seed=args.seed, force=args.force)


if __name__ == "__main__":
    main()
