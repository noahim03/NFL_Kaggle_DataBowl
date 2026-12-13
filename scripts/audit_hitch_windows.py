"""Exploratory prethrow HITCH stop-and-return / observed-defender feasibility.

Anchor selection uses only receiver geometry. No Combine/NFL association fitted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

# Direct script execution also works before the optional editable install.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wrstudy.tracking import TERMINAL_EVENTS


KEYS = ["game_id", "play_id", "nfl_id"]
ALGORITHM = "hitch-prethrow-stop-return-v0.1"
SPECIFICATION = """# Exploratory HITCH window specification, 2026-10-28

Written before computing defender separation; no predictive association fitted.
This is a conservative stop-and-return HITCH subset, not all hitches or a foot plant.

1. Use the 915 exact receiver alignments from the official 2026 archive audit.
   Preserve every route in the funnel, including receivers with no valid window.
2. Require unique 10 Hz timestamps, finite receiver xy/speed, one snap and one throw.
   Truncate to snap through strictly before throw and the first terminal event,
   then smooth xy with a five-frame quadratic filter. No postthrow coordinates
   inform this primary anchor. Also censor pass_tipped/autoevent_passinterrupted.
3. Known play direction defines downfield x; a candidate is the first geometric
   apex at snap+1.0 through+4.5 seconds, depth3-15yd, >=1yd advance in the previous
   second, and >=0.5yd retreat within the next0.8seconds. It must be the local
   downfield maximum over -0.3 through+0.5seconds. Require two extra frames of
   smoothing support beyond the +0.8 check; apex+1.0 must be strictly before throw.
   Consecutive candidates within0.5seconds are one turn; flag multiple turns.
4. Approach speed is maximum three-frame mean recorded speed in apex-1.0..-0.5s
   and must be >=3yd/s. Save entry angle and lateral travel as diagnostics.
   These thresholds are operational choices, not validated athletic cutoffs.
5. Measure raw receiver/defender xy over the fixed apex-0.5..+0.5second window.
   Select nearest observed coverage defender at the start, tie-break by numeric
   NFL ID, and keep that ID through all11frames. Do not filter player_to_predict.
   Require every frame; no interpolation or output supplementation. Report
   starting/ending distance and descriptive change plus nearest-ID switches.
6. Shift anchor by +/-one frame with the baseline defender retained. Report
   missing shifted windows and whether reselecting at shifted start changes ID.
   Timing sensitivity is a stress test, not a confidence interval. Never select
   the anchor/window that maximizes separation or a Combine association.
7. Receiver-only illustrations: lowest key per detector status, then lowest key
   per accepted coverage/target stratum, at most6examples. This review does not
   select cases by separation, Combine metric, or NFL predictive residual.

Selection limitation: requiring future return before throw favors late-developing
plays. It excludes early/anticipatory throws and may preferentially retain
untargeted routes. It cannot estimate ordinary quick-game HITCH performance.
Different nearest observed defenders do not establish man assignments. Keep the
completed primary study unchanged; no new predictor/model or ranking is validated.
"""


def detect_apex(frames: pd.DataFrame, direction: str) -> tuple[dict, pd.DataFrame | None]:
    result = {"algorithm": ALGORITHM, "anchor_status": "invalid_track"}
    if direction not in ["left", "right"]:
        return {**result, "anchor_status": "unknown_direction"}, None
    f = frames.copy()
    f["timestamp"] = pd.to_datetime(f.time, format="ISO8601", utc=True, errors="coerce")
    f = f.sort_values("timestamp").reset_index(drop=True)
    if f.timestamp.isna().any():
        return result, None
    snaps = f.loc[f.event.eq("ball_snap"), "timestamp"]
    throws = f.loc[f.event.eq("pass_forward"), "timestamp"]
    if len(snaps) != 1 or len(throws) != 1 or throws.iloc[0] <= snaps.iloc[0]:
        return {**result, "anchor_status": "missing_or_multiple_snap_throw"}, None
    snap, throw = snaps.iloc[0], throws.iloc[0]
    terminal_events = TERMINAL_EVENTS | {"pass_tipped", "autoevent_passinterrupted"}
    terminals = f.loc[f.event.isin(terminal_events) & f.timestamp.gt(snap), "timestamp"]
    cutoff = min(throw, terminals.min()) if len(terminals) else throw
    f = f[f.timestamp.ge(snap) & f.timestamp.lt(cutoff)].reset_index(drop=True)
    result.update(snap_timestamp=snap.isoformat(), throw_timestamp=throw.isoformat(),
                  prethrow_frames=len(f), time_to_throw_s=(throw - snap).total_seconds())
    # Future kinematics/missingness cannot change a prethrow measurement.
    if f.timestamp.duplicated().any() or not np.isfinite(f[["x", "y", "s"]]).all().all():
        return result, None
    if len(f) and ((f.s < 0).any() or (f.s > 15).any()):
        return result, None
    elapsed = (f.timestamp - snap).dt.total_seconds().to_numpy()
    if not np.allclose(elapsed, np.arange(len(f)) / 10, atol=.006, rtol=0):
        return result, None
    if len(f) < 21:
        return {**result, "anchor_status": "insufficient_prethrow_lookahead"}, f
    xy = savgol_filter(f[["x", "y"]].to_numpy(), 5, 2, axis=0)
    sign = 1 if direction == "right" else -1
    f["smooth_x"], f["smooth_y"] = xy[:, 0], xy[:, 1]
    f["downfield"] = sign * (xy[:, 0] - xy[0, 0])
    f["t_snap"] = (f.timestamp - snap).dt.total_seconds()
    along = f.downfield.to_numpy()
    candidates = []
    for i in range(10, len(f) - 10):
        if not (1.0 <= f.t_snap.iloc[i] <= 4.5 and 3 <= along[i] <= 15):
            continue
        if along[i] - along[i - 10] < 1 or along[i] < along[i - 3:i + 6].max() - 1e-8:
            continue
        if along[i] - along[i + 1:i + 9].min() < .5:
            continue
        approach = float(np.convolve(f.s.iloc[i - 10:i - 5 + 1], np.ones(3) / 3, mode="valid").max())
        if approach < 3:
            continue
        if candidates and i - candidates[-1][0] <= 5:
            continue
        candidates.append((i, approach))
    if not candidates:
        return {**result, "anchor_status": "no_prethrow_stop_return", "apex_candidates": 0}, f
    i, approach = candidates[0]
    start_xy = xy[i - 10]
    entry = xy[i - 5] - start_xy
    entry_angle = np.degrees(np.arctan2(abs(entry[1]), sign * entry[0]))
    result.update(anchor_status="detected", apex_candidates=len(candidates), multiple_turns=len(candidates) > 1,
        apex_index=i, apex_timestamp=f.timestamp.iloc[i].isoformat(), apex_after_snap_s=round(i / 10, 6),
        throw_after_apex_s=(throw - f.timestamp.iloc[i]).total_seconds(), apex_depth_yd=float(along[i]),
        retreat_08_yd=float(along[i] - along[i + 1:i + 9].min()), approach_speed_yd_s=approach,
        entry_angle_degrees=float(entry_angle), lateral_travel_prior_second_yd=float(abs(xy[i, 1] - xy[i - 10, 1])))
    return result, f


def measure_window(receiver: pd.DataFrame, defenders: pd.DataFrame, anchor: pd.Timestamp,
                   fixed_defender: int | None = None) -> dict:
    """Raw-position window with one observed defender, never nearest-ID splicing."""
    times = anchor + pd.to_timedelta(np.arange(-5, 6) * 100, unit="ms")
    if receiver.timestamp.duplicated().any() or defenders.duplicated(["nfl_id", "timestamp"]).any():
        return {"window_status": "duplicate_frames"}
    r = receiver.set_index("timestamp").reindex(times)
    if not np.isfinite(r[["x", "y"]]).all().all():
        return {"window_status": "missing_receiver_window"}
    d = defenders[defenders.player_role.eq("Defensive Coverage") & defenders.player_side.eq("Defense")]
    baseline = d[d.timestamp.eq(times[0])].copy()
    baseline = baseline[np.isfinite(baseline[["x", "y"]]).all(axis=1)]
    if baseline.empty:
        return {"window_status": "no_observed_coverage_defender"}
    baseline["distance"] = np.linalg.norm(baseline[["x", "y"]].to_numpy() - r[["x", "y"]].iloc[0].to_numpy(), axis=1)
    baseline = baseline.sort_values(["distance", "nfl_id"])
    nearest = int(baseline.nfl_id.iloc[0])
    chosen = nearest if fixed_defender is None else int(fixed_defender)
    c = d[d.nfl_id.eq(chosen)].set_index("timestamp").reindex(times)
    if not np.isfinite(c[["x", "y"]]).all().all():
        return {"window_status": "missing_fixed_defender_window", "selected_defender_id": chosen}
    distances = np.linalg.norm(c[["x", "y"]].to_numpy() - r[["x", "y"]].to_numpy(), axis=1)
    nearest_ids = []
    for t, rxy in zip(times, r[["x", "y"]].to_numpy()):
        observed = d[d.timestamp.eq(t)].copy()
        observed = observed[np.isfinite(observed[["x", "y"]]).all(axis=1)]
        observed["distance"] = np.linalg.norm(observed[["x", "y"]].to_numpy() - rxy, axis=1)
        closest = observed.sort_values(["distance", "nfl_id"]).iloc[0]
        nearest_ids.append(int(closest.nfl_id))
    return {"window_status": "complete", "selected_defender_id": chosen,
            "nearest_at_start_id": nearest, "fixed_differs_from_nearest_at_start": chosen != nearest,
            "nearest_at_end_id": nearest_ids[-1], "nearest_distance_end_yd": float(closest.distance),
            "observed_defenders_at_start": len(baseline),
            "first_second_distance_margin_yd": float(baseline.distance.iloc[1] - baseline.distance.iloc[0]) if len(baseline) > 1 else np.nan,
            "distance_start_yd": float(distances[0]), "distance_end_yd": float(distances[-1]),
            "distance_change_yd": float(distances[-1] - distances[0]),
            "nearest_id_switches": int(np.count_nonzero(np.diff(nearest_ids))),
            "selected_not_nearest_frames": int(np.count_nonzero(np.array(nearest_ids) != chosen))}


def draw_examples(records: pd.DataFrame, tracks: dict, output: Path) -> list[dict]:
    eligible = records.sort_values(KEYS)
    samples = eligible.groupby("anchor_status", sort=True).head(1)
    detected = eligible[eligible.anchor_status.eq("detected")].groupby(["team_coverage_man_zone", "target"], sort=True).head(1)
    samples = pd.concat([samples, detected]).drop_duplicates(KEYS).head(6)
    metadata = []
    for index, row in enumerate(samples.itertuples(), 1):
        key = tuple(getattr(row, k) for k in KEYS)
        f = tracks[key]
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), layout="constrained")
        if f is not None and not f.empty:
            elapsed = (f.timestamp - pd.Timestamp(row.snap_timestamp)).dt.total_seconds()
            sign = 1 if row.play_direction == "right" else -1
            axes[0].plot(f.y - f.y.iloc[0], sign * (f.x - f.x.iloc[0]), color="#bdc4c9", label="Raw")
            if "smooth_x" in f:
                axes[0].plot(f.smooth_y - f.smooth_y.iloc[0], f.downfield, color="#173f55", label="Smoothed")
            axes[1].plot(elapsed, f.s, color="#173f55")
            axes[1].axvline(row.time_to_throw_s, color="#a04c22", ls="--", label="Throw")
            if row.anchor_status == "detected":
                i = int(row.apex_index)
                axes[0].scatter(f.smooth_y.iloc[i] - f.smooth_y.iloc[0], f.downfield.iloc[i], color="#13857a", s=40)
                axes[1].axvline(row.apex_after_snap_s, color="#13857a", label="Receiver apex")
                axes[1].axvspan(row.apex_after_snap_s - .5, row.apex_after_snap_s + .5, color="#13857a", alpha=.18)
        axes[0].set(xlabel="Across field from snap (yd)", ylabel="Downfield from snap (yd)")
        axes[0].axis("equal")
        axes[1].set(xlabel="Seconds after snap", ylabel="Recorded speed (yd/s)")
        axes[1].legend(fontsize=8)
        fig.suptitle(f"{row.nfl_id} · game {row.game_id}, play {row.play_id} · {'targeted' if row.target else 'untargeted'}\n{row.anchor_status.replace('_', ' ')}", fontsize=11)
        name = f"receiver_example_{index:02d}.png"
        fig.savefig(output / name, dpi=150)
        plt.close(fig)
        metadata.append({**dict(zip(KEYS, map(int, key))), "anchor_status": row.anchor_status, "image": name,
                         "selection": "Lowest key per detector status then accepted coverage/target stratum; no defender outcomes"})
    (output / "example_manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return metadata


def run(root: Path, receiver_only: bool = False) -> dict:
    out = root / "outputs/external_audit/hitch_windows"
    out.mkdir(parents=True, exist_ok=True)
    (out / "specification.md").write_text(SPECIFICATION)
    upstream = json.loads((root / "outputs/external_audit/bdb2026/summary.json").read_text())
    hashes = upstream.get("artifact_hashes")
    if not hashes:
        raise ValueError("Re-run scripts/audit_bdb2026.py to record hashes for the required clock/coordinate caches")
    for relative, expected in hashes.items():
        path = (root / relative).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            raise ValueError("Invalid or missing upstream artifact; rerun the archive audit")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Upstream artifact changed: {relative}; rerun the archive audit")
    routes = pd.read_csv(root / "outputs/external_audit/bdb2026/hitch_alignment_coverage.csv")
    routes = routes[routes.alignment_usable].copy()
    local = pd.read_parquet(root / "data/cache/bdb2026/local_hitch_receivers.parquet")
    groups = {key: f for key, f in local.groupby(KEYS)}
    records, tracks = [], {}
    for route in routes.itertuples():
        key = tuple(getattr(route, k) for k in KEYS)
        record = {k: getattr(route, k) for k in KEYS + ["target", "team_coverage_man_zone", "play_direction", "measurable_combine_curl"]}
        result, f = detect_apex(groups[key], route.play_direction)
        record.update(result); records.append(record); tracks[key] = f
    audit = pd.DataFrame(records)
    audit.to_csv(out / "receiver_anchor_audit.csv", index=False)
    draw_examples(audit, tracks, out)
    if receiver_only:
        summary = {"algorithm": ALGORITHM, "receiver_anchor_status_counts": audit.anchor_status.value_counts().to_dict(),
                   "predictive_models_fitted": 0, "defender_metrics_computed": False}
        (out / "receiver_only_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2)); return summary
    external = pd.read_parquet(root / "data/cache/bdb2026/hitch_play_input.parquet")
    clocks = routes[["game_id", "play_id", "external_frame_one_timestamp"]].drop_duplicates()
    if clocks.duplicated(["game_id", "play_id"]).any():
        raise ValueError("Conflicting per-play clocks")
    external = external.merge(clocks, on=["game_id", "play_id"], how="inner", validate="many_to_one")
    external["timestamp"] = pd.to_datetime(external.external_frame_one_timestamp, utc=True, format="ISO8601") + pd.to_timedelta((external.frame_id - 1) * 100, unit="ms")
    defenders = {key: f for key, f in external.groupby(["game_id", "play_id"])}
    results = []
    for row in audit.itertuples():
        record = row._asdict(); record.pop("Index", None)
        key = tuple(getattr(row, k) for k in KEYS)
        if row.anchor_status != "detected":
            record["window_status"] = "no_valid_receiver_anchor"
        else:
            anchor = pd.Timestamp(row.apex_timestamp)
            result = measure_window(tracks[key], defenders[key[:2]], anchor)
            record.update(result)
            if result["window_status"] == "complete":
                for delta, name in [(-1, "early"), (1, "late")]:
                    i = int(row.apex_index) + delta
                    if i < 10 or i + 10 >= len(tracks[key]):
                        shifted = {"window_status": "insufficient_shifted_anchor_support"}
                    else:
                        shifted = measure_window(tracks[key], defenders[key[:2]], anchor + pd.Timedelta(delta * 100, unit="ms"), result["selected_defender_id"])
                    record.update({name + "_" + k: v for k, v in shifted.items()})
                values = [record.get(label + "_distance_change_yd", np.nan) for label in ["early", "late"]]
                record["both_timing_shifts_complete"] = all(np.isfinite(values))
                record["max_timing_change_yd"] = max([abs(v - result["distance_change_yd"]) for v in values if np.isfinite(v)] or [np.nan])
        results.append(record)
    paired = pd.DataFrame(results)
    paired.to_csv(out / "route_window_audit.csv", index=False)
    complete = paired[paired.window_status.eq("complete")]
    counts = []
    context_levels = list(paired.groupby(["team_coverage_man_zone", "target"], dropna=False).groups)
    for stage, sample in [("coordinate_aligned_input", paired), ("receiver_stop_return", paired[paired.anchor_status.eq("detected")]),
                          ("complete_fixed_defender_window", complete), ("complete_window_and_combine_curl", complete[complete.measurable_combine_curl])]:
        for coverage, targeted in context_levels:
            subgroup = sample[sample.team_coverage_man_zone.eq(coverage) & sample.target.eq(targeted)]
            counts.append({"stage": stage, "coverage": coverage, "targeted": bool(targeted), "routes": len(subgroup),
                           "players": subgroup.nfl_id.nunique(), "games": subgroup.game_id.nunique()})
    pd.DataFrame(counts).to_csv(out / "sample_funnel_by_context.csv", index=False)
    player_counts = routes.groupby("nfl_id").agg(aligned_routes=("play_id", "size"), measurable_combine_curl=("measurable_combine_curl", "first"))
    player_counts["complete_windows"] = complete.groupby("nfl_id").size().reindex(player_counts.index).fillna(0).astype(int)
    player_counts["complete_man_windows"] = complete[complete.team_coverage_man_zone.eq("MAN_COVERAGE")].groupby("nfl_id").size().reindex(player_counts.index).fillna(0).astype(int)
    player_counts.to_csv(out / "per_player_windows.csv")
    def describe(values):
        values = pd.Series(values).dropna()
        return {"n": len(values), "min": float(values.min()) if len(values) else None,
                "median": float(values.median()) if len(values) else None, "max": float(values.max()) if len(values) else None}
    summary = {"algorithm": ALGORITHM, "predictive_models_fitted": 0, "receiver_anchor_status_counts": paired.anchor_status.value_counts().to_dict(),
        "window_status_counts": paired.window_status.value_counts().to_dict(), "complete_windows": len(complete),
        "complete_window_players": int(complete.nfl_id.nunique()),
        "complete_curl_windows": int(complete.measurable_combine_curl.sum()),
        "complete_curl_players": int(complete.loc[complete.measurable_combine_curl, "nfl_id"].nunique()),
        "complete_curl_man_windows": int((complete.measurable_combine_curl & complete.team_coverage_man_zone.eq("MAN_COVERAGE")).sum()),
        "complete_curl_man_players": int(complete.loc[complete.measurable_combine_curl & complete.team_coverage_man_zone.eq("MAN_COVERAGE"), "nfl_id"].nunique()),
        "targeted_complete_windows": int(complete.target.sum()), "untargeted_complete_windows": int((~complete.target).sum()),
        "nearest_defender_switch_routes": int(complete.nearest_id_switches.gt(0).sum()) if len(complete) else 0,
        "both_timing_shifts_complete": int(complete.both_timing_shifts_complete.sum()) if len(complete) else 0,
        "late_timing_shift_status_counts": complete.late_window_status.value_counts().to_dict() if len(complete) else {},
        "early_timing_shift_status_counts": complete.early_window_status.value_counts().to_dict() if len(complete) else {},
        "maximum_timing_change_yd": describe(complete.max_timing_change_yd if len(complete) else []),
        "maximum_timing_change_yd_both_shifts": describe(complete.loc[complete.both_timing_shifts_complete, "max_timing_change_yd"] if len(complete) else []),
        "timing_summary_note": "Maximum change uses available shifts; separate both-shifts summary excludes explicitly reported lost support.",
        "throw_after_apex_s": describe(complete.throw_after_apex_s),
        "raw_distance_change_yd_descriptive_only": describe(complete.distance_change_yd if len(complete) else []),
        "nonzero_routes_per_curl_player": describe(complete.loc[complete.measurable_combine_curl].groupby("nfl_id").size()),
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "upstream_archive_sha256": json.loads((root / "outputs/external_audit/bdb2026/summary.json").read_text())["archive_sha256"],
        "input_hashes": {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in
            [root / "data/cache/bdb2026/local_hitch_receivers.parquet", root / "data/cache/bdb2026/hitch_play_input.parquet",
             root / "outputs/external_audit/bdb2026/hitch_alignment_coverage.csv"]},
        "interpretation": "Retrospective late-developing prethrow stop-and-return subset; selective defenders; no ordinary HITCH, causal, player-ranking or predictive claim.",
        "next_gate": "Assess feasibility from actual independent players and selection; do not fit or rank from this output. Combine braking stability remains unresolved."}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=int, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2, default=int, allow_nan=False)); return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--receiver-only", action="store_true", help="Inspect anchor examples before computing defender metrics")
    args = parser.parse_args()
    run(args.root.resolve(), args.receiver_only)


if __name__ == "__main__":
    main()
