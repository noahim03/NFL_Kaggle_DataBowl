"""Descriptive curl/comeback braking feasibility; no NFL outcomes or fitting.

Run with the project's existing environment. Preliminary measurement choices
and geometry repairs are recorded below; no NFL outcome informed them.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

ALGORITHM = "braking-feasibility-v0.2"
DRILLS = ["CURL_ROUTE_RIGHT", "COMEBACK_ROUTE_RIGHT"]
SPECIFICATION = """# Preliminary Combine braking audit specification

This descriptive specification was written before predictive fitting. Version
0.1 and its outputs are archived beside this audit. Visual review of the six
preselected examples showed that requiring 1 yd of advance in the final 0.5 s
rejected legitimate slow turns. Version 0.2 requires that advance over 1.0 s;
an analytic gradual-braking trajectory tests this correction. The recorded
speed reference also avoids polynomial-smoother overshoot, identified in an
analytic test before the first data audit. No NFL outcomes were used for either
repair. Thresholds remain preliminary rather than validated athletic cutoffs.

1. Use the current strict WR cohort and the CURL_ROUTE_RIGHT and
   COMEBACK_ROUTE_RIGHT drills. Retain every attempt in the audit, with explicit
   reasons for rejection. Time must be unique and continuous at 10 Hz.
2. Smooth positions and recorded speed using a five-frame quadratic filter.
   Establish the forward axis from the first recorded speed >=3 yd/s and the
   position three frames later. This is a trajectory reference, not footwork.
3. A candidate route apex is a local maximum in forward position (0.3 s before
   through 0.5 s after), at least 5 yd past the initial running point, with at
   least 1 yd forward travel over the preceding 1.0 s and at least 0.5 yd retreat
   within the following 0.8 s. Nearby apex candidates within 0.5 s are one turn.
   Use the first turn; flag multiple distinct turns. A slowdown without a
   verified return is not assumed to be route braking.
4. Require the full apex -1.5 to +0.8 s window. Reference approach speed is the
   maximum three-frame mean recorded speed within apex -1.5 to -0.5 s, and must be >=3
   yd/s. Search apex -1.5 to +0.3 s for the first sustained (three frames) speed
   <=40% of reference, preceded by a sustained crossing <=80% of reference.
   Use the last such 80% crossing before the 40% crossing. The path length
   between these frames measures distance while halving speed (80% ->40%).
   These thresholds are operational, not validated physiological cutoffs.
5. Report path distance, elapsed time, approach speed, turn depth, frames in
   the interval, speed monotonicity and any later candidate turns. The supplied
   acceleration column is never assumed to be signed braking acceleration.
6. Recompute around apex +/-1 frame. Also independently perturb the two speed
   threshold endpoints by +/-1 frame to expose 10 Hz timing uncertainty even
   when shifting the apex does not change the detected crossings.
7. Six illustrations are selected by lowest NFL ID, then event ID within each
   drill/year before measuring anything. Sparse repeated attempts are described
   as same-session observations; different drills are not identical repeats.

The geometry rule can miss a valid curl that stops without a return. An absent
40% crossing may be execution style rather than missing data. No claim about
force, foot plants, reliability in the NFL, or predictive value follows from
this audit. No detection threshold will be tuned using NFL outcomes.
"""


def prepare(frames):
    f = frames.copy()
    times = pd.to_datetime(f.time, format="ISO8601", utc=True, errors="coerce")
    if times.isna().any():
        return None, "invalid_timestamp"
    f["timestamp"] = times
    f = f.sort_values("timestamp").reset_index(drop=True)
    if f.timestamp.duplicated().any():
        return None, "duplicate_timestamp"
    if len(f) < 24:
        return None, "short_track"
    if not np.isfinite(f[["x", "y", "s"]].to_numpy(float)).all():
        return None, "missing_kinematics"
    t = (f.timestamp - f.timestamp.iloc[0]).dt.total_seconds().to_numpy()
    if not np.allclose(np.diff(t), .1, atol=.006):
        return None, "irregular_sampling"
    if (f.s < 0).any() or (f.s > 15).any():
        return None, "implausible_speed"
    xy = savgol_filter(f[["x", "y"]].to_numpy(), 5, 2, axis=0)
    speed = savgol_filter(f.s.to_numpy(), 5, 2)
    moving = np.flatnonzero(f.s.to_numpy() >= 3)
    if not len(moving) or moving[0] + 3 >= len(f):
        return None, "no_running_stem"
    j = int(moving[0])
    forward = xy[j + 3] - xy[j]
    if np.linalg.norm(forward) < .3:
        return None, "ambiguous_stem"
    forward /= np.linalg.norm(forward)
    across = np.array([-forward[1], forward[0]])
    along = (xy - xy[j]) @ forward
    lateral = (xy - xy[j]) @ across
    return {"t": t, "xy": xy, "speed": speed, "raw_speed": f.s.to_numpy(),
            "along": along, "lateral": lateral, "start": j, "f": f}, "ok"


def apex_candidates(track):
    a = track["along"]
    candidates = []
    for i in range(max(track["start"] + 10, 10), len(a) - 8):
        if a[i] < 5 or a[i] - a[i - 10] < 1:
            continue
        if a[i] < np.max(a[i - 3:i + 6]) - 1e-8:
            continue
        if a[i] - np.min(a[i + 1:i + 9]) < .5:
            continue
        if candidates and i - candidates[-1] <= 5:
            continue
        candidates.append(i)
    return candidates


def braking_window(track, apex):
    speed, xy = track["speed"], track["xy"]
    if apex < 15 or apex + 8 >= len(speed):
        return {"status": "incomplete_apex_window"}
    # Estimate entry from recorded-speed averages: a polynomial smoother can
    # overshoot a constant-speed segment beside a sudden braking onset.
    approach = track["raw_speed"][apex - 15:apex - 5 + 1]
    reference = float(np.convolve(approach, np.ones(3) / 3, mode="valid").max())
    result = {"reference_speed": reference}
    if reference < 3:
        return {**result, "status": "low_approach_speed"}
    first, last = apex - 15, apex + 3
    lows = [i for i in range(first + 1, last + 1)
            if speed[i - 1] > .4 * reference + 1e-9
            and np.all(speed[i:i + 3] <= .4 * reference + 1e-9)]
    if not lows:
        return {**result, "status": "no_sustained_40pct_crossing"}
    end = lows[0]
    highs = [i for i in range(first + 1, end)
             if speed[i - 1] > .8 * reference + 1e-9
             and np.all(speed[i:i + 3] <= .8 * reference + 1e-9)]
    if not highs:
        return {**result, "status": "no_prior_sustained_80pct_crossing"}
    start = highs[-1]
    distances = np.linalg.norm(np.diff(xy, axis=0), axis=1)
    distance = float(distances[start:end].sum())
    perturbed = [float(distances[start + a:end + b].sum())
                 for a in [-1, 0, 1] for b in [-1, 0, 1]
                 if 0 <= start + a < end + b < len(speed)]
    return {**result, "status": "measurable", "start_index": start, "end_index": end,
            "braking_distance_yd": distance, "duration_s": round(.1 * (end - start), 6),
            "braking_intervals": end - start,
            "threshold_start_speed": float(speed[start]), "threshold_end_speed": float(speed[end]),
            "start_before_apex_s": round(.1 * (apex - start), 6),
            "end_before_apex_s": round(.1 * (apex - end), 6),
            "net_speed_increases": int((np.diff(speed[start:end + 1]) > .1).sum()),
            "endpoint_distance_min": min(perturbed), "endpoint_distance_max": max(perturbed),
            "endpoint_range_yd": max(perturbed) - min(perturbed)}


def audit_attempt(frames):
    track, reason = prepare(frames)
    result = {"frame_status": reason, "status": reason, "frames": len(frames)}
    if reason != "ok":
        return result, track
    candidates = apex_candidates(track)
    result.update({"apex_candidates": len(candidates), "multiple_turns_flag": len(candidates) > 1,
                   "duration_track_s": float(track["t"][-1])})
    if not candidates:
        return {**result, "status": "no_verified_stop_return"}, track
    apex = candidates[0]
    result.update({"apex_index": apex, "apex_time_s": float(track["t"][apex]),
                   "apex_depth_yd": float(track["along"][apex]),
                   "observed_retreat_08_yd": float(track["along"][apex] - track["along"][apex + 1:apex + 9].min())})
    result.update(braking_window(track, apex))
    for offset, name in [(-1, "early"), (1, "late")]:
        shifted = braking_window(track, apex + offset)
        result[f"anchor_{name}_status"] = shifted["status"]
        result[f"anchor_{name}_distance"] = shifted.get("braking_distance_yd", np.nan)
    if result["status"] == "measurable":
        shifts = [result.get(f"anchor_{name}_distance", np.nan) for name in ["early", "late"]]
        result["anchor_max_change_yd"] = max([abs(x - result["braking_distance_yd"]) for x in shifts if np.isfinite(x)] or [np.nan])
        result["anchor_both_measurable"] = all(result[f"anchor_{name}_status"] == "measurable" for name in ["early", "late"])
    return result, track


def plot_attempt(track, result, title, path):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), layout="constrained")
    if track is None:
        axes[0].text(.5, .5, result["status"], ha="center")
    else:
        axes[0].plot(track["lateral"], track["along"], color="#1c4058")
        axes[0].set(xlabel="Across stem (yd)", ylabel="Downfield from running start (yd)")
        axes[0].axis("equal")
        axes[1].plot(track["t"], track["raw_speed"], color="#aab7bf", label="Recorded speed")
        axes[1].plot(track["t"], track["speed"], color="#1c4058", label="Smoothed speed")
        axes[1].set(xlabel="Seconds from first frame", ylabel="Speed (yd/s)")
        if "apex_index" in result:
            i = int(result["apex_index"])
            axes[0].scatter(track["lateral"][i], track["along"][i], color="#168a86", label="Geometric apex")
            axes[1].axvline(track["t"][i], color="#168a86", ls="--", label="Geometric apex")
        if result["status"] == "measurable":
            i, j = int(result["start_index"]), int(result["end_index"])
            axes[0].plot(track["lateral"][i:j+1], track["along"][i:j+1], color="#c56a18", lw=4)
            axes[1].axvspan(track["t"][i], track["t"][j], color="#c56a18", alpha=.25, label="80% → 40% segment")
            for fraction in [.4, .8]:
                axes[1].axhline(fraction * result["reference_speed"], color="#899ba6", ls=":")
        axes[1].legend(fontsize=8)
    fig.suptitle(title + "\n" + result["status"].replace("_", " "), fontsize=12)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def run(data_dir, cohort_file, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "specification.md").write_text(SPECIFICATION)
    cohort = pd.read_csv(cohort_file, usecols=["nfl_id", "display_name", "draft_year"])
    columns = ["nfl_id", "event_id", "entity_type", "drill_name", "draft_year", "attempt", "time", "x", "y", "s"]
    frames = pd.read_csv(data_dir / "combine_tracking.csv", usecols=columns)
    frames = frames[frames.nfl_id.isin(cohort.nfl_id) & frames.entity_type.eq("PLAYER") & frames.drill_name.isin(DRILLS)]
    attempts = frames[["nfl_id", "event_id", "drill_name", "draft_year", "attempt"]].drop_duplicates()
    assert not attempts.duplicated(["nfl_id", "event_id"]).any()
    selected = attempts.sort_values(["nfl_id", "event_id"]).groupby(["drill_name", "draft_year"], sort=True).head(1)
    plot_keys = set(zip(selected.nfl_id, selected.event_id))
    names = cohort.set_index("nfl_id").display_name.to_dict()
    rows = []
    for (pid, event), f in frames.groupby(["nfl_id", "event_id"], sort=True):
        first = f.iloc[0]
        result, track = audit_attempt(f)
        record = {"nfl_id": int(pid), "display_name": names[pid], "event_id": event,
                  "drill_name": first.drill_name, "draft_year": int(first.draft_year), "attempt": int(first.attempt),
                  "first_timestamp": f.time.min(), "last_timestamp": f.time.max(), **result}
        rows.append(record)
        if (pid, event) in plot_keys:
            filename = f"example_{first.drill_name.lower()}_{first.draft_year}_{pid}.png"
            record["example_file"] = filename
            plot_attempt(track, result, f"{names[pid]} · {first.drill_name} · {first.draft_year}", output_dir / filename)
    audit = pd.DataFrame(rows)
    audit.to_csv(output_dir / "attempt_audit.csv", index=False)
    usable = audit[audit.status.eq("measurable")]
    counts = audit.groupby(["drill_name", "draft_year"]).agg(players=("nfl_id", "nunique"), attempts=("event_id", "size")).reset_index()
    measured = usable.groupby(["drill_name", "draft_year"]).agg(measurable_players=("nfl_id", "nunique"), measurable_attempts=("event_id", "size")).reset_index()
    counts = counts.merge(measured, how="left", on=["drill_name", "draft_year"]).fillna(0)
    counts.to_csv(output_dir / "coverage_by_drill_year.csv", index=False)
    medians = usable.groupby(["nfl_id", "drill_name"])[["braking_distance_yd", "reference_speed", "apex_depth_yd"]].median().reset_index()
    medians.to_csv(output_dir / "player_drill_medians.csv", index=False)
    repeats = audit.groupby(["nfl_id", "drill_name"]).size()
    repeated = audit.merge(repeats[repeats > 1].rename("attempts_in_drill"), left_on=["nfl_id", "drill_name"], right_index=True)
    repeated.to_csv(output_dir / "repeated_attempts.csv", index=False)
    summary = {"algorithm": ALGORITHM, "strict_cohort_players": len(cohort),
               "audit_players": int(audit.nfl_id.nunique()), "attempts": len(audit),
               "frame_quality_counts": audit.frame_status.value_counts().to_dict(),
               "status_counts": audit.status.value_counts().to_dict(),
               "coverage_by_drill_year": counts.to_dict("records"),
               "players_with_both_drills": int(audit.groupby("nfl_id").drill_name.nunique().eq(2).sum()),
               "measurable_players_with_both_drills": int(usable.groupby("nfl_id").drill_name.nunique().eq(2).sum()),
               "repeated_player_drill_pairs": int((repeats > 1).sum()),
               "measurable_players": int(usable.nfl_id.nunique()), "measurable_attempts": len(usable),
               "multiple_turn_flags": int(audit.multiple_turns_flag.fillna(False).sum()),
               "anchor_both_measurable": int(usable.anchor_both_measurable.sum()) if len(usable) else 0,
               "illustration_selection": "Lowest NFL ID then event ID in each drill/year before measuring.",
               "input_sha256": hashlib.sha256((data_dir / "combine_tracking.csv").read_bytes()).hexdigest(),
               "cohort_sha256": hashlib.sha256(cohort_file.read_bytes()).hexdigest(),
               "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "predictive_models_fitted": 0}
    for column in ["braking_distance_yd", "duration_s", "braking_intervals", "anchor_max_change_yd", "endpoint_range_yd"]:
        if len(usable):
            summary[column] = {"min": float(usable[column].min()), "median": float(usable[column].median()),
                               "p90": float(usable[column].quantile(.9)), "max": float(usable[column].max())}
    summary["by_drill"] = []
    for drill, group in audit.groupby("drill_name"):
        good = group[group.status.eq("measurable")]
        summary["by_drill"].append({"drill": drill, "players": int(group.nfl_id.nunique()), "attempts": len(group),
                                   "measurable_players": int(good.nfl_id.nunique()), "measurable_attempts": len(good),
                                   "repeated_players": int((group.groupby("nfl_id").size() > 1).sum()),
                                   "median_distance_yd": float(good.braking_distance_yd.median()) if len(good) else None,
                                   "median_reference_speed": float(good.reference_speed.median()) if len(good) else None})
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2, allow_nan=False))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("nfl-big-data-bowl-2027"))
    parser.add_argument("--cohort", type=Path, default=Path("data/derived/cohort.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/external_audit/combine_braking"))
    args = parser.parse_args()
    run(args.data_dir, args.cohort, args.output_dir)
