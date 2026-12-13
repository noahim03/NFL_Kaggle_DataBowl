"""Audit the two NFL turn directions using frozen player-held-out predictions."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

from .data import KEYS, SPEED_OUT_NAMES
from .modeling import GEOMETRY, OUTCOMES, SENSOR, _bootstrap_difference, _player_errors
from .tracking import prepare_track


def _combine_reference(attempts, frames):
    """Check each measured lateral axis against the same initial stem used by measure_cut."""
    keys = ["nfl_id", "event_id"]
    if (attempts[keys].isna().any().any() or attempts.duplicated(keys).any()
            or frames[keys].isna().any().any()):
        raise ValueError("Combine attempts require unique, complete player/event keys")
    tracks = frames.groupby(keys, sort=False)
    if set(tracks.groups) != set(attempts[keys].itertuples(index=False, name=None)):
        raise ValueError("Combine source frames and attempt inventory have different keys")
    valid = attempts.loc[attempts.qc_status.eq("ok") & np.isfinite(attempts.exit_distance_05)].copy()
    if valid.empty:
        raise ValueError("No measured Combine attempts")
    if not valid.drill_name.isin(SPEED_OUT_NAMES).all():
        raise ValueError("The Combine reference requires only left speed-out drill labels")
    signs = []
    for row in valid.itertuples(index=False):
        key = (row.nfl_id, row.event_id)
        track, status = prepare_track(tracks.get_group(key))
        if status != "ok" or not (track.drill_name.eq(row.drill_name) & track.draft_year.eq(row.draft_year)).all():
            raise ValueError("Combine source frames and measured attempt metadata disagree")
        xy = savgol_filter(track[["x", "y"]].to_numpy(), 5, 2, axis=0, mode="interp")
        moving = np.flatnonzero(track.s.to_numpy() >= 3.0)
        if not len(moving) or moving[0] + 3 >= len(track):
            raise ValueError("Measured Combine attempt has no usable initial stem")
        start = moving[0]
        stem = xy[start + 3] - xy[start]
        length = np.linalg.norm(stem)
        if length < 1e-12:
            raise ValueError("Measured Combine attempt has a zero-length initial stem")
        cross = (stem[0] * row.outgoing_y - stem[1] * row.outgoing_x) / length
        if not np.isclose(abs(cross), 1., rtol=0., atol=1e-7):
            raise ValueError("Combine lateral axis does not match the measured initial stem")
        signs.append(1 if cross > 0 else -1)
    valid["sign"] = signs
    if valid.sign.nunique() != 1:
        raise ValueError("Left-labeled Combine attempts have mixed signed turn directions")
    classes = valid.groupby(["draft_year", "drill_name", "sign"], sort=True).agg(
        attempts=("event_id", "size"), players=("nfl_id", "nunique")).reset_index()
    return {
        "reference_sign": int(valid.sign.iloc[0]), "attempts": len(valid),
        "players": int(valid.nfl_id.nunique()),
        "sign_counts": {"positive": int(valid.sign.gt(0).sum()), "negative": int(valid.sign.lt(0).sum())},
        "by_class_and_label": classes.to_dict("records"),
    }


def _direction_groups(routes, predictions, reference_sign, seed, bootstrap_draws):
    if routes[KEYS].isna().any().any() or routes.duplicated(KEYS).any():
        raise ValueError("NFL routes require unique, complete game/play/player keys")
    required_outcomes = set(OUTCOMES)
    if predictions.outcome.isna().any() or set(predictions.outcome) != required_outcomes:
        raise ValueError("Frozen predictions must cover both study outcomes")
    forward_x = routes.play_direction.map({"right": 1., "left": -1.})
    if forward_x.isna().any():
        raise ValueError("Unknown NFL play direction")
    if not (np.isclose(routes.outgoing_x, 0., atol=1e-7).all()
            and np.isclose(routes.outgoing_y.abs(), 1., rtol=0., atol=1e-7).all()):
        raise ValueError("NFL turn lacks an unambiguous lateral axis")
    routes = routes.assign(direction=np.where(forward_x * routes.outgoing_y * reference_sign > 0,
                                              "same", "opposite"))
    rng = np.random.default_rng(seed)
    groups = []
    for outcome in OUTCOMES:
        required = [outcome, SENSOR, *GEOMETRY]
        if outcome == "separation_at_pass_forward":
            required.append("throw_after_break")
        eligible = routes.loc[np.isfinite(routes[required]).all(axis=1), KEYS + [outcome, "direction"]]
        subset = predictions.loc[predictions.outcome.eq(outcome)]
        joined = eligible.merge(subset, on=KEYS, how="outer", indicator=True, validate="one_to_one")
        if not joined._merge.eq("both").all():
            raise ValueError(f"Frozen predictions and eligible NFL routes have different keys for {outcome}")
        if (not np.allclose(joined.observed, joined[outcome], rtol=1e-10, atol=1e-10)
                or not np.isfinite(joined[["observed", "pred_geometry", "pred_sensor"]]).all().all()):
            raise ValueError(f"Invalid or mismatched prediction data for {outcome}")
        for direction in ("same", "opposite"):
            data = joined[joined.direction.eq(direction)]
            if data.nfl_id.nunique() < 2:
                raise ValueError("Both NFL directions require multiple held-out players for uncertainty")
            base = _player_errors(data.observed, data.pred_geometry, data.nfl_id).mse
            augmented = _player_errors(data.observed, data.pred_sensor, data.nfl_id).mse.reindex(base.index)
            low, high = _bootstrap_difference(base, augmented, rng, bootstrap_draws)
            groups.append({
                "outcome": outcome, "direction": direction, "players": len(base), "routes": len(data),
                "rmse_improvement": float(np.sqrt(base.mean()) - np.sqrt(augmented.mean())),
                "ci_low": low, "ci_high": high, "bootstrap_draws": bootstrap_draws,
            })
    return groups


def run_direction_audit(work, seed=2027):
    """Return and save an aggregate-only post-review check of held-out errors."""
    work = Path(work)
    derived = work / "data/derived"
    attempts = pd.read_csv(derived / "combine_attempts.csv")
    frames = pd.read_parquet(derived / "combine_speedout_frames.parquet", columns=[
        "nfl_id", "event_id", "drill_name", "draft_year", "time", "x", "y", "s"])
    combine = _combine_reference(attempts, frames)
    routes = pd.read_parquet(derived / "analysis_plays.parquet", columns=[
        *KEYS, "play_direction", "outgoing_x", "outgoing_y", *OUTCOMES, SENSOR, *GEOMETRY, "throw_after_break"])
    predictions = pd.read_csv(work / "outputs/models/cv_predictions.csv", usecols=[
        *KEYS, "outcome", "observed", "pred_geometry", "pred_sensor"])
    measured = attempts.qc_status.eq("ok") & np.isfinite(attempts.exit_distance_05)
    if not predictions.nfl_id.isin(attempts.loc[measured, "nfl_id"]).all():
        raise ValueError("Frozen predictions contain receivers without measured Combine turns")
    report = {
        "study_type": "Exploratory post-review grouping of existing held-out predictions",
        "predictive_models_fitted": 0, "seed": seed, "baseline": "geometry", "augmented": "sensor",
        "direction_definition": "Compare the sign of the initial stem crossed with the measured lateral axis "
                                "at the Combine to the sign of the NFL offense's downfield axis crossed with "
                                "its measured lateral axis. Direction describes the turn, independent of field side.",
        "interval": "95% paired player bootstrap within each direction conditional on the fitted folds. "
                    "Receivers can appear in both groups. These intervals do not test a difference between directions.",
        "combine": combine,
        "groups": _direction_groups(routes, predictions, combine["reference_sign"], seed, bootstrap_draws=2000),
    }
    output = work / "outputs/diagnostics/turn_direction.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report
