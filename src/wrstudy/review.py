"""Local scientific evidence viewer; recorded trials only, never a player grade."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

from .tracking import game_clock, prepare_track
from .validation import repeat_pairs
from .viewer_assets import PORTRAIT_IDS, PORTRAIT_PREFIX
from .viewer_template import render_viewer


def trace_record(frames, metric, kind):
    """Reproduce the extraction coordinates and censor before smoothing."""
    f, status = prepare_track(frames)
    if status != "ok":
        raise ValueError(f"Cannot display unvalidated track: {status}")
    if f.nfl_id.nunique() != 1:
        raise ValueError("A display trace must contain one player.")
    inward = None
    if kind == "game":
        clock = game_clock(f.event, metric.get("pass_result"))
        if clock.snap is None:
            raise ValueError("Game trace requires exactly one snap.")
        snap = f.iloc[clock.snap]
        if clock.terminal is not None:
            f = f.iloc[:clock.terminal + 1]
        forward = np.array([1 if metric["play_direction"] == "right" else -1, 0])
        # This is a review flag, not a route-label adjudication or exclusion.
        inward = bool((snap.y - 53.3 / 2) * metric["outgoing_y"] < 0)
    xy = savgol_filter(f[["x", "y"]].to_numpy(), 5, 2, axis=0, mode="interp")
    if kind == "combine":
        j = np.flatnonzero(f.s.to_numpy() >= 3)[0]
        forward = xy[j + 3] - xy[j]
        forward /= np.linalg.norm(forward)
    i = int(metric["cut_index"])
    cut_t = f.t.iloc[i]
    outward = np.array([metric["outgoing_x"], metric["outgoing_y"]])
    smooth = xy - xy[i]
    raw = f[["x", "y"]].to_numpy() - xy[i]
    rel = f.t.to_numpy() - cut_t
    selected = (rel >= -1.000001) & (rel <= 1.000001)
    points = np.column_stack([rel, smooth @ outward, smooth @ forward,
                              raw @ outward, raw @ forward, f.s])[selected]
    events = []
    throw_lag = None
    if kind == "game":
        for idx in (clock.snap, clock.release, clock.terminal):
            if idx is not None:
                events.append({"label": str(f.event.iloc[idx]), "t": round(float(rel[idx]), 6)})
        if clock.release is not None:
            throw_lag = round(float(rel[clock.release]), 6)
    return {"nfl_id": int(f.nfl_id.iloc[0]), "points": points.round(6).tolist(),
            "events": events, "throw_lag": throw_lag, "interior_turn_flag": inward,
            "point_columns": ["t", "outward_yards", "downfield_yards", "raw_outward", "raw_downfield", "speed"]}


def _number(value):
    return float(value) if pd.notna(value) and np.isfinite(value) else None


def run_review(work_dir: Path) -> dict:
    work = Path(work_dir)
    out = work / "outputs/review"
    out.mkdir(parents=True, exist_ok=True)
    cohort = pd.read_csv(work / "data/derived/cohort.csv")
    attempts = pd.read_csv(work / "data/derived/combine_attempts.csv")
    plays = pd.read_parquet(work / "data/derived/analysis_plays.parquet")
    combine = pd.read_parquet(work / "data/derived/combine_speedout_frames.parquet")
    nfl = pd.read_parquet(work / "data/cache/out_tracking.parquet")
    cf = {key: f for key, f in combine.groupby(["nfl_id", "event_id"])}
    gf = {key: f for key, f in nfl.groupby(["game_id", "play_id", "nfl_id"])}
    movement_counts = plays.dropna(subset=["game_exit_distance_05"]).groupby("nfl_id").size()
    pool = cohort[cohort.combine_n_attempts.ge(2) & cohort.nfl_id.isin(movement_counts[movement_counts >= 20].index)].copy()
    if pool.empty:
        pool = cohort.dropna(subset=["combine_exit_distance_05"]).copy()
    pool["distance"] = abs(pool.combine_exit_distance_05 - pool.combine_exit_distance_05.median())
    default = int(pool.sort_values(["distance", "nfl_id"]).nfl_id.iloc[0])
    people, cards, flags = [], [], []
    for player in cohort.sort_values(["display_name", "nfl_id"]).to_dict("records"):
        pid = int(player["nfl_id"])
        trials = attempts[attempts.nfl_id.eq(pid) & attempts.qc_status.eq("ok")].copy()
        trials["order_time"] = pd.to_datetime(trials.break_timestamp, format="ISO8601", utc=True)
        trials = trials.sort_values(["order_time", "event_id"])
        routes = plays[plays.nfl_id.eq(pid)].sort_values(["game_id", "play_id"])
        timed = routes.dropna(subset=["separation_at_pass_forward", "throw_after_break"])
        card = {"nfl_id": pid, "name": player["display_name"], "draft_year": int(player["draft_year"]),
                "combine_attempts": len(trials), "progress": _number(player["combine_exit_distance_05"]),
                "attempt_range": _number(trials.exit_distance_05.max() - trials.exit_distance_05.min()) if len(trials) > 1 else None,
                "forty": _number(player["forty"]), "movement_routes": int(routes.game_exit_distance_05.notna().sum()),
                "timed_routes": len(timed), "games": int(routes.game_id.nunique()),
                "anticipatory": int(timed.throw_after_break.lt(0).sum()),
                "early": int(timed.throw_after_break.between(0, .5).sum()),
                "later": int(timed.throw_after_break.gt(.5).sum())}
        cards.append(card)
        portrait = PORTRAIT_IDS.get(pid)
        person = {**card, "position": player["nfl_position"],
                  "portrait_url": PORTRAIT_PREFIX + portrait if portrait else None,
                  "trials": [], "routes": []}
        for number, trial in enumerate(trials.to_dict("records"), 1):
            trace = trace_record(cf[(pid, trial["event_id"])], trial, "combine")
            person["trials"].append({**trace, "label": f"Attempt {number} · {trial['drill_name']}",
                "event_id": str(trial["event_id"]), "progress": _number(trial["exit_distance_05"]),
                "entry_speed": trial["entry_speed"], "turn_angle": trial["turn_angle"]})
        for row in routes.to_dict("records"):
            trace = trace_record(gf[(row["game_id"], row["play_id"], pid)], row, "game")
            flags.append({"nfl_id": pid, "game_id": row["game_id"], "play_id": row["play_id"],
                          "interior_turn_flag": trace["interior_turn_flag"]})
            person["routes"].append({**trace,
                "label": f"{row['game_id']} · play {row['play_id']} · vs {row['opponent']}",
                "game_id": int(row["game_id"]), "play_id": int(row["play_id"]),
                "team": str(row["team_abbr"]) if pd.notna(row["team_abbr"]) else None,
                "progress": _number(row["game_exit_distance_05"]), "entry_speed": row["game_entry_speed"],
                "turn_angle": row["game_turn_angle"], "coverage": str(row["team_coverage_man_zone"]),
                "role": str(row["lined_up_position"]), "season": int(row["season"]),
                "pass_result": str(row["pass_result"]),
                "targeted": bool(row["target"]) if pd.notna(row["target"]) else None,
                "separation": _number(row["separation_at_pass_forward"])})
        people.append(person)
    pd.DataFrame(cards).to_csv(out / "review_cards.csv", index=False)
    pd.DataFrame(flags).to_csv(out / "route_review_flags.csv", index=False)
    repeated = repeat_pairs(attempts).merge(cohort[["nfl_id", "draft_year"]], on="nfl_id", validate="one_to_one")
    look = attempts.set_index(["nfl_id", "event_id"])
    for column in ["entry_speed", "turn_angle"]:
        repeated[f"delta_{column}"] = [float(look.loc[(r.nfl_id, r.second_event_id), column] - look.loc[(r.nfl_id, r.first_event_id), column]) for r in repeated.itertuples()]
    starts = combine.assign(timestamp=pd.to_datetime(combine.time, format="ISO8601", utc=True)).groupby(["nfl_id", "event_id"]).timestamp.min()
    repeated["gap_seconds"] = [(starts.loc[(r.nfl_id, r.second_event_id)] - starts.loc[(r.nfl_id, r.first_event_id)]).total_seconds() for r in repeated.itertuples()]
    repeated["same_day"] = [starts.loc[(r.nfl_id, r.second_event_id)].date() == starts.loc[(r.nfl_id, r.first_event_id)].date() for r in repeated.itertuples()]
    repeated.to_csv(out / "repeat_context.csv", index=False)
    by_year = repeated.groupby("draft_year").agg(players=("nfl_id", "size"), mean_change=("difference_yd", "mean"),
        mean_entry_change=("delta_entry_speed", "mean"), mean_angle_change=("delta_turn_angle", "mean")).reset_index()
    by_year.to_csv(out / "repeat_by_year.csv", index=False)
    payload = {"default_player_id": default, "players": people}
    (out / "movement_review.html").write_text(render_viewer(payload))
    summary = {"default_player_id": default, "players": len(people), "combine_attempts": sum(len(p["trials"]) for p in people),
               "nfl_routes": sum(len(p["routes"]) for p in people), "html_file": "outputs/review/movement_review.html",
               "single_attempt_players": int(cohort.combine_n_attempts.eq(1).sum()),
               "players_without_usable_nfl_cuts": int((~cohort.nfl_id.isin(plays.nfl_id)).sum()),
               "interior_turn_flags": int(pd.DataFrame(flags).interior_turn_flag.sum()),
               "repeat_all_same_day": bool(repeated.same_day.all()), "repeat_gap_median_seconds": float(repeated.gap_seconds.median()),
               "repeat_by_year": by_year.to_dict("records"),
               "interpretation": "Descriptive inspection only; same-session agreement and availability do not establish a draft grade or treatment effect."}
    (out / "review_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    return summary
