"""Inspect the official 2026 ZIP and align overlapping WR HITCH trajectories.

Descriptive coverage only: no NFL break detector, defender outcome, or model.
Read ZIP members in place; save private audit caches, never publish raw tracks.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

import numpy as np
import pandas as pd


KEYS = ["game_id", "play_id", "nfl_id"]
PLAY = KEYS[:2]
# Declared before inspecting alignment results. Raw positions are rounded to .01 yd.
ALIGNMENT_SPEC = {
    "min_frames": 10,
    "minimum_fraction_external_track": 0.8,
    "max_rmse_yd": 0.03,
    "max_point_error_yd": 0.06,
    "runner_up_rmse_margin_yd": 0.02,
    "time_grid_seconds": 0.1,
    "max_accumulated_local_grid_error_seconds": 0.006,
    "interpretation": "Matching tolerance, not a sensor accuracy estimate. No interpolation or coordinate transform.",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def require_unique(frame: pd.DataFrame, keys: list[str], label: str) -> None:
    if frame[keys].isna().any().any() or frame.duplicated(keys).any():
        raise ValueError(f"{label}: null or duplicate keys {keys}")


def summarize_tracks(frame: pd.DataFrame, phase: str) -> pd.DataFrame:
    required = KEYS + ["frame_id", "x", "y"]
    if set(required) - set(frame):
        raise ValueError(f"{phase} missing required columns")
    if frame[KEYS + ["frame_id"]].isna().any().any():
        raise ValueError(f"{phase}: null track/frame keys")
    frame = frame.copy()
    frame["finite_xy"] = np.isfinite(frame[["x", "y"]]).all(axis=1)
    groups = frame.groupby(KEYS, sort=True)
    specs = {"frames": ("frame_id", "size"), "unique_frames": ("frame_id", "nunique"),
             "first_frame": ("frame_id", "min"), "last_frame": ("frame_id", "max"),
             "finite_xy": ("finite_xy", "all")}
    if phase == "input":
        for col in ["player_role", "player_side", "player_position", "play_direction", "player_to_predict"]:
            specs[col] = (col, "first")
            specs[col + "_values"] = (col, "nunique")
    out = groups.agg(**specs).reset_index()
    out["duplicate_frames"] = out.frames - out.unique_frames
    out["continuous_frames"] = out.unique_frames.eq(out.last_frame - out.first_frame + 1)
    out["valid_track"] = out.finite_xy & out.continuous_frames & out.duplicate_frames.eq(0)
    if phase == "input":
        out["constant_metadata"] = out[[c + "_values" for c in
            ["player_role", "player_side", "player_position", "play_direction", "player_to_predict"]]].eq(1).all(axis=1)
        out["valid_track"] &= out.constant_metadata
    return out


def align_receiver(external: pd.DataFrame, local: pd.DataFrame) -> dict:
    """Find a unique integer 10 Hz clock offset using raw coordinates only.

    Mapping: local_index = external_frame_id - 1 + offset_frames.
    Both tracks must have unique, complete clocks. Keep runner-up evidence.
    """
    result = {"alignment_status": "invalid_track"}
    e = external.sort_values("frame_id").reset_index(drop=True)
    l = local.copy()
    l["timestamp"] = pd.to_datetime(l.time, format="ISO8601", utc=True, errors="coerce")
    l = l.sort_values("timestamp").reset_index(drop=True)
    if l.timestamp.isna().any() or l.timestamp.duplicated().any() or e.frame_id.duplicated().any():
        return result
    if len(e) < ALIGNMENT_SPEC["min_frames"] or len(l) < ALIGNMENT_SPEC["min_frames"]:
        return {"alignment_status": "short_track"}
    elapsed = (l.timestamp - l.timestamp.iloc[0]).dt.total_seconds().to_numpy()
    grid_error = np.abs(elapsed - np.arange(len(l)) / 10)
    if not np.allclose(l.timestamp.diff().dt.total_seconds().iloc[1:], .1, atol=.006, rtol=0):
        return result
    if grid_error.max() > ALIGNMENT_SPEC["max_accumulated_local_grid_error_seconds"]:
        return result
    frame_ids = e.frame_id.to_numpy(dtype=float)
    if not np.equal(frame_ids, np.round(frame_ids)).all() or not np.equal(np.diff(frame_ids), 1).all():
        return result
    if not np.isfinite(e[["x", "y"]]).all().all() or not np.isfinite(l[["x", "y"]]).all().all():
        return result
    ei = frame_ids.astype(int) - 1
    exy, lxy = e[["x", "y"]].to_numpy(), l[["x", "y"]].to_numpy()
    needed = max(ALIGNMENT_SPEC["min_frames"], int(np.ceil(len(e) * ALIGNMENT_SPEC["minimum_fraction_external_track"])))
    candidates = []
    for offset in range(-int(ei[-1]), len(l) - int(ei[0])):
        li = ei + offset
        mask = (li >= 0) & (li < len(l))
        if int(mask.sum()) < needed:
            continue
        errors = np.linalg.norm(exy[mask] - lxy[li[mask]], axis=1)
        candidates.append((float(np.sqrt(np.mean(errors ** 2))), -int(mask.sum()), offset, float(errors.max())))
    if not candidates:
        return {"alignment_status": "insufficient_overlap"}
    candidates.sort()
    rmse, negative_n, offset, maximum = candidates[0]
    runner = candidates[1][0] if len(candidates) > 1 else np.nan
    margin = runner - rmse
    unique = not np.isfinite(runner) or margin >= ALIGNMENT_SPEC["runner_up_rmse_margin_yd"]
    good = rmse <= ALIGNMENT_SPEC["max_rmse_yd"] and maximum <= ALIGNMENT_SPEC["max_point_error_yd"]
    origin = l.timestamp.iloc[0] + pd.Timedelta(offset * 100, unit="ms")
    last = origin + pd.Timedelta((int(e.frame_id.max()) - 1) * 100, unit="ms")
    result = {"alignment_status": "aligned" if good and unique else "ambiguous_offset" if good else "coordinate_mismatch",
              "offset_frames": offset, "matched_frames": -negative_n, "external_frames": len(e),
              "rmse_yd": rmse, "max_error_yd": maximum, "runner_up_rmse_yd": runner,
              "max_local_grid_error_s": float(grid_error.max()),
              "runner_up_margin_yd": margin, "external_frame_one_timestamp": origin.isoformat(),
              "last_input_timestamp": last.isoformat()}
    for event, label in [("ball_snap", "snap"), ("pass_forward", "throw")]:
        times = l.loc[l.event.eq(event), "timestamp"]
        result[label + "_events"] = len(times)
        if len(times) == 1:
            result["last_input_after_" + label + "_s"] = (last - times.iloc[0]).total_seconds()
    return result


def verify_output_continuation(external: pd.DataFrame, local: pd.DataFrame, last_input: str) -> dict:
    """Test the proposed next-frame continuation on every output coordinate.

    This is an input-anchored boundary check, separate from an independent
    output-only alignment. Short output tracks need not infer a new clock.
    """
    e = external.sort_values("frame_id").reset_index(drop=True)
    timestamps = pd.to_datetime(local.time, format="ISO8601", utc=True, errors="coerce")
    if timestamps.isna().any() or timestamps.duplicated().any() or e.frame_id.duplicated().any():
        return {"output_continuation_status": "invalid_track"}
    if e.empty or e.frame_id.min() != 1 or not np.equal(np.diff(e.frame_id), 1).all():
        return {"output_continuation_status": "invalid_track"}
    expected = pd.Timestamp(last_input) + pd.to_timedelta(e.frame_id.to_numpy(dtype=int) * 100, unit="ms")
    l = local.set_index(timestamps).reindex(expected)
    if not np.isfinite(l[["x", "y"]]).all().all() or not np.isfinite(e[["x", "y"]]).all().all():
        return {"output_continuation_status": "missing_local_frames"}
    errors = np.linalg.norm(e[["x", "y"]].to_numpy() - l[["x", "y"]].to_numpy(), axis=1)
    rmse, maximum = float(np.sqrt(np.mean(errors ** 2))), float(errors.max())
    good = rmse <= ALIGNMENT_SPEC["max_rmse_yd"] and maximum <= ALIGNMENT_SPEC["max_point_error_yd"]
    return {"output_continuation_status": "verified" if good else "coordinate_mismatch",
            "output_continuation_frames": len(e), "output_continuation_rmse_yd": rmse,
            "output_continuation_max_error_yd": maximum,
            "output_first_local_event": l.event.iloc[0], "output_last_local_event": l.event.iloc[-1]}


def count_routes(frame: pd.DataFrame) -> dict:
    return {"routes": len(frame), "players": int(frame.nfl_id.nunique()),
            "plays": int(frame[PLAY].drop_duplicates().shape[0]), "games": int(frame.game_id.nunique())}


def audit(root: Path, archive: Path) -> dict:
    out = root / "outputs/external_audit/bdb2026"
    cache = root / "data/cache/bdb2026"
    out.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    routes = pd.read_csv(root / "outputs/external_audit/hitch_context_join_audit.csv")
    require_unique(routes, KEYS, "eligible routes")
    selected_plays = pd.MultiIndex.from_frame(routes[PLAY].drop_duplicates())
    manifest = {"archive_file": str(archive.relative_to(root)) if archive.is_relative_to(root) else archive.name,
                "archive_bytes": archive.stat().st_size, "archive_sha256": sha256(archive),
                "inspected_at_utc": datetime.now(timezone.utc).isoformat(),
                "source": "User-provided official Kaggle Analytics download; moved from Desktop without modification",
                "source_url": "https://www.kaggle.com/competitions/nfl-big-data-bowl-2026-analytics/data",
                "rules_file": "rules/nfl-big-data-bowl-2026-analytics-rules-as-provided.txt",
                "rules_sha256": sha256(root / "rules/nfl-big-data-bowl-2026-analytics-rules-as-provided.txt"),
                "license": "CC BY-NC 4.0 with competition access/redistribution terms",
                "members": []}
    track_lists = {"input": [], "output": []}
    kept = {"input": [], "output": []}
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("Duplicate ZIP member names")
        for info in z.infolist():
            member_path = PurePosixPath(info.filename)
            if member_path.is_absolute() or ".." in member_path.parts:
                raise ValueError("Unsafe ZIP member name")
            if info.is_dir():
                continue
            raw = z.read(info)  # validates CRC; never executes/extracts archive content
            record = {"member": info.filename, "bytes": info.file_size, "compressed_bytes": info.compress_size,
                      "crc32": f"{info.CRC:08x}", "sha256": hashlib.sha256(raw).hexdigest()}
            if member_path.suffix != ".csv":
                manifest["members"].append(record)
                continue
            frame = pd.read_csv(io.BytesIO(raw))
            del raw
            record.update(rows=len(frame), columns=list(frame), missing_counts={k: int(v) for k, v in frame.isna().sum().items()})
            name = member_path.name
            if name == "supplementary_data.csv":
                require_unique(frame, PLAY, "supplementary data")
                supplementary = frame
                record["seasons"] = sorted(map(int, frame.season.unique()))
                frame.groupby(["season", "week"]).size().rename("plays").to_csv(out / "supplementary_coverage.csv")
            else:
                match = re.fullmatch(r"(input|output)_(\d{4})_w(\d{2})\.csv", name)
                if match is None:
                    raise ValueError(f"Unexpected CSV member: {name}")
                phase, year, week = match.groups()
                record.update(phase=phase, season=int(year), week=int(week))
                tracks = summarize_tracks(frame, phase)
                tracks["season"], tracks["week"] = int(year), int(week)
                track_lists[phase].append(tracks)
                matched = pd.MultiIndex.from_frame(frame[PLAY]).isin(selected_plays)
                kept[phase].append(frame.loc[matched].copy())
                print(f"Inspected {name}: {len(frame):,} frames / {len(tracks):,} tracks", flush=True)
            manifest["members"].append(record)
    manifest["zip_crc_verified"] = True
    (out / "archive_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    all_tracks = {}
    retained = {}
    for phase in ["input", "output"]:
        tracks = pd.concat(track_lists[phase], ignore_index=True)
        require_unique(tracks, KEYS, f"{phase} track index across files")
        tracks.to_csv(out / f"{phase}_track_audit.csv", index=False)
        all_tracks[phase] = tracks
        retained[phase] = pd.concat(kept[phase], ignore_index=True)
        retained[phase].to_parquet(cache / f"hitch_play_{phase}.parquet", index=False)
    inputs, outputs = all_tracks["input"], all_tracks["output"]
    role_map = inputs[KEYS + ["player_role", "player_side", "player_position", "player_to_predict"]]
    output_roles = outputs.merge(role_map, on=KEYS, how="left", validate="one_to_one", indicator=True)
    output_roles.groupby(["player_role", "player_to_predict"], dropna=False).size().rename("tracks").to_csv(out / "output_role_coverage.csv")
    play_counts = inputs.groupby(PLAY).agg(players=("nfl_id", "nunique"), first_frame=("first_frame", "min"),
        last_frame=("last_frame", "max"), season=("season", "first"), week=("week", "first"),
        first_frame_values=("first_frame", "nunique"), last_frame_values=("last_frame", "nunique"),
        all_input_tracks_valid=("valid_track", "all"))
    play_counts["input_clock_spans_agree"] = play_counts.first_frame_values.eq(1) & play_counts.last_frame_values.eq(1)
    output_spans = outputs.groupby(PLAY).agg(output_first_frame_values=("first_frame", "nunique"),
        output_last_frame_values=("last_frame", "nunique"), all_output_tracks_valid=("valid_track", "all"))
    output_spans["output_clock_spans_agree"] = output_spans.output_first_frame_values.eq(1) & output_spans.output_last_frame_values.eq(1)
    play_counts = play_counts.join(output_spans, how="left", validate="one_to_one")
    defense = inputs[inputs.player_side.eq("Defense")].groupby(PLAY).nfl_id.nunique()
    coverage = inputs[inputs.player_role.eq("Defensive Coverage")].groupby(PLAY).nfl_id.nunique()
    play_counts["observed_defenders"] = defense.reindex(play_counts.index).fillna(0).astype(int)
    play_counts["observed_coverage_defenders"] = coverage.reindex(play_counts.index).fillna(0).astype(int)
    play_counts.reset_index().to_csv(out / "play_coverage.csv", index=False)
    overlap = routes.merge(inputs.rename(columns={c: "input_" + c for c in inputs if c not in KEYS}),
        on=KEYS, how="left", validate="one_to_one")
    overlap = overlap.merge(outputs.rename(columns={c: "output_" + c for c in outputs if c not in KEYS}),
        on=KEYS, how="left", validate="one_to_one")
    overlap["input_present"] = overlap.input_frames.notna()
    overlap["output_present"] = overlap.output_frames.notna()
    overlap["direction_agrees"] = overlap.input_present & overlap.play_direction.eq(overlap.input_play_direction)
    overlap["target_role_agrees"] = overlap.input_present & overlap.target.eq(overlap.input_player_role.eq("Targeted Receiver"))
    overlap["season_agrees"] = overlap.input_present & overlap.season.eq(overlap.input_season)
    overlap = overlap.merge(play_counts[["input_clock_spans_agree", "output_clock_spans_agree", "all_input_tracks_valid"]].reset_index(),
        on=PLAY, how="left", validate="many_to_one")
    overlap.to_csv(out / "hitch_overlap.csv", index=False)
    selected = overlap[overlap.input_present].copy()
    selected_keys = pd.MultiIndex.from_frame(selected[KEYS])
    local_chunks = []
    for year in sorted(selected.season.unique()):
        for chunk in pd.read_csv(root / f"nfl-big-data-bowl-2027/game_tracking_{year}.csv",
                usecols=KEYS + ["time", "x", "y", "s", "event"], chunksize=250000):
            keep = pd.MultiIndex.from_frame(chunk[KEYS]).isin(selected_keys)
            if keep.any():
                local_chunks.append(chunk.loc[keep])
        print(f"Scanned shared local trajectories for season {year}", flush=True)
    local = pd.concat(local_chunks, ignore_index=True) if local_chunks else pd.DataFrame(columns=KEYS + ["time", "x", "y", "s", "event"])
    local.to_parquet(cache / "local_hitch_receivers.parquet", index=False)
    local_groups = {key: group for key, group in local.groupby(KEYS)}
    input_groups = {key: group for key, group in retained["input"].groupby(KEYS)}
    output_groups = {key: group for key, group in retained["output"].groupby(KEYS)}
    aligned_rows = []
    for route in selected.itertuples():
        key = tuple(getattr(route, k) for k in KEYS)
        row = dict(zip(KEYS, map(int, key)))
        if key not in local_groups:
            row["alignment_status"] = "missing_local_track"
        elif not route.input_valid_track or not route.input_clock_spans_agree or not route.all_input_tracks_valid:
            row["alignment_status"] = "invalid_external_track_or_play_clock"
        elif not route.direction_agrees or not route.season_agrees or not route.target_role_agrees:
            row["alignment_status"] = "metadata_disagreement"
        else:
            row.update(align_receiver(input_groups[key], local_groups[key]))
            if row["alignment_status"] == "aligned" and key in output_groups:
                row.update(verify_output_continuation(output_groups[key], local_groups[key], row["last_input_timestamp"]))
                # Independently align output; only then compare to hypothesized restart.
                output_alignment = align_receiver(output_groups[key], local_groups[key])
                row.update({"output_" + k: v for k, v in output_alignment.items()})
                if output_alignment["alignment_status"] == "aligned":
                    delta = pd.Timestamp(output_alignment["external_frame_one_timestamp"]) - pd.Timestamp(row["last_input_timestamp"])
                    row["output_first_after_input_last_s"] = delta.total_seconds()
        aligned_rows.append(row)
    alignment = pd.DataFrame(aligned_rows, columns=None if aligned_rows else KEYS + ["alignment_status"])
    alignment.to_csv(out / "alignment_audit.csv", index=False)
    joined = overlap.merge(alignment, on=KEYS, how="left", validate="one_to_one")
    # Multiple cohort receivers on a play must independently infer the same clock.
    clocks = joined[joined.alignment_status.eq("aligned")].groupby(PLAY).external_frame_one_timestamp.nunique()
    conflicts = set(clocks[clocks.gt(1)].index)
    joined["within_play_clock_conflict"] = [tuple(k) in conflicts for k in joined[PLAY].itertuples(index=False, name=None)]
    joined["alignment_usable"] = joined.alignment_status.eq("aligned") & ~joined.within_play_clock_conflict
    attempts = pd.read_csv(root / "outputs/external_audit/combine_braking/attempt_audit.csv")
    curl_ids = set(attempts.loc[attempts.drill_name.eq("CURL_ROUTE_RIGHT") & attempts.status.eq("measurable"), "nfl_id"])
    joined["measurable_combine_curl"] = joined.nfl_id.isin(curl_ids)
    joined.to_csv(out / "hitch_alignment_coverage.csv", index=False)
    funnel = []
    stages = [("eligible_local_hitch_all_seasons", joined),
              ("eligible_local_hitch_in_tracking_seasons", joined[joined.season.isin(inputs.season)]),
              ("external_receiver_input", joined[joined.input_present]),
              ("coordinate_aligned_input", joined[joined.alignment_usable]),
              ("aligned_input_and_measurable_combine_curl", joined[joined.alignment_usable & joined.measurable_combine_curl])]
    for stage, sample in stages:
        for stratum, subset in [("all", sample), ("man", sample[sample.team_coverage_man_zone.eq("MAN_COVERAGE")]),
                                ("targeted", sample[sample.target]), ("untargeted", sample[~sample.target])]:
            funnel.append({"stage": stage, "stratum": stratum, **count_routes(subset)})
    pd.DataFrame(funnel).to_csv(out / "sample_funnel.csv", index=False)
    usable = joined[joined.alignment_usable]
    usable.groupby("nfl_id").agg(routes=("play_id", "size"), games=("game_id", "nunique"),
        targets=("target", "sum"), measurable_combine_curl=("measurable_combine_curl", "first")).to_csv(out / "per_player_coverage.csv")
    role_counts = inputs.groupby("player_role").size().to_dict()
    summary = {"study_type": "descriptive archive, overlap and clock-alignment audit", "predictive_models_fitted": 0,
        "archive_sha256": manifest["archive_sha256"], "archive_members": len(manifest["members"]),
        "archive_uncompressed_bytes": sum(m["bytes"] for m in manifest["members"]),
        "tracking_seasons": sorted(map(int, inputs.season.unique())),
        "supplementary_seasons": sorted(map(int, supplementary.season.unique())),
        "supplementary_plays_by_season": supplementary.groupby("season").size().to_dict(),
        "input_rows": int(inputs.frames.sum()), "input_tracks": len(inputs), "input_plays": len(play_counts),
        "output_rows": int(outputs.frames.sum()), "output_tracks": len(outputs),
        "invalid_input_tracks": int((~inputs.valid_track).sum()), "invalid_output_tracks": int((~outputs.valid_track).sum()),
        "output_tracks_without_input": int(output_roles._merge.ne("both").sum()),
        "input_roles": role_counts, "observed_defenders_distribution": play_counts.observed_defenders.value_counts().sort_index().to_dict(),
        "hitch_input_overlap": count_routes(selected), "hitch_output_overlap": count_routes(joined[joined.output_present]),
        "alignment_status_counts": alignment.alignment_status.value_counts().to_dict(),
        "independent_output_alignment_status_counts": alignment.output_alignment_status.value_counts().to_dict() if "output_alignment_status" in alignment else {},
        "output_continuation_status_counts": alignment.output_continuation_status.value_counts().to_dict() if "output_continuation_status" in alignment else {},
        "output_first_local_events": alignment.output_first_local_event.value_counts(dropna=False).to_dict() if "output_first_local_event" in alignment else {},
        "within_play_clock_conflicts": len(conflicts),
        "input_play_frame_span_conflicts": int((~play_counts.input_clock_spans_agree).sum()),
        "output_play_frame_span_conflicts": int((~output_spans.output_clock_spans_agree).sum()),
        "last_input_after_throw_s": usable.last_input_after_throw_s.round(6).value_counts(dropna=False).to_dict() if len(usable) else {},
        "output_first_after_input_last_s": joined.output_first_after_input_last_s.round(6).value_counts(dropna=False).to_dict() if "output_first_after_input_last_s" in joined else {},
        "aligned_curl_overlap": count_routes(joined[joined.alignment_usable & joined.measurable_combine_curl]),
        "aligned_curl_man_overlap": count_routes(joined[joined.alignment_usable & joined.measurable_combine_curl & joined.team_coverage_man_zone.eq("MAN_COVERAGE")]),
        "alignment_specification": ALIGNMENT_SPEC,
        "artifact_hashes": {str(p.relative_to(root)): sha256(p) for p in
            [cache / "local_hitch_receivers.parquet", cache / "hitch_play_input.parquet",
             out / "hitch_alignment_coverage.csv"]},
        "paired_receiver_defender_windows": None,
        "next_gate": "Validate a receiver-only HITCH break anchor, then complete fixed-defender windows; Combine braking reliability remains unresolved.",
        "publication": "Private audit caches and row-level exports; do not redistribute raw competition coordinates."}
    # Avoid nonstandard NaN JSON keys; missing values remain explicit.
    for label in ["last_input_after_throw_s", "output_first_after_input_last_s"]:
        summary[label] = {"missing" if pd.isna(k) else str(k): int(v) for k, v in summary[label].items()}
    summary["output_first_local_events"] = {"missing" if pd.isna(k) else str(k): int(v) for k, v in summary["output_first_local_events"].items()}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=int, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2, default=int, allow_nan=False), flush=True)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--archive", type=Path, help="ZIP path; defaults to the project's external-data folder")
    args = parser.parse_args()
    root = args.root.resolve()
    archive = args.archive.resolve() if args.archive else root / "data/external/bdb2026/nfl-big-data-bowl-2026-analytics.zip"
    audit(root, archive)


if __name__ == "__main__":
    main()
