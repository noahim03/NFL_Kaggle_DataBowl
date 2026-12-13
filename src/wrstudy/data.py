"""Read the official files and create a compact, auditable WR analysis table."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from .tracking import ALGORITHM_VERSION, dash_summary, measure_cut

SPEED_OUT_NAMES = {"SPEED_OUT_LEFT", "SPEED_OUT_ROUTE_LEFT"}
RAW_FILES = ["players.csv", "combine_results.csv", "combine_tracking.csv", "games.csv",
             "player_play.csv", "game_tracking_2023.csv", "game_tracking_2024.csv", "game_tracking_2025.csv"]
TRACK_COLS = ["game_id", "play_id", "nfl_id", "time", "x", "y", "s", "a", "dir", "event"]
KEYS = ["game_id", "play_id", "nfl_id"]
TEAM_ALIASES = {"LA": "LAR"}


def canonicalize_team_context(frame: pd.DataFrame) -> pd.DataFrame:
    """Resolve observed team aliases before linking a receiver to its opponent.

    Preserve input spellings for audit. A receiver must belong to exactly one
    of two distinct, identified game participants; otherwise stop with example
    keys rather than assigning the home team as a silent fallback opponent.
    """
    result = frame.copy()
    required = ["team_abbr", "home_team_abbr", "visitor_team_abbr"]
    missing = [column for column in required if column not in result]
    if missing:
        raise ValueError(f"Team/game linkage requires columns: {missing}")
    for column in required + ["possession_team"]:
        if column not in result:
            continue
        if f"{column}_raw" not in result:
            result[f"{column}_raw"] = result[column]
        result[column] = result[column].replace(TEAM_ALIASES)
    home = result.team_abbr.eq(result.home_team_abbr)
    away = result.team_abbr.eq(result.visitor_team_abbr)
    valid = (result[required].notna().all(axis=1)
             & result[required].ne("").all(axis=1)
             & result.home_team_abbr.ne(result.visitor_team_abbr)
             & (home ^ away))
    if not valid.all():
        columns = [column for column in KEYS + required if column in result]
        examples = result.loc[~valid, columns].head(5).to_dict("records")
        raise ValueError(f"Invalid team/game linkage in {int((~valid).sum())} route rows; examples: {examples}")
    result["opponent"] = np.where(home, result.visitor_team_abbr, result.home_team_abbr)
    return result


def find_data_dir(explicit: str | Path | None = None) -> Path:
    """Discover local or Kaggle competition input, with explicit override."""
    if explicit is not None:
        candidates = [Path(explicit)]
    else:
        cwd = Path.cwd()
        candidates = [cwd, cwd / "nfl-big-data-bowl-2027", cwd.parent / "nfl-big-data-bowl-2027"]
        mounts = ([Path(os.environ["KAGGLE_INPUT_DIR"])] if os.environ.get("KAGGLE_INPUT_DIR")
                  else [cwd / "input", cwd.parent / "input"])
        for mount in mounts:
            if mount.is_dir():
                candidates.extend(p.parent for p in mount.rglob("combine_tracking.csv"))
    matches = {p.resolve() for p in candidates if all((p / f).is_file() for f in RAW_FILES)}
    if len(matches) > 1:
        raise ValueError("Multiple 2027 inputs found. Set WRSTUDY_DATA_DIR or --data-dir explicitly.")
    if matches:
        return matches.pop()
    raise FileNotFoundError("Official competition files not found. Pass --data-dir or attach nfl-big-data-bowl-2027 in Kaggle.")


def input_manifest(data_dir: Path) -> list[dict]:
    manifest = []
    for name in RAW_FILES:
        path = data_dir / name
        h = hashlib.sha256()
        with path.open("rb") as stream:
            for part in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                h.update(part)
        manifest.append({"file": name, "bytes": path.stat().st_size, "sha256": h.hexdigest()})
    return manifest


def load_cohort(data_dir: Path) -> pd.DataFrame:
    players = pd.read_csv(data_dir / "players.csv")
    results = pd.read_csv(data_dir / "combine_results.csv")
    cohort = players.merge(results, on=["nfl_id", "draft_year"], validate="one_to_one")
    cohort = cohort[cohort.combine_position.eq("WR") & cohort.nfl_position.eq("WR")].copy()
    cohort["undrafted"] = cohort.draft_overall_pick.isna().astype(int)
    return cohort.sort_values("nfl_id").reset_index(drop=True)


def combine_features(data_dir: Path, cohort: pd.DataFrame, derived: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    frames = pd.read_csv(data_dir / "combine_tracking.csv")
    frames = frames[frames.nfl_id.isin(cohort.nfl_id) & frames.entity_type.eq("PLAYER")]
    attempts, dash = [], []
    speedouts = frames[frames.drill_name.isin(SPEED_OUT_NAMES)]
    speedouts.to_parquet(derived / "combine_speedout_frames.parquet", index=False)
    for (nfl_id, event_id), group in speedouts.groupby(["nfl_id", "event_id"], sort=True):
        attempts.append({"nfl_id": nfl_id, "event_id": event_id,
                         "draft_year": int(group.draft_year.iloc[0]),
                         "drill_name": group.drill_name.iloc[0], **measure_cut(group)})
    for (nfl_id, event_id), group in frames[frames.drill_type.eq("FORTY_YARD_DASH")].groupby(["nfl_id", "event_id"], sort=True):
        dash.append({"nfl_id": nfl_id, "event_id": event_id, **dash_summary(group)})
    attempts = pd.DataFrame(attempts)
    attempts.to_csv(derived / "combine_attempts.csv", index=False)
    dash = pd.DataFrame(dash)
    dash.to_csv(derived / "dash_attempts.csv", index=False)
    valid = attempts[attempts.qc_status.eq("ok")]
    feature_cols = ["entry_speed", "turn_angle", "cut_speed", "recovery_ratio",
                    "exit_distance_03", "exit_distance_05", "exit_distance_07",
                    "exit_distance_05_early", "exit_distance_05_late"]
    summaries = valid.groupby("nfl_id")[feature_cols].median().add_prefix("combine_")
    summaries["combine_n_attempts"] = valid.groupby("nfl_id").size()
    summaries = summaries.reset_index()
    cohort = cohort.merge(summaries, on="nfl_id", how="left", validate="one_to_one")
    if len(dash):
        dm = dash[dash.qc_status.eq("ok")].groupby("nfl_id")[["dash_peak_speed", "dash_initial_speed", "dash_observed_duration", "dash_observed_distance"]].median()
        cohort = cohort.merge(dm, on="nfl_id", how="left", validate="one_to_one")
    cohort.to_csv(derived / "cohort.csv", index=False)
    return cohort, attempts


def load_route_metadata(data_dir: Path, cohort: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    pp = pd.read_csv(data_dir / "player_play.csv", low_memory=False)
    if pp.duplicated(KEYS).any():
        raise ValueError("Duplicate player-play keys in player_play.csv")
    pp = pp[pp.nfl_id.isin(cohort.nfl_id)].merge(pd.read_csv(data_dir / "games.csv"), on="game_id", validate="many_to_one")
    stages = []
    for stage, mask in [
        ("WR cohort metadata", np.ones(len(pp), dtype=bool)),
        ("Regular-season routes", pp.season_type.eq("REG")),
    ]:
        q = pp[mask]
        stages.append({"stage": stage, "players": q.nfl_id.nunique(), "plays": len(q)})
    pp = pp[pp.season_type.eq("REG") & pp.route_ran.eq("OUT")].copy()
    stages.append({"stage": "OUT route labels", "players": pp.nfl_id.nunique(), "plays": len(pp)})
    pp = pp[pp.lined_up_position.isin(["WR", "SLOT_WR"]) & pp.play_nullified_by_penalty.eq("N")].copy()
    stages.append({"stage": "WR/slot, valid play", "players": pp.nfl_id.nunique(), "plays": len(pp)})
    pp = canonicalize_team_context(pp)
    pp = pp.merge(cohort, on="nfl_id", validate="many_to_one")
    pp["experience_year"] = pp.season - pp.draft_year
    return pp, stages


def load_out_tracking(data_dir: Path, metadata: pd.DataFrame, cache: Path, fingerprint: str) -> pd.DataFrame:
    """Chunk the large CSVs; cache only eligible WR OUT trajectories."""
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / "out_tracking.parquet"
    stamp = cache / "out_tracking_fingerprint.txt"
    if path.exists() and stamp.exists() and stamp.read_text() == fingerprint:
        return pd.read_parquet(path)
    chunks = []
    keys = pd.MultiIndex.from_frame(metadata[KEYS])
    ids = set(metadata.nfl_id)
    for year in [2023, 2024, 2025]:
        print(f"Reading {year} tracking...", flush=True)
        for frame in pd.read_csv(data_dir / f"game_tracking_{year}.csv", usecols=TRACK_COLS, chunksize=350_000):
            frame = frame[frame.nfl_id.isin(ids)]
            if len(frame):
                frame = frame[pd.MultiIndex.from_frame(frame[KEYS]).isin(keys)]
                if len(frame):
                    chunks.append(frame)
    if not chunks:
        raise ValueError("No matching NFL OUT-route tracking")
    result = pd.concat(chunks, ignore_index=True).sort_values(KEYS + ["time"])
    result.to_parquet(path, index=False)
    stamp.write_text(fingerprint)
    return result


def build_features(data_dir: Path, work_dir: Path, force: bool = False) -> dict:
    """Build all features from raw files; reuse only a fingerprinted frame cache."""
    derived, cache = work_dir / "data" / "derived", work_dir / "data" / "cache"
    derived.mkdir(parents=True, exist_ok=True)
    manifest = input_manifest(data_dir)
    (derived / "input_manifest.json").write_text(json.dumps(manifest, indent=2))
    cohort, attempts = combine_features(data_dir, load_cohort(data_dir), derived)
    metadata, funnel = load_route_metadata(data_dir, cohort)
    fingerprint = hashlib.sha256((json.dumps(manifest, sort_keys=True) + metadata[KEYS].to_csv(index=False)).encode()).hexdigest()
    if force and (cache / "out_tracking_fingerprint.txt").exists():
        (cache / "out_tracking_fingerprint.txt").unlink()
    tracking = load_out_tracking(data_dir, metadata, cache, fingerprint)
    indexed = metadata.set_index(KEYS)
    records = []
    for key, group in tracking.groupby(KEYS, sort=True):
        row = indexed.loc[key]
        metric = measure_cut(group, kind="game", play_direction=row.play_direction,
                             pass_result=row.pass_result)
        records.append(dict(zip(KEYS, key)) | metric)
    metrics = pd.DataFrame(records)
    metrics.to_csv(derived / "game_cut_audit.csv", index=False)
    mapping = {c: f"game_{c}" for c in ["entry_speed", "turn_angle", "cut_speed", "exit_distance_03", "exit_distance_05", "exit_distance_07", "exit_distance_05_early", "exit_distance_05_late", "recovery_ratio"]}
    plays = metadata.merge(metrics.rename(columns=mapping), on=KEYS, how="left", validate="one_to_one")
    with_tracking = plays[plays.qc_status.notna()]
    funnel.append({"stage": "Matching raw tracking", "players": with_tracking.nfl_id.nunique(), "plays": len(with_tracking)})
    valid = plays[plays.qc_status.eq("ok") & plays.combine_exit_distance_05.notna()].copy()
    funnel.append({"stage": "Valid Combine and NFL cuts", "players": valid.nfl_id.nunique(), "plays": len(valid)})
    for label, field in [("0.5 s NFL movement outcome", "game_exit_distance_05"), ("Separation and throw timing", "separation_at_pass_forward")]:
        q = valid[valid[field].notna()]
        if field == "separation_at_pass_forward":
            q = q[q.throw_after_break.notna()]
        funnel.append({"stage": label, "players": q.nfl_id.nunique(), "plays": len(q)})
    plays.to_parquet(derived / "all_route_audit.parquet", index=False)
    valid.to_parquet(derived / "analysis_plays.parquet", index=False)
    pd.DataFrame(funnel).to_csv(derived / "sample_funnel.csv", index=False)
    summary = {
        "algorithm": ALGORITHM_VERSION, "combine_players": len(cohort),
        "valid_combine_players": int(cohort.combine_exit_distance_05.notna().sum()),
        "combine_attempt_status": attempts.qc_status.value_counts().to_dict(),
        "nfl_cut_status": metrics.qc_status.value_counts().to_dict(),
        "usable_cut_release_status": valid.release_status.value_counts().to_dict(),
        "movement_pass_results": valid.loc[valid.game_exit_distance_05.notna(), "pass_result"].value_counts().to_dict(),
        "untimed_supplied_separations": int((valid.separation_at_pass_forward.notna() & valid.throw_after_break.isna()).sum()),
        "funnel": funnel,
        "limitations": ["Selected players, not all 22", "Observed NFL opportunities only", "Retrospective cut detection", "Throw timing is observational"],
    }
    (derived / "feature_summary.json").write_text(json.dumps(summary, indent=2, default=int))
    return summary
