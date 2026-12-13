"""Descriptive observed-defender windows around the existing validated OUT cuts.

Uses the unchanged primary anchor, verifies it again with only prethrow frames,
and reports coverage. No predictor fitting or new metric selection.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

import numpy as np
import pandas as pd

from audit_bdb2026 import align_receiver, require_unique, summarize_tracks
from audit_hitch_windows import measure_window
from wrstudy.tracking import game_clock, measure_cut, TERMINAL_EVENTS


KEYS = ["game_id", "play_id", "nfl_id"]
PLAY = KEYS[:2]
EXPECTED_WEEKLY_INPUTS = {f"input_2023_w{week:02d}.csv" for week in range(1, 19)}
SPECIFICATION = """# Existing OUT cut / observed-defender coverage extension

2026-10-28, after the strict prethrow HITCH stop-and-return feasibility failed.
This is an exploratory context/measurement extension of the completed OUT study,
not an independent confirmatory prediction study. No regression or metric search.

1. Preserve the existing out-cut-v2.2-midpoint anchors in analysis_plays.parquet.
   Require all 18 weekly 2023 input files from the 2026 competition. Join
   exact game/play/player IDs, keeping all input defenders. Align raw shared
   receiver coordinates using the declared
   archive-clock audit, validate role/direction/season and consistent play clocks.
2. The existing detector uses outgoing positions through anchor+0.4s and a
   centered five-frame smoother. Therefore require anchor+0.6s of support strictly
   before throw. Verify a single pass_forward after the snap through terminal
   on a completion, incompletion or interception. Require anchor-0.5s >=snap
   and terminal after all support.
3. Re-run that unchanged detector on prethrow receiver data and require the same
   timestamp as the original anchor. No redefinition to improve a defender result.
4. Use the raw fixed-duration anchor-0.5..+0.5s receiver/defender window. Choose
   nearest observed coverage defender at start and retain its ID throughout.
   Require all 11 frames. Report distance start/end/change and nearest-ID switches.
5. For +/-one-frame timing stress retain defender ID and report loss of full
   prethrow support. Record whether reselecting at shifted start changes identity.
6. Report target/coverage strata and every player's count, including zero windows.
   More routes do not increase the independent Combine sample. No player ranking,
   causal claim, or prediction improvement follows from these window counts.

Post-review descriptive check. Compare the endpoint distance to the initial
defender against that to the nearest observed coverage defender at +0.5s.
Count changes of identity at the endpoint separately from any in-window switch.
Count windows where distance to the initial defender strictly increases while
distance to the nearest observed defender strictly decreases from the same start.

This late-throw subset cannot represent all OUT routes, especially anticipatory
passes. A geometric turn midpoint is not a foot plant. Partial defender coverage
requires the term nearest observed coverage defender, not assigned defender.
"""


def _input_index(paths, require_complete_2023):
    """Check the entire inventory before reading any weekly tracking rows."""
    entries = {}
    for path in paths:
        base = Path(path).name
        match = re.fullmatch(r"input_(\d{4})_w(\d{2})\.csv", base)
        if not match:
            continue
        if base in entries:
            raise ValueError(f"Duplicate input file name: {base}")
        entries[base] = (int(match[1]), int(match[2]), path)
    if not entries:
        raise ValueError("No official input_YEAR_wWW.csv files found in the specified source")
    if require_complete_2023 and entries.keys() != EXPECTED_WEEKLY_INPUTS:
        missing = sorted(EXPECTED_WEEKLY_INPUTS - entries.keys())
        unexpected = sorted(entries.keys() - EXPECTED_WEEKLY_INPUTS)
        raise ValueError(f"Expected exactly 18 weekly 2023 inputs. Missing {missing}. Unexpected {unexpected}.")
    return [(base, *entries[base]) for base in sorted(entries)]


def input_members(source: Path, *, require_complete_2023: bool = False):
    """Read identical official input CSVs from either a ZIP or extracted folder."""
    if source.is_file():
        with zipfile.ZipFile(source) as z:
            paths = (info.filename for info in z.infolist() if not info.is_dir())
            for base, season, week, name in _input_index(paths, require_complete_2023):
                yield base, season, week, z.read(name)
    elif source.is_dir():
        paths = (path for path in source.rglob("input_*_w*.csv") if path.is_file())
        for base, season, week, path in _input_index(paths, require_complete_2023):
            yield base, season, week, path.read_bytes()
    else:
        raise FileNotFoundError(f"Official 2026 tracking source not found: {source}")


def endpoint_summary(complete: pd.DataFrame) -> dict:
    """Contrast gaps to the initial and currently nearest observed defenders.

    The initial defender is the nearest observed one at −0.5 s, so both changes
    use exactly the same starting distance. A mid-window switch can reverse by
    +0.5 s. The endpoint contrast uses only the two boundary frames.
    """
    if complete.empty:
        return {"nearest_defender_changed_at_end_routes": 0,
                "fixed_gap_grew_nearest_gap_shrank_routes": 0,
                "median_fixed_minus_nearest_at_end_yd_changed": None,
                "minimum_observed_coverage_defenders": None,
                "maximum_observed_coverage_defenders": None}
    if not complete.selected_defender_id.eq(complete.nearest_at_start_id).all():
        raise ValueError("Endpoint comparison requires the nearest observed defender at window start")
    changed = complete.nearest_at_start_id.ne(complete.nearest_at_end_id)
    gap = complete.distance_end_yd - complete.nearest_distance_end_yd
    if (gap < -1e-9).any() or (gap[~changed].abs() > 1e-9).any():
        raise ValueError("Nearest observed distance is inconsistent with fixed-defender distance")
    opposite = (complete.distance_end_yd.gt(complete.distance_start_yd)
                & complete.nearest_distance_end_yd.lt(complete.distance_start_yd))
    return {
        "nearest_defender_changed_at_end_routes": int(changed.sum()),
        "fixed_gap_grew_nearest_gap_shrank_routes": int(opposite.sum()),
        "median_fixed_minus_nearest_at_end_yd_changed": float(gap[changed].median()) if changed.any() else None,
        "minimum_observed_coverage_defenders": int(complete.observed_defenders_at_start.min()),
        "maximum_observed_coverage_defenders": int(complete.observed_defenders_at_start.max()),
    }


def run(root: Path, tracking_input: Path | None = None) -> dict:
    out = root / "outputs/external_audit/out_defender_windows"
    cache = root / "data/cache/bdb2026"
    out.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    (out / "specification.md").write_text(SPECIFICATION)
    source = Path(tracking_input) if tracking_input is not None else root / "data/external/bdb2026/nfl-big-data-bowl-2026-analytics.zip"
    archive_hash = None
    if source.is_file():
        with source.open("rb") as f:
            archive_hash = hashlib.file_digest(f, "sha256").hexdigest()
    primary = pd.read_parquet(root / "data/derived/analysis_plays.parquet")
    require_unique(primary, KEYS, "primary OUT cuts")
    selected = pd.MultiIndex.from_frame(primary[PLAY].drop_duplicates())
    collected, track_indexes, members = [], [], []
    for name, season, week, raw in input_members(source, require_complete_2023=True):
        digest = hashlib.sha256(raw).hexdigest()
        frame = pd.read_csv(io.BytesIO(raw))
        members.append({"file": name, "season": season, "week": week, "sha256": digest,
                        "bytes": len(raw), "rows": len(frame), "columns": list(frame)})
        del raw
        tracks = summarize_tracks(frame, "input")
        tracks["season"], tracks["week"] = season, week
        track_indexes.append(tracks)
        mask = pd.MultiIndex.from_frame(frame[PLAY]).isin(selected)
        collected.append(frame.loc[mask].copy())
    source_manifest = {"source_type": "zip" if source.is_file() else "extracted_directory",
        "archive_sha256": archive_hash, "members": members,
        "source_url": "https://www.kaggle.com/competitions/nfl-big-data-bowl-2026-analytics/data",
        "terms": "CC BY-NC4.0 and competition access/redistribution terms; official inputs read in place"}
    (out / "source_manifest.json").write_text(json.dumps(source_manifest, indent=2) + "\n")
    input_index = pd.concat(track_indexes, ignore_index=True)
    require_unique(input_index, KEYS, "archive input track index")
    input_index.to_csv(out / "input_track_audit.csv", index=False)
    plays = input_index.groupby(PLAY).agg(first_frame_values=("first_frame", "nunique"),
        last_frame_values=("last_frame", "nunique"), all_input_tracks_valid=("valid_track", "all")).reset_index()
    plays["input_clock_spans_agree"] = plays.first_frame_values.eq(1) & plays.last_frame_values.eq(1)
    plays.to_csv(out / "play_clock_audit.csv", index=False)
    matching = primary.merge(input_index.rename(columns={c: "input_" + c for c in input_index if c not in KEYS}),
        on=KEYS, how="inner", validate="one_to_one")
    matching = matching.merge(plays[PLAY + ["input_clock_spans_agree", "all_input_tracks_valid"]], on=PLAY, validate="many_to_one")
    if matching.empty:
        raise ValueError("No shared OUT receiver tracks in the supplied inputs; no windows computed")
    external = pd.concat(collected, ignore_index=True)
    external.to_parquet(cache / "out_play_input.parquet", index=False)
    local = pd.read_parquet(root / "data/cache/out_tracking.parquet")
    local_groups = {key: f for key, f in local.groupby(KEYS)}
    external_groups = {key: f for key, f in external.groupby(KEYS)}
    rows = []
    for route in matching.itertuples():
        key = tuple(getattr(route, k) for k in KEYS)
        record = {k: getattr(route, k) for k in KEYS + ["display_name", "target", "team_coverage_man_zone", "play_direction",
            "break_timestamp", "throw_after_break", "break_after_snap", "terminal_after_break", "season", "pass_result"]}
        if (not route.input_valid_track or not route.input_clock_spans_agree or not route.all_input_tracks_valid
                or route.play_direction != route.input_play_direction or route.season != route.input_season
                or route.input_player_side != "Offense" or route.input_player_position != "WR"
                or route.input_player_role != ("Targeted Receiver" if route.target else "Other Route Runner")):
            record["alignment_status"] = "invalid_track_or_metadata"
        else:
            record.update(align_receiver(external_groups[key], local_groups[key]))
        rows.append(record)
    aligned = pd.DataFrame(rows)
    clocks = aligned[aligned.alignment_status.eq("aligned")].groupby(PLAY).external_frame_one_timestamp.nunique()
    conflict = set(clocks[clocks.gt(1)].index)
    aligned["within_play_clock_conflict"] = [tuple(k) in conflict for k in aligned[PLAY].itertuples(index=False, name=None)]
    aligned.to_csv(out / "receiver_alignment.csv", index=False)
    clock_map = aligned[aligned.alignment_status.eq("aligned") & ~aligned.within_play_clock_conflict][PLAY + ["external_frame_one_timestamp"]].drop_duplicates()
    external = external.merge(clock_map, on=PLAY, how="inner", validate="many_to_one")
    external["timestamp"] = pd.to_datetime(external.external_frame_one_timestamp, utc=True, format="ISO8601") + pd.to_timedelta((external.frame_id - 1) * 100, unit="ms")
    defenders = {key: f for key, f in external.groupby(PLAY)}
    rows = []
    for row in aligned.itertuples():
        record = row._asdict(); record.pop("Index", None)
        key = tuple(getattr(row, k) for k in KEYS)
        if row.alignment_status != "aligned" or row.within_play_clock_conflict:
            record["window_status"] = "no_verified_clock"; rows.append(record); continue
        f = local_groups[key].copy()
        f["timestamp"] = pd.to_datetime(f.time, format="ISO8601", utc=True)
        f = f.sort_values("timestamp")
        clock = game_clock(f.event, row.pass_result)
        if clock.release is None:
            record["window_status"] = clock.release_status
            rows.append(record)
            continue
        snap, throw = f.timestamp.iloc[clock.snap], f.timestamp.iloc[clock.release]
        terminals = f.loc[f.event.isin(TERMINAL_EVENTS | {"pass_tipped", "autoevent_passinterrupted"}) & f.timestamp.gt(snap), "timestamp"]
        cutoff = min(throw, terminals.min()) if len(terminals) else throw
        anchor = pd.Timestamp(row.break_timestamp)
        if anchor - pd.Timedelta(500, unit="ms") < snap:
            record["window_status"] = "window_starts_before_snap"; rows.append(record); continue
        if anchor + pd.Timedelta(600, unit="ms") >= cutoff:
            record["window_status"] = "insufficient_prethrow_or_terminal_support"; rows.append(record); continue
        prethrow = f[f.timestamp.lt(cutoff)].copy()
        detected = measure_cut(prethrow, kind="game", play_direction=row.play_direction)
        if detected.get("qc_status") != "ok" or pd.Timestamp(detected["break_timestamp"]) != anchor:
            record["window_status"] = "anchor_not_reproduced_prethrow"; rows.append(record); continue
        record["anchor_reproduced_prethrow"] = True
        result = measure_window(prethrow, defenders[key[:2]], anchor)
        record.update(result)
        if result["window_status"] == "complete":
            for offset, label in [(-1, "early"), (1, "late")]:
                shifted_anchor = anchor + pd.Timedelta(offset * 100, unit="ms")
                if shifted_anchor - pd.Timedelta(500, unit="ms") < snap or shifted_anchor + pd.Timedelta(600, unit="ms") >= cutoff:
                    shifted = {"window_status": "insufficient_shifted_support"}
                else:
                    shifted = measure_window(prethrow, defenders[key[:2]], shifted_anchor, result["selected_defender_id"])
                record.update({label + "_" + k: v for k, v in shifted.items()})
            values = [record.get(label + "_distance_change_yd", np.nan) for label in ["early", "late"]]
            record["both_shifts_complete"] = all(np.isfinite(values))
            record["max_timing_change_yd"] = max([abs(v - result["distance_change_yd"]) for v in values if np.isfinite(v)] or [np.nan])
        rows.append(record)
    audit = pd.DataFrame(rows)
    audit.to_csv(out / "route_window_audit.csv", index=False)
    complete = audit[audit.window_status.eq("complete")]
    per_player = primary[primary.season.eq(2023)].groupby(["nfl_id", "display_name"]).size().rename("original_2023_OUT_cuts").reset_index()
    per_player = per_player.set_index("nfl_id")
    per_player["matched_input_routes"] = matching.groupby("nfl_id").size().reindex(per_player.index).fillna(0).astype(int)
    per_player["complete_windows"] = complete.groupby("nfl_id").size().reindex(per_player.index).fillna(0).astype(int)
    per_player["complete_man_windows"] = complete[complete.team_coverage_man_zone.eq("MAN_COVERAGE")].groupby("nfl_id").size().reindex(per_player.index).fillna(0).astype(int)
    per_player.to_csv(out / "per_player_coverage.csv")
    funnel = []
    for stage, sample in [("original_OUT_cuts_all_seasons", primary), ("original_OUT_cuts_2023", primary[primary.season.eq(2023)]),
                          ("matched_archive_input", matching), ("aligned_input", audit[audit.alignment_status.eq("aligned") & ~audit.within_play_clock_conflict]),
                          ("complete_prethrow_fixed_defender_windows", complete)]:
        for stratum, subset in [("all", sample), ("man", sample[sample.team_coverage_man_zone.eq("MAN_COVERAGE")]),
                                ("targeted", sample[sample.target]), ("untargeted", sample[~sample.target])]:
            funnel.append({"stage": stage, "stratum": stratum, "routes": len(subset), "players": subset.nfl_id.nunique(), "games": subset.game_id.nunique()})
    pd.DataFrame(funnel).to_csv(out / "sample_funnel.csv", index=False)
    summary = {"study_type": "descriptive extension of unchanged OUT anchor; no predictive refitting",
        "predictive_models_fitted": 0, "upstream_archive_sha256": archive_hash,
        "tracking_member_hashes": {m["file"]: m["sha256"] for m in members},
        "original_2023_out_cuts": int(primary.season.eq(2023).sum()),
        "matched_input_routes": len(matching), "matched_input_players": matching.nfl_id.nunique(),
        "alignment_status_counts": audit.alignment_status.value_counts().to_dict(), "within_play_clock_conflicts": len(conflict),
        "window_status_counts": audit.window_status.value_counts().to_dict(),
        "complete_windows": len(complete), "complete_window_players": complete.nfl_id.nunique(),
        "complete_man_windows": int(complete.team_coverage_man_zone.eq("MAN_COVERAGE").sum()),
        "complete_man_players": complete.loc[complete.team_coverage_man_zone.eq("MAN_COVERAGE"), "nfl_id"].nunique(),
        "targeted_complete_windows": int(complete.target.sum()), "untargeted_complete_windows": int((~complete.target).sum()),
        "nearest_defender_switch_routes": int(complete.nearest_id_switches.gt(0).sum()) if len(complete) else 0,
        **endpoint_summary(complete),
        "both_timing_shifts_complete": int(complete.both_shifts_complete.sum()) if len(complete) else 0,
        "early_timing_shift_status_counts": complete.early_window_status.value_counts().to_dict() if len(complete) else {},
        "late_timing_shift_status_counts": complete.late_window_status.value_counts().to_dict() if len(complete) else {},
        "median_maximum_timing_change_yd": float(complete.max_timing_change_yd.median()) if len(complete) else None,
        "median_maximum_timing_change_yd_both_shifts": float(complete.loc[complete.both_shifts_complete, "max_timing_change_yd"].median()) if len(complete) and complete.both_shifts_complete.any() else None,
        "timing_summary_note": "The overall maximum-change summary uses available shifts; report lost late support separately and the two-sided subset explicitly.",
        "early_reselected_defender_changes": int(complete.early_fixed_differs_from_nearest_at_start.eq(True).sum()) if len(complete) else 0,
        "late_reselected_defender_changes": int(complete.late_fixed_differs_from_nearest_at_start.eq(True).sum()) if len(complete) else 0,
        "maximum_timing_change_yd": float(complete.max_timing_change_yd.max()) if len(complete) else None,
        "complete_routes_per_player": complete.groupby("nfl_id").size().describe().to_dict() if len(complete) else {},
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "input_hashes": {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in
            [root / "data/derived/analysis_plays.parquet", root / "data/cache/out_tracking.parquet",
             out / "input_track_audit.csv", out / "play_clock_audit.csv"]},
        "interpretation": "Late-throw, selected observed defenders; supports mechanism inspection, not new independent prospects or demonstrated predictive value."}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=int, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2, default=int, allow_nan=False))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--tracking-input", type=Path, help="Official2026ZIP or extracted folder containing input_YEAR_wWW.csv files")
    args = parser.parse_args()
    run(args.root.resolve(), args.tracking_input.resolve() if args.tracking_input else None)
