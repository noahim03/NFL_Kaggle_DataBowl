"""Descriptive measurement checks, kept separate from predictive evaluation.

The Combine cohort, rather than repeated NFL routes, is the unit for drill
associations. These checks do not select a metric, tune a model or establish
causation. No official dash time is reconstructed from the sensor clock.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

PRIMARY = "combine_exit_distance_05"
TRADITIONAL = ("forty", "ten_yd_split", "three_cone", "short_shuttle")
ALTERNATIVES = ("combine_exit_distance_03", "combine_exit_distance_07",
                "combine_exit_distance_05_early", "combine_exit_distance_05_late")


def pair_association(frame: pd.DataFrame, x: str, y: str) -> dict:
    """Complete finite pairs only; constant/insufficient samples have no rho."""
    pair = frame.reindex(columns=[x, y]).apply(pd.to_numeric, errors="coerce")
    pair = pair.replace([np.inf, -np.inf], np.nan).dropna()
    status = "ok"
    rho = None
    if len(pair) < 3:
        status = "insufficient_pairs"
    elif pair.nunique().min() < 2:
        status = "constant_values"
    else:
        rho = float(spearmanr(pair.iloc[:, 0], pair.iloc[:, 1]).statistic)
    return {"x": x, "y": y, "n_players": len(pair), "spearman_rho": rho,
            "status": status}


def repeat_pairs(attempts: pd.DataFrame) -> pd.DataFrame:
    """First two usable chronological attempts; never pair different players."""
    columns = ["nfl_id", "first_event_id", "second_event_id", "first_progress_yd",
               "second_progress_yd", "difference_yd", "absolute_difference_yd"]
    usable = attempts.loc[attempts.qc_status.eq("ok")].copy()
    usable["exit_distance_05"] = pd.to_numeric(usable.exit_distance_05, errors="coerce")
    usable = usable[np.isfinite(usable.exit_distance_05)]
    if usable.duplicated(["nfl_id", "event_id"]).any():
        raise ValueError("Duplicate Combine player/attempt keys in repeatability check.")
    usable["_timestamp"] = pd.to_datetime(usable.break_timestamp, format="ISO8601",
                                          utc=True, errors="coerce")
    if usable["_timestamp"].isna().any():
        raise ValueError("Valid Combine attempts require timestamps for chronological pairing.")
    rows = []
    for player, group in usable.groupby("nfl_id", sort=True):
        if len(group) < 2:
            continue
        first, second = group.sort_values(["_timestamp", "event_id"]).iloc[:2].to_dict("records")
        delta = second["exit_distance_05"] - first["exit_distance_05"]
        rows.append({"nfl_id": player, "first_event_id": first["event_id"],
                     "second_event_id": second["event_id"],
                     "first_progress_yd": first["exit_distance_05"],
                     "second_progress_yd": second["exit_distance_05"],
                     "difference_yd": delta, "absolute_difference_yd": abs(delta)})
    return pd.DataFrame(rows, columns=columns)


def _finite(frame, columns):
    return np.isfinite(frame.loc[:, columns].apply(pd.to_numeric, errors="coerce")).all(axis=1)


def _counts(frame, columns):
    return frame.groupby(columns, dropna=False, observed=True).agg(
        players=("nfl_id", "nunique"), routes=("nfl_id", "size")).reset_index()


def _distribution(series):
    values = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    if not len(values):
        return {"n": 0, "minimum": None, "q25": None, "median": None,
                "q75": None, "maximum": None, "mean": None, "sd": None}
    return {"n": len(values), "minimum": float(values.min()),
            "q25": float(values.quantile(.25)), "median": float(values.median()),
            "q75": float(values.quantile(.75)), "maximum": float(values.max()),
            "mean": float(values.mean()), "sd": float(values.std()) if len(values) > 1 else None}


def _before_endpoint(lag: pd.Series, endpoint: float = 0.5) -> dict:
    """Use the recorded 10 Hz lag. A release exactly at the endpoint is separate."""
    n = len(lag)
    count = int(lag.lt(endpoint).sum())
    return {"routes": n, "before_endpoint": count,
            "share_before_endpoint": count / n if n else None}


def _release_group(routes: pd.DataFrame, rng: np.random.Generator, draws: int) -> dict:
    lag = routes.throw_after_break
    # Resample complete receiver clusters. Summing successes and route counts
    # before division preserves the route-level estimand despite unequal volume.
    clusters = lag.lt(0.5).groupby(routes.nfl_id, sort=True, observed=True).agg(["sum", "size"])
    low = high = None
    if len(clusters) >= 2:
        indices = rng.integers(len(clusters), size=(draws, len(clusters)))
        rates = (clusters["sum"].to_numpy(dtype=int)[indices].sum(axis=1) /
                 clusters["size"].to_numpy(dtype=int)[indices].sum(axis=1))
        low, high = np.quantile(rates, [0.025, 0.975]).tolist()
    return {
        **_before_endpoint(lag),
        "players": len(clusters),
        "unique_plays": len(routes[["game_id", "play_id"]].drop_duplicates()),
        "before_midpoint": int(lag.lt(0).sum()),
        "during_window": int((lag.ge(0) & lag.lt(0.5)).sum()),
        "at_endpoint": int(lag.eq(0.5).sum()),
        "after_endpoint": int(lag.gt(0.5).sum()),
        "ci_low": low, "ci_high": high,
        "equal_player_share": (float((clusters["sum"] / clusters["size"]).mean())
                               if len(clusters) else None),
        "complete_movement": _before_endpoint(lag.loc[routes.complete_movement]),
        "thresholds": {str(s): _before_endpoint(lag, s) for s in (0.4, 0.6)},
        "by_season": {str(int(season)): _before_endpoint(group.throw_after_break)
                      for season, group in routes.groupby("season", sort=True, observed=True)},
    }


def release_timing_audit(separation: pd.DataFrame, movement: pd.DataFrame, *,
                         seed: int = 2027, bootstrap_draws: int = 2000) -> dict:
    """Describe release timing in the exact modeled separation sample.

    The supplied target flag is a descriptive grouping only. The primary clock
    ends 0.5 s after the detected midpoint, even if movement tracking ends early.
    An additional calculation requires a complete movement window on that route.
    Several WR routes can come from one play, so report both denominators.
    """
    keys = ["game_id", "play_id", "nfl_id"]
    if not isinstance(bootstrap_draws, (int, np.integer)) or bootstrap_draws < 1:
        raise ValueError("bootstrap_draws must be a positive integer.")
    if "target" not in separation or not separation.target.map(
            lambda value: isinstance(value, (bool, np.bool_))).all():
        raise ValueError("Every timed route needs a nonmissing boolean target flag.")
    for sample in (movement, separation):
        if sample[keys].isna().any().any() or sample.duplicated(keys).any():
            raise ValueError("Release audit requires unique, complete game/play/player keys.")
    if separation.season.isna().any() or not np.isfinite(
            separation.throw_after_break.to_numpy(dtype=float, na_value=np.nan)).all():
        raise ValueError("Every timed route needs a season and a finite throw lag.")
    complete = pd.MultiIndex.from_frame(separation[keys]).isin(pd.MultiIndex.from_frame(movement[keys]))
    timed = separation.assign(complete_movement=complete)
    rng = np.random.default_rng(seed)
    return {
        "scope": "Descriptive split by supplied target status within the separation sample. "
                 "One observation per receiver route. A play can contribute to both groups.",
        "clock": "Release lag in seconds from the turn midpoint. During is [0, 0.5). "
                 "Before endpoint includes negative lags and excludes exactly 0.5 s. "
                 "Thresholds move only the endpoint by one frame in either direction.",
        "interval": "95% percentile interval for the route share, resampling whole receivers "
                    "within each group. Shared games and turn-detection uncertainty are omitted. "
                    "Equal-player share averages receiver rates separately.",
        "seed": int(seed), "bootstrap_draws": int(bootstrap_draws),
        "movement_sacks": int(movement.pass_result.eq("S").sum()),
        "movement_scrambles": int(movement.pass_result.eq("R").sum()),
        "movement_and_separation": int(complete.sum()),
        "targeted": _release_group(timed.loc[timed.target.eq(True)], rng, bootstrap_draws),
        "untargeted": _release_group(timed.loc[timed.target.eq(False)], rng, bootstrap_draws),
    }


def run_validation(work_dir: Path, *, seed=2027) -> dict:
    """Write measurement, coverage and QC summaries from computed artifacts."""
    work = Path(work_dir)
    derived = work / "data/derived"
    out = work / "outputs/validation"
    out.mkdir(parents=True, exist_ok=True)
    cohort = pd.read_csv(derived / "cohort.csv")
    attempts = pd.read_csv(derived / "combine_attempts.csv")
    dash = pd.read_csv(derived / "dash_attempts.csv")
    plays = pd.read_parquet(derived / "analysis_plays.parquet")
    audit = pd.read_csv(derived / "game_cut_audit.csv")
    if cohort.nfl_id.isna().any() or cohort.nfl_id.duplicated().any():
        raise ValueError("Combine cohort must have exactly one identified row per player.")
    if plays.duplicated(["game_id", "play_id", "nfl_id"]).any():
        raise ValueError("Analysis plays contain duplicate game/play/player keys.")

    associations = [pair_association(cohort, name, PRIMARY) for name in TRADITIONAL]
    associations += [pair_association(cohort, "combine_entry_speed", PRIMARY),
                     pair_association(cohort, "combine_turn_angle", PRIMARY),
                     pair_association(cohort, "forty", "dash_peak_speed")]
    pd.DataFrame(associations).to_csv(out / "traditional_associations.csv", index=False)
    sensitivity = [pair_association(cohort, PRIMARY, name) for name in ALTERNATIVES]
    pd.DataFrame(sensitivity).to_csv(out / "measurement_sensitivity.csv", index=False)
    repeats = repeat_pairs(attempts)
    repeats.to_csv(out / "repeat_attempt_pairs.csv", index=False)
    repeat_association = pair_association(repeats, "first_progress_yd", "second_progress_yd")

    shared = [PRIMARY, "combine_entry_speed", "combine_turn_angle"]
    movement = plays.loc[_finite(plays, shared + ["game_exit_distance_05"])]
    separation = plays.loc[_finite(plays, shared + ["separation_at_pass_forward", "throw_after_break"])]
    samples = {"usable_cuts": plays, "movement": movement, "separation": separation}
    coverage = []
    route_counts = []
    sample_summary = {}
    for name, sample in samples.items():
        count = sample.groupby("nfl_id").size().rename("routes").reset_index()
        count.insert(0, "sample", name)
        route_counts.append(count)
        by_group = _counts(sample, ["draft_year", "season", "experience_year"])
        by_group.insert(0, "sample", name)
        coverage.append(by_group)
        sample_summary[name] = {"players": int(sample.nfl_id.nunique()), "routes": len(sample),
                                "routes_per_player": _distribution(count.routes)}
    pd.concat(coverage, ignore_index=True).to_csv(out / "coverage_by_year_experience.csv", index=False)
    pd.concat(route_counts, ignore_index=True).to_csv(out / "routes_per_player.csv", index=False)
    class_rows = []
    for year, group in cohort.groupby("draft_year", sort=True):
        row = {"draft_year": int(year), "combine_players": len(group),
               "usable_combine_players": int(np.isfinite(group[PRIMARY]).sum())}
        for name, sample in samples.items():
            subset = sample[sample.draft_year.eq(year)]
            row[f"{name}_players"] = int(subset.nfl_id.nunique())
            row[f"{name}_routes"] = len(subset)
        class_rows.append(row)
    pd.DataFrame(class_rows).to_csv(out / "coverage_by_draft_year.csv", index=False)

    valid = attempts.loc[attempts.qc_status.eq("ok")]
    attempt_counts = valid.groupby("nfl_id").size()
    summary = {
        "scope": "Descriptive measurement checks; no metric or model selected using these results.",
        "combine_players": len(cohort), "combine_attempts": len(attempts),
        "primary_progress_yd": _distribution(cohort[PRIMARY]),
        "traditional_associations": associations, "measurement_sensitivity": sensitivity,
        "repeat_attempts": {
            "paired_players": len(repeats),
            "players_with_more_than_two_attempts": int(attempt_counts.gt(2).sum()),
            "spearman_rho": repeat_association["spearman_rho"],
            "status": repeat_association["status"],
            "absolute_difference_yd": _distribution(repeats.absolute_difference_yd),
            "signed_second_minus_first_yd": _distribution(repeats.difference_yd),
            "caveat": "First two chronological valid attempts only. Small, selected repeat sample; agreement is descriptive and does not establish general test-retest reliability."
        },
        "samples": sample_summary,
        "release_timing": release_timing_audit(separation, movement, seed=seed),
        "qc": {"combine": {str(k): int(v) for k, v in attempts.qc_status.value_counts().items()},
               "dash": {str(k): int(v) for k, v in dash.qc_status.value_counts().items()},
               "nfl": {str(k): int(v) for k, v in audit.qc_status.value_counts().items()}},
        "dash_caveat": "Sensor peak speed is a sanity check against official 40 time. The tracking files do not identify the official laser start/finish clock; observed track duration is not an estimate of official 40 time.",
        "sensitivity_caveat": "Rank stability across windows or one-frame anchor shifts is measurement sensitivity, not evidence of NFL predictive value.",
    }
    (out / "validation_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    return summary
